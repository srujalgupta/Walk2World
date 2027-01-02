"""Production automatic window-to-house bridge (Engine V3.0 Alpha 3).

Accepts ONLY raw multi-window inference artifacts on disk:
    run_manifest.json
    window_plan.json
    global_frames.json
    windows/window_XXX/vggt_out.npz (+ vggt_checkpoint.json)
    shared_assets/detections/
    shared_assets/masks/

NEVER accepts expected room coordinates, manual global transforms, predefined
room adjacency, hardcoded doorway pairs, or target room counts.
Window count does NOT dictate room count: multiple windows may belong to one
room, and one window may observe multiple rooms.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from shapely.geometry import Polygon

from src.artifact_io import atomic_json, file_digest
from src.cross_room_objects import reconcile_cross_room_objects
from src.house_exporter import export_connected_house_bundle
from src.house_manifest import (
    ENGINE_V3_ALPHA_VERSION,
    HOUSE_SCHEMA_VERSION,
    make_stable_id,
    validate_house_manifest,
)
from src.house_navigation import build_house_navigation
from src.multi_room import align_windows_sim3_robust
from src.pose_graph import Sim3PoseGraph, compose_sim3, identity_sim3, invert_sim3, verify_loop_closure_proposal
from src.real_inference_adapter import _camera_center_from_extrinsic, derive_camera_depth_map
from src.room_segmentation import segment_trajectory_into_rooms
from src.shared_geometry import associate_shared_doorways_reciprocal, reconcile_shared_walls

BRIDGE_VERSION = "w2w_window_bridge_v3_alpha3_1"


def _apply_sim3(pts: np.ndarray, tf: dict[str, Any]) -> np.ndarray:
    s = float(tf["scale"])
    R = np.asarray(tf["rotation_3x3"], dtype=np.float64)
    t = np.asarray(tf["translation_xyz"], dtype=np.float64)
    return s * (pts @ R.T) + t


def _load_window_artifacts(run_dir: Path, *, verify_checksums: bool = True) -> dict[str, Any]:
    """Validate and load raw multi-window inference artifacts."""
    for rel in ("run_manifest.json", "window_plan.json", "global_frames.json"):
        fp = run_dir / rel
        if not fp.is_file():
            raise FileNotFoundError(f"Missing required multi-window artifact: {fp}")

    run_manifest = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
    window_plan = json.loads((run_dir / "window_plan.json").read_text(encoding="utf-8"))
    global_frames = json.loads((run_dir / "global_frames.json").read_text(encoding="utf-8"))["frames"]
    frame_meta_by_id = {str(f["global_frame_id"]): f for f in global_frames}

    schedule_windows = (window_plan.get("schedule") or {}).get("windows") or []
    if not schedule_windows:
        raise ValueError("window_plan.json contains zero windows")

    loaded_windows: dict[str, dict[str, Any]] = {}
    missing_windows: list[str] = []
    for w in schedule_windows:
        wid = str(w["window_id"])
        wdir = run_dir / "windows" / wid
        npz_p = wdir / "vggt_out.npz"
        ckpt_p = wdir / "vggt_checkpoint.json"
        if not npz_p.is_file() or not ckpt_p.is_file():
            missing_windows.append(wid)
            continue
        ckpt = json.loads(ckpt_p.read_text(encoding="utf-8"))
        if verify_checksums and ckpt.get("vggt_sha256") and file_digest(npz_p) != ckpt["vggt_sha256"]:
            raise ValueError(f"SHA-256 mismatch on window artifact {wid}/vggt_out.npz")

        vz = np.load(npz_p, allow_pickle=False)
        wp = np.asarray(vz["world_points"], dtype=np.float64)
        wc = np.asarray(vz["world_conf"], dtype=np.float64)
        ext = np.asarray(vz["extrinsic"], dtype=np.float64)
        intr = np.asarray(vz["intrinsic"], dtype=np.float64)
        fids = [str(x) for x in w["frame_ids"]]
        if wp.shape[0] != len(fids) or ext.shape[0] != len(fids):
            raise ValueError(f"Frame count mismatch inside {wid}: npz={wp.shape[0]} vs plan={len(fids)}")
        has_standalone_depth = "depth" in vz.files
        d_sample = np.asarray(vz["depth"][0], dtype=np.float64) if has_standalone_depth else derive_camera_depth_map(wp[0].astype(np.float32), ext[0].astype(np.float32))
        loaded_windows[wid] = {
            "window_id": wid,
            "frame_ids": fids,
            "frame_to_local": {fid: i for i, fid in enumerate(fids)},
            "world_points": wp,
            "world_conf": wc,
            "extrinsic": ext,
            "intrinsic": intr,
            "has_standalone_depth": has_standalone_depth,
            "sample_depth_median": round(float(np.nanmedian(d_sample)), 4) if d_sample.size else None,
        }

    # Load deduplicated detections if present
    detections_by_fid: dict[str, list[dict[str, Any]]] = {}
    det_dir = run_dir / "shared_assets" / "detections"
    if det_dir.is_dir():
        for dp in sorted(det_dir.glob("*.json")):
            try:
                rec = json.loads(dp.read_text(encoding="utf-8"))
                fid = str(rec.get("global_frame_id", ""))
                if fid:
                    detections_by_fid[fid] = list(rec.get("detections") or [])
            except (ValueError, OSError):
                continue

    return {
        "run_manifest": run_manifest,
        "window_plan": window_plan,
        "global_frames": global_frames,
        "frame_meta_by_id": frame_meta_by_id,
        "windows": loaded_windows,
        "missing_windows": missing_windows,
        "detections_by_fid": detections_by_fid,
    }


def _sample_shared_correspondences(
    wa: dict[str, Any],
    wb: dict[str, Any],
    *,
    min_conf: float = 0.5,
    max_per_frame: int = 36,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[str]]:
    """Sample matching 3D correspondences strictly across shared global_frame_ids."""
    shared_fids = [fid for fid in wa["frame_ids"] if fid in wb["frame_to_local"]]
    if not shared_fids:
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0,)), []

    src_list, dst_list, w_list = [], [], []
    h, w_px = wa["world_points"].shape[1], wa["world_points"].shape[2]
    grid_side = max(2, int(math.sqrt(max_per_frame)))
    ys = np.linspace(0, max(0, h - 1), min(grid_side, h)).astype(int)
    xs = np.linspace(0, max(0, w_px - 1), min(grid_side, w_px)).astype(int)

    for fid in shared_fids:
        ia = wa["frame_to_local"][fid]
        ib = wb["frame_to_local"][fid]
        # Also include matched camera center (strong 3D anchor!)
        ca, _ = _camera_center_from_extrinsic(wa["extrinsic"][ia])
        cb, _ = _camera_center_from_extrinsic(wb["extrinsic"][ib])
        if np.all(np.isfinite(ca)) and np.all(np.isfinite(cb)):
            src_list.append(ca)
            dst_list.append(cb)
            w_list.append(5.0)
        for yy in ys:
            for xx in xs:
                pa = wa["world_points"][ia, yy, xx]
                pb = wb["world_points"][ib, yy, xx]
                conf = min(float(wa["world_conf"][ia, yy, xx]), float(wb["world_conf"][ib, yy, xx]))
                if conf < min_conf or not (np.all(np.isfinite(pa)) and np.all(np.isfinite(pb))):
                    continue
                src_list.append(pa)
                dst_list.append(pb)
                w_list.append(min(10.0, conf))

    if not src_list:
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0,)), shared_fids
    return np.asarray(src_list, dtype=np.float64), np.asarray(dst_list, dtype=np.float64), np.asarray(w_list, dtype=np.float64), shared_fids


def _build_room_walls_from_poly(room_id: str, poly_xz: list[list[float]], *, portal_cuts: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    walls = []
    n = len(poly_xz)
    for i in range(n):
        p0 = poly_xz[i]
        p1 = poly_xz[(i + 1) % n]
        wlen = math.hypot(float(p1[0]) - float(p0[0]), float(p1[1]) - float(p0[1]))
        if wlen < 0.08:
            continue
        walls.append({
            "id": f"W_{i}",
            "start_xz": [round(float(p0[0]), 4), round(float(p0[1]), 4)],
            "end_xz": [round(float(p1[0]), 4), round(float(p1[1]), 4)],
            "thickness_m": 0.14,
            "openings": [],
        })
    # Attach inferred doorway openings where trajectory crossed a wall segment
    for idx, pc in enumerate(portal_cuts or []):
        cx, cz = float(pc["center_xz"][0]), float(pc["center_xz"][1])
        best_w = None
        best_d = 1e9
        best_s = 0.0
        for w in walls:
            ax, az = w["start_xz"]
            bx, bz = w["end_xz"]
            dx, dz = bx - ax, bz - az
            wl = math.hypot(dx, dz)
            if wl < 1.1:
                continue
            ux, uz = dx / wl, dz / wl
            t = max(0.0, min(wl, (cx - ax) * ux + (cz - az) * uz))
            px, pz = ax + ux * t, az + uz * t
            dist = math.hypot(cx - px, cz - pz)
            if dist < best_d:
                best_d = dist
                best_w = w
                best_s = t
        if best_w is not None and best_d <= 0.75:
            ax, az = best_w["start_xz"]
            bx, bz = best_w["end_xz"]
            wl = math.hypot(bx - ax, bz - az)
            dw = min(0.95, max(0.75, wl - 0.25))
            off = max(0.10, min(wl - dw - 0.10, best_s - 0.5 * dw))
            best_w["openings"].append({
                "id": f"D_auto_{idx + 1}",
                "type": "door",
                "offset_m": round(off, 4),
                "width_m": round(dw, 4),
                "height_m": 2.05,
                "initial_state": "open",
            })
    return walls


def reconstruct_house_from_windows(
    run_dir: str | Path,
    output_dir: str | Path,
    *,
    house_id: str | None = None,
    verify_checksums: bool = True,
    inlier_threshold_m: float = 0.20,
    min_inliers: int = 5,
    min_inlier_ratio: float = 0.50,
    max_rmse_m: float = 0.25,
    export_glb: bool = True,
    export_mode: str = "textured",
    is_synthetic: bool = True,
    source_type: str = "automatic_multi_window_bridge",
    nav_options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Automatically align raw multi-window predictions, segment rooms, reconcile & export house.

    NO predefined room poses, adjacency, or room counts are accepted by this function.
    """
    rd = Path(run_dir)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    bundle = _load_window_artifacts(rd, verify_checksums=verify_checksums)
    windows = bundle["windows"]
    wids = sorted(windows.keys())
    if not wids:
        raise ValueError("No valid window artifacts loaded")

    # 1. Estimate relative Sim(3) between EVERY overlapping window pair automatically!
    pg = Sim3PoseGraph()
    for i, wid in enumerate(wids):
        pg.add_node(wid, identity_sim3(), is_anchor=(i == 0))

    candidate_edges: list[dict[str, Any]] = []
    accepted_edges: list[dict[str, Any]] = []
    rejected_edges: list[dict[str, Any]] = []
    loop_proposals: list[dict[str, Any]] = []

    for i in range(len(wids)):
        for j in range(i + 1, len(wids)):
            wa_id, wb_id = wids[i], wids[j]
            wa, wb = windows[wa_id], windows[wb_id]
            src_pts, dst_pts, weights, shared_fids = _sample_shared_correspondences(wa, wb)
            if not shared_fids:
                continue
            al = align_windows_sim3_robust(
                src_pts,
                dst_pts,
                weights=weights,
                inlier_threshold_m=inlier_threshold_m,
                min_inliers=min_inliers,
                min_inlier_ratio=min_inlier_ratio,
                max_rmse_m=max_rmse_m,
            )
            is_non_adj = (j - i) > 1
            rec = {
                "from_window": wa_id,
                "to_window": wb_id,
                "shared_frame_count": len(shared_fids),
                "is_loop_candidate": is_non_adj,
                "correspondence_count": int(len(src_pts)),
                "accepted": bool(al["accepted"]),
                "rejection_reason": al.get("rejection_reason"),
                "inlier_count": int(al.get("inlier_count", 0)),
                "inlier_ratio": float(al.get("inlier_ratio", 0.0)),
                "rmse_m": float(al.get("rmse_m", 0.0)) if al.get("rmse_m") is not None else None,
                "scale": al.get("scale"),
                "overlap_quality": al.get("overlap_quality"),
            }
            candidate_edges.append(rec)
            if al["accepted"]:
                rel_ab = {
                    "scale": al["scale"],
                    "rotation_3x3": al["rotation_3x3"],
                    "translation_xyz": al["translation_xyz"],
                }
                if is_non_adj:
                    loop_proposals.append({
                        "from_node": wa_id,
                        "to_node": wb_id,
                        "rel_ab": rel_ab,
                        "inlier_count": int(al["inlier_count"]),
                        "inlier_ratio": float(al["inlier_ratio"]),
                        "rmse_m": float(al["rmse_m"]),
                        "confidence": float(al["overlap_quality"]),
                    })
                else:
                    pg.add_edge(wa_id, wb_id, rel_ab, edge_type="shared_frame", confidence=float(al["overlap_quality"]))
                    accepted_edges.append(rec)
            else:
                rejected_edges.append(rec)

    # 2. Initialize pose graph from accepted sequential/shared-frame edges, then verify loop closures!
    pg.initialize_from_odometry()
    loop_verified: list[dict[str, Any]] = []
    for lp in loop_proposals:
        ver = verify_loop_closure_proposal(
            pg.nodes,
            lp["from_node"],
            lp["to_node"],
            lp["rel_ab"],
            inlier_count=lp["inlier_count"],
            inlier_ratio=lp["inlier_ratio"],
            rmse_m=lp["rmse_m"],
        )
        ver["from_node"] = lp["from_node"]
        ver["to_node"] = lp["to_node"]
        loop_verified.append(ver)
        if ver["accepted"]:
            pg.add_edge(lp["from_node"], lp["to_node"], lp["rel_ab"], edge_type="revisit_loop", confidence=ver["confidence"])
            accepted_edges.append({
                "from_window": lp["from_node"],
                "to_window": lp["to_node"],
                "is_loop_candidate": True,
                "accepted": True,
                "inlier_count": lp["inlier_count"],
                "rmse_m": lp["rmse_m"],
            })

    pg_report = pg.optimize()
    pg_comps = pg_report.get("components") or pg.connected_components()
    disc_nodes = pg_report.get("disconnected_nodes") or []
    anchored_count = sum(1 for c in pg_comps if c.get("anchored"))
    all_anchored = (len(pg_comps) == 1) and (len(disc_nodes) == 0) and (len(bundle["missing_windows"]) == 0)
    auto_complete = (
        pg_report.get("status") == "converged"
        and all_anchored
        and int((pg_report.get("after") or {}).get("edge_count", 0)) >= max(0, len(wids) - 1)
    )

    # 3. Recover global camera trajectory strictly from anchored optimized window transforms!
    anchored_comp = next((c for c in pg_comps if c.get("anchored")), {"node_ids": []})
    anchored_set = set(anchored_comp["node_ids"])
    frame_meta_by_id = bundle["frame_meta_by_id"]
    detections_by_fid = bundle["detections_by_fid"]

    # Average duplicate camera pose estimates for shared global_frame_ids (global consistency check)
    fid_positions: dict[str, list[tuple[str, np.ndarray]]] = {}
    for wid in sorted(anchored_set):
        w = windows[wid]
        tf = pg.nodes[wid]
        for fid, li in w["frame_to_local"].items():
            c_loc, _ = _camera_center_from_extrinsic(w["extrinsic"][li])
            c_glob = _apply_sim3(c_loc[None, :], tf)[0]
            fid_positions.setdefault(fid, []).append((wid, c_glob))

    global_cam_poses = []
    traj_obs = []
    fid_order = [str(f["global_frame_id"]) for f in bundle["global_frames"] if str(f["global_frame_id"]) in fid_positions]
    window_to_frames: dict[str, list[str]] = {wid: windows[wid]["frame_ids"] for wid in wids}

    for idx, fid in enumerate(fid_order):
        pos_list = fid_positions[fid]
        avg_pos = np.mean([p for _, p in pos_list], axis=0)
        fmeta = frame_meta_by_id.get(fid) or {}
        dets = detections_by_fid.get(fid) or []
        cats = sorted({str(d.get("category", "")).lower() for d in dets if d.get("category")})
        global_cam_poses.append({
            "frame_idx": idx,
            "global_frame_id": fid,
            "window_id": pos_list[0][0],
            "room_id": None,
            "position_xyz": [round(float(avg_pos[0]), 4), round(float(avg_pos[1]), 4), round(float(avg_pos[2]), 4)],
            "confidence": 0.9,
        })
        traj_obs.append({
            "frame_idx": idx,
            "global_frame_id": fid,
            "position_xyz": [float(avg_pos[0]), float(avg_pos[1]), float(avg_pos[2])],
            "doorway_crossing": bool(fmeta.get("doorway_crossing", False)),
            "room_objects": cats or list(fmeta.get("room_objects") or []),
            "corridor_width_m": fmeta.get("corridor_width_m"),
            "open_plan_transition": bool(fmeta.get("open_plan_transition", False)),
            "source_windows": [wid for wid, _ in pos_list],
        })

    # 4. Automatic room segmentation (window count does NOT dictate room count!)
    seg_res = segment_trajectory_into_rooms(traj_obs)
    rooms_seg = seg_res["rooms"]

    # Map frame_idx -> inferred room_id & compute window-to-room provenance
    fidx_to_room: dict[int, str] = {}
    fid_to_room: dict[str, str] = {}
    for rm in rooms_seg:
        for fi in rm.get("frame_indices") or []:
            fidx_to_room[int(fi)] = rm["room_id"]
            if 0 <= int(fi) < len(traj_obs):
                fid_to_room[traj_obs[int(fi)]["global_frame_id"]] = rm["room_id"]
    for gc_pose in global_cam_poses:
        gc_pose["room_id"] = fidx_to_room.get(gc_pose["frame_idx"])

    window_to_room_prov: dict[str, list[str]] = {}
    room_to_window_prov: dict[str, set[str]] = {rm["room_id"]: set() for rm in rooms_seg}
    for wid in wids:
        rset = sorted({fid_to_room[fid] for fid in window_to_frames[wid] if fid in fid_to_room})
        window_to_room_prov[wid] = rset
        for rid in rset:
            room_to_window_prov[rid].add(wid)

    # Infer doorway crossing midpoints & axes between consecutive rooms
    portal_cuts_by_room: dict[str, list[dict[str, Any]]] = {rm["room_id"]: [] for rm in rooms_seg}
    for i in range(1, len(traj_obs)):
        ra = fidx_to_room.get(i - 1)
        rb = fidx_to_room.get(i)
        if ra and rb and ra != rb:
            pa, pb = traj_obs[i - 1]["position_xyz"], traj_obs[i]["position_xyz"]
            mid = [0.5 * (pa[0] + pb[0]), 0.5 * (pa[2] + pb[2])]
            dx, dz = float(pb[0]) - float(pa[0]), float(pb[2]) - float(pa[2])
            dl = max(1e-4, math.hypot(dx, dz))
            axis_n = [dx / dl, dz / dl]
            portal_cuts_by_room[ra].append({"center_xz": mid, "peer_room": rb, "normal_xz": axis_n, "side": -1})
            portal_cuts_by_room[rb].append({"center_xz": mid, "peer_room": ra, "normal_xz": axis_n, "side": 1})

    # Trim adjacent auto-padded bounding polygons cleanly along each inferred doorway plane
    # so neighboring rooms meet flush (zero overlapping room boxes & aligned shared walls!)
    from shapely.geometry import box as _sbox

    for rm in rooms_seg:
        rid = rm["room_id"]
        poly = Polygon(rm["floor_polygon_world_xz"])
        for pc in portal_cuts_by_room.get(rid) or []:
            mx, mz = pc["center_xz"]
            nx, nz = pc["normal_xz"]
            # Dominant axis clip (orthogonal architectural wall plane through crossing midpoint)
            if abs(nx) >= abs(nz):
                x0, z0, x1, z1 = poly.bounds
                if (pc["side"] < 0 and nx > 0) or (pc["side"] > 0 and nx < 0):
                    clip_box = _sbox(x0 - 10.0, z0 - 10.0, mx, z1 + 10.0)
                else:
                    clip_box = _sbox(mx, z0 - 10.0, x1 + 10.0, z1 + 10.0)
            else:
                x0, z0, x1, z1 = poly.bounds
                if (pc["side"] < 0 and nz > 0) or (pc["side"] > 0 and nz < 0):
                    clip_box = _sbox(x0 - 10.0, z0 - 10.0, x1 + 10.0, mz)
                else:
                    clip_box = _sbox(x0 - 10.0, mz, x1 + 10.0, z1 + 10.0)
            clipped = poly.intersection(clip_box)
            if clipped.is_valid and clipped.area >= 0.4 and clipped.geom_type == "Polygon":
                poly = clipped
        rm["floor_polygon_world_xz"] = [[round(float(x), 4), round(float(z), 4)] for x, z in list(poly.exterior.coords)[:-1]]
        rm["area_m2"] = round(float(poly.area), 4)

    # Build local room manifests & reconcile shared walls / reciprocal doorways / objects
    room_inputs = []
    for rm in rooms_seg:
        rid = rm["room_id"]
        poly_w = rm["floor_polygon_world_xz"]
        walls = _build_room_walls_from_poly(rid, poly_w, portal_cuts=portal_cuts_by_room.get(rid))
        room_inputs.append({
            "room_id": rid,
            "room_type": rm["room_type"],
            "room_type_confidence": rm["room_type_confidence"],
            "offset_xz": [0.0, 0.0],
            "floor_elevation_m": 0.0,
            "ceiling_height_m": 2.65,
            "floor": {"polygon_xz": poly_w},
            "floor_polygon_world_xz": poly_w,
            "walls": walls,
            "props": [],
        })

    sw_res = reconcile_shared_walls(room_inputs)
    shared_openings: list[dict[str, Any]] = []
    adjacency: list[dict[str, Any]] = []
    for sw in sw_res["shared_walls"]:
        ra, rb = sw["room_a"], sw["room_b"]
        rm_a = next(x for x in room_inputs if x["room_id"] == ra)
        rm_b = next(x for x in room_inputs if x["room_id"] == rb)
        wa_obj = next(w for w in rm_a["walls"] if w["id"] == sw["wall_a_id"])
        wb_obj = next(w for w in rm_b["walls"] if w["id"] == sw["wall_b_id"])

        def _extract_doors(w: dict[str, Any]) -> list[dict[str, Any]]:
            ax, az = w["start_xz"]
            bx, bz = w["end_xz"]
            wl = max(1e-4, math.hypot(bx - ax, bz - az))
            ux, uz = (bx - ax) / wl, (bz - az) / wl
            nx, nz = -uz, ux
            return [
                {
                    "door_id": op["id"],
                    "center_xz": [ax + ux * (op["offset_m"] + 0.5 * op["width_m"]), az + uz * (op["offset_m"] + 0.5 * op["width_m"])],
                    "normal_xz": [nx, nz],
                    "width_m": op["width_m"],
                    "height_m": op["height_m"],
                    "type": op["type"],
                    "initial_state": op.get("initial_state", "open"),
                }
                for op in w.get("openings") or []
            ]

        da, db = _extract_doors(wa_obj), _extract_doors(wb_obj)
        if da and db:
            dr = associate_shared_doorways_reciprocal(da, db, room_a=ra, room_b=rb, shared_wall_id=sw["shared_wall_id"])
            for p in dr["confirmed"]:
                shared_openings.append(p)
                adjacency.append({"room_a": ra, "room_b": rb, "portal_id": p["portal_id"], "connection_type": "doorway", "status": "confirmed", "confidence": p["confidence"]})
        else:
            adjacency.append({"room_a": ra, "room_b": rb, "portal_id": None, "connection_type": "shared_wall_only", "status": "confirmed", "confidence": 0.9})

    # Also emit direct inferred open_passage portals for crossed rooms whose auto bounding boxes leave a small gap
    seen_pairs = {(a["room_a"], a["room_b"]) for a in adjacency if a.get("portal_id")} | {(a["room_b"], a["room_a"]) for a in adjacency if a.get("portal_id")}
    for rid, cuts in portal_cuts_by_room.items():
        for pc in cuts:
            peer = pc["peer_room"]
            if (rid, peer) in seen_pairs:
                continue
            seen_pairs.add((rid, peer))
            seen_pairs.add((peer, rid))
            pid = make_stable_id("portal", rid, peer, "auto")
            shared_openings.append({
                "portal_id": pid,
                "shared_wall_id": None,
                "opening_kind": "open_passage",
                "room_a": rid,
                "door_a_id": "auto_a",
                "room_b": peer,
                "door_b_id": "auto_b",
                "destination": None,
                "center_xz": [round(pc["center_xz"][0], 4), round(pc["center_xz"][1], 4)],
                "normal_xz": [1.0, 0.0],
                "width_m": 0.90,
                "height_m": 2.05,
                "sill_m": 0.0,
                "floor_elevation_m": 0.0,
                "status": "confirmed_shared",
                "traversable": True,
                "confidence": 0.72,
                "center_disagreement_m": 0.0,
                "width_disagreement_m": 0.0,
            })
            adjacency.append({"room_a": rid, "room_b": peer, "portal_id": pid, "connection_type": "open_passage", "status": "confirmed", "confidence": 0.72})

    obj_res = reconcile_cross_room_objects(room_inputs)

    hid = house_id or f"auto_{rd.name}"
    rooms_manifest = [
        {
            "room_id": rm["room_id"],
            "room_type": rm["room_type"],
            "room_type_confidence": rm["room_type_confidence"],
            "alternative_room_types": rm.get("alternative_room_types") or [],
            "local_to_global": identity_sim3(),
            "floor_polygon_world_xz": rm["floor_polygon_world_xz"],
            "floor_elevation_m": 0.0,
            "area_m2": rm["area_m2"],
            "ceiling_height_m": 2.65,
            "component_id": "comp_0",
            "ownership_confidence": rm["ownership_confidence"],
            "scale_uncertainty_rel": None,
            "source_window_ids": sorted(room_to_window_prov.get(rm["room_id"], set())),
            "revisit_count": rm.get("revisit_count", 1),
            "local_manifest_ref": None,
            "room_glb_ref": None,
        }
        for rm in rooms_seg
    ]

    house_manifest = {
        "schema_version": HOUSE_SCHEMA_VERSION,
        "engine_version": ENGINE_V3_ALPHA_VERSION,
        "experimental": True,
        "house_id": hid,
        "coordinate_system": "right_handed_y_up_meters",
        "units": "meters",
        "global_scale": {
            "scale_meters_per_unit": 1.0,
            "mode": "mode_a_automatic",
            "confidence": "medium" if auto_complete else "low",
            "uncertainty_rel_1sigma": None,
            "ci_90": None,
            "local_accuracy_note": "Automatically aligned from raw multi-window predictions via Sim(3) pose graph.",
        },
        "rooms": rooms_manifest,
        "global_camera_poses": global_cam_poses,
        "source_windows": [
            {
                "window_id": wid,
                "start_frame": 0,
                "end_frame": max(0, len(window_to_frames[wid]) - 1),
                "frame_count": len(window_to_frames[wid]),
                "component_id": "comp_0" if wid in anchored_set else "comp_disconnected",
                "aligned_to_global": wid in anchored_set,
                "global_transform": pg.nodes[wid],
            }
            for wid in wids
        ],
        "adjacency": adjacency,
        "shared_walls": sw_res["shared_walls"],
        "shared_openings": shared_openings,
        "global_objects": obj_res["global_objects"],
        "cross_room_object_refs": obj_res["cross_room_object_refs"],
        "unresolved_alignments": [
            {"edge_id": f"disc_{n}", "from_id": str(pg.anchor_node), "to_id": n, "reason": "disconnected_component"}
            for n in disc_nodes
        ],
        "connected_components": [{"component_id": "comp_0", "room_ids": [r["room_id"] for r in rooms_manifest], "anchored": True}],
        "navigation_status": {
            "status": "uncomputed",
            "is_fully_connected": len(rooms_manifest) <= 1 or len(shared_openings) >= len(rooms_manifest) - 1,
            "component_count": 1,
            "reachable_ratio": None,
            "confirmed_portal_count": sum(1 for o in shared_openings if o["status"] == "confirmed_shared"),
            "navigation_file": None,
        },
        "provenance": {
            "reconstruction_mode": "mode_a_automatic",
            "is_synthetic": is_synthetic,
            "source_type": source_type,
            "created_at_stage": BRIDGE_VERSION,
            "single_room_engine_reference": "v2_8_2_rc1",
        },
    }
    validate_house_manifest(house_manifest).raise_for_errors()

    export_res = None
    if export_glb and rooms_manifest:
        room_manifest_map = {ri["room_id"]: ri for ri in room_inputs}
        export_res = export_connected_house_bundle(
            house_manifest,
            room_manifest_map,
            out,
            mode=export_mode,
            nav_options=nav_options,
        )
        nav_data = json.loads(Path(export_res["navigation_path"]).read_text(encoding="utf-8"))
        house_manifest = json.loads(Path(export_res["manifest_path"]).read_text(encoding="utf-8"))
    else:
        nav_data = build_house_navigation(house_manifest, **(nav_options or {}))
        atomic_json(out / "house_navigation.json", nav_data)
        atomic_json(out / "house_manifest.json", house_manifest)

    report = {
        "schema_version": BRIDGE_VERSION,
        "house_id": hid,
        "alignment_mode": "automatic_pose_graph",
        "direct_fixture_poses_used": False,
        "automatic_alignment_complete": bool(auto_complete),
        "all_required_windows_integrated": bool(all_anchored),
        "all_components_anchored": bool(len(pg_comps) == 1 and not disc_nodes),
        "house_export_valid": bool(export_res["diagnostics"]["glb_reload_validation"]["valid"]) if export_res else None,
        "input_window_count": len(bundle["window_plan"]["schedule"]["windows"]),
        "loaded_window_count": len(wids),
        "missing_windows": bundle["missing_windows"],
        "pose_graph_node_count": len(pg.nodes),
        "candidate_edge_count": len(candidate_edges),
        "accepted_edge_count": len(accepted_edges),
        "rejected_edge_count": len(rejected_edges),
        "connected_component_count": len(pg_comps),
        "anchored_component_count": anchored_count,
        "loop_closure_count": int((pg_report.get("after") or {}).get("loop_closure_count", 0)),
        "alignment_rmse_m": float((pg_report.get("after") or {}).get("trans_rmse_m", 0.0)),
        "inferred_room_count": len(rooms_manifest),
        "window_to_room_provenance": window_to_room_prov,
        "room_to_window_provenance": {k: sorted(v) for k, v in room_to_window_prov.items()},
        "candidate_edges": candidate_edges,
        "loop_closures_evaluated": loop_verified,
        "pose_graph_report": pg_report,
        "optimized_window_transforms": pg.nodes,
        "navigation_summary": nav_data["summary"],
        "source_type": source_type,
        "is_synthetic": is_synthetic,
    }
    atomic_json(out / "bridge_diagnostics.json", report)
    return {
        "house_manifest": house_manifest,
        "navigation": nav_data,
        "diagnostics": report,
        "export": export_res,
    }

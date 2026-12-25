"""Generalized multi-view source-to-reconstruction reprojection & PnP audit (V2.3).

Projects reconstructed 3D walls, doors, windows, and furniture boxes back into
original source camera views using exact alignment parameters (`r_total`,
`floor_y_raw`, `scale_meters_per_unit`), camera extrinsics/intrinsics, and
preprocess mapping (`crop`, `pad`, `stretch`).

Engine V2.3 additions:
1. `audit_and_repair_camera_poses`: checks per-frame `(K, extrinsic)` against
   `world_points`. When VGGT's pose head diverges from its point head (e.g.
   >15 px median error), solves `cv2.solvePnPRansac` and accepts the repaired
   pose ONLY when reprojection error drops substantially.
2. True 3D near-plane (`z = 0.05`) segment clipping over all 12 box edges so
   close-up cameras overlapping a large prop/wall never silently drop geometry.
3. Complete coverage metrics (`eligible_detections`, `matched_projections`,
   `unmatched_detections`, `unmatched_entities`, `match_coverage`,
   `per_class_iou`, `per_frame_iou`, `visible_only_iou`, category aliasing).
4. Optional visual overlay rendering (`render_reprojection_overlays`).

Zero private measurements are ever read.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from src.scene_reconstructor import compute_vggt_crop_params

NEAR_Z = 0.05

_BOX_EDGES = (
    (0, 1), (1, 2), (2, 3), (3, 0),
    (4, 5), (5, 6), (6, 7), (7, 4),
    (0, 4), (1, 5), (2, 6), (3, 7),
)

_QUAD_EDGES = ((0, 1), (1, 2), (2, 3), (3, 0))

COMPATIBLE_CATEGORY_ALIASES: dict[str, set[str]] = {
    "tv": {"tv", "laptop", "monitor", "screen"},
    "laptop": {"laptop", "tv", "monitor", "screen"},
    "cabinet": {"cabinet", "wardrobe", "bookshelf", "cupboard"},
    "wardrobe": {"wardrobe", "cabinet", "bookshelf"},
    "bookshelf": {"bookshelf", "cabinet", "shelf"},
    "desk": {"desk", "counter", "table"},
    "counter": {"counter", "desk", "table"},
    "table": {"table", "desk", "counter"},
    "refrigerator": {"refrigerator", "wardrobe", "appliance"},
    "appliance": {"appliance", "microwave", "stove", "sink"},
    "stove": {"stove", "appliance"},
    "sink": {"sink", "appliance"},
    "microwave": {"microwave", "appliance"},
    "sofa": {"sofa", "chair"},
    "chair": {"chair", "sofa"},
    "door": {"door"},
    "window": {"window"},
}


def _prop_box_corners_world(prop: dict[str, Any]) -> np.ndarray:
    cx, _, cz = [float(v) for v in prop["center_xyz"]]
    w, h, d = [float(v) for v in prop["size_whd"]]
    elev = float(prop.get("elevation_m", 0.0))
    yaw = math.radians(float(prop.get("yaw_deg", 0.0)))
    c, s = math.cos(yaw), math.sin(yaw)
    hx, hd = 0.5 * w, 0.5 * d
    local = np.array([
        [-hx, 0.0, -hd], [hx, 0.0, -hd], [hx, 0.0, hd], [-hx, 0.0, hd],
        [-hx, h, -hd], [hx, h, -hd], [hx, h, hd], [-hx, h, hd],
    ], dtype=np.float64)
    out = np.empty_like(local)
    out[:, 0] = cx + local[:, 0] * c + local[:, 2] * s
    out[:, 1] = elev + local[:, 1]
    out[:, 2] = cz - local[:, 0] * s + local[:, 2] * c
    return out


def _world_to_raw(pts_m: np.ndarray, alignment: dict[str, Any]) -> np.ndarray:
    R = np.asarray(alignment["r_total"], dtype=np.float64)
    floor_y = float(alignment["floor_y_raw"])
    scale = max(float(alignment["scale_meters_per_unit"]), 1e-6)
    unscaled = np.asarray(pts_m, dtype=np.float64) / scale
    unscaled[:, 1] += floor_y
    return unscaled @ R


def _clip_segment_near_plane(p0: np.ndarray, p1: np.ndarray, near_z: float = NEAR_Z) -> tuple[np.ndarray, np.ndarray] | None:
    """Clip a 3D segment in camera coordinates against z >= near_z."""
    z0, z1 = float(p0[2]), float(p1[2])
    if z0 < near_z and z1 < near_z:
        return None
    if z0 >= near_z and z1 >= near_z:
        return p0, p1
    t = (near_z - z0) / max(1e-9, (z1 - z0))
    pi = p0 + t * (p1 - p0)
    pi[2] = near_z
    return (pi, p1) if z0 < near_z else (p0, pi)


def _project_cam_pts_to_orig(
    pts_cam: np.ndarray,
    K: np.ndarray,
    crop_params: dict[str, float],
) -> np.ndarray:
    proj = (K @ pts_cam.T).T
    u_vggt = proj[:, 0] / np.maximum(proj[:, 2], 1e-6)
    v_vggt = proj[:, 1] / np.maximum(proj[:, 2], 1e-6)
    ox, oy = float(crop_params["offset_x"]), float(crop_params["offset_y"])
    sx, sy = max(float(crop_params["scale_x"]), 1e-6), max(float(crop_params["scale_y"]), 1e-6)
    return np.stack([(u_vggt + ox) / sx, (v_vggt + oy) / sy], axis=1)


def _project_points_to_orig(
    pts_raw: np.ndarray,
    K: np.ndarray,
    extrinsic_cw: np.ndarray,
    orig_hw: tuple[int, int],
    vggt_hw: tuple[int, int],
    preprocess_mode: str,
) -> tuple[np.ndarray, np.ndarray]:
    """Return `(uv_orig, valid_mask)` for 3D raw VGGT points projected into original image coords."""
    R_cw = extrinsic_cw[:3, :3]
    t_cw = extrinsic_cw[:3, 3]
    pts_cam = pts_raw @ R_cw.T + t_cw
    z = pts_cam[:, 2]
    front = z > NEAR_Z
    u_v = np.zeros((len(pts_raw), 2), dtype=np.float64)
    if front.any():
        params = compute_vggt_crop_params(orig_hw, vggt_hw, mode=preprocess_mode)
        u_v[front] = _project_cam_pts_to_orig(pts_cam[front], K, params)
    h_orig, w_orig = orig_hw
    in_bounds = front & (u_v[:, 0] >= 0) & (u_v[:, 0] < w_orig) & (u_v[:, 1] >= 0) & (u_v[:, 1] < h_orig)
    return u_v, in_bounds


def project_box_clipped(
    pts_raw: np.ndarray,
    K: np.ndarray,
    extrinsic_cw: np.ndarray,
    orig_hw: tuple[int, int],
    vggt_hw: tuple[int, int],
    preprocess_mode: str,
) -> tuple[tuple[float, float, float, float] | None, list[tuple[tuple[float, float], tuple[float, float]]], int]:
    """Project a 3D box (8 corners) or quad (4 corners) with near-plane clipping.

    Returns `(clipped_bbox_xyxy, projected_segments_2d, visible_corner_count)`.
    """
    R_cw = extrinsic_cw[:3, :3]
    t_cw = extrinsic_cw[:3, 3]
    pts_cam = pts_raw @ R_cw.T + t_cw
    params = compute_vggt_crop_params(orig_hw, vggt_hw, mode=preprocess_mode)
    edges = _BOX_EDGES if len(pts_raw) == 8 else _QUAD_EDGES
    h_orig, w_orig = orig_hw

    clipped_pts: list[np.ndarray] = []
    segs_2d: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for i, j in edges:
        seg = _clip_segment_near_plane(pts_cam[i], pts_cam[j], NEAR_Z)
        if seg is None:
            continue
        uv = _project_cam_pts_to_orig(np.stack(seg, axis=0), K, params)
        clipped_pts.append(uv)
        segs_2d.append(((float(uv[0, 0]), float(uv[0, 1])), (float(uv[1, 0]), float(uv[1, 1]))))

    if not clipped_pts:
        return None, [], 0
    all_uv = np.concatenate(clipped_pts, axis=0)
    vis_corners = int(np.sum((pts_cam[:, 2] > NEAR_Z)))
    x0, y0 = float(all_uv[:, 0].min()), float(all_uv[:, 1].min())
    x1, y1 = float(all_uv[:, 0].max()), float(all_uv[:, 1].max())
    # Reject completely off-screen projections
    if x1 < 0 or x0 > w_orig or y1 < 0 or y0 > h_orig:
        return None, [], vis_corners
    bbox = (
        float(np.clip(x0, 0.0, float(w_orig))),
        float(np.clip(y0, 0.0, float(h_orig))),
        float(np.clip(x1, 0.0, float(w_orig))),
        float(np.clip(y1, 0.0, float(h_orig))),
    )
    if bbox[2] - bbox[0] < 2.0 or bbox[3] - bbox[1] < 2.0:
        return None, [], vis_corners
    return bbox, segs_2d, vis_corners


def audit_and_repair_camera_poses(
    world_points: np.ndarray,
    extrinsic: np.ndarray,
    intrinsic: np.ndarray,
    *,
    repair_threshold_px: float = 15.0,
    min_inliers: int = 24,
    grid_step: int = 24,
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """Audit per-frame VGGT camera pose vs `world_points` and repair via PnP RANSAC with 70/30 held-out validation.

    Only replaces a frame's extrinsic if:
      - raw median reprojection error > `repair_threshold_px`, AND
      - PnP finds >= `min_inliers` consistent correspondences on the 70% fit split, AND
      - rotation is valid (orthonormal, det = +1) and >= 85% of held-out points have positive depth, AND
      - **held-out 30%** median error < 0.5 * raw median error AND <= 30.0 px.
    """
    n_frames, h_v, w_v, _ = world_points.shape
    repaired = np.array(extrinsic, dtype=np.float64, copy=True)
    diagnostics: list[dict[str, Any]] = []

    y_lo, y_hi = int(h_v * 0.10), int(h_v * 0.90)
    x_lo, x_hi = int(w_v * 0.22), int(w_v * 0.78)
    ys, xs = np.mgrid[y_lo:y_hi:grid_step, x_lo:x_hi:grid_step]

    for fi in range(min(n_frames, len(extrinsic), len(intrinsic))):
        K = np.asarray(intrinsic[fi], dtype=np.float64)
        E = np.asarray(extrinsic[fi], dtype=np.float64)
        p3 = world_points[fi][ys, xs].reshape(-1, 3).astype(np.float64)
        uv = np.stack([xs.ravel(), ys.ravel()], axis=1).astype(np.float64)
        ok = np.isfinite(p3).all(axis=1)
        p3, uv = p3[ok], uv[ok]
        if len(p3) < max(min_inliers + 8, 32):
            diagnostics.append({
                "frame_idx": fi,
                "status": "insufficient_points",
                "raw_median_px": None,
                "repaired_median_px": None,
                "held_out_median_px": None,
                "was_repaired": False,
            })
            continue

        # Deterministic spatially interleaved 70/30 fit / held-out split
        order = np.arange(len(p3))
        hold_mask = (order % 10) >= 7
        fit_mask = ~hold_mask
        p3_fit, uv_fit = p3[fit_mask], uv[fit_mask]
        p3_val, uv_val = p3[hold_mask], uv[hold_mask]

        pc = p3 @ E[:3, :3].T + E[:3, 3]
        front = pc[:, 2] > NEAR_Z
        if int(front.sum()) >= 8:
            proj_raw = (K @ pc[front].T).T
            uv_raw = proj_raw[:, :2] / np.maximum(proj_raw[:, 2:3], 1e-6)
            raw_err = float(np.median(np.linalg.norm(uv_raw - uv[front], axis=1)))
        else:
            raw_err = float("inf")

        was_repaired = False
        rep_err = raw_err
        hold_err: float | None = None
        rot_diff_deg = 0.0
        inlier_count = 0
        pos_depth_ratio = 0.0
        if raw_err > repair_threshold_px and len(p3_fit) >= min_inliers and len(p3_val) >= 6:
            succ, rvec, tvec, inl = cv2.solvePnPRansac(
                p3_fit, uv_fit, K, None, reprojectionError=5.0, iterationsCount=200, confidence=0.99
            )
            if succ and inl is not None and len(inl) >= min_inliers:
                R_pnp, _ = cv2.Rodrigues(rvec)
                t_pnp = tvec.reshape(3)
                rot_valid = (
                    np.isfinite(R_pnp).all()
                    and np.allclose(R_pnp @ R_pnp.T, np.eye(3), atol=1e-4)
                    and math.isclose(float(np.linalg.det(R_pnp)), 1.0, abs_tol=1e-3)
                )
                pc_val = p3_val @ R_pnp.T + t_pnp
                pos_depth_ratio = float(np.mean(pc_val[:, 2] > NEAR_Z))
                if rot_valid and pos_depth_ratio >= 0.85:
                    proj_val, _ = cv2.projectPoints(p3_val, rvec, tvec, K, None)
                    hold_err = float(np.median(np.linalg.norm(proj_val.reshape(-1, 2) - uv_val, axis=1)))
                    proj_all, _ = cv2.projectPoints(p3, rvec, tvec, K, None)
                    cand_err = float(np.median(np.linalg.norm(proj_all.reshape(-1, 2) - uv, axis=1)))
                    inlier_count = int(len(inl))
                    if hold_err < 0.5 * raw_err and hold_err <= 30.0:
                        rot_diff_deg = float(math.degrees(math.acos(np.clip(
                            (np.trace(R_pnp.T @ E[:3, :3]) - 1.0) * 0.5, -1.0, 1.0
                        ))))
                        if repaired.shape[1:] == (3, 4):
                            repaired[fi, :3, :3] = R_pnp
                            repaired[fi, :3, 3] = t_pnp
                        else:
                            repaired[fi] = np.eye(4, dtype=np.float64)
                            repaired[fi, :3, :3] = R_pnp
                            repaired[fi, :3, 3] = t_pnp
                        rep_err = cand_err
                        was_repaired = True

        diagnostics.append({
            "frame_idx": fi,
            "status": "repaired_pnp" if was_repaired else ("consistent" if raw_err <= repair_threshold_px else "divergent_unrepaired"),
            "raw_median_px": round(raw_err, 2) if math.isfinite(raw_err) else None,
            "repaired_median_px": round(rep_err, 2) if math.isfinite(rep_err) else None,
            "held_out_median_px": round(hold_err, 2) if hold_err is not None else None,
            "positive_depth_ratio_val": round(pos_depth_ratio, 3) if hold_err is not None else None,
            "rotation_diff_deg": round(rot_diff_deg, 2),
            "inliers": inlier_count,
            "fit_samples": int(len(p3_fit)),
            "held_out_samples": int(len(p3_val)),
            "samples": int(len(p3)),
            "was_repaired": was_repaired,
        })
    return repaired, diagnostics


def _box_iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    aa = max(1e-6, (a[2] - a[0]) * (a[3] - a[1]))
    ab = max(1e-6, (b[2] - b[0]) * (b[3] - b[1]))
    return inter / max(1e-6, aa + ab - inter)


def collect_reprojection_entities(manifest: dict[str, Any]) -> list[tuple[str, str, np.ndarray]]:
    """Collect 3D boxes/quads for all manifest props and wall openings."""
    entities: list[tuple[str, str, np.ndarray]] = []
    for p in manifest.get("props", []):
        entities.append((p["id"], str(p["category"]).lower(), _prop_box_corners_world(p)))
    for w in manifest.get("walls", []):
        ax, az = float(w["start_xz"][0]), float(w["start_xz"][1])
        bx, bz = float(w["end_xz"][0]), float(w["end_xz"][1])
        wl = max(math.hypot(bx - ax, bz - az), 1e-6)
        ux, uz = (bx - ax) / wl, (bz - az) / wl
        for o in w.get("openings", []):
            s0, s1 = float(o["offset_m"]), float(o["offset_m"]) + float(o["width_m"])
            y0, y1 = float(o.get("sill_m", 0.0)), float(o.get("sill_m", 0.0)) + float(o["height_m"])
            corners = np.array([
                [ax + ux * s0, y0, az + uz * s0],
                [ax + ux * s1, y0, az + uz * s1],
                [ax + ux * s1, y1, az + uz * s1],
                [ax + ux * s0, y1, az + uz * s0],
            ], dtype=np.float64)
            entities.append((o["id"], str(o["type"]).lower(), corners))
    return entities


def evaluate_reprojection_consistency(
    manifest: dict[str, Any],
    extrinsic: np.ndarray | None,
    intrinsic: np.ndarray | None,
    detections: dict[str, list[dict[str, Any]]],
    orig_hw: tuple[int, int],
    vggt_hw: tuple[int, int],
    *,
    world_points: np.ndarray | None = None,
    repair_poses: bool = False,
    min_det_score: float = 0.28,
    min_match_iou: float = 0.05,
    use_category_aliases: bool = False,
    one_to_one: bool = False,
) -> dict[str, Any]:
    """Compute multi-view projected box IoU, center error, and full coverage metrics."""
    meta = manifest.get("reconstruction_meta") or {}
    alignment = meta.get("alignment")
    if alignment is None or extrinsic is None or intrinsic is None or len(extrinsic) == 0 or len(intrinsic) == 0:
        return {"status": "unavailable", "reason": "missing_alignment_or_camera_parameters", "items": []}

    active_ext = np.asarray(extrinsic, dtype=np.float64)
    camera_diag: list[dict[str, Any]] = []
    repaired_count = 0
    if repair_poses and world_points is not None:
        active_ext, camera_diag = audit_and_repair_camera_poses(world_points, active_ext, intrinsic)
        repaired_count = sum(1 for d in camera_diag if d.get("was_repaired"))

    mode = str(meta.get("vggt_preprocess_mode", "crop"))
    h_orig, w_orig = orig_hw
    diag_px = math.hypot(w_orig, h_orig)
    entities = collect_reprojection_entities(manifest)
    entity_cats = {ecat for _, ecat, _ in entities}

    from src.scene_reconstructor import _parse_frame_index, normalize_label
    records: list[dict[str, Any]] = []
    ious: list[float] = []
    center_errs_rel: list[float] = []
    per_class: dict[str, list[float]] = {}
    per_frame: dict[int, list[float]] = {}
    matched_entities: set[str] = set()
    eligible_dets = 0
    matched_dets = 0
    unmatched_dets: list[dict[str, Any]] = []
    ambiguous_all: list[dict[str, Any]] = []

    for fi_ord, (fname, items) in enumerate(detections.items()):
        s_idx = _parse_frame_index(fname, fi_ord)
        if s_idx >= len(active_ext) or s_idx >= len(intrinsic):
            continue
        K = intrinsic[s_idx]
        ext = active_ext[s_idx]

        det_list: list[tuple[int, str, str, tuple[float, float, float, float], float]] = []
        for di, it in enumerate(items):
            sc = float(it.get("score", 0.0))
            if sc < min_det_score:
                continue
            raw_lbl = str(it.get("label", ""))
            cl = normalize_label(raw_lbl)
            # Keep raw 'laptop' distinct when matching aliased laptop entities
            if use_category_aliases and "laptop" in raw_lbl.lower():
                cl = "laptop"
            allowed = (cl in entity_cats) or (
                use_category_aliases and bool(COMPATIBLE_CATEGORY_ALIASES.get(cl, {cl}) & entity_cats)
            )
            if not allowed:
                continue
            det_list.append((di, raw_lbl, cl, tuple(float(v) for v in it["box_xyxy"]), sc))
        eligible_dets += len(det_list)

        # Project every entity once per frame with true near-plane clipping
        projected: list[tuple[str, str, tuple[float, float, float, float], int]] = []
        for eid, ecat, corners_m in entities:
            raw = _world_to_raw(corners_m, alignment)
            pbox, _segs, vis_c = project_box_clipped(raw, K, ext, orig_hw, vggt_hw, mode)
            if pbox is not None:
                projected.append((eid, ecat, pbox, vis_c))

        frame_matched_det_indices: set[int] = set()
        ambiguous_frame: list[dict[str, Any]] = []
        if one_to_one:
            # Strict 1-to-1 conflict-free assignment: prefer exact category match, then highest IoU.
            # Prevents one detection (e.g. a water purifier) from inflating scores across multiple entities.
            cands: list[tuple[int, float, int, str, str, str, tuple[float, float, float, float], tuple[float, float, float, float], int]] = []
            for eid, ecat, pbox, vis_c in projected:
                compat = COMPATIBLE_CATEGORY_ALIASES.get(ecat, {ecat}) if use_category_aliases else {ecat}
                for di, raw_lbl, dcat, db, _sc in det_list:
                    if dcat not in compat:
                        continue
                    v = _box_iou(pbox, db)
                    if v > min_match_iou:
                        exact = 1 if dcat == ecat else 0
                        cands.append((exact, v, di, raw_lbl, eid, ecat, pbox, db, vis_c))
            cands.sort(key=lambda item: (item[0], item[1]), reverse=True)
            used_dets: set[int] = set()
            used_ents: set[str] = set()
            for exact, best_iou, best_di, best_raw, eid, ecat, pbox, best_det, vis_c in cands:
                if best_di in used_dets or eid in used_ents:
                    ambiguous_frame.append({
                        "frame_idx": s_idx,
                        "det_idx": best_di,
                        "entity_id": eid,
                        "raw_label": best_raw,
                        "iou": round(best_iou, 4),
                        "reason": "det_already_assigned" if best_di in used_dets else "entity_already_assigned",
                    })
                    continue
                used_dets.add(best_di)
                used_ents.add(eid)
                pc = (0.5 * (pbox[0] + pbox[2]), 0.5 * (pbox[1] + pbox[3]))
                dc = (0.5 * (best_det[0] + best_det[2]), 0.5 * (best_det[1] + best_det[3]))
                cerr_rel = math.hypot(pc[0] - dc[0], pc[1] - dc[1]) / max(diag_px, 1.0)
                ious.append(best_iou)
                center_errs_rel.append(cerr_rel)
                per_class.setdefault(ecat, []).append(best_iou)
                per_frame.setdefault(s_idx, []).append(best_iou)
                matched_entities.add(eid)
                frame_matched_det_indices.add(best_di)
                records.append({
                    "observation_key": f"f{s_idx:02d}:d{best_di:02d}:{eid}",
                    "frame_idx": s_idx,
                    "det_idx": best_di,
                    "entity_id": eid,
                    "category": ecat,
                    "raw_label": best_raw,
                    "exact_category_match": bool(exact),
                    "iou": round(best_iou, 4),
                    "center_error_rel_diag": round(cerr_rel, 4),
                    "visible_corners": vis_c,
                    "projected_box_xyxy": [round(v, 1) for v in pbox],
                    "detected_box_xyxy": [round(v, 1) for v in best_det],
                })
        else:
            for eid, ecat, pbox, vis_c in projected:
                compat = COMPATIBLE_CATEGORY_ALIASES.get(ecat, {ecat}) if use_category_aliases else {ecat}
                best_iou = 0.0
                best_det = None
                best_di = -1
                best_raw = ""
                for di, raw_lbl, dcat, db, _sc in det_list:
                    if dcat not in compat:
                        continue
                    v = _box_iou(pbox, db)
                    if v > best_iou:
                        best_iou = v
                        best_det = db
                        best_di = di
                        best_raw = raw_lbl
                if best_det is not None and best_iou > min_match_iou:
                    pc = (0.5 * (pbox[0] + pbox[2]), 0.5 * (pbox[1] + pbox[3]))
                    dc = (0.5 * (best_det[0] + best_det[2]), 0.5 * (best_det[1] + best_det[3]))
                    cerr_rel = math.hypot(pc[0] - dc[0], pc[1] - dc[1]) / max(diag_px, 1.0)
                    ious.append(best_iou)
                    center_errs_rel.append(cerr_rel)
                    per_class.setdefault(ecat, []).append(best_iou)
                    per_frame.setdefault(s_idx, []).append(best_iou)
                    matched_entities.add(eid)
                    frame_matched_det_indices.add(best_di)
                    records.append({
                        "observation_key": f"f{s_idx:02d}:d{best_di:02d}:{eid}",
                        "frame_idx": s_idx,
                        "det_idx": best_di,
                        "entity_id": eid,
                        "category": ecat,
                        "raw_label": best_raw,
                        "iou": round(best_iou, 4),
                        "center_error_rel_diag": round(cerr_rel, 4),
                        "visible_corners": vis_c,
                        "projected_box_xyxy": [round(v, 1) for v in pbox],
                        "detected_box_xyxy": [round(v, 1) for v in best_det],
                    })
        if ambiguous_frame:
            ambiguous_all.extend(ambiguous_frame)

        matched_dets += len(frame_matched_det_indices)
        for di, raw_lbl, dcat, db, sc in det_list:
            if di not in frame_matched_det_indices:
                unmatched_dets.append({
                    "frame_idx": s_idx,
                    "det_idx": di,
                    "raw_label": raw_lbl,
                    "category": dcat,
                    "score": round(sc, 3),
                })

    unmatched_entities = sorted({eid for eid, _, _ in entities} - matched_entities)
    return {
        "status": "evaluated" if records else "no_matching_projections",
        "poses_repaired_count": repaired_count,
        "camera_consistency": camera_diag,
        "eligible_detections": eligible_dets,
        "unique_matched_detections": matched_dets,
        "matched_detections": matched_dets,
        "matched_projections": len(records),
        "match_coverage": round(matched_dets / max(1, eligible_dets), 4) if eligible_dets else 0.0,
        "unmatched_detection_count": len(unmatched_dets),
        "unmatched_entities": unmatched_entities,
        "mean_iou": round(float(np.mean(ious)), 4) if ious else None,
        "median_iou": round(float(np.median(ious)), 4) if ious else None,
        "mean_center_error_rel_diag": round(float(np.mean(center_errs_rel)), 4) if center_errs_rel else None,
        "median_center_error_rel_diag": round(float(np.median(center_errs_rel)), 4) if center_errs_rel else None,
        "p90_center_error_rel_diag": round(float(np.percentile(center_errs_rel, 90)), 4) if center_errs_rel else None,
        "per_class_iou": {k: round(float(np.mean(v)), 4) for k, v in sorted(per_class.items())},
        "per_frame_iou": {str(k): round(float(np.mean(v)), 4) for k, v in sorted(per_frame.items())},
        "one_to_one": bool(one_to_one),
        "ambiguous_candidates_count": len(ambiguous_all),
        "ambiguous_candidates": ambiguous_all[:50],
        "items": records,
    }


def compare_reprojection_reports(report_a: dict[str, Any], report_b: dict[str, Any]) -> dict[str, Any]:
    """Compare two reprojection reports cleanly across identical common, new, and lost observations."""
    def _pair_key(it: dict[str, Any]) -> tuple[Any, ...]:
        return (it["frame_idx"], it["entity_id"], tuple(round(float(v), 1) for v in it["detected_box_xyxy"]))

    map_a = {_pair_key(it): it for it in (report_a.get("items") or [])}
    map_b = {_pair_key(it): it for it in (report_b.get("items") or [])}
    common = sorted(set(map_a) & set(map_b))
    new_only = sorted(set(map_b) - set(map_a))
    lost = sorted(set(map_a) - set(map_b))

    def _agg(items: list[dict[str, Any]]) -> dict[str, Any]:
        if not items:
            return {"count": 0, "mean_iou": None, "median_iou": None, "mean_center_err": None, "p90_center_err": None}
        ious = [float(x["iou"]) for x in items]
        cerr = [float(x["center_error_rel_diag"]) for x in items]
        return {
            "count": len(items),
            "mean_iou": round(float(np.mean(ious)), 4),
            "median_iou": round(float(np.median(ious)), 4),
            "mean_center_err": round(float(np.mean(cerr)), 4),
            "p90_center_err": round(float(np.percentile(cerr, 90)), 4),
        }

    return {
        "common_count": len(common),
        "common_a": _agg([map_a[k] for k in common]),
        "common_b": _agg([map_b[k] for k in common]),
        "newly_matched_b": _agg([map_b[k] for k in new_only]),
        "lost_from_a": _agg([map_a[k] for k in lost]),
    }


def render_reprojection_overlays(
    manifest: dict[str, Any],
    extrinsic: np.ndarray,
    intrinsic: np.ndarray,
    detections: dict[str, list[dict[str, Any]]],
    keyframes_dir: str | Path,
    out_dir: str | Path,
    *,
    frame_indices: list[int] | None = None,
    vggt_hw: tuple[int, int] = (518, 518),
    world_points: np.ndarray | None = None,
    repair_poses: bool = False,
) -> list[str]:
    """Render side-by-side PNG overlays of projected 3D wireframe boxes vs 2D detections."""
    meta = manifest.get("reconstruction_meta") or {}
    alignment = meta.get("alignment")
    if alignment is None:
        return []
    kf_path = Path(keyframes_dir)
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    active_ext = np.asarray(extrinsic, dtype=np.float64)
    if repair_poses and world_points is not None:
        active_ext, _ = audit_and_repair_camera_poses(world_points, active_ext, intrinsic)
    mode = str(meta.get("vggt_preprocess_mode", "crop"))
    entities = collect_reprojection_entities(manifest)

    from src.scene_reconstructor import _parse_frame_index
    written: list[str] = []
    for fi_ord, (fname, items) in enumerate(detections.items()):
        s_idx = _parse_frame_index(fname, fi_ord)
        if frame_indices is not None and s_idx not in frame_indices:
            continue
        if s_idx >= len(active_ext) or s_idx >= len(intrinsic):
            continue
        img_file = kf_path / fname
        if not img_file.exists():
            continue
        img = cv2.imread(str(img_file))
        if img is None:
            continue
        h_orig, w_orig = img.shape[:2]
        canvas = img.copy()

        # Green dashed/thin boxes: 2D detections
        for it in items:
            if float(it.get("score", 0.0)) < 0.30:
                continue
            x0, y0, x1, y1 = [int(round(float(v))) for v in it["box_xyxy"]]
            cv2.rectangle(canvas, (x0, y0), (x1, y1), (60, 210, 90), 2)
            cv2.putText(canvas, f"{it.get('label','')} {float(it.get('score',0)):.2f}",
                        (max(4, x0), max(16, y0 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (60, 230, 90), 1, cv2.LINE_AA)

        # Cyan wireframes: projected 3D manifest boxes
        K, ext = intrinsic[s_idx], active_ext[s_idx]
        for eid, ecat, corners_m in entities:
            raw = _world_to_raw(corners_m, alignment)
            pbox, segs, _vis = project_box_clipped(raw, K, ext, (h_orig, w_orig), vggt_hw, mode)
            if pbox is None:
                continue
            color = (255, 190, 40) if ecat in ("door", "window") else (255, 140, 0)
            for (ax, ay), (bx, by) in segs:
                if not all(math.isfinite(float(v)) for v in (ax, ay, bx, by)):
                    continue
                p0 = (max(-10000, min(10000, int(round(float(ax))))), max(-10000, min(10000, int(round(float(ay))))))
                p1 = (max(-10000, min(10000, int(round(float(bx))))), max(-10000, min(10000, int(round(float(by))))))
                ok, c0, c1 = cv2.clipLine((0, 0, w_orig, h_orig), p0, p1)
                if ok:
                    cv2.line(canvas, c0, c1, color, 2, cv2.LINE_AA)
            cv2.putText(canvas, eid, (max(4, int(pbox[0])), min(h_orig - 6, max(16, int(pbox[1]) + 14))),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)

        banner = f"Frame {s_idx:02d} | Green=2D Detections | Cyan/Gold=3D Reprojection"
        cv2.rectangle(canvas, (0, 0), (w_orig, 26), (18, 22, 30), -1)
        cv2.putText(canvas, banner, (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (240, 244, 250), 1, cv2.LINE_AA)
        dst = out_path / f"reproj_frame_{s_idx:02d}.png"
        cv2.imwrite(str(dst), canvas)
        written.append(str(dst))
    return written

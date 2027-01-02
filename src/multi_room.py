"""Foundational multi-room building representation & transition detector (Phase 13).

Additive architecture designed to coexist cleanly with single-room
`scene_manifest.json` V1 files. Supports connected rooms, shared walls,
connecting doors, consistent building coordinates, shared physical scale,
cross-room adjacency graphs, and doorway-crossing room transition detection.

NOTE: Foundational data structures & synthetic two-room tests only; real
multi-room walkthrough reconstruction is not yet claimed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any

from shapely.geometry import Point, Polygon

BUILDING_SCHEMA = "walk2world_building_v1"


@dataclass(frozen=True)
class RoomTransition:
    """Detected camera transition crossing a doorway between two rooms."""
    frame_idx: int
    from_room_id: str
    to_room_id: str
    crossing_xz: tuple[float, float]
    confidence: float


@dataclass
class BuildingManifest:
    """Multi-room building graph sharing one right-handed meter-scale coordinate frame."""
    building_id: str
    scale_meters_per_unit: float
    rooms: dict[str, dict[str, Any]] = field(default_factory=dict)
    connections: list[dict[str, Any]] = field(default_factory=list)
    schema_version: str = BUILDING_SCHEMA

    def add_room(self, manifest: dict[str, Any], *, offset_xz: tuple[float, float] = (0.0, 0.0), room_type: str = "unspecified") -> None:
        rid = str(manifest["room_id"])
        if rid in self.rooms:
            raise ValueError(f"Duplicate room_id in building: {rid!r}")
        ox, oz = float(offset_xz[0]), float(offset_xz[1])
        poly_world = [[round(float(x) + ox, 4), round(float(z) + oz, 4)] for x, z in manifest["floor"]["polygon_xz"]]
        poly = Polygon(poly_world)
        if not poly.is_valid or poly.area <= 0.1:
            raise ValueError(f"Invalid floor polygon for room {rid!r}")
        self.rooms[rid] = {
            "room_id": rid,
            "room_type": room_type,
            "offset_xz": [ox, oz],
            "floor_polygon_world_xz": poly_world,
            "area_m2": round(float(poly.area), 4),
            "ceiling_height_m": float(manifest.get("ceiling_height_m") or 2.65),
            "manifest_ref": manifest,
        }

    def connect_rooms(
        self,
        room_a: str,
        room_b: str,
        *,
        door_id: str,
        shared_wall_xz: tuple[tuple[float, float], tuple[float, float]] | None = None,
        width_m: float = 0.85,
    ) -> None:
        if room_a not in self.rooms or room_b not in self.rooms:
            raise ValueError("Both rooms must exist before connecting them.")
        if room_a == room_b:
            raise ValueError("Cannot connect a room to itself.")
        self.connections.append({
            "connection_id": f"{room_a}__{room_b}__{door_id}",
            "room_a": room_a,
            "room_b": room_b,
            "door_id": door_id,
            "width_m": round(float(width_m), 4),
            "shared_wall_xz": [[float(p[0]), float(p[1])] for p in shared_wall_xz] if shared_wall_xz else None,
        })

    def find_shared_and_duplicate_walls(self, *, tol_m: float = 0.25) -> list[dict[str, Any]]:
        """Detect overlapping collinear wall segments between adjacent rooms to prevent duplicates."""
        walls_world: list[tuple[str, dict[str, Any], tuple[float, float], tuple[float, float]]] = []
        for rid, r in self.rooms.items():
            ox, oz = r["offset_xz"]
            for w in r["manifest_ref"].get("walls", []):
                p0 = (float(w["start_xz"][0]) + ox, float(w["start_xz"][1]) + oz)
                p1 = (float(w["end_xz"][0]) + ox, float(w["end_xz"][1]) + oz)
                walls_world.append((rid, w, p0, p1))

        shared: list[dict[str, Any]] = []
        for i in range(len(walls_world)):
            ra, wa, a0, a1 = walls_world[i]
            da = (a1[0] - a0[0], a1[1] - a0[1])
            la = math.hypot(*da)
            if la < 0.2:
                continue
            ua = (da[0] / la, da[1] / la)
            na = (-ua[1], ua[0])
            for j in range(i + 1, len(walls_world)):
                rb, wb, b0, b1 = walls_world[j]
                if ra == rb:
                    continue
                db = (b1[0] - b0[0], b1[1] - b0[1])
                lb = math.hypot(*db)
                if lb < 0.2:
                    continue
                ub = (db[0] / lb, db[1] / lb)
                if abs(ua[0] * ub[0] + ua[1] * ub[1]) < 0.95:
                    continue
                # Perpendicular separation between wall centerlines
                d_perp = abs((b0[0] - a0[0]) * na[0] + (b0[1] - a0[1]) * na[1])
                if d_perp > tol_m:
                    continue
                # Longitudinal overlap along wall A
                t0 = (b0[0] - a0[0]) * ua[0] + (b0[1] - a0[1]) * ua[1]
                t1 = (b1[0] - a0[0]) * ua[0] + (b1[1] - a0[1]) * ua[1]
                ov = min(la, max(t0, t1)) - max(0.0, min(t0, t1))
                if ov >= 0.35:
                    shared.append({
                        "room_a": ra,
                        "wall_a": wa["id"],
                        "room_b": rb,
                        "wall_b": wb["id"],
                        "separation_m": round(d_perp, 4),
                        "overlap_length_m": round(ov, 4),
                        "deduplicate_owner": ra,
                    })
        return shared

    def register_unconnected_door(self, room_id: str, door_id: str, *, destination: str = "exterior_or_unknown") -> None:
        """Record a door leading outside the captured building (never force a fake adjacent room)."""
        if room_id not in self.rooms:
            raise ValueError(f"Unknown room_id: {room_id!r}")
        if destination not in {"exterior_or_unknown", "exterior", "unvisited_interior"}:
            raise ValueError(f"Unsupported door destination: {destination!r}")
        self.connections.append({
            "connection_id": f"{room_id}__{destination}__{door_id}",
            "room_a": room_id,
            "room_b": None,
            "destination": destination,
            "door_id": door_id,
        })

    def export_combined_scene(self) -> dict[str, Any]:
        """Export combined building geometry with duplicate shared walls removed & props room-tagged."""
        shared_walls = self.find_shared_and_duplicate_walls()
        skip_walls = {(sw["room_b"], sw["wall_b"]) for sw in shared_walls}
        walls_out: list[dict[str, Any]] = []
        props_out: list[dict[str, Any]] = []
        for rid, r in sorted(self.rooms.items()):
            ox, oz = r["offset_xz"]
            m = r["manifest_ref"]
            for w in m.get("walls", []):
                if (rid, w["id"]) in skip_walls:
                    continue
                walls_out.append({
                    "id": f"{rid}__{w['id']}",
                    "room_id": rid,
                    "start_xz": [round(float(w["start_xz"][0]) + ox, 4), round(float(w["start_xz"][1]) + oz, 4)],
                    "end_xz": [round(float(w["end_xz"][0]) + ox, 4), round(float(w["end_xz"][1]) + oz, 4)],
                    "thickness_m": float(w.get("thickness_m", 0.14)),
                    "openings": list(w.get("openings", [])),
                })
            for p in m.get("props", []):
                props_out.append({
                    "id": f"{rid}__{p['id']}",
                    "room_id": rid,
                    "category": p["category"],
                    "center_xyz": [
                        round(float(p["center_xyz"][0]) + ox, 4),
                        round(float(p["center_xyz"][1]), 4),
                        round(float(p["center_xyz"][2]) + oz, 4),
                    ],
                    "size_whd": list(p["size_whd"]),
                    "yaw_deg": float(p.get("yaw_deg", 0.0)),
                })
        return {
            "schema_version": self.schema_version,
            "building_id": self.building_id,
            "scale_meters_per_unit": round(float(self.scale_meters_per_unit), 6),
            "rooms": self.to_dict()["rooms"],
            "connections": list(self.connections),
            "shared_walls_deduplicated": shared_walls,
            "walls": walls_out,
            "props": props_out,
        }

    def adjacency_graph(self) -> dict[str, list[str]]:
        adj: dict[str, set[str]] = {rid: set() for rid in self.rooms}
        for c in self.connections:
            if c.get("room_b") is None:
                continue
            adj[c["room_a"]].add(c["room_b"])
            adj[c["room_b"]].add(c["room_a"])
        return {k: sorted(v) for k, v in sorted(adj.items())}

    def detect_room_transitions(self, cam_centers_world_xyz: list[list[float]]) -> list[RoomTransition]:
        """Detect frame indices where camera centers move from one room polygon into another."""
        polys = {rid: Polygon(r["floor_polygon_world_xz"]) for rid, r in self.rooms.items()}
        current: str | None = None
        transitions: list[RoomTransition] = []
        for idx, pt in enumerate(cam_centers_world_xyz):
            p = Point(float(pt[0]), float(pt[2]))
            hit = next((rid for rid, poly in polys.items() if poly.buffer(0.02).covers(p)), None)
            if hit is None:
                continue
            if current is not None and hit != current:
                prev_pt = cam_centers_world_xyz[max(0, idx - 1)]
                mid = (0.5 * (float(prev_pt[0]) + float(pt[0])), 0.5 * (float(prev_pt[2]) + float(pt[2])))
                connected = hit in self.adjacency_graph().get(current, [])
                transitions.append(RoomTransition(
                    frame_idx=idx,
                    from_room_id=current,
                    to_room_id=hit,
                    crossing_xz=(round(mid[0], 4), round(mid[1], 4)),
                    confidence=0.90 if connected else 0.55,
                ))
            current = hit
        return transitions

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "building_id": self.building_id,
            "scale_meters_per_unit": round(float(self.scale_meters_per_unit), 6),
            "total_area_m2": round(sum(r["area_m2"] for r in self.rooms.values()), 4),
            "room_count": len(self.rooms),
            "rooms": {
                rid: {k: v for k, v in r.items() if k != "manifest_ref"}
                for rid, r in self.rooms.items()
            },
            "connections": list(self.connections),
            "adjacency_graph": self.adjacency_graph(),
        }


# =====================================================================
# Experimental Engine V3.0 Multi-Room Continuous Video Helpers (Opt-In)
# =====================================================================


def align_overlapping_windows_sim3(
    pts_src: Any,
    pts_dst: Any,
) -> dict[str, Any]:
    """Compute exact Umeyama Sim(3) transform mapping pts_src -> pts_dst.

    Prevents blindly concatenating independently reconstructed temporal windows
    from long continuous house recordings (e.g. 90 s walkthroughs).
    """
    import numpy as np

    src = np.asarray(pts_src, dtype=np.float64)
    dst = np.asarray(pts_dst, dtype=np.float64)
    if src.ndim != 2 or src.shape[1] != 3 or dst.shape != src.shape or len(src) < 3:
        raise ValueError("Require matching (N, 3) arrays with N >= 3 for Sim(3) alignment.")

    mu_s = src.mean(axis=0)
    mu_d = dst.mean(axis=0)
    cs = src - mu_s
    cd = dst - mu_d
    var_s = float(np.sum(cs ** 2) / len(src))
    if var_s <= 1e-12:
        raise ValueError("Degenerate source points for Sim(3) alignment.")

    cov = (cd.T @ cs) / len(src)
    U, D, Vt = np.linalg.svd(cov)
    S = np.eye(3, dtype=np.float64)
    if float(np.linalg.det(U) * np.linalg.det(Vt)) < 0.0:
        S[2, 2] = -1.0
    R = U @ S @ Vt
    scale = float(np.trace(np.diag(D) @ S) / var_s)
    t = mu_d - scale * (R @ mu_s)

    aligned = (scale * (src @ R.T)) + t
    errs = np.linalg.norm(aligned - dst, axis=1)
    return {
        "scale": round(scale, 6),
        "rotation_3x3": [[round(float(v), 6) for v in row] for row in R],
        "translation_xyz": [round(float(v), 6) for v in t],
        "rmse_m": round(float(np.sqrt(np.mean(errs ** 2))), 6),
        "max_error_m": round(float(np.max(errs)), 6),
        "num_correspondences": int(len(src)),
        "det_r": round(float(np.linalg.det(R)), 6),
    }


def assess_correspondence_observability(pts: Any, *, max_condition_number: float = 80.0) -> dict[str, Any]:
    """Distinguish genuinely underconstrained collinear points from well-spread planar surfaces."""
    import numpy as np

    arr = np.asarray(pts, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] != 3 or len(arr) < 3:
        return {"observable": False, "classification": "insufficient_points", "sv_ratios": []}
    centered = arr - arr.mean(axis=0)
    _, sv, _ = np.linalg.svd(centered, full_matrices=False)
    if sv[0] < 1e-6:
        return {"observable": False, "classification": "point_degenerate", "sv_ratios": [0.0, 0.0, 0.0]}
    r1 = float(sv[1] / max(sv[0], 1e-12))
    r2 = float(sv[2] / max(sv[0], 1e-12))
    if r1 < 1.0 / max_condition_number:
        return {"observable": False, "classification": "collinear_underconstrained", "sv_ratios": [1.0, round(r1, 6), round(r2, 6)]}
    if r2 < 1e-3:
        # Planar walls/floors DO constrain 2D translation + in-plane rotation + scale when well-spread!
        return {
            "observable": True,
            "classification": "planar_conditionally_observable",
            "sv_ratios": [1.0, round(r1, 6), round(r2, 6)],
            "caveat": "Verify normal/roll orientation with independent gravity or camera-pose evidence.",
        }
    return {"observable": True, "classification": "full_3d_observable", "sv_ratios": [1.0, round(r1, 6), round(r2, 6)]}


def _weighted_umeyama_sim3(
    src: Any,
    dst: Any,
    weights: Any,
) -> tuple[float, Any, Any, float, float]:
    """Compute weighted Umeyama Sim(3) (scale, R, t, det_R, condition_number)."""
    import numpy as np

    w = np.asarray(weights, dtype=np.float64)
    w_sum = float(np.sum(w))
    if w_sum <= 1e-12:
        raise ValueError("Non-positive weights in weighted Umeyama.")
    w = w / w_sum
    mu_s = np.sum(src * w[:, None], axis=0)
    mu_d = np.sum(dst * w[:, None], axis=0)
    cs = src - mu_s
    cd = dst - mu_d
    var_s = float(np.sum(w * np.sum(cs ** 2, axis=1)))
    if var_s <= 1e-12:
        raise ValueError("Degenerate source configuration (zero variance).")
    cov = (cd.T * w[None, :]) @ cs
    _, svals_src, _ = np.linalg.svd(cs * np.sqrt(w)[:, None], full_matrices=False)
    cond = float(svals_src[0] / max(svals_src[-1], 1e-12))
    U, D, Vt = np.linalg.svd(cov)
    raw_det = float(np.linalg.det(U) * np.linalg.det(Vt))
    S = np.eye(3, dtype=np.float64)
    if raw_det < 0.0:
        S[2, 2] = -1.0
    R = U @ S @ Vt
    scale = float(np.trace(np.diag(D) @ S) / var_s)
    t = mu_d - scale * (R @ mu_s)
    return scale, R, t, raw_det, cond


def align_windows_sim3_robust(
    pts_src: Any,
    pts_dst: Any,
    *,
    weights: Any | None = None,
    inlier_threshold_m: float = 0.20,
    min_inliers: int = 4,
    min_inlier_ratio: float = 0.45,
    min_scale: float = 0.25,
    max_scale: float = 4.0,
    max_condition_number: float = 80.0,
    max_rmse_m: float = 0.25,
    ransac_iterations: int = 96,
    seed: int = 42,
    reject_reflection: bool = True,
    require_non_coplanar: bool = False,
) -> dict[str, Any]:
    """Robust weighted RANSAC + IRLS Sim(3) window alignment with full degeneracy checks.

    Never forces an alignment when evidence is inadequate, collinear, planar
    (when required), reflected, scale-inconsistent, or outlier-dominated.
    """
    import numpy as np

    src = np.asarray(pts_src, dtype=np.float64)
    dst = np.asarray(pts_dst, dtype=np.float64)
    n = int(len(src)) if src.ndim == 2 else 0
    if src.ndim != 2 or dst.ndim != 2 or src.shape != dst.shape or src.shape[1] != 3:
        return {
            "accepted": False,
            "rejection_reason": "invalid_input_shape",
            "inlier_count": 0,
            "inlier_ratio": 0.0,
            "num_correspondences": n,
        }
    if not (np.all(np.isfinite(src)) and np.all(np.isfinite(dst))):
        return {
            "accepted": False,
            "rejection_reason": "non_finite_correspondences",
            "inlier_count": 0,
            "inlier_ratio": 0.0,
            "num_correspondences": n,
        }
    if n < max(3, min_inliers):
        return {
            "accepted": False,
            "rejection_reason": "insufficient_correspondences",
            "inlier_count": 0,
            "inlier_ratio": 0.0,
            "num_correspondences": n,
        }

    w_all = np.ones(n, dtype=np.float64) if weights is None else np.asarray(weights, dtype=np.float64)
    if w_all.shape != (n,) or np.any(~np.isfinite(w_all)) or np.sum(np.maximum(w_all, 0.0)) <= 1e-12:
        w_all = np.ones(n, dtype=np.float64)
    w_all = np.maximum(w_all, 1e-6)

    # Check global spread / collinearity before RANSAC
    src_centered = src - src.mean(axis=0)
    _, sv_g, _ = np.linalg.svd(src_centered, full_matrices=False)
    global_collinear = (sv_g[0] < 1e-6) or (sv_g[1] / max(sv_g[0], 1e-12) < 1.0 / max_condition_number)
    global_planar = (sv_g[2] / max(sv_g[0], 1e-12) < 1e-3)
    if global_collinear:
        return {
            "accepted": False,
            "rejection_reason": "collinear_degenerate_geometry",
            "inlier_count": 0,
            "inlier_ratio": 0.0,
            "condition_number": round(float(sv_g[0] / max(sv_g[1], 1e-12)), 4),
            "is_collinear": True,
            "is_planar": bool(global_planar),
            "num_correspondences": n,
        }
    if require_non_coplanar and global_planar:
        return {
            "accepted": False,
            "rejection_reason": "planar_degenerate_geometry",
            "inlier_count": 0,
            "inlier_ratio": 0.0,
            "condition_number": round(float(sv_g[0] / max(sv_g[2], 1e-12)), 4),
            "is_collinear": False,
            "is_planar": True,
            "num_correspondences": n,
        }

    rng = np.random.default_rng(seed)
    sample_k = min(n, 4)
    best_mask: Any = None
    best_score = -1.0
    reflection_hits = 0

    for _ in range(max(16, ransac_iterations)):
        idx = rng.choice(n, size=sample_k, replace=False)
        try:
            sc, R, t, raw_det, _ = _weighted_umeyama_sim3(src[idx], dst[idx], w_all[idx])
        except ValueError:
            continue
        if reject_reflection and raw_det < 0.0:
            reflection_hits += 1
            continue
        if not (min_scale <= sc <= max_scale) or not math.isfinite(sc):
            continue
        errs = np.linalg.norm((sc * (src @ R.T)) + t - dst, axis=1)
        mask = errs <= inlier_threshold_m
        cnt = int(np.sum(mask))
        if cnt < 3:
            continue
        # Score rewards weighted inlier count while breaking ties with lower residual
        score = float(np.sum(w_all[mask])) - 0.1 * float(np.mean(errs[mask])) / max(1e-3, inlier_threshold_m)
        if score > best_score:
            best_score = score
            best_mask = mask

    # Also test full-set hypothesis in case RANSAC sampled noisy subsets
    try:
        sc_f, R_f, t_f, raw_det_f, _ = _weighted_umeyama_sim3(src, dst, w_all)
        if (not reject_reflection or raw_det_f >= 0.0) and min_scale <= sc_f <= max_scale:
            errs_f = np.linalg.norm((sc_f * (src @ R_f.T)) + t_f - dst, axis=1)
            mask_f = errs_f <= inlier_threshold_m
            if int(np.sum(mask_f)) >= 3:
                score_f = float(np.sum(w_all[mask_f])) - 0.1 * float(np.mean(errs_f[mask_f])) / max(1e-3, inlier_threshold_m)
                if score_f > best_score:
                    best_score = score_f
                    best_mask = mask_f
    except ValueError:
        pass

    if best_mask is None:
        reason = "reflection_rejected" if reflection_hits > 0 else "no_consistent_inlier_model"
        return {
            "accepted": False,
            "rejection_reason": reason,
            "inlier_count": 0,
            "inlier_ratio": 0.0,
            "num_correspondences": n,
            "reflection_hits": reflection_hits,
        }

    # Refine with 3 IRLS (Huber-like) steps on inliers
    mask = best_mask.copy()
    sc, R, t, raw_det, cond = _weighted_umeyama_sim3(src[mask], dst[mask], w_all[mask])
    delta = max(0.02, 0.5 * inlier_threshold_m)
    for _ in range(3):
        errs = np.linalg.norm((sc * (src @ R.T)) + t - dst, axis=1)
        new_mask = errs <= inlier_threshold_m
        if int(np.sum(new_mask)) < 3:
            break
        mask = new_mask
        huber_w = w_all[mask] * np.minimum(1.0, delta / np.maximum(errs[mask], 1e-6))
        try:
            sc, R, t, raw_det, cond = _weighted_umeyama_sim3(src[mask], dst[mask], huber_w)
        except ValueError:
            break

    inlier_count = int(np.sum(mask))
    inlier_ratio = inlier_count / float(n)
    aligned_inliers = (sc * (src[mask] @ R.T)) + t
    inlier_errs = np.linalg.norm(aligned_inliers - dst[mask], axis=1)
    med_err = float(np.median(inlier_errs))
    rmse = float(np.sqrt(np.mean(inlier_errs ** 2)))
    max_err = float(np.max(inlier_errs))
    det_r = float(np.linalg.det(R))

    # Compute inlier degeneracy indicators (ignoring z-axis flatness if planar allowed)
    in_c = src[mask] - src[mask].mean(axis=0)
    _, sv_in, _ = np.linalg.svd(in_c, full_matrices=False)
    is_collinear_in = (sv_in[0] < 1e-6) or (sv_in[1] / max(sv_in[0], 1e-12) < 1.0 / max_condition_number)
    is_planar_in = sv_in[2] / max(sv_in[0], 1e-12) < 1e-3

    # Strict acceptance gates (abstention over wrong forced alignment!)
    rejection_reason: str | None = None
    if reject_reflection and raw_det < 0.0:
        rejection_reason = "reflection_rejected"
    elif inlier_count < min_inliers:
        rejection_reason = "insufficient_inliers"
    elif inlier_ratio < min_inlier_ratio:
        rejection_reason = "low_inlier_ratio"
    elif not (min_scale <= sc <= max_scale):
        rejection_reason = "scale_out_of_bounds"
    elif is_collinear_in:
        rejection_reason = "collinear_inlier_configuration"
    elif require_non_coplanar and is_planar_in:
        rejection_reason = "planar_inlier_configuration"
    elif rmse > max_rmse_m:
        rejection_reason = "residual_too_high"
    elif abs(det_r - 1.0) > 1e-4:
        rejection_reason = "improper_rotation"

    # Overlap quality score combining inlier support, accuracy, and conditioning
    cond_pen = min(1.0, cond / max(1.0, max_condition_number))
    quality = max(0.0, min(1.0, 0.45 * inlier_ratio + 0.35 * max(0.0, 1.0 - rmse / max(1e-3, max_rmse_m)) + 0.20 * (1.0 - 0.5 * cond_pen)))
    uncert_trans = round(float(rmse / math.sqrt(max(1, inlier_count))), 6)
    uncert_scale = round(float(min(0.5, rmse / max(0.2, float(sv_in[0]) / math.sqrt(max(1, inlier_count))))), 6)

    return {
        "accepted": rejection_reason is None,
        "rejection_reason": rejection_reason,
        "scale": round(float(sc), 6),
        "rotation_3x3": [[round(float(v), 6) for v in row] for row in R],
        "translation_xyz": [round(float(v), 6) for v in t],
        "det_r": round(det_r, 6),
        "raw_det_before_fix": round(raw_det, 6),
        "scale_ratio": round(float(sc), 6),
        "num_correspondences": n,
        "inlier_count": inlier_count,
        "inlier_ratio": round(inlier_ratio, 4),
        "inlier_indices": [int(i) for i in np.where(mask)[0]],
        "residual_median_m": round(med_err, 6),
        "rmse_m": round(rmse, 6),
        "max_error_m": round(max_err, 6),
        "condition_number": round(float(cond), 4),
        "is_collinear": bool(is_collinear_in),
        "is_planar": bool(is_planar_in),
        "overlap_quality": round(quality, 4),
        "estimated_uncertainty": {
            "translation_1sigma_m": uncert_trans,
            "scale_rel_1sigma": uncert_scale,
        },
    }


def estimate_trajectory_segments(
    cam_centers_xyz: list[list[float]],
    *,
    frame_overlaps: list[float] | None = None,
    cut_jump_m: float = 1.6,
    min_overlap: float = 0.02,
    drift_ratio_warn: float = 3.5,
) -> dict[str, Any]:
    """Segment a continuous camera trajectory and flag abrupt cuts or drift jumps."""
    if not cam_centers_xyz:
        return {"segments": [], "cuts": [], "drift_warnings": [], "is_continuous": False}

    steps: list[float] = []
    for i in range(1, len(cam_centers_xyz)):
        p0, p1 = cam_centers_xyz[i - 1], cam_centers_xyz[i]
        steps.append(math.sqrt(sum((float(p1[k]) - float(p0[k])) ** 2 for k in range(3))))
    med_step = sorted(steps)[len(steps) // 2] if steps else 0.0

    cuts: list[dict[str, Any]] = []
    drift_warnings: list[dict[str, Any]] = []
    segments: list[dict[str, Any]] = []
    seg_start = 0
    for i, d in enumerate(steps, start=1):
        ov = float(frame_overlaps[i - 1]) if (frame_overlaps is not None and i - 1 < len(frame_overlaps)) else None
        is_cut = (d >= cut_jump_m) or (ov is not None and ov < min_overlap and d >= 0.45)
        if is_cut:
            cuts.append({
                "frame_idx": i,
                "step_m": round(d, 4),
                "frame_overlap": round(ov, 4) if ov is not None else None,
                "reason": "low_overlap_jump" if (ov is not None and ov < min_overlap) else "spatial_discontinuity",
            })
            segments.append({"segment_idx": len(segments), "start_frame": seg_start, "end_frame": i - 1, "frame_count": i - seg_start})
            seg_start = i
        elif med_step > 1e-3 and d > drift_ratio_warn * med_step and d > 0.35:
            drift_warnings.append({"frame_idx": i, "step_m": round(d, 4), "median_step_m": round(med_step, 4)})

    segments.append({
        "segment_idx": len(segments),
        "start_frame": seg_start,
        "end_frame": len(cam_centers_xyz) - 1,
        "frame_count": len(cam_centers_xyz) - seg_start,
    })
    return {
        "segments": segments,
        "cuts": cuts,
        "drift_warnings": drift_warnings,
        "median_step_m": round(med_step, 4),
        "is_continuous": len(cuts) == 0,
    }


def detect_room_revisits(
    cam_centers_xyz: list[list[float]],
    rooms_xz: dict[str, list[list[float]]],
) -> list[dict[str, Any]]:
    """Detect when a camera revisits an already-visited room (prevents duplicate room creation)."""
    polys = {rid: Polygon(poly) for rid, poly in rooms_xz.items() if len(poly) >= 3}
    visited_order: list[str] = []
    seen_first_exit: set[str] = set()
    prev_room: str | None = None
    revisits: list[dict[str, Any]] = []
    for idx, pt in enumerate(cam_centers_xyz):
        p = Point(float(pt[0]), float(pt[2]))
        hit = next((rid for rid, poly in polys.items() if poly.buffer(0.05).covers(p)), None)
        if hit is None:
            continue
        if prev_room is not None and hit != prev_room:
            seen_first_exit.add(prev_room)
            if hit in seen_first_exit:
                revisits.append({
                    "frame_idx": idx,
                    "room_id": hit,
                    "from_room_id": prev_room,
                    "position_xz": [round(float(pt[0]), 4), round(float(pt[2]), 4)],
                    "action": "merge_with_existing_room",
                })
            elif hit not in visited_order:
                visited_order.append(hit)
        elif prev_room is None:
            visited_order.append(hit)
        prev_room = hit
    return revisits


def associate_shared_doorways(
    doors_a: list[dict[str, Any]],
    doors_b: list[dict[str, Any]],
    *,
    max_center_dist_m: float = 0.55,
    max_width_diff_m: float = 0.25,
    min_normal_alignment: float = 0.85,
) -> list[dict[str, Any]]:
    """Match doorway observations from opposite sides between two rooms.

    Requires spatial proximity, compatible width, and anti-parallel/parallel wall
    normal orientation. Low-margin matches are honestly marked `uncertain`.
    """
    matches: list[dict[str, Any]] = []
    used_b: set[int] = set()
    for da in doors_a:
        pa = da["center_xz"]
        na = da["normal_xz"]
        wa = float(da["width_m"])
        best: tuple[float, int, dict[str, Any]] | None = None
        for bi, db in enumerate(doors_b):
            if bi in used_b:
                continue
            pb = db["center_xz"]
            nb = db["normal_xz"]
            wb = float(db["width_m"])
            dist = math.hypot(float(pa[0]) - float(pb[0]), float(pa[1]) - float(pb[1]))
            wdiff = abs(wa - wb)
            dot = abs(float(na[0]) * float(nb[0]) + float(na[1]) * float(nb[1]))
            if dist > max_center_dist_m or wdiff > max_width_diff_m or dot < min_normal_alignment:
                continue
            conf = max(0.0, min(1.0, 0.50 * (1.0 - dist / max_center_dist_m) + 0.30 * (1.0 - wdiff / max_width_diff_m) + 0.20 * dot))
            if best is None or conf > best[0]:
                best = (conf, bi, db)
        if best is not None:
            conf, bi, db = best
            used_b.add(bi)
            matches.append({
                "door_a_id": da["door_id"],
                "door_b_id": db["door_id"],
                "center_dist_m": round(math.hypot(float(pa[0]) - float(db["center_xz"][0]), float(pa[1]) - float(db["center_xz"][1])), 4),
                "width_diff_m": round(abs(wa - float(db["width_m"])), 4),
                "confidence": round(conf, 4),
                "status": "confirmed_shared_doorway" if conf >= 0.55 else "uncertain_shared_doorway",
            })
    return matches


def export_house_bundle(building: BuildingManifest) -> dict[str, Any]:
    """Export an experimental Engine V3.0 connected-house bundle (Unity-compatible hierarchy)."""
    combined = building.export_combined_scene()
    return {
        "schema_version": "walk2world_house_v3_experimental",
        "experimental": True,
        "building_id": building.building_id,
        "coordinate_system": "right_handed_y_up_meters",
        "scale_meters_per_unit": combined["scale_meters_per_unit"],
        "total_area_m2": round(sum(r["area_m2"] for r in building.rooms.values()), 4),
        "room_count": len(building.rooms),
        "adjacency_graph": building.adjacency_graph(),
        "connections": combined["connections"],
        "shared_walls_deduplicated": combined["shared_walls_deduplicated"],
        "rooms": combined["rooms"],
        "walls": combined["walls"],
        "props": combined["props"],
        "unity_hierarchy": {
            "root": f"House_{building.building_id}",
            "groups": [
                {"name": f"Room_{rid}", "position_xyz": [r["offset_xz"][0], 0.0, r["offset_xz"][1]], "area_m2": r["area_m2"]}
                for rid, r in sorted(building.rooms.items())
            ],
        },
    }

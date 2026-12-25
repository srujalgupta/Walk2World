"""Physics-grounded robust floor-to-ceiling height estimation (Engine V2 / V2.1).

Replaces naive per-mask median ceiling pooling (which biases downward when
ceiling masks lean into upper walls or suffer perspective curvature) with:
- Per-observation SVD plane fitting in leveled (+Y up) coordinates.
- Surface-normal horizontality gating (`|n_y| >= min_up_dot`) to reject
  wall-contaminated ceiling masks.
- **Sloped-ceiling consensus** (Engine V2.1): distinguishes genuine vaulted /
  sloped ceilings (multiple independent frames sharing a consistent tilted
  normal with low angular dispersion and elevated height) from random vertical
  wall bleed mislabeled as ceiling.
- Explicit diagnostics comparing ceiling planes against wall upper bounds,
  including uncertainty & fallback status when ceiling visibility is partial
  or absent.

Never hardcodes universal ceiling heights or derives ceilings from furniture.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np


def _plane_normal_y(pts: np.ndarray) -> tuple[float, float]:
    """Return `(abs_ny, median_y)` for a 3D point cloud via centered SVD."""
    n_vec, med_y = _plane_normal_vec(pts)
    return abs(float(n_vec[1])), med_y


def _plane_normal_vec(pts: np.ndarray) -> tuple[np.ndarray, float]:
    """Return upward-oriented unit normal `(3,)` and `median_y` via centered SVD."""
    center = np.mean(pts, axis=0)
    _, _, vt = np.linalg.svd(pts - center, full_matrices=False)
    normal = vt[-1].astype(np.float64)
    norm = float(np.linalg.norm(normal))
    if norm < 1e-8:
        return np.array([0.0, 0.0, 0.0], dtype=np.float64), float(np.median(pts[:, 1]))
    normal /= norm
    if normal[1] < 0.0:
        normal = -normal
    return normal, float(np.median(pts[:, 1]))


def _detect_sloped_ceiling_consensus(
    tilted_obs: list[dict[str, Any]],
    *,
    min_frames: int = 2,
    min_up_dot_sloped: float = 0.45,
    max_up_dot_sloped: float = 0.85,
    max_normal_dispersion_deg: float = 14.0,
) -> list[dict[str, Any]]:
    """Identify consistent multi-view sloped ceiling planes (e.g., attic/gabled roofs).

    Rejects vertical walls (|n_y| < 0.45) and inconsistent tilted masks whose
    normals diverge across views.
    """
    candidates = [
        o for o in tilted_obs
        if min_up_dot_sloped <= o["ny"] < max_up_dot_sloped
    ]
    if len({o["frame_idx"] for o in candidates}) < min_frames:
        return []

    best_cluster: list[dict[str, Any]] = []
    for seed in candidates:
        sn = seed["normal"]
        cluster = []
        for c in candidates:
            dot = float(np.clip(np.dot(sn, c["normal"]), -1.0, 1.0))
            ang = math.degrees(math.acos(dot))
            if ang <= max_normal_dispersion_deg:
                cluster.append(c)
        if len({c["frame_idx"] for c in cluster}) >= min_frames and len(cluster) > len(best_cluster):
            best_cluster = cluster
    return best_cluster


def estimate_robust_ceiling_y(
    lifted_detections: list[Any],
    cam_y_med: float,
    *,
    min_points: int = 80,
    min_up_dot: float = 0.85,
    ceil_percentile: float = 85.0,
    allow_sloped_ceiling: bool = True,
) -> tuple[float, dict[str, Any]]:
    """Estimate raw aligned ceiling Y height (unscaled units) with diagnostics.

    Returns `(raw_ceil_y, diagnostics_dict)`.
    """
    accepted_ceil_p90: list[float] = []
    accepted_ceil_med: list[float] = []
    accepted_frames: set[int] = set()
    tilted_obs: list[dict[str, Any]] = []
    rejected_tilted: int = 0
    wall_top_ys: list[float] = []
    wall_frames: set[int] = set()
    normal_angles_deg: list[float] = []

    for det in lifted_detections:
        pts = det.points_aligned
        if len(pts) < min_points:
            continue
        fi = int(getattr(det, "frame_idx", -1))
        if det.label == "ceiling":
            n_vec, med_y = _plane_normal_vec(pts)
            ny = abs(float(n_vec[1]))
            p85_y = float(np.percentile(pts[:, 1], 85))
            if med_y <= max(cam_y_med * 1.05, 0.10):
                rejected_tilted += 1
                continue
            if ny >= min_up_dot:
                accepted_ceil_med.append(med_y)
                accepted_ceil_p90.append(p85_y)
                accepted_frames.add(fi)
                normal_angles_deg.append(math.degrees(math.acos(min(1.0, ny))))
            else:
                tilted_obs.append({
                    "frame_idx": fi,
                    "normal": n_vec,
                    "ny": ny,
                    "med_y": med_y,
                    "p85_y": p85_y,
                    "p95_y": float(np.percentile(pts[:, 1], 95)),
                })
        elif det.label == "wall":
            wall_top_ys.append(float(np.percentile(pts[:, 1], 97)))
            wall_frames.add(fi)

    sloped_cluster: list[dict[str, Any]] = []
    if allow_sloped_ceiling and tilted_obs:
        sloped_cluster = _detect_sloped_ceiling_consensus(tilted_obs)
        if sloped_cluster:
            # Accept consistent multi-view sloped ceiling only when it is comparable to or dominant over flat planes
            sloped_ids = {id(o) for o in sloped_cluster}
            rejected_tilted += sum(1 for o in tilted_obs if id(o) not in sloped_ids)
        else:
            rejected_tilted += len(tilted_obs)
    else:
        rejected_tilted += len(tilted_obs)

    ceiling_type = "flat"
    if accepted_ceil_p90:
        raw_ceil = float(np.percentile(accepted_ceil_p90, ceil_percentile)) if len(accepted_ceil_p90) >= 3 else max(accepted_ceil_p90)
        method = "horizontal_plane_filtered_ceiling"
        fallback = False
        if sloped_cluster and len({o["frame_idx"] for o in sloped_cluster}) >= max(2, len(accepted_frames)):
            sloped_peak = float(np.percentile([o["p95_y"] for o in sloped_cluster], 85))
            if sloped_peak > raw_ceil:
                raw_ceil = sloped_peak
                method = "mixed_flat_and_sloped_ceiling"
                ceiling_type = "sloped_or_vaulted"
    elif sloped_cluster:
        raw_ceil = float(np.percentile([o["p95_y"] for o in sloped_cluster], 85))
        method = "sloped_ceiling_consensus"
        ceiling_type = "sloped_or_vaulted"
        fallback = False
        accepted_frames = {o["frame_idx"] for o in sloped_cluster}
        accepted_ceil_p90 = [o["p85_y"] for o in sloped_cluster]
        normal_angles_deg = [math.degrees(math.acos(min(1.0, o["ny"]))) for o in sloped_cluster]
    elif wall_top_ys:
        raw_ceil = float(np.percentile(wall_top_ys, 90))
        method = "wall_top_fallback"
        ceiling_type = "unobserved_fallback"
        fallback = True
    else:
        raw_ceil = max(cam_y_med * 1.7, 0.55)
        method = "camera_ratio_fallback"
        ceiling_type = "unobserved_fallback"
        fallback = True

    wall_upper = float(np.percentile(wall_top_ys, 92)) if wall_top_ys else None
    ceiling_wall_gap = (wall_upper - raw_ceil) if wall_upper is not None else None
    if wall_upper is not None and wall_upper > raw_ceil:
        raw_ceil = wall_upper
        method = f"{method}+wall_upper"

    disp_deg = float(np.std(normal_angles_deg)) if len(normal_angles_deg) >= 2 else 0.0
    confidence = "high" if (not fallback and len(accepted_frames) >= 3 and disp_deg <= 10.0) else (
        "medium" if (not fallback and len(accepted_frames) >= 2) else "low"
    )

    return float(raw_ceil), {
        "policy": "plane_filtered",
        "method": method,
        "ceiling_type": ceiling_type,
        "confidence": confidence,
        "fallback_used": fallback,
        "accepted_ceiling_planes": len(accepted_ceil_p90),
        "accepted_ceiling_views": len(accepted_frames),
        "sloped_ceiling_obs_count": len(sloped_cluster),
        "rejected_tilted_or_low_ceiling_obs": rejected_tilted,
        "wall_obs_count": len(wall_top_ys),
        "wall_views": len(wall_frames),
        "normal_dispersion_deg": round(disp_deg, 3),
        "wall_upper_minus_ceiling_raw": round(float(ceiling_wall_gap), 5) if ceiling_wall_gap is not None else None,
        "raw_ceiling_y": round(float(raw_ceil), 5),
        "raw_ceiling_spread": (
            round(float(np.max(accepted_ceil_p90) - np.min(accepted_ceil_p90)), 5)
            if len(accepted_ceil_p90) >= 2 else None
        ),
    }

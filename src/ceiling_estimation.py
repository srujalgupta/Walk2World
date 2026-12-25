"""Physics-grounded robust floor-to-ceiling height estimation (Phase 6).

Replaces naive per-mask median ceiling pooling (which biases downward when
ceiling masks lean into upper walls or suffer perspective curvature) with:
- Per-observation SVD plane fitting in leveled (+Y up) coordinates.
- Surface-normal horizontality gating (`|n_y| >= min_up_dot`) to reject
  wall-contaminated or severely distorted ceiling detections.
- Robust upper-consensus estimation across accepted horizontal ceiling planes,
  with explicit diagnostics & fallback explanation when ceiling visibility is
  partial or absent.

Never hardcodes universal ceiling heights or derives ceilings from furniture.
"""
from __future__ import annotations

from typing import Any

import numpy as np


def _plane_normal_y(pts: np.ndarray) -> tuple[float, float]:
    """Return `(abs_ny, median_y)` for a 3D point cloud via centered SVD."""
    center = np.mean(pts, axis=0)
    _, _, vt = np.linalg.svd(pts - center, full_matrices=False)
    normal = vt[-1]
    norm = float(np.linalg.norm(normal))
    if norm < 1e-8:
        return 0.0, float(np.median(pts[:, 1]))
    ny = abs(float(normal[1]) / norm)
    return ny, float(np.median(pts[:, 1]))


def estimate_robust_ceiling_y(
    lifted_detections: list[Any],
    cam_y_med: float,
    *,
    min_points: int = 80,
    min_up_dot: float = 0.85,
    ceil_percentile: float = 85.0,
) -> tuple[float, dict[str, Any]]:
    """Estimate raw aligned ceiling Y height (unscaled units) with diagnostics.

    Returns `(raw_ceil_y, diagnostics_dict)`.
    """
    accepted_ceil_p90: list[float] = []
    accepted_ceil_med: list[float] = []
    rejected_tilted: int = 0
    wall_top_ys: list[float] = []

    for det in lifted_detections:
        pts = det.points_aligned
        if len(pts) < min_points:
            continue
        if det.label == "ceiling":
            ny, med_y = _plane_normal_y(pts)
            p85_y = float(np.percentile(pts[:, 1], 85))
            if med_y <= max(cam_y_med * 1.05, 0.10):
                rejected_tilted += 1
                continue
            if ny >= min_up_dot:
                accepted_ceil_med.append(med_y)
                accepted_ceil_p90.append(p85_y)
            else:
                rejected_tilted += 1
        elif det.label == "wall":
            wall_top_ys.append(float(np.percentile(pts[:, 1], 97)))

    if accepted_ceil_p90:
        # Use upper-consensus of flat horizontal ceiling planes (p85 of per-plane p85)
        raw_ceil = float(np.percentile(accepted_ceil_p90, ceil_percentile)) if len(accepted_ceil_p90) >= 3 else max(accepted_ceil_p90)
        method = "horizontal_plane_filtered_ceiling"
        fallback = False
    elif wall_top_ys:
        raw_ceil = float(np.percentile(wall_top_ys, 90))
        method = "wall_top_fallback"
        fallback = True
    else:
        raw_ceil = max(cam_y_med * 1.7, 0.55)
        method = "camera_ratio_fallback"
        fallback = True

    if wall_top_ys:
        wall_upper = float(np.percentile(wall_top_ys, 92))
        if wall_upper > raw_ceil:
            raw_ceil = wall_upper
            method = f"{method}+wall_upper"

    return float(raw_ceil), {
        "policy": "plane_filtered",
        "method": method,
        "fallback_used": fallback,
        "accepted_ceiling_planes": len(accepted_ceil_p90),
        "rejected_tilted_or_low_ceiling_obs": rejected_tilted,
        "wall_obs_count": len(wall_top_ys),
        "raw_ceiling_y": round(float(raw_ceil), 5),
        "raw_ceiling_spread": (
            round(float(np.max(accepted_ceil_p90) - np.min(accepted_ceil_p90)), 5)
            if len(accepted_ceil_p90) >= 2 else None
        ),
    }

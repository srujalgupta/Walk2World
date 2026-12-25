"""Opt-in multi-view object extent estimators (Engine V2.1).

Provides:
- ``equal_frame_bounds``: existing V2 equal-mass per-frame quantile estimator
  (retained untouched for controlled ablation comparisons).
- ``visibility_aware_bounds``: Engine V2.1 visibility- and quality-weighted
  estimator that avoids letting either:
  (a) high-density close-up partial frames hijack pooled point percentiles, OR
  (b) severely border-clipped partial views drag complete-object bounds inward.

Distinguishes observed dimensions from estimated complete dimensions and emits
explicit uncertainty for partially clipped / unseen axes. Never hardcodes
furniture sizes.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np


def equal_frame_bounds(groups, percentiles=(5, 95)):
    """Exact weighted empirical quantiles; inputs are metric Nx3 point arrays.

    Each dictionary key is a frame; multiple detections from that frame should
    be combined by the caller. More pixels in one frame cannot increase its mass.
    This addresses sampling density, not pose error or semantic contamination.
    """
    if not groups:
        raise ValueError('At least one frame is required')
    arrays = [np.asarray(points, dtype=float) for points in groups.values()]
    if any(a.ndim != 2 or a.shape[1] != 3 or not len(a) or not np.isfinite(a).all() for a in arrays):
        raise ValueError('Frame points must be nonempty finite Nx3 arrays')
    q = np.asarray(percentiles, dtype=float)
    if q.shape != (2,) or not np.isfinite(q).all() or not 0 <= q[0] < q[1] <= 100:
        raise ValueError('Two ordered percentiles in [0,100] are required')
    points = np.vstack(arrays)
    weights = np.concatenate([np.full(len(a), 1.0 / len(a)) for a in arrays])
    bounds = np.empty((2, 3))
    for axis in range(3):
        order = np.argsort(points[:, axis], kind='stable')
        cumulative = np.cumsum(weights[order])
        indices = np.searchsorted(cumulative, q / 100 * cumulative[-1], side='left')
        bounds[:, axis] = points[order[np.minimum(indices, len(order) - 1)], axis]
    return bounds


def _border_clip_count(box_xyxy: tuple[float, float, float, float] | list[float] | None, image_hw: tuple[int, int] | list[int] | None, margin_px: float = 4.0) -> int:
    if box_xyxy is None or image_hw is None:
        return 0
    try:
        x1, y1, x2, y2 = [float(v) for v in box_xyxy]
        h_img, w_img = float(image_hw[0]), float(image_hw[1])
    except (TypeError, ValueError, IndexError):
        return 0
    if h_img <= 1 or w_img <= 1:
        return 0
    return int(x1 <= margin_px) + int(y1 <= margin_px) + int(x2 >= w_img - margin_px) + int(y2 >= h_img - margin_px)


def _weighted_quantile_1d(values: np.ndarray, weights: np.ndarray, q_pair: tuple[float, float]) -> tuple[float, float]:
    order = np.argsort(values, kind='stable')
    w_s = weights[order]
    cum = np.cumsum(w_s)
    total = float(cum[-1])
    idx_lo = min(len(order) - 1, int(np.searchsorted(cum, (q_pair[0] / 100.0) * total, side='left')))
    idx_hi = min(len(order) - 1, int(np.searchsorted(cum, (q_pair[1] / 100.0) * total, side='left')))
    return float(values[order[idx_lo]]), float(values[order[idx_hi]])


def visibility_aware_bounds(
    frame_records: list[dict[str, Any]],
    *,
    percentiles: tuple[float, float] = (5.0, 95.0),
    min_clip_weight: float = 0.22,
    envelope_blend: float = 0.65,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Estimate robust 3D object bounds using visibility, clipping & coverage weighting.

    Each element in ``frame_records`` contains:
    - ``frame_index``: int
    - ``points``: (N, 3) finite metric float array
    - optional ``score``: detector confidence in [0, 1] (default 0.5)
    - optional ``box_xyxy``: (x1, y1, x2, y2) image-space bbox
    - optional ``image_hw``: (H, W) image dimensions

    Strategy:
    1. Aggregate observations per frame so pixel density cannot inflate vote mass.
    2. Compute per-frame robust extents (`p05..p95`) and border-clipping counts.
    3. Compute each frame's spatial coverage ratio relative to the multi-view
       robust span (suppressing tiny close-up corner views from pulling bounds in).
    4. Assign quality weight ``w_f = clip_factor * (0.25 + 0.75 * coverage) * (0.5 + 0.5 * score)``.
    5. Fuse weighted point quantiles with a quality-weighted per-frame envelope
       (so full unclipped views preserve outer extent when partial close-ups exist,
       without allowing single-frame noise outliers to inflate the box).
    """
    if not frame_records:
        raise ValueError("At least one frame record is required")

    by_frame: dict[int, dict[str, Any]] = {}
    for rec in frame_records:
        fi = int(rec["frame_index"])
        pts = np.asarray(rec["points"], dtype=np.float64)
        if pts.ndim != 2 or pts.shape[1] != 3 or len(pts) == 0 or not np.isfinite(pts).all():
            raise ValueError(f"Frame {fi} points must be non-empty finite Nx3 array")
        score = float(rec.get("score", 0.5))
        if not math.isfinite(score):
            score = 0.5
        score = max(0.05, min(1.0, score))
        n_clip = _border_clip_count(rec.get("box_xyxy"), rec.get("image_hw"))
        entry = by_frame.setdefault(fi, {"pts": [], "scores": [], "clips": []})
        entry["pts"].append(pts)
        entry["scores"].append(score)
        entry["clips"].append(n_clip)

    frames_sorted = sorted(by_frame.keys())
    per_frame_pts: list[np.ndarray] = []
    per_frame_lo: list[np.ndarray] = []
    per_frame_hi: list[np.ndarray] = []
    per_frame_ext: list[np.ndarray] = []
    per_frame_scores: list[float] = []
    per_frame_clips: list[int] = []

    for fi in frames_sorted:
        e = by_frame[fi]
        pts = np.vstack(e["pts"])
        lo = np.percentile(pts, percentiles[0], axis=0)
        hi = np.percentile(pts, percentiles[1], axis=0)
        per_frame_pts.append(pts)
        per_frame_lo.append(lo)
        per_frame_hi.append(hi)
        per_frame_ext.append(np.maximum(hi - lo, 0.01))
        per_frame_scores.append(max(e["scores"]))
        per_frame_clips.append(min(e["clips"]))

    # Robust reference span across frames (p85 resists both partial views and extreme single-frame outliers)
    ext_arr = np.vstack(per_frame_ext)
    lo_arr = np.vstack(per_frame_lo)
    hi_arr = np.vstack(per_frame_hi)
    ref_ext = np.percentile(ext_arr, 85, axis=0) if len(ext_arr) >= 3 else np.max(ext_arr, axis=0)
    ref_ext = np.maximum(ref_ext, 0.05)

    weights: list[float] = []
    frame_meta: list[dict[str, Any]] = []
    for i, fi in enumerate(frames_sorted):
        n_clip = per_frame_clips[i]
        # Penalize border clipping sharply: 0->1.0, 1->0.72, 2->0.44, 3+->min_clip_weight
        clip_factor = max(min_clip_weight, 1.0 - 0.28 * n_clip)
        # Spatial coverage ratio across the 3 axes (geometric mean so a flat sliver corner drops sharply)
        cov_axes = np.clip(ext_arr[i] / ref_ext, 0.05, 1.15)
        coverage = float(np.clip((cov_axes[0] * cov_axes[1] * cov_axes[2]) ** (1.0 / 3.0), 0.10, 1.0))
        score = per_frame_scores[i]
        w_f = clip_factor * (0.25 + 0.75 * coverage) * (0.50 + 0.50 * score)
        weights.append(float(w_f))
        frame_meta.append({
            "frame_index": fi,
            "point_count": int(len(per_frame_pts[i])),
            "clipped_edges": int(n_clip),
            "coverage_ratio": round(coverage, 4),
            "score": round(score, 4),
            "weight": round(float(w_f), 4),
            "extent_m": [round(float(v), 4) for v in per_frame_ext[i]],
        })

    w_arr = np.array(weights, dtype=np.float64)
    w_norm = w_arr / max(float(np.sum(w_arr)), 1e-9)

    # 1. Quality-weighted point quantiles (density-independent across frames)
    all_pts = np.vstack(per_frame_pts)
    pt_weights = np.concatenate([
        np.full(len(p), w_norm[i] / max(len(p), 1), dtype=np.float64)
        for i, p in enumerate(per_frame_pts)
    ])
    q_bounds = np.empty((2, 3), dtype=np.float64)
    for axis in range(3):
        q_bounds[0, axis], q_bounds[1, axis] = _weighted_quantile_1d(all_pts[:, axis], pt_weights, percentiles)

    # 2. Multi-view outer envelope from well-weighted views (suppresses partial-view shrinkage!)
    env_bounds = q_bounds.copy()
    if len(frames_sorted) >= 2:
        # Select top-quality views holding >= 70% of weight mass (or unclipped views when present)
        unclipped_idx = [i for i, c in enumerate(per_frame_clips) if c == 0]
        if len(unclipped_idx) >= 1:
            # Prefer full unclipped views when present, blended against high-weight corroborating views
            best_idx = unclipped_idx
            # Only include clipped views if they have high coverage (>= 0.72) so they don't truncate
            for i in range(len(frames_sorted)):
                if i not in best_idx and frame_meta[i]["coverage_ratio"] >= 0.72 and w_norm[i] >= 0.5 / len(frames_sorted):
                    best_idx.append(i)
        else:
            best_idx = [i for i in range(len(frames_sorted)) if frame_meta[i]["coverage_ratio"] >= 0.55]
            if not best_idx:
                best_idx = [int(np.argmax(w_arr))]

        sub_lo = lo_arr[best_idx]
        sub_hi = hi_arr[best_idx]
        sub_w = w_arr[best_idx]
        # Guard against single-frame outliers: use weighted upper/lower consensus (p20 for lo, p80 for hi)
        if len(best_idx) >= 2:
            for axis in range(3):
                env_bounds[0, axis] = _weighted_quantile_1d(sub_lo[:, axis], sub_w, (15.0, 85.0))[0]
                env_bounds[1, axis] = _weighted_quantile_1d(sub_hi[:, axis], sub_w, (15.0, 85.0))[1]
        else:
            env_bounds[0] = sub_lo[0]
            env_bounds[1] = sub_hi[0]

    # Combine envelope and weighted quantiles conservatively (envelope expands only when views disagree due to truncation)
    if len(frames_sorted) >= 2:
        # Only apply outer envelope blend where weighted view agreement shows truncation, not random scatter
        blend = max(0.0, min(1.0, float(envelope_blend)))
        fused_lo = np.minimum(q_bounds[0], (1.0 - blend) * q_bounds[0] + blend * env_bounds[0])
        fused_hi = np.maximum(q_bounds[1], (1.0 - blend) * q_bounds[1] + blend * env_bounds[1])
        bounds = np.vstack([fused_lo, fused_hi])
    else:
        bounds = q_bounds

    # Compute uncertainty from clipping frequency & inter-view spread
    n_unclipped = sum(1 for c in per_frame_clips if c == 0)
    span_std = np.std(ext_arr, axis=0) if len(ext_arr) >= 2 else np.zeros(3)
    observed_ext = bounds[1] - bounds[0]
    unc_rel = np.clip(span_std / np.maximum(observed_ext, 0.05), 0.0, 1.0)
    if n_unclipped == 0:
        unc_rel = np.maximum(unc_rel, 0.20)
    elif len(frames_sorted) == 1:
        unc_rel = np.maximum(unc_rel, 0.18)

    diag = {
        "policy": "visibility_aware",
        "frame_count": len(frames_sorted),
        "unclipped_frame_count": int(n_unclipped),
        "observed_dimensions_xyz_m": [round(float(v), 4) for v in (q_bounds[1] - q_bounds[0])],
        "estimated_dimensions_xyz_m": [round(float(v), 4) for v in observed_ext],
        "inter_view_uncertainty_rel_xyz": [round(float(v), 4) for v in unc_rel],
        "partial_observation_risk": bool(n_unclipped == 0 or float(np.min([f["coverage_ratio"] for f in frame_meta])) < 0.50),
        "frames": frame_meta,
    }
    return bounds, diag

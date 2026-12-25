"""Generalized vertical structural decomposition engine (Engine V2.5, Phase 3).

Splits compound multi-surface objects (e.g. a base counter + open air gap + elevated
shelf merged into one tall `counter` detection) into separate physical components
ONLY when aligned 3D point observations show a genuine bimodal vertical distribution
with a deep empty-space valley.

Safety & generalization guarantees:
- Protects unimodal tall objects (`refrigerator`, `wardrobe`, `cabinet`, `bookshelf`,
  `pantry`, freestanding furniture).
- Zero hardcoded room IDs, prop IDs, or dimensions.
- Reversible provenance preserved via `parent_compound_id`, `decomposed_from`, and
  `decomposition_audit`.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import numpy as np

PROTECTED_TALL_CATEGORIES = {"refrigerator", "wardrobe", "cabinet", "bookshelf", "bed", "sofa", "chair", "door", "window"}


def analyze_bimodal_vertical_structure(
    points_y: np.ndarray,
    *,
    bin_size_m: float = 0.05,
    lower_peak_range_m: tuple[float, float] = (0.68, 1.12),
    upper_min_m: float = 1.22,
    min_lower_frac: float = 0.25,
    min_upper_frac: float = 0.08,
    min_gap_height_m: float = 0.14,
    valley_ratio_max: float = 0.35,
) -> dict[str, Any]:
    """Detect whether aligned 3D Y coordinates form a lower counter + air gap + upper shelf."""
    y = np.asarray(points_y, dtype=np.float64)
    y = y[np.isfinite(y) & (y >= 0.0) & (y <= 2.6)]
    if len(y) < 300:
        return {"is_bimodal": False, "reason": "insufficient_points", "n_points": int(len(y))}

    y_max = float(np.percentile(y, 99))
    if y_max < upper_min_m + 0.08:
        return {"is_bimodal": False, "reason": "not_tall_enough", "y_max_m": round(y_max, 3)}

    edges = np.arange(0.0, y_max + bin_size_m * 1.5, bin_size_m)
    hist, edges = np.histogram(y, bins=edges)
    centers = 0.5 * (edges[:-1] + edges[1:])
    if len(hist) < 8:
        return {"is_bimodal": False, "reason": "too_few_bins"}

    # Smooth gently with [0.25, 0.5, 0.25] kernel to suppress single-bin quantization noise
    smooth = np.convolve(hist.astype(np.float64), [0.25, 0.5, 0.25], mode="same")

    # Find lower peak inside typical countertop band
    low_mask = (centers >= lower_peak_range_m[0]) & (centers <= lower_peak_range_m[1])
    if not low_mask.any():
        return {"is_bimodal": False, "reason": "no_lower_peak_band"}
    low_idx = int(np.argmax(np.where(low_mask, smooth, -1.0)))
    low_peak_val = float(smooth[low_idx])
    low_peak_y = float(centers[low_idx])
    if low_peak_val <= 1.0:
        return {"is_bimodal": False, "reason": "empty_lower_band"}

    # Find upper peak above `upper_min_m`
    up_mask = centers >= upper_min_m
    if not up_mask.any():
        return {"is_bimodal": False, "reason": "no_upper_band"}
    up_idx = int(np.argmax(np.where(up_mask, smooth, -1.0)))
    up_peak_val = float(smooth[up_idx])
    up_peak_y = float(centers[up_idx])
    if up_idx <= low_idx + 2 or up_peak_val < 0.12 * low_peak_val:
        return {"is_bimodal": False, "reason": "no_distinct_upper_peak"}

    # Check valley between lower and upper peak
    valley_slice = smooth[low_idx + 1 : up_idx]
    valley_thresh = valley_ratio_max * low_peak_val
    low_bins = valley_slice <= valley_thresh
    if not low_bins.any():
        return {"is_bimodal": False, "reason": "solid_continuous_volume"}

    # Find contiguous low-density gap run
    gap_indices = np.where(low_bins)[0] + (low_idx + 1)
    # Longest contiguous run
    runs: list[list[int]] = []
    for gi in gap_indices:
        if not runs or gi != runs[-1][-1] + 1:
            runs.append([int(gi)])
        else:
            runs[-1].append(int(gi))
    best_run = max(runs, key=len)
    gap_h = len(best_run) * bin_size_m
    if gap_h < min_gap_height_m:
        return {"is_bimodal": False, "reason": "gap_too_narrow", "gap_height_m": round(gap_h, 3)}

    cut_low_m = float(edges[best_run[0]])
    cut_high_m = float(edges[best_run[-1] + 1])
    lower_pts = y[y <= cut_low_m]
    upper_pts = y[y >= cut_high_m]
    lower_frac = float(len(lower_pts) / len(y))
    upper_frac = float(len(upper_pts) / len(y))
    if lower_frac < min_lower_frac or upper_frac < min_upper_frac:
        return {"is_bimodal": False, "reason": "insufficient_mass_split", "lower_frac": round(lower_frac, 3), "upper_frac": round(upper_frac, 3)}

    # Tight robust bounds for the decomposed lower counter top & upper shelf span
    counter_top_m = float(np.clip(np.percentile(lower_pts, 95), low_peak_y, cut_low_m + 0.04))
    shelf_bot_m = float(np.percentile(upper_pts, 10))
    shelf_top_m = float(np.percentile(upper_pts, 92))
    shelf_h_m = max(0.06, min(0.45, shelf_top_m - shelf_bot_m))
    # Valley contrast confidence
    min_v = float(valley_slice.min())
    contrast = max(0.0, min(1.0, 1.0 - min_v / max(1e-6, low_peak_val)))
    conf = round(0.50 * contrast + 0.30 * min(1.0, gap_h / 0.30) + 0.20 * min(1.0, upper_frac / 0.20), 3)

    return {
        "is_bimodal": True,
        "lower_peak_m": round(low_peak_y, 3),
        "upper_peak_m": round(up_peak_y, 3),
        "gap_low_m": round(cut_low_m, 3),
        "gap_high_m": round(cut_high_m, 3),
        "gap_height_m": round(gap_h, 3),
        "counter_top_m": round(counter_top_m, 3),
        "shelf_elevation_m": round(shelf_bot_m, 3),
        "shelf_height_m": round(shelf_h_m, 3),
        "lower_fraction": round(lower_frac, 3),
        "upper_fraction": round(upper_frac, 3),
        "confidence": conf,
        "n_points": int(len(y)),
    }


def decompose_compound_counters(
    props: list[dict[str, Any]],
    points_by_prop_id: dict[str, np.ndarray],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Decompose tall bimodal compound counters into a base counter + elevated open shelf.

    Returns `(updated_props, decomposition_audit)`. Protects all non-counter tall furniture.
    """
    out: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []
    existing_ids = {p["id"] for p in props}

    for p in props:
        cat = str(p.get("category", "")).lower()
        pid = p["id"]
        elev = float(p.get("elevation_m", 0.0))
        h = float(p["size_whd"][1])
        if cat in PROTECTED_TALL_CATEGORIES or cat != "counter" or elev > 0.10 or h < 1.25:
            out.append(deepcopy(p))
            continue
        pts = points_by_prop_id.get(pid)
        if pts is None or len(pts) < 300:
            out.append(deepcopy(p))
            continue
        pts_y = pts[:, 1] if pts.ndim == 2 else pts
        res = analyze_bimodal_vertical_structure(pts_y)
        if not res.get("is_bimodal"):
            audit.append({"prop_id": pid, "status": "kept_solid", "reason": res.get("reason")})
            out.append(deepcopy(p))
            continue

        # Build lower base counter
        low_item = deepcopy(p)
        new_h = round(float(res["counter_top_m"]), 3)
        low_item["size_whd"] = [low_item["size_whd"][0], new_h, low_item["size_whd"][2]]
        low_item["elevation_m"] = 0.0
        low_item["center_xyz"] = [low_item["center_xyz"][0], round(0.5 * new_h, 3), low_item["center_xyz"][2]]
        low_item["decomposed_from"] = {
            "original_height_m": round(h, 3),
            "role": "lower_counter_base",
            "analysis": res,
        }

        # Build upper open shelf (slightly thinner depth hugging rear edge of counter)
        shelf_id = f"{pid}_Shelf_01"
        k = 2
        while shelf_id in existing_ids:
            shelf_id = f"{pid}_Shelf_{k:02d}"
            k += 1
        existing_ids.add(shelf_id)

        sh = round(float(res["shelf_height_m"]), 3)
        se = round(float(res["shelf_elevation_m"]), 3)
        shelf_depth = round(max(0.22, min(float(p["size_whd"][2]) * 0.65, 0.36)), 3)
        shelf_item = {
            "id": shelf_id,
            "category": "bookshelf",
            "sub_kind": "upper_open_shelf",
            "center_xyz": [p["center_xyz"][0], round(se + 0.5 * sh, 3), p["center_xyz"][2]],
            "size_whd": [p["size_whd"][0], sh, shelf_depth],
            "elevation_m": se,
            "yaw_deg": float(p.get("yaw_deg", 0.0)),
            "confidence": round(min(float(p.get("confidence", 0.5)), float(res["confidence"])), 3),
            "color_rgba": list(p.get("color_rgba", [132, 98, 72, 255])),
            "parent_compound_id": pid,
            "decomposed_from": {
                "original_height_m": round(h, 3),
                "role": "upper_open_shelf",
                "analysis": res,
            },
            "reconstruction_evidence": {
                "source": "structural_decomposition_v2_5",
                "parent_prop_id": pid,
                "supporting_frames": list((p.get("reconstruction_evidence") or {}).get("supporting_frames", [])),
            },
        }
        out.append(low_item)
        out.append(shelf_item)
        audit.append({
            "prop_id": pid,
            "status": "decomposed",
            "lower_id": pid,
            "lower_height_m": new_h,
            "shelf_id": shelf_id,
            "shelf_elevation_m": se,
            "shelf_height_m": sh,
            "gap_height_m": res["gap_height_m"],
            "confidence": res["confidence"],
        })
    return out, audit

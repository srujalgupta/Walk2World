"""Robust multi-cue metric scale calibration with independent evidence deduplication.

Provides:
- Deduplication of correlated multi-view observations into independent cues.
- Weighted median estimation with MAD-based outlier flagging.
- Scale spread / uncertainty / conflict reporting (never treating inferred cues
  as physically measured ground truth).
- Multi-reference manual calibration from one or more user-measured lengths
  (e.g. door clear height/width, room length/width, arbitrary distance).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass(frozen=True)
class ScaleCue:
    """One independent metric scale estimate in meters per raw model unit."""
    cue_id: str
    kind: str  # e.g. 'door_height', 'door_width', 'ceiling_height', 'counter_height', 'refrigerator_height', 'camera_height', 'manual_reference'
    scale_m_per_unit: float
    weight: float = 1.0
    confidence: float = 1.0
    physically_measured: bool = False
    supporting_ids: tuple[str, ...] = field(default_factory=tuple)
    note: str = ""


def weighted_median(values: np.ndarray, weights: np.ndarray) -> float:
    """Exact weighted median for strictly positive finite weights."""
    v = np.asarray(values, dtype=np.float64)
    w = np.asarray(weights, dtype=np.float64)
    if v.ndim != 1 or w.ndim != 1 or len(v) != len(w) or len(v) == 0:
        raise ValueError("values and weights must be non-empty 1D arrays of equal length")
    if not (np.isfinite(v).all() and np.isfinite(w).all()) or np.any(w <= 0):
        raise ValueError("values and weights must be finite with positive weights")
    order = np.argsort(v)
    v_s = v[order]
    w_s = w[order]
    cum = np.cumsum(w_s) / np.sum(w_s)
    idx = int(np.searchsorted(cum, 0.5, side="left"))
    idx = min(idx, len(v_s) - 1)
    # Exact tie handling when cumulative weight lands precisely on 0.5
    if abs(cum[idx] - 0.5) <= 1e-12 and idx + 1 < len(v_s):
        return float(0.5 * (v_s[idx] + v_s[idx + 1]))
    return float(v_s[idx])


def deduplicate_correlated_cues(
    cues: list[ScaleCue],
    *,
    relative_tol: float = 0.08,
) -> list[ScaleCue]:
    """Merge correlated cues sharing the same kind and similar scale value.

    Prevents N video frames of the exact same physical door from counting as N
    independent metric measurements during multi-cue aggregation.
    """
    valid = [c for c in cues if math.isfinite(c.scale_m_per_unit) and c.scale_m_per_unit > 0 and c.weight > 0]
    if not valid:
        return []

    by_kind: dict[str, list[ScaleCue]] = {}
    for c in valid:
        by_kind.setdefault(c.kind, []).append(c)

    deduped: list[ScaleCue] = []
    for kind, group in by_kind.items():
        if kind == "manual_reference":
            # Distinct user-provided physical references remain independent
            deduped.extend(group)
            continue
        ordered = sorted(group, key=lambda c: c.scale_m_per_unit)
        clusters: list[list[ScaleCue]] = []
        for c in ordered:
            if clusters:
                anchor = float(np.median([x.scale_m_per_unit for x in clusters[-1]]))
                if abs(c.scale_m_per_unit - anchor) / max(anchor, 1e-9) <= relative_tol:
                    clusters[-1].append(c)
                    continue
            clusters.append([c])
        for idx, cl in enumerate(clusters):
            if len(cl) == 1:
                deduped.append(cl[0])
            else:
                vals = np.array([x.scale_m_per_unit for x in cl], dtype=np.float64)
                ws = np.array([x.weight * max(x.confidence, 0.1) for x in cl], dtype=np.float64)
                sup = tuple(sorted({sid for x in cl for sid in (x.supporting_ids or (x.cue_id,))}))
                # Combined weight capped below linear sum to avoid inflating repeated views
                comb_weight = max(x.weight for x in cl) * min(1.5, 1.0 + 0.15 * (len(cl) - 1))
                deduped.append(ScaleCue(
                    cue_id=f"{kind}_cluster_{idx}",
                    kind=kind,
                    scale_m_per_unit=weighted_median(vals, ws),
                    weight=round(float(comb_weight), 4),
                    confidence=round(float(max(x.confidence for x in cl)), 4),
                    physically_measured=any(x.physically_measured for x in cl),
                    supporting_ids=sup,
                    note=f"merged_{len(cl)}_correlated_observations",
                ))
    return deduped


def estimate_robust_scale(
    cues: list[ScaleCue],
    *,
    outlier_rel_threshold: float = 0.22,
    conflict_rel_threshold: float = 0.18,
    deduplicate: bool = True,
) -> dict[str, Any]:
    """Compute weighted-median metric scale with MAD outlier rejection & conflict diagnostics.

    Always distinguishes physically measured references from heuristic priors.
    """
    independent = deduplicate_correlated_cues(cues) if deduplicate else [
        c for c in cues if math.isfinite(c.scale_m_per_unit) and c.scale_m_per_unit > 0 and c.weight > 0
    ]
    if not independent:
        return {
            "status": "unavailable",
            "scale_m_per_unit": None,
            "physically_measured": False,
            "independent_cue_count": 0,
            "conflict_detected": False,
            "relative_spread": None,
            "outlier_cue_ids": [],
            "cues": [],
        }

    # If physically measured user references exist, they strictly dominate heuristic priors
    measured = [c for c in independent if c.physically_measured]
    pool = measured if measured else independent

    vals = np.array([c.scale_m_per_unit for c in pool], dtype=np.float64)
    ws = np.array([c.weight * max(c.confidence, 0.1) for c in pool], dtype=np.float64)
    initial_med = weighted_median(vals, ws)

    # Outlier detection against initial weighted median (only when >= 3 independent cues)
    outlier_ids: list[str] = []
    inlier_idx: list[int] = []
    if len(pool) >= 3:
        rel_devs = np.abs(vals - initial_med) / max(initial_med, 1e-9)
        mad = float(np.median(rel_devs))
        thr = max(outlier_rel_threshold, 3.0 * mad)
        for i, c in enumerate(pool):
            if rel_devs[i] > thr and not c.physically_measured:
                outlier_ids.append(c.cue_id)
            else:
                inlier_idx.append(i)
        if not inlier_idx:
            inlier_idx = list(range(len(pool)))
            outlier_ids = []
    else:
        inlier_idx = list(range(len(pool)))

    in_vals = vals[inlier_idx]
    in_ws = ws[inlier_idx]
    final_scale = weighted_median(in_vals, in_ws)

    # Relative spread (IQR / median or range / median for 2 cues)
    if len(in_vals) >= 3:
        q25, q75 = np.percentile(in_vals, [25, 75])
        rel_spread = float((q75 - q25) / max(final_scale, 1e-9))
    elif len(in_vals) == 2:
        rel_spread = float((np.max(in_vals) - np.min(in_vals)) / max(final_scale, 1e-9))
    else:
        rel_spread = None

    conflict = bool(rel_spread is not None and rel_spread > conflict_rel_threshold)
    if measured:
        status = "physically_calibrated_with_conflict" if conflict else "physically_calibrated"
    elif len(in_vals) >= 2 and not conflict:
        status = "multi_cue_consistent"
    elif conflict:
        status = "conflicting_cues_review_required"
    else:
        status = "single_cue_unconfirmed"

    return {
        "status": status,
        "scale_m_per_unit": float(final_scale),
        "physically_measured": bool(measured),
        "independent_cue_count": len(pool),
        "inlier_cue_count": len(in_vals),
        "conflict_detected": conflict,
        "relative_spread": round(rel_spread, 5) if rel_spread is not None else None,
        "uncertainty_rel_1sigma": round(float(rel_spread * 0.7413), 5) if rel_spread is not None else None,
        "outlier_cue_ids": outlier_ids,
        "cues": [
            {
                "cue_id": c.cue_id,
                "kind": c.kind,
                "scale_m_per_unit": round(c.scale_m_per_unit, 6),
                "weight": c.weight,
                "confidence": c.confidence,
                "physically_measured": c.physically_measured,
                "supporting_ids": list(c.supporting_ids),
                "inlier": c.cue_id not in outlier_ids,
                "note": c.note,
            }
            for c in pool
        ],
    }


def calibrate_from_references(references: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute metric scale from 1+ explicit user-measured physical references.

    Each entry expects:
      - `id`: str
      - `kind`: str (e.g. 'door_height', 'door_width', 'room_length', 'distance')
      - `measured_m`: positive float (true tape-measured length in metres)
      - `raw_units`: positive float (corresponding unscaled length in model units)
      - optional `weight`: positive float (default 1.0)
    Returns robust weighted-median scale plus per-reference residual error (m).
    """
    cues: list[ScaleCue] = []
    parsed: list[dict[str, Any]] = []
    for ref in references:
        rid = str(ref.get("id", "ref"))
        measured_m = float(ref["measured_m"])
        raw_units = float(ref["raw_units"])
        weight = float(ref.get("weight", 1.0))
        if not (math.isfinite(measured_m) and math.isfinite(raw_units) and math.isfinite(weight)):
            raise ValueError(f"Non-finite calibration reference: {rid}")
        if measured_m <= 0 or raw_units <= 0 or weight <= 0:
            raise ValueError(f"Calibration reference values must be positive: {rid}")
        sc = measured_m / raw_units
        cues.append(ScaleCue(
            cue_id=rid,
            kind="manual_reference",
            scale_m_per_unit=sc,
            weight=weight,
            confidence=1.0,
            physically_measured=True,
            supporting_ids=(rid,),
            note=str(ref.get("kind", "distance")),
        ))
        parsed.append({"id": rid, "measured_m": measured_m, "raw_units": raw_units, "scale": sc})

    res = estimate_robust_scale(cues, deduplicate=False)
    scale = res["scale_m_per_unit"]
    residuals = []
    for item in parsed:
        pred_m = item["raw_units"] * scale
        err_m = pred_m - item["measured_m"]
        residuals.append({
            "id": item["id"],
            "measured_m": round(item["measured_m"], 4),
            "predicted_m": round(pred_m, 4),
            "error_m": round(err_m, 4),
            "relative_error": round(err_m / item["measured_m"], 5),
        })
    res["residuals"] = residuals
    res["max_abs_error_m"] = round(max(abs(r["error_m"]) for r in residuals), 4) if residuals else None
    return res

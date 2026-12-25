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
class PriorDistribution:
    """Uncertain statistical prior distribution for an indoor reference dimension (meters).

    NOTE: These values are unvalidated heuristic engineering priors reflecting
    broad cross-building ranges — NOT scientifically established population
    distributions or fixed universal constants.
    """
    kind: str
    mean_m: float
    std_m: float
    p10_m: float
    p90_m: float
    note: str = ""
    origin: str = "heuristic_engineering_prior_unvalidated"

    @property
    def rel_std(self) -> float:
        return self.std_m / max(self.mean_m, 1e-9)


# Broad cross-building statistical priors (never treated as exact truth).
PRIOR_DISTRIBUTIONS: dict[str, PriorDistribution] = {
    "door_height": PriorDistribution("door_height", 2.04, 0.12, 1.90, 2.18, "Interior/exterior doors vary by region & building era"),
    "door_width": PriorDistribution("door_width", 0.82, 0.11, 0.68, 0.96, "Closet/bath doors narrower; main/double doors wider"),
    "ceiling_height": PriorDistribution("ceiling_height", 2.65, 0.35, 2.30, 3.20, "Low residential to tall commercial/loft ceilings"),
    "counter_height": PriorDistribution("counter_height", 0.89, 0.05, 0.82, 0.95, "Kitchen/work counters relatively ergonomic across homes"),
    "refrigerator_height": PriorDistribution("refrigerator_height", 1.70, 0.16, 1.48, 1.90, "Compact to French-door refrigerators vary widely"),
    "desk_height": PriorDistribution("desk_height", 0.74, 0.05, 0.68, 0.80, "Standard seated desks cluster near 0.72-0.76 m"),
    "dining_table_height": PriorDistribution("dining_table_height", 0.75, 0.05, 0.69, 0.80, "Standard dining tables cluster near 0.73-0.78 m"),
    "bed_length": PriorDistribution("bed_length", 2.00, 0.14, 1.85, 2.16, "Twin/single/queen/king lengths vary across regions"),
    "bed_width": PriorDistribution("bed_width", 1.45, 0.30, 0.95, 1.85, "Very wide variance from single to king beds"),
    "sofa_depth": PriorDistribution("sofa_depth", 0.90, 0.12, 0.75, 1.08, "Sofa profiles vary substantially"),
    "camera_eye_height": PriorDistribution("camera_eye_height", 1.45, 0.25, 1.10, 1.75, "Handheld operator height & posture vary greatly"),
}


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
    prior_rel_std: float | None = None


def prior_scale_cue(
    cue_id: str,
    kind: str,
    raw_extent_units: float,
    *,
    confidence: float = 0.7,
    prior: PriorDistribution | None = None,
    supporting_ids: tuple[str, ...] = (),
    note: str = "",
) -> ScaleCue:
    """Build a heuristic `ScaleCue` from an uncertain statistical prior distribution."""
    if not math.isfinite(raw_extent_units) or raw_extent_units <= 0.0:
        raise ValueError(f"raw_extent_units must be positive finite for {cue_id}")
    dist = prior if prior is not None else PRIOR_DISTRIBUTIONS.get(kind)
    if dist is None:
        raise ValueError(f"Unknown prior distribution kind: {kind!r}")
    # Inverse-variance weighting: tighter priors carry higher natural weight, broad priors lower weight
    rel_std = dist.rel_std
    inv_var_weight = min(2.5, max(0.2, 1.0 / (1.0 + (rel_std / 0.08) ** 2)))
    return ScaleCue(
        cue_id=cue_id,
        kind=kind,
        scale_m_per_unit=dist.mean_m / raw_extent_units,
        weight=round(float(inv_var_weight), 4),
        confidence=float(max(0.05, min(1.0, confidence))),
        physically_measured=False,
        supporting_ids=supporting_ids or (cue_id,),
        note=note or f"prior={dist.mean_m:.2f}±{dist.std_m:.2f}m",
        prior_rel_std=round(float(rel_std), 4),
    )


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
                prior_stds = [x.prior_rel_std for x in cl if x.prior_rel_std is not None]
                deduped.append(ScaleCue(
                    cue_id=f"{kind}_cluster_{idx}",
                    kind=kind,
                    scale_m_per_unit=weighted_median(vals, ws),
                    weight=round(float(comb_weight), 4),
                    confidence=round(float(max(x.confidence for x in cl)), 4),
                    physically_measured=any(x.physically_measured for x in cl),
                    supporting_ids=sup,
                    note=f"merged_{len(cl)}_correlated_observations",
                    prior_rel_std=round(float(min(prior_stds)), 4) if prior_stds else None,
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


def estimate_statistical_scale_fusion(
    cues: list[ScaleCue],
    *,
    outlier_rel_threshold: float = 0.25,
    conflict_rel_threshold: float = 0.18,
    deduplicate: bool = True,
) -> dict[str, Any]:
    """Fuse independent statistical-prior cues and emit calibrated uncertainty bounds.

    Never claims exact physical scale when evidence comes only from heuristic
    priors, single cues, or conflicting observations.
    """
    base = estimate_robust_scale(
        cues,
        outlier_rel_threshold=outlier_rel_threshold,
        conflict_rel_threshold=conflict_rel_threshold,
        deduplicate=deduplicate,
    )
    scale = base["scale_m_per_unit"]
    if scale is None:
        base.update(
            scale_ci90_low=None,
            scale_ci90_high=None,
            confidence_level="unverified",
            limitations=["No usable scale cues were detected in the video."],
        )
        return base

    # Combine empirical spread across independent cues with propagated prior variance
    independent_cues = base["cues"]
    inlier_cues = [c for c in independent_cues if c.get("inlier", True)]
    prior_stds = []
    for c in cues:
        if c.prior_rel_std is not None and math.isfinite(c.prior_rel_std):
            prior_stds.append(float(c.prior_rel_std))
        elif c.kind in PRIOR_DISTRIBUTIONS and not c.physically_measured:
            prior_stds.append(PRIOR_DISTRIBUTIONS[c.kind].rel_std)

    if base["physically_measured"]:
        emp_sigma = float(base["uncertainty_rel_1sigma"] or 0.0)
        sigma = max(0.015, emp_sigma) if len(inlier_cues) >= 2 else 0.03
    else:
        prior_sigma = float(np.median(prior_stds)) if prior_stds else 0.15
        # Averaging N truly independent prior families reduces variance mildly (bounded by shared model bias)
        n_ind = max(1, len({c["kind"] for c in inlier_cues}))
        propagated_prior = max(0.06, prior_sigma / math.sqrt(n_ind))
        emp_sigma = float(base["uncertainty_rel_1sigma"] or 0.0)
        sigma = math.hypot(propagated_prior, emp_sigma)
        # Single cue cannot cross-check non-standard sizes or segmentation bias -> epistemic floor
        if n_ind == 1:
            sigma = max(sigma, 0.10)

    z90 = 1.645
    ci90_low = max(1e-6, scale * max(0.25, 1.0 - z90 * sigma))
    ci90_high = scale * (1.0 + z90 * sigma)

    limitations: list[str] = []
    if base["physically_measured"]:
        if base["conflict_detected"]:
            conf_level = "low"
            limitations.append("Conflicting physical reference measurements detected; verify endpoints or anisotropic drift.")
        elif len(inlier_cues) >= 2:
            conf_level = "high"
        else:
            conf_level = "medium"
            limitations.append("Single physical reference fixes global scale but cannot detect local aspect-ratio drift.")
    else:
        limitations.append("Estimated from statistical priors without physical tape measurement or depth-sensor calibration.")
        if base["conflict_detected"]:
            conf_level = "low"
            limitations.append("Contradictory scale evidence detected across independent cues; manual calibration recommended.")
        elif len({c["kind"] for c in inlier_cues}) == 1:
            conf_level = "low"
            limitations.append("Only one independent cue type available; absolute scale cannot be reliably established from video alone.")
        elif base["outlier_cue_ids"]:
            conf_level = "medium"
            limitations.append(f"Rejected {len(base['outlier_cue_ids'])} outlier scale cue(s) during robust fusion.")
        elif sigma <= 0.10:
            conf_level = "medium"
        else:
            conf_level = "low"

    base.update(
        std_m_per_unit=round(float(scale * sigma), 5),
        relative_std_uncertainty=round(float(sigma), 5),
        uncertainty_rel_1sigma=round(float(sigma), 5),
        estimated_interval_low=round(float(ci90_low), 5),
        estimated_interval_high=round(float(ci90_high), 5),
        scale_ci90_low=round(float(ci90_low), 5),
        scale_ci90_high=round(float(ci90_high), 5),
        interval_kind="calibrated_reference_spread" if (base["physically_measured"] and len(inlier_cues) >= 2) else "estimated_uncertainty_interval_uncalibrated",
        evidence_quality="strong" if (base["physically_measured"] and not base["conflict_detected"] and len(inlier_cues) >= 2) else ("moderate" if (len({c["kind"] for c in inlier_cues}) >= 3 and not base["conflict_detected"]) else "weak"),
        confidence_level=conf_level,
        limitations=limitations,
    )
    return base


def _huber_m_estimate(values: np.ndarray, weights: np.ndarray, *, delta_rel: float = 0.12, iters: int = 12) -> float:
    """Iteratively reweighted Huber M-estimator in log-scale space."""
    log_v = np.log(np.maximum(values, 1e-9))
    w = weights / np.sum(weights)
    mu = float(np.sum(w * log_v))
    for _ in range(iters):
        res = log_v - mu
        abs_r = np.abs(res)
        huber_w = np.where(abs_r <= delta_rel, 1.0, delta_rel / np.maximum(abs_r, 1e-9))
        eff_w = w * huber_w
        denom = float(np.sum(eff_w))
        if denom <= 1e-12:
            break
        mu_new = float(np.sum(eff_w * log_v) / denom)
        if abs(mu_new - mu) < 1e-7:
            mu = mu_new
            break
        mu = mu_new
    return float(math.exp(mu))


def _multi_hypothesis_mode(values: np.ndarray, weights: np.ndarray, *, bandwidth_rel: float = 0.10) -> float:
    """Gaussian kernel density mode in log-scale space (handles bimodal scale conflicts)."""
    log_v = np.log(np.maximum(values, 1e-9))
    w = weights / np.sum(weights)
    grid = np.linspace(float(np.min(log_v)), float(np.max(log_v)), 121)
    diff = (grid[:, None] - log_v[None, :]) / max(bandwidth_rel, 0.02)
    density = np.sum(w[None, :] * np.exp(-0.5 * diff * diff), axis=1)
    return float(math.exp(grid[int(np.argmax(density))]))


def compare_scale_fusion_methods(cues: list[ScaleCue], *, deduplicate: bool = True) -> dict[str, Any]:
    """Experimentally compare 4 independent scale fusion estimators on identical cues."""
    pool = deduplicate_correlated_cues(cues) if deduplicate else [
        c for c in cues if math.isfinite(c.scale_m_per_unit) and c.scale_m_per_unit > 0 and c.weight > 0
    ]
    if not pool:
        return {"status": "unavailable", "cue_count": 0, "methods": {}}

    vals = np.array([c.scale_m_per_unit for c in pool], dtype=np.float64)
    ws = np.array([c.weight * max(c.confidence, 0.1) for c in pool], dtype=np.float64)
    wm = weighted_median(vals, ws)
    hm = _huber_m_estimate(vals, ws)
    cwm = float(np.sum(ws * vals) / np.sum(ws))
    mh = _multi_hypothesis_mode(vals, ws)
    spread = float((np.max(vals) - np.min(vals)) / max(wm, 1e-9)) if len(vals) >= 2 else 0.0
    return {
        "status": "compared",
        "cue_count": len(pool),
        "methods": {
            "weighted_median": round(wm, 6),
            "huber_m_estimator": round(hm, 6),
            "confidence_weighted_mean": round(cwm, 6),
            "multi_hypothesis_mode": round(mh, 6),
        },
        "max_method_disagreement_rel": round(float((max(wm, hm, cwm, mh) - min(wm, hm, cwm, mh)) / max(wm, 1e-9)), 5),
        "cue_range_rel": round(spread, 5),
    }


def build_scale_evidence_report(fusion_result: dict[str, Any]) -> dict[str, Any]:
    """Generate a transparent per-cue audit table from `estimate_statistical_scale_fusion`."""
    cues = fusion_result.get("cues") or []
    total_inlier_w = sum(
        float(c["weight"]) * max(float(c["confidence"]), 0.1)
        for c in cues if c.get("inlier", True)
    )
    rows: list[dict[str, Any]] = []
    for c in cues:
        eff_w = float(c["weight"]) * max(float(c["confidence"]), 0.1)
        inlier = bool(c.get("inlier", True))
        dist = PRIOR_DISTRIBUTIONS.get(c["kind"])
        rows.append({
            "cue_id": c["cue_id"],
            "source_kind": c["kind"],
            "estimated_scale_m_per_unit": c["scale_m_per_unit"],
            "prior_distribution": (
                {"mean_m": dist.mean_m, "std_m": dist.std_m, "p10_m": dist.p10_m, "p90_m": dist.p90_m, "origin": dist.origin}
                if dist else None
            ),
            "confidence": c["confidence"],
            "correlation_group": c["kind"],
            "supporting_ids": c.get("supporting_ids", []),
            "accepted": inlier,
            "rejection_reason": None if inlier else "mad_outlier_against_independent_consensus",
            "effective_weight": round(eff_w, 4),
            "contribution_fraction": round(eff_w / total_inlier_w, 4) if (inlier and total_inlier_w > 0) else 0.0,
        })
    return {
        "status": fusion_result.get("status"),
        "fused_scale_m_per_unit": fusion_result.get("scale_m_per_unit"),
        "interval_kind": fusion_result.get("interval_kind", "estimated_uncertainty_interval_uncalibrated"),
        "estimated_interval": [fusion_result.get("estimated_interval_low"), fusion_result.get("estimated_interval_high")],
        "relative_std_uncertainty": fusion_result.get("relative_std_uncertainty"),
        "evidence_quality": fusion_result.get("evidence_quality"),
        "conflict_detected": bool(fusion_result.get("conflict_detected", False)),
        "limitations": list(fusion_result.get("limitations") or []),
        "cue_rows": rows,
    }


def evaluate_interval_coverage(samples: list[dict[str, float]], *, nominal_coverage: float = 0.90) -> dict[str, Any]:
    """Compute empirical interval coverage across evaluation samples with known true scale."""
    valid = [
        s for s in samples
        if s.get("true_scale") and s.get("low") is not None and s.get("high") is not None
    ]
    if not valid:
        return {"status": "unverified", "sample_count": 0, "empirical_coverage": None, "nominal_coverage": nominal_coverage}
    hits = sum(1 for s in valid if float(s["low"]) <= float(s["true_scale"]) <= float(s["high"]))
    cov = hits / len(valid)
    mean_width_rel = float(np.mean([(float(s["high"]) - float(s["low"])) / max(float(s["true_scale"]), 1e-9) for s in valid]))
    calibrated = abs(cov - nominal_coverage) <= 0.10
    return {
        "status": "calibrated" if calibrated else "miscalibrated_label_as_estimated_only",
        "sample_count": len(valid),
        "covered_count": hits,
        "empirical_coverage": round(cov, 4),
        "nominal_coverage": nominal_coverage,
        "mean_relative_interval_width": round(mean_width_rel, 4),
    }


def calibrate_with_leave_one_out(references: list[dict[str, Any]]) -> dict[str, Any]:
    """Robust multi-reference calibration with leave-one-reference-out consistency (Phase 10).

    Uses ONLY observable internal agreement (never hidden ground truth) to flag
    inconsistent/outlier references, report per-reference LOO scale shifts, and
    recommend whether single-ref fallback or multi-ref fusion is safer.
    """
    base = calibrate_from_references(references)
    if len(references) < 2:
        base["loo_analysis"] = []
        base["recommended_strategy"] = "single_reference"
        base["consistency_note"] = "Only one reference provided; add a second independent measurement to cross-check."
        return base

    full_scale = float(base["scale_m_per_unit"])
    loo_rows: list[dict[str, Any]] = []
    for i, ref in enumerate(references):
        subset = [r for j, r in enumerate(references) if j != i]
        sub_cal = calibrate_from_references(subset)
        sub_scale = float(sub_cal["scale_m_per_unit"])
        shift_rel = (sub_scale - full_scale) / max(full_scale, 1e-9)
        resid = base["residuals"][i]
        loo_rows.append({
            "id": ref.get("id", f"ref_{i}"),
            "kind": ref.get("kind", "distance"),
            "scale_if_removed": round(sub_scale, 6),
            "loo_scale_shift_rel": round(shift_rel, 5),
            "residual_rel": resid["relative_error"],
            "potential_outlier": abs(resid["relative_error"]) > 0.10 or abs(shift_rel) > 0.10,
        })

    outlier_count = sum(1 for r in loo_rows if r["potential_outlier"])
    if len(references) == 2 and base["conflict_detected"]:
        rec = "conflict_review_required_no_majority"
        note = "Two references disagree (>18%); neither can outvote the other without a 3rd reference or user review."
    elif outlier_count >= 1 and len(references) >= 3:
        rec = "downweight_outlier_reference"
        note = f"LOO identified {outlier_count} inconsistent reference(s); review endpoints or anisotropic drift."
    else:
        rec = "multi_reference_consistent"
        note = "References agree within tolerance."

    base["loo_analysis"] = loo_rows
    base["recommended_strategy"] = rec
    base["consistency_note"] = note
    return base

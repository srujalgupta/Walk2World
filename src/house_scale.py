"""Global metric scale management & Mode A/B/C isolation (Engine V3.0 Alpha).

Rules enforced:
- Preserves relative room geometry during alignment — NEVER independently resizes
  adjacent rooms to force doorways or walls to match!
- Separates global scale confidence (metric factor uncertainty) from local
  geometric distortion (aspect/boundary/ceiling/furniture-completion errors).
- Mode A (automatic) uses statistical cues only; Mode B (single measurement) and
  Mode C (multi-measurement) require explicit caller-provided calibration config.
"""
from __future__ import annotations

import math
from typing import Any


def compute_global_scale_state(
    room_scale_reports: list[dict[str, Any]],
    *,
    mode: str = "mode_a_automatic",
    calibration_refs: list[dict[str, Any]] | None = None,
    max_inter_room_scale_spread: float = 0.25,
) -> dict[str, Any]:
    """Compute unified global metric scale summary without warping individual rooms."""
    if mode not in {"mode_a_automatic", "mode_b_assisted", "mode_c_precision"}:
        raise ValueError(f"Invalid reconstruction mode: {mode!r}")
    if mode == "mode_a_automatic" and calibration_refs:
        raise ValueError("Mode A (automatic) forbids external calibration measurements.")
    if mode == "mode_b_assisted" and (not calibration_refs or len(calibration_refs) != 1):
        raise ValueError("Mode B requires exactly 1 calibration reference measurement.")
    if mode == "mode_c_precision" and (not calibration_refs or len(calibration_refs) < 2):
        raise ValueError("Mode C requires >= 2 calibration reference measurements.")

    scales: list[float] = []
    uncerts: list[float] = []
    per_room: list[dict[str, Any]] = []
    for rep in room_scale_reports:
        rid = str(rep.get("room_id", "room"))
        s = float(rep.get("scale_meters_per_unit", 1.0))
        u = rep.get("uncertainty_rel_1sigma")
        conf = str(rep.get("confidence", "unknown"))
        if s > 0 and math.isfinite(s):
            scales.append(s)
        if u is not None and math.isfinite(float(u)) and float(u) >= 0:
            uncerts.append(float(u))
        per_room.append({
            "room_id": rid,
            "scale_meters_per_unit": round(s, 6),
            "confidence": conf,
            "uncertainty_rel_1sigma": round(float(u), 5) if u is not None else None,
        })

    if not scales:
        return {
            "scale_meters_per_unit": 1.0,
            "mode": mode,
            "confidence": "unknown",
            "uncertainty_rel_1sigma": None,
            "ci_90": None,
            "inter_room_scale_spread": 0.0,
            "scale_drift_warning": False,
            "rooms_individually_warped": False,
            "local_accuracy_note": "No room scale reports provided.",
            "per_room": per_room,
        }

    # Weighted/robust median global scale (no per-room non-uniform warping)
    if uncerts and len(uncerts) == len(scales):
        weights = [1.0 / max(0.02, u) ** 2 for u in uncerts]
        w_sum = sum(weights)
        base_scale = sum(s * w for s, w in zip(scales, weights)) / w_sum
        comb_uncert = 1.0 / math.sqrt(w_sum)
    else:
        ss = sorted(scales)
        base_scale = ss[len(ss) // 2]
        comb_uncert = sum(uncerts) / len(uncerts) if uncerts else 0.12

    spread = (max(scales) - min(scales)) / max(1e-6, base_scale) if len(scales) >= 2 else 0.0
    drift_warning = spread > max_inter_room_scale_spread

    # Mode B / C apply a single uniform global factor derived from explicit measurements
    calib_factor = 1.0
    if calibration_refs:
        ratios = []
        for ref in calibration_refs:
            est = float(ref["estimated_m"])
            meas = float(ref["measured_m"])
            if est <= 0 or meas <= 0:
                raise ValueError("Calibration reference dimensions must be positive.")
            ratios.append(meas / est)
        ratios.sort()
        calib_factor = ratios[len(ratios) // 2] if len(ratios) % 2 == 1 else 0.5 * (ratios[len(ratios) // 2 - 1] + ratios[len(ratios) // 2])
        comb_uncert = min(comb_uncert, 0.035 if mode == "mode_c_precision" else 0.06)

    final_scale = base_scale * calib_factor
    ci_half = 1.64485 * comb_uncert * final_scale
    conf = "high" if (mode == "mode_c_precision" and not drift_warning) else (
        "medium" if (comb_uncert <= 0.10 and not drift_warning) else "low"
    )

    return {
        "scale_meters_per_unit": round(final_scale, 6),
        "calibration_factor_applied": round(calib_factor, 6),
        "mode": mode,
        "confidence": conf,
        "uncertainty_rel_1sigma": round(comb_uncert, 5),
        "ci_90": [round(max(1e-4, final_scale - ci_half), 5), round(final_scale + ci_half, 5)],
        "inter_room_scale_spread": round(spread, 4),
        "scale_drift_warning": drift_warning,
        "rooms_individually_warped": False,
        "local_accuracy_note": (
            "Uniform global scale uncertainty does NOT capture anisotropic local distortion "
            "(wall boundary selection, ceiling estimation, or partial-view furniture truncation)."
        ),
        "per_room": per_room,
    }


def diagnose_anisotropic_errors(
    predicted_dims: dict[str, float],
    reference_dims: dict[str, float],
) -> dict[str, Any]:
    """Isolated evaluation helper quantifying whether a single uniform scale can fix errors."""
    rel_errs: dict[str, float] = {}
    ratios: list[float] = []
    for k, ref_v in reference_dims.items():
        if k not in predicted_dims or ref_v <= 0 or predicted_dims[k] <= 0:
            continue
        pred_v = float(predicted_dims[k])
        rel_errs[k] = round((pred_v - float(ref_v)) / float(ref_v), 5)
        ratios.append(float(ref_v) / pred_v)
    if not ratios:
        return {"available": False}
    best_uniform = math.exp(sum(math.log(r) for r in ratios) / len(ratios))
    residuals = {
        k: round((float(predicted_dims[k]) * best_uniform - float(reference_dims[k])) / float(reference_dims[k]), 5)
        for k in rel_errs
    }
    max_resid = max(abs(v) for v in residuals.values())
    return {
        "available": True,
        "raw_relative_errors": rel_errs,
        "optimal_uniform_factor": round(best_uniform, 5),
        "post_uniform_residual_errors": residuals,
        "max_abs_residual_after_uniform_scale": round(max_resid, 5),
        "uniform_scale_sufficient_5pct": bool(max_resid <= 0.05),
    }

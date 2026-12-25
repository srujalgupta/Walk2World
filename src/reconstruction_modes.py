"""Explicit three-mode reconstruction contract for Walk2World.

Modes are strictly separated so measurement-corrected outputs can never be
reported as automatic AI accuracy:

- Mode A (`mode_a_automatic`):
    Video-only input. Zero mandatory measurements. Estimates geometry, openings,
    furniture, physical scale, collisions, and navigation automatically. Reports
    explicit uncertainty ranges and confidence limitations when absolute scale
    cannot be reliably established from video evidence alone.

- Mode B (`mode_b_assisted`):
    Optional single physical measurement (e.g., door height, bed width, room
    length, or 2-point distance) used to improve global metric scale.

- Mode C (`mode_c_precision`):
    Optional multiple physical measurements (2+) used for robust multi-reference
    calibration, conflict/residual diagnostics, architectural corrections, and
    precise Studio editing.
"""
from __future__ import annotations

from copy import deepcopy
import math
from typing import Any

from src.calibration import calibrate_from_references

MODE_A_AUTOMATIC = "mode_a_automatic"
MODE_B_ASSISTED = "mode_b_assisted"
MODE_C_PRECISION = "mode_c_precision"

VALID_MODES = (MODE_A_AUTOMATIC, MODE_B_ASSISTED, MODE_C_PRECISION)
VALID_SPLITS = ("development", "regression", "held_out_unseen", "synthetic", "unspecified")

MODE_LABELS: dict[str, str] = {
    MODE_A_AUTOMATIC: "Mode A — Automatic (Video Only)",
    MODE_B_ASSISTED: "Mode B — Assisted (1 Measurement)",
    MODE_C_PRECISION: "Mode C — Precision (Multi-Measurement)",
}


def classify_reconstruction_mode(manifest: dict[str, Any]) -> str:
    """Deterministically classify a manifest into Mode A, B, or C.

    Checks actual calibration provenance and Studio measurements so a
    measurement-corrected manifest can NEVER be misclassified as Mode A.
    """
    studio = manifest.get("studio") if isinstance(manifest.get("studio"), dict) else {}
    cal_refs = studio.get("calibration_references") or []
    measurement = studio.get("measurement")
    cal_src = str(manifest.get("calibration_source") or "").lower()
    meta = manifest.get("reconstruction_meta") if isinstance(manifest.get("reconstruction_meta"), dict) else {}
    mode_info = meta.get("mode_info") if isinstance(meta.get("mode_info"), dict) else {}
    explicit = mode_info.get("mode")

    # Strongest signal: actual physical reference records attached to the manifest
    if isinstance(cal_refs, list) and len(cal_refs) >= 2:
        return MODE_C_PRECISION
    if isinstance(cal_refs, list) and len(cal_refs) == 1:
        return MODE_B_ASSISTED
    if isinstance(measurement, dict):
        ref_count = measurement.get("reference_count")
        if isinstance(ref_count, int) and ref_count >= 2:
            return MODE_C_PRECISION
        return MODE_B_ASSISTED

    # Manual calibration source markers or shape adjustments
    if "multi_reference" in cal_src or "precision" in cal_src:
        return MODE_C_PRECISION
    if cal_src in {"manual_scale", "manual_reference", "assisted_single_reference"}:
        return MODE_B_ASSISTED
    if meta.get("shape_adjustments"):
        return MODE_C_PRECISION
    if explicit == MODE_C_PRECISION:
        return MODE_C_PRECISION
    if explicit == MODE_B_ASSISTED:
        return MODE_B_ASSISTED

    return MODE_A_AUTOMATIC


def build_mode_info(
    mode: str,
    *,
    scale_estimate: dict[str, Any] | None = None,
    reference_count: int = 0,
    split_role: str = "unspecified",
    manual_edits_applied: bool = False,
) -> dict[str, Any]:
    """Build schema-safe additive `reconstruction_meta.mode_info` payload."""
    if mode not in VALID_MODES:
        raise ValueError(f"Unsupported reconstruction mode: {mode!r}")
    if split_role not in VALID_SPLITS:
        raise ValueError(f"Unsupported dataset split role: {split_role!r}")

    se = scale_estimate or {}
    physically_measured = bool(mode != MODE_A_AUTOMATIC and (reference_count > 0 or se.get("physically_measured")))
    return {
        "mode": mode,
        "label": MODE_LABELS[mode],
        "automatic_ai_only": bool(mode == MODE_A_AUTOMATIC and not manual_edits_applied and reference_count == 0),
        "physically_measured": physically_measured,
        "reference_count": int(reference_count),
        "dataset_split": split_role,
        "confidence_level": se.get("confidence_level", "unverified" if mode == MODE_A_AUTOMATIC else "medium"),
        "scale_status": se.get("status", "unverified"),
        "uncertainty_rel_1sigma": se.get("uncertainty_rel_1sigma"),
        "scale_ci90_low": se.get("scale_ci90_low"),
        "scale_ci90_high": se.get("scale_ci90_high"),
        "conflict_detected": bool(se.get("conflict_detected", False)),
        "limitations": list(se.get("limitations") or []),
    }


def attach_mode_metadata(
    manifest: dict[str, Any],
    *,
    mode: str | None = None,
    scale_estimate: dict[str, Any] | None = None,
    reference_count: int = 0,
    split_role: str = "unspecified",
    manual_edits_applied: bool = False,
) -> dict[str, Any]:
    """Attach additive `mode_info` without mutating existing geometry fields."""
    resolved_mode = mode if mode in VALID_MODES else classify_reconstruction_mode(manifest)
    if resolved_mode == MODE_A_AUTOMATIC and (reference_count > 0 or manual_edits_applied):
        resolved_mode = MODE_C_PRECISION if reference_count >= 2 else MODE_B_ASSISTED
    meta = manifest.setdefault("reconstruction_meta", {})
    meta["mode_info"] = build_mode_info(
        resolved_mode,
        scale_estimate=scale_estimate,
        reference_count=reference_count,
        split_role=split_role,
        manual_edits_applied=manual_edits_applied,
    )
    return manifest


def scale_manifest_uniformly(manifest: dict[str, Any], ratio: float) -> dict[str, Any]:
    """Return a deep-copied manifest uniformly scaled by positive finite `ratio`."""
    if not math.isfinite(ratio) or ratio <= 0.0:
        raise ValueError(f"Uniform scale ratio must be positive and finite, got {ratio}")
    out = deepcopy(manifest)
    if out.get("ceiling_height_m") is not None:
        new_ceil = float(out["ceiling_height_m"]) * ratio
        if not (0.5 < new_ceil < 100.0):
            raise ValueError(f"Resulting ceiling height out of plausible range: {new_ceil:.3f} m")
        out["ceiling_height_m"] = round(new_ceil, 4)

    out["scale_meters_per_unit"] = round(float(out["scale_meters_per_unit"]) * ratio, 6)
    floor = out["floor"]
    floor["polygon_xz"] = [[round(float(x) * ratio, 4), round(float(z) * ratio, 4)] for x, z in floor["polygon_xz"]]
    if "y" in floor:
        floor["y"] = round(float(floor["y"]) * ratio, 4)
    if "thickness_m" in floor:
        floor["thickness_m"] = round(float(floor["thickness_m"]) * ratio, 4)
    if isinstance(out.get("ceiling"), dict) and "thickness_m" in out["ceiling"]:
        out["ceiling"]["thickness_m"] = round(float(out["ceiling"]["thickness_m"]) * ratio, 4)

    for w in out.get("walls", []):
        w["start_xz"] = [round(float(v) * ratio, 4) for v in w["start_xz"]]
        w["end_xz"] = [round(float(v) * ratio, 4) for v in w["end_xz"]]
        if "thickness_m" in w:
            w["thickness_m"] = round(float(w["thickness_m"]) * ratio, 4)
        for op in w.get("openings", []):
            for key in ("offset_m", "sill_m", "width_m", "height_m"):
                if key in op:
                    op[key] = round(float(op[key]) * ratio, 4)

    for p in out.get("props", []):
        p["center_xyz"] = [round(float(v) * ratio, 4) for v in p["center_xyz"]]
        p["size_whd"] = [round(float(v) * ratio, 4) for v in p["size_whd"]]
        if "elevation_m" in p:
            p["elevation_m"] = round(float(p["elevation_m"]) * ratio, 4)

    # Clear stale pre-scale gameplay caches; caller should re-run playability/export
    out.pop("gameplay", None)
    return out


def _reference_to_calibration_entry(manifest: dict[str, Any], ref: dict[str, Any]) -> dict[str, Any]:
    base_scale = float(manifest["scale_meters_per_unit"])
    if base_scale <= 0.0:
        raise ValueError("Manifest scale_meters_per_unit must be positive")
    measured_m = float(ref["measured_m"])
    if "raw_units" in ref and ref["raw_units"] is not None:
        raw_units = float(ref["raw_units"])
    elif "current_m" in ref and ref["current_m"] is not None:
        raw_units = float(ref["current_m"]) / base_scale
    else:
        raise ValueError(f"Calibration reference {ref.get('id')!r} must supply `current_m` or `raw_units`")
    return {
        "id": str(ref.get("id", "ref")),
        "kind": str(ref.get("kind", "distance")),
        "measured_m": measured_m,
        "raw_units": raw_units,
        "weight": float(ref.get("weight", 1.0)),
    }


def apply_assisted_mode(
    base_manifest: dict[str, Any],
    measurement: dict[str, Any],
    *,
    split_role: str = "unspecified",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Mode B — calibrate an automatic manifest from exactly ONE physical measurement."""
    entry = _reference_to_calibration_entry(base_manifest, measurement)
    cal = calibrate_from_references([entry])
    ratio = float(cal["scale_m_per_unit"]) / float(base_manifest["scale_meters_per_unit"])
    out = scale_manifest_uniformly(base_manifest, ratio)
    out["calibration_source"] = "assisted_single_reference"
    studio = out.setdefault("studio", {"version": 1, "hidden": []})
    studio["measurement"] = {
        "id": entry["id"],
        "meters": round(entry["measured_m"], 4),
        "uncertainty_m": None,
        "reference_count": 1,
        "conflict": False,
    }
    studio["calibration_references"] = [
        {"id": entry["id"], "kind": entry["kind"], "measured_m": entry["measured_m"], "raw_units": entry["raw_units"], "weight": entry["weight"]}
    ]
    cal.setdefault("confidence_level", "medium")
    cal.setdefault("limitations", [
        "Single physical reference removes global scale offset, but cannot detect local geometry/aspect-ratio drift."
    ])
    attach_mode_metadata(out, mode=MODE_B_ASSISTED, scale_estimate=cal, reference_count=1, split_role=split_role)
    return out, cal


def apply_precision_mode(
    base_manifest: dict[str, Any],
    references: list[dict[str, Any]],
    *,
    split_role: str = "unspecified",
    manual_edits_applied: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Mode C — calibrate an automatic manifest from 2+ physical measurements."""
    if len(references) < 2:
        raise ValueError("Mode C (precision) requires at least 2 independent physical measurements; use Mode B for 1.")
    entries = [_reference_to_calibration_entry(base_manifest, r) for r in references]
    cal = calibrate_from_references(entries)
    ratio = float(cal["scale_m_per_unit"]) / float(base_manifest["scale_meters_per_unit"])
    out = scale_manifest_uniformly(base_manifest, ratio)
    out["calibration_source"] = "manual_multi_reference"
    studio = out.setdefault("studio", {"version": 1, "hidden": []})
    spread = cal.get("relative_spread")
    studio["measurement"] = {
        "id": "_".join(e["id"] for e in entries),
        "meters": round(entries[0]["measured_m"], 4),
        "uncertainty_m": round(float(spread) * entries[0]["measured_m"], 4) if spread is not None else None,
        "reference_count": len(entries),
        "conflict": bool(cal.get("conflict_detected", False)),
    }
    studio["calibration_references"] = entries
    cal.setdefault("confidence_level", "low" if cal.get("conflict_detected") else "high")
    lims = []
    if cal.get("conflict_detected"):
        lims.append("Conflicting physical references detected; check point selection or anisotropic reconstruction drift.")
    cal.setdefault("limitations", lims)
    attach_mode_metadata(
        out,
        mode=MODE_C_PRECISION,
        scale_estimate=cal,
        reference_count=len(entries),
        split_role=split_role,
        manual_edits_applied=manual_edits_applied,
    )
    return out, cal

"""Tests for strict Mode A / Mode B / Mode C reconstruction separation."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.manifest_validation import inspect_manifest
from src.reconstruction_modes import (
    MODE_A_AUTOMATIC,
    MODE_B_ASSISTED,
    MODE_C_PRECISION,
    apply_assisted_mode,
    apply_precision_mode,
    attach_mode_metadata,
    classify_reconstruction_mode,
)

SAMPLE = Path("schemas/sample_manifest.json")


def _sample() -> dict:
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


def test_default_sample_classifies_as_mode_a_automatic():
    m = _sample()
    # Sample fixture carries "manual_reference" -> classified honestly as Mode B
    assert classify_reconstruction_mode(m) == MODE_B_ASSISTED
    # Clearing to inferred heuristic prior classifies as Mode A (Automatic)
    m["calibration_source"] = "door_height_2.05m"
    assert classify_reconstruction_mode(m) == MODE_A_AUTOMATIC
    attach_mode_metadata(m, mode=MODE_A_AUTOMATIC, split_role="synthetic")
    info = m["reconstruction_meta"]["mode_info"]
    assert info["automatic_ai_only"] is True
    assert info["physically_measured"] is False
    assert info["reference_count"] == 0
    assert inspect_manifest(m).valid


def test_mode_b_assisted_single_reference_scales_and_tags_manifest():
    base = _sample()
    base_len = base["walls"][0]["end_xz"][0] - base["walls"][0]["start_xz"][0]
    target_len = base_len * 1.12
    out, cal = apply_assisted_mode(
        base,
        {"id": "wall_north", "kind": "room_length", "measured_m": target_len, "current_m": base_len},
        split_role="synthetic",
    )
    assert classify_reconstruction_mode(out) == MODE_B_ASSISTED
    assert cal["physically_measured"] is True
    assert out["reconstruction_meta"]["mode_info"]["automatic_ai_only"] is False
    assert out["reconstruction_meta"]["mode_info"]["reference_count"] == 1
    assert out["scale_meters_per_unit"] == pytest.approx(base["scale_meters_per_unit"] * 1.12, rel=1e-3)
    assert out["ceiling_height_m"] == pytest.approx(base["ceiling_height_m"] * 1.12, rel=1e-3)
    assert inspect_manifest(out).valid


def test_mode_c_precision_requires_two_refs_and_detects_conflict():
    base = _sample()
    with pytest.raises(ValueError, match="at least 2"):
        apply_precision_mode(base, [{"id": "only_one", "kind": "room_length", "measured_m": 4.0, "current_m": 3.5}])

    # Conflicting references must be surfaced explicitly
    out, cal = apply_precision_mode(
        base,
        [
            {"id": "ref_1", "kind": "room_length", "measured_m": 4.0, "current_m": 4.0},
            {"id": "ref_2", "kind": "ceiling_height", "measured_m": 3.6, "current_m": 2.4},
        ],
        split_role="synthetic",
    )
    assert classify_reconstruction_mode(out) == MODE_C_PRECISION
    assert cal["conflict_detected"] is True
    assert out["reconstruction_meta"]["mode_info"]["conflict_detected"] is True
    assert out["reconstruction_meta"]["mode_info"]["confidence_level"] == "low"
    assert inspect_manifest(out).valid


def test_manual_calibration_source_never_misclassified_as_mode_a():
    m = _sample()
    m["calibration_source"] = "manual_scale"
    assert classify_reconstruction_mode(m) == MODE_B_ASSISTED
    m["calibration_source"] = "manual_multi_reference"
    assert classify_reconstruction_mode(m) == MODE_C_PRECISION

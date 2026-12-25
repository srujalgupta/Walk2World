"""Tests for LOO multi-reference calibration (Phase 10) & processing profiles (Phase 15)."""
from __future__ import annotations

import pytest

from src.calibration import calibrate_with_leave_one_out
from src.processing_profiles import PROCESSING_PROFILES, get_processing_profile


def test_leave_one_out_flags_outlier_reference_and_two_ref_conflict():
    # 3 refs: two consistent near 4.0, one bad near 6.0
    res = calibrate_with_leave_one_out([
        {"id": "ref_a", "kind": "room_length", "measured_m": 4.00, "raw_units": 1.00},
        {"id": "ref_b", "kind": "door_height", "measured_m": 2.02, "raw_units": 0.50},
        {"id": "ref_bad", "kind": "ceiling_height", "measured_m": 3.00, "raw_units": 0.50},
    ])
    assert res["recommended_strategy"] == "downweight_outlier_reference"
    bad_row = next(r for r in res["loo_analysis"] if r["id"] == "ref_bad")
    assert bad_row["potential_outlier"] is True

    # 2 conflicting refs cannot outvote each other
    res2 = calibrate_with_leave_one_out([
        {"id": "ref_1", "kind": "room_length", "measured_m": 4.00, "raw_units": 1.00},
        {"id": "ref_2", "kind": "ceiling_height", "measured_m": 2.80, "raw_units": 0.50},
    ])
    assert res2["recommended_strategy"] == "conflict_review_required_no_majority"


def test_processing_profiles_expose_explicit_tradeoffs():
    assert set(PROCESSING_PROFILES.keys()) == {"fast_preview", "balanced", "high_quality"}
    assert get_processing_profile("fast_preview")["num_keyframes"] == 8
    assert get_processing_profile("balanced")["num_keyframes"] == 16
    assert get_processing_profile("high_quality")["num_keyframes"] == 24
    with pytest.raises(ValueError):
        get_processing_profile("nonexistent")

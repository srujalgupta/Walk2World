"""Regression tests for robust multi-cue metric scale calibration (synthetic only)."""
from __future__ import annotations

import pytest

from src.calibration import (
    PRIOR_DISTRIBUTIONS,
    ScaleCue,
    calibrate_from_references,
    deduplicate_correlated_cues,
    estimate_robust_scale,
    estimate_statistical_scale_fusion,
    prior_scale_cue,
    weighted_median,
)


def test_weighted_median_handles_skewed_and_tie_weights():
    assert weighted_median([1.0, 2.0, 10.0], [1.0, 3.0, 1.0]) == pytest.approx(2.0)
    assert weighted_median([2.0, 4.0], [1.0, 1.0]) == pytest.approx(3.0)
    assert weighted_median([2.0, 4.0], [1.0, 3.0]) == pytest.approx(4.0)
    with pytest.raises(ValueError):
        weighted_median([], [])
    with pytest.raises(ValueError):
        weighted_median([1.0, 2.0], [1.0, 0.0])


def test_correlated_observations_of_same_door_do_not_outvote_independent_cues():
    cues = [
        # Five views of the exact same mis-scaled door (scale ~ 4.70)
        ScaleCue("f0:0", "door_height", 4.68, weight=1.0, confidence=0.5),
        ScaleCue("f1:0", "door_height", 4.72, weight=1.0, confidence=0.5),
        ScaleCue("f2:0", "door_height", 4.69, weight=1.0, confidence=0.5),
        ScaleCue("f3:0", "door_height", 4.71, weight=1.0, confidence=0.5),
        ScaleCue("f4:0", "door_height", 4.70, weight=1.0, confidence=0.5),
        # Two independent consistent cues around 4.00
        ScaleCue("ceil", "ceiling_height", 4.00, weight=1.0, confidence=0.8),
        ScaleCue("cnt", "counter_height", 4.02, weight=1.0, confidence=0.8),
    ]
    deduped = deduplicate_correlated_cues(cues)
    door_clusters = [c for c in deduped if c.kind == "door_height"]
    assert len(door_clusters) == 1
    assert len(door_clusters[0].supporting_ids) == 5

    res = estimate_robust_scale(cues)
    assert res["independent_cue_count"] == 3
    assert res["scale_m_per_unit"] == pytest.approx(4.02, abs=0.05)
    assert not res["physically_measured"]


def test_outlier_cue_flagged_and_conflict_detected():
    cues = [
        ScaleCue("door_1", "door_height", 4.00, weight=1.0, confidence=0.9),
        ScaleCue("ceil_1", "ceiling_height", 4.08, weight=1.0, confidence=0.8),
        ScaleCue("fridge_1", "refrigerator_height", 3.96, weight=1.0, confidence=0.8),
        ScaleCue("bad_door", "door_height", 7.40, weight=1.0, confidence=0.5),
    ]
    res = estimate_robust_scale(cues)
    assert res["status"] == "multi_cue_consistent"
    assert "bad_door" in res["outlier_cue_ids"]
    assert res["scale_m_per_unit"] == pytest.approx(4.00, abs=0.10)

    # Two conflicting independent cues must report conflict_detected=True
    two_conflict = [
        ScaleCue("d1", "door_height", 3.60, weight=1.0, confidence=0.8),
        ScaleCue("c1", "ceiling_height", 4.80, weight=1.0, confidence=0.8),
    ]
    res_c = estimate_robust_scale(two_conflict)
    assert res_c["conflict_detected"] is True
    assert res_c["status"] == "conflicting_cues_review_required"


def test_manual_references_dominate_priors_and_report_residuals():
    res = calibrate_from_references([
        {"id": "ent_height", "kind": "door_height", "measured_m": 2.00, "raw_units": 0.50},
        {"id": "room_width", "kind": "room_width", "measured_m": 3.03, "raw_units": 0.75},
    ])
    assert res["physically_measured"] is True
    assert res["status"] == "physically_calibrated"
    assert 4.00 <= res["scale_m_per_unit"] <= 4.04
    assert res["max_abs_error_m"] < 0.05
    assert len(res["residuals"]) == 2

    with pytest.raises(ValueError):
        calibrate_from_references([{"id": "bad", "measured_m": -1.0, "raw_units": 0.5}])


def test_empty_cues_returns_unavailable():
    res = estimate_robust_scale([])
    assert res["status"] == "unavailable"
    assert res["scale_m_per_unit"] is None


def test_statistical_prior_fusion_emits_uncertainty_intervals_and_limitations():
    assert "door_height" in PRIOR_DISTRIBUTIONS and "ceiling_height" in PRIOR_DISTRIBUTIONS
    # Single heuristic cue must report low confidence & explicit limitation
    single = estimate_statistical_scale_fusion([prior_scale_cue("door_0", "door_height", 0.50, confidence=0.8)])
    assert single["confidence_level"] == "low"
    assert single["scale_ci90_low"] < single["scale_m_per_unit"] < single["scale_ci90_high"]
    assert any("One" in s or "one" in s for s in single["limitations"])

    # Multiple agreeing independent cues tighten uncertainty but never claim physically measured
    multi = estimate_statistical_scale_fusion([
        prior_scale_cue("door_0", "door_height", 0.51, confidence=0.8),
        prior_scale_cue("door_1", "door_height", 0.505, confidence=0.75),  # Correlated duplicate
        prior_scale_cue("counter_0", "counter_height", 0.222, confidence=0.85),
        prior_scale_cue("desk_0", "desk_height", 0.185, confidence=0.70),
    ])
    assert multi["physically_measured"] is False
    assert multi["independent_cue_count"] == 3
    assert multi["status"] == "multi_cue_consistent"
    assert multi["uncertainty_rel_1sigma"] < single["uncertainty_rel_1sigma"]

    # Contradictory cues trigger conflict_detected and low confidence
    conflict = estimate_statistical_scale_fusion([
        prior_scale_cue("door_0", "door_height", 0.42, confidence=0.8),
        prior_scale_cue("counter_0", "counter_height", 0.30, confidence=0.8),
    ])
    assert conflict["conflict_detected"] is True
    assert conflict["confidence_level"] == "low"

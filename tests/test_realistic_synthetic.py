"""Tests for realistic independent-error synthetic suite & scale audit helpers."""
from __future__ import annotations

from src.calibration import (
    PRIOR_DISTRIBUTIONS,
    ScaleCue,
    build_scale_evidence_report,
    compare_scale_fusion_methods,
    estimate_statistical_scale_fusion,
    evaluate_interval_coverage,
    prior_scale_cue,
)
from src.evaluation.metrics import aggregate_reports, evaluate_scene
from src.evaluation.realistic_synthetic import generate_realistic_synthetic_splits
from src.reconstruction_modes import apply_assisted_mode, apply_precision_mode


def test_realistic_splits_share_identical_imperfect_prediction_across_modes():
    splits = generate_realistic_synthetic_splits(dev_count=6, val_count=6, held_out_count=9, seed=1234)
    assert set(splits.keys()) == {"development", "validation", "held_out_synthetic"}
    reports = []
    for sname, items in splits.items():
        for it in items:
            pa = it["mode_a_pred"]
            pb, _ = apply_assisted_mode(pa, it["assisted_ref"], split_role="synthetic")
            pc, _ = apply_precision_mode(pa, it["precision_refs"], split_role="synthetic")
            # Mode B/C share exact same prop count & opening count as Mode A (no cleaner scene leaked!)
            assert len(pb["props"]) == len(pa["props"]) == len(pc["props"])
            a_ops = sum(len(w["openings"]) for w in pa["walls"])
            b_ops = sum(len(w["openings"]) for w in pb["walls"])
            c_ops = sum(len(w["openings"]) for w in pc["walls"])
            assert a_ops == b_ops == c_ops
            meta = {"archetype": it["archetype"], "room_size_bucket": it["room_size_bucket"], "capture_quality": it["capture_quality"]}
            reports.append(evaluate_scene(pa, ground_truth=it["ground_truth"], dataset_split="synthetic", evaluation_kind="synthetic_geometry", expected_mode="mode_a_automatic", metadata=meta))
            reports.append(evaluate_scene(pb, ground_truth=it["ground_truth"], dataset_split="synthetic", evaluation_kind="synthetic_geometry", expected_mode="mode_b_assisted", metadata=meta))

    agg = aggregate_reports(reports)
    b_a = agg["buckets"]["mode_a_automatic__synthetic"]
    assert "room_dim_abs_rel_stats" in b_a and {"mean", "median", "p90", "max"} <= set(b_a["room_dim_abs_rel_stats"].keys())
    assert b_a["by_archetype"] and b_a["by_room_size"] and b_a["by_capture_quality"]


def test_scale_evidence_report_method_comparison_and_prior_origin():
    assert all(p.origin == "heuristic_engineering_prior_unvalidated" for p in PRIOR_DISTRIBUTIONS.values())
    cues = [
        prior_scale_cue("d0", "door_height", 0.50, confidence=0.8),
        prior_scale_cue("c0", "counter_height", 0.22, confidence=0.8),
        prior_scale_cue("f0", "refrigerator_height", 0.42, confidence=0.7),
        ScaleCue("bad", "ceiling_height", 8.50, weight=0.5, confidence=0.5),
    ]
    fus = estimate_statistical_scale_fusion(cues)
    assert fus["interval_kind"] == "estimated_uncertainty_interval_uncalibrated"
    ev = build_scale_evidence_report(fus)
    assert len(ev["cue_rows"]) >= 3
    assert any(not r["accepted"] for r in ev["cue_rows"])

    cmp_res = compare_scale_fusion_methods(cues)
    assert set(cmp_res["methods"].keys()) == {
        "weighted_median", "huber_m_estimator", "confidence_weighted_mean", "multi_hypothesis_mode",
    }

    cov = evaluate_interval_coverage([
        {"true_scale": 4.0, "low": 3.5, "high": 4.5},
        {"true_scale": 4.0, "low": 5.0, "high": 6.0},
    ], nominal_coverage=0.90)
    assert cov["empirical_coverage"] == 0.5
    assert cov["status"] == "miscalibrated_label_as_estimated_only"

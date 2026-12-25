"""Tests for the reusable generalization evaluation framework."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.evaluation.dataset_adapters import DATASET_REGISTRY, PrivateMeasurementAdapter, PublicDatasetAdapterStub
from src.evaluation.metrics import (
    aggregate_reports,
    boundary_accuracy,
    evaluate_scene,
    object_metrics,
    opening_detection_metrics,
    room_dimension_errors,
)
from src.evaluation.runner import run_synthetic_benchmark
from src.evaluation.synthetic_rooms import generate_synthetic_suite
from src.reconstruction_modes import apply_assisted_mode, apply_precision_mode

SAMPLE = Path("schemas/sample_manifest.json")


def test_exact_metrics_zero_error_on_identity():
    m = json.loads(SAMPLE.read_text(encoding="utf-8"))
    poly = m["floor"]["polygon_xz"]
    b = boundary_accuracy(poly, poly)
    assert b["iou"] == pytest.approx(1.0)
    assert b["chamfer_distance_m"] == pytest.approx(0.0)
    assert b["hausdorff_distance_m"] == pytest.approx(0.0)

    xs = [p[0] for p in poly]
    zs = [p[1] for p in poly]
    gt_room = {
        "length_m": max(max(xs) - min(xs), max(zs) - min(zs)),
        "width_m": min(max(xs) - min(xs), max(zs) - min(zs)),
        "ceiling_height_m": m["ceiling_height_m"],
    }
    rd = room_dimension_errors(m, gt_room)
    assert rd["mean_dim_abs_rel"] == pytest.approx(0.0)
    assert rd["ceiling_height_abs_rel"] == pytest.approx(0.0)

    gt_objs = [{"id": p["id"], "category": p["category"], "center_xz": [p["center_xyz"][0], p["center_xyz"][2]], "size_whd": p["size_whd"]} for p in m["props"]]
    om = object_metrics(m, gt_objs)
    assert om["detection"]["f1"] == pytest.approx(1.0)
    assert om["exact_classification_accuracy"] == pytest.approx(1.0)
    assert om["mean_dim_abs_rel"] == pytest.approx(0.0)
    assert om["mean_placement_err_m"] == pytest.approx(0.0)


def test_opening_metrics_handle_missing_and_false_positive_openings():
    m = json.loads(SAMPLE.read_text(encoding="utf-8"))
    # Ground truth expects one door and two windows; sample has 1 door and 1 window -> 1 FN window
    res = opening_detection_metrics(m, [{"type": "door"}, {"type": "window"}, {"type": "window"}])
    assert res["status"] == "evaluated_count_only"
    assert res["by_type"]["door"]["tp"] == 1
    assert res["by_type"]["window"]["tp"] == 1
    assert res["by_type"]["window"]["fn"] == 1


def test_refuses_reporting_assisted_or_precision_as_mode_a():
    suite = generate_synthetic_suite(count=1, seed=7)
    item = suite[0]
    pred_b, _ = apply_assisted_mode(item["mode_a_pred"], item["assisted_ref"], split_role="synthetic")
    pred_c, _ = apply_precision_mode(item["mode_a_pred"], item["precision_refs"], split_role="synthetic")

    with pytest.raises(ValueError, match="Refusing to evaluate"):
        evaluate_scene(pred_b, ground_truth=item["ground_truth"], dataset_split="synthetic", expected_mode="mode_a_automatic")
    with pytest.raises(ValueError, match="Refusing to evaluate"):
        evaluate_scene(pred_c, ground_truth=item["ground_truth"], dataset_split="synthetic", expected_mode="mode_a_automatic")


def test_synthetic_benchmark_segregates_modes_and_improves_scale_with_refs():
    res = run_synthetic_benchmark(count=14, seed=20261225, scale_sigma=0.10)
    buckets = res["summary"]["buckets"]
    assert set(buckets.keys()) == {
        "mode_a_automatic__synthetic",
        "mode_b_assisted__synthetic",
        "mode_c_precision__synthetic",
    }
    err_a = buckets["mode_a_automatic__synthetic"]["mean_room_dim_abs_rel"]
    err_b = buckets["mode_b_assisted__synthetic"]["mean_room_dim_abs_rel"]
    err_c = buckets["mode_c_precision__synthetic"]["mean_room_dim_abs_rel"]
    assert err_a > 0.01
    assert err_b < err_a
    assert err_c < err_a
    assert buckets["mode_a_automatic__synthetic"]["total_critical_geometry_errors"] == 0


def test_aggregate_reports_never_mixes_development_and_held_out():
    m = json.loads(SAMPLE.read_text(encoding="utf-8"))
    m["calibration_source"] = "door_height_2.05m"
    r_dev = evaluate_scene(m, dataset_split="development")
    r_held = evaluate_scene(m, dataset_split="held_out_unseen")
    agg = aggregate_reports([r_dev, r_held])
    assert set(agg["buckets"].keys()) == {"mode_a_automatic__development", "mode_a_automatic__held_out_unseen"}


def test_dataset_registry_and_private_adapter(tmp_path: Path):
    expected = {"scannet", "arkitscenes", "matterport3d", "replica", "hypersim", "structured3d"}
    assert set(DATASET_REGISTRY.keys()) == expected
    assert all(meta["downloaded"] is False for meta in DATASET_REGISTRY.values())

    stub = PublicDatasetAdapterStub("arkitscenes", tmp_path / "missing_arkit")
    avail = stub.check_local_availability()
    assert avail["available_locally"] is False
    assert avail["auto_download"] is False

    gt_file = tmp_path / "sample.private.json"
    gt_file.write_text(json.dumps({"scene_id": "test_private", "room": {"length_m": 4.2, "width_m": 3.5}}), encoding="utf-8")
    loaded = PrivateMeasurementAdapter(gt_file).load()
    assert loaded["room"]["length_m"] == 4.2

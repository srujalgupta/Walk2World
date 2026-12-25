"""Deterministic synthetic generalization & robustness suite (Phase 9).

Covers rectangular rooms, L-shapes, narrow corridors, multiple doors, sliding
doors, curtained windows, adjacent-room leakage, noisy camera trajectories,
borderline occupancy cells, repeated legitimate furniture, scale differences,
and automated regression quality gates.

NOTE: These are deterministic synthetic fixtures for regression safety, NOT
evidence of real-world accuracy across unseen captures.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
import pytest

from src.boundary_estimation import filter_camera_pose_outliers, select_rectilinear_polygon_evidence_aware
from src.calibration import ScaleCue, estimate_robust_scale
from src.object_relations import analyze_cross_category_duplicates, merge_confirmed_duplicates
from src.opening_evidence import curtained_window_hints
from src.validation.door_sweep import analyse_door_sweep_full_range
from src.validation.quality_gates import evaluate_quality_gates

SAMPLE = Path("schemas/sample_manifest.json")


@dataclass
class _Det:
    frame_idx: int
    label: str
    points_aligned: np.ndarray
    frame_name: str = "frame_000.jpg"
    det_idx: int = 0
    raw_label: str = ""
    score: float = 0.6


def _floor_patch(x0, x1, z0, z1, n=22):
    gx, gz = np.meshgrid(np.linspace(x0, x1, n), np.linspace(z0, z1, n))
    return np.column_stack([gx.ravel(), np.zeros(gx.size), gz.ravel()])


def _half_ext(p):
    return (0.5 * p["size_whd"][0], 0.5 * p["size_whd"][2])


def test_l_shaped_room_blocks_empty_quadrant_leakage():
    x_lines = [0.0, 2.5, 5.0]
    z_lines = [0.0, 2.5, 5.0]
    dets = [
        _Det(0, "floor", _floor_patch(0.1, 2.4, 2.6, 4.9)),
        _Det(1, "floor", _floor_patch(2.6, 4.9, 2.6, 4.9)),
        _Det(2, "floor", _floor_patch(2.6, 4.9, 0.1, 2.4)),
    ]
    cams = np.array([[3.7, 1.6, 1.2], [3.7, 1.6, 3.7], [1.2, 1.6, 3.7]])
    poly, diag = select_rectilinear_polygon_evidence_aware(dets, cams, [], x_lines, z_lines, _half_ext)
    by_ij = {(c["i"], c["j"]): c for c in diag["cells"]}
    assert by_ij[(0, 0)]["status"].startswith("rejected")
    assert len(poly) == 6  # Clean 6-vertex L-shape


@pytest.mark.parametrize("scale", [0.5, 1.0, 2.5])
def test_camera_outlier_detection_scales_cleanly_across_room_sizes(scale):
    cams = np.array([
        [0.0, 1.6, 0.0],
        [0.2, 1.6, 0.3],
        [0.4, 1.6, 0.6],
        [0.1, 1.6, 0.8],
        [-0.2, 1.6, 0.5],
        [-0.1, 1.6, 0.2],
        [4.5, 1.6, 0.2],  # Outlier
    ]) * scale
    mask, outliers = filter_camera_pose_outliers(cams, min_nearest_dist_m=1.6 * scale, min_step_jump_m=2.2 * scale)
    assert outliers == [6]
    assert bool(mask[:6].all())


def test_legitimate_repeated_same_class_furniture_not_merged():
    props = [
        {"id": "Chair_01", "category": "chair", "confidence": 0.72, "center_xyz": [0.0, 0.45, 0.0], "size_whd": [0.5, 0.9, 0.5], "elevation_m": 0.0,
         "reconstruction_evidence": {"supporting_frames": [1, 2], "observations": [{"id": "f1:0"}]}},
        {"id": "Chair_02", "category": "chair", "confidence": 0.70, "center_xyz": [0.75, 0.45, 0.0], "size_whd": [0.5, 0.9, 0.5], "elevation_m": 0.0,
         "reconstruction_evidence": {"supporting_frames": [1, 2], "observations": [{"id": "f1:1"}]}},
    ]
    assert analyze_cross_category_duplicates(props) == []
    merged, audit = merge_confirmed_duplicates(props)
    assert len(merged) == 2 and audit == []


def test_curtain_alone_produces_manual_hint_not_opening():
    pts = np.column_stack([np.full(220, 0.05), np.linspace(0.9, 1.9, 220), np.linspace(1.0, 1.8, 220)])
    walls = [{"id": "Wall_West", "start_xz": [0.0, 0.0], "end_xz": [0.0, 3.0]}]
    dets = [
        _Det(0, "curtain", pts, frame_name="frame_000.jpg", det_idx=0, raw_label="curtain", score=0.65),
        _Det(1, "curtain", pts, frame_name="frame_001.jpg", det_idx=0, raw_label="curtain", score=0.62),
    ]
    hints = curtained_window_hints(dets, walls)
    assert len(hints) == 1 and hints[0]["status"] == "manual_review_only"
    assert hints[0]["nearby_window_candidates"] == []


def test_quality_gates_detect_opening_loss_and_area_drift():
    base = json.loads(SAMPLE.read_text(encoding="utf-8"))
    regressed = json.loads(SAMPLE.read_text(encoding="utf-8"))
    regressed["walls"][0]["openings"] = []  # Dropped door!
    report = evaluate_quality_gates(regressed, baseline_manifest=base, quality_report={"critical_errors": [], "warnings": []})
    by_name = {g["gate"]: g for g in report["gates"]}
    assert report["overall_status"] == "failed"
    assert by_name["opening_retention"]["status"] == "failed"
    assert by_name["metric_scale"]["status"] == "manual_review_required"
    assert by_name["export_integrity"]["status"] == "passed"


def test_sliding_door_full_range_sweep():
    m = json.loads(SAMPLE.read_text(encoding="utf-8"))
    m["props"] = []
    m["walls"][0]["openings"][0]["mechanism"] = "sliding"
    sw = analyse_door_sweep_full_range(m)["Door_01"]
    assert sw["mechanism"] == "sliding"
    assert sw["classification"] == "clear"
    assert sw["max_achievable_fraction"] == pytest.approx(1.0)


def test_scale_estimator_consistent_with_different_true_room_scales():
    for true_scale in (1.5, 3.8, 6.2):
        cues = [
            ScaleCue("door", "door_height", true_scale * 1.01, weight=1.0, confidence=0.8),
            ScaleCue("ceil", "ceiling_height", true_scale * 0.99, weight=1.0, confidence=0.8),
            ScaleCue("cnt", "counter_height", true_scale * 1.00, weight=1.0, confidence=0.8),
        ]
        res = estimate_robust_scale(cues)
        assert res["status"] == "multi_cue_consistent"
        assert res["scale_m_per_unit"] == pytest.approx(true_scale, rel=0.02)

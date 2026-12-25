"""Unit & regression tests for Engine V2.6 dataset isolation, temporal windows & 1-to-1 reprojection."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from src.dataset_registry import (
    assert_dataset_allowed,
    plan_temporal_windows,
    register_dataset_entry,
)
from src.reprojection import evaluate_reprojection_consistency


def test_reserved_holdout_dataset_locked(tmp_path: Path):
    reg = tmp_path / "registry.private.json"
    register_dataset_entry(reg, dataset_id="dev_01", role="development", drive_filename="dev_01.mp4", size_bytes=100)
    register_dataset_entry(reg, dataset_id="hold_02", role="reserved_holdout", drive_filename="hold_02.mp4", size_bytes=200)
    assert assert_dataset_allowed(reg, "dev_01")["role"] == "development"
    with pytest.raises(PermissionError):
        assert_dataset_allowed(reg, "hold_02")
    assert assert_dataset_allowed(reg, "hold_02", allow_reserved=True)["role"] == "reserved_holdout"


def test_temporal_window_planner_overlapping_coverage():
    wins = plan_temporal_windows(90.0, window_s=24.0, overlap_s=6.0, target_frames_per_window=16)
    assert len(wins) >= 4
    assert wins[0]["start_s"] == 0.0
    assert wins[-1]["end_s"] == 90.0
    for i in range(1, len(wins)):
        assert wins[i]["overlap_prev_s"] > 0.0
        assert wins[i]["start_s"] < wins[i - 1]["end_s"]


def test_one_to_one_reprojection_blocks_multi_entity_stealing():
    manifest = {
        "room_id": "synth_1to1",
        "reconstruction_meta": {
            "vggt_preprocess_mode": "pad",
            "alignment": {"r_total": np.eye(3).tolist(), "floor_y_raw": 0.0, "scale_meters_per_unit": 1.0},
        },
        "props": [
            {"id": "Sink_01", "category": "sink", "center_xyz": [0.0, 0.8, 3.0], "size_whd": [0.6, 0.2, 0.5], "elevation_m": 0.7, "yaw_deg": 0.0},
            {"id": "Appliance_03", "category": "appliance", "center_xyz": [0.05, 0.9, 3.0], "size_whd": [0.55, 0.4, 0.45], "elevation_m": 0.7, "yaw_deg": 0.0},
        ],
        "walls": [],
    }
    from src.reprojection import _prop_box_corners_world, project_box_clipped
    K = np.array([[360.0, 0.0, 147.0], [0.0, 360.0, 259.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    ext = np.eye(4, dtype=np.float64)
    app_box, _, _ = project_box_clipped(_prop_box_corners_world(manifest["props"][1]), K, ext, (850, 478), (518, 294), "pad")
    assert app_box is not None
    dets = {"frame_000.jpg": [{"label": "water purifier", "score": 0.8, "box_xyxy": list(app_box)}]}

    r_greedy = evaluate_reprojection_consistency(
        manifest, np.array([ext]), np.array([K]), dets, (850, 478), (518, 294),
        use_category_aliases=True, one_to_one=False,
    )
    r_1to1 = evaluate_reprojection_consistency(
        manifest, np.array([ext]), np.array([K]), dets, (850, 478), (518, 294),
        use_category_aliases=True, one_to_one=True,
    )
    assert r_greedy["matched_projections"] >= 2
    assert r_1to1["matched_projections"] == 1
    assert r_1to1["unique_matched_detections"] == 1
    assert r_1to1["items"][0]["entity_id"] == "Appliance_03"
    assert r_1to1["ambiguous_candidates_count"] >= 1

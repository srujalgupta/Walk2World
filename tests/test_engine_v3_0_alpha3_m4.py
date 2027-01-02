"""Targeted 20-scenario real-world robustness & regression tests (Alpha 3 M4)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from src.cross_room_objects import reconcile_cross_room_objects
from src.house_rehearsal import run_90s_cpu_rehearsal, run_all_16_failure_tests
from src.multi_room import align_windows_sim3_robust, assess_correspondence_observability
from src.pose_graph import Sim3PoseGraph, identity_sim3, verify_loop_closure_proposal
from src.room_segmentation import segment_trajectory_into_rooms
from src.synthetic_multiview_fixture import generate_synthetic_multi_window_run
from src.window_house_bridge import reconstruct_house_from_windows


def test_rehearsal_uses_automatic_bridge_not_fixtures(tmp_path: Path):
    reh = run_90s_cpu_rehearsal(tmp_path / "auto_reh", n_frames=96)
    assert reh["direct_fixture_poses_used"] is False
    assert reh["automatic_alignment_complete"] is True
    bd = reh["bridge_diagnostics"]
    assert bd["input_window_count"] == 9
    assert bd["accepted_edge_count"] >= 8
    assert bd["connected_component_count"] == 1
    assert bd["inferred_room_count"] == 4
    assert reh["glb_valid"] is True

    fails = run_all_16_failure_tests(tmp_path / "fails")
    assert fails["total"] == 16 and fails["all_passed"] is True


def test_targeted_multi_seed_robustness_suite(tmp_path: Path):
    # Test noisy independent multi-window runs across 3 deterministic seeds
    for seed in (11, 22, 33):
        rd, _ = generate_synthetic_multi_window_run(
            tmp_path / f"seed_{seed}",
            num_frames=52,
            window_size=12,
            overlap=4,
            room_count=3,
            point_noise_m=0.015,
            outlier_frac=0.08,
            scale_drift_range=(0.82, 1.30),
            seed=seed,
        )
        res = reconstruct_house_from_windows(rd, tmp_path / f"out_{seed}", export_glb=False)
        diag = res["diagnostics"]
        assert diag["direct_fixture_poses_used"] is False
        assert diag["automatic_alignment_complete"] is True
        assert diag["accepted_edge_count"] >= diag["input_window_count"] - 1

    # Negative: collinear, weak overlap, repeated similar room aliasing, incorrect loop, rotation-only
    t = np.linspace(-2, 2, 12)
    assert assess_correspondence_observability(np.stack([t, np.zeros_like(t), 1e-4 * t], axis=1))["observable"] is False
    assert assess_correspondence_observability(np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], dtype=float))["observable"] is True

    poses = {"w0": identity_sim3(), "w1": {"scale": 1.0, "rotation_3x3": np.eye(3).tolist(), "translation_xyz": [4.0, 0.0, 0.0]}}
    assert verify_loop_closure_proposal(poses, "w1", "w0", {"scale": 1.0, "rotation_3x3": np.eye(3).tolist(), "translation_xyz": [3.9, 0.0, 0.0]}, inlier_count=12, inlier_ratio=0.8, rmse_m=0.05, appearance_similarity=0.90, second_best_similarity=0.87)["accepted"] is False
    assert verify_loop_closure_proposal(poses, "w1", "w0", {"scale": 1.0, "rotation_3x3": Rotation.from_euler("y", 70, degrees=True).as_matrix().tolist(), "translation_xyz": [9.0, 0.0, 0.0]}, inlier_count=12, inlier_ratio=0.8, rmse_m=0.05)["accepted"] is False

    rot_only = segment_trajectory_into_rooms([
        {"frame_idx": 0, "position_xyz": [1.0, 1.5, 1.0]},
        {"frame_idx": 1, "position_xyz": [1.03, 1.5, 1.02], "doorway_crossing": True},
    ])
    assert rot_only["room_count"] == 1

    # Duplicate object through doorway merged cleanly
    rec = reconcile_cross_room_objects([
        {"room_id": "a", "offset_xz": [0, 0], "props": [{"id": "S1", "category": "sofa", "center_xyz": [3.9, 0.45, 1.5], "size_whd": [1.6, 0.85, 0.9], "confidence": 0.9, "visible_through_portal": True}]},
        {"room_id": "b", "offset_xz": [4, 0], "props": [{"id": "S2", "category": "sofa", "center_xyz": [-0.05, 0.45, 1.5], "size_whd": [1.6, 0.85, 0.9], "confidence": 0.75, "visible_through_portal": True}]},
    ], shared_portal_rooms={("a", "b")})
    assert rec["global_object_count"] == 1

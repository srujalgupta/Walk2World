"""Tests for Engine V3.0 Alpha 2 Milestone 4: 16-failure rehearsal, planar observability & multi-seed robustness."""
from __future__ import annotations

import numpy as np
from pathlib import Path
from scipy.spatial.transform import Rotation

from src.house_rehearsal import run_90s_cpu_rehearsal, run_all_16_failure_tests
from src.multi_room import align_windows_sim3_robust, assess_correspondence_observability


def test_correspondence_observability_distinguishes_planar_vs_collinear():
    t = np.linspace(-2, 2, 12)
    collinear = np.stack([t, np.zeros_like(t), 1e-4 * t], axis=1)
    assert assess_correspondence_observability(collinear)["classification"] == "collinear_underconstrained"

    gx, gy = np.meshgrid(np.linspace(-2, 2, 4), np.linspace(-2, 2, 4))
    planar = np.stack([gx.ravel(), gy.ravel(), np.zeros(16)], axis=1)
    obs = assess_correspondence_observability(planar)
    assert obs["observable"] is True
    assert obs["classification"] == "planar_conditionally_observable"

    rng = np.random.default_rng(1)
    pts3d = rng.uniform(-2, 2, size=(16, 3))
    assert assess_correspondence_observability(pts3d)["classification"] == "full_3d_observable"


def test_multi_seed_alignment_robustness_sweep():
    scales = []
    for seed in (10, 20, 30, 40, 50):
        rng = np.random.default_rng(seed)
        src = rng.uniform(-2.5, 2.5, size=(30, 3))
        R = Rotation.from_euler("y", 19.0 + seed * 0.5, degrees=True).as_matrix()
        dst = 1.22 * (src @ R.T) + np.array([1.5, -0.2, 0.7]) + rng.normal(0.0, 0.02, size=src.shape)
        dst[:6] += rng.uniform(1.5, 3.5, size=(6, 3))  # 20% gross outliers
        res = align_windows_sim3_robust(src, dst, inlier_threshold_m=0.16, seed=seed)
        assert res["accepted"] is True
        scales.append(abs(res["scale"] - 1.22))
    assert float(np.median(scales)) < 0.03


def test_90s_rehearsal_and_all_16_failures(tmp_path: Path):
    reh = run_90s_cpu_rehearsal(tmp_path / "reh", n_frames=96)
    assert reh["direct_fixture_poses_used"] is False
    assert reh["automatic_alignment_complete"] is True
    assert reh["bridge_diagnostics"]["input_window_count"] == 9
    assert reh["bridge_diagnostics"]["accepted_edge_count"] >= 8
    assert reh["glb_valid"] is True
    assert reh["nav_status"] == "navigable"

    fails = run_all_16_failure_tests(tmp_path / "fails")
    assert fails["total"] == 16
    assert fails["all_passed"] is True, [t for t in fails["tests"] if not t["passed"]]

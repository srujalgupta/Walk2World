"""Unit tests for Engine V3.0 Alpha 2 Milestone 1: exact window math & GPU resource planning."""
from __future__ import annotations

import pytest

from src.gpu_planning import generate_three_t4_profiles
from src.window_planner import (
    build_exact_frame_schedule,
    exact_max_unique_frames,
    exact_min_windows_for_frames,
    validate_window_coverage,
)


def test_exact_window_coverage_formula_correction():
    # W=16, O=5 -> 6:71, 7:82, 8:93, 9:104
    assert exact_max_unique_frames(6, 16, 5) == 71
    assert exact_max_unique_frames(7, 16, 5) == 82
    assert exact_max_unique_frames(8, 16, 5) == 93
    assert exact_max_unique_frames(9, 16, 5) == 104
    assert exact_min_windows_for_frames(96, 16, 5) == 9
    assert exact_min_windows_for_frames(64, 16, 5) == 6
    assert exact_min_windows_for_frames(93, 16, 5) == 8


@pytest.mark.parametrize("n_frames", [32, 48, 64, 72, 80, 96, 120, 160])
def test_build_exact_frame_schedule_all_counts(n_frames: int):
    frame_ids = [f"gf_{i:04d}" for i in range(n_frames)]
    sched = build_exact_frame_schedule(frame_ids, window_size=16, overlap=5, min_overlap=3)
    val = validate_window_coverage(frame_ids, sched, min_overlap=3)
    assert val["valid"] is True, val
    assert val["covered_unique"] == n_frames
    assert val["missing_frames"] == []
    assert val["intra_window_duplicates"] == []
    assert val["order_issues"] == []
    assert val["window_count"] >= exact_min_windows_for_frames(n_frames, 16, 5)


def test_gpu_three_profiles_corrected_and_honest_margins():
    plan = generate_three_t4_profiles(90.0)
    profs = plan["profiles"]
    assert set(profs.keys()) == {"conservative", "balanced", "high_detail"}
    # Balanced (64-96, W=16, O=5) must require 6-9 windows (NOT 6-8!)
    assert profs["balanced"]["total_windows_range"] == [6, 9]
    # Conservative (W=12) must have larger VRAM safety margin than W=16
    assert profs["conservative"]["vram_safety_margin_gib_range"][0] > profs["balanced"]["vram_safety_margin_gib_range"][0]
    assert plan["runtime_safeguards"]["sequential_model_execution"] is True
    assert plan["runtime_safeguards"]["no_paid_fallback"] is True

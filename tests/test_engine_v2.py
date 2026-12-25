"""Tests for Engine V2 production-path algorithms (ceiling v2, boundary v2, equal-frame bounds)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest

from src.boundary_estimation import select_rectilinear_polygon_evidence_aware
from src.ceiling_estimation import estimate_robust_ceiling_y
from src.evaluation.production_path_bench import run_production_path_ablation


@dataclass
class _Det:
    frame_idx: int
    label: str
    points_aligned: np.ndarray


def _floor_patch(x0, x1, z0, z1, n=22):
    gx, gz = np.meshgrid(np.linspace(x0, x1, n), np.linspace(z0, z1, n))
    return np.column_stack([gx.ravel(), np.zeros(gx.size), gz.ravel()])


def test_plane_filtered_ceiling_rejects_tilted_wall_contaminated_masks():
    gx, gz = np.meshgrid(np.linspace(0, 3, 20), np.linspace(0, 3, 20))
    flat_ceil = np.column_stack([gx.ravel(), np.full(gx.size, 2.80), gz.ravel()])
    # Wall-contaminated tilted ceiling leaning downward steeply (|n_y| < 0.85)
    tilted = np.column_stack([gx.ravel(), 2.80 - 0.90 * gz.ravel(), gz.ravel()])
    dets = [_Det(0, "ceiling", flat_ceil), _Det(1, "ceiling", tilted)]
    raw_y, diag = estimate_robust_ceiling_y(dets, cam_y_med=1.45)
    assert diag["accepted_ceiling_planes"] == 1
    assert diag["rejected_tilted_or_low_ceiling_obs"] == 1
    assert raw_y == pytest.approx(2.80, abs=0.05)


def test_boundary_v2_blocks_sparse_empty_spur_while_preserving_supported_empty_cell():
    x_lines = [0.0, 2.5, 5.0]
    z_lines = [0.0, 2.5, 5.0]
    # Cell (0,0) has camera + full floor; cell (1,0) has NO camera but FULL floor (real empty wing);
    # cell (0,1) has NO camera and only sparse opening ray points (hallway spur).
    dets = [
        _Det(0, "floor", _floor_patch(0.1, 2.4, 0.1, 2.4)),
        _Det(1, "floor", _floor_patch(2.6, 4.9, 0.1, 2.4)),
        _Det(2, "door", np.column_stack([np.linspace(0.5, 1.3, 240), np.linspace(0.1, 2.0, 240), np.full(240, 3.6)])),
    ]
    cams = np.array([[1.2, 1.5, 1.2], [1.4, 1.5, 1.4], [1.0, 1.5, 1.0]])
    _, diag = select_rectilinear_polygon_evidence_aware(
        dets, cams, [], x_lines, z_lines, lambda p: (0.2, 0.2),
        promote_opening_ray_cells=False, require_floor_for_empty_cells=True,
        policy_name="v2_doorway_aware",
    )
    by_ij = {(c["i"], c["j"]): c for c in diag["cells"]}
    assert by_ij[(0, 0)]["status"] == "core_accepted"
    assert by_ij[(1, 0)]["status"] == "core_accepted"  # real empty wing preserved!
    assert by_ij[(0, 1)]["status"].startswith("rejected")  # sparse hallway spur rejected!


def test_production_path_ablation_runs_cleanly_and_ceiling_v2_beats_legacy(tmp_path: Path):
    leg = run_production_path_ablation(
        tmp_path / "leg", boundary_policy="legacy", entrance_policy="legacy", scale_policy="legacy", ceiling_policy="legacy"
    )
    v2 = run_production_path_ablation(
        tmp_path / "v2", boundary_policy="v2_doorway_aware", entrance_policy="evidence_aware", scale_policy="statistical_fusion", ceiling_policy="plane_filtered"
    )
    for name in leg:
        assert leg[name]["critical_errors"] == 0
        assert v2[name]["critical_errors"] == 0
        assert v2[name]["doors"] == 1
        assert v2[name]["ceil_abs_rel"] < leg[name]["ceil_abs_rel"]

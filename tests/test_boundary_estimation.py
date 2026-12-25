"""Regression tests for evidence-aware boundary estimation & camera outlier filtering."""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pytest

from src.boundary_estimation import (
    filter_camera_pose_outliers,
    select_rectilinear_polygon_evidence_aware,
)


@dataclass
class _Det:
    frame_idx: int
    label: str
    points_aligned: np.ndarray


def _prop_half_extents(p):
    return (0.5 * p["size_whd"][0], 0.5 * p["size_whd"][2])


def test_camera_pose_outlier_flags_far_jump_only():
    cams = np.array([
        [0.0, 1.8, 0.0],
        [0.1, 1.8, 0.4],
        [-0.2, 1.8, -0.3],
        [-0.3, 1.8, -0.6],
        [0.2, 1.8, -0.8],
        [0.3, 1.8, -1.0],
        [-3.2, 1.7, -0.5],  # Pose outlier: > 3 m jump from frame 5
    ])
    mask, outliers = filter_camera_pose_outliers(cams)
    assert outliers == [6]
    assert bool(mask[:6].all())
    assert not bool(mask[6])


def test_camera_pose_outlier_keeps_normal_walkthrough():
    cams = np.array([[0.0, 1.7, z] for z in np.linspace(0.0, 3.2, 10)])
    mask, outliers = filter_camera_pose_outliers(cams)
    assert outliers == []
    assert bool(mask.all())


def test_camera_pose_outlier_handles_small_and_nonfinite_inputs():
    tiny = np.array([[0.0, 1.7, 0.0], [5.0, 1.7, 0.0]])
    mask, outliers = filter_camera_pose_outliers(tiny)
    assert outliers == []
    assert bool(mask.all())

    bad = np.array([[0.0, 1.7, 0.0], [np.nan, 1.7, 0.0]])
    mask_b, outliers_b = filter_camera_pose_outliers(bad)
    assert outliers_b == [1]
    assert list(mask_b) == [True, False]


def _make_dense_floor(x0, x1, z0, z1, n=25):
    xs = np.linspace(x0, x1, n)
    zs = np.linspace(z0, z1, n)
    gx, gz = np.meshgrid(xs, zs)
    return np.column_stack([gx.ravel(), np.zeros(gx.size), gz.ravel()])


def test_evidence_aware_promotes_camera_supported_borderline_cell():
    """A ~30-34% corridor cell with multiple cameras bridges core to entrance alcove."""
    x_lines = [0.0, 2.0, 3.2]
    z_lines = [0.0, 2.0, 4.0, 5.5]
    # Core cell (0,0): fully covered floor
    # Entry alcove (0,2): strongly covered floor/wall
    # Bridge cell (0,1): sparse floor strip + 3 camera positions inside -> borderline
    # Empty side cells (1,0), (1,1), (1,2): zero evidence -> MUST remain rejected
    dets = [
        _Det(0, "floor", _make_dense_floor(0.1, 1.9, 0.1, 1.9, 25)),
        _Det(1, "floor", _make_dense_floor(0.1, 1.9, 4.1, 5.4, 22)),
        _Det(2, "floor", _make_dense_floor(0.7, 1.25, 2.05, 3.95, 16)),
        _Det(3, "wall", _make_dense_floor(0.6, 1.4, 5.35, 5.45, 14)),
        _Det(4, "wall", _make_dense_floor(0.6, 1.4, 5.35, 5.45, 14)),
    ]
    cams = np.array([
        [1.0, 1.7, 2.3],
        [1.0, 1.7, 2.9],
        [1.0, 1.7, 3.5],
        [1.0, 1.7, 1.0],
        [0.8, 1.7, 1.2],
    ])
    poly, diag = select_rectilinear_polygon_evidence_aware(
        dets, cams, [], x_lines, z_lines, _prop_half_extents,
    )
    assert not diag["fallback"]
    by_ij = {(c["i"], c["j"]): c for c in diag["cells"]}
    assert by_ij[(0, 0)]["status"] == "core_accepted"
    assert by_ij[(0, 1)]["status"] in ("core_accepted", "borderline_camera_accepted", "borderline_bridge_accepted")
    assert by_ij[(0, 2)]["status"] == "core_accepted"
    # Empty adjacent cells must NOT leak in
    for empty_ij in ((1, 0), (1, 1), (1, 2)):
        assert by_ij[empty_ij]["status"].startswith("rejected")
    xs = [p[0] for p in poly]
    zs = [p[1] for p in poly]
    assert max(xs) == pytest.approx(2.0, abs=0.05)
    assert max(zs) == pytest.approx(5.5, abs=0.05)


def test_evidence_aware_rejects_borderline_cell_without_cameras():
    """A zero-camera ~30% side cell must NOT be promoted just to match borderline cells."""
    x_lines = [0.0, 2.0, 3.6]
    z_lines = [0.0, 2.0]
    dets = [
        _Det(0, "floor", _make_dense_floor(0.1, 1.9, 0.1, 1.9, 25)),
        # Partial floor bleed into (1,0) (~30% occupancy, 0 cameras)
        _Det(1, "floor", _make_dense_floor(2.05, 2.38, 0.2, 1.8, 14)),
    ]
    cams = np.array([[1.0, 1.7, 1.0], [1.2, 1.7, 0.8]])
    poly, diag = select_rectilinear_polygon_evidence_aware(
        dets, cams, [], x_lines, z_lines, _prop_half_extents,
    )
    by_ij = {(c["i"], c["j"]): c for c in diag["cells"]}
    assert by_ij[(0, 0)]["status"] == "core_accepted"
    assert by_ij[(1, 0)]["occ_mean"] >= 0.25
    assert by_ij[(1, 0)]["occ_mean"] < 0.35
    assert by_ij[(1, 0)]["status"].startswith("rejected")
    assert max(p[0] for p in poly) == pytest.approx(2.0, abs=0.05)


def test_evidence_aware_rejects_disconnected_island_and_records_uncertainty():
    x_lines = [0.0, 2.0, 4.0, 6.0]
    z_lines = [0.0, 2.0]
    dets = [
        _Det(0, "floor", _make_dense_floor(0.1, 1.9, 0.1, 1.9, 25)),
        _Det(1, "floor", _make_dense_floor(4.1, 5.9, 0.1, 1.9, 25)),  # disconnected island
    ]
    cams = np.array([[1.0, 1.7, 1.0], [0.9, 1.7, 1.2]])
    poly, diag = select_rectilinear_polygon_evidence_aware(
        dets, cams, [], x_lines, z_lines, _prop_half_extents,
    )
    by_ij = {(c["i"], c["j"]): c for c in diag["cells"]}
    assert by_ij[(0, 0)]["status"] == "core_accepted"
    assert by_ij[(1, 0)]["status"].startswith("rejected")
    assert by_ij[(2, 0)]["status"] == "rejected_disconnected"
    assert "occ_std" in by_ij[(0, 0)]
    assert "margin_to_threshold" in by_ij[(0, 0)]
    assert max(p[0] for p in poly) == pytest.approx(2.0, abs=0.05)


def test_evidence_aware_handles_no_interior_lines_fallback():
    poly, diag = select_rectilinear_polygon_evidence_aware(
        [], np.empty((0, 3)), [], [0.0, 3.0], [0.0, 4.0], _prop_half_extents,
    )
    assert diag["fallback"] is True
    assert poly == [[0.0, 0.0], [3.0, 0.0], [3.0, 4.0], [0.0, 4.0]]


def test_evidence_aware_does_not_expand_for_pose_outlier_camera():
    x_lines = [0.0, 2.0, 4.0]
    z_lines = [0.0, 2.0]
    dets = [
        _Det(0, "floor", _make_dense_floor(0.1, 1.9, 0.1, 1.9, 25)),
        _Det(1, "floor", _make_dense_floor(2.05, 2.38, 0.2, 1.8, 12)),
    ]
    cams = np.array([
        [1.0, 1.7, 1.0],
        [1.1, 1.7, 1.1],
        [0.9, 1.7, 1.0],
        [1.0, 1.7, 0.8],
        [1.1, 1.7, 0.9],
        [3.8, 1.7, 1.0],  # Outlier jump into sparse side cell (1,0)
    ])
    _, diag = select_rectilinear_polygon_evidence_aware(
        dets, cams, [], x_lines, z_lines, _prop_half_extents,
    )
    by_ij = {(c["i"], c["j"]): c for c in diag["cells"]}
    assert 5 in diag["camera_outliers"]
    assert by_ij[(1, 0)]["inlier_camera_indices"] == []
    assert by_ij[(1, 0)]["outlier_camera_indices"] == [5]
    assert by_ij[(1, 0)]["status"].startswith("rejected")


def test_evidence_aware_promotes_adjacent_multiview_opening_ray_cell():
    """A zero-camera borderline cell (0.30..0.35) adjacent to a camera cell with 2+ opening frames."""
    x_lines = [0.0, 2.0]
    z_lines = [0.0, 2.0, 3.6, 5.2]
    # (0,0): dense core with cameras; (0,1): camera corridor;
    # (0,2): zero cameras standing inside, but ~32% occ + >=2 door frames looking in
    dets = [
        _Det(0, "floor", _make_dense_floor(0.1, 1.9, 0.1, 1.9, 25)),
        _Det(1, "floor", _make_dense_floor(0.1, 1.9, 2.1, 3.5, 22)),
        _Det(2, "floor", _make_dense_floor(0.6, 1.35, 3.65, 4.10, 14)),
        _Det(0, "door", _make_dense_floor(0.5, 1.5, 4.35, 4.55, 16)),
        _Det(1, "door", _make_dense_floor(0.5, 1.5, 4.35, 4.55, 16)),
        _Det(2, "wall", _make_dense_floor(0.4, 1.6, 4.35, 4.55, 16)),
    ]
    cams = np.array([
        [1.0, 1.7, 2.4],
        [1.0, 1.7, 2.9],
        [1.0, 1.7, 1.0],
        [0.9, 1.7, 1.2],
        [1.1, 1.7, 1.1],
    ])
    _, diag = select_rectilinear_polygon_evidence_aware(
        dets, cams, [], x_lines, z_lines, _prop_half_extents,
    )
    by_ij = {(c["i"], c["j"]): c for c in diag["cells"]}
    assert by_ij[(0, 2)]["opening_inlier_frames"] == [0, 1]
    assert by_ij[(0, 2)]["status"] in ("core_accepted", "borderline_opening_ray_accepted")

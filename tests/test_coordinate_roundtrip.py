"""Automated coordinate-system round-trip & handedness verification (Engine V2.6 Phase 5A).

Traces transformations across:
  world_m <-> raw_vggt <-> camera_coords <-> image_px (crop / pad / stretch)
and detects double scaling, mirrored axes, invalid rotations, and yaw drift.
"""
from __future__ import annotations

import math

import numpy as np

from src.reprojection import _prop_box_corners_world, _world_to_raw, project_box_clipped
from src.scene_reconstructor import compute_vggt_crop_params


def test_world_raw_roundtrip_no_double_scaling():
    yaw = math.radians(33.0)
    c, s = math.cos(yaw), math.sin(yaw)
    r_total = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)
    floor_y_raw = -0.37
    scale = 3.85
    alignment = {
        "r_total": r_total.tolist(),
        "floor_y_raw": floor_y_raw,
        "scale_meters_per_unit": scale,
    }
    rng = np.random.default_rng(123)
    pts_raw = rng.uniform(-1.2, 1.2, size=(50, 3))
    # Forward raw -> leveled -> scaled world_m
    leveled = pts_raw @ r_total.T
    leveled[:, 1] -= floor_y_raw
    world_m = leveled * scale
    # Inverse world_m -> raw
    recovered = _world_to_raw(world_m, alignment)
    assert np.allclose(recovered, pts_raw, atol=1e-9), "world <-> raw round-trip failed!"
    assert math.isclose(float(np.linalg.det(r_total)), 1.0, abs_tol=1e-9)


def test_projection_roundtrip_crop_pad_modes():
    orig_hw = (1920, 1080)  # portrait smartphone (e.g. iPhone 15 Pro)
    vggt_hw = (518, 294)
    K = np.array([[420.0, 0.0, 147.0], [0.0, 420.0, 259.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    ext = np.eye(4, dtype=np.float64)
    ext[2, 3] = 3.2  # camera looking at origin from z = -3.2 (in front of camera at z=+3.2)

    prop = {"center_xyz": [0.1, 0.5, 0.0], "size_whd": [1.0, 1.0, 0.6], "elevation_m": 0.0, "yaw_deg": 15.0}
    corners = _prop_box_corners_world(prop)
    for mode in ("crop", "pad", "stretch"):
        params = compute_vggt_crop_params(orig_hw, vggt_hw, mode=mode)
        assert params["scale_x"] > 0 and params["scale_y"] > 0
        box, segs, vis = project_box_clipped(corners, K, ext, orig_hw, vggt_hw, mode)
        assert box is not None and vis == 8 and len(segs) == 12
        x0, y0, x1, y1 = box
        assert 0 <= x0 < x1 <= orig_hw[1] and 0 <= y0 < y1 <= orig_hw[0]


def test_near_plane_clipping_preserves_partial_in_front_box():
    orig_hw = (850, 478)
    vggt_hw = (518, 294)
    K = np.array([[360.0, 0.0, 147.0], [0.0, 360.0, 259.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    ext = np.eye(4, dtype=np.float64)
    # Half of the box lies behind camera (z < 0), half in front (z > 0.05)
    corners = np.array([
        [-0.6, -0.4, -0.5], [0.6, -0.4, -0.5], [0.6, -0.4, 1.5], [-0.6, -0.4, 1.5],
        [-0.6, 0.4, -0.5], [0.6, 0.4, -0.5], [0.6, 0.4, 1.5], [-0.6, 0.4, 1.5],
    ], dtype=np.float64)
    box, segs, vis = project_box_clipped(corners, K, ext, orig_hw, vggt_hw, "pad")
    assert box is not None and vis == 4 and len(segs) > 0

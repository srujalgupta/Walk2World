"""Unit tests for conservative mirror/reflection cell diagnostics."""
from __future__ import annotations

from src.reflection_diagnostics import assess_cell_reflection_risk


def test_reflection_risk_flags_mirror_adjacent_no_cam_no_floor_cell():
    cells = [
        # Mirrors room_01 (1,1): 0 cams, 0 flat-floor frames, 36.4% mirror-frame pts, 4 near mirrors
        {"ij": [1, 1], "bounds_xz": [1.5, -0.2, 2.4, 1.4], "area_m2": 1.43,
         "inlier_cams": [], "floor_frames": [], "mirror_frame_pt_fraction": 0.364, "near_mirror_count": 4},
        # Mirrors room_02 (0,1) kitchen L-wing: 0 cams, BUT 5 flat-floor frames -> MUST stay low!
        {"ij": [0, 1], "bounds_xz": [-3.6, 2.1, -1.1, 4.5], "area_m2": 5.99,
         "inlier_cams": [], "floor_frames": [[9, 2495], [8, 2163]], "mirror_frame_pt_fraction": 0.159, "near_mirror_count": 1},
        # Mirrors room_01 (0,1) entry corridor: mirror-adjacent BUT has 4 cameras -> MUST stay low!
        {"ij": [0, 1], "bounds_xz": [-1.4, -0.2, 1.5, 1.4], "area_m2": 4.61,
         "inlier_cams": [0, 1, 2, 3], "floor_frames": [], "mirror_frame_pt_fraction": 0.666, "near_mirror_count": 4},
    ]
    res = assess_cell_reflection_risk(cells)
    assert res[0]["reflection_risk"] == "uncertain_mirror_adjacent"
    assert res[0]["auto_removed"] is False
    assert res[1]["reflection_risk"] == "low"
    assert res[2]["reflection_risk"] == "low"


def test_reflection_risk_uses_mirror_hits_proximity():
    cells = [
        {"ij": [0, 0], "bounds_xz": [0.0, 0.0, 2.0, 2.0], "area_m2": 4.0,
         "inlier_cams": [], "floor_frames": [], "mirror_frame_pt_fraction": 0.50},
    ]
    far_mirror = [{"median_xyz": [10.0, 1.5, 10.0]}]
    near_mirror = [{"median_xyz": [2.2, 1.5, 1.0]}]
    assert assess_cell_reflection_risk(cells, mirror_hits=far_mirror)[0]["reflection_risk"] == "low"
    assert assess_cell_reflection_risk(cells, mirror_hits=near_mirror)[0]["reflection_risk"] == "uncertain_mirror_adjacent"

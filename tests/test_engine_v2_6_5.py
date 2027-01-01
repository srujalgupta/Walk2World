"""Unit & regression tests for Engine V2.6.5 features.

Covers:
1. Canonical boundary polygon deduplication (shifted start, reversed winding,
   collinear vertices, small numerical jitter) + provenance preservation.
2. Explicit confidence-based boundary abstention policy.
3. Frustum/occlusion-aware actual floor visibility (furniture & walls block
   rays to behind-obstacle floor; elevated shelves do not block floor).
4. Optional roughness-map disabling in PBR material loader (fixes specular
   streaks without modifying CC0 assets).
5. Opt-in `v2_6_5_clean` wiring presence in `src/scene_reconstructor.py`.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import shapely.geometry as sg

from src.asset_library import load_stylized_pbr_material
from src.boundary_hypotheses import _canonical_poly_key, evaluate_boundary_hypotheses
from src.floor_visibility import compute_frustum_floor_visibility


def test_canonical_poly_key_invariance() -> None:
    base = sg.Polygon([(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)])
    shifted = sg.Polygon([(4.0, 0.0), (4.0, 3.0), (0.0, 3.0), (0.0, 0.0)])
    reversed_w = sg.Polygon([(0.0, 0.0), (0.0, 3.0), (4.0, 3.0), (4.0, 0.0)])
    collinear = sg.Polygon([(0.0, 0.0), (2.0, 0.0), (4.0, 0.0), (4.0, 1.5), (4.0, 3.0), (0.0, 3.0)])
    jittered = sg.Polygon([(0.004, -0.003), (4.005, 0.002), (3.996, 3.004), (0.002, 2.997)])

    k0 = _canonical_poly_key(base)
    assert k0 == _canonical_poly_key(shifted)
    assert k0 == _canonical_poly_key(reversed_w)
    assert k0 == _canonical_poly_key(collinear)
    assert k0 == _canonical_poly_key(jittered)


def test_boundary_hypotheses_dedup_and_provenance() -> None:
    # A rectangle whose accepted cell equals the bounding rectangle => duplicate hypothesis merged
    poly = [[0.0, 0.0], [4.0, 0.0], [4.0, 3.0], [0.0, 3.0]]
    bd = {
        "cells": [
            {
                "bounds_xz": [0.0, 0.0, 4.0, 3.0],
                "area_m2": 12.0,
                "status": "accepted",
                "occ_mean": 0.8,
                "floor_frac": 0.7,
                "inlier_camera_indices": [0, 1],
            }
        ],
        "camera_outliers": [],
    }
    cams = [[1.0, 1.5, 1.5], [3.0, 1.5, 1.5]]
    res = evaluate_boundary_hypotheses(poly, bd, cams, deduplicate=True)
    assert res["available"] is True
    assert res["deduplicated"] is True
    assert res["duplicate_candidates_merged"] >= 1
    assert res["unique_hypothesis_count"] == 1
    methods = res["hypotheses"][0]["generation_methods"]
    assert "current_fitted" in methods and "bounding_rect_4wall" in methods


def test_boundary_hypotheses_abstention_on_narrow_margin() -> None:
    # L-shaped 6-wall polygon with a small low-occupancy corner cell:
    # bounding_rect_4wall beats it only slightly due to complexity penalty -> must abstain!
    poly = [[0.0, 0.0], [4.0, 0.0], [4.0, 2.0], [3.0, 2.0], [3.0, 3.0], [0.0, 3.0]]
    bd = {
        "cells": [
            {"bounds_xz": [0.0, 0.0, 3.0, 3.0], "area_m2": 9.0, "status": "accepted", "occ_mean": 0.75, "floor_frac": 0.65, "inlier_camera_indices": [0]},
            {"bounds_xz": [3.0, 0.0, 4.0, 2.0], "area_m2": 2.0, "status": "accepted", "occ_mean": 0.70, "floor_frac": 0.60, "inlier_camera_indices": [1]},
        ],
        "camera_outliers": [],
    }
    cams = [[1.5, 1.5, 1.5], [3.5, 1.5, 1.0]]
    res = evaluate_boundary_hypotheses(poly, bd, cams, deduplicate=True, min_margin_to_override=0.25)
    assert res["available"] is True
    if res["best_hypothesis"] != "current_fitted" and res["score_margin_vs_current"] < 0.25:
        assert res["abstained"] is True
        assert res["selected_hypothesis"] == "current_fitted"
        assert res["abstention_reason"] is not None
    # Verify high override threshold always abstains when current is not best
    res_strict = evaluate_boundary_hypotheses(poly, bd, cams, deduplicate=True, min_margin_to_override=5.0)
    assert res_strict["selected_hypothesis"] == "current_fitted"


def test_frustum_floor_visibility_blocks_behind_bed_and_wall() -> None:
    room = [[0.0, 0.0], [6.0, 0.0], [6.0, 4.0], [0.0, 4.0]]
    walls = [
        {"start_xz": [0.0, 0.0], "end_xz": [6.0, 0.0]},
        {"start_xz": [6.0, 0.0], "end_xz": [6.0, 4.0]},
        {"start_xz": [6.0, 4.0], "end_xz": [0.0, 4.0]},
        {"start_xz": [0.0, 4.0], "end_xz": [0.0, 0.0]},
    ]
    # Floor-contact bed centered at x=2.6, z=2.0 spanning x in [1.8, 3.4], z in [1.2, 2.8]
    # Elevated wall shelf at x=4.5, z=0.4 must NOT occlude floor beneath/behind it.
    props = [
        {"id": "Bed_01", "category": "bed", "center_xyz": [2.6, 0.3, 2.0], "size_whd": [1.6, 0.6, 1.6], "elevation_m": 0.0, "yaw_deg": 0.0},
        {"id": "Shelf_01", "category": "shelf", "center_xyz": [4.5, 1.8, 0.4], "size_whd": [1.2, 0.3, 0.3], "elevation_m": 1.65, "yaw_deg": 0.0},
    ]
    cams = [[0.8, 1.5, 2.0]]
    vis = compute_frustum_floor_visibility(room, props, walls, cams, cell_res_m=0.25, max_cam_dist_m=5.5)
    assert vis["available"] is True
    # Total mutually exclusive area equals polygon area
    summed = (
        vis["occupied_floor_m2"]
        + vis["directly_observed_floor_m2"]
        + vis["occluded_floor_m2"]
        + vis["unknown_unseen_floor_m2"]
    )
    assert abs(summed - vis["polygon_floor_area_m2"]) < 0.05
    # Must detect occlusion shadow behind the bed from camera at x=0.8
    assert vis["occluded_floor_m2"] > 0.5
    # Must NOT claim 100% directly observed free floor
    assert vis["directly_observed_free_pct"] < 95.0
    # Check a specific cell behind the bed is occluded
    behind = [c for c in vis["cells"] if 3.8 <= c["x"] <= 4.6 and 1.7 <= c["z"] <= 2.3]
    assert behind and all(c["state"] == "occluded" for c in behind)
    # Check elevated shelf footprint is NOT counted as occupied floor
    under_shelf = [c for c in vis["cells"] if 4.3 <= c["x"] <= 4.7 and 0.3 <= c["z"] <= 0.5]
    assert under_shelf and all(c["state"] != "occupied" for c in under_shelf)


def test_frustum_floor_visibility_wall_blocks_adjacent_room_camera() -> None:
    room = [[0.0, 0.0], [4.0, 0.0], [4.0, 4.0], [0.0, 4.0]]
    walls = [{"start_xz": [0.0, 0.0], "end_xz": [4.0, 0.0]}]
    # Camera outside the room across the wall at z = -0.8
    cams = [[2.0, 1.5, -0.8]]
    vis = compute_frustum_floor_visibility(room, [], walls, cams, cell_res_m=0.4, max_cam_dist_m=6.0)
    assert vis["directly_observed_floor_m2"] == 0.0
    assert vis["occluded_floor_m2"] > 0.0


def test_counter_stone_disable_roughness_map() -> None:
    cc0_dir = Path("assets_cc0/materials/counter_stone")
    if not cc0_dir.exists():
        pytest.skip("assets_cc0/materials/counter_stone not present")
    mat_default = load_stylized_pbr_material("counter_stone", name="cs_default", roughness_override=0.62, disable_roughness_map=False)
    mat_disabled = load_stylized_pbr_material("counter_stone", name="cs_disabled", roughness_override=0.62, disable_roughness_map=True)
    assert mat_default is not None and mat_disabled is not None
    assert mat_default.metallicRoughnessTexture is not None
    assert mat_disabled.metallicRoughnessTexture is None
    assert abs(float(mat_disabled.roughnessFactor) - 0.62) < 1e-4


def test_v2_6_5_clean_wired_everywhere_v2_6_4_clean_is() -> None:
    src = Path("src/scene_reconstructor.py").read_text(encoding="utf-8")
    for i, line in enumerate(src.splitlines(), start=1):
        if '"v2_6_4_clean"' in line and 'elif relation_policy == "v2_6_4_clean":' not in line:
            assert '"v2_6_5_clean"' in line, f"Line {i} references v2_6_4_clean without v2_6_5_clean: {line.strip()}"

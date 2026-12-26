"""Regression tests for Engine V2.6.4 (exact floor coverage, boundary hypotheses,
stage-pure mirror geometry, and strict release evidence validation).
"""
from __future__ import annotations

import json
import pathlib

import pytest

from src.boundary_hypotheses import evaluate_boundary_hypotheses
from src.evaluation.release_validator import validate_test_receipt
from src.floor_coverage import compute_exact_floor_coverage, render_floor_coverage_png
from src.furniture_assemblies import apply_thin_physical_geometry_v263
from src.physical_relationships import audit_physical_relationships_v263


def test_exact_floor_coverage_excludes_elevated_and_deduplicates_overlaps(tmp_path: pathlib.Path) -> None:
    # 4m x 4m room = 16.0 m^2
    poly = [[0.0, 0.0], [4.0, 0.0], [4.0, 4.0], [0.0, 4.0]]
    props = [
        # Two 1x1 m overlapping floor props shifted 0.5m -> union = 1.5 m^2 (NOT 2.0!)
        {"id": "A", "category": "cabinet", "center_xyz": [1.0, 0.5, 1.0], "elevation_m": 0.0, "size_whd": [1.0, 1.0, 1.0], "yaw_deg": 0.0},
        {"id": "B", "category": "cabinet", "center_xyz": [1.5, 0.5, 1.0], "elevation_m": 0.0, "size_whd": [1.0, 1.0, 1.0], "yaw_deg": 0.0},
        # Elevated wall-mounted TV -> must NOT count toward floor_contact!
        {"id": "TV", "category": "tv", "center_xyz": [2.0, 1.5, 0.1], "elevation_m": 1.2, "size_whd": [1.2, 0.7, 0.08], "yaw_deg": 0.0},
        # Adjacent-room prop strictly outside -> clipped area 0.0
        {"id": "Adj", "category": "sink", "center_xyz": [2.0, 0.8, 5.5], "elevation_m": 0.0, "size_whd": [0.6, 0.9, 0.5], "yaw_deg": 0.0, "room_ownership": "adjacent_room"},
        # Partially outside prop -> clipped cleanly to room polygon
        {"id": "Edge", "category": "chair", "center_xyz": [4.0, 0.4, 3.0], "elevation_m": 0.0, "size_whd": [1.0, 0.8, 1.0], "yaw_deg": 0.0},
    ]
    res = compute_exact_floor_coverage(poly, props, camera_centers_m=[[2.0, 1.5, 2.5]])
    assert res["polygon_floor_area_m2"] == pytest.approx(16.0, abs=1e-3)
    # Union = 1.5 (A|B) + 0.5 (half of Edge clipped inside room) = 2.0
    assert res["raw_sum_floor_contact_footprints_m2"] == pytest.approx(2.5, abs=1e-3)
    assert res["floor_contact_footprint_union_m2"] == pytest.approx(2.0, abs=1e-3)
    assert res["footprint_overlap_dedup_m2"] == pytest.approx(0.5, abs=1e-3)
    # Walkable blocker includes elevated TV at 1.2 m (< 1.75 m player height): 1.2 * 0.08 = 0.096 m^2!
    assert res["blocking_footprint_union_m2"] == pytest.approx(2.096, abs=1e-3)
    assert res["navigable_free_area_m2"] == pytest.approx(13.904, abs=1e-3)
    assert res["overhead_footprint_union_m2"] > 0.0
    assert res["adjacent_room_footprint_m2"] == pytest.approx(0.3, abs=1e-3)
    assert res["observed_floor_area_m2"] + res["unknown_area_m2"] == pytest.approx(16.0, abs=1e-2)

    png = render_floor_coverage_png(poly, props, tmp_path / "cov.png", camera_centers_m=[[2.0, 1.5, 2.5]])
    assert png.is_file() and png.stat().st_size > 1000


def test_stage_pure_raw_observation_geometry_never_mixes_moved_center() -> None:
    props = [
        {"id": "Cabinet_01", "category": "cabinet", "center_xyz": [1.8, 0.8, -2.565], "elevation_m": 0.0, "size_whd": [0.669, 1.655, 0.563], "yaw_deg": 0.0},
        {"id": "Tv_01", "category": "mirror", "center_xyz": [1.849, 1.148, -2.664], "elevation_m": 0.632, "size_whd": [0.818, 1.032, 0.355], "yaw_deg": 0.0, "attached_to": "Cabinet_01"},
    ]
    apply_thin_physical_geometry_v263(props, record_raw_stage=True)
    m = props[1]
    assert "raw_observation_geometry" in m
    assert m["raw_observation_geometry"]["center_xyz"] == [1.849, 1.148, -2.664]
    assert m["raw_observation_geometry"]["size_whd"] == [0.818, 1.032, 0.355]
    # Physical mirror moved forward to front (+Z) face & thinned
    assert m["center_xyz"][2] > -2.30
    assert m["size_whd"][2] == 0.045

    rel = audit_physical_relationships_v263(props)
    # Stage-pure raw overlap MUST match the unmoved V2.6.2 box intersection (~0.243 m^3)!
    assert rel["raw_observed_overlap_vol_m3"] == pytest.approx(0.24296, abs=0.002)
    assert rel["physical_overlap_vol_m3"] == 0.0


def test_boundary_hypotheses_avoids_circular_furniture_bias() -> None:
    poly = [[0.0, 0.0], [3.0, 0.0], [3.0, 4.0], [0.0, 4.0]]
    bd = {
        "camera_outliers": [],
        "cells": [
            {"i": 0, "j": 0, "bounds_xz": [0.0, 0.0, 3.0, 4.0], "area_m2": 12.0, "occ_mean": 0.80, "floor_frac": 0.45, "inlier_camera_indices": [0, 1, 2], "status": "core_accepted"},
            {"i": 1, "j": 0, "bounds_xz": [3.0, 0.0, 3.8, 1.2], "area_m2": 0.96, "occ_mean": 0.32, "floor_frac": 0.10, "inlier_camera_indices": [], "opening_inlier_frames": [5], "status": "rejected_borderline_insufficient_evidence"},
        ],
    }
    res = evaluate_boundary_hypotheses(poly, bd, [[1.5, 1.5, 1.0], [1.5, 1.5, 2.0], [1.5, 1.5, 3.0]])
    assert res["circular_furniture_bias_excluded"] is True
    assert res["best_hypothesis"] == "current_fitted"
    assert len(res["hypotheses"]) >= 2


def test_release_validator_rejects_stale_or_failed_receipt(tmp_path: pathlib.Path) -> None:
    stale = tmp_path / "stale.json"
    stale.write_text(json.dumps({"status": "passed", "started_utc": "2026-12-24T12:00:00+00:00", "checks": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="Stale test receipt"):
        validate_test_receipt(stale, min_started_utc="2026-12-26T00:00:00+00:00")

    failed = tmp_path / "failed.json"
    failed.write_text(json.dumps({"status": "failed", "started_utc": "2026-12-26T12:00:00+00:00", "checks": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="not passed"):
        validate_test_receipt(failed, min_started_utc="2026-12-26T00:00:00+00:00")

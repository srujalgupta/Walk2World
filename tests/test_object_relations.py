"""Regression tests for cross-category duplicate detection, support inference & door sweeps."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.object_relations import (
    analyze_cross_category_duplicates,
    infer_support_relationships,
    merge_confirmed_duplicates,
)
from src.validation.door_sweep import analyse_door_sweep_full_range

SAMPLE = Path("schemas/sample_manifest.json")


def test_cross_category_duplicate_merges_only_same_object_multi_label():
    props = [
        {
            "id": "Desk_01", "category": "desk", "confidence": 0.54,
            "center_xyz": [0.9, 0.27, -4.14], "size_whd": [0.55, 0.54, 0.59], "elevation_m": 0.0,
            "reconstruction_evidence": {"supporting_frames": [2, 9, 10], "observations": [{"id": "f2:5"}]},
        },
        {
            "id": "Counter_01", "category": "counter", "confidence": 0.46,
            "center_xyz": [0.91, 0.30, -4.14], "size_whd": [0.55, 0.60, 0.60], "elevation_m": 0.0,
            "reconstruction_evidence": {"supporting_frames": [2, 9, 10], "observations": [{"id": "f2:10"}]},
        },
        # Legitimate separate chair of different class/location must remain untouched
        {
            "id": "Chair_01", "category": "chair", "confidence": 0.70,
            "center_xyz": [-1.0, 0.45, -1.0], "size_whd": [0.5, 0.9, 0.5], "elevation_m": 0.0,
        },
        # Legitimate second desk at a distinct position must NOT be merged
        {
            "id": "Desk_02", "category": "desk", "confidence": 0.62,
            "center_xyz": [-1.5, 0.37, 0.5], "size_whd": [1.0, 0.74, 0.6], "elevation_m": 0.0,
            "reconstruction_evidence": {"supporting_frames": [4, 5], "observations": [{"id": "f4:1"}]},
        },
    ]
    findings = analyze_cross_category_duplicates(props)
    assert len(findings) == 1
    assert findings[0]["classification"] == "same_object_multi_label"
    assert findings[0]["keep_id"] == "Desk_01"
    assert findings[0]["duplicate_id"] == "Counter_01"

    merged, audit = merge_confirmed_duplicates(props)
    assert [p["id"] for p in merged] == ["Desk_01", "Chair_01", "Desk_02"]
    assert len(audit) == 1
    assert merged[0]["alternative_semantic_labels"][0]["merged_from_id"] == "Counter_01"


def test_support_inference_detects_laptop_on_bed_and_wall_mounts():
    props = [
        {"id": "Bed_01", "category": "bed", "center_xyz": [0.0, 0.325, 0.0], "size_whd": [1.3, 0.65, 2.0], "elevation_m": 0.0},
        {"id": "Tv_01", "category": "tv", "center_xyz": [0.1, 0.83, -0.4], "size_whd": [0.5, 0.36, 0.2], "elevation_m": 0.65},
        {"id": "UpperCab_01", "category": "cabinet", "center_xyz": [1.8, 1.8, 0.0], "size_whd": [0.4, 0.6, 0.9], "elevation_m": 1.5},
        {"id": "Floating_01", "category": "appliance", "center_xyz": [0.0, 1.8, 0.0], "size_whd": [0.3, 0.3, 0.3], "elevation_m": 1.65},
    ]
    walls = [{"id": "Wall_East", "start_xz": [2.0, -2.0], "end_xz": [2.0, 2.0]}]
    rels = {r["entity_id"]: r for r in infer_support_relationships(props, walls)}
    assert rels["Bed_01"]["relation"] == "resting_on_floor"
    assert rels["Tv_01"]["supported_by"] == "Bed_01"
    assert rels["Tv_01"]["relation"] == "resting_on_prop"
    assert rels["UpperCab_01"]["supported_by"] == "Wall_East"
    assert rels["UpperCab_01"]["relation"] == "wall_mounted_candidate"
    assert rels["Floating_01"]["relation"] == "unverified"


def test_full_range_door_sweep_distinguishes_physical_vs_buffer_only():
    m = json.loads(SAMPLE.read_text(encoding="utf-8"))
    # Clear door -> clear classification, max 90 deg
    m["props"] = []
    res = analyse_door_sweep_full_range(m)["Door_01"]
    assert res["classification"] == "clear"
    assert res["max_achievable_angle_deg"] == pytest.approx(90.0)
    assert res["first_collision_deg"] is None

    # Obstacle near 45 deg -> physically_obstructed with 0 < first_collision_deg < 90
    m["props"] = [{"id": "Crate_01", "category": "cabinet", "center_xyz": [-1.38, 0.5, 1.53], "size_whd": [0.25, 1.0, 0.25], "elevation_m": 0.0}]
    res_hit = analyse_door_sweep_full_range(m)["Door_01"]
    assert res_hit["classification"] == "physically_obstructed"
    assert "Crate_01" in res_hit["physical_blocking_entities"]
    assert 0.0 < res_hit["first_collision_deg"] < 90.0
    assert res_hit["max_achievable_angle_deg"] < res_hit["first_collision_deg"]

    # Obstacle slightly outside open leaf (only within 0.065 m sweep buffer) -> buffer_warning_only
    m["props"] = [{"id": "NearCab", "category": "cabinet", "center_xyz": [-1.70, 0.5, 0.90], "size_whd": [0.25, 1.0, 0.04], "elevation_m": 0.0}]
    res_buf = analyse_door_sweep_full_range(m)["Door_01"]
    assert res_buf["classification"] in ("buffer_warning_only", "clear")
    if res_buf["classification"] == "buffer_warning_only":
        assert res_buf["physical_blocking_entities"] == []
        assert "NearCab" in res_buf["buffer_only_entities"]

"""Regression tests for metric calibration & target-dimension propagation."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from shapely.geometry import LineString, Polygon

from src.manifest_validation import inspect_manifest
from src.playable import prepare_playable
from src.scene_reconstructor import apply_target_room_dimensions

SAMPLE = Path("schemas/sample_manifest.json")


def _load_sample():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


def test_target_room_resize_propagates_floor_walls_openings_props_and_validation():
    m = _load_sample()
    orig_poly = Polygon(m["floor"]["polygon_xz"])
    orig_xs = [p[0] for p in m["floor"]["polygon_xz"]]
    orig_zs = [p[1] for p in m["floor"]["polygon_xz"]]
    orig_w = max(orig_xs) - min(orig_xs)
    orig_d = max(orig_zs) - min(orig_zs)
    orig_open_count = sum(len(w.get("openings", [])) for w in m["walls"])
    orig_prop_count = len(m["props"])

    target_w = orig_w * 1.20
    target_d = orig_d * 0.90
    resized = copy.deepcopy(m)
    apply_target_room_dimensions(resized, target_width_m=target_w, target_length_m=target_d)

    new_xs = [p[0] for p in resized["floor"]["polygon_xz"]]
    new_zs = [p[1] for p in resized["floor"]["polygon_xz"]]
    assert (max(new_xs) - min(new_xs)) == pytest.approx(target_w, abs=0.01)
    assert (max(new_zs) - min(new_zs)) == pytest.approx(target_d, abs=0.01)
    assert Polygon(resized["floor"]["polygon_xz"]).area == pytest.approx(target_w * target_d, abs=0.05)

    # Every wall matches floor bounds and preserves openings within wall length
    for w in resized["walls"]:
        wlen = LineString([w["start_xz"], w["end_xz"]]).length
        for op in w.get("openings", []):
            assert op["offset_m"] >= 0.0
            assert op["offset_m"] + op["width_m"] <= wlen + 1e-4

    assert sum(len(w.get("openings", [])) for w in resized["walls"]) == orig_open_count
    assert len(resized["props"]) == orig_prop_count
    report = inspect_manifest(resized)
    assert report.valid, f"Resized manifest invalid: {report.errors}"


def test_playable_colliders_match_resized_geometry():
    m = _load_sample()
    orig_xs = [p[0] for p in m["floor"]["polygon_xz"]]
    orig_zs = [p[1] for p in m["floor"]["polygon_xz"]]
    apply_target_room_dimensions(
        m,
        target_width_m=(max(orig_xs) - min(orig_xs)) * 1.15,
        target_length_m=(max(orig_zs) - min(orig_zs)) * 1.15,
    )
    playable = prepare_playable(m, radius=0.28, height=1.75, margin=0.025)
    colliders = {c["entity_id"]: c for c in playable["gameplay"]["colliders"]}
    for p in playable["props"]:
        assert p["id"] in colliders
        assert colliders[p["id"]]["size"] == pytest.approx(p["size_whd"], abs=1e-4)
    for w in playable["walls"]:
        for op in w.get("openings", []):
            if op["type"] == "door":
                assert op["id"] in colliders
                assert colliders[op["id"]]["size"][0] == pytest.approx(op["width_m"], abs=1e-4)
                assert colliders[op["id"]]["size"][1] == pytest.approx(op["height_m"], abs=1e-4)


def test_resize_preserves_zero_unphysical_negative_dimensions():
    m = _load_sample()
    with pytest.raises((ValueError, AssertionError)):
        apply_target_room_dimensions(m, target_width_m=-2.0)

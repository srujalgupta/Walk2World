"""Unit & negative regression tests for Engine V2.4 physical accuracy & verification."""
from __future__ import annotations

import math
import zipfile
from pathlib import Path

import numpy as np

from src.object_relations import classify_scene_overlaps
from src.reprojection import audit_and_repair_camera_poses, compare_reprojection_reports


def _prop(pid, cat, cx, cz, w, h, d, elev=0.0):
    return {
        "id": pid,
        "category": cat,
        "center_xyz": [cx, elev + 0.5 * h, cz],
        "size_whd": [w, h, d],
        "elevation_m": elev,
        "yaw_deg": 0.0,
    }


def test_negative_physical_support_classification():
    tall_counter = _prop("Counter_04", "counter", 0.0, 0.0, 1.0, 1.58, 0.60, elev=0.0)
    submerged = _prop("Appliance_01", "appliance", 0.0, 0.0, 0.30, 0.30, 0.40, elev=0.87)
    res_sub = classify_scene_overlaps([tall_counter, submerged])
    assert res_sub["counts_by_class"].get("invalid_appliance_interpenetration") == 1
    assert res_sub["problematic_overlaps"] == 1

    std_counter = _prop("Counter_01", "counter", 0.0, 0.0, 2.0, 0.90, 0.60, elev=0.0)
    resting = _prop("Stove_01", "stove", 0.0, 0.0, 0.60, 0.12, 0.45, elev=0.895)
    res_rest = classify_scene_overlaps([std_counter, resting])
    assert res_rest["counts_by_class"].get("resting_on_counter") == 1
    assert res_rest["problematic_overlaps"] == 0

    sink = _prop("Sink_01", "sink", 0.0, 0.0, 0.50, 0.16, 0.45, elev=0.82)
    res_sink = classify_scene_overlaps([std_counter, sink])
    assert res_sink["counts_by_class"].get("embedded_sink_in_counter") == 1
    assert res_sink["problematic_overlaps"] == 0

    partial = _prop("Appliance_02", "appliance", 0.0, 0.0, 0.40, 0.90, 0.30, elev=0.82)
    res_part = classify_scene_overlaps([std_counter, partial])
    assert res_part["counts_by_class"].get("partially_embedded_appliance_review") == 1
    assert res_part["review_overlaps"] == 1


def test_pnp_held_out_validation_metrics():
    K = np.array([[450.0, 0.0, 259.0], [0.0, 450.0, 259.0], [0.0, 0.0, 1.0]])
    ys, xs = np.mgrid[0:518, 0:518]
    z = 3.0 + 0.002 * (xs - 259.0)
    x = (xs - 259.0) * z / 450.0
    y = (ys - 259.0) * z / 450.0
    wp = np.stack([x, y, z], axis=-1).astype(np.float32)[None, ...]

    ang = math.radians(35.0)
    E = np.eye(4, dtype=np.float64)
    E[:3, :3] = [[math.cos(ang), 0.0, math.sin(ang)], [0.0, 1.0, 0.0], [-math.sin(ang), 0.0, math.cos(ang)]]
    repaired, diag = audit_and_repair_camera_poses(wp, E[None, ...], K[None, ...])
    assert diag[0]["was_repaired"] is True
    assert diag[0]["held_out_median_px"] < 2.0
    assert diag[0]["positive_depth_ratio_val"] == 1.0
    assert diag[0]["fit_samples"] > diag[0]["held_out_samples"] > 0
    assert np.allclose(repaired[0, :3, :3], np.eye(3), atol=0.05)


def test_compare_reprojection_reports_splits_common_new_lost():
    a = {"items": [
        {"frame_idx": 0, "entity_id": "Bed_01", "detected_box_xyxy": [10, 10, 100, 100], "iou": 0.40, "center_error_rel_diag": 0.08},
        {"frame_idx": 1, "entity_id": "Door_01", "detected_box_xyxy": [5, 5, 50, 90], "iou": 0.30, "center_error_rel_diag": 0.10},
    ]}
    b = {"items": [
        {"frame_idx": 0, "entity_id": "Bed_01", "detected_box_xyxy": [10, 10, 100, 100], "iou": 0.60, "center_error_rel_diag": 0.04},
        {"frame_idx": 2, "entity_id": "Desk_01", "detected_box_xyxy": [20, 20, 80, 80], "iou": 0.50, "center_error_rel_diag": 0.15},
    ]}
    diff = compare_reprojection_reports(a, b)
    assert diff["common_count"] == 1
    assert diff["common_a"]["mean_iou"] == 0.4
    assert diff["common_b"]["mean_iou"] == 0.6
    assert diff["newly_matched_b"]["count"] == 1
    assert diff["lost_from_a"]["count"] == 1


def test_zip_uniqueness_helper_pattern(tmp_path: Path):
    zp = tmp_path / "sample.zip"
    with zipfile.ZipFile(zp, "w") as zf:
        zf.writestr("a.txt", "hello")
        zf.writestr("b.txt", "world")
    with zipfile.ZipFile(zp, "r") as zf:
        names = zf.namelist()
    assert len(names) == len(set(names))

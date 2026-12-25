"""Engine V2.2 unit & integration tests (dedup, counter continuity, overlaps, PBR roughness, reprojection, orientation)."""
from __future__ import annotations

import numpy as np
import pytest

from src.object_relations import (
    analyze_upper_cabinet_duplicates,
    audit_entrance_orientation,
    classify_scene_overlaps,
    merge_confirmed_duplicates,
)
from src.reprojection import evaluate_reprojection_consistency
from src.scene_reconstructor import _connect_collinear_counters
from src.texture_extractor import synthesize_pbr_maps


def test_upper_cabinet_duplicate_detection_and_lossless_merge():
    props = [
        {"id": "Cabinet_03", "category": "cabinet", "center_xyz": [-1.0, 1.80, 4.70], "size_whd": [0.80, 0.52, 0.40], "yaw_deg": 180.0, "elevation_m": 1.54, "confidence": 0.45},
        {"id": "Cabinet_06", "category": "cabinet", "center_xyz": [-0.86, 1.65, 4.72], "size_whd": [0.88, 0.77, 0.34], "yaw_deg": 180.0, "elevation_m": 1.27, "confidence": 0.33},
        # Disjoint lower cabinet directly below must NOT merge
        {"id": "Cabinet_04", "category": "cabinet", "center_xyz": [-0.90, 0.38, 4.70], "size_whd": [1.80, 0.76, 0.40], "yaw_deg": 180.0, "elevation_m": 0.0, "confidence": 0.41},
    ]
    dups = analyze_upper_cabinet_duplicates(props)
    assert len(dups) == 1
    assert dups[0]["keep_id"] == "Cabinet_03"
    assert dups[0]["duplicate_id"] == "Cabinet_06"

    merged, audit = merge_confirmed_duplicates(props, include_upper_cabinets=True)
    assert [p["id"] for p in merged] == ["Cabinet_03", "Cabinet_04"]
    assert len(audit) == 1
    assert merged[0]["alternative_semantic_labels"][0]["merged_from_id"] == "Cabinet_06"


def test_collinear_counter_gap_closed_without_merging_island():
    props = [
        {"id": "Counter_02", "category": "counter", "center_xyz": [0.48, 0.47, 4.01], "size_whd": [1.76, 0.94, 0.82], "yaw_deg": 180.0, "elevation_m": 0.0},
        {"id": "Counter_03", "category": "counter", "center_xyz": [-1.31, 0.47, 4.05], "size_whd": [0.66, 0.94, 0.75], "yaw_deg": 180.0, "elevation_m": 0.0},
        # Distant counter / island on opposite wall must remain separate
        {"id": "Counter_04", "category": "counter", "center_xyz": [-1.46, 0.47, 2.44], "size_whd": [0.94, 0.94, 0.48], "yaw_deg": 0.0, "elevation_m": 0.0},
    ]
    out = _connect_collinear_counters(props)
    assert [p["id"] for p in out] == ["Counter_02", "Counter_04"]
    assert out[0]["size_whd"][0] == pytest.approx(3.00, abs=0.05)


def test_classify_scene_overlaps_distinguishes_supported_vs_duplicate():
    props = [
        {"id": "Counter_01", "category": "counter", "center_xyz": [0.0, 0.45, 0.0], "size_whd": [2.0, 0.9, 0.6], "yaw_deg": 0.0, "elevation_m": 0.0},
        {"id": "Sink_01", "category": "sink", "center_xyz": [0.0, 0.95, 0.0], "size_whd": [0.5, 0.16, 0.45], "yaw_deg": 0.0, "elevation_m": 0.87},
        {"id": "Cabinet_A", "category": "cabinet", "center_xyz": [0.0, 1.7, -0.1], "size_whd": [0.8, 0.5, 0.35], "yaw_deg": 0.0, "elevation_m": 1.45},
        {"id": "Cabinet_B", "category": "cabinet", "center_xyz": [0.05, 1.65, -0.1], "size_whd": [0.8, 0.55, 0.35], "yaw_deg": 0.0, "elevation_m": 1.38},
    ]
    rep = classify_scene_overlaps(props)
    classes = {p["classification"] for p in rep["pairs"]}
    assert "embedded_sink_in_counter" in classes
    assert "upper_cabinet_duplicate" in classes
    assert rep["problematic_overlaps"] == 1


def test_entrance_orientation_right_handed_left_side():
    manifest = {
        "walls": [{"id": "W_West", "start_xz": [0.0, 0.0], "end_xz": [0.0, 4.0], "openings": [{"id": "Door_01", "type": "door", "offset_m": 1.5, "width_m": 0.8}]}],
        "props": [{"id": "Slab_Left", "category": "counter", "center_xyz": [1.5, 0.45, 0.4]}],
    }
    res = audit_entrance_orientation(manifest)
    assert len(res) == 1
    assert res[0]["inward_normal_xz"] == [1.0, 0.0]
    assert res[0]["props_relative"][0]["side"] == "left"


def test_granite_roughness_map_has_no_mirror_specular_fireflies():
    rng = np.random.default_rng(7)
    # Dark speckled granite with bright white mineral flecks
    granite = np.full((128, 128, 3), 35, dtype=np.uint8)
    flecks = rng.random((128, 128)) > 0.92
    granite[flecks] = [245, 245, 245]
    _, mr_img, _ = synthesize_pbr_maps(granite, surface_kind="counter")
    rough_g = np.asarray(mr_img)[:, :, 1]
    assert int(rough_g.min()) >= 122  # >= ~0.48 satin stone (never 32/0.125!)
    assert int(rough_g.max()) <= 196


def test_reprojection_consistency_matches_projected_box():
    manifest = {
        "reconstruction_meta": {
            "vggt_preprocess_mode": "stretch",
            "alignment": {
                "r_total": np.eye(3).tolist(),
                "floor_y_raw": 0.0,
                "scale_meters_per_unit": 1.0,
            },
        },
        "walls": [],
        "props": [{"id": "Bed_01", "category": "bed", "center_xyz": [0.0, 0.3, 3.0], "size_whd": [1.6, 0.6, 1.8], "yaw_deg": 0.0, "elevation_m": 0.0}],
    }
    K = np.array([[200.0, 0.0, 128.0], [0.0, 200.0, 128.0], [0.0, 0.0, 1.0]])
    ext = np.hstack([np.eye(3), np.zeros((3, 1))])
    dets = {"frame_000.jpg": [{"label": "bed", "score": 0.9, "box_xyxy": [45, 120, 210, 210]}]}
    rep = evaluate_reprojection_consistency(manifest, ext[None, ...], K[None, ...], dets, (256, 256), (256, 256))
    assert rep["status"] == "evaluated"
    assert rep["matched_projections"] == 1
    assert rep["mean_iou"] > 0.35

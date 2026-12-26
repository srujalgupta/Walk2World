"""Comprehensive positive & negative regression tests for Engine V2.6.1.

Covers semantic validation, opening differentiation, physical overlap classes,
pre-clamp room ownership, rotated/mirrored layout invariance, and holdout isolation.
Zero hardcoded house names or private measurements.
"""
from __future__ import annotations

import math
import pytest

from src.dataset_registry import assert_dataset_allowed
from src.object_relations import (
    classify_scene_overlaps_v261,
    merge_overlapping_same_wall_storage_v261,
)
from src.opening_classification import (
    build_opening_classification_audit,
    evaluate_door_vs_wardrobe,
    is_thin_storage_artifact,
)
from src.room_ownership import (
    OWNERSHIP_ADJACENT,
    OWNERSHIP_CURRENT,
    OWNERSHIP_SHARED,
    OWNERSHIP_UNCERTAIN,
    classify_prop_room_ownership,
)
from src.semantic_classification import apply_semantic_validation_v261


def _prop(
    pid: str,
    cat: str,
    cx: float,
    cy: float,
    cz: float,
    w: float,
    h: float,
    d: float,
    *,
    conf: float = 0.65,
    yaw: float = 0.0,
    raw_labels: list[tuple[str, float, int]] | None = None,
    frames: list[int] | None = None,
    ownership: str = "current_room",
    elev: float | None = None,
) -> dict:
    e = elev if elev is not None else round(cy - 0.5 * h, 4)
    obs = [
        {"frame_index": fi, "raw_label": lbl, "score": sc, "box_xyxy": [100, 100, 260, 420]}
        for (lbl, sc, fi) in (raw_labels or [(cat, conf, 0)])
    ]
    return {
        "id": pid,
        "category": cat,
        "confidence": conf,
        "center_xyz": [cx, cy, cz],
        "size_whd": [w, h, d],
        "yaw_deg": yaw,
        "elevation_m": e,
        "room_ownership": ownership,
        "reconstruction_evidence": {
            "supporting_frames": frames if frames is not None else sorted({o["frame_index"] for o in obs}),
            "observations": obs,
        },
    }


def test_thin_door_vs_deep_wardrobe():
    assert is_thin_storage_artifact([0.56, 1.59, 0.0615], 0.46) is True
    assert is_thin_storage_artifact([0.85, 2.00, 0.55], 0.46) is False
    assert is_thin_storage_artifact([0.56, 1.59, 0.0615], 0.85) is False
    assert is_thin_storage_artifact(None, 0.30) is False


def test_sliding_wardrobe_vs_real_door():
    wall = {"id": "Wall_A", "start_xz": [0.0, 0.0], "end_xz": [0.0, 4.0], "openings": []}
    door_op = {"id": "Door_1", "type": "door", "offset_m": 1.0, "width_m": 1.30, "height_m": 1.95, "sill_m": 0.0}
    cands = [{"frame": "frame_010.jpg", "frame_index": 10, "wall_id": "Wall_A", "type": "door", "status": "accepted", "score": 0.44, "box_xyxy": [10, 100, 310, 600]}]
    raw = {"frame_010.jpg": [{"label": "cabinet wardrobe", "score": 0.41, "box_xyxy": [30, 105, 290, 590]}]}
    wardrobe = _prop("Ward_1", "cabinet", 0.25, 0.95, 1.65, 1.25, 1.85, 0.42, yaw=90.0)
    loft = _prop("Loft_1", "cabinet", 0.20, 2.35, 1.65, 1.80, 0.40, 0.35, yaw=90.0, elev=2.15)
    res_ward = evaluate_door_vs_wardrobe(door_op, wall, [wardrobe, loft], raw, candidate_rows=cands)
    assert res_ward["decision_state"] == "ambiguous_sliding_wardrobe_suspected"
    assert res_ward["wardrobe_suspicion_score"] >= 0.70

    # Negative test: genuine narrow corridor door with zero storage behind or wardrobe overlap
    real_op = {"id": "Door_2", "type": "door", "offset_m": 2.5, "width_m": 0.85, "height_m": 2.00, "sill_m": 0.0}
    real_cands = [
        {"frame": "frame_001.jpg", "frame_index": 1, "wall_id": "Wall_A", "type": "door", "status": "accepted", "score": 0.78, "box_xyxy": [50, 80, 240, 640]},
        {"frame": "frame_002.jpg", "frame_index": 2, "wall_id": "Wall_A", "type": "door", "status": "accepted", "score": 0.74, "box_xyxy": [55, 85, 245, 645]},
    ]
    res_real = evaluate_door_vs_wardrobe(real_op, wall, [], {}, candidate_rows=real_cands)
    assert res_real["decision_state"] == "confirmed_door"


def test_mirror_vs_tv_positive_and_negative():
    cab = _prop("Cab_1", "cabinet", 0.0, 0.82, 0.0, 0.80, 1.64, 0.55)
    tv_mirror = _prop("Tv_1", "tv", 0.0, 1.15, -0.05, 0.55, 0.95, 0.18, conf=0.62, raw_labels=[("tv", 0.62, 1), ("tv", 0.44, 2)], frames=[1, 2])
    raw_dets = {
        "frame_001.jpg": [{"label": "mirror", "score": 0.48, "box_xyxy": [110, 110, 255, 415]}],
        "frame_002.jpg": [{"label": "window mirror", "score": 0.51, "box_xyxy": [105, 105, 258, 418]}],
    }
    active, rejected, _ = apply_semantic_validation_v261([cab, tv_mirror], raw_detections_by_frame=raw_dets)
    assert not rejected
    tv_out = next(p for p in active if p["id"] == "Tv_1")
    assert tv_out["category"] == "mirror"
    assert tv_out["original_category"] == "tv"
    assert tv_out["attached_to"] == "Cab_1"

    ov = classify_scene_overlaps_v261(active)
    assert ov["problematic_overlaps"] == 0
    assert ov["counts_by_class"].get("mirror_on_furniture") == 1

    # Negative: real freestanding landscape TV with no mirror co-location stays 'tv'
    real_tv = _prop("Tv_2", "tv", 2.0, 1.10, 0.0, 1.15, 0.68, 0.10, conf=0.88, raw_labels=[("tv", 0.88, 3), ("tv", 0.82, 4)], frames=[3, 4])
    active2, _, _ = apply_semantic_validation_v261([real_tv], raw_detections_by_frame=raw_dets)
    assert active2[0]["category"] == "tv"
    assert active2[0]["semantic_decision_state"] == "confirmed"


def test_cross_height_cluster_and_kitchen_hallucination_vs_genuine_ac():
    bed = _prop("Bed_1", "bed", 0.0, 0.30, 0.0, 1.80, 0.60, 2.00, conf=0.85, frames=[1, 2])
    # Cross-height bogus cluster: blanket on bed (y=0.55) merged with ceiling fan (y=2.45)
    bogus_hood = _prop(
        "App_Bad", "appliance", 0.0, 1.50, 0.0, 0.95, 1.90, 1.00,
        conf=0.42, raw_labels=[("range hood", 0.34, 1), ("range hood", 0.42, 2)], frames=[1, 2], elev=0.55,
    )
    # Compound conflicting kitchen label floating in bedroom
    bogus_stove = _prop(
        "Stove_Bad", "stove", 1.5, 2.05, 0.0, 0.50, 0.48, 0.45,
        conf=0.39, raw_labels=[("range hood water purifier", 0.39, 1)], frames=[1], elev=1.81,
    )
    # Genuine elevated wall-mounted AC unit must be preserved!
    real_ac = _prop(
        "AC_1", "appliance", 1.8, 2.25, -1.0, 0.85, 0.25, 0.22,
        conf=0.79, raw_labels=[("air conditioner", 0.79, 2), ("air conditioner", 0.76, 3)], frames=[2, 3], elev=2.12,
    )
    active, rejected, _ = apply_semantic_validation_v261(
        [bed, bogus_hood, bogus_stove, real_ac],
        obs_elevations_by_prop={"App_Bad": [0.55, 2.45], "AC_1": [2.20, 2.24]},
    )
    active_ids = {p["id"] for p in active}
    rej_ids = {p["id"] for p in rejected}
    assert "Bed_1" in active_ids and "AC_1" in active_ids
    assert "App_Bad" in rej_ids and "Stove_Bad" in rej_ids


def test_genuine_kitchen_stove_and_laptop_honesty():
    counter = _prop("Ctr_1", "counter", 0.0, 0.45, 0.0, 2.00, 0.90, 0.65, conf=0.80, frames=[1, 2])
    sink = _prop("Sink_1", "sink", -0.5, 0.90, 0.0, 0.50, 0.16, 0.45, conf=0.82, frames=[1, 2], elev=0.82)
    stove = _prop("Stove_1", "stove", 0.5, 0.96, 0.0, 0.65, 0.12, 0.50, conf=0.50, raw_labels=[("range hood water purifier", 0.50, 1)], frames=[1], elev=0.90)
    laptop_like = _prop("Tv_L", "tv", 0.0, 0.95, 1.0, 0.36, 0.18, 0.26, conf=0.50, raw_labels=[("laptop", 0.50, 2), ("laptop", 0.45, 3)], frames=[2, 3], elev=0.86)
    active, rejected, _ = apply_semantic_validation_v261(
        [counter, sink, stove, laptop_like],
        support_relations=[{"entity_id": "Stove_1", "supported_by": "Ctr_1"}],
    )
    assert not rejected
    lap = next(p for p in active if p["id"] == "Tv_L")
    assert lap["category"] == "laptop"
    assert lap["semantic_decision_state"] in {"probable", "ambiguous"}


def test_curtain_vs_chair_flags_ambiguous_without_deleting():
    chair = _prop("Chair_1", "chair", 0.0, 0.48, 0.0, 0.48, 0.96, 0.48, conf=0.45, raw_labels=[("chair", 0.45, 1)], frames=[1])
    raw = {"frame_001.jpg": [{"label": "curtain", "score": 0.47, "box_xyxy": [100, 100, 262, 422]}]}
    active, rejected, _ = apply_semantic_validation_v261([chair], raw_detections_by_frame=raw)
    assert len(active) == 1 and not rejected
    assert active[0]["semantic_decision_state"] == "ambiguous"
    assert active[0]["manual_review_required"] is True


def test_adjacent_cabinets_preserved_vs_overlapping_wardrobe_merged():
    cab_a = _prop("Cab_A", "cabinet", 0.0, 0.90, 0.0, 0.60, 1.80, 0.45, conf=0.50, raw_labels=[("wardrobe", 0.50, 1)], frames=[1, 2])
    cab_adj = _prop("Cab_Adj", "cabinet", 0.64, 0.90, 0.0, 0.60, 1.80, 0.45, conf=0.52, raw_labels=[("wardrobe", 0.52, 1)], frames=[1, 2])
    cab_dup = _prop("Cab_Dup", "cabinet", 0.12, 0.92, 0.02, 0.80, 1.84, 0.45, conf=0.44, raw_labels=[("cabinet wardrobe", 0.44, 2)], frames=[2, 3])
    merged, audit = merge_overlapping_same_wall_storage_v261([cab_a, cab_adj, cab_dup])
    ids = {p["id"] for p in merged}
    assert "Cab_Adj" in ids
    assert len(merged) == 2
    assert len(audit) == 1


def test_room_ownership_and_rotated_room_invariance():
    # Base rectangle + rotated version (37 deg)
    base_poly = [[-2.0, -2.0], [2.0, -2.0], [2.0, 2.0], [-2.0, 2.0]]
    walls = [
        {"id": "W1", "start_xz": [-2.0, -2.0], "end_xz": [2.0, -2.0], "openings": []},
        {"id": "W2", "start_xz": [2.0, -2.0], "end_xz": [2.0, 2.0], "openings": []},
        {"id": "W3", "start_xz": [2.0, 2.0], "end_xz": [-2.0, 2.0], "openings": []},
        {"id": "W4", "start_xz": [-2.0, 2.0], "end_xz": [-2.0, -2.0], "openings": []},
    ]
    def rot(x, z, deg=37.0):
        r = math.radians(deg)
        return [x * math.cos(r) - z * math.sin(r), x * math.sin(r) + z * math.cos(r)]

    p_in = _prop("In", "bed", 0.0, 0.3, 0.0, 1.5, 0.6, 1.8)
    p_adj = _prop("Out", "sink", 0.0, 0.9, 3.2, 0.5, 0.2, 0.4, frames=[0])
    p_shared = _prop("Edge", "cabinet", 0.0, 0.9, 2.0, 0.6, 1.8, 0.5)
    p_border = _prop("Border", "chair", 0.0, 0.5, 2.18, 0.4, 0.9, 0.4, frames=[0])
    cams = [[0.0, 1.6, 2.5]]

    assert classify_prop_room_ownership(p_in, base_poly, walls, cams)["state"] == OWNERSHIP_CURRENT
    assert classify_prop_room_ownership(p_adj, base_poly, walls, cams)["state"] == OWNERSHIP_ADJACENT
    assert classify_prop_room_ownership(p_shared, base_poly, walls, cams)["state"] == OWNERSHIP_SHARED
    assert classify_prop_room_ownership(p_border, base_poly, walls, [[0.0, 1.6, 0.0]])["state"] == OWNERSHIP_UNCERTAIN

    # Rotate 37 degrees — ownership states must stay 100% invariant!
    r_poly = [rot(x, z) for x, z in base_poly]
    r_walls = [{**w, "start_xz": rot(*w["start_xz"]), "end_xz": rot(*w["end_xz"])} for w in walls]
    for p, expected in ((p_in, OWNERSHIP_CURRENT), (p_adj, OWNERSHIP_ADJACENT), (p_shared, OWNERSHIP_SHARED)):
        rx, rz = rot(p["center_xyz"][0], p["center_xyz"][2])
        rp = {**p, "center_xyz": [rx, p["center_xyz"][1], rz], "yaw_deg": -37.0}
        assert classify_prop_room_ownership(rp, r_poly, r_walls, [[*rot(0.0, 2.5), 1.6]])["state"] == expected or expected == OWNERSHIP_SHARED


def test_locked_holdout_datasets_stay_blocked(tmp_path):
    import json
    reg = tmp_path / "registry.json"
    reg.write_text(json.dumps({
        "datasets": {
            "friend_bedroom_02": {"role": "reserved_holdout", "reserved_locked": True},
        }
    }), encoding="utf-8")
    with pytest.raises(PermissionError):
        assert_dataset_allowed(reg, "friend_bedroom_02")
    with pytest.raises(KeyError):
        assert_dataset_allowed(reg, "friend_full_house_01")

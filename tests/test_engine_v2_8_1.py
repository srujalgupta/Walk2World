"""Engine V2.8.1 substantive parameterized regression & counterexample tests.

Covers:
- Concave L-shaped polygon clamping in object_completion.py (prevents alcove wall protrusion).
- Room containment & wall penetration audit (current_room vs adjacent_room vs wall-mounted AC).
- Collision severity metrics independent of relationship labels + multi-component storage units.
- Curtain-dominates-storage rejection (positive) vs real wardrobe preservation (negative).
- Post-thinning desktop monitor subtype tagging.
- Safe temporary-output lifecycle (cleanup on success, preserve on error, dry-run never deletes).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.collision_severity import audit_collision_severity
from src.object_completion import compute_robust_multiview_envelope
from src.room_containment import audit_room_containment
from src.semantic_classification import (
    apply_monitor_subtype_post_thin_v281,
    apply_semantic_validation_v28,
)
from tools.temp_lifecycle import audit_obsolete_temp_dirs, disposable_scratch_dir

L_ROOM = [[0.4, -0.9], [-0.6, -0.9], [-0.6, 3.9], [2.4, 3.9], [2.4, 1.4], [0.4, 1.4]]
L_WALLS = [
    {"id": "W1", "start_xz": [0.4, -0.9], "end_xz": [-0.6, -0.9], "openings": []},
    {"id": "W2", "start_xz": [-0.6, -0.9], "end_xz": [-0.6, 3.9], "openings": [{"id": "Door_01", "type": "door", "offset_m": 1.8, "width_m": 0.8}]},
    {"id": "W3", "start_xz": [-0.6, 3.9], "end_xz": [2.4, 3.9], "openings": []},
    {"id": "W4", "start_xz": [2.4, 3.9], "end_xz": [2.4, 1.4], "openings": []},
    {"id": "W5", "start_xz": [2.4, 1.4], "end_xz": [0.4, 1.4], "openings": []},
    {"id": "W6", "start_xz": [0.4, 1.4], "end_xz": [0.4, -0.9], "openings": []},
]


def test_concave_polygon_clamp_blocks_alcove_wall_protrusion() -> None:
    frames = [
        {"n_points": 800, "x_min": 0.5, "x_max": 1.1, "z_min": 1.05, "z_max": 1.95, "border_clipped": True}
        for _ in range(4)
    ]
    cur = (0.5, 1.49, 1.1, 1.95)
    # Without concave clamp: poly.bounds extends to z=-0.9 so z_min protrudes to 1.05!
    unclamped = compute_robust_multiview_envelope(frames, L_ROOM, current_bounds_xz=cur, clamp_to_concave_polygon=False)
    assert unclamped["bounds_xz"][1] < 1.35

    # With concave clamp: z_min stops strictly inside Wall_05 inner face (z >= 1.46 m)!
    clamped = compute_robust_multiview_envelope(frames, L_ROOM, current_bounds_xz=cur, clamp_to_concave_polygon=True, wall_inset_m=0.07)
    assert clamped["concave_wall_clamped"] is True
    assert clamped["bounds_xz"][1] >= 1.46


@pytest.mark.parametrize(
    ("prop", "expected_status"),
    [
        ({"id": "Inside_01", "category": "chair", "center_xyz": [1.0, 0.45, 2.5], "size_whd": [0.5, 0.9, 0.5], "yaw_deg": 0.0, "elevation_m": 0.0, "room_ownership": "current_room"}, "contained"),
        ({"id": "Protrude_01", "category": "desk", "center_xyz": [0.8, 0.4, 1.50], "size_whd": [0.6, 0.8, 0.8], "yaw_deg": 0.0, "elevation_m": 0.0, "room_ownership": "shared_boundary"}, "wall_penetration"),
        ({"id": "Adj_01", "category": "sink", "center_xyz": [1.5, 0.45, 0.2], "size_whd": [0.6, 0.9, 0.5], "yaw_deg": 0.0, "elevation_m": 0.0, "room_ownership": "adjacent_room"}, "adjacent_room_excluded"),
        ({"id": "AC_01", "category": "appliance", "semantic_subtype": "air_conditioner", "center_xyz": [1.0, 2.25, 3.88], "size_whd": [0.8, 0.25, 0.16], "yaw_deg": 0.0, "elevation_m": 2.12, "room_ownership": "current_room"}, "wall_flush_or_mounted"),
    ],
)
def test_room_containment_and_wall_penetration_classification(prop: dict, expected_status: str) -> None:
    rep = audit_room_containment(L_ROOM, L_WALLS, [prop])
    assert rep["per_prop"][0]["status"] == expected_status
    if expected_status == "wall_penetration":
        assert rep["penetrating_prop_count"] == 1
        assert rep["total_outside_volume_m3"] > 0.05
    else:
        assert rep["penetrating_prop_count"] == 0


def test_collision_severity_independent_of_review_label_and_shrine_detection() -> None:
    chair = {"id": "Chair_01", "category": "chair", "center_xyz": [1.1, 0.52, 3.6], "size_whd": [0.48, 1.05, 0.48], "yaw_deg": 0.0, "elevation_m": 0.0, "confidence": 0.58, "reconstruction_evidence": {"supporting_frames": [1, 2, 3]}}
    wardrobe = {"id": "Wardrobe_01", "category": "wardrobe", "center_xyz": [0.6, 0.97, 3.6], "size_whd": [1.2, 1.95, 0.46], "yaw_deg": 0.0, "elevation_m": 0.0, "confidence": 0.39, "reconstruction_evidence": {"supporting_frames": [2, 3, 4]}}
    cab = {"id": "Cabinet_01", "category": "cabinet", "center_xyz": [1.7, 0.80, 3.65], "size_whd": [0.45, 1.60, 0.40], "yaw_deg": 0.0, "elevation_m": 0.0, "confidence": 0.55, "reconstruction_evidence": {"supporting_frames": [5, 6, 11]}}
    base = {"id": "Counter_02", "category": "counter", "center_xyz": [1.75, 0.375, 3.55], "size_whd": [0.55, 0.75, 0.68], "yaw_deg": 0.0, "elevation_m": 0.0, "confidence": 0.43, "reconstruction_evidence": {"supporting_frames": [5, 6, 11]}}

    rep = audit_collision_severity(
        [chair, wardrobe, cab, base],
        relationship_pairs=[{"a": "Chair_01", "b": "Wardrobe_01", "relationship": "chair_adjacent_review"}],
    )
    by_pair = {(r["a"], r["b"]): r for r in rep["pairs"]}
    cw = by_pair[("Chair_01", "Wardrobe_01")]
    # Review tag MUST NOT hide severe collision!
    assert cw["relationship"] == "chair_adjacent_review"
    assert cw["severity_grade"] == "critical"
    assert cw["pct_a_occupied"] > 50.0
    assert cw["max_penetration_depth_m"] > 0.25

    cb = by_pair[("Cabinet_01", "Counter_02")]
    assert cb["multi_component_storage_candidate"] is True


def test_curtain_dominates_storage_positive_and_real_wardrobe_negative() -> None:
    fake_ward = {
        "id": "Wardrobe_01", "category": "wardrobe", "center_xyz": [0.6, 0.97, 3.6], "size_whd": [1.2, 1.95, 0.46],
        "elevation_m": 0.0, "confidence": 0.39, "room_ownership": "current_room",
        "reconstruction_evidence": {
            "supporting_frames": [2, 3, 4],
            "observations": [
                {"frame_index": 2, "raw_label": "wardrobe", "score": 0.31, "box_xyxy": [10, 10, 300, 500]},
                {"frame_index": 3, "raw_label": "wardrobe", "score": 0.35, "box_xyxy": [12, 10, 302, 500]},
            ],
        },
    }
    raw_curt = {
        "frame_002.jpg": [{"label": "curtain blinds", "score": 0.39, "box_xyxy": [10, 10, 300, 500]}],
        "frame_003.jpg": [{"label": "curtain blinds", "score": 0.40, "box_xyxy": [12, 10, 302, 500]}],
    }
    act, rej, _, _ = apply_semantic_validation_v28([fake_ward], raw_detections_by_frame=raw_curt, enable_curtain_vs_storage_reject=True)
    assert len(act) == 0 and len(rej) == 1
    assert rej[0]["semantic_audit"]["rejection_reason"] == "mislabeled_curtain_or_blinds"

    # Negative test: confident real wardrobe MUST be preserved!
    real_ward = {**fake_ward, "confidence": 0.72}
    act_r, rej_r, _, _ = apply_semantic_validation_v28([real_ward], raw_detections_by_frame=raw_curt, enable_curtain_vs_storage_reject=True)
    assert len(act_r) == 1 and len(rej_r) == 0


def test_post_thinning_monitor_subtype_and_temp_lifecycle(tmp_path: Path) -> None:
    desk = {"id": "Desk_01", "category": "desk", "center_xyz": [0.6, 0.4, 1.7], "size_whd": [0.6, 0.8, 0.5], "elevation_m": 0.0}
    mon = {"id": "Tv_01", "category": "tv", "center_xyz": [0.6, 1.05, 1.65], "size_whd": [0.38, 0.26, 0.044], "elevation_m": 0.92}
    tagged = apply_monitor_subtype_post_thin_v281([desk, mon], [{"entity_id": "Tv_01", "supported_by": "Desk_01"}])
    assert len(tagged) == 1 and mon["semantic_subtype"] == "monitor" and mon["display_name"] == "Monitor"

    # Disposable scratch cleans up on success, preserves on error
    with disposable_scratch_dir(tmp_path, label="ok") as sd:
        assert (sd / ".w2w_scratch_owner.json").is_file()
        ok_path = sd
    assert not ok_path.exists()

    with pytest.raises(RuntimeError):
        with disposable_scratch_dir(tmp_path, label="fail", keep_on_error=True) as sd:
            (sd / "diag.log").write_text("boom", encoding="utf-8")
            fail_path = sd
            raise RuntimeError("boom")
    assert fail_path.exists() and (fail_path / "diag.log").is_file()

    # Dry-run never deletes obsolete webgl_* or protected dirs
    out_sim = tmp_path / "outputs"
    (out_sim / "webgl_old123").mkdir(parents=True)
    (out_sim / "webgl_old123" / "a.bin").write_bytes(b"12345")
    (out_sim / "colab").mkdir(parents=True)
    (out_sim / "colab" / "keep.bin").write_bytes(b"keep")
    rep = audit_obsolete_temp_dirs(out_sim)
    assert rep["deleted_count"] == 0 and rep["obsolete_webgl_dir_count"] == 1
    assert (out_sim / "webgl_old123" / "a.bin").exists()
    assert (out_sim / "colab" / "keep.bin").exists()

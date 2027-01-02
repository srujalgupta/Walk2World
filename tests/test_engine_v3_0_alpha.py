"""Comprehensive tests for Walk2World Engine V3.0 Alpha (CPU-only, synthetic)."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from src.cross_room_objects import reconcile_cross_room_objects
from src.evaluation.multi_room_suite import run_all_40_scenarios
from src.house_manifest import (
    ENGINE_V3_ALPHA_VERSION,
    HOUSE_SCHEMA_VERSION,
    canonical_house_json,
    upgrade_legacy_building_to_v3_alpha,
    validate_house_manifest,
)
from src.house_navigation import build_house_navigation, query_navigation_path
from src.house_pipeline import run_house_pipeline
from src.house_scale import compute_global_scale_state, diagnose_anisotropic_errors
from src.multi_room import BuildingManifest, align_windows_sim3_robust, export_house_bundle
from src.pose_graph import Sim3PoseGraph, compose_sim3, identity_sim3, invert_sim3, verify_loop_closure_proposal
from src.room_segmentation import infer_room_type_conservative, segment_trajectory_into_rooms
from src.shared_geometry import associate_shared_doorways_reciprocal, reconcile_shared_walls
from src.window_planner import WindowPlannerConfig, make_synthetic_walkthrough_metadata, plan_reconstruction_windows


def test_window_planner_all_scenarios():
    for sc in (
        "short",
        "long_continuous",
        "interrupted",
        "revisited",
        "narrow_corridor",
        "fast_motion",
        "nearly_stationary",
        "weak_texture_mirror_exposure",
    ):
        n = 14 if sc == "short" else 90
        frames = make_synthetic_walkthrough_metadata(sc, num_frames=n)
        plan = plan_reconstruction_windows(frames, WindowPlannerConfig(window_size=16, target_overlap_frames=5))
        assert plan["schema_version"] == "w2w_window_plan_v3_alpha"
        assert len(plan["windows"]) >= 1
        if sc == "long_continuous":
            assert len(plan["windows"]) >= 4
            assert any(e["edge_type"] == "sequential_overlap" and e["sufficient_overlap"] for e in plan["overlap_graph"])
        if sc == "interrupted":
            assert plan["estimates"]["segment_count"] == 2
        if sc == "revisited":
            assert any(e["edge_type"] == "revisit_candidate" for e in plan["overlap_graph"])
        if sc == "nearly_stationary":
            assert "nearly_stationary_capture" in plan["warnings"]
        if sc == "weak_texture_mirror_exposure":
            assert "mirror_observations_present" in plan["warnings"]
            assert "exposure_changes_detected" in plan["warnings"]


def test_robust_sim3_reflection_and_planar_and_bounds():
    rng = np.random.default_rng(7)
    src = rng.uniform(-2, 2, size=(20, 3))
    # Pure reflection (det = -1) must be rejected when reject_reflection=True
    refl = src.copy()
    refl[:, 2] *= -1.0
    res_ref = align_windows_sim3_robust(src, refl, reject_reflection=True)
    assert res_ref["accepted"] is False
    assert res_ref["rejection_reason"] == "reflection_rejected"

    # Planar points rejected when require_non_coplanar=True
    src_p = src.copy()
    src_p[:, 2] = 0.0
    res_pl = align_windows_sim3_robust(src_p, src_p + np.array([1.0, 0.0, 0.0]), require_non_coplanar=True)
    assert res_pl["accepted"] is False
    assert "planar" in str(res_pl["rejection_reason"])

    # Extreme scale jump rejected
    res_sc = align_windows_sim3_robust(src, 8.0 * src, min_scale=0.25, max_scale=4.0)
    assert res_sc["accepted"] is False


def test_pose_graph_loop_closure_and_bad_loop_rejection():
    gt = {
        "a": identity_sim3(),
        "b": {"scale": 1.0, "rotation_3x3": Rotation.from_euler("y", 0, degrees=True).as_matrix().tolist(), "translation_xyz": [3.0, 0.0, 0.0]},
        "c": {"scale": 1.0, "rotation_3x3": Rotation.from_euler("y", 90, degrees=True).as_matrix().tolist(), "translation_xyz": [3.0, 0.0, 3.0]},
        "d": {"scale": 1.0, "rotation_3x3": Rotation.from_euler("y", 180, degrees=True).as_matrix().tolist(), "translation_xyz": [0.0, 0.0, 3.0]},
    }
    pg = Sim3PoseGraph()
    for i, k in enumerate(["a", "b", "c", "d"]):
        pg.add_node(k, is_anchor=(i == 0))
    for u, v in [("a", "b"), ("b", "c"), ("c", "d")]:
        rel = compose_sim3(invert_sim3(gt[v]), gt[u])
        noisy = compose_sim3({"scale": 1.02, "rotation_3x3": Rotation.from_euler("y", 2.0, degrees=True).as_matrix().tolist(), "translation_xyz": [0.1, 0.0, 0.05]}, rel)
        pg.add_edge(u, v, noisy, edge_type="sequential")
    pg.initialize_from_odometry()
    rel_loop = compose_sim3(invert_sim3(gt["a"]), gt["d"])
    ver = verify_loop_closure_proposal(pg.nodes, "d", "a", rel_loop, inlier_count=16, inlier_ratio=0.90, rmse_m=0.05)
    assert ver["accepted"] is True
    pg.add_edge("d", "a", rel_loop, edge_type="revisit_loop", weight_trans=2.0, weight_rot=2.0)
    rep = pg.optimize()
    assert rep["status"] == "converged"
    assert rep["after"]["trans_rmse_m"] < rep["before"]["trans_rmse_m"]


def test_room_segmentation_rotation_only_and_conservative_label():
    # Pure rotation in place must NOT create a new room!
    obs = [
        {"frame_idx": 0, "position_xyz": [1.0, 1.5, 1.0], "doorway_crossing": False},
        {"frame_idx": 1, "position_xyz": [1.05, 1.5, 1.02], "doorway_crossing": True},
        {"frame_idx": 2, "position_xyz": [1.02, 1.5, 1.04], "doorway_crossing": False},
    ]
    seg = segment_trajectory_into_rooms(obs)
    assert seg["room_count"] == 1

    # Uninformative room stays unclassified rather than forcing bedroom/living_room
    lbl = infer_room_type_conservative(area_m2=10.0, aspect_ratio=1.2, min_span_m=2.8, object_categories=[])
    assert lbl["room_type"] == "unclassified"
    assert len(lbl["alternatives"]) >= 1


def test_shared_doorway_solid_wall_and_object_identity_mirror():
    da = [{"door_id": "A1", "center_xz": [4.0, 1.5], "normal_xz": [1.0, 0.0], "width_m": 0.9, "height_m": 2.05}]
    db = [{"door_id": "B1", "center_xz": [4.02, 1.5], "normal_xz": [-1.0, 0.0], "width_m": 0.9, "height_m": 2.05}]
    blocked = associate_shared_doorways_reciprocal(da, db, solid_wall_blocks=True)
    assert blocked["confirmed"] == []
    assert blocked["rejected"][0]["reason"] == "blocked_by_confirmed_solid_wall"

    # Mirror reflection ghost must NOT merge with real furniture
    rec = reconcile_cross_room_objects([
        {"room_id": "r1", "offset_xz": [0, 0], "props": [{"id": "Bed_1", "category": "bed", "center_xyz": [3.8, 0.3, 1.5], "size_whd": [1.4, 0.6, 1.8]}]},
        {"room_id": "r2", "offset_xz": [4, 0], "props": [{"id": "Bed_Ghost", "category": "bed", "center_xyz": [-0.2, 0.3, 1.5], "size_whd": [1.4, 0.6, 1.8], "is_mirror_reflection_suspected": True}]},
    ])
    assert rec["global_object_count"] == 2
    assert any(o["ownership_kind"] == "mirror_reflection_suspected" for o in rec["global_objects"])


def test_global_scale_mode_isolation_and_anisotropic_diag():
    reports = [
        {"room_id": "r1", "scale_meters_per_unit": 3.0, "confidence": "medium", "uncertainty_rel_1sigma": 0.08},
        {"room_id": "r2", "scale_meters_per_unit": 3.1, "confidence": "medium", "uncertainty_rel_1sigma": 0.07},
    ]
    with pytest.raises(ValueError, match="Mode A"):
        compute_global_scale_state(reports, mode="mode_a_automatic", calibration_refs=[{"estimated_m": 2.0, "measured_m": 2.1}])
    sa = compute_global_scale_state(reports, mode="mode_a_automatic")
    assert sa["rooms_individually_warped"] is False
    sb = compute_global_scale_state(reports, mode="mode_b_assisted", calibration_refs=[{"estimated_m": 2.0, "measured_m": 2.1}])
    assert abs(sb["calibration_factor_applied"] - 1.05) < 1e-6

    # Anisotropic errors cannot be cured by one uniform factor
    diag = diagnose_anisotropic_errors(
        {"length": 1.184, "width": 1.103, "height": 0.893, "bed": 0.886},
        {"length": 1.0, "width": 1.0, "height": 1.0, "bed": 1.0},
    )
    assert diag["uniform_scale_sufficient_5pct"] is False


def test_legacy_building_upgrade_to_v3_alpha_schema():
    b = BuildingManifest("upgrade_test", 3.5)
    rm_a = {
        "room_id": "r_a",
        "ceiling_height_m": 2.7,
        "floor": {"polygon_xz": [[0, 0], [4, 0], [4, 4], [0, 4]]},
        "walls": [{"id": "W1", "start_xz": [4, 0], "end_xz": [4, 4], "openings": [{"id": "D1", "type": "door", "offset_m": 1.0, "width_m": 0.85, "height_m": 2.05}]}],
        "props": [{"id": "P1", "category": "bed", "center_xyz": [2, 0.3, 2], "size_whd": [1.4, 0.6, 1.9], "yaw_deg": 0.0}],
    }
    rm_b = {
        "room_id": "r_b",
        "ceiling_height_m": 2.7,
        "floor": {"polygon_xz": [[0, 0], [3, 0], [3, 4], [0, 4]]},
        "walls": [{"id": "W1", "start_xz": [0, 4], "end_xz": [0, 0], "openings": []}],
        "props": [],
    }
    b.add_room(rm_a, offset_xz=(0, 0), room_type="bedroom")
    b.add_room(rm_b, offset_xz=(4, 0), room_type="hallway")
    b.connect_rooms("r_a", "r_b", door_id="D1", width_m=0.85)
    legacy_bundle = export_house_bundle(b)
    upgraded = upgrade_legacy_building_to_v3_alpha(legacy_bundle)
    assert upgraded["schema_version"] == HOUSE_SCHEMA_VERSION
    assert upgraded["engine_version"] == ENGINE_V3_ALPHA_VERSION
    report = validate_house_manifest(upgraded)
    assert report.valid, report.errors
    assert canonical_house_json(upgraded) == canonical_house_json(upgraded)


def test_synthetic_40_multi_room_scenarios_all_pass():
    summary = run_all_40_scenarios()
    assert summary["total_scenarios"] == 40
    failures = [s for s in summary["scenarios"] if not s["passed"]]
    assert not failures, f"Failed scenarios: {[(f['scenario_id'], f['name'], f['reason'], f['actual']) for f in failures]}"

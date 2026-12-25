"""Engine V2.1 unit, generalization & integration tests."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
import pytest

from src.ceiling_estimation import estimate_robust_ceiling_y
from src.evaluation.metrics import audit_room_dimension_definitions, evaluate_scene
from src.evaluation.production_path_suite import build_scenario, get_scenario_specs
from src.multi_room import BuildingManifest
from src.observation_bounds import visibility_aware_bounds
from src.opening_evidence import diagnose_window_evidence
from src.portal_anchoring import evaluate_doorway_portal_hypotheses
from src.scene_reconstructor import reconstruct_scene
from tools.run_new_video import run_new_video_workflow


@dataclass
class _Det:
    frame_name: str
    frame_idx: int
    det_idx: int
    raw_label: str
    label: str
    score: float
    points_aligned: np.ndarray


def _wall_plane(x0, x1, z, y0=0.0, y1=2.05, nu=18, ny=18):
    xs, ys = np.meshgrid(np.linspace(x0, x1, nu), np.linspace(y0, y1, ny))
    return np.column_stack([xs.ravel(), ys.ravel(), np.full(xs.size, z)])


def test_portal_anchoring_selects_hypothesis_a_without_hallway_floor():
    wall = {"id": "Wall_North", "start_xz": [-1.2, 1.15], "end_xz": [2.0, 1.15], "openings": []}
    d0 = _Det("frame_000.jpg", 0, 0, "doorway", "door", 0.45, _wall_plane(-0.1, 0.65, 1.87))
    d1 = _Det("frame_001.jpg", 1, 0, "doorway", "door", 0.48, _wall_plane(-0.08, 0.66, 1.89))
    # Corroborating wall points flush behind the retracted room wall
    w0 = _Det("frame_000.jpg", 0, 1, "wall", "wall", 0.9, _wall_plane(-0.7, 1.2, 1.88, 0.2, 2.5, 28, 22))
    w1 = _Det("frame_001.jpg", 1, 1, "wall", "wall", 0.9, _wall_plane(-0.7, 1.2, 1.88, 0.2, 2.5, 28, 22))
    cams = np.array([[0.1, 1.5, 0.0], [0.2, 1.5, 0.45], [0.0, 1.5, -0.5]])
    cl = {"type": "door", "pts": [d0.points_aligned, d1.points_aligned], "frames": {0, 1}, "members": [d0, d1]}
    res = evaluate_doorway_portal_hypotheses(cl, wall, [wall], [d0, d1, w0, w1], cams)
    assert res["selected_hypothesis"] == "A_retracted_room_wall"
    assert res["anchor_to_wall"] is True
    assert res["target_wall_id"] == "Wall_North"


def test_portal_anchoring_rejects_single_frame_far_hallway_or_short_door():
    wall = {"id": "Wall_North", "start_xz": [-1.2, 1.15], "end_xz": [2.0, 1.15], "openings": []}
    # Single-frame distant door (1.5 m out, no wall backing)
    dfar = _Det("frame_015.jpg", 0, 0, "doorway", "door", 0.40, _wall_plane(-0.1, 0.65, 2.65))
    cams = np.array([[0.2, 1.5, 0.0]])
    res_far = evaluate_doorway_portal_hypotheses(
        {"type": "door", "pts": [dfar.points_aligned], "frames": {0}, "members": [dfar]},
        wall, [wall], [dfar], cams,
    )
    assert res_far["anchor_to_wall"] is False
    assert res_far["selected_hypothesis"] == "D_unreliable_candidate"

    # Two-frame short floating patch (y = 1.1..1.6 m)
    ds0 = _Det("frame_002.jpg", 0, 0, "doorway", "door", 0.48, _wall_plane(-0.1, 0.5, 1.85, 1.1, 1.6))
    ds1 = _Det("frame_003.jpg", 1, 0, "doorway", "door", 0.48, _wall_plane(-0.1, 0.5, 1.85, 1.1, 1.6))
    res_short = evaluate_doorway_portal_hypotheses(
        {"type": "door", "pts": [ds0.points_aligned, ds1.points_aligned], "frames": {0, 1}, "members": [ds0, ds1]},
        wall, [wall], [ds0, ds1], np.array([[0.1, 1.5, 0.0], [0.2, 1.5, 0.3]]),
    )
    assert res_short["anchor_to_wall"] is False


def test_portal_anchoring_detects_recessed_alcove_when_low_floor_exists():
    wall = {"id": "Wall_North", "start_xz": [-1.2, 1.15], "end_xz": [2.0, 1.15], "openings": []}
    d0 = _Det("frame_000.jpg", 0, 0, "doorway", "door", 0.50, _wall_plane(-0.1, 0.7, 1.90))
    d1 = _Det("frame_001.jpg", 1, 0, "doorway", "door", 0.52, _wall_plane(-0.1, 0.7, 1.91))
    gx, gz = np.meshgrid(np.linspace(-0.2, 0.8, 16), np.linspace(1.25, 1.85, 16))
    flr = np.column_stack([gx.ravel(), np.zeros(gx.size), gz.ravel()])
    f0 = _Det("frame_000.jpg", 0, 2, "floor", "floor", 0.9, flr)
    f1 = _Det("frame_001.jpg", 1, 2, "floor", "floor", 0.9, flr)
    w0 = _Det("frame_000.jpg", 0, 1, "wall", "wall", 0.9, _wall_plane(-0.7, 1.2, 1.90, 0.2, 2.5))
    w1 = _Det("frame_001.jpg", 1, 1, "wall", "wall", 0.9, _wall_plane(-0.7, 1.2, 1.90, 0.2, 2.5))
    cams = np.array([[0.2, 1.5, 0.0], [0.2, 1.5, 0.3]])
    res = evaluate_doorway_portal_hypotheses(
        {"type": "door", "pts": [d0.points_aligned, d1.points_aligned], "frames": {0, 1}, "members": [d0, d1]},
        wall, [wall], [d0, d1, f0, f1, w0, w1], cams,
    )
    assert res["selected_hypothesis"] == "B_recessed_alcove"
    assert res["anchor_to_wall"] is False


def test_visibility_aware_bounds_resists_clipped_dense_partial_views():
    rng = np.random.default_rng(1)
    # Full unclipped view: [0..1.6, 0..0.6, 0..2.0]
    full_pts = rng.uniform([0.0, 0.0, 0.0], [1.6, 0.6, 2.0], size=(600, 3))
    # Dense border-clipped close-up seeing only a corner: [0..0.6, 0..0.5, 0..0.7]
    partial_pts = rng.uniform([0.0, 0.0, 0.0], [0.6, 0.5, 0.7], size=(6000, 3))
    bounds, diag = visibility_aware_bounds([
        {"frame_index": 0, "points": full_pts, "score": 0.60, "box_xyxy": [80, 120, 400, 500], "image_hw": [640, 480]},
        {"frame_index": 1, "points": partial_pts, "score": 0.55, "box_xyxy": [0, 300, 200, 639], "image_hw": [640, 480]},
        {"frame_index": 2, "points": partial_pts, "score": 0.50, "box_xyxy": [0, 310, 210, 639], "image_hw": [640, 480]},
    ])
    ext = bounds[1] - bounds[0]
    assert ext[0] > 1.35
    assert ext[2] > 1.70
    assert diag["unclipped_frame_count"] == 1
    assert diag["policy"] == "visibility_aware"


def test_sloped_ceiling_consensus_accepted_while_random_wall_rejected():
    gx, gz = np.meshgrid(np.linspace(0, 4, 18), np.linspace(0, 3, 18))
    # Consistent sloped roof (slope ~0.6 -> |n_y| ~ 0.857? use 0.95 -> |n_y| ~ 0.72)
    sloped_a = np.column_stack([gx.ravel(), 2.2 + 0.95 * (gx.ravel() / 4.0 * 3.0), gz.ravel()])
    sloped_b = sloped_a.copy() + np.array([0.0, 0.03, 0.0])
    # Random vertical wall mislabeled as ceiling
    wall_err = np.column_stack([gx.ravel(), np.linspace(0.5, 2.5, gx.size), np.zeros(gx.size)])
    dets = [
        _Det("f0.jpg", 0, 0, "ceiling", "ceiling", 0.8, sloped_a),
        _Det("f1.jpg", 1, 0, "ceiling", "ceiling", 0.8, sloped_b),
        _Det("f2.jpg", 2, 0, "ceiling", "ceiling", 0.3, wall_err),
    ]
    raw_y, diag = estimate_robust_ceiling_y(dets, cam_y_med=1.45)
    assert diag["ceiling_type"] == "sloped_or_vaulted"
    assert diag["sloped_ceiling_obs_count"] == 2
    assert raw_y >= 2.8


def test_window_diagnostics_separates_categories():
    walls = [
        {"id": "W1", "start_xz": [0, 0], "end_xz": [4, 0], "openings": [{"id": "Window_01", "type": "window", "width_m": 1.2, "height_m": 1.1, "sill_m": 0.9}]},
        {"id": "W2", "start_xz": [4, 0], "end_xz": [4, 4], "openings": []},
        {"id": "W3", "start_xz": [4, 4], "end_xz": [0, 4], "openings": []},
    ]
    c0 = _Det("f0.jpg", 0, 0, "curtain", "curtain", 0.55, _wall_plane(3.9, 3.95, 2.0, 0.8, 1.8) + np.array([0.0, 0.0, 0.0]))
    c1 = _Det("f1.jpg", 1, 0, "curtain", "curtain", 0.52, _wall_plane(3.9, 3.95, 2.0, 0.8, 1.8))
    w_sliver = _Det("f1.jpg", 1, 1, "window", "window", 0.32, _wall_plane(3.92, 3.96, 2.0, 0.9, 1.6))
    mir = _Det("f2.jpg", 2, 0, "mirror", "mirror", 0.70, _wall_plane(1.0, 1.8, 3.9))
    w_refl = _Det("f2.jpg", 2, 1, "window", "window", 0.35, _wall_plane(1.1, 1.7, 3.92))
    diags = diagnose_window_evidence([c0, c1, w_sliver, mir, w_refl], walls)
    classes = {d["classification"] for d in diags}
    assert "confirmed_window" in classes
    assert "probable_occluded_window" in classes
    assert "reflection_candidate" in classes


def test_dimension_audit_distinguishes_irregular_and_rectangular():
    rect = {"floor": {"polygon_xz": [[0, 0], [4, 0], [4, 3], [0, 3]]}, "walls": [
        {"id": "W1", "start_xz": [0, 3], "end_xz": [4, 3], "thickness_m": 0.14},
        {"id": "W2", "start_xz": [4, 3], "end_xz": [4, 0], "thickness_m": 0.14},
        {"id": "W3", "start_xz": [4, 0], "end_xz": [0, 0], "thickness_m": 0.14},
        {"id": "W4", "start_xz": [0, 0], "end_xz": [0, 3], "thickness_m": 0.14},
    ]}
    da_r = audit_room_dimension_definitions(rect)
    assert da_r["is_irregular"] is False
    assert da_r["aabb"]["area_m2"] == pytest.approx(da_r["polygon_area_m2"], abs=1e-3)

    l_shape = {"floor": {"polygon_xz": [[0, 0], [5, 0], [5, 2], [2.5, 2], [2.5, 4], [0, 4]]}, "walls": []}
    da_l = audit_room_dimension_definitions(l_shape)
    assert da_l["is_irregular"] is True
    assert da_l["polygon_area_m2"] < da_l["aabb"]["area_m2"]
    assert da_l["rectangularity_ratio"] < 0.80


def test_production_path_rotation_and_density_stability(tmp_path: Path):
    specs = {s["name"]: s for s in get_scenario_specs(base_seed=99)}
    assert len(specs) >= 24
    # Compare normal rectangular vs rotated 30 deg -> Manhattan snap keeps area & room dims consistent!
    areas = []
    for name in ("dev_rectangular", "dev_rotated_rect_30deg"):
        sdir, gt = build_scenario(tmp_path / name, specs[name])
        m = reconstruct_scene(
            sdir / "vggt_out.npz", sdir / "masks.npz", sdir / "detections.json",
            room_id=name, boundary_policy="v2_1_portal_anchored", entrance_policy="evidence_aware",
            scale_policy="statistical_fusion", ceiling_policy="plane_filtered", prop_bounds_policy="visibility_aware",
        )
        ev = evaluate_scene(m, scene_id=name, ground_truth=gt, dataset_split="synthetic", evaluation_kind="synthetic_geometry")
        assert ev["collisions_and_nav"]["critical_geometry_errors"] == 0
        areas.append(ev["room_dimensions"]["predicted"]["area_m2"])
    assert abs(areas[0] - areas[1]) / max(areas[0], 1e-6) < 0.15


def test_multi_room_shared_wall_dedup_and_exterior_door():
    sample = json.loads(Path("schemas/sample_manifest.json").read_text(encoding="utf-8"))
    b = json.loads(Path("schemas/sample_manifest.json").read_text(encoding="utf-8"))
    b["room_id"] = "living_room_01"
    # Align rooms side-by-side sharing exact wall edge
    xs = [p[0] for p in sample["floor"]["polygon_xz"]]
    width = max(xs) - min(xs)
    bldg = BuildingManifest(building_id="apt_v21", scale_meters_per_unit=1.0)
    bldg.add_room(sample, offset_xz=(0.0, 0.0), room_type="kitchen")
    bldg.add_room(b, offset_xz=(width, 0.0), room_type="living_room")
    bldg.connect_rooms(sample["room_id"], b["room_id"], door_id="Door_Shared_01", width_m=0.90)
    bldg.register_unconnected_door(sample["room_id"], "Door_Exterior_01", destination="exterior")
    shared = bldg.find_shared_and_duplicate_walls(tol_m=0.25)
    assert len(shared) >= 1
    combined = bldg.export_combined_scene()
    raw_wall_count = len(sample["walls"]) + len(b["walls"])
    assert len(combined["walls"]) == raw_wall_count - len(shared)
    # Exterior door does not add a fake room to adjacency graph
    assert bldg.adjacency_graph()[sample["room_id"]] == [b["room_id"]]


def test_new_video_workflow_runs_isolated_mode_a(tmp_path: Path):
    spec = get_scenario_specs(base_seed=77)[0]
    sdir, _ = build_scenario(tmp_path / "inf", spec)
    receipt = run_new_video_workflow(
        inference_dir=sdir,
        workspace_root=tmp_path / "ws",
        project_name="fresh_unseen_demo",
        profile_name="balanced",
        boundary_policy="v2_1_portal_anchored",
        ceiling_policy="plane_filtered",
        prop_bounds_policy="visibility_aware",
    )
    assert receipt["status"] == "complete"
    assert receipt["private_ground_truth_read"] is False
    assert receipt["reconstruction_mode"] == "mode_a_automatic"
    assert receipt["stages"]["reconstruction"]["critical_errors"] == 0
    assert Path(receipt["stages"]["reconstruction"]["frozen_mode_a_manifest"]).is_file()

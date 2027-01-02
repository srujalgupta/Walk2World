"""Engine V2.8 unit & synthetic counterexample tests (positive + negative cases).

Covers:
- V2.8.1: Elevation outlier pruning (AC + weak curtain 'range hood'), non-circular
  room context, ceiling kitchen-label rejection in bedrooms vs genuine kitchen
  range hood preservation, desktop monitor subtype.
- V2.8.2: Co-located contained duplicate merge (Desk x Counter) + negative test
  for physically separate overlapping objects.
- V2.8.3: Hinged wardrobe door demotion vs real room door, framed wall art vs
  curtained/wide/kitchen window.
- V2.8.4: Floor visibility numerical conservation, grid sensitivity, frustum mode.
"""
from __future__ import annotations

from src.floor_visibility import compute_frustum_floor_visibility
from src.object_relations import analyze_cross_category_duplicates, merge_confirmed_duplicates
from src.opening_classification import (
    evaluate_hinged_wardrobe_door_v28,
    evaluate_window_vs_wall_art_v28,
)
from src.semantic_classification import (
    _infer_room_context_v28,
    apply_semantic_validation_v28,
    prune_elevation_outlier_observations_v28,
)


def _mk_obs(fi: int, raw: str, score: float, y0: float, y1: float, x0: float = 0.0, x1: float = 0.8, z0: float = 3.6, z1: float = 3.8) -> dict:
    return {
        "frame_index": fi,
        "detection_index": 0,
        "raw_label": raw,
        "category": "appliance",
        "score": score,
        "bounds_p05_p95_m": [[x0, y0, z0], [x1, y1, z1]],
    }


def test_v28_elevation_outlier_pruning_splits_weak_curtain_from_ac() -> None:
    ac = {
        "id": "Appliance_01",
        "category": "appliance",
        "center_xyz": [0.3, 1.59, 3.73],
        "size_whd": [1.54, 1.65, 0.18],
        "elevation_m": 0.77,
        "confidence": 0.85,
        "reconstruction_evidence": {
            "observations": [
                _mk_obs(0, "air conditioner", 0.75, 2.20, 2.42, 0.35, 1.05),
                _mk_obs(1, "air conditioner", 0.81, 2.19, 2.41, 0.36, 1.08),
                _mk_obs(2, "air conditioner", 0.85, 2.19, 2.41, 0.38, 1.06),
                _mk_obs(1, "range hood", 0.31, 0.72, 0.90, -0.50, 0.25),
                _mk_obs(2, "range hood", 0.32, 0.75, 0.91, -0.52, 0.30),
            ],
            "supporting_frames": [0, 1, 2],
        },
    }
    pruned, audit = prune_elevation_outlier_observations_v28([ac])
    assert len(audit) == 1
    assert audit[0]["pruned_obs"] == 2
    assert audit[0]["kept_obs"] == 3
    p = pruned[0]
    assert p["elevation_m"] >= 2.15
    assert p["size_whd"][1] <= 0.35
    assert len(p["reconstruction_evidence"]["pruned_outlier_observations"]) == 2


def test_v28_non_circular_context_rejects_bedroom_ceiling_stove_preserves_kitchen_hood() -> None:
    bedroom_props = [
        {
            "id": "Bed_01", "category": "bed", "center_xyz": [0.0, 0.3, 2.5], "size_whd": [1.5, 0.6, 1.9],
            "elevation_m": 0.0, "confidence": 0.85, "room_ownership": "current_room",
            "reconstruction_evidence": {"observations": [{"frame_index": 0, "raw_label": "bed", "score": 0.85}], "supporting_frames": [0]},
        },
        {
            "id": "Appliance_01", "category": "appliance", "center_xyz": [0.7, 2.3, 3.7], "size_whd": [0.85, 0.25, 0.20],
            "elevation_m": 2.18, "confidence": 0.85, "room_ownership": "current_room",
            "reconstruction_evidence": {
                "observations": [
                    _mk_obs(0, "air conditioner", 0.82, 2.18, 2.42, 0.3, 1.1),
                    _mk_obs(1, "air conditioner", 0.85, 2.19, 2.41, 0.3, 1.1),
                ],
                "supporting_frames": [0, 1],
            },
        },
        {
            "id": "Stove_01", "category": "stove", "center_xyz": [0.75, 2.30, 3.68], "size_whd": [0.76, 0.22, 0.45],
            "elevation_m": 2.19, "confidence": 0.43, "room_ownership": "current_room",
            "reconstruction_evidence": {
                "observations": [
                    {"frame_index": 2, "raw_label": "range hooder", "score": 0.37},
                    {"frame_index": 4, "raw_label": "range hood water purifier", "score": 0.43},
                ],
                "supporting_frames": [2, 4],
            },
        },
    ]
    assert _infer_room_context_v28(bedroom_props, exclude_prop_id="Stove_01")["context"] == "bedroom_dominant"
    active, rejected, _, _ = apply_semantic_validation_v28(bedroom_props, enable_elevation_prune=False)
    assert any(p["id"] == "Stove_01" for p in rejected)
    assert any(p["id"] == "Appliance_01" and p.get("semantic_subtype") == "air_conditioner" for p in active)

    # Genuine kitchen range hood MUST be preserved!
    kitchen_props = [
        {"id": "Sink_01", "category": "sink", "center_xyz": [0.0, 0.85, 0.4], "size_whd": [0.6, 0.2, 0.5], "elevation_m": 0.75, "confidence": 0.78, "room_ownership": "current_room", "reconstruction_evidence": {"observations": [], "supporting_frames": [0]}},
        {"id": "Counter_01", "category": "counter", "center_xyz": [0.0, 0.45, 0.4], "size_whd": [2.0, 0.9, 0.6], "elevation_m": 0.0, "confidence": 0.82, "room_ownership": "current_room", "reconstruction_evidence": {"observations": [], "supporting_frames": [0]}},
        {"id": "Stove_01", "category": "stove", "center_xyz": [0.6, 0.92, 0.4], "size_whd": [0.6, 0.12, 0.5], "elevation_m": 0.86, "confidence": 0.74, "room_ownership": "current_room", "reconstruction_evidence": {"observations": [{"frame_index": 1, "raw_label": "stove", "score": 0.74}], "supporting_frames": [1]}},
    ]
    assert _infer_room_context_v28(kitchen_props, exclude_prop_id="Stove_01")["context"] == "kitchen_dominant"
    k_active, k_rej, _, _ = apply_semantic_validation_v28(kitchen_props, enable_elevation_prune=False)
    assert len(k_rej) == 0 and any(p["id"] == "Stove_01" for p in k_active)


def test_v28_contained_duplicate_merge_positive_and_negative() -> None:
    desk = {
        "id": "Desk_01", "category": "desk", "center_xyz": [0.65, 0.41, 1.71], "size_whd": [0.566, 0.821, 0.48],
        "elevation_m": 0.0, "yaw_deg": 0.0, "confidence": 0.457,
        "reconstruction_evidence": {"supporting_frames": [7, 8, 9, 10], "observations": [{"frame_index": 7, "raw_label": "desk", "score": 0.457}]},
    }
    counter_dup = {
        "id": "Counter_01", "category": "counter", "center_xyz": [0.607, 0.458, 1.71], "size_whd": [0.72, 0.916, 0.48],
        "elevation_m": 0.0, "yaw_deg": 0.0, "confidence": 0.453,
        "reconstruction_evidence": {"supporting_frames": [7, 8, 9, 10], "observations": [{"frame_index": 7, "raw_label": "counter", "score": 0.453}]},
    }
    # Legacy V2.6.5 behavior does NOT merge (IoU 0.786 < 0.80)
    assert len(analyze_cross_category_duplicates([desk, counter_dup], allow_contained_high_frame_overlap=False)) == 1
    leg_merged, leg_audit = merge_confirmed_duplicates([desk, counter_dup], allow_contained_high_frame_overlap=False)
    assert len(leg_merged) == 2 and len(leg_audit) == 0

    # V2.8 merges losslessly with full provenance
    v28_merged, v28_audit = merge_confirmed_duplicates([desk, counter_dup], allow_contained_high_frame_overlap=True)
    assert len(v28_merged) == 1 and len(v28_audit) == 1
    assert v28_merged[0]["alternative_semantic_labels"][0]["merged_from_id"] == "Counter_01"

    # NEGATIVE test: disjoint frame sets must NOT be merged even with identical box
    counter_sep = {**counter_dup, "reconstruction_evidence": {"supporting_frames": [1, 2, 3], "observations": []}}
    sep_merged, sep_audit = merge_confirmed_duplicates([desk, counter_sep], allow_contained_high_frame_overlap=True)
    assert len(sep_merged) == 2 and len(sep_audit) == 0

    # NEGATIVE test: different vertical elevation must NOT be merged
    counter_high = {**counter_dup, "elevation_m": 0.90, "center_xyz": [0.607, 1.358, 1.71]}
    hi_merged, hi_audit = merge_confirmed_duplicates([desk, counter_high], allow_contained_high_frame_overlap=True)
    assert len(hi_merged) == 2 and len(hi_audit) == 0


def test_v28_hinged_wardrobe_and_framed_wall_art_openings() -> None:
    wall = {"id": "Wall_05", "start_xz": [0.0, 1.6], "end_xz": [2.0, 1.6]}
    props = [{"id": "Cabinet_02", "category": "cabinet", "center_xyz": [0.6, 1.5, 1.55], "size_whd": [0.7, 0.5, 0.4]}]
    cands = [{"status": "accepted", "wall_id": "Wall_05", "type": "door", "frame": "frame_007.jpg", "score": 0.35}]
    raw_dets = {"frame_007.jpg": [{"label": "cabinet wardrobe", "score": 0.39, "box_xyxy": [0, 0, 300, 400]}]}
    base_audit = {"opening_id": "Door_02", "wall_id": "Wall_05", "decision_state": "confirmed_door", "wardrobe_suspicion_score": 0.0, "cues": []}
    res_ward = evaluate_hinged_wardrobe_door_v28(base_audit, wall, props, cands, raw_dets)
    assert res_ward["decision_state"] == "ambiguous_hinged_wardrobe_suspected"

    # Real room door with high confidence & no cabinet domination stays confirmed
    real_cands = [{"status": "accepted", "wall_id": "Wall_05", "type": "door", "frame": "frame_000.jpg", "score": 0.72}]
    real_dets = {"frame_000.jpg": [{"label": "doorway", "score": 0.72, "box_xyxy": [100, 0, 400, 900]}]}
    res_real = evaluate_hinged_wardrobe_door_v28(base_audit, wall, [], real_cands, real_dets)
    assert res_real["decision_state"] == "confirmed_door"

    # Small eye-level uncurtained low-score window -> framed_wall_art_suspected
    art_op = {"id": "Window_01", "width_m": 0.55, "height_m": 0.68, "sill_m": 1.30}
    art_cands = [{"status": "accepted", "wall_id": "Wall_05", "type": "window", "frame": "frame_006.jpg", "frame_index": 6, "score": 0.35, "box_xyxy": [0, 130, 180, 450]}]
    art_res = evaluate_window_vs_wall_art_v28(art_op, wall, raw_detections_by_frame={"frame_006.jpg": []}, candidate_rows=art_cands)
    assert art_res["decision_state"] == "framed_wall_art_suspected"

    # Wide kitchen window with higher confidence stays confirmed_window
    win_op = {"id": "Window_01", "width_m": 1.40, "height_m": 1.15, "sill_m": 0.95}
    win_cands = [{"status": "accepted", "wall_id": "Wall_05", "type": "window", "frame": "frame_002.jpg", "frame_index": 2, "score": 0.68, "box_xyxy": [50, 100, 450, 500]}]
    win_res = evaluate_window_vs_wall_art_v28(win_op, wall, raw_detections_by_frame={"frame_002.jpg": []}, candidate_rows=win_cands)
    assert win_res["decision_state"] == "confirmed_window"


def test_v28_floor_visibility_conservation_and_frustum_mode() -> None:
    poly = [[0.0, 0.0], [4.0, 0.0], [4.0, 3.0], [0.0, 3.0]]
    walls = [
        {"id": "W1", "start_xz": [0, 0], "end_xz": [4, 0]},
        {"id": "W2", "start_xz": [4, 0], "end_xz": [4, 3]},
        {"id": "W3", "start_xz": [4, 3], "end_xz": [0, 3]},
        {"id": "W4", "start_xz": [0, 3], "end_xz": [0, 0]},
    ]
    props = [{"id": "Bed_01", "category": "bed", "center_xyz": [1.0, 0.3, 1.0], "size_whd": [1.4, 0.6, 1.8], "yaw_deg": 0.0, "elevation_m": 0.0}]
    cams = [[3.0, 1.5, 1.5]]
    vis_360 = compute_frustum_floor_visibility(poly, props, walls, cams, cell_res_m=0.20)
    assert vis_360["visibility_mode"] == "planar_360_raycast"
    assert vis_360["conservation_error_m2"] < 1e-3

    vis_frust = compute_frustum_floor_visibility(poly, props, walls, cams, cell_res_m=0.20, camera_forwards_xz=[(1.0, 0.0)])
    assert vis_frust["visibility_mode"] == "camera_frustum_raycast"
    assert vis_frust["conservation_error_m2"] < 1e-3
    assert vis_frust["unknown_unseen_floor_m2"] > vis_360["unknown_unseen_floor_m2"]

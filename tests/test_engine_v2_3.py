"""Unit & regression tests for Engine V2.3 generalizable algorithms."""
from __future__ import annotations

import math

import numpy as np
import pytest

from src.multiview_refinement import refine_props_multiview
from src.object_relations import (
    analyze_split_storage_duplicates,
    classify_scene_overlaps,
    merge_confirmed_duplicates,
)
from src.reprojection import (
    audit_and_repair_camera_poses,
    evaluate_reprojection_consistency,
    project_box_clipped,
)
from src.scene_reconstructor import _connect_collinear_counters_v23
from src.semantic_classification import apply_context_aware_semantics, classify_prop_semantics


def _make_prop(pid, cat, cx, cz, w, h, d, *, elev=0.0, yaw=0.0, conf=0.6, frames=None, raw_labels=None, alts=None):
    obs = []
    if frames and raw_labels:
        for fi, rl in zip(frames, raw_labels):
            obs.append({"frame_index": fi, "raw_label": rl, "score": conf, "point_count": 1000})
    p = {
        "id": pid,
        "category": cat,
        "center_xyz": [cx, elev + 0.5 * h, cz],
        "size_whd": [w, h, d],
        "elevation_m": elev,
        "yaw_deg": yaw,
        "confidence": conf,
        "reconstruction_evidence": {
            "supporting_frames": list(frames or []),
            "observations": obs,
        },
    }
    if alts:
        p["alternative_semantic_labels"] = list(alts)
    return p


def test_project_box_clipped_known_coords_and_near_plane():
    # Simple identity camera looking down +Z, K centered at (259, 259), f=400
    K = np.array([[400.0, 0.0, 259.0], [0.0, 400.0, 259.0], [0.0, 0.0, 1.0]])
    ext = np.eye(4)
    # Known 1x1x1 cube centered at (0, 0, 4)
    corners = np.array([
        [-0.5, -0.5, 3.5], [0.5, -0.5, 3.5], [0.5, 0.5, 3.5], [-0.5, 0.5, 3.5],
        [-0.5, -0.5, 4.5], [0.5, -0.5, 4.5], [0.5, 0.5, 4.5], [-0.5, 0.5, 4.5],
    ])
    bbox, segs, vis = project_box_clipped(corners, K, ext, (518, 518), (518, 518), "stretch")
    assert bbox is not None and vis == 8 and len(segs) == 12
    # Front face extends +-0.5 at z=3.5 -> +-400*0.5/3.5 = +-57.14 px around 259
    assert bbox[0] == pytest.approx(259.0 - 400.0 * 0.5 / 3.5, abs=1.0)
    assert bbox[2] == pytest.approx(259.0 + 400.0 * 0.5 / 3.5, abs=1.0)

    # Box straddling camera near plane (some corners at z=-1.0 behind camera!)
    straddle = corners.copy()
    straddle[:, 2] -= 4.0  # z in [-0.5, +0.5]
    bbox2, segs2, vis2 = project_box_clipped(straddle, K, ext, (518, 518), (518, 518), "stretch")
    assert bbox2 is not None and vis2 == 4 and len(segs2) > 0


def test_audit_and_repair_camera_poses_fixes_divergent_and_preserves_clean():
    K = np.array([[450.0, 0.0, 259.0], [0.0, 450.0, 259.0], [0.0, 0.0, 1.0]])
    h, w = 518, 518
    ys, xs = np.mgrid[0:h, 0:w]
    z = 3.0 + 0.002 * (xs - 259.0) + 0.001 * (ys - 259.0)
    x = (xs - 259.0) * z / 450.0
    y = (ys - 259.0) * z / 450.0
    wp0 = np.stack([x, y, z], axis=-1).astype(np.float32)
    wp = np.stack([wp0, wp0], axis=0)

    ext_clean = np.eye(4, dtype=np.float64)
    ang = math.radians(38.0)
    R_bad = np.array([[math.cos(ang), 0.0, math.sin(ang)], [0.0, 1.0, 0.0], [-math.sin(ang), 0.0, math.cos(ang)]])
    ext_bad = np.eye(4, dtype=np.float64)
    ext_bad[:3, :3] = R_bad

    repaired, diag = audit_and_repair_camera_poses(wp, np.stack([ext_clean, ext_bad]), np.stack([K, K]))
    assert diag[0]["was_repaired"] is False and diag[0]["status"] == "consistent"
    assert diag[1]["was_repaired"] is True and diag[1]["status"] == "repaired_pnp"
    assert diag[1]["repaired_median_px"] < 2.0
    assert diag[1]["rotation_diff_deg"] == pytest.approx(38.0, abs=2.0)
    assert np.allclose(repaired[1, :3, :3], np.eye(3), atol=0.05)


def test_context_aware_semantic_classification():
    bed = _make_prop("Bed_01", "bed", 0.0, 0.0, 1.6, 0.6, 2.0)
    laptop_as_tv = _make_prop("Tv_01", "tv", 0.0, 0.0, 0.48, 0.30, 0.25, elev=0.60, conf=0.82, frames=[2, 3, 7], raw_labels=["laptop", "laptop", "laptop"])
    conflict_tv = _make_prop("Tv_02", "tv", 1.5, 0.0, 0.65, 0.40, 0.20, elev=0.60, conf=0.62, frames=[1, 2], raw_labels=["laptop", "tv"])
    low_hood = _make_prop("Appliance_01", "appliance", 1.0, 1.0, 0.30, 0.55, 0.80, elev=0.50, conf=0.66, frames=[13, 14], raw_labels=["range hood", "water purifier"])
    compact_desk = _make_prop("Desk_01", "desk", 0.8, 0.8, 0.55, 0.56, 0.53, elev=0.0, conf=0.53, frames=[2, 9], raw_labels=["desk", "desk"], alts=[{"category": "counter", "confidence": 0.45}])

    rels = [{"entity_id": "Tv_01", "supported_by": "Bed_01"}]
    updated, audit = apply_context_aware_semantics([bed, laptop_as_tv, conflict_tv, low_hood, compact_desk], rels)
    by_id = {p["id"]: p for p in updated}

    assert by_id["Tv_01"]["category"] == "laptop"
    assert by_id["Tv_01"]["original_category"] == "tv"
    assert by_id["Tv_02"]["category"] == "tv"
    assert by_id["Tv_02"]["manual_review_required"] is True
    assert by_id["Appliance_01"]["manual_review_required"] is True
    assert by_id["Appliance_01"]["confidence"] <= 0.42
    assert by_id["Desk_01"]["manual_review_required"] is True
    assert any(c["category"] == "mini_refrigerator_or_side_cabinet" for c in by_id["Desk_01"]["semantic_audit"]["candidate_labels"])


def test_split_storage_duplicate_merges_overlap_and_preserves_adjacent():
    wardrobe = _make_prop("Wardrobe_01", "wardrobe", 1.56, 0.16, 0.50, 1.91, 0.71, conf=0.47, frames=[11, 12, 13], raw_labels=["wardrobe", "wardrobe", "cabinet wardrobe"])
    fridge_dup = _make_prop("Refrigerator_01", "refrigerator", 1.34, 0.17, 0.56, 1.82, 0.52, conf=0.49, frames=[13, 14], raw_labels=["refrigerator", "refrigerator"])
    fridge_adj = _make_prop("Refrigerator_02", "refrigerator", 2.30, 0.17, 0.60, 1.82, 0.60, conf=0.82, frames=[13, 14], raw_labels=["refrigerator", "refrigerator"])

    findings = analyze_split_storage_duplicates([wardrobe, fridge_dup, fridge_adj])
    assert len(findings) == 1
    assert findings[0]["keep_id"] == "Wardrobe_01"
    assert findings[0]["duplicate_id"] == "Refrigerator_01"

    merged, audit = merge_confirmed_duplicates([wardrobe, fridge_dup, fridge_adj], include_split_storage=True)
    assert len(merged) == 2
    assert len(audit) == 1
    kept = next(p for p in merged if p["id"] == "Wardrobe_01")
    assert kept["alternative_semantic_labels"][0]["merged_from_id"] == "Refrigerator_01"

    ov = classify_scene_overlaps(merged)
    assert ov["problematic_overlaps"] == 0


def test_kitchen_counter_continuity_14_cases():
    # 1. Genuine small dropout gap -> MERGE with provenance & confidence
    def _pair():
        return (
            _make_prop("Counter_1", "counter", 0.0, 2.0, 1.0, 0.90, 0.60, yaw=0.0, frames=[1]),
            _make_prop("Counter_2", "counter", 1.35, 2.0, 1.0, 0.90, 0.60, yaw=0.0, frames=[2]),
        )

    c1, c2 = _pair()
    out, aud = _connect_collinear_counters_v23([c1, c2])
    assert len(out) == 1 and aud[0]["status"] == "merged" and aud[0]["merge_confidence"] > 0.4
    assert len(out[0]["merged_counter_segments"]) == 1

    # 2. Washing machine / appliance occupying gap -> REJECT
    c1, c2 = _pair()
    washer = _make_prop("Washer_1", "appliance", 0.72, 2.0, 0.55, 0.85, 0.58, elev=0.0)
    out2, aud2 = _connect_collinear_counters_v23([c1, c2, washer])
    assert len(out2) == 3 and aud2[0]["status"] == "rejected_gap_occupied"

    # 3. Refrigerator occupying gap -> REJECT
    c1, c2 = _pair()
    fridge = _make_prop("Fridge_1", "refrigerator", 0.70, 2.0, 0.55, 1.80, 0.60, elev=0.0)
    out3, _ = _connect_collinear_counters_v23([c1, c2, fridge])
    assert len(out3) == 3

    # 4. Door opening overlapping gap -> REJECT
    c1, c2 = _pair()
    walls = [{"id": "W1", "start_xz": [-1.0, 2.3], "end_xz": [3.0, 2.3], "openings": [{"id": "D1", "type": "door", "offset_m": 1.35, "width_m": 0.80}]}]
    out4, aud4 = _connect_collinear_counters_v23([c1, c2], walls=walls)
    assert len(out4) == 2 and aud4[0]["status"] == "rejected_gap_occupied"

    # 5. Different counter heights -> REJECT
    c1, _ = _pair()
    c_tall = _make_prop("Counter_T", "counter", 1.35, 2.0, 1.0, 1.15, 0.60, yaw=0.0)
    out5, _ = _connect_collinear_counters_v23([c1, c_tall])
    assert len(out5) == 2

    # 6. Different counter depths -> REJECT
    c1, _ = _pair()
    c_deep = _make_prop("Counter_D", "counter", 1.35, 2.0, 1.0, 0.90, 0.95, yaw=0.0)
    out6, _ = _connect_collinear_counters_v23([c1, c_deep])
    assert len(out6) == 2

    # 7. Under-counter base cabinet supports continuity (should MERGE), tall pantry blocks (should REJECT)
    c1, c2 = _pair()
    base_cab = _make_prop("BaseCab_1", "cabinet", 0.70, 2.0, 0.55, 0.78, 0.45, elev=0.0)
    out_base, aud_base = _connect_collinear_counters_v23([c1, c2, base_cab])
    assert len(out_base) == 2 and aud_base[0]["status"] == "merged"

    c1, c2 = _pair()
    tall_cab = _make_prop("TallCab_1", "cabinet", 0.70, 2.0, 0.55, 1.85, 0.50, elev=0.0)
    out_tall, aud_tall = _connect_collinear_counters_v23([c1, c2, tall_cab])
    assert len(out_tall) == 3 and aud_tall[0]["status"] == "rejected_gap_occupied"

    # 8. Separate island / parallel opposite wall / L-shape corner / wide walkway -> PRESERVE
    c1, _ = _pair()
    c_opp = _make_prop("Counter_Opp", "counter", 0.0, 0.0, 1.0, 0.90, 0.60, yaw=180.0)
    c_l = _make_prop("Counter_L", "counter", 0.8, 1.2, 1.0, 0.90, 0.60, yaw=-90.0)
    c_wide = _make_prop("Counter_W", "counter", 2.5, 2.0, 1.0, 0.90, 0.60, yaw=0.0)
    out7, _ = _connect_collinear_counters_v23([c1, c_opp, c_l, c_wide])
    assert len(out7) == 4


def test_multiview_refinement_accepts_consistent_improvement():
    K = np.array([[420.0, 0.0, 259.0], [0.0, 420.0, 259.0], [0.0, 0.0, 1.0]])
    ext0 = np.eye(4, dtype=np.float64)
    ext1 = np.eye(4, dtype=np.float64)
    ext1[0, 3] = -0.5

    # Ground-truth prop at (0.0, 0.5, 3.0) size (0.8, 1.0, 0.6)
    gt_prop = _make_prop("Cabinet_01", "cabinet", 0.0, 3.0, 0.8, 1.0, 0.6, elev=0.0)
    # Initial noisy prop shifted +0.15 m in X
    noisy_prop = _make_prop("Cabinet_01", "cabinet", 0.15, 3.0, 0.8, 1.0, 0.6, elev=0.0)
    alignment = {"r_total": np.eye(3).tolist(), "floor_y_raw": 0.0, "scale_meters_per_unit": 1.0}
    manifest = {
        "reconstruction_meta": {"alignment": alignment, "vggt_preprocess_mode": "stretch"},
        "walls": [],
        "props": [noisy_prop],
    }

    from src.reprojection import _prop_box_corners_world
    dets = {}
    for fi, E in enumerate((ext0, ext1)):
        bb, _, _ = project_box_clipped(_prop_box_corners_world(gt_prop), K, E, (518, 518), (518, 518), "stretch")
        dets[f"frame_{fi:03d}.jpg"] = [{"label": "cabinet", "score": 0.9, "box_xyxy": list(bb)}]

    refined, audit = refine_props_multiview(
        manifest, np.stack([ext0, ext1]), np.stack([K, K]), dets, (518, 518), (518, 518),
        repair_poses=False, min_views=2,
    )
    assert audit["props_accepted"] == 1
    assert abs(refined["props"][0]["center_xyz"][0] - 0.0) < abs(noisy_prop["center_xyz"][0] - 0.0)
    assert audit["props"][0]["delta_iou"] > 0.05

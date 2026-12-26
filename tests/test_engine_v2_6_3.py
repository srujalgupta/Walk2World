"""Targeted regression tests for Engine V2.6.3 (opt-in experimental)."""
from __future__ import annotations

import numpy as np
import trimesh
from trimesh.visual.material import PBRMaterial

from src.boundary_estimation import build_floor_coverage_heatmap
from src.furniture_assemblies import apply_thin_physical_geometry_v263, build_furniture_assemblies
from src.parametric_furniture import build_parametric_prop_parts
from src.physical_relationships import audit_physical_relationships_v263
from src.scene_reconstructor import _attach_wall_prop_flush_v263


def _dummy_assign(mesh: trimesh.Trimesh, mat: PBRMaterial, **kwargs) -> trimesh.Trimesh:
    mesh.visual = trimesh.visual.TextureVisuals(material=mat)
    return mesh


def test_thin_mirror_physical_geometry_and_flush_seating() -> None:
    props = [
        {
            "id": "Cabinet_01",
            "category": "cabinet",
            "center_xyz": [1.8, 0.8, -2.5],
            "elevation_m": 0.0,
            "size_whd": [0.70, 1.60, 0.56],
            "yaw_deg": 0.0,
            "room_ownership": "current_room",
        },
        {
            "id": "Tv_01",
            "category": "mirror",
            "center_xyz": [1.8, 1.15, -2.62],
            "elevation_m": 0.63,
            "size_whd": [0.818, 1.032, 0.355],
            "yaw_deg": 0.0,
            "attached_to": "Cabinet_01",
            "room_ownership": "current_room",
        },
        {
            "id": "Laptop_01",
            "category": "laptop",
            "center_xyz": [0.5, 0.7, -1.8],
            "elevation_m": 0.58,
            "size_whd": [0.36, 0.22, 0.28],
            "yaw_deg": 0.0,
            "room_ownership": "current_room",
        },
    ]
    audit = apply_thin_physical_geometry_v263(props)
    assert len(audit) == 1
    mirror = props[1]
    assert mirror["observed_extent_whd_m"] == [0.818, 1.032, 0.355]
    assert mirror["size_whd"][2] == 0.045
    assert mirror["physical_geometry_kind"] == "thin_surface"
    # Laptop must stay untouched
    assert props[2]["size_whd"] == [0.36, 0.22, 0.28]

    rel = audit_physical_relationships_v263(props)
    assert rel["raw_observed_overlap_vol_m3"] > 0.08
    assert rel["physical_overlap_vol_m3"] == 0.0
    assert rel["unresolved_collisions"] == 0


def test_non_destructive_cabinet_assembly_preserves_all_entities() -> None:
    walls = [
        {"id": "Wall_West", "start_xz": [-1.45, -3.0], "end_xz": [-1.45, 0.4], "thickness_m": 0.14, "openings": []},
    ]
    props = [
        {
            "id": "Cabinet_02", "category": "cabinet",
            "center_xyz": [-1.08, 0.72, -1.00], "elevation_m": 0.0, "size_whd": [0.45, 1.44, 0.59],
            "yaw_deg": 90.0, "room_ownership": "current_room",
            "reconstruction_evidence": {"supporting_frames": [2, 3, 15]},
        },
        {
            "id": "Cabinet_04", "category": "cabinet",
            "center_xyz": [-0.84, 0.92, -1.24], "elevation_m": 0.0, "size_whd": [1.46, 1.83, 0.38],
            "yaw_deg": 90.0, "room_ownership": "current_room",
            "reconstruction_evidence": {"supporting_frames": [13, 14]},
        },
        {
            "id": "Cabinet_05", "category": "cabinet",
            "center_xyz": [-1.09, 1.77, -0.99], "elevation_m": 1.54, "size_whd": [0.45, 0.47, 0.58],
            "yaw_deg": 90.0, "room_ownership": "current_room",
            "reconstruction_evidence": {"supporting_frames": [2, 3, 14, 15]},
        },
    ]
    out, summary = build_furniture_assemblies(props, walls)
    assert len(out) == 3  # zero destructive merging!
    assert summary["assembly_count"] == 1
    assert set(summary["assemblies"][0]["member_ids"]) == {"Cabinet_02", "Cabinet_04", "Cabinet_05"}
    roles = {p["id"]: p["assembly_role"] for p in out}
    assert roles["Cabinet_05"] == "upper_module"
    assert "primary_body" in roles.values()

    rel = audit_physical_relationships_v263(out)
    assert rel["assembly_member_overlaps"] >= 1


def test_attach_wall_prop_flush_v263_caps_excessive_blind_slide() -> None:
    walls = [
        {"id": "Wall_North", "start_xz": [-2.0, 4.97], "end_xz": [2.0, 4.97], "thickness_m": 0.14, "openings": []},
    ]
    # Cabinet placed 0.90 m from wall inner face -> must NOT blindly slide 0.68 m!
    cx, cz, w_m, d_m, attached, row = _attach_wall_prop_flush_v263(
        "Cabinet_04", "cabinet", 0.0, 4.02, 0.80, 0.40, 180.0, walls, max_slide_m=0.28,
    )
    assert row["reason"] == "capped_excessive_wall_slide_review"
    assert row["total_shift_m"] <= 0.281
    assert attached is False
    assert row["raw_slide_m"] > 0.40


def test_parametric_furniture_generators_grounded_and_multipart() -> None:
    prim = PBRMaterial(name="prim", baseColorFactor=[0.5, 0.4, 0.3, 1.0])
    sec = PBRMaterial(name="sec", baseColorFactor=[0.3, 0.2, 0.15, 1.0])
    specs = [
        ("bed", 1.6, 0.60, 2.0),
        ("wardrobe", 1.4, 2.0, 0.58),
        ("cabinet", 0.9, 1.5, 0.42),
        ("refrigerator", 0.65, 1.8, 0.62),
        ("desk", 1.2, 0.76, 0.60),
        ("table", 1.1, 0.74, 0.70),
        ("chair", 0.50, 0.88, 0.50),
        ("counter", 2.2, 0.90, 0.62),
        ("mirror", 0.80, 1.0, 0.045),
    ]
    for cat, w, h, d in specs:
        parts = build_parametric_prop_parts(
            {"id": f"{cat}_1", "category": cat}, w, h, d,
            primary_mat=prim, secondary_mat=sec, assign_fn=_dummy_assign,
        )
        assert parts is not None and len(parts) >= 2
        min_y = min(float(m.bounds[0][1]) for _, m in parts)
        assert min_y >= -1e-4, f"{cat} sinks below floor: {min_y}"


def test_floor_coverage_heatmap_distinguishes_observed_free_vs_spur() -> None:
    bd = {
        "cells": [
            {
                "i": 0, "j": 0, "bounds_xz": [0.0, 0.0, 2.5, 3.0], "area_m2": 7.5,
                "occ_mean": 0.45, "floor_frac": 0.33, "ray2_frac": 0.20,
                "inlier_camera_indices": [0, 1, 2], "opening_inlier_frames": [],
                "status": "core_accepted",
            },
            {
                "i": 1, "j": 0, "bounds_xz": [2.5, 0.0, 3.25, 1.2], "area_m2": 0.9,
                "occ_mean": 0.42, "floor_frac": 0.25, "ray2_frac": 0.18,
                "inlier_camera_indices": [], "opening_inlier_frames": [13],
                "status": "core_accepted",
            },
        ]
    }
    walls = [
        {"id": "W1", "start_xz": [0.0, 0.0], "end_xz": [2.5, 0.0]},
        {"id": "W2", "start_xz": [3.25, 0.0], "end_xz": [3.25, 1.2]},
    ]
    hm = build_floor_coverage_heatmap(bd, [], walls)
    classes = {(c["i"], c["j"]): c["coverage_class"] for c in hm["cells"]}
    assert classes[(0, 0)] == "observed_free_space"
    assert classes[(1, 0)] == "weak_zero_cam_spur_review"
    we = {w["wall_id"]: w["evidence_status"] for w in hm["wall_evidence"]}
    assert we["W1"] == "supported"
    assert we["W2"] == "recess_or_spur_review"

"""Unit tests for Engine V3.0 Alpha 2 Milestone 3: video-derived textures & dual-sided shared walls."""
from __future__ import annotations

import numpy as np
from pathlib import Path

from src.house_exporter import export_connected_house_bundle
from src.house_textures import (
    build_dual_sided_wall_faces,
    make_neutral_fallback_material,
    score_texture_view_candidate,
)
from src.house_pipeline import run_house_pipeline
from src.evaluation.multi_room_suite import _make_rect_room


def test_texture_view_scoring_guards_mirrors_bleed_and_grazing():
    assert score_texture_view_candidate({"mirror_overlap_frac": 0.4})["accepted"] is False
    assert score_texture_view_candidate({"foreign_object_overlap_frac": 0.3})["accepted"] is False
    assert score_texture_view_candidate({"viewing_angle_deg": 80.0})["accepted"] is False
    good = score_texture_view_candidate({
        "viewing_angle_deg": 12.0,
        "distance_m": 2.0,
        "visible_area_frac": 0.55,
        "sharpness": 380.0,
        "exposure_error": 0.04,
        "occlusion_frac": 0.05,
    })
    assert good["accepted"] is True and good["score"] >= 0.70


def test_dual_sided_shared_wall_faces_non_coplanar_opposite_normals():
    ma, mb = build_dual_sided_wall_faces(
        [4.0, 0.0],
        [4.0, 3.0],
        ceiling_height_m=2.7,
        thickness_m=0.14,
        mat_side_a=make_neutral_fallback_material("side_a", (210, 180, 160, 255)),
        mat_side_b=make_neutral_fallback_material("side_b", (160, 190, 210, 255)),
    )
    # Separated cleanly by wall thickness (no coplanar Z-fighting!)
    sep = abs(float(ma.vertices[:, 0].mean() - mb.vertices[:, 0].mean()))
    assert abs(sep - 0.14) < 1e-4
    # Normals point strictly opposite directions!
    dot = float(np.dot(ma.face_normals[0], mb.face_normals[0]))
    assert dot < -0.99


def test_video_derived_house_export_with_real_cached_room_textures(tmp_path: Path):
    rooms = [
        _make_rect_room("r_a", 4.0, 3.5, offset_xz=(0, 0), room_type="bedroom"),
        _make_rect_room("r_b", 3.5, 3.5, offset_xz=(4.0, 0), room_type="kitchen"),
    ]
    res = run_house_pipeline("tex_test", rooms, tmp_path / "base", export_glb=False)
    exp = export_connected_house_bundle(
        res["house_manifest"],
        {"r_a": rooms[0], "r_b": rooms[1]},
        tmp_path / "out_vd",
        mode="video_derived",
        room_asset_dirs={},
    )
    diag = exp["diagnostics"]
    assert diag["glb_reload_validation"]["valid"] is True
    assert diag["node_counts"]["shared_dual_faces"] == 2
    assert any(p["source"] == "neutral_fallback_no_evidence" for p in diag["texture_provenance"])

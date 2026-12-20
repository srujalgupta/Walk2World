"""Tests for Walk2World room_builder and preflight_check."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import trimesh

from src.room_builder import build_scene_from_manifest, export_manifest_to_glb, validate_manifest


ROOT = Path(__file__).resolve().parent.parent
SAMPLE_MANIFEST = ROOT / "schemas" / "sample_manifest.json"


def test_sample_manifest_builds_separated_glb(tmp_path: Path) -> None:
    with SAMPLE_MANIFEST.open("r", encoding="utf-8") as f:
        manifest = json.load(f)

    out_glb = tmp_path / "sample_bedroom_01.glb"
    export_manifest_to_glb(SAMPLE_MANIFEST, out_glb)
    assert out_glb.is_file()
    assert out_glb.stat().st_size > 1000

    loaded = trimesh.load(out_glb, force="scene")
    assert isinstance(loaded, trimesh.Scene)

    node_names = set(loaded.graph.nodes_geometry)
    expected_nodes = {
        "Floor",
        "Wall_North",
        "Wall_East",
        "Wall_South",
        "Wall_West",
        "Door_01",
        "Bed_01",
        "Nightstand_01",
        "Desk_01",
        "Chair_01",
        "Wardrobe_01",
    }
    assert expected_nodes.issubset(node_names)

    # Verify floor top sits strictly at y = 0.0
    floor_mesh = build_scene_from_manifest(manifest).geometry["Floor_Mesh"]
    assert abs(float(floor_mesh.bounds[1][1]) - 0.0) < 1e-6

    # Verify every prop's bottom rests on y = 0.0
    for prop in manifest["props"]:
        pid = prop["id"]
        geom_name = f"{pid}_Mesh"
        tf, _ = loaded.graph[pid]
        mesh = loaded.geometry[geom_name].copy()
        mesh.apply_transform(tf)
        min_y = float(mesh.bounds[0][1])
        assert abs(min_y) < 1e-4, f"{pid} min_y expected 0.0, got {min_y}"
        assert mesh.area > 0.0

    # Verify Wall_North actually has a doorway cutout (no triangle centers inside Door_01 hole)
    wall_north_tf, wall_geom = loaded.graph["Wall_North"]
    wall_north = loaded.geometry[wall_geom].copy()
    wall_north.apply_transform(wall_north_tf)
    # Door_01 is at offset 0.4..1.3m along Wall_North (-2.1..+2.1m -> x in [-1.7, -0.8], y in [0, 2.05])
    centers = wall_north.triangles_center
    in_door_hole = (centers[:, 0] > -1.69) & (centers[:, 0] < -0.81) & (centers[:, 1] < 2.04)
    assert not np.any(in_door_hole), "Wall_North has triangles blocking Door_01!"


def test_preflight_check_and_keyframes(tmp_path: Path) -> None:
    import cv2
    from src.preflight_check import check_video_quality, extract_sharp_keyframes

    video_path = tmp_path / "synthetic_room.mp4"
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(video_path), fourcc, 10.0, (320, 240))
    rng = np.random.default_rng(42)
    for i in range(100):  # 10 seconds at 10 fps
        frame = rng.integers(80, 180, size=(240, 320, 3), dtype=np.uint8)
        cv2.rectangle(frame, (20 + i, 40), (140 + i, 180), (220, 220, 220), 2)
        writer.write(frame)
    writer.release()

    report = check_video_quality(video_path)
    assert report["passed"] is True
    assert report["stats"]["duration_s"] >= 9.5

    kf_dir = tmp_path / "keyframes"
    saved = extract_sharp_keyframes(video_path, kf_dir, num_keyframes=6, max_side=256)
    assert len(saved) == 6
    assert all(p.is_file() for p in saved)
    meta_file = kf_dir / "keyframes_meta.json"
    assert meta_file.is_file()
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    f_indices = [k["frame_idx"] for k in meta["keyframes"]]
    assert f_indices == sorted(f_indices) and len(f_indices) == 6

    from src.preflight_check import _frame_visual_richness

    blank_close = np.full((240, 320, 3), 120, dtype=np.uint8)
    cv2.line(blank_close, (150, 0), (150, 240), (180, 180, 180), 2)
    rich_scene = np.full((240, 320, 3), 100, dtype=np.uint8)
    for y in range(20, 220, 50):
        for x in range(20, 300, 60):
            cv2.rectangle(rich_scene, (x, y), (x + 35, y + 30), (220, 220, 220), 2)
    assert _frame_visual_richness(rich_scene) > _frame_visual_richness(blank_close) * 3.0


def test_validate_manifest_rejects_broken_geometry() -> None:
    import pytest

    with SAMPLE_MANIFEST.open("r", encoding="utf-8") as f:
        bad = json.load(f)
    bad["walls"][0]["openings"][0]["offset_m"] = 99.0  # Extends beyond wall length
    with pytest.raises(ValueError, match="out-of-bounds"):
        validate_manifest(bad)

    with SAMPLE_MANIFEST.open("r", encoding="utf-8") as f:
        dup = json.load(f)
    dup["props"][1]["id"] = dup["props"][0]["id"]
    with pytest.raises(ValueError, match="Duplicate"):
        validate_manifest(dup)

    with SAMPLE_MANIFEST.open("r", encoding="utf-8") as f:
        dup_win = json.load(f)
    dup_win["walls"][0]["openings"].append({
        "type": "window", "id": "Win_A", "offset_m": 2.0, "width_m": 0.5, "sill_m": 1.0, "height_m": 0.8
    })
    dup_win["walls"][1]["openings"].append({
        "type": "window", "id": "Win_A", "offset_m": 1.0, "width_m": 0.5, "sill_m": 1.0, "height_m": 0.8
    })
    with pytest.raises(ValueError, match="Duplicate"):
        validate_manifest(dup_win)

    with SAMPLE_MANIFEST.open("r", encoding="utf-8") as f:
        bowtie = json.load(f)
    bowtie["floor"]["polygon_xz"] = [[0, 0], [2, 2], [2, 0], [0, 2]]
    with pytest.raises(ValueError, match="non-self-intersecting"):
        validate_manifest(bowtie)

    with SAMPLE_MANIFEST.open("r", encoding="utf-8") as f:
        bad_elev = json.load(f)
    bad_elev["props"][0]["elevation_m"] = 9.9
    with pytest.raises(ValueError, match="elevation_m"):
        validate_manifest(bad_elev)

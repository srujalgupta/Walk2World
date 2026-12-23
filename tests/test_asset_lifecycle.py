from copy import deepcopy
import json
from pathlib import Path

import numpy as np
import pytest
import trimesh

from src.artifact_io import atomic_json, file_digest
from src.asset_lifecycle import audit_orphans, retain_asset_assignments, resolve_hero, validate_hero_mesh
from src.room_builder import build_prop_node
from src.texture_extractor import _resolve_alignment


def prop():
    return {"id": "Chair_01", "category": "chair", "center_xyz": [0, .5, 0],
            "size_whd": [1, 1, 1], "yaw_deg": 0}


def test_mesh_validation_and_checksum_fallback(tmp_path):
    path = tmp_path / "hero.glb"
    trimesh.creation.box().export(path)
    p = prop() | {"realistic_mesh": "hero.glb"}
    assert validate_hero_mesh(path)["triangles"] == 12
    assert resolve_hero(p, tmp_path)[0] == path
    assert p["hero_provenance"]["sha256"] == file_digest(path)
    trimesh.creation.icosphere(subdivisions=1).export(path)
    assert "checksum" in resolve_hero(p, tmp_path)[1]
    parts, transform = build_prop_node(p, mode="realistic", base_dir=tmp_path)
    assert parts and np.isfinite(transform).all()
    assert p["geometry_source"] == "library_match" and p["requires_review"]


def test_corrupt_and_oversized_meshes_fail_without_publishing(tmp_path):
    path = tmp_path / "bad.glb"
    path.write_bytes(b"not a glb")
    with pytest.raises(ValueError):
        validate_hero_mesh(path)
    trimesh.creation.box().export(path)
    with pytest.raises(ValueError, match="budget"):
        validate_hero_mesh(path, max_faces=2)


def test_generated_mesh_requires_matching_source_crop(tmp_path):
    mesh = tmp_path / "hero.glb"
    crop = tmp_path / "crop.png"
    trimesh.creation.box().export(mesh)
    crop.write_bytes(b"first source")
    item = prop() | {"realistic_mesh": mesh.name,
                     "hero_provenance": {"sha256": file_digest(mesh), "crop_sha256": file_digest(crop)}}
    assert resolve_hero(item, tmp_path, crop_reference=crop.name)[0] == mesh
    assert "missing" in resolve_hero(item, tmp_path)[1]
    crop.write_bytes(b"different source")
    parts, _ = build_prop_node(item, mode="realistic", base_dir=tmp_path, hero_crop=crop.name)
    assert parts and item["geometry_source"] == "library_match"
    assert "crop checksum" in item["geometry_fallback_reason"]
    assert item["requires_review"] and item["realistic_mesh"] == mesh.name


def test_locked_selection_takes_precedence_and_skips_inference(tmp_path):
    from src.triposr_runner import generate_triposr_hero_meshes
    trimesh.creation.box().export(tmp_path / "hero.glb")
    item = prop() | {"realistic_mesh": "hero.glb", "stylized_asset_id_locked": True,
                     "stylized_asset_id": "kenney/chair_wooden", "category": "counter"}
    for mode in ["realistic", "stylized"]:
        parts, _ = build_prop_node(item, mode=mode, base_dir=tmp_path)
        assert parts and item["stylized_asset_id"] == "kenney/chair_wooden"
    assert item["geometry_source"] == "manually_selected"
    assert item["asset_id"] == item["stylized_asset_id"]
    item["category"] = "bed"
    manifest = {"props": [item], "realistic_textures": {"triposr_crops": {item["id"]: "crop.png"}}}
    assert generate_triposr_hero_meshes(tmp_path, manifest) is manifest
    item["stylized_asset_id"] = "kenney/missing"
    build_prop_node(item, mode="realistic", base_dir=tmp_path)
    assert item["geometry_source"] == "greybox" and item["requires_review"]
    assert item["stylized_asset_id"] == "kenney/missing"


def test_reconstruction_keeps_exact_matches_and_rejects_stale_ids(tmp_path):
    path = tmp_path / "hero.glb"
    trimesh.creation.box().export(path)
    old = {"room_id": "room", "props": [prop() | {"realistic_mesh": "hero.glb"}]}
    fresh = {"room_id": "room", "props": [prop() | {"id": "Chair_02"}]}
    retain_asset_assignments(old, fresh, asset_root=tmp_path)
    assert fresh["props"][0]["id"] == "Chair_01"
    assert fresh["props"][0]["realistic_mesh"] == "hero.glb"
    moved = deepcopy(old)
    moved["props"][0].pop("realistic_mesh")
    moved["props"][0]["center_xyz"] = [5, .5, 0]
    retain_asset_assignments(old, moved, asset_root=tmp_path)
    assert "realistic_mesh" not in moved["props"][0]


def test_orphans_are_reported_never_reconnected(tmp_path):
    (tmp_path / "props").mkdir()
    trimesh.creation.box().export(tmp_path / "props/Chair_01_triposr.glb")
    manifest = {"props": [prop()]}
    rows = audit_orphans(manifest, tmp_path)
    assert len(rows) == 1 and rows[0]["requires_review"]
    assert "realistic_mesh" not in manifest["props"][0]


def test_atomic_json_does_not_destroy_success_on_serialization_failure(tmp_path):
    path = tmp_path / "scene.json"
    atomic_json(path, {"valid": 1})
    with pytest.raises(ValueError):
        atomic_json(path, {"bad": float("nan")})
    assert json.loads(path.read_text()) == {"valid": 1}


def test_exact_alignment_is_reused_without_refitting(monkeypatch):
    from src import texture_extractor as module
    monkeypatch.setattr(module, "fit_floor_plane_ransac", lambda *a, **k: pytest.fail("must not refit"))
    exact = 2.123456789
    manifest = {"scale_meters_per_unit": 2.1235, "reconstruction_meta": {
        "vggt_preprocess_mode": "pad", "alignment": {"r_total": np.eye(3).tolist(),
        "floor_y_raw": .123456789, "scale_meters_per_unit": exact}}}
    class Masks:
        files = []
    data = {"world_points": np.zeros((1, 2, 2, 3)), "world_conf": np.ones((1, 2, 2))}
    r, offset, scale, mode = _resolve_alignment(manifest, data, Masks(), {})
    assert scale == exact and offset == .123456789 and mode == "pad"
    p = np.array([[1, offset, 2]])
    assert np.allclose((p @ r.T - [0, offset, 0]) * scale, [[exact, 0, 2*exact]])
    manifest["reconstruction_meta"]["alignment"]["r_total"][0][0] = 2
    with pytest.raises(ValueError, match="alignment"):
        _resolve_alignment(manifest, data, Masks(), {})

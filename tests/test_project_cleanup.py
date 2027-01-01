"""Unit tests for the strictly reversible Stage B quarantine utility."""
from __future__ import annotations

import json
import pathlib

import pytest

from tools.project_cleanup import execute_manifest, is_strictly_protected, sha256_file


def _make_manifest(root: pathlib.Path, q_root: pathlib.Path, rels: list[str], category: str = "ephemeral_webgl") -> pathlib.Path:
    entries = []
    for rel in rels:
        fp = root / rel
        entries.append({
            "original_absolute_path": str(fp),
            "relative_path": rel,
            "size_bytes": fp.stat().st_size,
            "sha256": sha256_file(fp),
            "artifact_category": category,
            "proposed_action": "quarantine",
            "status": "planned",
        })
    mp = root / "cleanup_manifest.json"
    mp.write_text(json.dumps({
        "schema": "w2w_stage_b_manifest_v1",
        "project_root": str(root),
        "quarantine_root": str(q_root),
        "entries": entries,
    }, indent=2), encoding="utf-8")
    return mp


def test_dry_run_quarantine_verify_restore_roundtrip(tmp_path: pathlib.Path) -> None:
    proj = tmp_path / "proj"
    quar = tmp_path / "quarantine"
    (proj / "outputs" / "webgl_test1").mkdir(parents=True)
    f = proj / "outputs" / "webgl_test1" / "scene.glb"
    f.write_bytes(b"TEST_GLB_DATA" * 100)
    mp = _make_manifest(proj, quar, ["outputs/webgl_test1/scene.glb"])

    dr = execute_manifest(mp, mode="dry-run")
    assert dr["planned_count"] == 1 and f.is_file()

    qr = execute_manifest(mp, mode="quarantine")
    assert qr["moved_to_quarantine"] == 1
    assert qr["physical_disk_space_reclaimed_bytes"] == 0
    assert not f.exists()
    assert (quar / "outputs" / "webgl_test1" / "scene.glb").is_file()

    vr = execute_manifest(mp, mode="verify")
    assert vr["verified_count"] == 1

    rr = execute_manifest(mp, mode="restore")
    assert rr["restored_count"] == 1
    assert f.is_file() and f.read_bytes() == b"TEST_GLB_DATA" * 100


def test_protected_paths_and_modified_files_rejected(tmp_path: pathlib.Path) -> None:
    assert is_strictly_protected("outputs/colab/run1/inference/vggt_out.npz")
    assert is_strictly_protected("outputs/phase0/scene_manifest.json")
    assert is_strictly_protected("outputs/room_02/scene_manifest.json")
    assert is_strictly_protected("outputs/validation_zymjdry0/0_phase0/room_scene.glb")
    assert is_strictly_protected("outputs/release_candidates/v2_6_5/freeze_manifest.json")
    assert is_strictly_protected("outputs/test_videos/friend_bedroom_02.mp4")
    assert is_strictly_protected("src/scene_reconstructor.py")
    assert not is_strictly_protected("outputs/webgl_abc123/room.glb")

    from tools.output_catalog import classify_output_entry
    for bname in ("phase0", "room_02", "validation_zymjdry0", "colab_baseline_riwljr4z", "colab", "external_test_01", "release_candidates", "private_eval_reports"):
        _, prot, _ = classify_output_entry(bname)
        assert prot == "protected", f"{bname} must be protected, got {prot}"
    assert classify_output_entry("engine_v2_4_20261225")[1] == "archive_candidate"
    assert classify_output_entry("engine_v2_6_5_20261226")[1] == "protected"

    proj = tmp_path / "proj2"
    quar = tmp_path / "quar2"
    (proj / "outputs" / "webgl_x").mkdir(parents=True)
    f = proj / "outputs" / "webgl_x" / "a.glb"
    f.write_bytes(b"AAA" * 100)
    mp = _make_manifest(proj, quar, ["outputs/webgl_x/a.glb"])
    # Mutate file after preflight -> quarantine MUST refuse!
    f.write_bytes(b"BBB" * 100)
    with pytest.raises(ValueError, match="SHA-256 changed"):
        execute_manifest(mp, mode="quarantine")

    # Protected path inside manifest -> MUST refuse!
    (proj / "outputs" / "colab" / "x").mkdir(parents=True)
    pf = proj / "outputs" / "colab" / "x" / "keep.bin"
    pf.write_bytes(b"KEEP")
    pmp = _make_manifest(proj, quar, ["outputs/colab/x/keep.bin"])
    with pytest.raises(ValueError, match="Protected path"):
        execute_manifest(pmp, mode="quarantine")


def test_quarantine_inside_project_root_and_traversal_rejected(tmp_path: pathlib.Path) -> None:
    proj = tmp_path / "proj3"
    (proj / "outputs" / "webgl_y").mkdir(parents=True)
    f = proj / "outputs" / "webgl_y" / "y.glb"
    f.write_bytes(b"Y" * 50)
    mp = _make_manifest(proj, proj / "inside_quarantine", ["outputs/webgl_y/y.glb"])
    with pytest.raises(ValueError, match="outside project root"):
        execute_manifest(mp, mode="quarantine")

    mp_trav = tmp_path / "trav.json"
    mp_trav.write_text(json.dumps({
        "project_root": str(proj),
        "quarantine_root": str(tmp_path / "q3"),
        "entries": [{"relative_path": "../escape.txt", "size_bytes": 1, "sha256": "0" * 64}],
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="Unsafe relative path"):
        execute_manifest(mp_trav, mode="dry-run")

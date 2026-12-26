"""Regression tests for Engine V2.6.1 engineering cleanup, logic fixes & cache safety."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from src.geometry_tolerances import box_iou_xyxy
from src.multi_room import align_overlapping_windows_sim3
from src.room_ownership import classify_prop_room_ownership
from tools.cache_audit import check_inference_cache, is_protected_path


def test_canonical_box_iou_edge_cases():
    assert box_iou_xyxy((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert box_iou_xyxy((0, 0, 10, 10), (20, 20, 30, 30)) == 0.0
    # Zero-area & inverted boxes must safely return 0.0
    assert box_iou_xyxy((5, 5, 5, 10), (0, 0, 10, 10)) == 0.0
    assert box_iou_xyxy((10, 0, 0, 10), (0, 0, 10, 10)) == 0.0
    assert math.isclose(box_iou_xyxy((0, 0, 10, 10), (5, 0, 15, 10)), 50.0 / 150.0, rel_tol=1e-9)


def test_cache_audit_protects_paths_and_detects_corruption(tmp_path: Path):
    root = tmp_path / "repo"
    root.mkdir()
    # Protected paths & path traversal must ALWAYS return True
    assert is_protected_path(root / "outputs" / "phase0" / "scene_manifest.json", root) is True
    assert is_protected_path(root / "outputs" / "external_test_01" / "inference", root) is True
    assert is_protected_path(root / "private_eval" / "bedroom.private.json", root) is True
    assert is_protected_path(root / "test_videos" / "friend_bedroom_02.mp4", root) is True
    assert is_protected_path(root / ".." / "outside_dir", root) is True
    # Disposable __pycache__ inside src/ is NOT protected
    assert is_protected_path(root / "src" / "__pycache__", root) is False

    # Corrupt inference cache detection (without modifying or deleting files!)
    inf = tmp_path / "inf_corrupt"
    (inf / "keyframes").mkdir(parents=True)
    (inf / "vggt_out.npz").write_bytes(b"")  # empty!
    (inf / "masks.npz").write_bytes(b"ok")
    (inf / "detections.json").write_text("{broken json", encoding="utf-8")
    (inf / "keyframes" / "keyframes_meta.json").write_text("{}", encoding="utf-8")
    (inf / "tmp.partial").write_bytes(b"abc")
    res = check_inference_cache(inf)
    assert res["healthy"] is False
    assert "vggt_out.npz" in res["empty"]
    assert any("detections.json" in x for x in res["bad_json"])
    assert "tmp.partial" in res["partial_files"]


def test_sim3_exact_recovery_and_degenerate_polygon_safety():
    rng = np.random.default_rng(7)
    src = rng.normal(size=(32, 3))
    ang = 1.1
    R = np.array([[math.cos(ang), 0, math.sin(ang)], [0, 1, 0], [-math.sin(ang), 0, math.cos(ang)]])
    dst = 1.75 * (src @ R.T) + np.array([-1.2, 0.5, 3.4])
    res = align_overlapping_windows_sim3(src, dst)
    assert math.isclose(res["scale"], 1.75, rel_tol=1e-6)
    assert math.isclose(res["det_r"], 1.0, abs_tol=1e-6)

    # Degenerate polygon returns uncertain_ownership instead of crashing
    deg = classify_prop_room_ownership({"id": "P", "center_xyz": [0, 0, 0], "size_whd": [1, 1, 1]}, [[0, 0], [1, 0]], [])
    assert deg["state"] == "uncertain_ownership"


def test_studio_migration_has_no_undefined_rebuildscene():
    html = (Path(__file__).resolve().parent.parent / "viewer" / "index.html").read_text(encoding="utf-8")
    assert "rebuildScene(" not in html
    assert "applySaveMigration(project, plan);" in html


def test_json_cache_integrity_with_sha256_mismatch(tmp_path: Path):
    inf = tmp_path / "inf_bad_sha"
    (inf / "keyframes").mkdir(parents=True)
    (inf / "vggt_out.npz").write_bytes(b"tampered")
    (inf / "masks.npz").write_bytes(b"ok")
    (inf / "detections.json").write_text("{}", encoding="utf-8")
    (inf / "keyframes" / "keyframes_meta.json").write_text("{}", encoding="utf-8")
    (inf / "inference_manifest.json").write_text(json.dumps({
        "artifacts": {"vggt_out.npz": "0" * 64}
    }), encoding="utf-8")
    res = check_inference_cache(inf)
    assert res["healthy"] is False
    assert "vggt_out.npz" in res["digest_mismatches"]

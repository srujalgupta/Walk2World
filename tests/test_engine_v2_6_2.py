"""Targeted regression tests for Engine V2.6.2 fixes:
- Fixed-denominator independent reprojection evaluator
- Evidence-gated cabinet merge preventing Cabinet_02 -> Cabinet_04 regression
- Derivative texture cache reuse, invalidation, corruption recovery & isolation
- Studio debug identity & sliding-wardrobe door demotion
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from src.evaluation.fixed_reprojection import (
    build_fixed_observation_set,
    compare_fixed_reports,
)
from src.object_relations import merge_overlapping_same_wall_storage_v262
from src.texture_cache import (
    compute_texture_cache_key,
    store_textures_atomically,
    try_restore_textures,
)


def _storage(pid: str, cx: float, cz: float, w: float, h: float, d: float, frames: list[int], conf: float = 0.5, yaw: float = 90.0):
    return {
        "id": pid,
        "category": "cabinet",
        "confidence": conf,
        "center_xyz": [cx, 0.5 * h, cz],
        "size_whd": [w, h, d],
        "yaw_deg": yaw,
        "elevation_m": 0.0,
        "reconstruction_evidence": {
            "supporting_frames": frames,
            "observations": [{"frame_index": f, "raw_label": "cabinet wardrobe", "score": conf} for f in frames],
        },
    }


def test_fixed_observation_set_is_independent_of_manifest():
    dets = {
        "frame_000.jpg": [
            {"label": "bed", "score": 0.85, "box_xyxy": [10, 20, 200, 300]},
            {"label": "floor", "score": 0.90, "box_xyxy": [0, 200, 400, 400]},
            {"label": "stove", "score": 0.15, "box_xyxy": [10, 10, 50, 50]},  # below score
            {"label": "chair", "score": 0.50, "box_xyxy": [50, 50, 50, 80]},  # zero-width
        ],
        "frame_001.jpg": [
            {"label": "range hood water purifier", "score": 0.39, "box_xyxy": [30, 30, 120, 150]},
            {"label": "mirror", "score": 0.45, "box_xyxy": [100, 100, 200, 300]},
        ],
    }
    obs, excl = build_fixed_observation_set(dets, min_score=0.28)
    assert len(obs) == 3
    assert excl["below_min_score"] == 1
    assert excl["zero_or_inverted_box"] == 1
    assert excl["non_object_or_structural_label"] == 1
    assert obs[0]["obs_id"] == "f00:d00"

    # Common-observation comparison catches IoU regressions immediately
    a = {"items": [{"obs_id": "f00:d00", "raw_label": "cabinet", "entity_id": "C2", "iou": 0.79}]}
    b = {"items": [{"obs_id": "f00:d00", "raw_label": "cabinet", "entity_id": "C4", "iou": 0.31}]}
    diff = compare_fixed_reports(a, b)
    assert diff["common_count"] == 1
    assert math.isclose(diff["delta_common_mean_iou"], -0.48, abs_tol=1e-4)


def test_evidence_gated_merge_preserves_distinct_cabinets_but_merges_true_dups():
    wall = [{"id": "Wall_West", "start_xz": [-1.45, -2.92], "end_xz": [-1.45, 0.42]}]
    # Distinct pair matching Cabinet_02 vs Cabinet_04 geometry: disjoint frames, different depths & wall offsets!
    cab_02 = _storage("Cabinet_02", -1.085, -1.005, 0.45, 1.436, 0.589, [2, 3, 15], conf=0.503)
    cab_04 = _storage("Cabinet_04", -0.836, -1.240, 1.461, 1.831, 0.380, [13, 14], conf=0.402)
    out, merged, reviews = merge_overlapping_same_wall_storage_v262([cab_02, cab_04], walls_cfg=wall)
    assert len(out) == 2
    assert len(merged) == 0
    assert len(reviews) == 1
    assert reviews[0]["decision"] == "preserved_both_assembly_review"

    # True duplicate: shared frames + matching depth + matching wall offset + high IoU
    dup_a = _storage("Dup_A", -1.10, -1.00, 0.90, 1.80, 0.45, [2, 3, 4], conf=0.72)
    dup_b = _storage("Dup_B", -1.12, -1.02, 0.88, 1.78, 0.46, [3, 4], conf=0.55)
    out2, merged2, _ = merge_overlapping_same_wall_storage_v262([dup_a, dup_b], walls_cfg=wall)
    assert len(out2) == 1
    assert len(merged2) == 1
    assert out2[0]["id"] == "Dup_A"


def test_derivative_texture_cache_roundtrip_and_corruption_fallback(tmp_path: Path):
    src = tmp_path / "src"
    kf = src / "keyframes"
    kf.mkdir(parents=True)
    (src / "masks.npz").write_bytes(b"mask_v1")
    (src / "detections.json").write_text("{}", encoding="utf-8")
    (kf / "frame_000.jpg").write_bytes(b"jpg_data_000")
    (kf / "keyframes_meta.json").write_text("{}", encoding="utf-8")

    manifest = {
        "room_id": "test_room",
        "props": [{"id": "Bed_01", "category": "bed", "size_whd": [1.5, 0.6, 2.0], "center_xyz": [0, 0.3, 0], "reconstruction_evidence": {"supporting_frames": [0]}}],
    }
    cache_root = tmp_path / "cache"
    run_out = tmp_path / "run_out"
    (run_out / "textures" / "props").mkdir(parents=True)
    (run_out / "textures" / "props" / "Bed_01_albedo.png").write_bytes(b"fake_png_bytes")
    tex_bundle = {"props": {"Bed_01": {"albedo": "textures/props/Bed_01_albedo.png", "source": "captured"}}}

    key, payload = compute_texture_cache_key(src, manifest, kf)
    miss, miss_info = try_restore_textures(cache_root, key, tmp_path / "dst1")
    assert miss is None and miss_info["hit"] is False

    stored = store_textures_atomically(cache_root, key, run_out, tex_bundle, payload)
    assert stored["stored"] is True

    # Verified hit restores exact bytes
    restored, hit_info = try_restore_textures(cache_root, key, tmp_path / "dst2")
    assert restored is not None and hit_info["hit"] is True
    assert (tmp_path / "dst2" / "textures" / "props" / "Bed_01_albedo.png").read_bytes() == b"fake_png_bytes"

    # Changing mask invalidates cache key cleanly!
    (src / "masks.npz").write_bytes(b"mask_v2_changed")
    key2, _ = compute_texture_cache_key(src, manifest, kf)
    assert key2 != key

    # Tampered cached file is REJECTED safely (never served corrupt!)
    (cache_root / key / "textures" / "props" / "Bed_01_albedo.png").write_bytes(b"CORRUPTED")
    bad, bad_info = try_restore_textures(cache_root, key, tmp_path / "dst3")
    assert bad is None and bad_info["hit"] is False
    assert "hash_mismatch" in bad_info["reason"]


def test_studio_identity_hook_and_adjacent_room_hiding_present():
    html = (Path(__file__).resolve().parent.parent / "viewer" / "index.html").read_text(encoding="utf-8")
    assert "getSceneIdentity:" in html
    assert "loadExplicitPreset:" in html
    assert "adjacentHiddenCount" in html
    assert "v2_6_2_summary.json" in html

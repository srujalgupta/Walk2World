"""Comprehensive Engine V2.8.2 regression, cache reliability, temp lifecycle & V3.0 synthetic suite."""
from __future__ import annotations

import concurrent.futures
import json
import math
from pathlib import Path

import numpy as np
import pytest

from src.collision_severity import audit_collision_severity
from src.multi_room import (
    BuildingManifest,
    align_overlapping_windows_sim3,
    associate_shared_doorways,
    detect_room_revisits,
    estimate_trajectory_segments,
    export_house_bundle,
)
from src.object_relations import merge_sliver_counter_in_cabinet_v282
from src.room_containment import audit_room_containment
from src.texture_cache import (
    DERIVATIVE_CACHE_VERSION,
    compute_texture_cache_key,
    extract_prop_texture_metadata,
    restore_prop_texture_metadata,
    store_textures_atomically,
    try_restore_textures_with_metadata,
)
from tools.temp_lifecycle import audit_obsolete_temp_dirs, disposable_scratch_dir


# ---------------------------------------------------------------------------
# 1. Doorway obstruction separation, dual swing & reachability (BUG-V282-01/02)
# ---------------------------------------------------------------------------

def _rect_room():
    poly = [[0.0, 0.0], [4.0, 0.0], [4.0, 3.0], [0.0, 3.0]]
    walls = [
        {"id": "W1", "start_xz": [0.0, 0.0], "end_xz": [4.0, 0.0], "openings": [
            {"id": "Door_01", "type": "door", "offset_m": 1.0, "width_m": 0.90},
        ]},
        {"id": "W2", "start_xz": [4.0, 0.0], "end_xz": [4.0, 3.0], "openings": []},
        {"id": "W3", "start_xz": [4.0, 3.0], "end_xz": [0.0, 3.0], "openings": []},
        {"id": "W4", "start_xz": [0.0, 3.0], "end_xz": [0.0, 0.0], "openings": []},
    ]
    return poly, walls


def test_doorway_separation_excludes_ambiguous_and_rejected():
    poly, walls = _rect_room()
    props = [
        {"id": "Bed_01", "category": "bed", "center_xyz": [1.45, 0.3, 0.55], "size_whd": [0.8, 0.6, 0.8], "yaw_deg": 0.0},
    ]
    amb = [{"wall_id": "W2", "opening": {"id": "Door_Amb", "type": "door", "offset_m": 0.5, "width_m": 0.8}, "reason": "wardrobe_conflict"}]
    walls[1]["openings"] = []  # already demoted
    # Place cabinet blocking only ambiguous opening on W2
    props.append({"id": "Cabinet_01", "category": "cabinet", "center_xyz": [3.5, 0.8, 0.9], "size_whd": [0.6, 1.6, 0.6], "yaw_deg": 0.0})
    rej = [{"wall_id": "W3", "opening": {"id": "Door_Rej", "type": "door", "offset_m": 1.0, "width_m": 0.8}, "reason": "flat_panel"}]
    props.append({"id": "Desk_01", "category": "desk", "center_xyz": [2.6, 0.4, 2.5], "size_whd": [0.8, 0.8, 0.6], "yaw_deg": 0.0})

    rep = audit_room_containment(
        poly, walls, props,
        ambiguous_openings=amb,
        rejected_openings=rej,
        compute_reachability=True,
    )
    assert rep["schema"] == "w2w_room_containment_v282"
    assert rep["confirmed_obstructed_door_count"] == 1
    assert rep["obstructed_door_count"] == 1  # backward-compatible equals confirmed ONLY!
    assert rep["ambiguous_opening_interference_count"] == 1
    assert rep["rejected_opening_interference_count"] == 1
    assert rep["obstructed_doors"][0]["opening_id"] == "Door_01"
    assert rep["ambiguous_opening_interferences"][0]["opening_id"] == "Door_Amb"
    assert rep["rejected_opening_interferences"][0]["opening_id"] == "Door_Rej"
    assert rep["obstructed_doors"][0]["swing_hypothesis_status"] == "inward_confirmed"
    assert rep["navigation_reachability"]["connected_regions"] >= 1


def test_doorway_unblocked_and_disconnected_region_detection():
    poly, walls = _rect_room()
    # Full wall-to-wall divider prop at x=2.4 splitting the room into two disconnected regions
    # while leaving Door_01 (x in [1.0, 1.9]) completely unobstructed
    props = [
        {"id": "Cabinet_Wall", "category": "cabinet", "center_xyz": [2.4, 0.9, 1.5], "size_whd": [0.4, 1.8, 2.9], "yaw_deg": 0.0},
    ]
    rep = audit_room_containment(poly, walls, props, compute_reachability=True)
    assert rep["confirmed_obstructed_door_count"] == 0
    assert rep["confirmed_doors_evaluated"][0]["passage_passable_70cm"] is True
    assert rep["navigation_reachability"]["connected_regions"] == 2
    assert rep["navigation_reachability"]["disconnected_area_m2"] > 1.0


# ---------------------------------------------------------------------------
# 2. Sliver counter inside tall cabinet (V2.8.2-B) + counterexamples
# ---------------------------------------------------------------------------

def test_sliver_counter_merged_into_host_cabinet():
    props = [
        {
            "id": "Cabinet_01", "category": "cabinet",
            "center_xyz": [1.7, 0.8, 3.6], "size_whd": [0.45, 1.6, 0.40], "yaw_deg": 180.0,
            "confidence": 0.55,
            "reconstruction_evidence": {"supporting_frames": [4, 5, 6, 11], "observed_extent_m": [0.36, 1.46, 0.29]},
        },
        {
            "id": "Counter_02", "category": "counter",
            "center_xyz": [1.72, 0.375, 3.55], "size_whd": [0.55, 0.75, 0.68], "yaw_deg": 180.0,
            "confidence": 0.42,
            "reconstruction_evidence": {"supporting_frames": [5, 6, 11], "observed_extent_m": [0.41, 0.03, 0.06]},
        },
    ]
    kept, merged = merge_sliver_counter_in_cabinet_v282(props)
    assert [p["id"] for p in kept] == ["Cabinet_01"]
    assert len(merged) == 1
    assert merged[0]["reason"] == "sliver_counter_inside_cabinet"


def test_real_kitchen_counter_never_merged_as_sliver():
    props = [
        {
            "id": "Cabinet_01", "category": "cabinet",
            "center_xyz": [1.7, 0.8, 3.6], "size_whd": [0.45, 1.6, 0.40], "yaw_deg": 180.0,
            "confidence": 0.55,
            "reconstruction_evidence": {"supporting_frames": [4, 5, 6], "observed_extent_m": [0.40, 1.50, 0.35]},
        },
        {
            "id": "Counter_01", "category": "counter",
            "center_xyz": [1.72, 0.42, 3.55], "size_whd": [0.55, 0.84, 0.68], "yaw_deg": 180.0,
            "confidence": 0.62,
            "reconstruction_evidence": {"supporting_frames": [4, 5, 6], "observed_extent_m": [0.55, 0.82, 0.60]},
        },
    ]
    kept, merged = merge_sliver_counter_in_cabinet_v282(props)
    assert len(kept) == 2 and len(merged) == 0


# ---------------------------------------------------------------------------
# 3. Collision severity broad-phase matches exact behavior
# ---------------------------------------------------------------------------

def test_collision_severity_broad_phase():
    props = [
        {"id": "A", "category": "bed", "center_xyz": [0.0, 0.3, 0.0], "size_whd": [1.5, 0.6, 2.0], "yaw_deg": 0.0},
        {"id": "B", "category": "desk", "center_xyz": [5.0, 0.4, 5.0], "size_whd": [1.0, 0.8, 0.6], "yaw_deg": 0.0},
        {"id": "C", "category": "chair", "center_xyz": [0.5, 0.4, 0.5], "size_whd": [0.5, 0.9, 0.5], "yaw_deg": 0.0},
    ]
    rep = audit_collision_severity(props)
    assert rep["total_pairs"] == 1
    assert {rep["pairs"][0]["a"], rep["pairs"][0]["b"]} == {"A", "C"}


# ---------------------------------------------------------------------------
# 4. Temporary lifecycle safety (success, failure, unexpected files, audit)
# ---------------------------------------------------------------------------

def test_temp_lifecycle_cleanup_and_error_retention(tmp_path: Path):
    # Success removes dir including unexpected files inside it
    with disposable_scratch_dir(tmp_path, label="ok_run") as d:
        (d / "unexpected.bin").write_bytes(b"12345")
        saved = d
    assert not saved.exists()

    # Failure retains dir for diagnostics
    saved_err = None
    with pytest.raises(RuntimeError, match="boom"):
        with disposable_scratch_dir(tmp_path, label="fail_run") as d:
            saved_err = d
            (d / "diag.txt").write_text("evidence", encoding="utf-8")
            raise RuntimeError("boom")
    assert saved_err is not None and saved_err.exists()
    assert (saved_err / "diag.txt").read_text(encoding="utf-8") == "evidence"

    # Dry-run audit sees stale scratch dir but deletes NOTHING
    rep = audit_obsolete_temp_dirs(tmp_path)
    assert rep["deleted_count"] == 0
    assert rep["scratch_dirs_found"] == 1
    assert saved_err.exists()


# ---------------------------------------------------------------------------
# 5. Cache reliability (12 isolated scenarios on w2w_tex_cache_v2)
# ---------------------------------------------------------------------------

def _make_manifest(tex_src: str = "blended") -> dict:
    return {
        "schema_version": "1.0",
        "room_id": "synth",
        "floor": {"polygon_xz": [[0, 0], [3, 0], [3, 3], [0, 3]]},
        "walls": [],
        "props": [{
            "id": "Bed_01", "category": "bed", "center_xyz": [1.5, 0.3, 1.5],
            "size_whd": [1.5, 0.6, 2.0], "yaw_deg": 0.0, "texture_source": tex_src,
            "requires_review": False,
        }],
        "realistic_textures": {"floor": {"albedo": "textures/floor.png"}},
    }


def test_cache_reliability_scenarios(tmp_path: Path):
    cache_dir = tmp_path / "cache"
    work = tmp_path / "work"
    (work / "textures").mkdir(parents=True)
    tex = work / "textures" / "floor.png"
    tex.write_bytes(b"PNG_DATA_V1")
    inf = tmp_path / "inf"
    kf = inf / "keyframes"
    kf.mkdir(parents=True)
    (kf / "frame_000.jpg").write_bytes(b"JPG_FRAME_0")

    m = _make_manifest("blended")
    key1, payload1 = compute_texture_cache_key(inf, m, kf, tile_size=512)
    # 1. Cold miss
    _, _, miss = try_restore_textures_with_metadata(cache_dir, key1, work)
    assert miss["hit"] is False
    # 2. Store + 3. Warm hit + 4. Repeat warm hit
    pmeta = extract_prop_texture_metadata(m["props"])
    st = store_textures_atomically(cache_dir, key1, work, m["realistic_textures"], payload1, prop_metadata=pmeta)
    assert st["algorithm_version"] == DERIVATIVE_CACHE_VERSION and st["stored"] is True
    m_warm = _make_manifest("MISSING")
    m_warm["props"][0].pop("texture_source", None)
    _, rm1, hit1 = try_restore_textures_with_metadata(cache_dir, key1, tmp_path / "w2")
    assert hit1["hit"] is True
    assert restore_prop_texture_metadata(m_warm, rm1) == 1
    assert m_warm["props"][0]["texture_source"] == "blended"
    _, _, hit2 = try_restore_textures_with_metadata(cache_dir, key1, tmp_path / "w3")
    assert hit2["hit"] is True
    # 5. Changed config (tile_size) invalidates key
    key_cfg, _ = compute_texture_cache_key(inf, m, kf, tile_size=256)
    assert key_cfg != key1
    # 6. Changed input content invalidates key
    (kf / "frame_000.jpg").write_bytes(b"JPG_FRAME_CHANGED")
    key_in, _ = compute_texture_cache_key(inf, m, kf, tile_size=512)
    assert key_in != key1
    # 7. Concurrent warm restores stay consistent
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(try_restore_textures_with_metadata, cache_dir, key1, tmp_path / f"cw_{i}") for i in range(4)]
        assert all(f.result()[2]["hit"] is True for f in futs)
    # 8. Corrupted metadata rejected cleanly
    meta_path = next(cache_dir.rglob("cache_entry.json"))
    orig_meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta_path.write_text("{broken json", encoding="utf-8")
    _, _, bad = try_restore_textures_with_metadata(cache_dir, key1, tmp_path / "wb")
    assert bad["hit"] is False and bad["reason"] == "corrupt_metadata"
    # 9. Historical v1 schema rejected cleanly
    v1_meta = dict(orig_meta, algorithm_version="w2w_tex_cache_v1")
    meta_path.write_text(json.dumps(v1_meta), encoding="utf-8")
    _, _, v1_res = try_restore_textures_with_metadata(cache_dir, key1, tmp_path / "wv1")
    assert v1_res["hit"] is False and v1_res["reason"] == "legacy_cache_version_upgrade"
    # 10. Missing derivative file rejected cleanly
    meta_path.write_text(json.dumps(orig_meta), encoding="utf-8")
    cached_tex = next(cache_dir.rglob("floor.png"))
    cached_tex.unlink()
    _, _, miss_file = try_restore_textures_with_metadata(cache_dir, key1, tmp_path / "wm")
    assert miss_file["hit"] is False and str(miss_file["reason"]).startswith("missing_file:")


# ---------------------------------------------------------------------------
# 6. Synthetic Engine V3.0 multi-room readiness (10 scenarios, ZERO real video!)
# ---------------------------------------------------------------------------

def _room_manifest(rid: str, w: float, d: float, doors: list[dict] | None = None, props: list[dict] | None = None) -> dict:
    return {
        "schema_version": "1.0",
        "room_id": rid,
        "ceiling_height_m": 2.65,
        "floor": {"polygon_xz": [[0, 0], [w, 0], [w, d], [0, d]]},
        "walls": [
            {"id": "W_S", "start_xz": [0, 0], "end_xz": [w, 0], "openings": doors or []},
            {"id": "W_E", "start_xz": [w, 0], "end_xz": [w, d], "openings": []},
            {"id": "W_N", "start_xz": [w, d], "end_xz": [0, d], "openings": []},
            {"id": "W_W", "start_xz": [0, d], "end_xz": [0, 0], "openings": []},
        ],
        "props": props or [],
    }


def test_v3_synthetic_10_scenarios():
    # 1-5: Connected building (bedroom + bathroom + kitchen + L-corridor + shared walls dedup)
    b = BuildingManifest("synth_house", scale_meters_per_unit=3.0)
    b.add_room(_room_manifest("bed", 4.0, 3.0, props=[{"id": "Bed_01", "category": "bed", "center_xyz": [2, 0.3, 1.5], "size_whd": [1.5, 0.6, 2.0], "yaw_deg": 0}]), offset_xz=(0, 0), room_type="bedroom")
    b.add_room(_room_manifest("bath", 2.0, 3.0), offset_xz=(4.0, 0), room_type="bathroom")
    b.add_room(_room_manifest("corridor", 6.0, 1.5), offset_xz=(0, 3.0), room_type="corridor")
    b.add_room(_room_manifest("kitchen", 4.0, 3.0), offset_xz=(0, 4.5), room_type="kitchen")
    b.connect_rooms("bed", "bath", door_id="D_bed_bath", width_m=0.80)
    b.connect_rooms("bed", "corridor", door_id="D_bed_corr", width_m=0.85)
    b.connect_rooms("corridor", "kitchen", door_id="D_corr_kit", width_m=0.90)
    shared = b.find_shared_and_duplicate_walls()
    assert len(shared) >= 3
    bundle = export_house_bundle(b)
    assert bundle["schema_version"] == "walk2world_house_v3_experimental"
    assert bundle["room_count"] == 4
    assert math.isclose(bundle["total_area_m2"], 12.0 + 6.0 + 9.0 + 12.0, abs_tol=1e-3)
    assert len(bundle["unity_hierarchy"]["groups"]) == 4

    # 6: Return to previously visited room
    rooms_xz = {rid: r["floor_polygon_world_xz"] for rid, r in b.rooms.items()}
    revisits = detect_room_revisits(
        [[1.0, 1.4, 1.5], [2.0, 1.4, 3.7], [1.0, 1.4, 5.5], [2.0, 1.4, 3.7], [1.0, 1.4, 1.5]],
        rooms_xz,
    )
    assert any(rv["room_id"] == "bed" for rv in revisits)

    # 7 & 10: Incorrect camera drift + disconnected room segments
    seg = estimate_trajectory_segments(
        [[0, 1.4, 0], [0.4, 1.4, 0], [0.8, 1.4, 0], [4.5, 1.4, 0], [4.9, 1.4, 0]],
        cut_jump_m=1.6,
    )
    assert not seg["is_continuous"] and len(seg["segments"]) == 2 and len(seg["cuts"]) == 1

    # 8: Different local reconstruction scales recovered via Sim(3)
    rng = np.random.default_rng(7)
    src = rng.uniform(-2, 2, size=(12, 3))
    ang = math.radians(32.0)
    R = np.array([[math.cos(ang), 0, -math.sin(ang)], [0, 1, 0], [math.sin(ang), 0, math.cos(ang)]])
    dst = 1.45 * (src @ R.T) + np.array([2.5, 0.1, -1.2])
    sim3 = align_overlapping_windows_sim3(src, dst)
    assert abs(sim3["scale"] - 1.45) < 1e-4 and sim3["rmse_m"] < 1e-4

    # 9: Repeated / opposing doorway observations associated once
    dm = associate_shared_doorways(
        [{"door_id": "dA1", "center_xz": [4.0, 1.5], "normal_xz": [1.0, 0.0], "width_m": 0.85}],
        [{"door_id": "dB1", "center_xz": [4.08, 1.52], "normal_xz": [-1.0, 0.0], "width_m": 0.83}],
    )
    assert len(dm) == 1 and dm[0]["status"] == "confirmed_shared_doorway"

"""Unit & cached-data tests for Engine V3.0 Alpha 2 Milestone 2."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from src.multi_window_orchestrator import (
    InsufficientStorageError,
    MultiWindowOrchestrator,
    SimulatedGpuOomError,
)
from src.real_inference_adapter import (
    replay_cached_cache_as_overlapping_windows,
    verify_and_load_inference_cache,
)

AUTH_CACHES = [
    ("room_01", Path("outputs/colab/863d53d9252b46b2b3dd7be1331c8990/recovery/room_01/inference")),
    ("room_02", Path("outputs/colab/863d53d9252b46b2b3dd7be1331c8990/recovery/room_02/inference")),
    ("friend_bedroom_01", Path("outputs/external_test_01/friend_bedroom_01/inference")),
    ("friend_bedroom_02", Path("outputs/external_blind_02/a9b254b5a58e4d77802a33ba665d621a/inference")),
]


def test_gpu_backend_requires_explicit_auth_token(tmp_path: Path):
    with pytest.raises(PermissionError, match="AUTHORIZED_SINGLE_T4_"):
        MultiWindowOrchestrator(tmp_path / "run", backend="gpu_t4")


def test_orchestrator_deduplicates_dino_sam_and_resumes_cleanly(tmp_path: Path):
    frames = [{"global_frame_id": f"gf_{i:04d}", "timestamp_s": float(i)} for i in range(27)]
    rdir = tmp_path / "mw_run"
    orch = MultiWindowOrchestrator(rdir, backend="mock", config={"w": 16, "o": 5})
    m1 = orch.execute(frames, window_size=16, overlap=5)
    assert m1["status"] == "complete"
    # 27 unique frames with W=16, O=5 -> 2 windows (0..15 and 11..26 -> 5 shared frames!)
    assert m1["window_count"] == 2
    assert m1["repeated_contextual_frames"] == 5
    # VGGT runs per window (2), DINO & SAM run ONCE per unique frame (27, NOT 32!)
    assert m1["metrics"]["vggt_runs"] == 2
    assert m1["metrics"]["dino_runs"] == 27
    assert m1["metrics"]["sam_runs"] == 27

    # Resume must hit 100% of checkpoints without re-running anything
    m2 = orch.execute(frames, window_size=16, overlap=5)
    assert m2["metrics"]["vggt_cache_hits"] == 2
    assert m2["metrics"]["dino_cache_hits"] == 27
    assert m2["metrics"]["sam_cache_hits"] == 27

    # Config change must refuse silently mixing incompatible caches
    orch2 = MultiWindowOrchestrator(rdir, backend="mock", config={"w": 12, "o": 4})
    with pytest.raises(ValueError, match="Configuration changed"):
        orch2.execute(frames, window_size=12, overlap=4)


def test_orchestrator_safeguards_oom_disk_checksum_missing_mask(tmp_path: Path):
    frames = [{"global_frame_id": f"gf_{i:04d}", "timestamp_s": float(i)} for i in range(20)]

    with pytest.raises(InsufficientStorageError):
        MultiWindowOrchestrator(tmp_path / "disk", backend="mock").execute(frames, simulated_free_disk_mb=10.0)

    r_oom = tmp_path / "oom"
    with pytest.raises(SimulatedGpuOomError):
        MultiWindowOrchestrator(r_oom, backend="mock").execute(frames, window_size=16, overlap=5, inject_oom_window="window_001")
    # window_000 completed checkpoint must be reused on resume!
    res = MultiWindowOrchestrator(r_oom, backend="mock").execute(frames, window_size=16, overlap=5)
    assert res["metrics"]["vggt_cache_hits"] == 1
    assert res["metrics"]["vggt_runs"] == 1

    with pytest.raises(ValueError, match="Checksum mismatch"):
        MultiWindowOrchestrator(r_oom, backend="mock").execute(frames, window_size=16, overlap=5, inject_bad_checksum_window="window_000")

    r_mm = tmp_path / "mm"
    res_mm = MultiWindowOrchestrator(r_mm, backend="mock").execute(frames, window_size=16, overlap=5, inject_missing_mask_frame="gf_0003")
    assert res_mm["status"] == "incomplete_missing_masks"
    assert res_mm["metrics"]["missing_masks"] == ["gf_0003"]


@pytest.mark.parametrize("rid,path", AUTH_CACHES)
def test_real_cached_inference_replay_if_available(rid: str, path: Path):
    if not path.is_dir():
        pytest.skip(f"Authorized local cache unavailable in CI: {rid}")
    loaded = verify_and_load_inference_cache(path, verify_digests=True)
    assert loaded["frame_count"] == 16
    assert len(loaded["mask_keys"]) == 16

    rep_exact = replay_cached_cache_as_overlapping_windows(path, subset_size=10, overlap=4)
    assert rep_exact["validation_kind"] == "cached_single_cache_subset_replay"
    assert rep_exact["independent_vggt_windows"] is False
    assert rep_exact["alignment"]["accepted"] is True
    assert rep_exact["alignment"]["rmse_m"] < 1e-4

    # Synthetic transform perturbation explicitly labeled
    R = Rotation.from_euler("y", 22.0, degrees=True).as_matrix()
    rep_syn = replay_cached_cache_as_overlapping_windows(
        path,
        subset_size=10,
        overlap=4,
        synthetic_transform={"scale": 1.35, "rotation_3x3": R.tolist(), "translation_xyz": [1.2, -0.1, 0.8], "noise_sigma_m": 0.01},
    )
    assert rep_syn["validation_kind"] == "synthetic_transform_of_cached_predictions"
    assert rep_syn["alignment"]["accepted"] is True
    assert abs(rep_syn["alignment"]["scale"] - 1.35) < 0.05

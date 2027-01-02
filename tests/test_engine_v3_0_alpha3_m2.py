"""Automatic end-to-end window-to-house bridge tests (Alpha 3 M2)."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from src.artifact_io import atomic_json, file_digest
from src.pose_graph import sim3_error
from src.real_inference_adapter import verify_and_load_inference_cache
from src.synthetic_multiview_fixture import generate_synthetic_multi_window_run
from src.window_house_bridge import reconstruct_house_from_windows
from src.window_planner import build_exact_frame_schedule


def test_9_window_genuine_automatic_reconstruction_no_fixtures(tmp_path: Path):
    run_dir, gt = generate_synthetic_multi_window_run(
        tmp_path / "raw_9w",
        num_frames=96,
        window_size=16,
        overlap=5,
        room_count=4,
        point_noise_m=0.008,
        seed=20270102,
    )
    res = reconstruct_house_from_windows(run_dir, tmp_path / "house_9w", export_glb=True)
    diag = res["diagnostics"]

    assert diag["direct_fixture_poses_used"] is False
    assert diag["alignment_mode"] == "automatic_pose_graph"
    assert diag["input_window_count"] == 9
    assert diag["pose_graph_node_count"] == 9
    assert diag["accepted_edge_count"] >= 8
    assert diag["connected_component_count"] == 1
    assert diag["anchored_component_count"] == 1
    assert diag["automatic_alignment_complete"] is True
    assert diag["all_required_windows_integrated"] is True
    assert diag["house_export_valid"] is True
    assert diag["inferred_room_count"] == 4
    assert res["navigation"]["is_fully_connected"] is True

    # Verify recovered transforms against isolated ground truth!
    max_t_err = 0.0
    max_r_err = 0.0
    max_s_err = 0.0
    for wid, gt_tf in gt["window_local_to_global"].items():
        est_tf = diag["optimized_window_transforms"][wid]
        err = sim3_error(est_tf, gt_tf)
        max_t_err = max(max_t_err, err["translation_err_m"])
        max_r_err = max(max_r_err, err["rotation_err_deg"])
        max_s_err = max(max_s_err, err["scale_ratio_err"])
    assert max_t_err < 0.08, max_t_err
    assert max_r_err < 1.5, max_r_err
    assert max_s_err < 0.03, max_s_err


@pytest.mark.parametrize("n_frames", [52, 60, 64, 68])
def test_conservative_profile_automatic_rehearsal(tmp_path: Path, n_frames: int):
    run_dir, gt = generate_synthetic_multi_window_run(
        tmp_path / f"cons_{n_frames}",
        num_frames=n_frames,
        window_size=12,
        overlap=4,
        room_count=3,
        point_noise_m=0.008,
        seed=100 + n_frames,
    )
    res = reconstruct_house_from_windows(run_dir, tmp_path / f"house_{n_frames}", export_glb=True)
    diag = res["diagnostics"]
    assert diag["direct_fixture_poses_used"] is False
    assert diag["automatic_alignment_complete"] is True
    assert diag["accepted_edge_count"] >= diag["input_window_count"] - 1
    assert diag["house_export_valid"] is True
    assert diag["inferred_room_count"] == 3


def test_missing_final_window_reported_honestly(tmp_path: Path):
    run_dir, _ = generate_synthetic_multi_window_run(
        tmp_path / "miss_last",
        num_frames=60,
        window_size=12,
        overlap=4,
        room_count=3,
        missing_final_window=True,
        seed=77,
    )
    res = reconstruct_house_from_windows(run_dir, tmp_path / "house_miss", export_glb=False)
    diag = res["diagnostics"]
    assert len(diag["missing_windows"]) == 1
    assert diag["all_required_windows_integrated"] is False
    assert diag["automatic_alignment_complete"] is False


def test_real_cached_prediction_subset_through_automatic_bridge(tmp_path: Path):
    cache_p = Path("outputs/external_blind_02/a9b254b5a58e4d77802a33ba665d621a/inference")
    if not cache_p.is_dir():
        pytest.skip("Authorized local cache unavailable in CI")
    info = verify_and_load_inference_cache(cache_p, verify_digests=True)
    vz = np.load(cache_p / "vggt_out.npz", allow_pickle=False)
    wp = vz["world_points"][:, ::16, ::16, :].astype(np.float32)  # lightweight subsample for fast CI/CPU bridge check
    wc = vz["world_conf"][:, ::16, ::16].astype(np.float32)
    ext = vz["extrinsic"].astype(np.float32)
    intr = vz["intrinsic"].astype(np.float32)

    rd = tmp_path / "real_bridge"
    (rd / "windows" / "window_000").mkdir(parents=True)
    (rd / "windows" / "window_001").mkdir(parents=True)
    fids = [f"gf_{i:04d}" for i in range(16)]
    w0_idx, w1_idx = list(range(0, 10)), list(range(6, 16))
    sched = {"windows": [
        {"window_id": "window_000", "window_idx": 0, "start_pos": 0, "end_pos": 9, "frame_ids": [fids[i] for i in w0_idx], "frame_count": 10},
        {"window_id": "window_001", "window_idx": 1, "start_pos": 6, "end_pos": 15, "frame_ids": [fids[i] for i in w1_idx], "frame_count": 10},
    ]}
    # Window 000 stays original; Window 001 gets an independent synthetic Sim(3) local frame!
    s_t = 1.28
    R_t = Rotation.from_euler("y", 24.0, degrees=True).as_matrix()
    t_t = np.array([1.1, -0.15, 0.9])
    wp1 = (wp[w1_idx] @ R_t.T) * s_t + t_t
    ext1 = ext[w1_idx].copy()
    for k in range(len(w1_idx)):
        R_old = ext[w1_idx[k], :3, :3]
        t_old = ext[w1_idx[k], :3, 3]
        c_old = -R_old.T @ t_old
        c_new = s_t * (R_t @ c_old) + t_t
        R_new = R_old @ R_t.T
        ext1[k, :3, :3] = R_new
        ext1[k, :3, 3] = -R_new @ c_new

    p0 = rd / "windows" / "window_000" / "vggt_out.npz"
    p1 = rd / "windows" / "window_001" / "vggt_out.npz"
    np.savez_compressed(p0, world_points=wp[w0_idx], world_conf=wc[w0_idx], extrinsic=ext[w0_idx], intrinsic=intr[w0_idx])
    np.savez_compressed(p1, world_points=wp1.astype(np.float32), world_conf=wc[w1_idx], extrinsic=ext1.astype(np.float32), intrinsic=intr[w1_idx])
    atomic_json(rd / "windows" / "window_000" / "vggt_checkpoint.json", {"status": "complete", "window_id": "window_000", "frame_ids": sched["windows"][0]["frame_ids"], "vggt_sha256": file_digest(p0)})
    atomic_json(rd / "windows" / "window_001" / "vggt_checkpoint.json", {"status": "complete", "window_id": "window_001", "frame_ids": sched["windows"][1]["frame_ids"], "vggt_sha256": file_digest(p1)})
    atomic_json(rd / "global_frames.json", {"frames": [{"global_frame_id": fid, "timestamp_s": float(i)} for i, fid in enumerate(fids)]})
    atomic_json(rd / "window_plan.json", {"schedule": sched})
    atomic_json(rd / "run_manifest.json", {"status": "complete", "source": "real_cached_predictions_with_synthetic_transforms"})

    res = reconstruct_house_from_windows(rd, tmp_path / "real_out", source_type="real_cached_predictions_with_synthetic_transforms", export_glb=True)
    diag = res["diagnostics"]
    assert diag["direct_fixture_poses_used"] is False
    assert diag["automatic_alignment_complete"] is True
    assert diag["accepted_edge_count"] == 1
    assert diag["house_export_valid"] is True
    assert abs(diag["optimized_window_transforms"]["window_001"]["scale"] - (1.0 / s_t)) < 0.02

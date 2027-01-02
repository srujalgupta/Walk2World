"""CPU preflight verification of the production multi-window GPU worker (Alpha 3 M3)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from tools.multi_window_gpu_worker import build_real_gpu_callbacks, run_multi_window_worker

DUMMY_REVS = {"vggt": "a" * 40, "dino": "b" * 40, "sam": "c" * 40}


def _dummy_callbacks(log: list[str]):
    def vggt(win, out_dir: Path):
        log.append(f"vggt:{win['window_id']}")
        n = len(win["frame_ids"])
        wp = np.zeros((n, 6, 6, 3), dtype=np.float32)
        wc = np.ones((n, 6, 6), dtype=np.float32)
        ext = np.repeat(np.eye(3, 4, dtype=np.float32)[None, :, :], n, axis=0)
        intr = np.repeat(np.eye(3, dtype=np.float32)[None, :, :], n, axis=0)
        np.savez_compressed(out_dir / "vggt_out.npz", world_points=wp, world_conf=wc, extrinsic=ext, intrinsic=intr)
        return {"injected": True}

    def dino(fm):
        log.append(f"dino:{fm['global_frame_id']}")
        return [{"category": "wall", "score": 0.9, "box_xyxy": [0, 0, 10, 10]}]

    def sam(fm, dets):
        log.append(f"sam:{fm['global_frame_id']}")
        return {"arrays": np.ones((len(dets), 6, 6), dtype=bool), "original_image_size": [6, 6]}

    return {"vggt": vggt, "dino": dino, "sam": sam}


def test_gpu_worker_safety_gates_refuse_unauthorized_and_mock_prod(tmp_path: Path):
    frames = [{"global_frame_id": f"gf_{i:04d}", "timestamp_s": float(i)} for i in range(14)]
    cbs = _dummy_callbacks([])

    # Missing auth token blocks gpu_t4
    with pytest.raises(PermissionError):
        run_multi_window_worker(tmp_path / "r1", frames, production=True, backend="gpu_t4", revisions=DUMMY_REVS, callbacks=cbs)

    # Production mode strictly forbids mock backend
    with pytest.raises(ValueError, match="strictly forbids"):
        run_multi_window_worker(tmp_path / "r2", frames, production=True, backend="mock", revisions=DUMMY_REVS, callbacks=cbs)

    # Invalid revisions rejected
    with pytest.raises(ValueError, match="40-char SHA"):
        run_multi_window_worker(tmp_path / "r3", frames, production=True, backend="gpu_t4", gpu_auth_token="AUTHORIZED_SINGLE_T4_TEST", revisions={"vggt": "bad"}, callbacks=cbs)

    # Missing model dir fails BEFORE inference
    with pytest.raises(FileNotFoundError, match="Missing required model directory"):
        run_multi_window_worker(
            tmp_path / "r4", frames, production=True, backend="gpu_t4",
            gpu_auth_token="AUTHORIZED_SINGLE_T4_TEST",
            revisions=DUMMY_REVS,
            model_dirs={"vggt": tmp_path / "nope", "dino": tmp_path / "nope2", "sam": tmp_path / "nope3"},
            callbacks=cbs,
        )

    # Missing callback rejected
    with pytest.raises(ValueError, match="Missing required callback"):
        run_multi_window_worker(tmp_path / "r5", frames, production=False, backend="replay", callbacks={"vggt": cbs["vggt"]})

    # Duplicate frame IDs rejected
    with pytest.raises(ValueError, match="duplicate"):
        run_multi_window_worker(tmp_path / "r6", [frames[0], frames[0]], production=False, backend="replay", callbacks=cbs)


def test_real_gpu_callback_wiring_structure_and_injected_execution(tmp_path: Path):
    # Verify real callback builder returns callable hooks wired to gpu_inference (without calling CUDA!)
    real_cbs = build_real_gpu_callbacks(tmp_path, {}, DUMMY_REVS)
    assert set(real_cbs.keys()) == {"vggt", "dino", "sam"}
    assert all(callable(v) for v in real_cbs.values())

    # Full CPU dependency-injected execution through production worker path (conservative W=12, O=4 -> 2 windows on 16 frames)
    log: list[str] = []
    frames = [{"global_frame_id": f"gf_{i:04d}", "timestamp_s": float(i)} for i in range(16)]
    res = run_multi_window_worker(
        tmp_path / "inj_run",
        frames,
        profile="conservative",
        production=False,
        backend="replay",
        revisions=DUMMY_REVS,
        callbacks=_dummy_callbacks(log),
    )
    assert res["status"] == "complete"
    assert res["window_count"] == 2
    assert res["metrics"]["vggt_runs"] == 2
    assert res["metrics"]["dino_runs"] == 16
    assert res["metrics"]["sam_runs"] == 16
    assert res["worker_profile"] == "conservative"

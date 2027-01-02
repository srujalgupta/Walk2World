"""Multi-window inference orchestrator with CPU mock/replay backends (Engine V3.0 Alpha 2).

Canonical artifact hierarchy per run:
    run_manifest.json
    window_plan.json
    global_frames.json
    windows/
        window_000/
            vggt_out.npz
            vggt_checkpoint.json
        window_001/
            ...
    shared_assets/
        detections/  (deduplicated per unique global_frame_id!)
        masks/       (deduplicated per unique global_frame_id!)
    checkpoints/
    diagnostics/

Key guarantees:
- Frame-independent DINO & SAM run ONCE per unique ``global_frame_id`` when input/config match.
- VGGT predictions are strictly isolated PER WINDOW (never cross-reused as another window's context!).
- Real GPU backend (``backend="gpu_t4"``) is HARD-GATED behind explicit authorization token
  so it can never run accidentally during CPU development or CI.
"""
from __future__ import annotations

from contextlib import nullcontext
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
from typing import Any, Callable

import numpy as np

from src.artifact_io import atomic_json, file_digest
from src.mask_artifacts import frame_token, fingerprint, read_masks, write_masks
from src.window_planner import build_exact_frame_schedule, validate_window_coverage

ORCHESTRATOR_VERSION = "w2w_mw_orch_v3_alpha2_1"


def _sha256_obj(obj: Any) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()


def _write_atomic_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".mw_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, indent=2, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _check_disk_free_mb(target_dir: Path, required_mb: float) -> dict[str, Any]:
    usage = shutil.disk_usage(target_dir if target_dir.exists() else target_dir.parent)
    free_mb = round(usage.free / (1024.0 * 1024.0), 1)
    return {"free_mb": free_mb, "required_mb": required_mb, "ok": free_mb >= required_mb}


class SimulatedGpuOomError(RuntimeError):
    """Raised during CPU orchestration failure tests to simulate CUDA OOM."""


class InsufficientStorageError(RuntimeError):
    """Raised when disk free space falls below the configured safety threshold."""


class MultiWindowOrchestrator:
    """CPU-testable multi-window inference orchestrator with strict GPU authorization gate."""

    def __init__(
        self,
        run_dir: str | Path,
        *,
        backend: str = "mock",
        gpu_auth_token: str | None = None,
        min_free_disk_mb: float = 256.0,
        config: dict[str, Any] | None = None,
    ) -> None:
        if backend not in {"mock", "replay", "gpu_t4"}:
            raise ValueError(f"Unsupported backend: {backend!r}")
        if backend == "gpu_t4":
            if not gpu_auth_token or not str(gpu_auth_token).startswith("AUTHORIZED_SINGLE_T4_"):
                raise PermissionError(
                    "GPU backend 'gpu_t4' is strictly blocked without an explicit single-session "
                    "authorization token (AUTHORIZED_SINGLE_T4_*)."
                )
        self.run_dir = Path(run_dir)
        self.backend = backend
        self.gpu_auth_token = gpu_auth_token
        self.min_free_disk_mb = float(min_free_disk_mb)
        self.config = dict(config or {})
        self.config_fp = _sha256_obj({"version": ORCHESTRATOR_VERSION, "backend": backend, "config": self.config})[:16]

        for sub in ("windows", "shared_assets/detections", "shared_assets/masks", "checkpoints", "diagnostics"):
            (self.run_dir / sub).mkdir(parents=True, exist_ok=True)

    def _run_mock_vggt_window(self, win: dict[str, Any], out_dir: Path) -> dict[str, Any]:
        """Deterministic CPU mock VGGT prediction (marked simulated in manifest)."""
        fids = win["frame_ids"]
        n = len(fids)
        wp = np.zeros((n, 16, 16, 3), dtype=np.float32)
        wc = np.ones((n, 16, 16), dtype=np.float32) * 2.5
        ext = np.repeat(np.eye(3, 4, dtype=np.float32)[None, :, :], n, axis=0)
        for i in range(n):
            ext[i, 0, 3] = -(float(win["start_pos"] + i) * 0.15)
            wp[i, :, :, 0] = float(win["start_pos"] + i) * 0.15
        intr = np.repeat(np.array([[500, 0, 259], [0, 500, 259], [0, 0, 1]], dtype=np.float32)[None, :, :], n, axis=0)
        np.savez_compressed(out_dir / "vggt_out.npz", world_points=wp, world_conf=wc, extrinsic=ext, intrinsic=intr, preprocess_mode=np.array("pad"))
        return {"simulated": True, "frame_count": n}

    def execute(
        self,
        global_frames: list[dict[str, Any]],
        *,
        window_size: int = 16,
        overlap: int = 5,
        min_overlap: int = 3,
        inject_oom_window: str | None = None,
        inject_missing_mask_frame: str | None = None,
        inject_bad_checksum_window: str | None = None,
        simulated_free_disk_mb: float | None = None,
        vggt_callback: Callable[[dict[str, Any], Path], dict[str, Any]] | None = None,
        dino_callback: Callable[[dict[str, Any]], list[dict[str, Any]]] | None = None,
        sam_callback: Callable[[dict[str, Any], list[dict[str, Any]]], dict[str, Any]] | None = None,
        stage_context=None,
    ) -> dict[str, Any]:
        """Execute (or resume) the canonical multi-window orchestration flow."""
        t0 = time.perf_counter()
        if not global_frames:
            raise ValueError("global_frames cannot be empty")
        frame_ids = [str(f["global_frame_id"]) for f in global_frames]
        if len(frame_ids) != len(set(frame_ids)):
            raise ValueError("Duplicate global frame identities")
        if self.backend == "gpu_t4" and not all(callable(c) for c in (vggt_callback, dino_callback, sam_callback)):
            raise ValueError("Authorized GPU execution requires all explicit production callbacks")
        frame_by_id = {str(f["global_frame_id"]): f for f in global_frames}
        frame_keys = {fid: fingerprint({"cfg": self.config_fp, "frame": f,
                      "source_sha256": file_digest(f["path"]) if f.get("path") else None})
                      for fid, f in frame_by_id.items()}
        scope = stage_context or (lambda stage: nullcontext())

        # Check storage safeguard BEFORE writing anything heavy
        disk = (
            {"free_mb": float(simulated_free_disk_mb), "required_mb": self.min_free_disk_mb, "ok": float(simulated_free_disk_mb) >= self.min_free_disk_mb}
            if simulated_free_disk_mb is not None
            else _check_disk_free_mb(self.run_dir, self.min_free_disk_mb)
        )
        if not disk["ok"]:
            _write_atomic_json(self.run_dir / "diagnostics" / "storage_abort.json", disk)
            raise InsufficientStorageError(f"Free disk {disk['free_mb']} MB < required {disk['required_mb']} MB")

        # Save / verify global frames & config-change invalidation
        run_manifest_p = self.run_dir / "run_manifest.json"
        if run_manifest_p.is_file():
            prev = json.loads(run_manifest_p.read_text(encoding="utf-8"))
            if prev.get("config_fingerprint") != self.config_fp:
                raise ValueError(
                    f"Configuration changed ({prev.get('config_fingerprint')} -> {self.config_fp}); "
                    "use a fresh run directory instead of silently mixing incompatible caches."
                )

        schedule = build_exact_frame_schedule(frame_ids, window_size=window_size, overlap=overlap, min_overlap=min_overlap)
        cov_val = validate_window_coverage(frame_ids, schedule, min_overlap=min_overlap)
        if not cov_val["valid"]:
            raise ValueError(f"Invalid window schedule coverage: {cov_val}")

        _write_atomic_json(self.run_dir / "global_frames.json", {"schema_version": ORCHESTRATOR_VERSION, "frames": global_frames})
        _write_atomic_json(self.run_dir / "window_plan.json", {"schema_version": ORCHESTRATOR_VERSION, "schedule": schedule, "coverage_validation": cov_val})

        metrics = {
            "vggt_runs": 0,
            "vggt_cache_hits": 0,
            "dino_runs": 0,
            "dino_cache_hits": 0,
            "sam_runs": 0,
            "sam_cache_hits": 0,
            "failed_windows": [],
            "missing_masks": [],
        }

        _write_atomic_json(run_manifest_p, {"status": "running", "config_fingerprint": self.config_fp})

        # Stage A: Window-specific VGGT (strictly isolated per window!)
        with scope("vggt"):
            for win in schedule["windows"]:
                wid = win["window_id"]
                wdir = self.run_dir / "windows" / wid
                wdir.mkdir(parents=True, exist_ok=True)
                ckpt_p = wdir / "vggt_checkpoint.json"
                npz_p = wdir / "vggt_out.npz"
                win_key = _sha256_obj({"cfg": self.config_fp, "window": win, "inputs": [frame_keys[f] for f in win["frame_ids"]]})[:16]

                if ckpt_p.is_file() and npz_p.is_file():
                    try:
                        ck = json.loads(ckpt_p.read_text(encoding="utf-8"))
                        actual_sha = file_digest(npz_p)
                        if inject_bad_checksum_window == wid:
                            actual_sha = "0" * 64
                        if ck.get("status") == "complete" and ck.get("window_key") == win_key and ck.get("vggt_sha256") == actual_sha:
                            metrics["vggt_cache_hits"] += 1
                            continue
                        if ck.get("vggt_sha256") != actual_sha:
                            metrics["failed_windows"].append({"window_id": wid, "reason": "checksum_mismatch"})
                            raise ValueError(f"Checksum mismatch for cached window {wid}")
                    except ValueError as exc:
                        if "Checksum mismatch" in str(exc):
                            raise
                        # Corrupt checkpoint JSON -> rebuild cleanly

                if inject_oom_window == wid:
                    _write_atomic_json(ckpt_p, {"status": "failed", "reason": "simulated_cuda_oom", "window_key": win_key})
                    metrics["failed_windows"].append({"window_id": wid, "reason": "simulated_cuda_oom"})
                    raise SimulatedGpuOomError(f"Simulated CUDA OOM on {wid} (partial checkpoint preserved)")

                details = vggt_callback(win, wdir) if vggt_callback else self._run_mock_vggt_window(win, wdir)
                if not npz_p.is_file():
                    raise FileNotFoundError(f"VGGT callback did not write {npz_p}")
                _write_atomic_json(ckpt_p, {
                    "status": "complete",
                    "window_id": wid,
                    "window_key": win_key,
                    "frame_ids": win["frame_ids"],
                    "vggt_sha256": file_digest(npz_p),
                    "details": details,
                    "completed_utc": datetime.now(timezone.utc).isoformat(),
                })
                metrics["vggt_runs"] += 1

        # Stage B: detect all unique frames, then release DINO before starting SAM.
        detections = {}
        with scope("dino"):
            for fid in frame_ids:
                fmeta = frame_by_id[fid]
                det_p = self.run_dir / "shared_assets" / "detections" / f"{frame_token(fid)}.json"
                fkey = frame_keys[fid]
                dets_data = None
                if det_p.is_file():
                    try:
                        rec = json.loads(det_p.read_text(encoding="utf-8"))
                        if (rec.get("frame_key") == fkey and rec.get("global_frame_id") == fid
                                and rec.get("detections_sha256") == fingerprint(rec["detections"])):
                            dets_data = rec["detections"]
                            metrics["dino_cache_hits"] += 1
                    except (ValueError, KeyError, OSError):
                        pass  # Invalid entries are regenerated; never accepted as cache hits.
                if dets_data is None:
                    dets_data = dino_callback(fmeta) if dino_callback else [{"category": "wall", "score": 0.8, "box_xyxy": [0, 0, 8, 8]}]
                    _write_atomic_json(det_p, {"global_frame_id": fid, "frame_key": fkey,
                                             "detections": dets_data, "detections_sha256": fingerprint(dets_data)})
                    metrics["dino_runs"] += 1
                detections[fid] = dets_data

        # Stage C: verify actual numerical masks on every cache hit.
        with scope("sam"):
            for fid in frame_ids:
                dets_data = detections[fid]
                fmeta = frame_by_id[fid]
                mask_p = self.run_dir / "shared_assets" / "masks" / f"{frame_token(fid)}.json"
                mkey = fingerprint({"input": frame_keys[fid], "detections": dets_data})
                if inject_missing_mask_frame == fid:
                    metrics["missing_masks"].append(fid)
                    continue
                try:
                    read_masks(mask_p, detections=dets_data, expected_fingerprint=mkey, expected_frame_id=fid)
                    metrics["sam_cache_hits"] += 1
                    continue
                except (OSError, ValueError, KeyError, EOFError):
                    pass
                fm = {**fmeta, "mask_destination": str(mask_p), "mask_input_fingerprint": mkey}
                mdata = sam_callback(fm, dets_data) if sam_callback else {
                    "arrays": np.ones((len(dets_data), 8, 8), dtype=bool),
                    "original_image_size": [8, 8], "algorithm_version": "numerical_cpu_mock"}
                if not isinstance(mdata, dict) or "arrays" not in mdata:
                    raise ValueError("SAM callback did not return numerical mask arrays")
                write_masks(mask_p, mdata["arrays"], global_frame_id=fid, detections=dets_data,
                            original_image_size=mdata["original_image_size"], input_fingerprint=mkey,
                            preprocessing=mdata.get("preprocessing"),
                            algorithm_version=mdata.get("algorithm_version", "injected_cpu"))
                metrics["sam_runs"] += 1

        status = "incomplete_missing_masks" if metrics["missing_masks"] else "complete"
        manifest = {
            "schema_version": ORCHESTRATOR_VERSION,
            "backend": self.backend,
            "config_fingerprint": self.config_fp,
            "status": status,
            "unique_frames": len(frame_ids),
            "window_count": len(schedule["windows"]),
            "repeated_contextual_frames": schedule["repeated_frames"],
            "metrics": metrics,
            "disk_check": disk,
            "elapsed_s": round(time.perf_counter() - t0, 4),
            "updated_utc": datetime.now(timezone.utc).isoformat(),
            "simulated_gpu": (self.backend != "gpu_t4"),
        }
        _write_atomic_json(run_manifest_p, manifest)
        _write_atomic_json(self.run_dir / "diagnostics" / "orchestration_metrics.json", manifest)
        return manifest

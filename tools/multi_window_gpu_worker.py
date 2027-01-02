"""Production multi-window Colab GPU worker entry point (Engine V3.0 Alpha 3).

Wires REAL ``src/gpu_inference.py`` (``geometry``, ``detect``, ``segment``) callbacks
into ``src/multi_window_orchestrator.py::MultiWindowOrchestrator``.

STRICT SAFETY GATES:
- Production mode (``production=True``) REFUSES ``backend="mock"`` or ``"replay"``!
- ``backend="gpu_t4"`` REFUSES execution without an explicit single-session token
  (``AUTHORIZED_SINGLE_T4_*``).
- Verifies all required model directories/files & free VRAM BEFORE running inference.
- Unloads GPU models sequentially (VGGT -> DINO -> SAM) with ``gc.collect()`` +
  ``torch.cuda.empty_cache()``.
- Supports CPU-side dependency injection (``model_runners``) for full preflight
  verification without allocating GPU compute or accessing locked recordings.
"""
from __future__ import annotations

from contextlib import contextmanager
import argparse
import gc
import json
from pathlib import Path
import re
from typing import Any, Callable

from src.artifact_io import atomic_json, file_digest
from src.multi_window_orchestrator import MultiWindowOrchestrator


DEFAULT_PROFILE_CONFIGS = {
    "conservative": {"window_size": 12, "overlap": 4, "min_overlap": 3, "min_free_vram_gib": 8.5},
    "balanced": {"window_size": 16, "overlap": 5, "min_overlap": 3, "min_free_vram_gib": 10.5},
    "high_detail": {"window_size": 16, "overlap": 6, "min_overlap": 3, "min_free_vram_gib": 10.5},
}


def build_real_gpu_callbacks(
    weights_dir: Path,
    frame_paths_by_id: dict[str, Path],
    revisions: dict[str, str],
    *,
    allow_downloads: bool = False,
    preprocess_mode: str = "pad",
    local_models: dict[str, str | Path] | None = None,
    min_free_vram_gib: float = 8.5,
    gpu_module=None,
    vram_check=None,
    cleanup=None,
) -> dict[str, Callable[..., Any]]:
    """Build production callback bundle delegating strictly to ``src/gpu_inference.py``.

    Model libraries (``torch``, ``vggt``, ``transformers``, ``sam2``) are imported
    lazily ONLY when callbacks actually execute on an authorized T4 runtime.
    """
    lm = dict(local_models or {})

    def _free_gpu() -> None:
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except ImportError:
            pass

    def _check_vram(stage: str) -> None:
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError(f"CUDA unavailable at stage {stage}")
        free_b, total_b = torch.cuda.mem_get_info()
        free_gib = free_b / (1024.0 ** 3)
        name = torch.cuda.get_device_name(0)
        if not re.search(r"\bT4\b", name):
            raise RuntimeError(f"Unexpected GPU device {name!r}; expected Tesla T4")
        if free_gib < min_free_vram_gib:
            raise RuntimeError(f"Insufficient free VRAM before {stage}: {free_gib:.2f} GiB < {min_free_vram_gib:.2f} GiB")

    sessions = {stage: {} for stage in ("vggt", "dino", "sam")}

    @contextmanager
    def stage_scope(stage):
        try:
            yield
        finally:
            # Drop owning references BEFORE allocator cleanup, including on exceptions.
            sessions[stage].clear()
            (cleanup or _free_gpu)()

    def module(stage):
        if not sessions[stage]:
            (vram_check or _check_vram)(stage)
        if gpu_module is not None:
            return gpu_module
        from src import gpu_inference
        return gpu_inference

    def vggt_cb(win: dict[str, Any], out_dir: Path) -> dict[str, Any]:
        gpu = module("vggt")
        return gpu.geometry(
            out_dir, [frame_paths_by_id[fid] for fid in win["frame_ids"]],
            weights_dir, revisions["vggt"], allow_downloads=allow_downloads,
            preprocess_mode=preprocess_mode, local_model=lm.get("vggt"), session=sessions["vggt"],
        )

    def dino_cb(frame_meta: dict[str, Any]) -> list[dict[str, Any]]:
        import tempfile
        gpu = module("dino")
        fid = str(frame_meta["global_frame_id"])
        with tempfile.TemporaryDirectory(prefix="w2w_dino_") as td:
            gpu.detect(Path(td), [frame_paths_by_id[fid]], revisions["dino"],
                       allow_downloads=allow_downloads, local_model=lm.get("dino"), session=sessions["dino"])
            dets = json.loads((Path(td) / "detections.json").read_text(encoding="utf-8"))
        return list(dets[frame_paths_by_id[fid].name])

    def sam_cb(frame_meta: dict[str, Any], dets: list[dict[str, Any]]) -> dict[str, Any]:
        import tempfile
        from PIL import Image
        from src.mask_artifacts import read_legacy_masks, write_masks
        gpu = module("sam")
        fid = str(frame_meta["global_frame_id"])
        fpath = frame_paths_by_id[fid]
        with Image.open(fpath) as img:
            size = list(img.size)
        with tempfile.TemporaryDirectory(prefix="w2w_sam_") as td:
            td_p = Path(td)
            atomic_json(td_p / "detections.json", {fpath.name: dets})
            gpu.segment(td_p, [fpath], td_p / "detections.json", revisions["sam"],
                        allow_downloads=allow_downloads, local_model=lm.get("sam"), session=sessions["sam"])
            arrays = read_legacy_masks(td_p / "masks.npz", fpath.stem, dets, size)
            if frame_meta.get("mask_destination"):
                write_masks(frame_meta["mask_destination"], arrays, global_frame_id=fid,
                            detections=dets, original_image_size=size,
                            input_fingerprint=frame_meta["mask_input_fingerprint"],
                            algorithm_version="sam2.1:" + revisions["sam"])
        return {"arrays": arrays, "original_image_size": size, "algorithm_version": "sam2.1:" + revisions["sam"]}

    class Callbacks(dict):
        stage_context = staticmethod(stage_scope)

    return Callbacks(vggt=vggt_cb, dino=dino_cb, sam=sam_cb)


def run_multi_window_worker(
    run_dir: str | Path,
    global_frames: list[dict[str, Any]],
    *,
    profile: str = "conservative",
    backend: str = "gpu_t4",
    production: bool = True,
    gpu_auth_token: str | None = None,
    weights_dir: str | Path | None = None,
    revisions: dict[str, str] | None = None,
    model_dirs: dict[str, str | Path] | None = None,
    callbacks: dict[str, Callable[..., Any]] | None = None,
    allow_downloads: bool = False,
    min_free_disk_mb: float = 512.0,
) -> dict[str, Any]:
    """Executable production worker entry point with strict preflight & safety enforcement."""
    if profile not in DEFAULT_PROFILE_CONFIGS:
        raise ValueError(f"Unknown profile {profile!r}; expected one of {sorted(DEFAULT_PROFILE_CONFIGS)}")
    pcfg = DEFAULT_PROFILE_CONFIGS[profile]

    if production and backend != "gpu_t4":
        raise ValueError(f"Production mode strictly forbids non-GPU backend {backend!r} (no silent mock fallback).")
    if backend == "gpu_t4" and (not gpu_auth_token or not str(gpu_auth_token).startswith("AUTHORIZED_SINGLE_T4_")):
        raise PermissionError("GPU execution blocked: missing explicit AUTHORIZED_SINGLE_T4_* authorization token.")

    if not global_frames:
        raise ValueError("global_frames cannot be empty")
    fids = [str(f.get("global_frame_id", "")) for f in global_frames]
    if any(not x for x in fids) or len(fids) != len(set(fids)):
        raise ValueError("Invalid or duplicate global_frame_id entries")

    # Verify required model directories BEFORE expensive work when model_dirs supplied
    if production:
        if not revisions or not all(re.fullmatch(r"[0-9a-f]{40}", str(revisions.get(k, ""))) for k in ("vggt", "dino", "sam")):
            raise ValueError("Production mode requires pinned 40-char SHA revisions for vggt, dino, and sam.")
        if model_dirs is not None:
            for k in ("vggt", "dino", "sam"):
                mp = Path(model_dirs.get(k, ""))
                if not mp.is_dir():
                    raise FileNotFoundError(f"Missing required model directory for {k!r}: {mp}")
        if callbacks is None:
            if weights_dir is None:
                raise ValueError("Production mode requires weights_dir or explicit injected callbacks.")
            frame_paths = {str(f["global_frame_id"]): Path(f["path"]) for f in global_frames if f.get("path")}
            callbacks = build_real_gpu_callbacks(
                Path(weights_dir),
                frame_paths,
                revisions,
                allow_downloads=allow_downloads,
                local_models=model_dirs,
                min_free_vram_gib=pcfg["min_free_vram_gib"],
            )
    else:
        if callbacks is None:
            raise ValueError("Explicit callbacks must be provided (never silently fall back to hidden mocks).")

    for req_cb in ("vggt", "dino", "sam"):
        if not callable(callbacks.get(req_cb)):
            raise ValueError(f"Missing required callback: {req_cb!r}")

    orch = MultiWindowOrchestrator(
        run_dir,
        backend=("replay" if (not production and backend == "gpu_t4") else backend),
        gpu_auth_token=(gpu_auth_token if (production or backend == "gpu_t4") else None),
        min_free_disk_mb=min_free_disk_mb,
        config={"profile": profile, **pcfg, "revisions": revisions or {}, "production": production},
    )
    manifest = orch.execute(
        global_frames,
        window_size=pcfg["window_size"],
        overlap=pcfg["overlap"],
        min_overlap=pcfg["min_overlap"],
        vggt_callback=callbacks["vggt"],
        dino_callback=callbacks["dino"],
        sam_callback=callbacks["sam"],
        stage_context=getattr(callbacks, "stage_context", None),
    )
    manifest["worker_profile"] = profile
    manifest["production_mode"] = production
    manifest["runtime_release_reminder"] = "Terminate Colab T4 runtime and verify active_assignments == 0 immediately."
    atomic_json(Path(run_dir) / "diagnostics" / "worker_summary.json", manifest)
    return manifest


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-dir", type=Path, required=True)
    p.add_argument("--frames-json", type=Path, required=True)
    p.add_argument("--profile", choices=sorted(DEFAULT_PROFILE_CONFIGS), default="conservative")
    p.add_argument("--weights-dir", type=Path)
    p.add_argument("--revisions-json", type=Path)
    p.add_argument("--auth-token", type=str, default=None)
    p.add_argument("--production", action="store_true")
    args = p.parse_args()

    frames = json.loads(args.frames_json.read_text(encoding="utf-8"))
    if isinstance(frames, dict):
        frames = frames.get("frames", [])
    revs = json.loads(args.revisions_json.read_text(encoding="utf-8")) if args.revisions_json else None
    rep = run_multi_window_worker(
        args.run_dir,
        frames,
        profile=args.profile,
        backend="gpu_t4" if args.production else "mock",
        production=args.production,
        gpu_auth_token=args.auth_token,
        weights_dir=args.weights_dir,
        revisions=revs,
    )
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()

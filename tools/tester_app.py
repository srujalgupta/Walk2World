"""Portable single-screen web tester for Walk2World.

Works identically across:
- Hugging Face Spaces + ZeroGPU (free 24/7 permanent link, auto-wakes GPU)
- Google Colab / Kaggle (optional --share link, reads existing Drive weights)
- Local CPU workstation (video preflight + keyframes + inspect saved runs)

Keeps ``scene_manifest.json`` and the core ``src/`` pipeline untouched.
Never downloads weights unless ``W2W_ALLOW_DOWNLOADS=1`` is explicitly set.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import html
import inspect
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import uuid
import zipfile

from src.artifact_io import atomic_json, file_digest
from src.capture_assistant import assess_capture_quality
from src.preflight_check import VIDEO_EXTENSIONS, check_video_quality, extract_sharp_keyframes
from src.processing_profiles import PROCESSING_PROFILES, get_processing_profile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUNS_DIR = ROOT / "outputs" / "tester_runs"
FRAME_PRESETS = ("light", "fixed_16", "balanced", "detail")
QUALITY_PROFILES = tuple(PROCESSING_PROFILES.keys())
STYLE_PRESETS = ("low_poly", "ps1_retro", "horror")
PREPROCESS_MODES = ("pad", "crop")
BUG_CATEGORIES = (
    "Missing door or window",
    "Wrong room size or scale",
    "Floating or overlapping furniture",
    "Bad textures or lighting",
    "Crash or error",
    "Other",
)
MAX_BUG_NOTE_CHARS = 4000
_GPU_LOCK = threading.Lock()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class TesterConfig:
    runs_dir: Path = DEFAULT_RUNS_DIR
    weights_dir: Path | None = None
    hf_cache_dir: Path = field(default_factory=lambda: Path.home() / ".cache" / "walk2world" / "hf")
    vggt_repo_dir: Path | None = None
    max_video_mb: int = 200
    max_duration_s: float = 120.0
    keep_runs: int = 10
    allow_downloads: bool = False
    passcode: str = ""
    zerogpu_duration: int = 180
    default_preset: str = "fixed_16"

    @classmethod
    def from_env(cls) -> TesterConfig:
        backend = detect_backend()
        runs_raw = os.environ.get("W2W_TESTER_RUNS_DIR")
        weights_raw = os.environ.get("W2W_WEIGHTS_DIR")
        hf_raw = os.environ.get("W2W_HF_CACHE_DIR")
        vggt_raw = os.environ.get("W2W_VGGT_DIR")
        default_preset = os.environ.get("W2W_FRAME_PRESET") or ("light" if backend == "zerogpu" else "fixed_16")
        if default_preset not in FRAME_PRESETS:
            default_preset = "fixed_16"
        return cls(
            runs_dir=Path(runs_raw).expanduser().resolve() if runs_raw else DEFAULT_RUNS_DIR,
            weights_dir=Path(weights_raw).expanduser().resolve() if weights_raw else None,
            hf_cache_dir=Path(hf_raw).expanduser().resolve() if hf_raw else Path.home() / ".cache" / "walk2world" / "hf",
            vggt_repo_dir=Path(vggt_raw).expanduser().resolve() if vggt_raw else None,
            max_video_mb=max(10, int(os.environ.get("W2W_MAX_VIDEO_MB", "200"))),
            max_duration_s=max(10.0, float(os.environ.get("W2W_MAX_DURATION_S", "120"))),
            keep_runs=max(1, int(os.environ.get("W2W_KEEP_RUNS", "10"))),
            allow_downloads=_truthy(os.environ.get("W2W_ALLOW_DOWNLOADS")),
            passcode=os.environ.get("W2W_TESTER_PASSCODE", ""),
            zerogpu_duration=max(30, int(os.environ.get("W2W_ZEROGPU_DURATION", "180"))),
            default_preset=default_preset,
        )


def detect_backend() -> str:
    """Return 'zerogpu', 'cuda', or 'cpu' without allocating GPU memory."""
    if os.environ.get("SPACE_ID"):
        try:
            import spaces  # noqa: F401
            return "zerogpu"
        except ImportError:
            pass
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda"
    except ImportError:
        pass
    return "cpu"


def sanitize_room_id(name: str) -> str:
    stem = Path(name).stem
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_-")
    if not cleaned:
        cleaned = "room"
    return cleaned[:48]


def validate_upload(video_path: str | Path | None, *, max_video_mb: int = 200) -> tuple[Path, str]:
    """Validate an uploaded video path and return (resolved_path, safe_room_id)."""
    if not video_path:
        raise ValueError("Please upload a room walkthrough video first.")
    path = Path(video_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Uploaded video file not found: {path.name}")
    if path.suffix.lower() not in VIDEO_EXTENSIONS:
        allowed = ", ".join(sorted(VIDEO_EXTENSIONS))
        raise ValueError(f"Unsupported video format '{path.suffix}'. Allowed: {allowed}")
    size_bytes = path.stat().st_size
    if size_bytes == 0:
        raise ValueError("Uploaded video file is empty.")
    limit_bytes = int(max_video_mb) * 1024 * 1024
    if size_bytes > limit_bytes:
        actual_mb = size_bytes / (1024 * 1024)
        raise ValueError(f"Video is too large ({actual_mb:.1f} MB). Limit is {max_video_mb} MB.")
    return path, sanitize_room_id(path.name)


def check_passcode(entered: str | None, expected: str) -> None:
    if expected and (entered or "").strip() != expected.strip():
        raise PermissionError("Wrong or missing tester passcode.")


def _keyframe_kwargs(preset: str) -> dict:
    if preset == "fixed_16":
        return {"num_keyframes": 16, "preset": None}
    return {"preset": preset}


def run_preflight_stage(
    video_path: Path,
    run_dir: Path,
    *,
    preset: str = "fixed_16",
    max_duration_s: float = 120.0,
) -> tuple[dict, list[Path]]:
    """Run video quality checks and extract keyframes into run_dir/inference/keyframes."""
    if preset not in FRAME_PRESETS:
        raise ValueError(f"Unknown frame preset: {preset}")
    report = check_video_quality(video_path, max_duration_s=max_duration_s)
    keyframes_dir = run_dir / "inference" / "keyframes"
    frames: list[Path] = []
    if report.get("passed"):
        frames = extract_sharp_keyframes(video_path, keyframes_dir, **_keyframe_kwargs(preset))
        if len(frames) < 3:
            report["passed"] = False
            report.setdefault("errors", []).append(
                f"Only {len(frames)} distinct keyframes could be extracted (need at least 3)."
            )
    try:
        capture_report = assess_capture_quality(video_path, sample_count=16)
        atomic_json(run_dir / "capture_quality_report.json", capture_report)
        report["capture_assistant"] = {
            "state": capture_report.get("state"),
            "problematic_timestamps_s": capture_report.get("problematic_timestamps_s", []),
            "recommendations": capture_report.get("recommendations", []),
            "warnings": capture_report.get("warnings", []),
        }
    except Exception as exc:
        report["capture_assistant"] = {"state": "unavailable", "error": f"{type(exc).__name__}: {exc}"}
    atomic_json(run_dir / "preflight_report.json", report)
    return report, frames


def _ensure_vggt_repo(cfg: TesterConfig) -> Path:
    """Return a local VGGT checkout directory, optionally cloning when downloads are enabled."""
    if cfg.vggt_repo_dir and (cfg.vggt_repo_dir / "vggt").is_dir():
        return cfg.vggt_repo_dir
    cache_repo = cfg.hf_cache_dir / "vggt_repo"
    if (cache_repo / "vggt").is_dir():
        return cache_repo
    if not cfg.allow_downloads:
        raise FileNotFoundError(
            "VGGT source checkout not found. Set W2W_VGGT_DIR or enable W2W_ALLOW_DOWNLOADS=1."
        )
    cache_repo.parent.mkdir(parents=True, exist_ok=True)
    if cache_repo.exists():
        shutil.rmtree(cache_repo)
    subprocess.run(
        ["git", "clone", "--depth=1", "https://github.com/facebookresearch/vggt.git", str(cache_repo)],
        check=True,
    )
    return cache_repo


def _resolve_model_dir(cfg: TesterConfig, key: str, repo_id: str, revision: str) -> str:
    """Resolve model weights from read-only Drive cache or Hugging Face cache."""
    from src import model_cache

    local_dest = cfg.hf_cache_dir / f"verified_{key}"
    if cfg.weights_dir and cfg.weights_dir.is_dir():
        found = model_cache.cached_files(cfg.weights_dir, key, repo_id, revision, local_dest)
        if found:
            return found
        snapshot_root = cfg.weights_dir / ("vggt_snapshots" if key == "vggt" else "hf_cache")
        if snapshot_root.is_dir():
            from huggingface_hub import snapshot_download
            return snapshot_download(
                repo_id=repo_id,
                revision=revision,
                cache_dir=str(snapshot_root),
                local_files_only=True,
            )
    from huggingface_hub import snapshot_download
    token = os.environ.get("HF_TOKEN") or None
    return snapshot_download(
        repo_id=repo_id,
        revision=revision,
        cache_dir=str(cfg.hf_cache_dir / "hub"),
        local_files_only=not cfg.allow_downloads,
        token=token if cfg.allow_downloads else None,
        allow_patterns=["*.json", "*.txt", "*.model", "*.safetensors", "*.jinja"],
    )


def _run_gpu_inference_impl(
    video_path: Path,
    run_dir: Path,
    frames: list[Path],
    cfg: TesterConfig,
    *,
    preset: str,
    preprocess: str,
    log_fn,
) -> Path:
    """Execute VGGT, Grounding DINO, and SAM 2.1 stages and write inference_manifest.json."""
    import importlib.metadata
    import torch
    from src import gpu_inference as gpu
    from src import model_cache
    from src.inference_cache import run_stage

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is not available in this environment.")

    source = run_dir / "inference"
    source.mkdir(parents=True, exist_ok=True)
    revisions = dict(model_cache.REVISIONS)

    vggt_repo = _ensure_vggt_repo(cfg)
    vggt_commit = subprocess.run(
        ["git", "-C", str(vggt_repo), "rev-parse", "HEAD"],
        capture_output=True, text=True, check=False,
    ).stdout.strip() or ("0" * 40)
    revisions["vggt_code"] = vggt_commit
    if str(vggt_repo) not in sys.path:
        sys.path.insert(0, str(vggt_repo))

    model_dirs: dict[str, str] = {}
    for key in ("vggt", "dino", "sam"):
        log_fn(f"Preparing {key.upper()} model weights...")
        model_dirs[key] = _resolve_model_dir(cfg, key, gpu.MODELS[key], revisions[key])

    versions = {}
    for pkg in ("numpy", "torch", "transformers", "huggingface_hub", "trimesh", "shapely", "Pillow"):
        try:
            versions[pkg] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            versions[pkg] = None

    job = {
        "batch": run_dir.name,
        "source": "tester_app",
        "revision": "tester",
        "base_commit": "tester",
        "video_sha256": file_digest(video_path),
        "preset": None if preset == "fixed_16" else preset,
        "preprocess": preprocess,
        "revisions": revisions,
        "versions": versions,
        "python": sys.version,
        "cuda": torch.version.cuda,
        "gpu": torch.cuda.get_device_name(0),
        "vram_bytes": torch.cuda.get_device_properties(0).total_memory,
        "triposr": False,
        "drive_id_verified": False,
    }
    atomic_json(source / "job.json", job)
    atomic_json(source / "revisions.json", revisions)
    free_bytes = torch.cuda.mem_get_info()[0]
    hardware = {"free_bytes_at_start": free_bytes, "total_bytes": job["vram_bytes"], "device": job["gpu"]}
    atomic_json(source / "device.json", hardware)
    log_fn(f"GPU ready: {job['gpu']} ({free_bytes / 1e9:.1f} GB free / {job['vram_bytes'] / 1e9:.1f} GB total)")

    selection_artifacts = {
        f"keyframes/{p.name}": file_digest(p)
        for p in sorted((source / "keyframes").glob("*"))
        if p.is_file()
    }
    stages: dict[str, dict] = {
        "selection": {
            "status": "complete",
            "artifacts": selection_artifacts,
            "details": {"frame_count": len(frames)},
        }
    }
    inputs = {"job": job, "frames": selection_artifacts}

    log_fn(f"Running VGGT 3D geometry on {len(frames)} frames ({preprocess})...")
    stages["vggt"] = run_stage(
        source, "vggt", inputs,
        lambda dest: gpu.geometry(
            dest, frames, cfg.hf_cache_dir, revisions["vggt"],
            allow_downloads=False, preprocess_mode=preprocess, local_model=model_dirs["vggt"],
        ),
        torch.cuda,
    )
    log_fn(f"VGGT complete in {stages['vggt']['seconds']:.1f}s (peak reserved {stages['vggt'].get('peak_cuda_reserved_bytes', 0) / 1e9:.2f} GB)")

    log_fn("Running Grounding DINO object detection...")
    stages["dino"] = run_stage(
        source, "dino", inputs,
        lambda dest: gpu.detect(
            dest, frames, revisions["dino"],
            allow_downloads=False, local_model=model_dirs["dino"],
        ),
        torch.cuda,
    )
    log_fn(f"DINO complete in {stages['dino']['seconds']:.1f}s ({stages['dino']['details'].get('selected', 0)} detections)")

    log_fn("Running SAM 2.1 segmentation masks...")
    stages["sam"] = run_stage(
        source, "sam", {**inputs, "boxes": stages["dino"]["artifacts"]},
        lambda dest: gpu.segment(
            dest, frames, source / "detections.json", revisions["sam"],
            allow_downloads=False, local_model=model_dirs["sam"],
        ),
        torch.cuda,
    )
    log_fn(f"SAM complete in {stages['sam']['seconds']:.1f}s")

    models = {k: {"id": name, "revision": revisions[k]} for k, name in gpu.MODELS.items()}
    models["vggt"]["weights"] = stages["vggt"]["details"]["weights"]
    artifacts = {
        rel: digest
        for stage in stages.values()
        for rel, digest in stage["artifacts"].items()
        if not rel.startswith("masks_preview/")
    }
    inference = {
        "schema_version": "1.0",
        "job": job,
        "device": hardware,
        "models": models,
        "prompts": list(map(list, gpu.PROMPT_GROUPS)),
        "stages": {
            k: {a: b for a, b in v.items() if a not in ("identity", "artifacts")}
            for k, v in stages.items()
        },
        "artifacts": artifacts,
    }
    atomic_json(source / "inference_manifest.json", inference)
    return source


def _make_gpu_callable(cfg: TesterConfig):
    """Return the GPU inference function (ZeroGPU-decorated at module scope on Spaces)."""
    if detect_backend() == "zerogpu":
        return _ZEROGPU_INFERENCE_FN
    return _run_gpu_inference_impl


if os.environ.get("SPACE_ID"):
    try:
        import spaces as _spaces
        _ZEROGPU_DURATION = max(30, int(os.environ.get("W2W_ZEROGPU_DURATION", "180")))
        _ZEROGPU_INFERENCE_FN = _spaces.GPU(duration=_ZEROGPU_DURATION)(_run_gpu_inference_impl)
    except ImportError:
        _ZEROGPU_INFERENCE_FN = _run_gpu_inference_impl
else:
    _ZEROGPU_INFERENCE_FN = _run_gpu_inference_impl


def _floor_area_m2(manifest: dict) -> float | None:
    """Compute room floor area from V1 floor.polygon_xz using the shoelace formula."""
    poly = manifest.get("floor", {}).get("polygon_xz")
    if not isinstance(poly, list) or len(poly) < 3:
        area = manifest.get("room", {}).get("area_m2")
        return float(area) if isinstance(area, (int, float)) else None
    total = 0.0
    for i in range(len(poly)):
        x1, z1 = poly[i][0], poly[i][1]
        x2, z2 = poly[(i + 1) % len(poly)][0], poly[(i + 1) % len(poly)][1]
        total += x1 * z2 - x2 * z1
    return abs(total) * 0.5


def _iter_openings(manifest: dict) -> list[dict]:
    """Read openings from the V1 contract (walls[*].openings), falling back to top-level."""
    wall_openings = [op for w in manifest.get("walls", []) for op in w.get("openings", [])]
    if wall_openings:
        return wall_openings
    return list(manifest.get("openings", []))


def collect_run_bundle(
    run_dir: Path,
    *,
    export_dir: Path | None = None,
    preflight_report: dict | None = None,
    logs: list[str] | None = None,
    error: str | None = None,
    backend: str | None = None,
) -> dict:
    """Gather GLBs, images, warnings, summary, and ZIP path for a run directory."""
    run_dir = Path(run_dir).resolve()
    active_export = Path(export_dir).resolve() if export_dir else run_dir
    if preflight_report is None and (run_dir / "preflight_report.json").is_file():
        preflight_report = json.loads((run_dir / "preflight_report.json").read_text(encoding="utf-8"))

    manifest = None
    manifest_path = active_export / "scene_manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    quality_report = None
    quality_path = active_export / "scene_quality_report.json"
    if quality_path.is_file():
        quality_report = json.loads(quality_path.read_text(encoding="utf-8"))

    modes = (manifest or {}).get("modes", {})
    def _mode_file(key: str, default_name: str) -> str | None:
        candidate = active_export / modes.get(key, default_name)
        return str(candidate) if candidate.is_file() else None

    glb_paths = {
        "realistic": _mode_file("realistic", "room_realistic.glb"),
        "stylized": _mode_file("stylized", "room_stylized.glb"),
        "greybox": _mode_file("greybox", "room_scene.glb"),
    }

    gallery_paths: list[tuple[str, str]] = []
    for rel, caption in (
        ("floorplan_diagram.png", "Floor plan diagram"),
        ("opening_overlay.png", "Opening candidates"),
        ("playability_overlay.png", "Player clearance"),
    ):
        p = active_export / rel
        if p.is_file():
            gallery_paths.append((str(p), caption))
    for folder, caption_prefix in (
        (run_dir / "inference" / "masks_preview", "Mask"),
        (run_dir / "inference" / "keyframes", "Keyframe"),
        (active_export / "keyframes", "Keyframe"),
    ):
        if folder.is_dir():
            for img in sorted(folder.glob("*.jpg"))[:12]:
                gallery_paths.append((str(img), f"{caption_prefix}: {img.stem}"))

    warnings_rows: list[list[str]] = []
    if preflight_report:
        for msg in preflight_report.get("errors", []):
            warnings_rows.append(["CRITICAL", "preflight", str(msg)])
        for msg in preflight_report.get("warnings", []):
            warnings_rows.append(["WARNING", "preflight", str(msg)])
        ca = preflight_report.get("capture_assistant") or {}
        for rec in ca.get("recommendations", [])[:4]:
            warnings_rows.append(["INFO", "capture_assistant", str(rec)])
    if quality_report:
        for item in quality_report.get("critical_errors", []):
            if isinstance(item, dict):
                warnings_rows.append(["CRITICAL", str(item.get("code", "quality")), str(item.get("message", item))])
            else:
                warnings_rows.append(["CRITICAL", "quality", str(item)])
        for item in quality_report.get("warnings", []):
            if isinstance(item, dict):
                warnings_rows.append(["WARNING", str(item.get("code", "quality")), str(item.get("message", item))])
            else:
                warnings_rows.append(["WARNING", "quality", str(item)])
    if error:
        warnings_rows.append(["CRITICAL", "runtime", error])

    summary_lines = [f"### Run Summary — `{active_export.name}`"]
    if backend:
        summary_lines.append(f"- **Backend:** `{backend}`")
    if error:
        summary_lines.append(f"- **Status:** Failed — {error}")
    elif manifest:
        walls = len(manifest.get("walls", []))
        openings = _iter_openings(manifest)
        doors = sum(1 for o in openings if o.get("type") == "door")
        windows = sum(1 for o in openings if o.get("type") == "window")
        props = len(manifest.get("props", []))
        area = _floor_area_m2(manifest)
        area_txt = f"{area:.2f} m²" if isinstance(area, (int, float)) else "unknown"
        summary_lines.append("- **Status:** Complete")
        summary_lines.append(f"- **Geometry:** {area_txt} | {walls} walls | {doors} doors | {windows} windows | {props} props")
    elif preflight_report:
        status = "Preflight passed" if preflight_report.get("passed") else "Preflight failed"
        summary_lines.append(f"- **Status:** {status} (video check only)")
        meta = preflight_report.get("metadata", {})
        if meta:
            summary_lines.append(
                f"- **Video:** {meta.get('width', '?')}×{meta.get('height', '?')} | "
                f"{meta.get('duration_s', '?')}s | {meta.get('fps', '?')} fps"
            )
    critical_count = sum(1 for r in warnings_rows if r[0] == "CRITICAL")
    warn_count = sum(1 for r in warnings_rows if r[0] == "WARNING")
    summary_lines.append(f"- **Findings:** {critical_count} critical, {warn_count} warnings")

    metrics = {
        "name": active_export.name,
        "backend": backend or "unknown",
        "status": "failed" if error else ("complete" if manifest else ("preflight_ok" if (preflight_report or {}).get("passed") else "preflight_failed")),
        "area_m2": _floor_area_m2(manifest) if manifest else None,
        "walls": len(manifest.get("walls", [])) if manifest else None,
        "doors": sum(1 for o in _iter_openings(manifest) if o.get("type") == "door") if manifest else None,
        "windows": sum(1 for o in _iter_openings(manifest) if o.get("type") == "window") if manifest else None,
        "props": len(manifest.get("props", [])) if manifest else None,
        "critical": critical_count,
        "warnings": warn_count,
    }

    log_text = "\n".join(logs or [])
    if log_text:
        (run_dir / "tester_log.txt").write_text(log_text, encoding="utf-8")

    return {
        "run_dir": str(run_dir),
        "export_dir": str(active_export),
        "summary_md": "\n".join(summary_lines),
        "metrics": metrics,
        "glbs": glb_paths,
        "gallery": gallery_paths,
        "warnings": warnings_rows,
        "logs": log_text,
        "error": error,
    }


def build_result_zip(run_dir: Path, *, export_dir: Path | None = None, output_zip: Path | None = None) -> Path:
    """Create a downloadable ZIP containing GLBs, manifests, reports, overlays, and bug notes."""
    run_dir = Path(run_dir).resolve()
    active_export = Path(export_dir).resolve() if export_dir else run_dir
    dest = Path(output_zip).resolve() if output_zip else run_dir / f"{run_dir.name}_results.zip"
    dest.parent.mkdir(parents=True, exist_ok=True)
    include_suffixes = {".glb", ".json", ".png", ".txt"}
    added: set[str] = set()
    with tempfile.NamedTemporaryFile(dir=dest.parent, prefix=".w2w_", suffix=".zip", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            def add_tree(base: Path, prefix: str, *, include_subdirs: tuple[str, ...] = ()) -> None:
                if not base.is_dir():
                    return
                for item in sorted(base.iterdir()):
                    if item.is_file() and not item.is_symlink() and item.suffix.lower() in include_suffixes:
                        arc = f"{prefix}{item.name}"
                        if arc not in added and item.resolve() != dest:
                            bundle.write(item, arc)
                            added.add(arc)
                    elif item.is_dir() and item.name in include_subdirs:
                        for sub in sorted(item.iterdir()):
                            if sub.is_file() and not sub.is_symlink() and sub.suffix.lower() in {".json", ".jpg", ".png", ".txt"}:
                                arc = f"{prefix}{item.name}/{sub.name}"
                                if arc not in added:
                                    bundle.write(sub, arc)
                                    added.add(arc)
            add_tree(active_export, "")
            if active_export != run_dir:
                add_tree(run_dir, "tester/", include_subdirs=("bug_reports",))
            else:
                add_tree(run_dir, "", include_subdirs=("bug_reports",))
        tmp_path.replace(dest)
    finally:
        tmp_path.unlink(missing_ok=True)
    return dest


def save_bug_report(
    run_dir: str | Path,
    category: str,
    note: str,
    *,
    reporter: str = "",
) -> Path:
    """Persist a structured tester bug report inside run_dir/bug_reports/."""
    if not run_dir:
        raise ValueError("Run a video or load a room before submitting a bug report.")
    target_dir = Path(run_dir).resolve()
    if not target_dir.is_dir():
        raise FileNotFoundError(f"Run directory does not exist: {target_dir}")
    cleaned_note = (note or "").strip()
    if not cleaned_note:
        raise ValueError("Please describe the problem before saving the bug report.")
    if len(cleaned_note) > MAX_BUG_NOTE_CHARS:
        cleaned_note = cleaned_note[:MAX_BUG_NOTE_CHARS]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    report_path = target_dir / "bug_reports" / f"bug_{stamp}.json"
    payload = {
        "schema_version": "1.0",
        "created_at": utc_now(),
        "run_dir": target_dir.name,
        "reporter": (reporter or "anonymous").strip()[:80] or "anonymous",
        "category": category if category in BUG_CATEGORIES else "Other",
        "note": cleaned_note,
    }
    atomic_json(report_path, payload)
    return report_path


def prune_old_runs(runs_dir: Path, keep_runs: int) -> list[Path]:
    """Delete oldest runs under runs_dir beyond keep_runs to prevent temp disk growth."""
    runs_dir = Path(runs_dir)
    if not runs_dir.is_dir() or keep_runs < 1:
        return []
    candidates = [p for p in runs_dir.iterdir() if p.is_dir() and not p.is_symlink()]
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    removed: list[Path] = []
    for old in candidates[keep_runs:]:
        shutil.rmtree(old, ignore_errors=True)
        removed.append(old)
    return removed


def discover_existing_runs(runs_dir: Path | None = None) -> list[tuple[str, str]]:
    """Return (label, directory_path) choices for already-generated rooms."""
    results: list[tuple[str, str]] = []
    seen: set[Path] = set()

    def register(label: str, path: Path) -> None:
        resolved = path.resolve()
        if resolved not in seen and (resolved / "scene_manifest.json").is_file():
            seen.add(resolved)
            results.append((label, str(resolved)))

    if runs_dir and Path(runs_dir).is_dir():
        for p in sorted(Path(runs_dir).iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
            export = p / "export"
            if export.is_dir() and any(export.rglob("scene_manifest.json")):
                for mp in sorted(export.rglob("scene_manifest.json")):
                    register(f"Tester: {p.name}", mp.parent)
            else:
                register(f"Tester: {p.name}", p)
    for name in ("phase0", "room_02"):
        register(f"Saved: {name}", ROOT / "outputs" / name)
    colab_dir = ROOT / "outputs" / "colab"
    if colab_dir.is_dir():
        for mp in sorted(colab_dir.glob("*/results/*/scene_manifest.json")):
            room = mp.parent.name
            batch = mp.parents[2].name[:8]
            register(f"Colab {batch}: {room}", mp.parent)
    return results


def process_video(
    video_path: str | Path | None,
    *,
    cfg: TesterConfig,
    preset: str = "fixed_16",
    profile: str = "balanced",
    preprocess: str = "pad",
    style: str = "low_poly",
    passcode: str = "",
    preflight_only: bool = False,
    progress_cb=None,
) -> dict:
    """End-to-end single-screen job runner: preflight -> optional GPU -> CPU export -> ZIP."""
    profile_cfg = get_processing_profile(profile)
    logs: list[str] = []
    backend = "preflight_only" if preflight_only else detect_backend()
    start_time = time.perf_counter()

    def log(msg: str) -> None:
        line = f"[{time.perf_counter() - start_time:5.1f}s] {msg}"
        logs.append(line)
        if progress_cb:
            progress_cb(msg)

    check_passcode(passcode, cfg.passcode)
    upload, room_id = validate_upload(video_path, max_video_mb=cfg.max_video_mb)
    if style not in STYLE_PRESETS:
        raise ValueError(f"Unknown style preset: {style}")
    if preprocess not in PREPROCESS_MODES:
        raise ValueError(f"Unknown preprocess mode: {preprocess}")

    cfg.runs_dir.mkdir(parents=True, exist_ok=True)
    run_id = f"{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{room_id}_{uuid.uuid4().hex[:6]}"
    run_dir = cfg.runs_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=False)

    local_video = run_dir / f"{room_id}{upload.suffix.lower()}"
    shutil.copy2(upload, local_video)
    log(f"Loaded {upload.name} ({local_video.stat().st_size / (1024 * 1024):.1f} MB) as room '{room_id}'")

    preflight_report: dict | None = None
    export_dir: Path | None = None
    error_msg: str | None = None
    try:
        log(f"Running video preflight & frame selection ({preset})...")
        preflight_report, frames = run_preflight_stage(
            local_video, run_dir, preset=preset, max_duration_s=cfg.max_duration_s
        )
        if not preflight_report.get("passed"):
            error_msg = "Video preflight failed. Fix the warnings/errors below and re-upload."
            log(error_msg)
        elif preflight_only:
            log(f"Preflight passed! Extracted {len(frames)} keyframes (no GPU used).")
        elif backend == "cpu":
            error_msg = (
                "No GPU detected on this machine. Video preflight and keyframes succeeded — "
                "deploy on Hugging Face ZeroGPU or Colab for full 3D generation."
            )
            log(error_msg)
        else:
            log("Waiting for GPU slot...")
            with _GPU_LOCK:
                gpu_fn = _make_gpu_callable(cfg)
                source = gpu_fn(
                    local_video, run_dir, frames, cfg,
                    preset=preset, preprocess=preprocess, log_fn=log,
                )
            log("Reconstructing walls, doors, textures, and exporting playable GLBs...")
            from src.pipeline_runner import run_project
            _, export_dir = run_project(
                source,
                video=local_video,
                reconstruct=True,
                playable=True,
                style=style,
                runs_dir=run_dir / "export",
                reconstruction_config={
                    "room_id": room_id,
                    "boundary_policy": profile_cfg["boundary_policy"],
                    "entrance_policy": profile_cfg["entrance_policy"],
                    "scale_policy": profile_cfg["scale_policy"],
                },
                run_triposr=bool(profile_cfg.get("run_triposr", False)),
            )
            log(f"Finished! Exported all 3 GLB modes to {export_dir.name}.")
    except Exception as exc:
        error_msg = f"{type(exc).__name__}: {exc}"
        log(error_msg)
        logs.append(traceback.format_exc())
    finally:
        # Remove the copied raw video once finished to keep ephemeral storage small.
        if local_video.is_file():
            local_video.unlink(missing_ok=True)
        prune_old_runs(cfg.runs_dir, cfg.keep_runs)

    bundle = collect_run_bundle(
        run_dir, export_dir=export_dir, preflight_report=preflight_report,
        logs=logs, error=error_msg, backend=backend,
    )
    bundle["zip_path"] = str(build_result_zip(run_dir, export_dir=export_dir))
    return bundle


VIEWER_HTML_PATH = Path(__file__).resolve().with_name("tester_viewer.html")

STUDIO_CSS = """
html, body { overflow-x: hidden !important; }
.gradio-container {
  background: radial-gradient(circle at 12% 0%, #192442 0%, #0b1120 48%, #070b14 100%) !important;
  color: #e2e8f0 !important;
  max-width: 1440px !important;
  width: 100% !important;
  box-sizing: border-box !important;
  margin: 0 auto !important;
  padding: 14px 18px 28px !important;
  overflow-x: hidden !important;
  font-family: "Inter", "Segoe UI", system-ui, sans-serif !important;
}
.w2w-main-row > * { min-width: 0 !important; }
.w2w-settings-row > * { min-width: 0 !important; }
.w2w-hero {
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 14px;
  padding: 16px 20px; margin-bottom: 14px; border-radius: 16px;
  background: linear-gradient(135deg, rgba(30, 41, 75, 0.92), rgba(15, 23, 42, 0.92));
  border: 1px solid rgba(99, 102, 241, 0.28);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.32);
}
.w2w-brand { display: flex; align-items: center; gap: 12px; }
.w2w-logo {
  width: 40px; height: 40px; border-radius: 11px;
  background: linear-gradient(135deg, #6366f1, #38bdf8);
  display: grid; place-items: center; color: #fff; font-weight: 800; font-size: 16px;
  box-shadow: 0 6px 18px rgba(99, 102, 241, 0.45);
}
.w2w-title { margin: 0; font-size: 20px; font-weight: 800; color: #f8fafc; letter-spacing: -0.3px; }
.w2w-sub { margin: 2px 0 0; font-size: 12.5px; color: #94a3b8; }
.w2w-badge {
  display: inline-flex; align-items: center; gap: 8px; padding: 7px 14px;
  border-radius: 999px; font-size: 12px; font-weight: 600;
  background: rgba(15, 23, 42, 0.8); border: 1px solid rgba(148, 163, 184, 0.25); color: #e2e8f0;
}
.w2w-dot { width: 8px; height: 8px; border-radius: 50%; background: #22c55e; box-shadow: 0 0 10px #22c55e; }
.w2w-dot.cpu { background: #f59e0b; box-shadow: 0 0 10px #f59e0b; }

.w2w-panel {
  background: rgba(17, 25, 44, 0.88) !important;
  border: 1px solid rgba(148, 163, 184, 0.16) !important;
  border-radius: 14px !important;
  padding: 14px !important;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.22);
}
.w2w-step {
  font-size: 11px; font-weight: 700; letter-spacing: 0.9px; text-transform: uppercase;
  color: #a5b4fc; margin: 0 0 6px !important;
}
button.primary, .w2w-primary {
  background: linear-gradient(135deg, #6366f1, #4f46e5) !important;
  border: none !important; color: #fff !important; font-weight: 700 !important;
  border-radius: 10px !important; box-shadow: 0 6px 18px rgba(99, 102, 241, 0.35) !important;
}
button.primary:hover { filter: brightness(1.08); }
button.secondary {
  background: rgba(30, 41, 59, 0.9) !important; border: 1px solid rgba(148, 163, 184, 0.22) !important;
  color: #e2e8f0 !important; border-radius: 10px !important;
}
.w2w-kpis {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(112px, 1fr)); gap: 8px; margin-bottom: 10px;
}
.w2w-kpi {
  background: rgba(15, 23, 42, 0.88); border: 1px solid rgba(148, 163, 184, 0.16);
  border-radius: 11px; padding: 10px 12px;
}
.w2w-kpi .lbl { font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.7px; color: #94a3b8; }
.w2w-kpi .val { font-size: 18px; font-weight: 800; color: #f8fafc; margin-top: 2px; }
.w2w-status {
  padding: 10px 14px; border-radius: 11px; margin-bottom: 10px; font-size: 12.5px; font-weight: 600;
  border: 1px solid rgba(148, 163, 184, 0.2); background: rgba(15, 23, 42, 0.85); color: #cbd5e1;
}
.w2w-status.ok { border-color: rgba(34, 197, 94, 0.45); background: rgba(20, 83, 45, 0.28); color: #bbf7d0; }
.w2w-status.fail { border-color: rgba(248, 113, 113, 0.45); background: rgba(127, 29, 29, 0.28); color: #fecaca; }
.w2w-status.warn { border-color: rgba(251, 191, 36, 0.45); background: rgba(120, 53, 15, 0.26); color: #fde68a; }
"""


def render_kpi_cards(bundle: dict | None) -> str:
    """Render sleek status banner + metric cards for the main tester stage."""
    if not bundle:
        return (
            '<div class="w2w-status">Drop a walkthrough video on the left or pick a saved room '
            'to open it in the smart-cutaway 3D viewer.</div>'
        )
    m = bundle.get("metrics") or {}
    status = m.get("status", "")
    name = html.escape(str(m.get("name") or Path(bundle.get("export_dir", "room")).name))
    if status == "complete":
        cls, label = "ok", f"Complete — {name} is ready in Interactive 3D"
    elif status == "preflight_ok":
        cls, label = "warn", f"Video preflight passed for {name} (no GPU stage run)"
    else:
        err = html.escape(str(bundle.get("error") or "Run failed — check Errors & Logs tab"))
        cls, label = "fail", f"{err}"
    area = f"{m['area_m2']:.2f} m²" if isinstance(m.get("area_m2"), (int, float)) else "—"
    cards = [
        ("Area", area),
        ("Walls", str(m["walls"]) if m.get("walls") is not None else "—"),
        ("Doors", str(m["doors"]) if m.get("doors") is not None else "—"),
        ("Windows", str(m["windows"]) if m.get("windows") is not None else "—"),
        ("Props", str(m["props"]) if m.get("props") is not None else "—"),
        ("Findings", f"{m.get('critical', 0)} crit / {m.get('warnings', 0)} warn"),
    ]
    grid_html = "".join(
        f'<div class="w2w-kpi"><div class="lbl">{html.escape(lbl)}</div>'
        f'<div class="val">{html.escape(val)}</div></div>'
        for lbl, val in cards
    )
    return f'<div class="w2w-status {cls}">{label}</div><div class="w2w-kpis">{grid_html}</div>'


def render_viewer_iframe(bundle: dict | None, initial_mode: str = "realistic") -> str:
    """Build a self-contained smart-cutaway Three.js iframe for single-port serving."""
    template = VIEWER_HTML_PATH.read_text(encoding="utf-8")
    glbs = (bundle or {}).get("glbs", {})
    modes = {
        key: Path(path).as_posix()
        for key, path in glbs.items()
        if path and Path(path).is_file()
    }
    config = {
        "roomName": (bundle or {}).get("metrics", {}).get("name") or "Walk2World Room",
        "initialMode": initial_mode if initial_mode in modes else (next(iter(modes), "realistic")),
        "modes": modes,
    }
    safe_json = json.dumps(config).replace("</", "<\\/")
    page = template.replace(
        "<script type=\"module\">",
        f"<script>window.__W2W_CONFIG__ = {safe_json};</script>\n<script type=\"module\">",
        1,
    )
    escaped = html.escape(page, quote=True)
    return (
        '<iframe title="Walk2World 3D Room Viewer" '
        'allow="fullscreen" sandbox="allow-scripts allow-same-origin" '
        'style="width:100%;height:560px;border:1px solid rgba(148,163,184,0.22);'
        'border-radius:14px;background:#0b1120;display:block;" '
        f'srcdoc="{escaped}"></iframe>'
    )


def _allowed_paths(cfg: TesterConfig) -> list[str]:
    paths = [cfg.runs_dir, ROOT / "outputs"]
    return [str(p.resolve()) for p in paths if p.exists() or p == cfg.runs_dir]


def build_gradio_app(cfg: TesterConfig | None = None):
    """Build the single-screen Gradio Blocks studio (requires optional gradio package)."""
    import gradio as gr

    cfg = cfg or TesterConfig.from_env()
    backend = detect_backend()
    dot_cls = "w2w-dot cpu" if backend == "cpu" else "w2w-dot"
    backend_label = {
        "zerogpu": "ZeroGPU Ready",
        "cuda": "CUDA GPU Online",
        "cpu": "CPU Preflight & Review",
    }[backend]
    existing = discover_existing_runs(cfg.runs_dir)

    blocks_kwargs: dict = {"title": "Walk2World — 3D Room Studio Tester"}
    blocks_params = inspect.signature(gr.Blocks.__init__).parameters
    if "css" in blocks_params:
        blocks_kwargs["css"] = STUDIO_CSS
    if "theme" in blocks_params:
        blocks_kwargs["theme"] = gr.themes.Soft(
            primary_hue="indigo",
            secondary_hue="slate",
            neutral_hue="slate",
        )

    with gr.Blocks(**blocks_kwargs) as demo:
        state_bundle = gr.State(None)
        gr.HTML(
            f'<div class="w2w-hero">'
            f'  <div class="w2w-brand">'
            f'    <div class="w2w-logo">W2W</div>'
            f'    <div>'
            f'      <h1 class="w2w-title">Walk2World Room Studio</h1>'
            f'      <p class="w2w-sub">Upload a room walkthrough video → auto-build → explore inside in interactive 3D</p>'
            f'    </div>'
            f'  </div>'
            f'  <div class="w2w-badge"><span class="{dot_cls}"></span>{html.escape(backend_label)}</div>'
            f'</div>'
        )
        with gr.Row(equal_height=False, elem_classes=["w2w-main-row"]):
            with gr.Column(scale=1, min_width=280):
                with gr.Group(elem_classes=["w2w-panel"]):
                    gr.HTML('<p class="w2w-step">1 · Upload Walkthrough Video</p>')
                    video_input = gr.Video(
                        label="Room video (.mp4 / .mov)", sources=["upload"], height=230,
                    )
                    gr.HTML('<p class="w2w-step" style="margin-top:10px">2 · Build Settings</p>')
                    preset_dd = gr.Dropdown(
                        list(FRAME_PRESETS), value=cfg.default_preset, label="Frames",
                    )
                    with gr.Row(elem_classes=["w2w-settings-row"]):
                        profile_dd = gr.Dropdown(list(QUALITY_PROFILES), value="balanced", label="Profile", min_width=110)
                        preprocess_dd = gr.Dropdown(list(PREPROCESS_MODES), value="pad", label="Crop", min_width=100)
                        style_dd = gr.Dropdown(list(STYLE_PRESETS), value="low_poly", label="Theme", min_width=110)
                    passcode_box = gr.Textbox(
                        label="Tester passcode", type="password", visible=bool(cfg.passcode),
                    )
                    run_btn = gr.Button("Generate 3D Room", variant="primary", size="lg")
                    check_btn = gr.Button("Check Video Only (No GPU)", variant="secondary")

                with gr.Group(elem_classes=["w2w-panel"]):
                    gr.HTML('<p class="w2w-step">Or Open a Saved Room</p>')
                    existing_dd = gr.Dropdown(
                        choices=existing, value=existing[0][1] if existing else None,
                        label="Previous / sample rooms",
                    )
                    load_btn = gr.Button("Load Room in 3D", variant="secondary")

            with gr.Column(scale=3, min_width=0):
                kpi_html = gr.HTML(render_kpi_cards(None))
                with gr.Tabs():
                    with gr.Tab("Interactive 3D"):
                        viewer_html = gr.HTML(render_viewer_iframe(None))
                    with gr.Tab("Overlays & Keyframes"):
                        gallery = gr.Gallery(
                            label="Floor plan, opening overlays, masks & keyframes",
                            columns=3, height=520, object_fit="contain",
                        )
                    with gr.Tab("Errors & Logs"):
                        warnings_tbl = gr.Dataframe(
                            headers=["Severity", "Stage", "Message"],
                            datatype=["str", "str", "str"],
                            interactive=False,
                        )
                        logs_box = gr.Textbox(label="Live run trace", lines=14, interactive=False)
                    with gr.Tab("Report a Bug"):
                        gr.Markdown("Spotted a missing door, wrong size, or visual glitch? Save a note — it gets attached to the run ZIP.")
                        bug_category = gr.Dropdown(list(BUG_CATEGORIES), value=BUG_CATEGORIES[0], label="Issue type")
                        bug_reporter = gr.Textbox(label="Your name (optional)", placeholder="e.g. Krish")
                        bug_note = gr.Textbox(label="What looked wrong?", lines=4, placeholder="e.g. Kitchen door is missing or counter overlaps wall")
                        bug_btn = gr.Button("Save Bug Report", variant="primary")
                        bug_status = gr.Markdown("")
                        bug_file = gr.File(label="Saved bug report JSON", visible=False)
                    with gr.Tab("Raw GLB Fallback"):
                        mode_radio = gr.Radio(
                            ["realistic", "stylized", "greybox"],
                            value="realistic", label="Visual Mode",
                        )
                        model_view = gr.Model3D(label="Raw GLB Preview", height=480)
                zip_file = gr.File(label="Download Full Results ZIP (3 GLBs + manifest + reports)")

        def _render_bundle(bundle: dict | None, mode: str = "realistic"):
            if not bundle:
                return None, render_kpi_cards(None), render_viewer_iframe(None), None, [], [], "", None
            glbs = bundle.get("glbs", {})
            chosen = glbs.get(mode) or glbs.get("realistic") or glbs.get("stylized") or glbs.get("greybox")
            return (
                bundle,
                render_kpi_cards(bundle),
                render_viewer_iframe(bundle, initial_mode=mode),
                chosen,
                bundle.get("gallery", []),
                bundle.get("warnings", []),
                bundle.get("logs", ""),
                bundle.get("zip_path"),
            )

        def _on_run(video, preset, profile, preprocess, style, code, mode, preflight_only=False, progress=gr.Progress()):
            def cb(msg):
                progress(0.5, desc=msg)
            try:
                bundle = process_video(
                    video, cfg=cfg, preset=preset, profile=profile, preprocess=preprocess,
                    style=style, passcode=code, preflight_only=preflight_only, progress_cb=cb,
                )
                return _render_bundle(bundle, mode)
            except Exception as exc:
                err_bundle = {
                    "metrics": {"status": "failed", "critical": 1, "warnings": 0},
                    "error": f"{type(exc).__name__}: {exc}",
                    "glbs": {},
                }
                return (
                    None, render_kpi_cards(err_bundle), render_viewer_iframe(None), None, [],
                    [["CRITICAL", "input", str(exc)]], traceback.format_exc(), None,
                )

        def _on_load_existing(folder_path, mode):
            if not folder_path:
                return _render_bundle(None, mode)
            target = Path(folder_path).resolve()
            # Keep saved/original output folders read-only; store tester ZIPs & bug notes separately.
            review_dir = cfg.runs_dir / f"review_{sanitize_room_id(target.name)}"
            review_dir.mkdir(parents=True, exist_ok=True)
            bundle = collect_run_bundle(review_dir, export_dir=target, backend="saved")
            bundle["zip_path"] = str(build_result_zip(review_dir, export_dir=target))
            return _render_bundle(bundle, mode)

        def _on_mode_switch(bundle, mode):
            if not bundle:
                return None
            glbs = bundle.get("glbs", {})
            return glbs.get(mode) or glbs.get("realistic") or glbs.get("stylized") or glbs.get("greybox")

        def _on_save_bug(bundle, category, reporter, note):
            if not bundle:
                return "Load or run a room first.", gr.update(visible=False, value=None)
            try:
                path = save_bug_report(bundle["run_dir"], category, note, reporter=reporter)
                return f"Saved bug report: `{path.name}` (download below or in the run ZIP).", gr.update(visible=True, value=str(path))
            except Exception as exc:
                return f"Could not save bug report: {exc}", gr.update(visible=False, value=None)

        outputs = [state_bundle, kpi_html, viewer_html, model_view, gallery, warnings_tbl, logs_box, zip_file]
        run_btn.click(
            lambda v, p, pf, pr, s, c, m, progress=gr.Progress(): _on_run(v, p, pf, pr, s, c, m, False, progress),
            inputs=[video_input, preset_dd, profile_dd, preprocess_dd, style_dd, passcode_box, mode_radio],
            outputs=outputs, concurrency_limit=1,
        )
        check_btn.click(
            lambda v, p, pf, pr, s, c, m, progress=gr.Progress(): _on_run(v, p, pf, pr, s, c, m, True, progress),
            inputs=[video_input, preset_dd, profile_dd, preprocess_dd, style_dd, passcode_box, mode_radio],
            outputs=outputs,
        )
        load_btn.click(_on_load_existing, inputs=[existing_dd, mode_radio], outputs=outputs)
        mode_radio.change(_on_mode_switch, inputs=[state_bundle, mode_radio], outputs=[model_view])
        bug_btn.click(_on_save_bug, inputs=[state_bundle, bug_category, bug_reporter, bug_note], outputs=[bug_status, bug_file])

    demo.queue(default_concurrency_limit=1)
    return demo


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--share", action="store_true", help="Create a public Gradio share link (Colab/Kaggle).")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=7860)
    args = parser.parse_args(argv)
    cfg = TesterConfig.from_env()
    cfg.runs_dir.mkdir(parents=True, exist_ok=True)
    demo = build_gradio_app(cfg)
    launch_kwargs: dict = {
        "server_name": args.host,
        "server_port": args.port,
        "share": args.share or _truthy(os.environ.get("W2W_SHARE")),
        "allowed_paths": _allowed_paths(cfg),
    }
    launch_params = inspect.signature(demo.launch).parameters
    if "css" in launch_params:
        launch_kwargs["css"] = STUDIO_CSS
    demo.launch(**launch_kwargs)


# Hugging Face Spaces entrypoint: executes when app_file = tools/tester_app.py
if __name__ == "__main__" or os.environ.get("SPACE_ID"):
    if __name__ == "__main__":
        main()
    else:
        _cfg = TesterConfig.from_env()
        _cfg.runs_dir.mkdir(parents=True, exist_ok=True)
        build_gradio_app(_cfg).launch(allowed_paths=_allowed_paths(_cfg))

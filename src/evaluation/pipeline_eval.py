"""End-to-end evaluation provenance wrapper (Phase 7).

Guarantees strict separation between:
- `cached_prediction` (CPU replay of saved GPU predictions)
- `synthetic_geometry` (perturbed/corrupted synthetic manifests)
- `rendered_synthetic_video` (full video pipeline on rendered synthetic scenes)
- `real_end_to_end_video` (full video pipeline on real unseen walkthroughs)
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any

from src.evaluation.metrics import VALID_EVALUATION_KINDS, evaluate_scene


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_pipeline_eval_record(
    *,
    manifest: dict[str, Any],
    evaluation_kind: str,
    dataset_split: str,
    source_revision: str = "unknown",
    model_versions: dict[str, str] | None = None,
    config: dict[str, Any] | None = None,
    input_video_path: str | Path | None = None,
    selected_frames: list[str] | None = None,
    ground_truth: dict[str, Any] | None = None,
    expected_mode: str | None = None,
    runtime_seconds: float | None = None,
    peak_cpu_bytes: int | None = None,
    peak_gpu_bytes: int | None = None,
    failure_reasons: list[str] | None = None,
) -> dict[str, Any]:
    """Create a complete auditable evaluation record keeping GT isolated from Mode A."""
    if evaluation_kind not in VALID_EVALUATION_KINDS or evaluation_kind == "unspecified":
        raise ValueError(f"Explicit evaluation_kind required, got {evaluation_kind!r}")

    video_sha = None
    video_name = None
    if input_video_path is not None:
        vp = Path(input_video_path)
        video_name = vp.name
        if vp.is_file():
            video_sha = _sha256_file(vp)

    cfg = config or {}
    cfg_digest = hashlib.sha256(json.dumps(cfg, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]

    ev = evaluate_scene(
        manifest,
        ground_truth=ground_truth,
        dataset_split=dataset_split,
        evaluation_kind=evaluation_kind,
        expected_mode=expected_mode,
        runtime_seconds=runtime_seconds,
        peak_memory_bytes=peak_cpu_bytes,
    )
    return {
        "schema": "walk2world_eval_record_v1",
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "evaluation_kind": evaluation_kind,
        "dataset_split": dataset_split,
        "ground_truth_isolated_from_reconstruction": True,
        "provenance": {
            "source_revision": source_revision,
            "model_versions": dict(model_versions or {}),
            "config_hash": cfg_digest,
            "config": cfg,
            "input_video_name": video_name,
            "input_video_sha256": video_sha,
            "selected_frame_count": len(selected_frames or []),
        },
        "resources": {
            "runtime_seconds": runtime_seconds,
            "peak_cpu_bytes": peak_cpu_bytes,
            "peak_gpu_bytes": peak_gpu_bytes,
        },
        "failure_reasons": list(failure_reasons or []),
        "evaluation": ev,
    }

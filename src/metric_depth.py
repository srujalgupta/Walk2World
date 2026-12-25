"""Modular metric depth provider interface & robust multi-frame alignment (Phase 5).

Supports zero-download operation with existing VGGT outputs, cached `.npz` depth
maps, synthetic/mock providers, and future optional foundation-model adapters
(Depth Pro, UniDepth, Metric3D) WITHOUT downloading weights or replacing the
existing pipeline automatically.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import numpy as np


@dataclass(frozen=True)
class MetricDepthResult:
    """Metric depth prediction and provenance for one video frame."""
    frame_id: str
    depth_m: np.ndarray            # (H, W) float32 metric depth in meters
    confidence: np.ndarray | None  # (H, W) float32 in [0, 1] or None
    provider: str
    model_id: str
    model_revision: str = "unrecorded"
    intrinsics_used: bool = False
    meta: dict[str, Any] = field(default_factory=dict)


class MetricDepthProvider(Protocol):
    """Protocol implemented by optional metric depth estimators."""
    provider_name: str
    model_id: str

    def predict(self, frame_id: str, image_rgb: np.ndarray, *, intrinsics: dict[str, float] | None = None) -> MetricDepthResult:
        ...


class DisabledMetricDepthProvider:
    """Default no-op provider preserving existing VGGT-only reconstruction."""
    provider_name = "disabled"
    model_id = "none"

    def predict(self, frame_id: str, image_rgb: np.ndarray, *, intrinsics: dict[str, float] | None = None) -> MetricDepthResult:
        raise RuntimeError("Metric depth provider is disabled; using existing reconstruction pipeline.")


class CachedNpzDepthProvider:
    """Read precomputed metric depth maps from a local `.npz` archive (no downloads)."""
    provider_name = "cached_npz"

    def __init__(self, npz_path: str | Path, *, model_id: str = "external_cached", model_revision: str = "local"):
        self.npz_path = Path(npz_path)
        self.model_id = model_id
        self.model_revision = model_revision
        if not self.npz_path.is_file():
            raise FileNotFoundError(f"Cached metric depth file not found: {self.npz_path}")

    def predict(self, frame_id: str, image_rgb: np.ndarray, *, intrinsics: dict[str, float] | None = None) -> MetricDepthResult:
        with np.load(str(self.npz_path), allow_pickle=False) as data:
            if frame_id not in data.files:
                raise KeyError(f"Frame {frame_id!r} missing from {self.npz_path}")
            depth = np.asarray(data[frame_id], dtype=np.float32)
            conf_key = f"{frame_id}__conf"
            conf = np.asarray(data[conf_key], dtype=np.float32) if conf_key in data.files else None
        return MetricDepthResult(
            frame_id=frame_id,
            depth_m=depth,
            confidence=conf,
            provider=self.provider_name,
            model_id=self.model_id,
            model_revision=self.model_revision,
            intrinsics_used=bool(intrinsics),
        )


def align_metric_depth_to_raw_scale(
    raw_depths: list[np.ndarray],
    metric_results: list[MetricDepthResult],
    *,
    min_depth_m: float = 0.25,
    max_depth_m: float = 12.0,
    min_valid_pixels: int = 200,
    min_confidence: float = 0.35,
    mad_multiplier: float = 3.0,
) -> dict[str, Any]:
    """Robustly estimate meters-per-raw-unit scale aligning metric depth to VGGT depth.

    Uses per-frame median ratio + MAD outlier rejection across frames so
    reflective/occluded bad frames cannot corrupt the global scale estimate.
    """
    if len(raw_depths) != len(metric_results):
        raise ValueError("raw_depths and metric_results must have equal length")

    frame_ratios: list[float] = []
    frame_meta: list[dict[str, Any]] = []
    for raw_d, mr in zip(raw_depths, metric_results):
        raw = np.asarray(raw_d, dtype=np.float64)
        met = np.asarray(mr.depth_m, dtype=np.float64)
        if raw.shape != met.shape:
            frame_meta.append({"frame_id": mr.frame_id, "accepted": False, "reason": "shape_mismatch"})
            continue
        valid = np.isfinite(raw) & np.isfinite(met) & (raw > 1e-4) & (met >= min_depth_m) & (met <= max_depth_m)
        if mr.confidence is not None and mr.confidence.shape == raw.shape:
            valid &= np.isfinite(mr.confidence) & (mr.confidence >= min_confidence)
        count = int(valid.sum())
        if count < min_valid_pixels:
            frame_meta.append({"frame_id": mr.frame_id, "accepted": False, "reason": "too_few_valid_pixels", "valid_pixels": count})
            continue
        ratios = met[valid] / raw[valid]
        med = float(np.median(ratios))
        iqr_rel = float((np.percentile(ratios, 75) - np.percentile(ratios, 25)) / max(med, 1e-9))
        frame_ratios.append(med)
        frame_meta.append({
            "frame_id": mr.frame_id,
            "accepted": True,
            "valid_pixels": count,
            "median_scale_m_per_unit": round(med, 6),
            "intra_frame_iqr_rel": round(iqr_rel, 5),
        })

    if not frame_ratios:
        return {
            "status": "unavailable",
            "scale_m_per_unit": None,
            "inlier_frame_count": 0,
            "total_frame_count": len(metric_results),
            "frames": frame_meta,
        }

    arr = np.array(frame_ratios, dtype=np.float64)
    med_all = float(np.median(arr))
    mad = float(np.median(np.abs(arr - med_all)))
    thr = max(0.08 * med_all, mad_multiplier * max(mad, 1e-6))
    inliers = arr[np.abs(arr - med_all) <= thr]
    if len(inliers) == 0:
        inliers = arr

    scale = float(np.median(inliers))
    rel_spread = float((np.max(inliers) - np.min(inliers)) / max(scale, 1e-9)) if len(inliers) >= 2 else None
    return {
        "status": "aligned_multi_frame" if len(inliers) >= 2 else "aligned_single_frame",
        "scale_m_per_unit": round(scale, 6),
        "inlier_frame_count": int(len(inliers)),
        "rejected_outlier_frames": int(len(arr) - len(inliers)),
        "total_frame_count": len(metric_results),
        "relative_spread": round(rel_spread, 5) if rel_spread is not None else None,
        "provider": metric_results[0].provider if metric_results else None,
        "model_id": metric_results[0].model_id if metric_results else None,
        "frames": frame_meta,
    }

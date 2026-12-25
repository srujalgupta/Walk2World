"""Intelligent CPU-only video capture quality assistant (Phase 3).

Supports uploaded walkthrough videos and future live-recording guidance.
Produces explainable timeline diagnostics, actionable user recommendations,
and non-blocking readiness states:
- `ready_for_reconstruction`
- `usable_with_warnings`
- `additional_capture_recommended`
- `insufficient_evidence`

Checks requiring semantic models (floor/ceiling/wall visibility, reflective
surfaces, moving objects) are honestly marked `unverified` when semantic masks
are unavailable rather than guessed.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np

from src.capture_motion import compare, describe


def _exposure_metrics(gray: np.ndarray) -> dict[str, float]:
    return {
        "mean_brightness": float(np.mean(gray)),
        "underexposed_frac": float(np.mean(gray < 28)),
        "overexposed_frac": float(np.mean(gray > 240)),
    }


def _resize_cap(frame: np.ndarray, max_side: int = 640) -> np.ndarray:
    h, w = frame.shape[:2]
    largest = max(h, w)
    if largest <= max_side:
        return frame
    scale = max_side / float(largest)
    return cv2.resize(frame, (max(2, int(round(w * scale))), max(2, int(round(h * scale)))), interpolation=cv2.INTER_AREA)


def assess_capture_quality(
    video_path: str | Path,
    *,
    sample_count: int = 24,
    semantic_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run lightweight CPU capture assessment with timeline & actionable advice."""
    path = Path(video_path)
    if not path.is_file():
        raise FileNotFoundError(f"Video not found: {path}")

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {path}")

    timeline: list[dict[str, Any]] = []
    brightness_vals: list[float] = []
    sharpness_vals: list[float] = []
    under_fracs: list[float] = []
    over_fracs: list[float] = []
    feature_counts: list[int] = []
    overlaps: list[float] = []
    displacements: list[float] = []
    planar_fracs: list[float] = []
    repeat_count = 0

    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        duration_s = (total_frames / fps) if fps > 0 else 0.0

        indices = np.linspace(0, max(total_frames - 1, 0), min(sample_count, max(total_frames, 1)), dtype=int) if total_frames > 0 else []
        prev_feat = None
        for idx in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            small = _resize_cap(frame, 640)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            exp = _exposure_metrics(gray)
            feat = describe(small)
            pair = compare(prev_feat, feat) if prev_feat is not None else None
            prev_feat = feat

            issues: list[str] = []
            if sharp < 55.0:
                issues.append("motion_blur")
            if exp["underexposed_frac"] > 0.35 or exp["mean_brightness"] < 40.0:
                issues.append("underexposed")
            if exp["overexposed_frac"] > 0.25 or exp["mean_brightness"] > 230.0:
                issues.append("overexposed")
            if pair is not None:
                if pair["repeat"]:
                    issues.append("repeated_frame")
                    repeat_count += 1
                if pair["overlap"] < 0.025:
                    issues.append("low_overlap")
                if (pair["displacement"] or 0.0) > 0.22:
                    issues.append("fast_camera_motion")
                overlaps.append(float(pair["overlap"]))
                if pair["displacement"] is not None:
                    displacements.append(float(pair["displacement"]))
                if pair["planar_inlier_fraction"] is not None:
                    planar_fracs.append(float(pair["planar_inlier_fraction"]))

            brightness_vals.append(exp["mean_brightness"])
            sharpness_vals.append(sharp)
            under_fracs.append(exp["underexposed_frac"])
            over_fracs.append(exp["overexposed_frac"])
            feature_counts.append(len(feat.points))

            timeline.append({
                "frame_idx": int(idx),
                "timestamp_s": round((int(idx) / fps) if fps > 0 else 0.0, 2),
                "sharpness": round(sharp, 1),
                "brightness": round(exp["mean_brightness"], 1),
                "features": len(feat.points),
                "overlap_prev": pair["overlap"] if pair else None,
                "issues": issues,
            })
    finally:
        cap.release()

    if len(timeline) < 3:
        return {
            "state": "insufficient_evidence",
            "allow_proceed": False,
            "summary": "Too few readable frames extracted from video.",
            "recommendations": ["Upload a steady 20–45 second walkthrough video with adequate lighting."],
            "metrics": {"readable_frames": len(timeline)},
            "semantic_checks": {"status": "unverified"},
            "timeline": timeline,
        }

    blurry_frac = float(np.mean([s < 55.0 for s in sharpness_vals]))
    lighting_std = float(np.std(brightness_vals))
    weak_overlap_frac = float(np.mean([o < 0.025 for o in overlaps])) if overlaps else 0.0
    repeat_frac = repeat_count / max(1, len(overlaps))
    fast_motion_frac = float(np.mean([d > 0.22 for d in displacements])) if displacements else 0.0
    low_parallax_frac = float(np.mean([p > 0.90 for p in planar_fracs])) if planar_fracs else 0.0

    recs: list[str] = []
    warnings: list[str] = []

    if min(width, height) < 480:
        warnings.append(f"Low resolution ({width}x{height}).")
        recs.append("Record at 1080p when possible for sharper furniture and opening edges.")
    if duration_s < 8.0:
        warnings.append(f"Short video ({duration_s:.1f}s).")
        recs.append("Capture a 20–45 second perimeter walkthrough to cover all walls.")
    if blurry_frac > 0.25:
        warnings.append(f"{blurry_frac * 100:.0f}% of sampled frames show motion blur.")
        recs.append("Move more slowly and reduce camera shake / panning speed.")
    if float(np.mean(under_fracs)) > 0.30 or float(np.mean(brightness_vals)) < 45.0:
        warnings.append("Underexposed / dark regions detected.")
        recs.append("Improve room lighting or open blinds before filming.")
    if float(np.mean(over_fracs)) > 0.20:
        warnings.append("Overexposed highlights detected.")
        recs.append("Avoid pointing directly into bright unshaded windows.")
    if lighting_std > 45.0:
        warnings.append("Large lighting variation across walkthrough.")
        recs.append("Keep auto-exposure steady when panning past windows.")
    if weak_overlap_frac > 0.35 or fast_motion_frac > 0.25:
        warnings.append("Weak frame-to-frame feature overlap detected.")
        recs.append("Walk slower and capture additional overlapping viewpoints.")
    if repeat_frac > 0.30:
        warnings.append("Many repeated/static frames detected.")
        recs.append("Step around the perimeter to add translational viewpoint diversity.")
    if low_parallax_frac > 0.60:
        warnings.append("Mostly planar / rotation-heavy motion detected.")
        recs.append("Take sideways steps instead of spinning in place to improve parallax.")

    # Honest semantic check markers (never fabricate unverified semantic checks!)
    sem_checks: dict[str, Any]
    if semantic_summary:
        sem_checks = {
            "status": "evaluated",
            "floor_visibility": semantic_summary.get("floor_visibility", "unverified"),
            "ceiling_visibility": semantic_summary.get("ceiling_visibility", "unverified"),
            "reflective_surfaces": semantic_summary.get("reflective_surfaces", "unverified"),
            "moving_objects": semantic_summary.get("moving_objects", "unverified"),
        }
    else:
        sem_checks = {
            "status": "unverified",
            "note": "Semantic checks (floor/ceiling/mirrors/moving objects) run after detection.",
            "floor_visibility": "unverified",
            "ceiling_visibility": "unverified",
            "reflective_surfaces": "unverified",
            "moving_objects": "unverified",
        }
        recs.append("Include both floor and ceiling lines and capture doorways from multiple angles.")

    severe_count = sum([
        duration_s < 5.0,
        blurry_frac > 0.65,
        float(np.mean(brightness_vals)) < 25.0,
        weak_overlap_frac > 0.70,
    ])
    if severe_count >= 2:
        state = "additional_capture_recommended"
    elif warnings:
        state = "usable_with_warnings"
    else:
        state = "ready_for_reconstruction"

    return {
        "video_path": str(path),
        "state": state,
        "allow_proceed": True,  # Never arbitrarily block users from proceeding with warnings
        "warnings": warnings,
        "recommendations": list(dict.fromkeys(recs)),
        "metrics": {
            "width": width,
            "height": height,
            "fps": round(fps, 2),
            "duration_s": round(duration_s, 2),
            "sampled_frames": len(timeline),
            "median_sharpness": round(float(np.median(sharpness_vals)), 2),
            "blurry_fraction": round(blurry_frac, 4),
            "mean_brightness": round(float(np.mean(brightness_vals)), 2),
            "lighting_std": round(lighting_std, 2),
            "mean_features": round(float(np.mean(feature_counts)), 1),
            "weak_overlap_fraction": round(weak_overlap_frac, 4),
            "repeat_fraction": round(repeat_frac, 4),
            "fast_motion_fraction": round(fast_motion_frac, 4),
            "low_parallax_fraction": round(low_parallax_frac, 4),
        },
        "semantic_checks": sem_checks,
        "problematic_timestamps_s": [t["timestamp_s"] for t in timeline if t["issues"]],
        "timeline": timeline,
    }

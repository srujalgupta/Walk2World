"""Tests for CPU video capture assistant (Phase 3) and keyframe selection v2 (Phase 4)."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from src.capture_assistant import assess_capture_quality
from src.capture_motion import best_sequence_v2, describe


def _write_synthetic_video(path: Path, *, frames: int = 30, dark: bool = False) -> Path:
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, 10.0, (320, 240))
    rng = np.random.default_rng(7)
    base = np.full((240, 320, 3), 18 if dark else 140, dtype=np.uint8)
    for i in range(frames):
        frame = base.copy()
        if not dark:
            # Draw moving textured rectangles simulating camera pan across features
            cv2.rectangle(frame, (20 + i * 4, 40), (90 + i * 4, 150), (40, 80, 200), -1)
            cv2.rectangle(frame, (150 - i * 2, 70), (220 - i * 2, 200), (210, 120, 40), -1)
            noise = rng.integers(0, 12, (240, 320, 3), dtype=np.uint8)
            frame = cv2.add(frame, noise)
        writer.write(frame)
    writer.release()
    return path


def test_capture_assistant_marks_dark_short_video_and_leaves_semantics_unverified(tmp_path: Path):
    vid = _write_synthetic_video(tmp_path / "dark.mp4", frames=20, dark=True)
    rep = assess_capture_quality(vid, sample_count=10)
    assert rep["allow_proceed"] is True
    assert rep["state"] in {"usable_with_warnings", "additional_capture_recommended"}
    assert rep["semantic_checks"]["status"] == "unverified"
    assert rep["semantic_checks"]["floor_visibility"] == "unverified"
    assert len(rep["recommendations"]) >= 1
    assert len(rep["timeline"]) >= 3


def test_capture_assistant_analyzes_bright_textured_video(tmp_path: Path):
    vid = _write_synthetic_video(tmp_path / "bright.mp4", frames=30, dark=False)
    rep = assess_capture_quality(vid, sample_count=10, semantic_summary={"floor_visibility": "good", "reflective_surfaces": "none"})
    assert rep["allow_proceed"] is True
    assert rep["semantic_checks"]["status"] == "evaluated"
    assert rep["semantic_checks"]["floor_visibility"] == "good"
    assert len(rep["timeline"]) >= 5


def test_best_sequence_v2_prefers_sharp_exposed_diverse_views():
    rng = np.random.default_rng(11)
    def make_cand(shift: int, bright: int, blur: bool):
        img = np.full((180, 240, 3), bright, dtype=np.uint8)
        for k in range(8):
            cv2.rectangle(img, (10 + k * 25 + shift, 20 + (k % 3) * 40), (28 + k * 25 + shift, 55 + (k % 3) * 40), (20, 40, 200), -1)
        if blur:
            img = cv2.GaussianBlur(img, (15, 15), 5)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        return {
            "frame_idx": shift,
            "features": describe(img),
            "sharpness": sharp,
            "brightness": float(np.mean(gray)),
            "richness": sharp * 0.8,
        }

    bins = [
        [make_cand(0, 140, True), make_cand(2, 140, False)],
        [make_cand(18, 140, True), make_cand(20, 140, False)],
        [make_cand(36, 140, False), make_cand(38, 140, True)],
    ]
    sel, _ = best_sequence_v2(bins)
    assert len(sel) == 3
    assert [s["frame_idx"] for s in sel] == [2, 20, 36]

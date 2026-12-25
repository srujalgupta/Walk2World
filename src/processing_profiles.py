"""Configurable processing quality profiles with explicit trade-offs (Phase 15)."""
from __future__ import annotations

from typing import Any

PROCESSING_PROFILES: dict[str, dict[str, Any]] = {
    "fast_preview": {
        "name": "Fast Preview",
        "num_keyframes": 8,
        "max_side": 768,
        "candidates_per_bin": 3,
        "boundary_policy": "evidence_aware",
        "entrance_policy": "evidence_aware",
        "scale_policy": "statistical_fusion",
        "run_triposr": False,
        "tradeoffs": "Fastest runtime and lowest VRAM; coarser wall/opening coverage on large rooms.",
    },
    "balanced": {
        "name": "Balanced Reconstruction",
        "num_keyframes": 16,
        "max_side": 1024,
        "candidates_per_bin": 5,
        "boundary_policy": "evidence_aware",
        "entrance_policy": "evidence_aware",
        "scale_policy": "statistical_fusion",
        "run_triposr": False,
        "tradeoffs": "Recommended default for Tesla T4 (16 GB VRAM); balanced coverage, sharpness, and export speed.",
    },
    "high_quality": {
        "name": "High-Quality Reconstruction",
        "num_keyframes": 24,
        "max_side": 1280,
        "candidates_per_bin": 7,
        "boundary_policy": "evidence_aware",
        "entrance_policy": "evidence_aware",
        "scale_policy": "statistical_fusion",
        "run_triposr": False,
        "tradeoffs": "Best angular coverage and texture detail; higher VRAM and runtime (check free GPU memory before enabling).",
    },
}


def get_processing_profile(name: str = "balanced") -> dict[str, Any]:
    if name not in PROCESSING_PROFILES:
        raise ValueError(f"Unknown processing profile: {name!r}. Valid: {sorted(PROCESSING_PROFILES)}")
    return dict(PROCESSING_PROFILES[name])

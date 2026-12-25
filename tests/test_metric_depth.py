"""Unit tests for modular metric depth provider interface & alignment (Phase 5)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from src.metric_depth import (
    CachedNpzDepthProvider,
    DisabledMetricDepthProvider,
    MetricDepthResult,
    align_metric_depth_to_raw_scale,
)


def test_disabled_provider_fails_loudly_without_downloading():
    p = DisabledMetricDepthProvider()
    with pytest.raises(RuntimeError, match="disabled"):
        p.predict("f0", np.zeros((16, 16, 3), dtype=np.uint8))


def test_cached_npz_provider_and_robust_outlier_rejection(tmp_path: Path):
    f0 = np.full((32, 32), 4.0, dtype=np.float32)
    c0 = np.full((32, 32), 0.9, dtype=np.float32)
    npz = tmp_path / "depths.npz"
    np.savez(npz, frame_000=f0, frame_000__conf=c0)

    prov = CachedNpzDepthProvider(npz, model_id="mock_metric_v1")
    res0 = prov.predict("frame_000", np.zeros((32, 32, 3), dtype=np.uint8))
    assert res0.provider == "cached_npz"
    assert res0.model_id == "mock_metric_v1"

    raw_depths = [
        np.full((32, 32), 1.0, dtype=np.float32),
        np.full((32, 32), 1.0, dtype=np.float32),
        np.full((32, 32), 1.0, dtype=np.float32),
        np.full((32, 32), 1.0, dtype=np.float32),  # outlier frame
    ]
    metric_results = [
        res0,
        MetricDepthResult("frame_001", np.full((32, 32), 4.08, dtype=np.float32), c0, "mock", "mock_v1"),
        MetricDepthResult("frame_002", np.full((32, 32), 3.96, dtype=np.float32), c0, "mock", "mock_v1"),
        MetricDepthResult("frame_003", np.full((32, 32), 9.50, dtype=np.float32), c0, "mock", "mock_v1"),
    ]
    aligned = align_metric_depth_to_raw_scale(raw_depths, metric_results)
    assert aligned["status"] == "aligned_multi_frame"
    assert aligned["inlier_frame_count"] == 3
    assert aligned["rejected_outlier_frames"] == 1
    assert aligned["scale_m_per_unit"] == pytest.approx(4.00, abs=0.05)

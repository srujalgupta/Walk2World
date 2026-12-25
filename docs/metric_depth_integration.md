# Metric Depth Integration Report (Phase 5)

> **No new model weights have been downloaded.** This document records verified
> licensing, Tesla T4 VRAM feasibility, and the modular provider interface
> (`src/metric_depth.py`).

## Candidate Comparison

| Model | Weight License | Commercial Use? | Intrinsics Required? | T4 (16 GB VRAM) Feasibility | Strengths for Walk2World |
| --- | --- | --- | --- | --- | --- |
| **Apple Depth Pro / Depth Pro 2** | Apple Machine Learning Research (AMLR) | **No** (non-commercial research only) | No (estimates focal length natively) | Compatible at batch size 1 (prefer S/B tiers for sequences) | Sharp furniture/corner boundaries; Depth Pro 2 targets temporal consistency |
| **UniDepth V1 / V2** | CC-BY-NC-4.0 | **No** (non-commercial only) | No (infers camera intrinsics) | ViT-S / ViT-B fit comfortably; ViT-L tight at high res | Dense metric depth + intrinsics from uncalibrated smartphone video |
| **Metric3D v2** | Academic / non-commercial research license | **No** (verify repo LICENSE before any commercial use) | Usually yes (canonical camera space) | Compatible at batch size 1 | Strong indoor metric accuracy when focal length / EXIF is known |

**Critical product note**: All three leading open metric depth models currently
restrict weights to **non-commercial research**. Any future commercial
Walk2World release will require either permissively licensed weights or
separate commercial licensing.

## Implemented Modular Interface (`src/metric_depth.py`)

- `MetricDepthResult` (depth map, optional confidence map, provider, model ID,
  model revision, `intrinsics_used`).
- `DisabledMetricDepthProvider` (default — zero changes to VGGT-only pipeline).
- `CachedNpzDepthProvider` (local precomputed `.npz` metric depth maps +
  optional `__conf` confidence arrays; zero downloads).
- `align_metric_depth_to_raw_scale(raw_depths, metric_results)`: per-frame
  confidence-gated median scale ratio + cross-frame MAD outlier rejection so
  reflective/bad frames cannot corrupt the fused global metric scale.
- Verified with synthetic outlier-rejection tests in `tests/test_metric_depth.py`.

## Next Step (Requires User Authorization)

- Authorize one research-only GPU test run (e.g., **UniDepth V2 ViT-B** or
  **Depth Pro**) running sequentially **after** VGGT unloads on Colab T4,
  saving cached `.npz` depth maps for direct CPU comparison against our
  `28–35%` raw-cue spread baseline.

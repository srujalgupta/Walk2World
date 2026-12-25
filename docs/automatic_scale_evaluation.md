# Automatic Scale Estimation & Uncertainty Evaluation (Phases 5 & 6)

## Key Finding: Cue Variance Dominates Estimator Choice

Experimental comparison across 4 robust fusion methods on the cached Tesla T4
predictions (`outputs/realistic_benchmark_20261225/report.json`, zero
ground-truth fed):

| Room | Split | Cues | Raw cue range | `weighted_median` | `huber_m_estimator` | `confidence_weighted_mean` | `multi_hypothesis_mode` | Max method disagreement |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `room_01` (bedroom) | `development` | 5 | **28.2%** | `4.0160` | `4.1094` | `4.1471` | `4.0068` | **3.49%** |
| `room_02` (kitchen) | `regression` | 6 | **34.6%** | `4.3308` | `4.3562` | `4.3557` | `4.3200` | **0.84%** |

**Interpretation**: Switching between weighted median, Huber M-estimation,
confidence-weighted mean, and KDE multi-hypothesis mode changes the estimated
scale by `< 3.5%` (bedroom) and `< 0.9%` (kitchen). The dominant source of
uncertainty is the **28–35% spread across raw monocular/prior cues**, NOT the
choice of fusion rule.

## Prior Distribution Origin Audit

All entries in `PRIOR_DISTRIBUTIONS` (`src/calibration.py`) are explicitly
tagged `origin="heuristic_engineering_prior_unvalidated"`. They represent broad
plausible cross-building ranges (e.g., interior door heights, counter heights,
ceiling heights) — **not** scientifically established population statistics or
universal constants.

## Uncertainty Terminology Audit

| Field | Exact Meaning |
| --- | --- |
| `std_m_per_unit` | Heuristic standard uncertainty in meters per raw model unit |
| `relative_std_uncertainty` | Dimensionless ratio `std_m_per_unit / scale_m_per_unit` (replaces ambiguous "±%" claims) |
| `estimated_interval_low` / `high` | Approximate heuristic range (`scale * (1 ± 1.645 * rel_std)`), **uncalibrated** unless empirically verified on held-out real captures |
| `interval_kind` | `"estimated_uncertainty_interval_uncalibrated"` for Mode A priors; `"calibrated_reference_spread"` only when 2+ physically measured references exist |
| `evidence_quality` | `"strong"` (2+ agreeing measured refs), `"moderate"` (3+ agreeing cue families), or `"weak"` (single cue, conflicting cues, or low-evidence priors) |

Studio (`viewer/diagnostics.mjs`) displays `"Uncalibrated scale ~±X% est. (est. range L–H m/u)"` so users are never misled into treating heuristic bounds as guaranteed confidence intervals.

## Highest-Leverage Future Improvements for Mode A Scale

1. **Metric depth foundation models** (e.g., Depth Pro / UniDepth / Metric3D)
   fused as independent `ScaleCue` inputs once weights are authorized.
2. **Camera intrinsics & EXIF/metadata** (smartphone focal length, FOV, sensor
   size, LiDAR/ARKit depth, visual-inertial odometry when available).
3. **Geometry-aware cue filtering** (rejecting perspective-foreshortened or
   border-clipped openings before prior conversion).
4. **Empirical interval calibration** on held-out real datasets (ARKitScenes /
   ScanNet) before promoting any interval to a calibrated 90% coverage claim.

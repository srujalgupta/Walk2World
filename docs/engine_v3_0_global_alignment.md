# Walk2World Engine V3.0 Alpha — Robust Global Window Alignment

**Module**: `src/multi_room.py` (`align_windows_sim3_robust()`)  
**Backward Compatibility**: Exact Umeyama `align_overlapping_windows_sim3()` preserved unchanged.

## 1. Algorithm

1. **Pre-checks**: shape validation, finiteness, minimum correspondences, global collinearity SVD check (`sv[1]/sv[0]`), and optional coplanarity guard (`require_non_coplanar`).
2. **Weighted RANSAC**: deterministic seed (`seed=42`), 4-point subsets, weighted Umeyama `Sim(3)`, strict reflection rejection (`raw_det < 0` skipped when `reject_reflection=True`), and scale-consistency bounds (`[0.25, 4.0]`).
3. **Huber-like IRLS refinement**: 3 reweighted iterations over inliers minimizing 3D residual error.
4. **Strict acceptance gates (abstention over forced error)**:
   - `inlier_count >= min_inliers`
   - `inlier_ratio >= min_inlier_ratio`
   - `scale` within `[min_scale, max_scale]`
   - non-collinear inlier configuration
   - `rmse_m <= max_rmse_m`
   - proper rotation (`|det(R) - 1.0| <= 1e-4`)

## 2. Diagnostic Payload

Returned for every pair (accepted or rejected): `accepted`, `rejection_reason`, `scale`, `rotation_3x3`, `translation_xyz`, `det_r`, `raw_det_before_fix`, `inlier_count`, `inlier_ratio`, `inlier_indices`, `residual_median_m`, `rmse_m`, `max_error_m`, `condition_number`, `is_collinear`, `is_planar`, `overlap_quality`, and `estimated_uncertainty` (`translation_1sigma_m`, `scale_rel_1sigma`).

## 3. Verified Synthetic Robustness

- Exact zero-error `Sim(3)` preserved (`scale_err < 1e-4`, `RMSE < 1e-4 m`, `det(R) = 1.0`).
- Noisy (`2.5 cm` sigma) & 30% gross-outlier cases accurately recovered.
- Pure reflections, extreme scale jumps, collinear trajectories, planar geometries (when disallowed), weak overlap, and zero overlap are all **cleanly rejected**.

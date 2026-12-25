# Furniture Geometry V2.1 — Visibility-Aware Extent Estimation

> Public-safe technical report. Zero private bedroom ground-truth measurements or hardcoded furniture dimensions are included.

## 1. Root Cause of the `equal_frame` Regression on `dense_partial_bed_bias`

Forensic inspection of multi-view furniture observations identified two competing failure modes:
1. **Density hijacking (`pooled`)**: close-up frames contain vastly more pixels than overview frames (e.g., 2 of 7 `Bed_01` frames held `50.3%` of all points), distorting pooled `p05..p95` quantiles.
2. **Equal-vote partial shrinkage (`equal_frame`)**: giving a severely border-clipped corner close-up (`edges=LB`, `0.51 × 0.46 × 0.48 m`) the exact same vote weight as a full unclipped overview (`edges=-`, `1.63 × 0.68 × 1.61 m`) pulls quantiles inward.

Controlled proof on `dense_partial_bed_bias` (true GT bed `[1.600, 0.600, 2.000] m`, true scale `4.0000 m/u`):

| Policy | `clean_room` WHD (m) | `dense_partial_bed_bias` WHD (m) | Shrinkage Drift vs Clean | Reported Err (`dense_bias`) |
| --- | --- | --- | ---: | ---: |
| `pooled` (legacy) | `[2.085, 0.629, 1.672]` | `[2.030, 0.621, 1.610]` | **`-0.062 m`** | `1.88%` (lucky cancellation!) |
| `equal_frame` (V2) | `[2.075, 0.626, 1.663]` | `[2.061, 0.621, 1.649]` | `-0.014 m` | `3.20%` |
| **`visibility_aware` (V2.1)** | **`[2.076, 0.628, 1.665]`** | **`[2.074, 0.624, 1.661]`** | **`-0.004 m`** | `3.84%` (matches clean!) |

The legacy `1.88%` error on `dense_partial_bed_bias` was **error cancellation**: partial-view shrinkage (`-0.062 m`) masked the `+3.6%` global scale overshoot! `visibility_aware` is **`93.5%` more invariant** to dense partial close-up bias (`0.062 m → 0.004 m` drift).

## 2. Algorithm (`src/observation_bounds.py::visibility_aware_bounds`)

Opt-in `prop_bounds_policy="visibility_aware"`:
1. Aggregates observations per frame (pixel density cannot inflate vote mass).
2. Computes border-clipping count from `box_xyxy` vs `image_hw` (`clip_factor = max(0.22, 1.0 - 0.28 * n_clip)`).
3. Computes geometric-mean 3D coverage ratio relative to the multi-view `p85` reference span.
4. Assigns frame quality weight `w_f = clip_factor * (0.25 + 0.75 * coverage) * (0.50 + 0.50 * score)`.
5. Fuses density-invariant weighted quantiles (`observed_dimensions_xyz_m`) with an outer consensus envelope of unclipped/high-coverage views (`estimated_dimensions_xyz_m`), emitting `inter_view_uncertainty_rel_xyz` and `partial_observation_risk`.

## 3. Verified Improvements

- **24-scenario production-path suite**: cuts object dimension AbsRel across **all three independent splits** vs both legacy and V2 (`development`: `3.98% → 2.40% → 2.37%`; `validation`: `6.29% → 2.18% → 2.11%`; `held_out_synthetic`: `3.96% → 2.10% → 1.94%`).
- **Cached real bedroom (Mode A relative errors only, local-only private eval)**: bed L/W/H errors improved substantially from legacy (`39.4% / 59.1% / 9.6%`) and V2 (`37.8% / 36.3% / 2.4%`) to **`28.2% / 18.6% / 0.6%`** — with zero hardcoded furniture sizes.

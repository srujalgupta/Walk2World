# Reconstruction Engine V2 — Controlled Ablation Report

> Zero private bedroom measurements are included in this public report.

## Experimental Modules Added (All Opt-In, Legacy Defaults Preserved)

1. **`ceiling_policy="plane_filtered"`** ([ceiling_estimation.py](../src/ceiling_estimation.py)):
   per-observation SVD plane fitting + horizontality gating (`|n_y| >= 0.85`)
   rejecting wall-contaminated or tilted ceiling masks before upper-consensus
   estimation.
2. **`boundary_policy="v2_doorway_aware"`** ([boundary_estimation.py](../src/boundary_estimation.py)):
   requires corroborated floor/occupancy evidence (`occ_mean >= 0.50` or
   `floor_frac >= 0.22`) for camera-free core cells and disables promoting
   sparse `cams=[]` opening-ray hallway cells into the room floor polygon.
3. **`prop_bounds_policy="equal_frame"`** ([observation_bounds.py](../src/observation_bounds.py)):
   existing opt-in equal-frame quantile estimator preventing dense close-up
   frames from dominating pooled percentiles.
4. **Production-path synthetic point-cloud benchmark** ([production_path_bench.py](../src/evaluation/production_path_bench.py)):
   executes real `reconstruct_scene(...)` end-to-end on synthetic `vggt_out.npz`,
   `masks.npz`, and `detections.json`.

## Public-Safe Controlled Ablation Results (`outputs/engine_v2_ablation_20261225/public_ablation.json`)

### A. Production-Path Synthetic Point Clouds (`room_dim / ceil / obj / doors`)

| Variant | `clean_room` | `tilted_ceiling_masks` | `dense_partial_bed_bias` | `outlier_camera` |
| --- | --- | --- | --- | --- |
| `baseline_legacy` | 10.43% / 6.69% / 4.53% / 1D | 3.15% / 6.60% / 4.53% / 1D | 7.69% / 6.70% / 1.88% / 1D | 7.65% / 6.78% / 4.53% / 1D |
| `ea_boundary_stat_scale` | 8.08% / 6.18% / 4.01% / 1D | 5.15% / 6.07% / 4.01% / 1D | 7.69% / 6.19% / 1.41% / 1D | 5.65% / 6.26% / 4.01% / 1D |
| `plus_ceiling_v2` | 8.08% / **3.75%** / 4.01% / 1D | 5.15% / **3.72%** / 4.01% / 1D | 7.69% / **3.74%** / 1.41% / 1D | 5.65% / **3.74%** / 4.01% / 1D |
| `plus_frame_balanced` | 8.08% / 6.18% / 4.01% / 1D | 5.15% / 6.07% / 4.01% / 1D | 7.69% / 6.19% / 3.20% / 1D | 5.65% / 6.26% / 4.01% / 1D |
| `plus_boundary_v2` | 8.08% / 6.18% / 4.01% / 1D | 5.15% / 6.07% / 4.01% / 1D | 7.69% / 6.19% / 1.41% / 1D | 5.65% / 6.26% / 4.01% / 1D |
| `combined_v2` | 8.08% / **3.75%** / 4.01% / 1D | 5.15% / **3.72%** / 4.01% / 1D | 7.69% / **3.74%** / 3.20% / 1D | 5.65% / **3.74%** / 4.01% / 1D |

**Finding**: `ceiling_policy="plane_filtered"` reduced ceiling error by **~44%**
(`6.7% → 3.7%`) across all four real-pipeline synthetic scenarios with zero
critical errors.

### B. `room_02` Kitchen Regression (Cached Real T4 Predictions)

| Variant | Scale (m/u) | Area (m²) | Ceiling (m) | Walls / Doors / Wins / Props | Critical errors | Runtime (s) |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| `baseline_legacy` | 4.0315 | 19.6225 | 2.870 | 6 / 1 / 1 / 17 | 0 | 3.84 |
| `ea_boundary_stat_scale` | 4.3308 | 22.9827 | 3.083 | 6 / 1 / 1 / 17 | 0 | 4.07 |
| `plus_ceiling_v2` | 4.3182 | 22.9862 | **2.692** | 6 / 1 / 1 / 17 | 0 | 4.05 |
| `plus_boundary_v2` | 4.3308 | 22.9827 | 3.083 | 6 / 1 / 1 / 17 | 0 | 4.02 |
| `combined_v2` | 4.3182 | 22.9862 | **2.692** | 6 / 1 / 1 / 17 | 0 | 4.88 |

`room_02` retains all 6 walls, 1 door, 1 window, and 17 props with zero critical
errors across every variant.

### C. Known Trade-Off & Next Target

- `boundary_policy="v2_doorway_aware"` eliminates sparse `cams=[]` hallway
  expansion (cutting elongation error substantially on local private eval),
  but currently drops a distant entrance door cluster when the wall retracts
  past the opening-to-wall association threshold.
- **Next engineering priority**: decouple doorway portal anchoring from floor
  cell promotion so supported entrances remain attached to the room boundary
  without pulling outer walls outward.

# Walk2World Engine V2.8.1 — Metric Scale, Coordinate Transform & Dimension Audit

**Date**: 2027-01-02  
**Engine**: Opt-in `relation_policy="v2_8_1_clean"` (`engine_version="2.8.1"`)  
**Evidence files (local gitignored)**: `metric_scale_audit.json`, `coordinate_transform_trace.json`, `dimension_error_breakdown.json`  
**Constraint**: Mode A uses statistical priors only; **zero** private tape measurements enter automatic reconstruction or appear in this public document.

## 1. End-to-End Coordinate Transform Ledger

All four authorized rooms share the identical right-handed `+Y`-up metric convention:

`p_metric = (p_raw @ r_total.T - [0, floor_y_raw, 0]) * scale_meters_per_unit`

| Room | Orig H×W | VGGT H×W | Preprocess Mode | `floor_y_raw` | `scale_meters_per_unit` | Floor Tilt Corrected (°) | Manhattan Yaw (°) |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| `room_01` | `850×478` | `518×518` | `pad` | `−0.40795` | `4.01604` | `11.57` | `3.36` |
| `room_02` | `850×478` | `518×518` | `pad` | `−0.43766` | `4.31823` | `18.74` | `−0.96` |
| `friend_bedroom_01` | `1024×576` | `518×518` | `pad` | `−0.56535` | `2.80686` | `10.55` | `2.30` |
| `friend_bedroom_02` | `1024×576` | `518×518` | `pad` | `−0.46997` | `2.92409` | `11.06` | `−10.84` |

Confirmed checks:

- No double-scaling, unit mismatch (metres throughout), or non-uniform resizing (`pad` preserves aspect ratio into `518×518`).
- Both original (`850×478`) and external (`1024×576`) recordings share identical right-handed `+Y`-up matrix-row multiplication semantics.
- Structure and props receive the same `scale_meters_per_unit` factor before metric clamping, assembly alignment, and GLB export.

## 2. Mode A Statistical Scale Uncertainty

| Room | Policy / Status | Confidence | Cues | Outlier Cues | `uncertainty_rel_1sigma` | 90% CI (`meters_per_unit`) |
| --- | --- | --- | ---: | --- | ---: | --- |
| `room_01` | `statistical_fusion:multi_cue_consistent` | `low` | `5` | `[]` | `12.02%` | `[3.2220, 4.8101]` |
| `room_02` | `statistical_fusion:multi_cue_consistent` | `medium` | `6` | `[]` | `7.52%` | `[3.7840, 4.8525]` |
| `friend_bedroom_01` | `statistical_fusion:multi_cue_consistent` | `medium` | `6` | `["door_2"]` | `8.30%` | `[2.4235, 3.1902]` |
| `friend_bedroom_02` | `statistical_fusion:multi_cue_consistent` | `medium` | `5` | `[]` | `6.90%` | `[2.5924, 3.2558]` |

Honest limitations:

- Monocular smartphone video lacks hardware depth-sensor calibration; absolute scale remains uncertain (`±6.9%` to `±12.0%` `1σ`) without optional user calibration (Mode B/C).
- `room_01` carries **`low`** scale confidence (`12.02%` `1σ`, `[3.222, 4.810]` 90% CI), confirming that remaining span/proportion variance cannot be claimed as sensor-grade precision.
- `friend_bedroom_01` robustly rejected `1` outlier cue (`door_2`) during statistical fusion.

## 3. Reconstructed Room & Bed Dimensions (Mode A Only)

| Room | Floor Area (m²) | Room Spans (m) | Ceiling (m) | Bed Observed W×H×D (m) | Bed Final W×H×D (m) | Private GT Available Locally |
| --- | ---: | --- | ---: | --- | --- | --- |
| `room_01` | `14.8516` | `3.279 × 5.534` | `2.496` | `1.292 × 0.613 × 1.313` | `1.497 × 0.613 × 1.620` | `true` (kept gitignored) |
| `room_02` | `22.9862` | `5.364 × 5.871` | `2.692` | — | — | `false` |
| `friend_bedroom_01` | `13.0121` | `3.897 × 3.339` | `2.760` | `1.904 × 0.583 × 1.161` | `2.001 × 0.583 × 1.618` | `false` |
| `friend_bedroom_02` | `9.8539` | `2.992 × 4.830` | `2.594` | `1.088 × 0.550 × 1.158` | `1.226 × 0.550 × 1.286` | `false` |

Key observation: **bed-length truncation remains an open generalizable limitation** on `friend_bedroom_02` (`1.226 × 1.286 m`) and partly `friend_bedroom_01` (`2.001 × 1.618 m`), because multi-view point clouds only cover visible bed surfaces and V2.8.1 deliberately refuses to hallucinate unseen furniture extent using hardcoded standard mattress sizes.

## 4. Mode Separation

- **Mode A (Automatic)**: statistical prior fusion only; zero private measurements.
- **Mode B / C (Assisted / Precision)**: unchanged and strictly separated from Mode A outputs; no private measurement-corrected results are reported as automatic accuracy.

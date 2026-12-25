# Phase 2 & 4: Controlled bedroom scale/area decomposition & east-door consistency (2026-12-25)

Base: `e91731b` on `checkpoint/colab-validation-20261223` (CI `51730215870` passed).
Kind: Read-only CPU controlled factorial on recovered Tesla T4 inference predictions.

## 1. Controlled 2×2+2 factorial (`room_01`)

| Case | Boundary | Exclusions | Scale (`m/u`) | Area (m²) | Raw Area (`u²`) | W × D (m) | Walls | Doors |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: | --- |
| `fresh_legacy` | `legacy` | none | 4.0357 | 14.997 | 0.9208 | 3.295 × 5.561 | 6 | 0 |
| `fresh_ea` (pre-fix) | `evidence_aware` | none | 4.0357 | 17.140 | 1.0524 | 3.295 × 6.416 | 8 | 1 |
| `calib_legacy` | `legacy` | `EXCL_R1` | 4.7240 | 14.506 | 0.6500 | 2.940 × 4.934 | 4 | 1 |
| `calib_ea` | `evidence_aware` | `EXCL_R1` | 4.7240 | 23.418 | 1.0494 | 3.852 × 7.479 | 8 | 2 |
| `calib_ea_at_fresh_scale` | `evidence_aware` | `EXCL_R1` (fixed `4.0357`) | 4.0357 | 17.140 | 1.0524 | 3.295 × 6.416 | 8 | 1 |
| `fresh_ea_at_calib_scale` | `evidence_aware` | none (fixed `4.7240`) | 4.7240 | 23.418 | 1.0494 | 3.852 × 7.479 | 8 | 2 |

### Exact factor attribution

1. **`calib_legacy` (`14.5060 m²`) → `calib_ea` (`23.4183 m²`, `+61.44%`, `+8.9123 m²`)**:
   - **Metric scale contribution:** **`0.00 m²` (0%)** — identical `scale = 4.7240`.
   - **100% from 3 recovered boundary cells:**
     - `(0,1)`: `+4.6072 m²` (`borderline_camera_accepted`, cameras `0..3`, `occ_mean = 33.60%`).
     - `(0,2)`: `+2.8732 m²` (`borderline_opening_ray_accepted`, `frame_000:0` / `frame_001:0`, `occ_mean = 34.29%`).
     - `(1,1)`: `+1.4301 m²` (`core_accepted`, `0 cameras`, `occ_mean = 41.88%` — point cloud reveals curved wall/mirror reflection arc adjacent to `Mir`).
2. **`fresh_ea` (`17.140 m²`) vs `calib_ea` (`23.418 m²`)**:
   - **Raw pre-scale area is nearly identical:** `1.0524 u²` vs `1.0494 u²` (`0.28%` difference).
   - **Pure metric scale ratio:** `4.7240 / 4.0357 = 1.1705×` linear → **`1.3702×` area (`+37.02%`)**.
   - Local overlay comparing raw VGGT point cloud, camera path, legacy vs evidence-aware polygons, and rescaled fresh EA saved under `outputs/scale_area_audit_20261225/scale_area_overlay.png`.

No historical area (`9.94`, `14.51`, `15.00`, `17.14`, `23.42 m²`) is assumed physically correct. No automatic 20% scale reduction was applied.

## 2. Phase 4: Exact cause of 2-door vs 1-door east gap

`frame_009:4` and `frame_010:7` sit **`0.006 m` (6 mm)** from `Wall_07` in `fresh_ea`, with valid height (`1.41–1.56 m`), score (`0.404–0.487`), and 2 supporting frames. Both boxes are **clipped by the right image edge** (`x2 = 477.1–477.3` of `478 px`).
- At `scale = 4.0357`: `cluster_width_m = 0.407 m` → rejected by `raw_w < 0.45 m` (`narrow_projected_span`).
- At `scale = 4.7240`: `cluster_width_m = 0.476 m` → accepted as `Door_02`.

### General border-truncation fix (`src/scene_reconstructor.py`, opt-in `entrance_policy="evidence_aware"`)

When **all** member boxes of a multi-view (`>= 2` frames), high-confidence (`score >= 0.40`), wall-aligned (`dist <= 0.15 m`), tall (`height >= 1.30 m`) door cluster are clipped by a left/right frame edge (`x1 <= 4` or `x2 >= W - 4`), allow visible span down to `0.36 m`.

Result after fix (no exclusions required!):
- `room_01_fresh_ea`: **`0 -> 2` doors** (`Door_01` entrance `0.75 × 2.048 m`, `Door_02` east `0.75 × 1.95 m`), `17.140 m²`.
- `room_01_calib_ea`: **`2` doors** (`Door_01` entrance `0.865 × 2.15 m`, `Door_02` east `0.75 × 1.95 m`), `23.418 m²`.
- `room_02_kitchen_ea`: **100% invariant** (`19.623 m²`, 6 walls, 1 door / 1 window, 17 props).

## 3. Phase 3: Multi-cue robust metric calibration (`src/calibration.py`)

Added standalone, unit-tested module implementing:
- `weighted_median(values, weights)` with exact tie handling.
- `deduplicate_correlated_cues`: merges correlated observations of the same object/kind (`relative_tol = 8%`) with capped combined weight so 5 frames of one door cannot outvote independent ceiling/counter cues.
- `estimate_robust_scale`: weighted median + MAD outlier flagging (`>= 3` independent cues) + IQR/range conflict detection + explicit `physically_measured` flag.
- `calibrate_from_references`: multi-reference manual calibration from 1+ user-measured lengths (door width/height, room L/W, arbitrary distance), reporting per-reference residuals (`error_m`, `relative_error`).

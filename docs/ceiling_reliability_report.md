# Ceiling Reliability Report (Engine V2.1)

> Public-safe technical report. Zero private bedroom ground-truth measurements are included.

## 1. Source-Evidence Explanation of the Kitchen Ceiling Change (`3.083 m → 2.692 m`)

Per-observation SVD plane analysis on cached real T4 predictions explains BOTH rooms clearly:

### `room_01` (Bedroom)
- **`15` ceiling detections**: `10` flat horizontal planes (`|n_y| >= 0.85`, normal dispersion **`5.727°`** across `8` views), **`5` rejected** non-horizontal wall-bleed masks:
  - `f01:1`: `|n_y| = 0.080` (`85.4°` vertical wall!)
  - `f09:8`: `|n_y| = 0.174` (`80.0°` vertical wall!)
  - `f10:14`: `|n_y| = 0.170` (`80.2°` vertical wall!)
  - `f15:11`: `|n_y| = 0.070` (`86.0°` vertical wall!)
  - `f14:6`: `|n_y| = 0.574` (`55.0°` tilted bleed!)
- Result: `ceiling_type="flat"`, `confidence="high"`, `wall_upper_minus_ceiling_raw = -0.0265` (true ceiling planes sit above wall tops).

### `room_02` (Kitchen)
- **`6` ceiling detections**: **all `6` are flat horizontal planes** (`|n_y| = 0.926..1.000`, `1.7°..22.2°`, dispersion **`7.421°`** across `6` views), `0` rejected.
- Plane `p85` heights range from `2.14 m` to `2.47 m` (at `scale=4.3182`).
- **Why legacy jumped to `3.083 m`**: `ceiling_policy="legacy"` added hardcoded raw-unit padding (`wall_top p90 + 0.02 u` = `+8.7 cm`, plus `high_storage_tops + 0.015 u`), inflating the ceiling **`+0.39 m`** above the `plane_filtered` estimate (`2.692 m`) and `+0.61 m` above the highest horizontal ceiling plane!
- Note: `2.692 m` is *not* physically survey-verified without tape measurement; we explicitly separate semantic invariance (`6W / 1D / 1W / 17P` unchanged) from vertical geometry changes (`3.083 m → 2.692 m`).

## 2. Sloped-Ceiling Support (Engine V2.1)

`src/ceiling_estimation.py` adds `_detect_sloped_ceiling_consensus(...)`:
- Rejects isolated vertical wall bleed (`|n_y| < 0.45`) and inconsistent tilts.
- Accepts genuine vaulted / sloped ceilings when `>= 2` independent views share a consistent tilted normal (`0.45 <= |n_y| < 0.85`, angular dispersion `<= 14°`).
- Reports `ceiling_type` (`flat`, `sloped_or_vaulted`, `unobserved_fallback`), `confidence` (`high`, `medium`, `low`), `normal_dispersion_deg`, `accepted_ceiling_views`, and `wall_upper_minus_ceiling_raw`.

## 3. Verified Results

- Unit test `test_sloped_ceiling_consensus_accepted_while_random_wall_rejected`: passed.
- Production-path synthetic ablation (`tilted_ceiling_masks`, `clean_room`, `dense_partial_bed_bias`, `outlier_camera`): cuts ceiling error **`~44%`** (`6.70% → 3.74%`).
- `room_02` kitchen regression: semantic structure unchanged (`6` walls, `1` door, `1` window, `17` props, `0` critical errors).

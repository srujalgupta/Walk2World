# Controlled occupancy sensitivity and evidence-aware boundary estimation

Date: 2026-12-25  
Base commit: `fb68e3c` on `checkpoint/colab-validation-20261223` (GitHub CI `51726077241` passed).  
Kind: Read-only CPU experiments on recovered Tesla T4 inference predictions (no GPU allocation, no weight downloads, no modification of archived outputs).

## 1. Controlled occupancy-threshold sensitivity (33% to 37%)

All parameters other than the rectilinear cell acceptance threshold were held identical.
Outputs saved locally under `outputs/occupancy_sensitivity_20261225/` (JSON report + PNG overlays for both rooms).

### Bedroom (`room_01`, calibration variant baseline)

Wall-line grid (`res = 0.22 m`, `offset = (0, 0)`):
- `x_lines`: `[-1.424, 1.5156, 2.428]`
- `z_lines`: `[-5.138, -0.2037, 1.3636, 2.341]`

| Cell `(i,j)` | Area (m²) | Occupancy | Floor% | Prop% | Ray≥2% | Cameras | Baseline 35% |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `(0,0)` | 14.505 | **83.23%** | 33.9% | 28.3% | 72.4% | `[4..14]` (11) | Accepted |
| `(0,1)` | 4.607 | **34.82%** | 2.7% | 7.1% | 27.7% | `[0,1,2,3]` (4) | **Rejected (−0.18%)** |
| `(0,2)` | 2.873 | **38.10%** | 10.7% | 0.0% | 29.8% | `[]` | Passed, then dropped as disconnected |
| `(1,0)` | 4.502 | 19.13% | 10.4% | 4.3% | 14.8% | `[]` | Rejected |
| `(1,1)` | 1.430 | 35.00% | 25.0% | 2.5% | 20.0% | `[]` | Passed, then dropped as disconnected |
| `(1,2)` | 0.892 | 0.00% | 0.0% | 0.0% | 0.0% | `[]` | Rejected |

Threshold sweep (`room_01`, calibration variant):

| Threshold | Area (m²) | W × D (m) | Walls | D/W | Outside Cams | Path Out (m) | Warnings | Collisions | Outside Props | Reachable (m²) | Entrance Dist (m) |
| --- | ---: | --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 33.0%–34.8% | 23.418 | 3.852 × 7.479 | 8 | 1/0 | `[15]` | 1.651 | 7 | 0 | 1 | 9.374 | **0.137** (`Wall_02`) |
| 34.9%–37.0% | 14.506 | 2.940 × 4.934 | 4 | 1/0 | `[0,1,2,3,15]` | 3.150 | 7 | 1 | 0 | 3.668 | **2.408** (`Wall_North`) |

Critical insight: cell `(0,1)` at **34.82%** does not merely exclude cameras 0–3; it **disconnects** cell `(0,2)` (which already passed at **38.10%** and contains the actual closed entrance door `frame_000:0` / `frame_001:0`).

At `34.8%`, `frame_000:0` and `frame_001:0` **pass wall association** (`0.137 m` from `Wall_02`) and advance to the next exact failure gate: `stage=3d_filter`, `reason=storage_conflict_review` (due to `Wardrobe_02`, a 7.2 cm thin duplicate detection of the closed entrance door itself).

### Kitchen (`room_02`, invariant across all settings)

| Cell `(i,j)` | Area (m²) | Occupancy | Floor% | Prop% | Ray≥2% | Cameras | Baseline 35% |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `(0,0)` | 7.621 | 2.78% | 0.0% | 2.8% | 0.0% | `[]` | Rejected |
| `(0,1)` | 5.988 | 85.61% | 46.2% | 35.6% | 43.2% | `[]` | Accepted |
| `(1,0)` | 7.635 | 46.67% | 33.8% | 3.6% | 15.4% | `[0,1,2,3,4]` | Accepted |
| `(1,1)` | 5.999 | 93.71% | 56.6% | 61.5% | 79.7% | `[5..15]` | Accepted |

Across all thresholds (33%–37%), kitchen stays exactly `19.623 m²`, `5.045 × 5.400 m`, 6 walls, 1 door / 1 window, 17 props, 0 outside cameras, `0.000 m` path outside, `7.349 m²` reachable, 14 warnings (0 critical).

## 2. Grid resolution & origin-offset sensitivity (`room_01`)

| Setting | `(0,0)` Core | `(0,1)` Cams 0–3 | `(0,2)` Entrance | `(1,1)` East bump |
| --- | ---: | ---: | ---: | ---: |
| `res = 0.15 m` | 78.82% | 27.27% (FAIL) | 30.63% (FAIL) | — |
| `res = 0.20 m` | 80.05% | 30.56% (FAIL) | 35.00% (PASS) | — |
| `res = 0.22 m` (baseline) | 83.23% | 34.82% (FAIL) | 38.10% (PASS) | 35.00% (PASS) |
| `res = 0.25 m` | 85.42% | 41.67% (PASS) | 35.42% (PASS) | 35.00% (PASS) |
| `res = 0.30 m` | 79.80% | 37.88% (PASS) | 38.64% (PASS) | 37.50% (PASS) |
| `res = 0.40 m` | 86.54% | 62.50% (PASS) | 54.17% (PASS) | 60.00% (PASS) |
| `offset = (0.055, 0.000)` | 83.85% | **41.96% (PASS)** | **34.52% (FAIL)** | 35.00% (PASS) |
| `offset = (0.110, 0.000)` | 79.71% | **39.17% (PASS)** | **33.33% (FAIL)** | **32.50% (FAIL)** |
| `offset = (0.110, 0.110)` | 76.39% | 31.67% (FAIL) | 33.33% (FAIL) | 25.00% (FAIL) |

Shifting the arbitrary grid origin by **5.5 cm** flips multiple cells across the 35% cutoff. This proves a single-grid hard threshold is overly fragile.

## 3. Independent camera 15 investigation

- `room_01` cameras `0..14`: adjacent step `0.052..1.714 m`, nearest neighbor `0.052..0.526 m`, all inside `outer_bounds`.
- `room_01` **camera 15**: `xyz = [-3.0569, 1.7751, -0.6745]`, forward yaw `+62.2°`, **step from frame 14 = `3.950 m`**, **nearest other camera = `2.192 m`** (>4× any other frame), `inside_outer_bounds = False`.
- Visual inspection of `frame_015.jpg` confirms the camera is standing **inside the bedroom doorway looking out into the dark hallway/living room** (with the open dark striped entrance door on the right).
- Conclusion: **Camera 15 is a VGGT pose outlier / re-entry jump**, NOT genuine room geometry beyond the west wall. It must NOT pull boundaries outward.

## 4. Evidence-aware boundary estimation (`src/boundary_estimation.py`)

Opt-in `boundary_policy="evidence_aware"` (default remains `"legacy"` for strict baseline reproducibility):
- **Robust camera pose outlier filtering** (`filter_camera_pose_outliers`): flags non-finite or statistically isolated jump cameras without hardcoding frame indices (cleanly flags `[15]` in `room_01` and `[]` in `room_02`).
- **2×2 multi-offset occupancy ensemble** (`(0,0), (res/2,0), (0,res/2), (res/2,res/2)`): records `occ_mean`, `occ_std`, `occ_min`, `occ_max`, `margin_to_threshold`.
- **Evidence-gated borderline promotion**: cells with `0.28 <= occ_mean < 0.35` are promoted only if supported by ray/direct geometry AND either `>= 2` inlier cameras or bridging two core cells with `>= 1` inlier camera.
- **4-connected component selection**: retains the component maximizing inlier camera count (tie-broken by area) to block disconnected islands and adjacent-room leakage.

### Before / after comparison (`outputs/boundary_comparison_20261225/comparison.json`)

| Case | Policy | Area (m²) | Walls | D/W | Outside Cams | Path Out (m) | Reachable (m²) | Entrance Dist (m) |
| --- | --- | ---: | ---: | --- | --- | ---: | ---: | ---: |
| `room_01` calib variant | `legacy` | 14.5060 | 4 | 1/0 | `[0,1,2,3,15]` | 3.150 | 3.668 | 2.408 (`Wall_North`) |
| `room_01` calib variant | `evidence_aware` | 20.5459 | 6 | 1/0 | **`[15]`** | **1.651** | **7.199** | 0.840 (`Wall_03`) |
| `room_01` default (no excl) | `legacy` | 14.9966 | 6 | 0/0 | `[15]` | 1.411 | 3.983 | 0.718 (`Wall_03`) |
| `room_01` default (no excl) | `evidence_aware` | 17.1400 | 8 | 0/0 | `[15]` | 1.411 | **5.516** | **0.137** (`Wall_02`) |
| `room_02` kitchen | `legacy` | 19.6225 | 6 | 1/1 | `[]` | 0.000 | 7.349 | N/A |
| `room_02` kitchen | `evidence_aware` | 19.6225 | 6 | 1/1 | `[]` | 0.000 | 7.349 | N/A |

Note: in `room_01` calib variant with `evidence_aware`, cell `(0,2)` fell slightly from `38.10%` to `34.29% ± 3.07%` after excluding outlier camera 15 from occupancy rays. It has 0 cameras standing inside it (cameras 0 and 1 look into it from `(0,1)`), so it remains a clear follow-up candidate for **multi-view architectural-ray support** without lowering thresholds globally.

## 5. Remaining limits

- `evidence_aware` remains **opt-in** until entrance/door-duplicate resolution, multi-view wall-ray support, and physical scale measurements are validated together.
- No physical room survey dimensions exist yet; metric areas remain model estimates.
- Visual overlays and raw JSON remain local under ignored `outputs/`.

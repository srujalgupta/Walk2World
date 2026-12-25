# Scale propagation, furniture duplicate cleanup & 45° door-swing checks (2026-12-25)

Base: `497f2d5` on `checkpoint/colab-validation-20261223` (CI `51729499317` success; `7a96e25` CI `51728688818` success).

## 1. Scale & dimension comparison (`room_01` vs `room_02`)

| Reconstruction | Scale (`m/unit`) | Source | Cam Y median (m) | Area (m²) | Note |
| --- | ---: | --- | ---: | ---: | --- |
| Historical saved bedroom | — | archived | — | 9.94 | Legacy baseline (not ground truth) |
| Fresh GPU default (`legacy`) | 4.0357 | `door_height_2.05m` | ~1.64 | 14.9966 | Matched mirrored-wardrobe `frame_013:3` |
| Calib variant (`legacy`) | 4.7240 | `door_height_2.05m` | **1.918** | 14.5060 | Matched `frame_005:2`/`009:4`/`010:7` |
| Calib variant (`evidence_aware`) | 4.7240 | `door_height_2.05m` | **1.918** | 23.4183 | Both doors recovered (`2.94 × 7.48 m` bounds) |
| Kitchen (`room_02`) | 4.0315 | `multi_cue_scale` | **1.695** | 19.6225 | Stable across all policies & thresholds |

**Key physical plausibility note**: In `room_01` at `scale=4.724`, camera Y height is `1.763–2.021 m` (median `1.918 m`), which is unusually tall for typical handheld phone capture (`~1.3–1.6 m`). If true camera height were ~1.45–1.55 m, the metric scale factor would be ~20% smaller, shortening the `7.48 m` span toward ~5.6–6.0 m. **No physical ground truth is claimed** — these remain inferred estimates.

### Highest-value physical measurements requested from user
1. **Bedroom entrance door clear width and height** (exact metres; resolves `door_height_2.05m` prior bias immediately).
2. **Bedroom back-to-entrance length** (wall-to-wall from closed entrance door to headboard wall).
3. **Bedroom width** (west wall to east wall near the bed).
4. **Optional**: kitchen floor-to-ceiling height and `Door_01` clear width (confirms `multi_cue_scale`).

### Target-dimension validation fix (`src/scene_reconstructor.py`)
`apply_target_room_dimensions` previously silently ignored invalid dimensions (`<= 0.5 m` or non-finite). It now raises `ValueError` explicitly. New regression tests in `tests/test_scale_propagation.py` verify consistent propagation across floor polygon, walls, openings, props, manifest validation, and `prepare_playable` colliders.

## 2. Phantom flat door-duplicate cleanup (`src/scene_reconstructor.py`)

Under opt-in `entrance_policy="evidence_aware"`, unanimous flat door-duplicate storage props (`is_flat_door_duplicate_storage`: observed thickness `< 0.14 m`, `>= 2` frames, 100% same-frame door-dominated with `IoU >= 0.85` and `score_diff >= +0.04`) are removed from the final prop list after structural fitting and logged transparently in `opening_diagnostics.json["suppressed_door_duplicate_props"]`.

- `room_01`: **`Wardrobe_02`** (`7.2 cm` flat duplicate of closed entrance door) cleanly suppressed (`props: 8 -> 7`). Real `Cabinet_01` (39.3 cm), `Wardrobe_01` (39.5 cm), `Bed_01`, `Desk_01`, `Counter_01`, `Tv_01`, and `Appliance_01` preserved.
- `room_02`: **`[]`** (0 props suppressed; all 17 kitchen props including `Cabinet_01` preserved).

## 3. Closed, partially open (`45°`), and fully open (`90°`) door states

Added `door_pose_at_fraction(line, opening, boundary, fraction)` and `"partially_open"` state evaluation (`45°` for hinged doors, `50%` translation for sliders) plus `partial_leaf_intersections` in `src/validation/playability.py`.

| Room / Door | Closed/Initial Reach | Partially Open (45°) Reach | Open (90°) Reach | `partial_leaf_intersections` | `sweep_intersections` |
| --- | ---: | ---: | ---: | --- | --- |
| `room_01` `Door_01` (entrance) | 10.054 m² | 9.592 m² | 9.354 m² (0.232 m thr) | `[]` | `[]` |
| `room_01` `Door_02` (east) | — | — | 0.000 m thr | `["Desk_01", "Counter_01"]` | `["Desk_01", "Counter_01"]` |
| `room_02` `Door_01` (kitchen) | 7.349 m² | 7.234 m² | 7.209 m² (0.117 m thr) | `[]` | `["Cabinet_01"]` |

Insight: in `room_02`, `Cabinet_01` does **not** collide with the `45°` half-open leaf — it touches only the conservative `90°` sweep buffer (`0.065 m`).

## 4. Verification receipts

- **Focused tests**: `39 passed in 2.34 s`, exit `0` (`test_walkability`, `test_playable`, `test_scale_propagation`, `test_opening_evidence`, `test_boundary_estimation`).
- **Full regression suite**: `outputs/test_suite_vcet4f4o/receipt.json` — Python **`241 passed, 2 skipped`** (43.15 s), Node **`9 passed`** (159 ms), six strict saved-GLB exports passed; **all exit `0`**.
- **Original artifact integrity**: **`231/231` matched**, `0` missing, `0` mismatched.
- **Playwright Chromium Studio (`151.0.7922.34`)**: `outputs/webgl_lyyaalis` — `complete: true`, `errors: []` on both Milestone 3 exported rooms (Realistic/Stylized/Greybox load times `0.92–3.24 s`). Screenshots visually inspected.
- **Unity Editor**: checked PATH and standard Program Files paths — not installed; Engine tests remain pending.

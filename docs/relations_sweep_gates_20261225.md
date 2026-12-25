# Phases 5–7, 9, 11, 12: Object relations, full-range door sweeps, quality gates & synthetic suite (2026-12-25)

Base: `2dbf7fe` on `checkpoint/colab-validation-20261223`.

## 1. Phase 5 & 6 — Semantic duplicates & physical support (`src/object_relations.py`)

- `analyze_cross_category_duplicates`: checks compatible cross-category pairs (`desk`/`counter`, `desk`/`table`, `refrigerator`/`wardrobe`, `cabinet`/`bookshelf`, `tv`/`monitor`) using footprint IoU, vertical overlap fraction, elevation delta, volume ratio, and shared supporting-frame overlap. Never merges legitimate repeated-class furniture (`Chair_01` + `Chair_02`).
- `merge_confirmed_duplicates`: preserves full merged provenance under `alternative_semantic_labels`.
- `infer_support_relationships`: classifies `resting_on_floor`, `explicit_link`, `resting_on_prop`, `resting_on_prop_near_edge`, `wall_mounted_candidate`, or `unverified`.

### Real-room results (`outputs/milestone3_experiment_20261225/`)
- **`room_01` (`calib_ea`)**:
  - Cross-category duplicate: **`Desk_01` ↔ `Counter_01`** (`IoU = 0.8767`, `v_ov = 1.0`, `elev_diff = 0.0`, `shared_frames = [2, 9, 10]`, `frame_overlap = 1.0`, `classification = "same_object_multi_label"`).
  - Support: **`Tv_01` → `Bed_01`** (`resting_on_prop_near_edge`, `vertical_gap_m = 0.0`, `horizontal_distance_m = 0.0255 m`); `Appliance_01` → `Wall_07` (`wall_mounted_candidate`).
- **`room_02` (`kitchen_ea`)**:
  - Cross-category duplicates: **`[]`** (0 false merges).
  - Support: `Sink_01`, `Microwave_01`, `Stove_01`, `Appliance_03` (`explicit_link`), `Appliance_02` → `Counter_03` (`resting_on_prop`, `0.027 m`), upper cabinets/shelves/appliance (`wall_mounted_candidate`).

## 2. Phase 7 — Full-range door-swing collision analysis (`src/validation/door_sweep.py`)

Evaluates every door at `1°` resolution (`91` samples for `0°..90°`) or `1%` steps for sliding doors:

| Room / Door | Classification | First Hit (°) | Max Angle (°) | Min Clearance (m) | Physical Blockers | Buffer-Only |
| --- | --- | ---: | ---: | ---: | --- | --- |
| `room_01` `Door_01` (entrance) | **`clear`** | — | **90.0°** | **1.6675** | `[]` | `[]` |
| `room_01` `Door_02` (east, original) | `physically_obstructed` | 20.0° | 19.0° | 0.000 | `["Counter_01", "Desk_01"]` | `[]` |
| `room_01` `Door_02` (east, merged dup) | `physically_obstructed` | 24.0° | 23.0° | 0.000 | `["Desk_01"]` | `[]` |
| `room_02` `Door_01` (kitchen) | **`buffer_warning_only`** | — | **90.0°** | **0.0110** | **`[]`** | `["Cabinet_01"]` |

Key findings:
1. Kitchen `Door_01` has **zero physical leaf collisions** across the entire `0°..90°` arc (`1.1 cm` clearance from `Cabinet_01`); the historical warning came solely from the conservative `0.065 m` sweep buffer.
2. Merging duplicate `Counter_01` into `Desk_01` improves `Door_02`'s max angle only from `19°` to `23°` — the covered mini-fridge itself genuinely sits in front of `Door_02`'s inward swing arc.

## 3. Phase 11 — Automated quality gates (`src/validation/quality_gates.py`)

Nine deterministic gates with distinct non-suppressed statuses (`passed`, `warning`, `failed`, `unverified`, `manual_review_required`):
- `room_01` (`calib_ea` vs `calib_legacy`): `passed` (`floor_geometry`, `opening_retention 1->2`, `object_support`, `export_integrity`), `warning` (`floor_area_drift +61.44%`, `duplicate_objects`, `door_sweep_clearance`), `manual_review_required` (`metric_scale`, `occluded_window_review`).
- `room_02` (`kitchen_ea` vs `kitchen_legacy`): `passed` (`floor_geometry`, `floor_area_drift +0.00%`, `opening_retention`, `duplicate_objects`, `object_support`, `export_integrity`), `warning` (`door_sweep_clearance` buffer-only), `manual_review_required` (`metric_scale`, `occluded_window_review`).

## 4. Phase 9 & 12 — Synthetic suite & Unity static validation

- `tests/test_generalization_suite.py`: deterministic fixtures for L-shaped rooms, empty-quadrant leakage rejection, multi-scale camera outlier detection (`0.5×`, `1.0×`, `2.5×`), legitimate repeated same-class furniture, curtain-only manual review hints, quality-gate opening loss detection, sliding-door full-range sweeps, and multi-scale calibration consistency. (Not a claim of real-world generalization beyond verified captures.)
- `tests/test_unity_package.py`: static CPU checks of `unity/package.json`, `.asmdef` files, required C# Editor/Runtime/Test scripts, and V1 playable fields parsed by `SceneManifestLoader.cs` (`schema_version`, `room_id`, `walls`, `openings`, `gameplay`, `colliders`, `spawn_xyz`, `modes`). **No Unity 6 Editor runtime execution claimed** — Editor not installed locally.

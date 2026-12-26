# Walk2World Engine V2.6.3 + Studio Report

Date: `2026-12-26`
Branch: `checkpoint/colab-validation-20261223` (base `4fcbee8`, CI `51927062336` **success** — 6 consecutive green runs; `main` untouched at `3515e5d`)
Status: **Opt-in Experimental (`relation_policy="v2_6_3_clean"`, `engine_version="2.6.3"`)** — Legacy & V2.0–V2.6.2 preserved untouched.

## 1. Executive Summary

Engine V2.6.3 shifts ~80% of development effort into fundamental reconstruction correctness, physical collision separation, non-destructive furniture assemblies, thin-surface collider consistency, parametric multi-part furniture generation, and multi-ray 3D frustum camera composition across all three authorized development rooms (`room_01`, `room_02`, `friend_bedroom_01`). Locked videos (`friend_bedroom_02.mp4`, `friend_full_house_01.mp4`) remained untouched; zero GPU/Colab runs and zero cache deletions occurred.

## 2. Core Engine & Studio Changes

1. **Non-destructive furniture assemblies & thin-surface colliders (`src/furniture_assemblies.py`)**:
   - `build_furniture_assemblies(...)` groups co-walled stacked/overlapping storage and attached components into editable assemblies (`assembly_id`, `parent_id`, `assembly_role`) **without deleting any entity or observation** (`friend_bedroom_01` `Assembly_01` links `Cabinet_04` + `Cabinet_02` + `Cabinet_05` + `Cabinet_03`; `Assembly_02` links `Cabinet_01` + `Tv_01`).
   - `apply_thin_physical_geometry_v263(...)` preserves `observed_extent_whd_m` while setting physical mirror thickness (`0.355 → 0.045 m`) and mounting overlapping vertical mirrors flush on the **room-facing (+Z) front face** of their host cabinet (`mounted_flush_on_Cabinet_01_front`).
2. **Hierarchical physical relationship & collision engine (`src/physical_relationships.py`)**:
   - Distinguishes raw observed-extent overlap, physical collider overlap, intentional attachments, assembly-member panels, grazing contacts, and unresolved collisions — never hiding genuine collisions (e.g., `room_01` `Appliance_01 × Wardrobe_01 = 0.01531 m³` stays honestly flagged `physical_collision_unresolved`).
3. **Evidence-gated kitchen wall attachment (`src/scene_reconstructor.py::_attach_wall_prop_flush_v263`)**:
   - Caps blind wall-sliding at `0.28 m` and counter depth inflation at `0.72 m`, recording full pre/post `wall_attachment_audit` (`room_02` max shift dropped **`0.678 → 0.400 m`, `−41.0%`**; `Cabinet_04` `0.668 → 0.28 m` slide; `Cabinet_02` `0.532 → 0.28 m` slide).
4. **Floor coverage heatmap & wall evidence (`src/boundary_estimation.py::build_floor_coverage_heatmap`)**:
   - Classifies every grid cell into `observed_free_space`, `confirmed_occupied`, `corroborated_cam_free`, `weak_zero_cam_spur_review`, or `rejected_unobserved`. Proves `room_02`'s L-shape entry leg (`8.525 m²`) is genuinely camera-traversed free space and `room_01`'s `cell(1,1)` holds `Wardrobe_01`.
5. **Parametric multi-part furniture generators (`src/parametric_furniture.py`, `src/room_builder.py`)**:
   - Opt-in (`geometry_source="procedural"`, schema-valid!) multi-part low-poly generators for `bed` (frame, headboard, solid white `mattress_core` skirt + thin top-mapped `bedcover_sheet`, pillows), `wardrobe`/`cabinet` (plinth, carcass, recessed doors, metallic handles), `refrigerator` (freezer/fridge split + handles), `desk`/`table` (overhang top + apron + 4 legs), `chair` (seat, backrest, 4 legs), `counter` (overhanging stone slab, toe-kick, door panels, pulls), and thin framed reflective `mirror`.
6. **20-ray 3D frustum camera composition (`viewer/editor.mjs`, `viewer/index.html`)**:
   - `scoreCameraFrustumComposition` casts a `5×4` ray grid (`-32° .. +10°` vertical pitch so beds, laptops, desks, counters, and floors are visible!) against actual walls, openings, and oriented prop boxes with `1.75 m` foreground occlusion threshold and `assembly_id` deduplication. Exposes `getCameraCompositionReport()`, assembly/thin-surface inspector fields, and `v2_6_3_summary.json` discovery.

## 3. 6-Way Fixed-Denominator Benchmark (Identical Frozen Observation Sets)

| Room | Version | Area (m²) | W/D/Amb/Win/P | Asm | Max WA (m) | Raw Vol (m³) | Phys Vol (m³) | Unres | Fixed Match | mIoU | zIoU | cErr |
|---|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| `room_01` (`n=102`) | Legacy | `14.9966` | `6/0/0/0/9` | `0` | — | `0.45915` | — | — | `34/102` | `0.4840` | `0.1613` | `0.0890` |
| `room_01` (`n=102`) | V2.5–V2.6.2 | `14.8516` | `6/2/0/0/6` | `0` | — | `0.01695` | — | — | `33/102` | `0.5385` | `0.1742` | `0.0699` |
| `room_01` (`n=102`) | **V2.6.3** | **`14.8516`** | **`6/2/0/0/6`** | `0` | `0.0` | `0.01695` | `0.01695` | `1` | **`33/102`** | **`0.5385`** | **`0.1742`** | **`0.0699`** |
| `room_02` (`n=172`) | Legacy | `19.6225` | `6/1/0/1/17` | `0` | — | `0.54322` | — | — | `82/172` | `0.4979` | `0.2374` | `0.0803` |
| `room_02` (`n=172`) | V2.5–V2.6.2 | `22.9862` | `6/1/0/1/15` | `0` | `0.678` | `0.00991` | — | — | `74/172` | `0.4580` | `0.1971` | `0.0842` |
| `room_02` (`n=172`) | **V2.6.3** | **`22.9862`** | **`6/1/0/1/15`** | `0` | **`0.400`** | `0.00991` | `0.00991` | **`0`** | **`71/172`** | **`0.4749`** | `0.1960` | **`0.0778`** |
| `friend_bedroom_01` (`n=143`) | Legacy | `13.5345` | `10/1/0/0/15` | `0` | — | `0.32920` | — | — | `72/143` | `0.4219` | `0.2124` | `0.1140` |
| `friend_bedroom_01` (`n=143`) | V2.5 / V2.6 | `13.0121` | `4/1/0/0/14` | `0` | — | `0.59647` | — | — | `69/143` | `0.4634` | `0.2236` | `0.1081` |
| `friend_bedroom_01` (`n=143`) | V2.6.1 | `13.0121` | `4/1/0/0/11` | `0` | — | `0.32930` | — | — | `61/143` | `0.4701` | `0.2005` | `0.0822` |
| `friend_bedroom_01` (`n=143`) | V2.6.2 | `13.0121` | `4/0/1/0/12` | `0` | `0.159` | `0.51781` | — | — | `57/143` | `0.4884` | `0.1947` | `0.0791` |
| `friend_bedroom_01` (`n=143`) | **V2.6.3** | **`13.0121`** | **`4/0/1/0/12`** | **`2`** | **`0.140`** | **`0.27485`** | **`0.27485`** | **`0`** | **`57/143`** | `0.4626` | `0.1844` | `0.0828` |

*Honest Pass #2 trade-off*: mounting `Tv_01` mirror on the visible **front (+Z)** face of `Cabinet_01` eliminated `Cabinet_01 × Tv_01` interpenetration (`0.24308 → 0.00000 m³`) and made the reflective mirror physically visible in 3D renders, while shifting its 2D projection relative to VGGT's wall-plane mirror depth (`mIoU 0.4855 → 0.4626`).

## 4. Cold vs 3× Warm Repeated Performance (Derivative Texture Cache)

| Room | Cold (s) | Warm Median (s) | Warm Range (s) | Textures Cold → Warm (s) | Speedup | Geom Equiv |
|---|---:|---:|---:|---|---:|---|
| `room_01` | `43.055` | **`27.174`** | `27.097–27.777` | `17.299 → 1.179–1.422` (`14.7×`) | **`−36.9%`** | `true` |
| `room_02` | `51.782` | **`33.576`** | `29.135–34.108` | `26.161 → 1.906–2.136` (`13.7×`) | **`−35.2%`** | `true` |
| `friend_bedroom_01` | `51.839` | **`31.199`** | `30.656–32.459` | `22.476 → 1.505–1.697` (`14.0×`) | **`−39.8%`** | `true` |

*Memory finding*: running 12 back-to-back `run_project` invocations in a single Python process grew RSS from `572.8 → 1233.5 MB` (queued for cache/buffer release investigation in V2.6.4).

## 5. Freeze Recommendation

Keep **Engine V2.6.3 opt-in experimental** — ready for independent review of `engine_v2_6_3_lightweight_review.zip` before authorizing blind reserved validation on `friend_bedroom_02.mp4` or V2.6.4 refinements (`counter_stone` roughness `0.30 → 0.50`, RSS release between batch runs, landmark-weighted bedroom camera facing).

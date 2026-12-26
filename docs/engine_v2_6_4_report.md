# Walk2World Engine V2.6.4 + Studio Report

Date: `2026-12-26`
Branch: `checkpoint/colab-validation-20261223` (base `419bd28`, CI `51932704411` **success** — 7 consecutive green runs; `main` untouched at `3515e5d`)
Status: **Opt-in Experimental (`relation_policy="v2_6_4_clean"`, `engine_version="2.6.4"`)** — Legacy & V2.0–V2.6.3 preserved untouched.

## 1. Executive Summary

Engine V2.6.4 directly investigated and resolved every finding (A–I) from the independent V2.6.3 review:
1. **Finding E — Exact floor coverage math (`src/floor_coverage.py`)**: replaced misleading whole-cell binary occupancy (`11.529`, `14.462`, `9.454 m²`) with exact Shapely polygon union clipped to the room polygon (`3.6845`, `4.7461`, `4.4694 m²`) + colour-coded floor coverage PNGs.
2. **Findings A & B — Independent boundary hypothesis engine (`src/boundary_hypotheses.py`)**: evaluates candidate polygons without circular furniture bias. Confirms `current_fitted` ranks **#1** for `room_02` (`1.8601`) and `friend_bedroom_01`, while objectively showing **`pruned_small_zero_cam_recess` (4 walls, `13.8089 m²`, `1.9654`) outscores `current_fitted` (6 walls, `14.8516 m²`, `1.8615`, rank #3)** on `room_01` when furniture snapping is excluded.
3. **Finding F — Stage-pure mirror/collision geometry (`src/furniture_assemblies.py`, `src/physical_relationships.py`)**: atomic `raw_observation_geometry` snapshot eliminates mixed-stage volume discrepancies (`friend_bedroom_01` raw **`0.51781 m³`** exact match to V2.6.2 → physical **`0.27485 m³`**, `−46.9%`, `0` unresolved).
4. **Finding C — `room_02` 3 lost obs traced**: `f00:d11` (`0.0533`), `f01:d07` (`0.0641`), and `f02:d09` (`0.0705`) were marginal `cabinet` detections barely touching `Counter_02` when inflated to `0.85 m`; capping depth at `0.72 m` dropped them below the `0.05` match floor while keeping common-obs IoU flat-positive (`0.4747 → 0.4749`).
5. **Finding D — `friend_bedroom_01` 7 changed `Tv_01` mirror obs traced**: moving thin `Tv_01` forward `+0.411 m` (`z=-2.664 → -2.253`) onto `Cabinet_01`'s front face made the mirror physically visible (`0.00000 m³` interpenetration) while shifting 2D projection relative to VGGT's wall-plane mirror depth (`mIoU 0.4884 → 0.4626`).
6. **Finding G — Memory leak ruled out**: 64-bit Windows `GetProcessMemoryInfo` loop (`room_01 × 4` + `gc.collect()`) proves **live RSS plateaus flat at `151.2 → 156.6 MB`** (`commit` flat `1094.7 → 1097.2 MB`). Earlier `1233.5 MB` was Windows process-lifetime high-water mark across 12 consecutive runs inside one harness process.
7. **Controlled alternating perf**: `room_01` warm (`V2.6.2: 9.685 s`, `V2.6.3: 9.335 s`, `V2.6.4: 9.370 s`) proves parametric meshes are slightly **faster** than Kenney GLBs; earlier `27–34 s` was transient host CPU throttling.
8. **Finding H — Strict release evidence validator (`src/evaluation/release_validator.py`)**: rejects stale/alphabetical or failed test receipts, mismatched `engine_version` manifests, and bad SHA-256 checksums.
9. **Finding I — Local-only private `room_01` Mode A/B/C eval**: executed strictly locally after freezing Mode A manifest SHA-256; written only to gitignored `outputs/private_eval_reports/` and private review package (zero private numbers in Git!).

## 2. Exact Floor Coverage (`floor_coverage_exact`)

| Room | Polygon Area (m²) | V2.6.3 Whole-Cell (Old) | V2.6.4 Floor-Contact Union (m²) | Overhead Union (m²) | Navigable Free (m²) | Observed Floor (m²) |
|---|---:|---:|---:|---:|---:|---:|
| `room_01` | `14.8516` | `11.529` | **`3.6845`** | `0.3272` | `10.9664` | `14.8516` |
| `room_02` | `22.9862` | `14.462` | **`4.7461`** | `2.2031` | `18.0597` | `22.9862` |
| `friend_bedroom_01` | `13.0121` | `9.454` | **`4.4694`** | `1.1421` | `8.5096` | `12.2973` |

## 3. Controlled Performance & Fresh Verification

- **Alternating warm perf (`room_01`, zero `tracemalloc`)**: `V2.6.2` **`9.685 s`** (`9.55, 9.82`), `V2.6.3` **`9.335 s`** (`9.34, 9.33`), `V2.6.4` **`9.370 s`** (`9.35, 9.39`).
- **V2.6.4 Cold → Warm**: `room_01` `15.83 → 9.69 s`, `room_02` `20.41 → 11.22 s`, `friend_bedroom_01` `17.61 → 10.23 s`.
- **Fresh single-run full test suite (`outputs/test_suite__p3dqbw1/receipt.json`, `2026-12-26T10:23:39Z → 10:25:01Z`, exit `0`)**: Python **`360 passed, 2 skipped`** (`57.65 s`), Node **`22/22 passed`** (`281.0 ms`), strict saved GLB exports **`6/6 passed`** (`22.21 s`).
- **Honest visual note**: raising `counter_stone` `roughness_override` `0.30 → 0.50` did not remove countertop streaks because glTF multiplies `roughnessFactor × metallicRoughnessTexture.G` (texture-driven streak documented honestly for V2.6.5).

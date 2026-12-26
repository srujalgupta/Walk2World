# Walk2World Performance Profiling & Optimization Report

Date: `2026-12-26`
Branch: `checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`)
Hardware: Local CPU workstation (zero GPU / Colab runs).

## 0. Engine V2.6.3 Repeated Cold vs 3× Warm Derivative Texture Cache

Measured in isolated fresh cache namespace (`outputs/engine_v2_6_3_20261226/perf_cold_vs_3x_warm.json`; `cold_warm_geometry_equivalent=true` across all 3 rooms):

| Room | Cold (s) | Warm Median (s) | Warm Min–Max (s) | Warm Stdev (s) | Textures Cold → Warm (s) | Median Speedup | Peak RSS (MB) |
|---|---:|---:|---|---:|---|---:|---:|
| `room_01` | `43.055` | **`27.174`** | `27.097–27.777` | `0.372` | `17.299 → 1.179–1.422` (`14.7×`) | **`−36.9%`** | `572.8 → 746.6` |
| `room_02` | `51.782` | **`33.576`** | `29.135–34.108` | `2.731` | `26.161 → 1.906–2.136` (`13.7×`) | **`−35.2%`** | `746.6 → 1233.5` |
| `friend_bedroom_01` | `51.839` | **`31.199`** | `30.656–32.459` | `0.925` | `22.476 → 1.505–1.697` (`14.0×`) | **`−39.8%`** | `1233.5` |

*Honest note*: running 12 back-to-back full `run_project` invocations inside one Python process retained RSS up to `1233.5 MB` (queued for V2.6.4 memory cleanup).

## 1. Stage-Level Profiling Breakdown (Cached Mode A, Engine V2.6.1)

Measured directly via `tracemalloc` + `time.perf_counter()` over identical cached inference dirs (`vggt_out.npz`, `masks.npz`, `detections.json`, `pointcloud.ply`):

| Room | `reconstruct_scene` (s) | `overlap_audit_v261` (ms) | `evaluate_reprojection` (s) | Peak Python RAM (MB) | Full `run_project` incl. Textures + 3 GLBs (s) |
|---|---:|---:|---:|---:|---:|
| `room_01` | `6.021` | `0.7` | `0.560` | `426.4` | `81.63` |
| `room_02` | `6.025` | `1.6` | `0.344` | `396.0` | `92.62` |
| `friend_bedroom_01` | `6.602` | `1.4` | `0.378` | `427.5` | `89.37` (V2.6) |

## 2. Bottleneck Diagnosis (Measured, Not Guessed)

- **Geometry reconstruction + semantic validation + room ownership + overlap audit + strict 1-to-1 reprojection combined** take only **`6.4–7.0 s` (`~7–8%` of end-to-end runtime)**.
- **Texture extraction (`k=2` clustering, PBR synthesis, crop resizing) + 3-mode GLB export** account for **`~90–92%` (`~75–85 s`)** of full `run_project` wall-clock time.
- **Optimization implemented**: replaced `O(P × O × D)` nested `lifted` scan in V2.6.1 observation enrichment with `O(D)` `(frame_idx, raw_label)` pre-indexing (eliminating repeated linear scans AND fixing the multi-instance matching bug simultaneously).
- **Post-fix measured comparison** (identical inputs, zero quality drift — single-run variance `±0.2 s`):
  - `room_01`: `reconstruct 6.021 → 5.813 s`, `reprojection 0.560 → 0.552 s`, `RAM 426.4 MB` (`6 props, 28 matched, IoU=0.5793` exact match).
  - `room_02`: `reconstruct 6.025 → 6.028 s`, `reprojection 0.344 → 0.337 s`, `RAM 396.0 MB` (`15 props, 61 matched, IoU=0.4756` exact match).
  - `friend_bedroom_01`: `reconstruct 6.602 → 6.641 s`, `reprojection 0.378 → 0.374 s`, `RAM 427.5 MB` (`11 props, 45 matched, IoU=0.5423` exact match).
  *(Honest note: the `O(D)` indexing fix removes quadratic observation scanning AND fixes multi-instance association bugs; end-to-end wall-clock remains dominated by texture extraction + GLB export, not reconstruction geometry.)*

## 4. Measured Cold vs Warm Derivative Texture Cache (Engine V2.6.2, `src/texture_cache.py`)

Strictly separate, atomic, SHA-256-verified derivative texture cache (never touches protected raw inference caches):

| Room | Cold (s) | Warm (s) | Textures Cold → Warm (s) | Overall Speedup | Cache Status |
|---|---:|---:|---|---:|---|
| `room_01` | `19.71` | **`12.71`** | `7.471 → 0.848` (`8.8×`) | **`−35.5%`** | `verified_derivative_cache_hit` |
| `room_02` | `28.80` | **`19.31`** | `11.021 → 1.326` (`8.3×`) | **`−33.0%`** | `verified_derivative_cache_hit` |
| `friend_bedroom_01` | `23.26` | **`15.05`** | `9.153 → 0.949` (`9.6×`) | **`−35.3%`** | `verified_derivative_cache_hit` |

*(Zero quality loss — identical SHA-256 verified textures & GLB geometry!)*

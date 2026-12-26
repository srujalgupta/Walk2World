# Walk2World Performance Profiling & Optimization Report

Date: `2026-12-26`
Branch: `checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`)
Hardware: Local CPU workstation (zero GPU / Colab runs).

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

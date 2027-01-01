# Memory Stability Report — 12-Run Mixed-Room Loop (Engine V2.6.5)

Source artifact: `outputs/engine_v2_6_5_20261226/memory_loop_12run_v265.json`.
Measurement API: 64-bit Windows `psapi.GetProcessMemoryInfo` with explicit `wintypes.HANDLE` `argtypes`/`restype` (no 32-bit pointer truncation).

## 1. Test Protocol

Rotating full V2.6.5 reconstruction + GLB export (`room_01 → room_02 → friend_bedroom_01`) × 4 cycles = **12 consecutive in-process runs** using warm derivative texture caches, calling `gc.collect()` after each run.

Baseline before loop (after the preceding 3-room benchmark in the same Python process):
`rss_mb = 196.55`, `private_mb = 1126.81`, `peak_rss_mb = 1247.56`.

## 2. Per-Run Measurements

| Run | Cycle | Room | Wall (s) | RSS pre-GC (MB) | RSS post-GC (MB) | Private Commit (MB) | Peak RSS (MB) |
|---:|---:|---|---:|---:|---:|---:|---:|
| 1 | 1 | `room_01` | 9.813 | 355.34 | 196.86 | 1122.75 | 1247.56 |
| 2 | 1 | `room_02` | 11.325 | 398.27 | 198.82 | 1124.70 | 1247.56 |
| 3 | 1 | `friend_bedroom_01` | 10.161 | 365.00 | 241.10 | 1164.23 | 1247.56 |
| 4 | 2 | `room_01` | 9.477 | 378.62 | 237.65 | 1162.45 | 1247.56 |
| 5 | 2 | `room_02` | 11.047 | 396.16 | 245.36 | 1168.10 | 1247.56 |
| 6 | 2 | `friend_bedroom_01` | 10.244 | 368.98 | 245.08 | 1167.63 | 1247.56 |
| 7 | 3 | `room_01` | 9.380 | 378.64 | 237.67 | 1160.86 | 1247.56 |
| 8 | 3 | `room_02` | 11.117 | 397.23 | 246.27 | 1171.82 | 1247.56 |
| 9 | 3 | `friend_bedroom_01` | 10.033 | 368.84 | 244.94 | 1164.80 | 1247.56 |
| 10 | 4 | `room_01` | 9.371 | 431.59 | 289.26 | 1208.57 | 1247.56 |
| 11 | 4 | `room_02` | 10.974 | 444.35 | 292.04 | 1211.14 | 1247.56 |
| 12 | 4 | `friend_bedroom_01` | 10.096 | 371.93 | 248.02 | 1170.39 | 1247.56 |

## 3. Honest Assessment

- **Peak RSS completely flat**: `1247.56 MB` across all 12 runs (never grew past the initial benchmark transient).
- **Run 1 → Run 12 post-GC RSS**: `196.86 → 248.02 MB` (`+51.16 MB`), **Private commit**: `1122.75 → 1170.39 MB` (`+47.64 MB`).
- **Plateau behavior**: Cycles 1–3 settled at `237.7–246.3 MB` after `friend_bedroom_01` initialized its cache/allocator arenas; Cycle 4 briefly rose to `289.3–292.0 MB` on runs 10–11 and returned to `248.0 MB` on run 12 (`+6.9 MB` vs Run 3). This indicates allocator arena high-water fluctuation rather than unbounded monotonic leakage, though longer soak testing (e.g., 50+ runs) should verify whether those `+45 MB` transient jumps stay bounded.
- **Runtime stability**: Cycle 4 median wall time was **`10.096 s`** (no slowdown across cycles).

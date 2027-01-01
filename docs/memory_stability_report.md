# Memory Stability Report — 24-Run Mixed-Room Soak (Engine V2.6.5 RC1)

Source artifacts:
- 24-run soak (RC1 final): `outputs/engine_v2_6_5_20261226/memory_loop_24run_v265.json`
- Earlier 12-run loop: `outputs/engine_v2_6_5_20261226/memory_loop_12run_v265.json`

Measurement API: 64-bit Windows `psapi.GetProcessMemoryInfo` (`WorkingSetSize`, `PrivateUsage`, `PeakWorkingSetSize`) + `kernel32.GetProcessHandleCount` with explicit `wintypes.HANDLE` `argtypes`/`restype`.

## 1. 24-Run Mixed-Room Soak Summary (`8 cycles × 3 rooms`, verified warm cache hits)

| Metric | Value | Interpretation |
|---|---:|---|
| Total consecutive in-process runs | `24` | `room_01 → room_02 → friend_bedroom_01` × 8 |
| Run 1 → Run 24 post-GC RSS | `310.36 → 324.90 MB` (`+14.54 MB`) | Single-run allocator arena swing (range `207.2–326.4 MB`) |
| **Early cycles (2–3) median post-GC RSS** | **`256.05 MB`** | Warmed operating baseline |
| **Late cycles (7–8) median post-GC RSS** | **`254.01 MB`** | **`Δ = −2.04 MB` (flat, zero leak)** |
| Max Peak RSS across all 24 runs | **`1424.02 MB`** | Completely flat from run 1 through run 24 |
| **OS File Handle Count (`Run 1 → Run 24`)** | **`404 → 404`** | **`Δ = 0` (zero file/stream handle leak)** |
| Late cycles (7–8) median wall time | `15.8408 s` | Stable throughput (transient host CPU spikes isolated on runs 2–5, 23) |

## 2. Conclusion

No progressive Python resource leak, image-buffer leak, scene-reference accumulation, or OS file-handle leak is present across 24 consecutive mixed-room reconstructions. The `~207–326 MB` post-GC oscillation is consistent with Python/NumPy native allocator arena retention rather than unbounded growth; late-cycle median RSS (`254.01 MB`) is slightly **below** early-cycle median RSS (`256.05 MB`).

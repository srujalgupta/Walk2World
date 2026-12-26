# Memory Stability Report (Engine V2.6.4)

Measured via 64-bit Windows `psapi.GetProcessMemoryInfo` (`wintypes.HANDLE` safe) across 4 consecutive warm `room_01` `run_project` invocations with explicit `gc.collect()` after releasing returned refs:

| Trial | Duration (s) | Live RSS After Run (MB) | Live RSS Post-GC (MB) | Peak RSS (MB) | Commit (MB) |
|---|---:|---:|---:|---:|---:|
| Baseline | — | `112.7` | `112.7` | `112.7` | `1081.1` |
| T1 | `9.80` | `304.4` | **`151.2`** | `571.0` | `1094.7` |
| T2 | `9.32` | `307.7` | **`154.5`** | `582.7` | `1096.8` |
| T3 | `9.64` | `309.0` | **`155.8`** | `585.7` | `1096.5` |
| T4 | `9.58` | `309.5` | **`156.6`** | `587.1` | `1097.2` |

**Conclusion**: **No production memory leak** in `run_project`. Live RSS and commit plateau cleanly (`+0.8 MB/run` allocator slack); earlier `572.8 → 1233.5 MB` was Windows process-lifetime `PeakWorkingSetSize` across 12 back-to-back runs in one benchmark script retaining `vggt`/evaluation dicts.

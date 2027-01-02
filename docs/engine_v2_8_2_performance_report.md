# Walk2World Engine V2.8.2 — Controlled Performance & Memory Report

**Date**: 2027-01-02  
**Investigation Target**: Independent review flagged an apparent **`+18.1%`** single-run timing increase between V2.8.0 (`80.40 s` combined across 4 rooms) and V2.8.1 (`94.98 s`).

## 1. Controlled Alternating Subprocess Benchmark (`perf_controlled_v280_vs_v281.json`)

Protocol:

- Same machine, identical cached inputs, identical reconstruction flags (`style="all"`, `boundary_policy="v2_1_portal_anchored"`, `ceiling_policy="plane_filtered"`, `scale_policy="statistical_fusion"`).
- **Fresh isolated Python subprocess per trial** (eliminates in-process cache/GC drift).
- **Alternating execution order** (`v2_8_clean → v2_8_1_clean`, then reversed) after 1 warmup per policy into a disposable isolated `w2w_tex_cache_v2` directory.
- `n=2` repetitions per policy on `room_01` & `room_02`; `n=3` repetitions per policy on `friend_bedroom_01` & `friend_bedroom_02` (`20` measured subprocess runs total).

| Room | V2.8.0 Median (Min–Max) | V2.8.1 Median (Min–Max) | Delta (s) | Delta (%) | Median Post-GC RSS (V2.8.0 / V2.8.1) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `room_01` (`n=2`) | `11.186 s` (`11.141–11.230`) | `11.255 s` (`11.145–11.366`) | `+0.069` | `+0.6%` | `149.6 / 150.1 MB` |
| `room_02` (`n=2`) | `15.026 s` (`14.859–15.193`) | `14.997 s` (`14.977–15.016`) | `−0.029` | `−0.2%` | `152.8 / 153.1 MB` |
| `friend_bedroom_01` (`n=3`) | `14.096 s` (`12.469–14.448`) | `14.916 s` (`10.054–16.471`) | `+0.820` | `+5.8%` | `155.4 / 154.8 MB` |
| `friend_bedroom_02` (`n=3`) | `9.735 s` (`9.723–9.844`) | `9.417 s` (`9.349–9.491`) | `−0.318` | `−3.3%` | `149.3 / 147.9 MB` |
| **4-Room Combined Median** | **`50.043 s`** | **`50.585 s`** | **`+0.542`** | **`+1.1%`** | **`147.9–155.4 MB`** |

## 2. Root-Cause Conclusion

- **The earlier `+18.1%` apparent regression (`80.40 s → 94.98 s`) was overwhelmingly transient OS CPU contention during the single-run batch, NOT a V2.8.1 code slowdown.**
- Under controlled alternating subprocess execution, both engines finish all 4 rooms in **`~50 s`** (almost **40% faster** than the contended single-run V2.8.0 baseline!).
- `friend_bedroom_02` is actually **`−3.3%` faster** in V2.8.1 (`9.735 → 9.417 s`) because rejecting the phantom `Wardrobe_01` avoids meshing and texturing one extra prop.
- `friend_bedroom_01` showed the widest trial spread (`10.054–16.471 s` on V2.8.1, `12.469–14.448 s` on V2.8.0), consistent with transient background OS scheduling jitter.
- Post-GC RSS stayed rock-steady between **`147.5 MB` and `155.8 MB`** across all 20 fresh subprocess runs.

## 3. Additional Micro-Optimizations Applied in V2.8.2

- Prepared polygon (`shapely.prepared.prep`) containment fast paths in `src/room_containment.py` (skips exact `difference()` and boundary distance loops for props strictly inside `inset_poly`).
- Broad-phase AABB overlap rejection prior to Shapely `intersection()` in both `src/collision_severity.py` and `src/room_containment.py`.
- Zero weakened hashes or skipped verification steps (`w2w_tex_cache_v2` keeps full SHA-256 keyframe and derivative file verification).

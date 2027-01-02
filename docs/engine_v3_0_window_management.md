# Walk2World Engine V3.0 Alpha — Adaptive Video Window Management

**Module**: `src/window_planner.py`  
**Schema**: `w2w_window_plan_v3_alpha`  
**Data Isolation**: Pure CPU metadata planner — zero video decoding, zero access to `friend_full_house_01.mp4`.

## 1. Frame Scoring & Evidence Signals

Every candidate frame is scored in `[0, 1]` from:
- **Camera sharpness / blur** (penalizes `< blur_threshold`)
- **Motion & camera pauses** (drops redundant stationary duplicates while keeping mandatory endpoints/bridges)
- **Rapid rotation** (penalizes motion-blur risk above `28°`)
- **Feature overlap & tracking confidence**
- **Scene changes & hard discontinuities** (splits into independent continuous segments)
- **Doorway transitions** (bonus priority so bridge frames survive keyframe caps)
- **Weak texture, mirror dominance, and exposure jumps** (explicit diagnostic warnings)

## 2. Windowing Strategy

- Respects configurable `window_size`, `min_window_size`, `target_overlap_frames`, `min_overlap_frames`, `max_memory_mb`, `max_processing_s`, and `min_independent_observations`.
- Merges tiny trailing tail windows back into the preceding window to avoid redundant low-observation windows.
- Builds an explicit `overlap_graph` containing both `sequential_overlap` edges (shared frame indices & overlap ratio) and `revisit_candidate` edges across non-adjacent windows.

## 3. Synthetic 90-Second Dry-Run Estimate

Using `make_synthetic_walkthrough_metadata("long_continuous", num_frames=90, fps=1.0)` with `window_size=16`, `target_overlap_frames=5`, `max_memory_mb=4096.0`:

| Metric | Value (Planning Estimate) |
| --- | ---: |
| Planned windows | `8` |
| Continuous segments | `1` |
| Max frames per window | `16` |
| Estimated CPU RAM | `3540.0 MB` |
| Estimated peak GPU VRAM | `8640.0 MB` |
| Estimated GPU inference time | `416.0 s` |
| Estimated CPU reconstruction time | `92.0 s` |
| Fits configured budget | `True` |

All 8 synthetic capture scenarios (`short`, `long_continuous`, `interrupted`, `revisited`, `narrow_corridor`, `fast_motion`, `nearly_stationary`, `weak_texture_mirror_exposure`) pass `tests/test_engine_v3_0_alpha.py::test_window_planner_all_scenarios`.

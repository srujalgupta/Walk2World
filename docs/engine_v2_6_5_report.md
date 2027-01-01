# Engine V2.6.5 Report — Forensics, Deduplication, Floor Visibility, Specular Fix & Blind Validation Readiness

- **Engine version**: `2.6.5` (opt-in experimental: `relation_policy="v2_6_5_clean"`)
- **Base commit**: `dc7d44f96ffe9a944e01991c8b802aa48cda2951` (V2.6.4, CI `51934530973` green)
- **Authorized datasets**: `room_01`, `room_02`, `friend_bedroom_01` (locked recordings untouched)
- **GPU / Colab / paid compute**: None (100% existing cached predictions)

## 1. Key Deliverables

1. **Camera & Spatial Distortion Forensics** ([camera_geometry_audit.md](camera_geometry_audit.md), [spatial_distortion_analysis.md](spatial_distortion_analysis.md)):
   - Verified `vggt_preprocess_mode="pad"`, `(cx, cy) = (259.0, 259.0)`, `fx/fy ∈ [0.9963, 1.0024]`, `det(R) = 1.0`, orthogonality error `2e-16`, floor tilt `0.177°–0.683°`, ceiling tilt `0.531°–1.310°`.
   - Conclusion: **no** image-to-world calibration bug. Remaining `room_01` aspect/ceiling discrepancy stems from raw monocular VGGT `world_points` geometry & scale-prior uncertainty.
2. **Boundary Hypothesis Deduplication & Abstention** (`src/boundary_hypotheses.py`, [boundary_selection_policy.md](boundary_selection_policy.md)):
   - `room_01`: merged `1` duplicate polygon → `4` unique hypotheses; `best=pruned_small_zero_cam_recess`, **`abstained=True`** (`margin=0.1039 < 0.25`) → retained `current_fitted`.
   - `room_02`: `0` duplicates merged → `3` unique hypotheses; `selected=current_fitted` (L-shaped kitchen preserved).
   - `friend_bedroom_01`: merged `1` duplicate → `3` unique hypotheses; `selected=current_fitted`.
3. **Actual Frustum/Occlusion-Aware Floor Visibility** (`src/floor_visibility.py`, [floor_visibility_methodology.md](floor_visibility_methodology.md)):
   - `room_01`: `9.9839 m²` direct (**91.36%** of free), `0.9437 m²` occluded, `3.9240 m²` occupied.
   - `room_02`: `16.6650 m²` direct (**90.62%** of free), `1.7240 m²` occluded, `4.5972 m²` occupied.
   - `friend_bedroom_01`: `6.0241 m²` direct (**78.12%** of free), `1.6868 m²` occluded, `5.3012 m²` occupied.
4. **Countertop Roughness Glare Fix** (`src/asset_library.py`, `src/room_builder.py`):
   - Opt-in `disable_roughness_map=True` + `roughnessFactor=0.62` on stylized `counter_stone` in V2.6.5 (CC0 assets untouched; Legacy–V2.6.4 preserved).
   - Verified via paired `room_02_counter_compare_v264.png` vs `room_02_counter_compare_v265.png`: overhead white specular streaks completely eliminated.
5. **Studio Preset Reload Fix & Top-5 Camera Candidates** (`viewer/editor.mjs`, `viewer/index.html`):
   - Fixed `loadRoomPreset` cache reuse bug by requiring `url === activeManifestUrl` alongside `roomKey === activeRoomKey`.
   - Added `selectTopCameraCandidates` + `window.__walk2worldDebug.getTopCameraCandidates(k, minSepM)` and verified all 5 ranked `friend_bedroom_01` eye-level captures using the corrected `(-sin(yaw), 0, -cos(yaw))` forward vector.
6. **Blind Validation Protocol Ready** ([blind_validation_protocol.md](blind_validation_protocol.md)):
   - Frozen pre-flight procedure documented for future V2.7 validation on reserved `friend_bedroom_02.mp4` (NOT accessed).

## 2. Fixed-Denominator Benchmark Parity (V2.6.4 → V2.6.5)

| Room | Area (m²) | Walls | Doors / Amb | Props | Matched / Eligible | Matched IoU | Zero-filled IoU | Common IoU Δ | Unresolved Collisions |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `room_01` | 14.8516 | 6 | 2 / 0 | 6 | `33/102` | `0.5385` | `0.1742` | `0.0000` (33/33) | 1 (`0.01531 m³`) |
| `room_02` | 22.9862 | 6 | 1 / 0 | 15 | `71/172` | `0.4749` | `0.1960` | `0.0000` (71/71) | 0 |
| `friend_bedroom_01` | 13.0121 | 4 | 0 / 1 | 12 | `57/143` | `0.4626` | `0.1844` | `0.0000` (57/57) | 0 (`raw=0.51781`, `phys=0.27485`) |

## 3. Performance & 12-Run Memory Stability

- Warm median runtimes (`perf_cold_warm_v265.json`): `room_01` `9.37 s` (cold `15.47 s` from initial cache-miss run), `room_02` `11.13 s` (cold `20.04 s`), `friend_bedroom_01` `10.19 s` (cold `17.79 s`).
- 12-run mixed-room memory loop ([memory_stability_report.md](memory_stability_report.md)): Peak RSS flat at `1247.56 MB`, post-GC RSS `196.86 → 248.02 MB` (`+51.16 MB`, cycle 4 median `10.096 s`).

## 4. Verification Summary

- **Fresh single-run test suite**: `outputs/test_suite_or2v2o8q/receipt.json` (`2027-01-01T16:43:03Z → 16:47:27Z`, exit `0`):
  - Python: **`367 passed, 2 skipped`** (`186.42 s`)
  - JavaScript: **`22 passed, 0 failed`** (`581.4 ms`)
  - Saved GLB exports: **`passed`** (`34.09 s`)
- **Inference caches**: `3/3` healthy, `0` deleted, `0` mismatches (`tools.cache_audit --verify-inference`).
- **Fresh screenshots**: `22/22` unique SHA-256 PNG captures (zero historical image reuse).
- **Private Mode A/B/C eval (`room_01`)**: saved strictly locally in gitignored `outputs/private_eval_reports/bedroom_v265_abc_evaluation.{json,md}` (and packaged only inside gitignored review archives).

## 5. Freeze Recommendation

**Recommend freezing Engine V2.6.5 (`relation_policy="v2_6_5_clean"`) as the baseline for a single blind validation pass on reserved `friend_bedroom_02.mp4` (pending explicit user authorization for one Colab/GPU inference run).** Further threshold tuning on the three existing rooms risks overfitting without addressing the underlying monocular VGGT geometry uncertainty.

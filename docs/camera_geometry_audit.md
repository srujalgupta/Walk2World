# Camera & Image Geometry Transform Audit (Engine V2.6.5)

Source artifact: `outputs/engine_v2_6_5_20261226/camera_transform_ledger.json` (read-only audit over cached authorized inference outputs; zero GPU runs, zero locked recordings touched).

## 1. Complete Transform Ledger

| Stage | Input → Output | Transform | Units |
|---|---|---|---|
| `1_keyframe_to_vggt` | Original portrait JPEG → `518 × 518` VGGT grid | Aspect-preserving `pad` (letterbox) | pixels |
| `2_depth_to_world_points` | VGGT internal depth → `world_points` | Stored directly as `world_points` (`depth` array not archived in `vggt_out.npz`) | raw VGGT units |
| `3_vggt_to_aligned_m` | `world_points` → aligned world | `row_points: (p @ r_total.T - [0, floor_y_raw, 0]) * scale` | meters (`+Y` up, right-handed) |
| `4_aligned_m_to_glb` | aligned world → glTF 2.0 / Studio | identity (`+Y` up, right-handed, meters) | meters |

## 2. Per-Room Verified Forensics

| Metric | `room_01` | `room_02` | `friend_bedroom_01` |
|---|---:|---:|---:|
| Frames | 16 | 16 | 16 |
| Orig keyframe `W×H` (aspect) | `478 × 850` (0.5624) | `478 × 850` (0.5624) | `576 × 1024` (0.5625) |
| VGGT grid `W×H` (mode) | `518 × 518` (`pad`) | `518 × 518` (`pad`) | `518 × 518` (`pad`) |
| Median `fx`, `fy` | `461.374`, `463.441` | `448.311`, `447.464` | `373.986`, `375.731` |
| `fx / fy` | `1.0005` | `1.0024` | `0.9963` |
| Principal point `(cx, cy)` | `(259.0, 259.0)` | `(259.0, 259.0)` | `(259.0, 259.0)` |
| `det(R_total)` | `1.0` | `1.0` | `1.0` |
| Orthogonality error `‖RᵀR − I‖∞` | `2e-16` | `2e-16` | `2e-16` |
| `floor_y_raw` | `-0.407946` | `-0.437659` | `-0.565352` |
| `scale_meters_per_unit` | `4.016043` | `4.318229` | `2.806856` |
| Initial floor tilt corrected | `11.57°` | `18.74°` | `10.55°` |
| Manhattan yaw | `3.36°` | `-0.96°` | `2.30°` |

## 3. Conclusion

No coordinate-convention, letterboxing, principal-point, non-square pixel, handedness, or double-transform bug was found in the pipeline:

- All three rooms use `vggt_preprocess_mode="pad"` with exact centered principal points `(259.0, 259.0)` on the `518 × 518` grid.
- Focal-length ratios `fx / fy` lie in `[0.9963, 1.0024]` across both lower-resolution (`478 × 850`) and higher-resolution (`576 × 1024`) portrait recordings.
- Rotation matrices are exact proper rotations (`det(R) = 1.0`, orthogonality error `2e-16`).
- Remaining scale/aspect discrepancies therefore originate from monocular VGGT `world_points` geometry and scale-prior uncertainty, not from an image-to-world calibration defect.
- Limitation noted: `vggt_out.npz` does not store a separate raw `depth` tensor alongside `world_points`, so analytical `depth` vs `world_points` cross-check reports `null` honestly.

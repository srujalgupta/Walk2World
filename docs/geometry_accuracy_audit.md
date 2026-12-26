# Walk2World Geometry Accuracy Audit (Engine V2.6.3)

Date: `2026-12-26`

## 1. Root-Cause Findings Across All 3 Authorized Rooms

- **`room_01` (Original Bedroom, `14.8516 m²`, `6` walls)**:
  - `floor_coverage_heatmap` confirms `observed_free_space = 3.325 m²`, `confirmed_occupied = 11.529 m²`, `rejected_unobserved = 6.086 m²`.
  - The 6-wall notch (`cell(1,1)` `1.04 m²`) contains **`Wardrobe_01`** — proving it is a genuine wardrobe recess rather than an empty spur, so blindly forcing 4 walls would clip real furniture.
  - Scale fusion (`statistical_fusion`, `5` cues: `[3.700, 4.016, 4.705, 4.264, 3.687]`, `uncertainty_rel_1sigma = 12.0%`, `confidence = low`).
- **`room_02` (Original Kitchen, `22.9862 m²`, `6` walls)**:
  - `floor_coverage_heatmap` proves the `8.525 m²` L-shape entry leg (`z < 2.275 m`) is **genuinely camera-traversed free space** (`cams [0,1,2,3,4]`), not hallucinated geometry.
  - Legacy `_attach_wall_prop_flush` aggressively slid `Cabinet_04` (`0.678 m`), `Cabinet_02` (`0.542 m`), and `Counter_01` (`0.407 m`) while inflating counter depth to `0.85 m`. V2.6.3 `_attach_wall_prop_flush_v263` caps blind slide at `0.28 m` and depth extension at `0.72 m`, cutting max shift **`0.678 → 0.400 m` (`−41.0%`)**, lifting fixed-set IoU **`0.4580 → 0.4749`**, and dropping `cErr 0.0842 → 0.0778`.
- **`friend_bedroom_01` (External Bedroom, `13.0121 m²`, `4` walls)**:
  - All `4/4` walls supported (`observed_free_space = 3.559 m²`, `confirmed_occupied = 9.454 m²`).
  - Scale fusion (`6` cues, `outlier_cue_ids=["door_2"]`, `uncertainty_rel_1sigma = 8.3%`, `confidence = medium`).
  - Real bathroom doorway (`C_connecting_hallway`) remains `1.774 m` outside pruned `Wall_North`; `Sink_01` & `Counter_01` remain accurately preserved as `adjacent_room` for future **Engine V3.0** multi-room connection.

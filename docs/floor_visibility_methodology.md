# Actual Floor Visibility Methodology (Engine V2.6.5)

Module: `src/floor_visibility.py`.

## 1. Why V2.6.4 Coverage Was Over-Optimistic

V2.6.4's `floor_coverage_exact` reported exact polygon-union furniture footprints (fixing the V2.6.3 cell-inflation bug), **but** estimated "observed floor" using `1.8 m` circles around camera positions and cell floor-fraction thresholds. Circles ignore furniture occlusion and walls, allowing regions behind beds, cabinets, or adjacent walls to appear "observed".

## 2. V2.6.5 Raycasted Visibility Engine (`compute_frustum_floor_visibility`)

On a regular floor grid (`cell_res_m = 0.22 m`) clipped strictly to `floor_poly_xz`, each floor cell is assigned **one mutually exclusive state**:

1. **`occupied`**: inside the union of current-room, floor-contact (`elevation_m <= 0.15 m`, excluding `rug`) furniture footprints clipped to the room polygon. Elevated wall shelves/cabinets do **not** occupy floor space or block rays.
2. **`directly_observed`**: free floor within `max_cam_dist_m = 4.2 m` (and camera horizontal half-FOV `42°` when forward vectors are supplied) with **at least one unoccluded 2D sightline** from a camera center that neither crosses a wall segment nor intersects floor-contact furniture.
3. **`occluded`**: free floor within camera range/sightline where **every** candidate camera ray is blocked by a wall or floor-contact furniture footprint.
4. **`unknown`**: free floor outside the range/view cone of every camera pose.

The sum of all four states equals `polygon_floor_area_m2` (verified mathematically in `tests/test_engine_v2_6_5.py`).

## 3. Explicit Limitations

- Current raycasting is 2D planar (omits vertical camera pitch clipping and ceiling-beam occlusion when per-frame camera pitch vectors are omitted).
- Adjacent-room props (`room_ownership == "adjacent_room"`) are excluded from current-room floor occupancy and drawn in purple in `floor_visibility_v265.png` for visual clarity.
- Synthetic regression tests confirm: (a) a floor-contact bed casts an occluded shadow behind it from a camera on the opposite side; (b) an elevated shelf does not block floor visibility or add floor occupancy; (c) a camera on the opposite side of a wall produces `0.0 m²` directly observed floor.

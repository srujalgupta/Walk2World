# Exact Floor Coverage Methodology (Engine V2.6.4)

Module: `src/floor_coverage.py`

Replaces whole-cell binary occupancy labeling with exact Shapely polygon operations clipped to the current room polygon:
- **`floor_contact_footprint_union_m2`**: union of current-room props with `elevation_m <= 0.15 m` (no double counting).
- **`overhead_footprint_union_m2`**: union of elevated props (`elevation_m > 0.15 m`).
- **`blocking_footprint_union_m2`** / **`navigable_free_area_m2`**: mutually exclusive partition over walkable height band `0..1.75 m`.
- **`observed_floor_area_m2`** / **`unknown_area_m2`**: visibility partition from conservative `1.8 m` camera discs + floor-evidence cells (`floor_frac >= 0.30`).
- **`adjacent_room_footprint_m2`**: external props excluded from room clipping and drawn in purple.

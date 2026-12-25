# Multi-Room Building Architecture Foundation (Phase 13)

`src/multi_room.py` defines an additive building representation (`walk2world_building_v1`)
that coexists cleanly with single-room `scene_manifest.json` V1 files:

- **Consistent coordinate frame**: all rooms share one right-handed, meter-scale,
  +Y-up building frame with per-room XZ offsets and shared `scale_meters_per_unit`.
- **Adjacency graph**: explicit `connect_rooms(room_a, room_b, door_id=..., shared_wall_xz=..., width_m=...)`
  edges model shared walls, hallways, and connecting doors.
- **Room transition detection**: `detect_room_transitions(cam_centers_world_xyz)`
  identifies doorway crossings along camera trajectories, assigning higher
  confidence (`0.90`) to graph-connected transitions and flagging unexpected
  jumps (`0.55`).
- **Coexistence**: single-room `scene_manifest.json` remains unchanged and fully
  editable independently.

**Status**: Foundational data structures and synthetic two-room tests only
(`tests/test_multi_room.py`). Real multi-room walkthrough reconstruction is not
yet claimed.

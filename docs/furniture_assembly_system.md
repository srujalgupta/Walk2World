# Non-Destructive Furniture Assembly System (Engine V2.6.3)

Module: `src/furniture_assemblies.py`

Replaces destructive overlapping-panel merges with editable parent-child assemblies (`assembly_id`, `parent_id`, `assembly_role`) preserving every entity ID, bounding box, and observation-level match.

## Roles
- `primary_body`: floor-standing anchor with largest observed volume & supporting frame count.
- `upper_module`: elevated co-walled storage (`elevation_m >= 1.15 m` or above primary body top).
- `companion_panel`: co-walled floor/mid-height panel overlapping the primary assembly footprint.
- `attached_component`: thin mounted surface (e.g., dressing-table `mirror` on `Cabinet_01`).

## Thin-Surface Physical Geometry Separation
Saves original detection depth in `observed_extent_whd_m`, sets `physical_geometry_kind="thin_surface"` and realistic thickness (`mirror`: `0.022–0.045 m`), and mounts overlapping vertical mirrors flush on the **room-facing (+Z) front face** of the host cabinet (`mounted_flush_on_Cabinet_01_front`).

## `friend_bedroom_01` Assemblies
- **`Assembly_01` (`Wall_West`)**: `Cabinet_04` (`primary_body`), `Cabinet_02` (`companion_panel`), `Cabinet_05` (`upper_module`, `el=1.537 m`), `Cabinet_03` (`upper_module`, `el=2.251 m`).
- **`Assembly_02` (`Wall_South`)**: `Cabinet_01` (`primary_body`), `Tv_01` (`mirror`, `attached_component`, `0.355 → 0.045 m`).

# Walk2World Engine V3.0 Alpha — Shared Geometry & Cross-Room Identity

**Modules**: `src/shared_geometry.py`, `src/cross_room_objects.py`

## 1. Shared Wall Reconciliation (`reconcile_shared_walls`)

- Detects collinear overlapping wall pairs across adjacent rooms (including opposite normals `dot < 0`).
- Reconciles shared centerline, unified thickness, overlap length, and elevation disagreement.
- Suppresses duplicate walls on export while preserving **both** `side_a_appearance` and `side_b_appearance` metadata.
- Flags wall pairs with separation `> 0.18 m` or elevation diff `> 0.20 m` as `uncertain` instead of forcing an incorrect merge.

## 2. Reciprocal Doorway Association (`associate_shared_doorways_reciprocal`)

- Enforces strict **reciprocal one-to-one matching** (rejects non-reciprocal pairings and center-only matches).
- Checks center distance, width diff, height diff, floor elevation diff, and wall normal alignment.
- Supports `hinged_door`, `open_passage`, `closed_door`, `sliding_door`, and `ambiguous_opening`.
- Lowers confidence cleanly on partially observed doorways (`partial=True`).
- Ambiguous and closed openings are marked non-traversable by default; `solid_wall_blocks=True` strictly forbids creating any portal through a confirmed solid wall.

## 3. Cross-Room Object Identity (`reconcile_cross_room_objects`)

- Union-Find grouping requiring compatible semantic group + spatial proximity + 3D IoU/overlap + dimension similarity + optional appearance similarity.
- **Never merges objects solely because labels match** (two identical chairs in adjacent rooms remain `2` distinct objects).
- **Mirror ghosts** (`is_mirror_reflection_suspected=True`) never merge with physical furniture.
- Distinguishes `single_room`, `cross_room_shared`, `boundary_shared`, `wall_mounted`, `built_in`, and `mirror_reflection_suspected`.
- Preserves `owner_room_id`, `visible_from_rooms`, `source_observations`, `alternative_labels`, `merge_confidence`, and `merge_history`.

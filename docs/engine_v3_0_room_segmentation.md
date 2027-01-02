# Walk2World Engine V3.0 Alpha — Room Segmentation & Ownership

**Module**: `src/room_segmentation.py`

## 1. Design Principles

- Uses doorway crossings, wall boundary crossings, floor polygon overlap, corridor width/aspect ratio, and object category evidence.
- Supports conservative labeling across: `bedroom`, `bathroom`, `kitchen`, `living_room`, `corridor`, `alcove`, `open_plan`, and `unclassified`.
- **Never forces uncertain labels**: low-evidence rooms stay `unclassified` with explicit `alternative_room_types`.
- **Rotation-only suppression**: camera rotation in place (`step < 0.20 m` and low segment displacement) never spawns a duplicate room.
- **Revisit merging**: returning to a previously seen room footprint increments `revisit_count` and appends frame indices instead of creating a duplicate room.
- **Alternative hypotheses**: gradual `open_plan` transitions preserve a `keep_merged_open_plan` alternative hypothesis.

## 2. Verified Scenarios

- Bedroom → bathroom stays 2 distinct labeled rooms (`S02`).
- Kitchen → narrow corridor (`1.1 m`) stays 2 distinct rooms (`S03`).
- Revisited bedroom merges cleanly (`room_count=2`, `revisits=1`, `S09`).
- Multiple revisits counted accurately (`4` revisits, `S31`).
- Rotation-only motion stays `room_count=1` (`test_room_segmentation_rotation_only_and_conservative_label`).

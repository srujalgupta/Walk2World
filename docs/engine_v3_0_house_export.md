# Walk2World Engine V3.0 Alpha — Connected House GLB Export

**Module**: `src/house_exporter.py`

## 1. Export Bundle Artifacts

Every call to `export_connected_house_bundle()` produces:

- `house_manifest.json` — deterministic canonical `walk2world_house_v3_alpha` contract
- `house.glb` — unified right-handed `+Y`-up metric multi-room GLB with `House_<id>/Room_<id>/<entity>` hierarchy
- `house_navigation.json` — connected multi-room navigation graph & BFS walkability mask
- `house_diagnostics.json` — SHA-256 digests, node counts, glTF resource counts, and strict reload fidelity check

## 2. Deduplication, Resource Sharing & Fidelity Checks

- Reconciled shared walls are emitted **once** (suppressing duplicate wall B while retaining both room-facing appearance descriptors).
- Canonical `global_objects` are emitted **once** under their owning room node (zero duplicate geometry or duplicate colliders across rooms).
- Applies `src.glb_resources.share_textures()` to avoid duplicate glTF image/texture descriptors.
- Automatically reloads the exported `house.glb` with `trimesh.load(..., force="scene")` and verifies:
  - every `global_id` exists in scene graph
  - finite vertices and finite face normals
  - world XZ span matches manifest floor bounds (allowing wall-thickness overhang)
  - non-empty glTF resources.

## 3. Verified Exports

- `connected_4room` (`4` rooms, `3` shared walls deduplicated, `7` canonical global objects, `valid: True`)
- `disconnected_2comp` (`2` rooms, `2` components, `valid: True`)
- `S36` greybox fallback (`bad_vertex_geoms: 0`, `bad_normal_geoms: 0`, `valid: True`)
- `S37` reimport dimension fidelity (`span_diff_xz_m < 0.35 m`, `missing_objects: []`, `valid: True`).

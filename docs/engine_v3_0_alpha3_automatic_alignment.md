# Walk2World Engine V3.0 Alpha 3 — Automatic Multi-Window Alignment

**Modules**: `src/window_house_bridge.py`, `src/synthetic_multiview_fixture.py`

## 1. Zero-Fixture Automatic Pipeline

`reconstruct_house_from_windows()` accepts **only** raw multi-window inference files (`run_manifest.json`, `window_plan.json`, `global_frames.json`, `windows/window_XXX/vggt_out.npz`, `shared_assets/detections/`, `shared_assets/masks/`). It accepts **no** expected room positions, global transforms, adjacency, or target room count.

1. Validates SHA-256 checksums of every window checkpoint before use.
2. Samples shared 3D correspondences strictly across matching `global_frame_id`s (+ matched camera centers).
3. Estimates pairwise `Sim(3)` via `align_windows_sim3_robust()` and logs every candidate/accepted/rejected edge.
4. Optimizes global transforms with `Sim3PoseGraph` (`window_000` anchored, `soft_l1` loss) and evaluates non-adjacent loop closures.
5. Recovers ordered global camera trajectory & segments rooms via `segment_trajectory_into_rooms()`.
6. Clips adjacent auto-padded room polygons flush along each inferred doorway plane so shared walls align cleanly and navigation connects end-to-end.
7. Reconciles shared walls, reciprocal doorways, and cross-room objects; exports connected `house.glb` + `house_navigation.json` + `bridge_diagnostics.json`.

## 2. Verified 9-Window Result (`auto_9w_diagnostics.json`)

- `direct_fixture_poses_used`: **`False`**
- `alignment_mode`: **`"automatic_pose_graph"`**
- `input_window_count`: **`9`** / `pose_graph_node_count`: **`9`**
- `accepted_edge_count`: **`>= 8`** (`connected_component_count: 1`, `anchored_component_count: 1`)
- `automatic_alignment_complete`: **`True`**, `all_required_windows_integrated`: **`True`**
- `inferred_room_count`: **`4`**, `house_export_valid`: **`True`**, `navigation.is_fully_connected`: **`True`**
- Max error vs isolated GT: translation `< 0.08 m`, rotation `< 1.5°`, scale `< 0.03`.

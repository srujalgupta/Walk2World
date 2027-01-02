# Engine V2.8.2–V2.8.4 — Duplicates, Overlaps, Openings & Floor Visibility

## 1. Duplicate Resolution (`V2.8.2`, `src/object_relations.py`)

### Root Cause of Unmerged `Desk_01 × Counter_01`
`classify_scene_overlaps()` already flagged `Desk_01 × Counter_01` as `duplicate_detection` (`iou_2d = 0.7861`, `containment_min = 1.0`, `vertical_overlap_frac = 1.0`, `elevation_diff_m = 0.0`, `shared_frames = [7, 8, 9, 10]`, `frame_overlap_ratio = 1.0`). However, `analyze_cross_category_duplicates()` required `iou >= 0.80` for automatic merge, missing by `0.0139` IoU despite `100%` containment and `100%` frame agreement.

### Fix
Opt-in `allow_contained_high_frame_overlap=True` (enabled only in `v2_8_2` .. `v2_8_clean`) merges compatible cross-category pairs when:
- `iou >= 0.72` AND `containment_min >= 0.90` AND `frame_overlap_ratio >= 0.75` AND `vertical_overlap_frac >= 0.85` AND `elevation_diff_m <= 0.08`.
- Full provenance is preserved in `alternative_semantic_labels` (`match_rule = "contained_high_frame_overlap_v28"`).
- Negative tests confirm disjoint frames and differing elevations are **never** merged.

### Overlap Volume Reduction (`friend_bedroom_02`, post-blind dev)
- `v2_6_5` / `v2_8_0`: **`0.7736 m³`** (`5` legacy / `4` v261 / `6` physical / `4` unresolved)
- `v2_8_1` (semantic/AC split): **`0.5077 m³`** (`2` legacy / `2` v261 / `3` physical)
- `v2_8_2` (+ duplicate merge): **`0.2892 m³`** (`1` legacy / `1` v261 / `3` physical / **`1` unresolved** — **`−62.6%` overlap volume, `−75%` unresolved collisions!**)
- Remaining 3 pairs honestly preserved: `Chair_01 × Wardrobe_01` (`0.15924 m³`, `chair_adjacent_review`), `Cabinet_01 × Counter_02` (`0.12540 m³`, `physical_collision_unresolved` — split home shrine), `Desk_01 × Desk_02` (`0.00453 m³`, `grazing_contact_review`).

## 2. Structural Opening Differentiation (`V2.8.3`, `src/opening_classification.py`)

Added opt-in `evaluate_hinged_wardrobe_door_v28()` and `evaluate_window_vs_wall_art_v28()`:
- **`Door_02`** (hinged brown wardrobe panel abutting built-in alcove cabinetry; `100%` of supporting frames contain cabinet/wardrobe detections, weak `doorway` scores `< 0.46`) → demoted to `ambiguous_opening_candidates` (`ambiguous_hinged_wardrobe_suspected`).
- **`Window_01`** (small eye-level `0.55 × 0.685 m`, `sill=1.30 m`, low score, zero curtain/blinds overlap) → demoted to `ambiguous_opening_candidates` (`framed_wall_art_suspected`).
- **Real openings preserved across all 4 rooms**: `room_01` (`2D/0W`), `room_02` (`1D/1W`), `friend_bedroom_01` (`0D/1Amb/0W`), `friend_bedroom_02` (`1D/2Amb/0W` — keeps real corridor entry door `Door_01`).

## 3. Floor Visibility Accounting & Reconciliation (`V2.8.4`, `src/floor_visibility.py`)

Reconciled the reported difference between exact continuous Shapely coverage and grid-based raycast visibility:
- **`floor_coverage_exact`**: continuous polygon union (`blocking` includes elevated props in `0..1.75 m` walkable height band).
- **`floor_visibility_actual`**: discrete `0.22 m` floor-contact cell grid; V2.8 adds explicit `visibility_mode` (`camera_frustum_raycast` using aligned VGGT camera forward vectors + FOV vs `planar_360_raycast`), exact cell counts, `grid_free_area_m2`, `conservation_error_m2 = 0.0`, and `estimated_visible_free_pct` (honestly labeled as estimated, not directly measured 3D observation).
- **`friend_bedroom_02` reconciliation (`v2_8_clean`)**:
  - `exact_floor_contact_union_m2 = 3.2815` | `exact_blocking_union_m2 = 3.3258` | `exact_navigable_free_area_m2 = 6.5280`
  - `grid_occupied_floor_m2 = 3.3636` | `grid_free_area_m2 = 6.4903` (**`Δ = −0.0377 m²`**)
  - Grid sensitivity (`conservation_error_m2 = 0.0` at all resolutions):
    - `0.11 m` (`810` cells): `direct=2.2749 m²`, `occl=4.3308 m²`, `34.44%`
    - `0.22 m` (`208` cells): `direct=2.5108 m²`, `occl=3.9795 m²`, `38.69%`
    - `0.33 m` (`93` cells): `direct=2.1191 m²`, `occl=4.3442 m²`, `32.79%`

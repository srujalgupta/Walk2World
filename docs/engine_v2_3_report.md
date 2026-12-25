# Reconstruction Engine V2.3 — Engineering Report

> Public-safe engineering report. Zero private ground-truth measurements are included. All Engine V2.3 algorithms remain **opt-in**; legacy defaults and all 231 original archived artifacts are strictly preserved.

## 1. Major Root Causes Identified in Engine V2.3

1. **VGGT pose-head divergence in `room_01` (`11.5°–50.3°`, `142–523 px` median error across frames `02–11`)**:
   - Direct self-consistency checks between `(intrinsic, extrinsic)` and `world_points` revealed that `room_02` (kitchen) was clean (`0.18°–2.07°`, `0.70–2.45 px`), whereas `room_01` (bedroom with dark doorway pass-through + wardrobe mirror) diverged by up to **`50.3°`** (`523 px`) on frames `02–11`.
   - Solving per-frame `cv2.solvePnPRansac` against finite `world_points` reduced error to **`3.3–7.7 px`** on `room_01` while leaving clean `room_02` frames untouched.
2. **Blinded semantic flattening of `laptop` → `tv`**:
   - Grounding DINO literally detected `'laptop'` in all 4 observations of `Tv_01` (`0.68–0.86` confidence), which `LABEL_ALIASES["laptop"] = "tv"` collapsed into `"tv"`.
3. **Mirrored-wardrobe split duplicate & low-elevation appliance clutter (`room_01`)**:
   - `Wardrobe_01 × Refrigerator_01` (`0.284 m³`, `cont=0.538`, height match `95.2%`, `elev_diff=0.0`, shared frame `13`) was split across a mirror-bearing wardrobe panel labeled `'refrigerator'` in reflection.
   - `Appliance_01` (`elev=0.564 m`, raw `['range hood', 'water purifier']`) is physically unlikely to be an overhead range hood and is downgraded and flagged `manual_review_required`.
4. **Kitchen under-counter base-cabinet gap handling (`room_02`)**:
   - Adding contradiction checks to `_connect_collinear_counters_v23` initially blocked `Counter_01 + Counter_03` due to `Cabinet_04` (`h=0.77 m`, `elev=0.0 m`). Updating the rule so short under-counter base cabinets *support* countertop continuity (while tall cabinets/pantries, refrigerators, freestanding appliances, and doors *block* merging) preserved both architectural correctness and safety.

## 2. Production Algorithms Added (Opt-In)

- **`src/reprojection.py`**: `audit_and_repair_camera_poses` (PnP RANSAC repair when divergent), true 3D near-plane (`z=0.05`) segment clipping across all 12 box edges, full coverage metrics (`eligible_detections`, `matched_detections`, `match_coverage`, `per_class_iou`, `per_frame_iou`, `unmatched_entities`), compatible category aliasing, and `cv2.clipLine`-safe overlay rendering (`render_reprojection_overlays`).
- **`src/semantic_classification.py`**: Context-aware refinement using raw multi-view votes (strict majority), physical scale, elevation, and supporting surface. Preserves `original_category`, `candidate_labels`, `supporting_evidence`, and `manual_review_required`. Downgrades confidence on physically implausible low-elevation overhead labels.
- **`src/multiview_refinement.py`**: Opt-in bounded coordinate-search refinement over `(dx, dz, scale_w, scale_d)` with strict no-regression guard (`max_view_regression=0.05`, `min_mean_gain=0.02`, regularization).
- **`src/object_relations.py`**: Added `analyze_split_storage_duplicates` and `grazing_contact_review` classification (keeping small grazing contacts transparently visible instead of hiding them).
- **`src/scene_reconstructor.py`**: Added opt-in `relation_policy="v2_3_clean"`, `repair_camera_poses=False`, and `_connect_collinear_counters_v23` (depth/height/wall-offset alignment, contradictory appliance/door/tall-cabinet blocking, merge confidence, reversible `merged_counter_segments` provenance).
- **`src/asset_library.py` & `src/room_builder.py`**: Wired `"laptop": "kenney/laptop"` and mattress-top seating for `"laptop"`.
- **`viewer/project.mjs` & `viewer/index.html`**: Added `planSaveMigration` / `applySaveMigration`, Studio migration preview & backup UI (never silently discards edits), Engine V2.3 auto-discovery (guarded on `?room=sample`), and dynamic `Laptop` label display.
- **`src/evaluation/metrics.py`**: Fixed `object_metrics` dimension-only evaluation to skip `None` height entries cleanly.

## 3. Quantitative Before-and-After Results (Mode A, Cached Real T4 Inputs)

| Room | Version | Area (m²) | W/D/Win/P | Poses Repaired | Problematic Overlaps | Reproj Matches (cov) | Mean IoU (post-ref) | Center Err | Runtime (s) / Peak MB |
| --- | --- | ---: | --- | ---: | ---: | --- | --- | ---: | --- |
| `room_01` Bedroom | Engine V2.2 | 14.8516 | 6/2/0/7 | 0 | 3 | 5 (6.41%) | 0.3746 | 9.13% | — |
| **`room_01` Bedroom** | **Engine V2.3** | **14.8516** | **6/2/0/6** | **14** | **`0`** (`1` grazing) | **`34` (`38.64%`)** | **`0.5777` (`0.6066`)** | **`5.45%`** | `24.86 s` / `429 MB` |
| `room_02` Kitchen | Engine V2.2 | 22.9862 | 6/1/1/14 | 0 | 0 | 44 (28.57%) | 0.3968 | 5.72% | — |
| **`room_02` Kitchen** | **Engine V2.3** | **22.9862** | **6/1/1/14** | **1** | **`0`** | **`71` (`35.19%`)** | **`0.4497` (`0.4663`)** | `9.14%` | `34.77 s` / `397 MB` |

- **`room_01` per-class IoU**: `door=0.7398`, `bed=0.7304`, `wardrobe=0.6702`, `desk=0.6549`, `cabinet=0.5962`, `laptop=0.1975`, `appliance=0.1585`.
- **`room_02` per-class IoU**: `refrigerator=0.7084`, `stove=0.6093`, `cabinet=0.5953`, `counter=0.4091`, `window=0.3998`, `bookshelf=0.3747`, `door=0.3170`, `appliance=0.2865`, `sink=0.1177`.
- **`room_02` counter merge provenance**: `Counter_01 + Counter_03`, `gap=0.587 m`, `height_diff=0.035 m`, `depth_diff=0.0 m`, `wall_offset_diff=0.0 m`, `merge_confidence=0.675`.
- **`room_01` semantic changes**: `Tv_01` `tv → laptop` (`review=False`); `Appliance_01`, `Desk_01`, `Wardrobe_01` flagged `review=True`.

## 4. Remaining Honest Limitations

- **`room_01` curtained window** remains automatically unrecovered (`probable_occluded_window`); no window is fabricated from curtains alone.
- **`room_01` `Appliance_01`** (low-elevation luggage/clutter corner) and **`Desk_01`** (covered mini-fridge) remain conservatively flagged for human confirmation rather than force-relabeled.
- **No authorized metric-depth weights, external public datasets, or continuous multi-room walkthrough video** were downloaded or executed.
- **Unity 6 Editor** is not installed locally (static validation only; no runtime claim).

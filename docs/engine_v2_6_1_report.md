# Walk2World Engine V2.6.1 + Studio Validation Report

Date: `2026-12-26`
Branch: `checkpoint/colab-validation-20261223` (base `7f32225`; `main` untouched at `3515e5d`)
Status: **Opt-in Experimental (`relation_policy="v2_6_1_clean"`, `engine_version="2.6.1"`)** — Legacy & V2.0–V2.6 preserved untouched.
Privacy: **Zero** raw frames, private measurements, videos, credentials, weights, or review archives committed to Git.

## 1. Authorized Datasets & Strict Isolation

- **Authorized development rooms**: `room_01` (original bedroom), `room_02` (original kitchen), `friend_bedroom_01` (external development bedroom, cached real T4 predictions from batch `fe291902417341979592afdba0507ae4`).
- **Strictly locked**: `friend_bedroom_02.mp4` (`reserved_holdout`) and `friend_full_house_01.mp4` (`multi_room_experimental`) were **never** opened, previewed, extracted, or processed.
- **No GPU / Colab runs**, no model downloads, no dependency installations executed.

## 2. Key Forensic Root-Cause Findings (Data-Verified)

1. **`Sink_01` & `Counter_01` cross-wall teleportation (corrected from prior assumption)**:
   - Raw `frame_000`/`frame_001` median coordinates sat at **`z = +1.34..1.54 m`** — **`0.92..1.12 m` outside** fitted `Wall_North` (`z = +0.418 m`).
   - Legacy `_finalize_prop_orientations_and_bounds` silently clamped them **`1.31..1.41 m` straight through `Wall_North`** into `z = +0.098..0.118 m`, making them look "inside" the bedroom polygon while pushing them behind `cam[1]` and causing `0` reprojection matches on frames `0..1`.
2. **`Appliance_02` was a cross-height fragmented `range hood` cluster (NOT curtains)**:
   - Merged `frame_005:13` & `frame_015:4,14` (folded pink blanket on bed, `y ≈ 0.55 m`) with `frame_013:3` & `frame_014:13` (ceiling fan / light vent, `y ≈ 2.48 m`) into a giant `0.975 × 1.95 × 1.132 m` floating box over `Bed_01`.
3. **`Stove_01` (`range hood water purifier`, `elev = 1.819 m`)**:
   - Low-confidence (`0.37..0.39`) compound conflicting kitchen label on a wrapped plush toy atop the dressing table, with zero kitchen context or counter support.
4. **`Tv_01` (`Cabinet_01 × Tv_01`, `0.24296 m³`)**:
   - Co-located with `mirror` / `window mirror` detections across multiple views and nested inside `Cabinet_01` (dressing-table mirror).
5. **Door vs sliding wardrobe (`Door_01` vs bathroom door)**:
   - `Wardrobe_01` (`obs_ext = [0.598, 1.690, 0.069]`) and `Wardrobe_02` were already suppressed as flat door duplicates.
   - Real bathroom doorway (`frame_000:3`, `frame_001:1`) stayed `uncertain` because `portal_anchoring` classified it `C_connecting_hallway` (`perp_dist_m = 1.774 m` beyond retracted `Wall_North`).
   - Accepted `Door_01` (`Wall_West`, `frame_013:8`, `w = 1.30 m`) overlapped raw `wardrobe` / `cabinet wardrobe` detections, `Cabinet_04`, and overhead loft cupboards `Cabinet_03` (`wardrobe_suspicion_score = 0.90`).
6. **`12/23` weak frame pairs explained**:
   - Came from pre-selection `stages.selection.details.stats.motion` sampling `23` candidate frame pairs across the `33.32 s` clip (`weak_overlap_pairs = 12`, `mostly_planar_pairs = 1`), NOT from the 16 selected keyframes.
7. **Legacy overlap count correction**:
   - Independent replay confirms `friend_bedroom_01` Legacy baseline has **`overlaps_problematic = 3`** (`vol = 0.3292 m³`), NOT `5` as noted in an earlier summary draft.

## 3. Architecture & Implemented Changes

- **`src/room_ownership.py`**: pre-clamp room ownership reasoning (`current_room`, `shared_boundary`, `adjacent_room`, `uncertain_ownership`) + `summarize_boundary_clamp_trace`. Prevents clearly exterior fixtures (`> 0.40 m` outside fitted polygon) from being dragged through walls.
- **`src/opening_classification.py`**: multi-cue differentiation (`evaluate_door_vs_wardrobe`, `is_thin_storage_artifact`, `build_opening_classification_audit`) distinguishing real doors, suspected sliding wardrobes, thin door-leaf storage artifacts, retracted portal candidates, and curtain/mirror reviews.
- **`src/semantic_classification.py` (`apply_semantic_validation_v261`)**: additive semantic validation layer with explicit decision states (`confirmed`, `probable`, `ambiguous`, `unsupported`, `duplicate_candidate`, `adjacent_room_candidate`, `rejected_with_evidence`), cross-height cluster guard, compound conflicting kitchen-label guard (preserving genuine kitchens & wall-mounted ACs), multi-view mirror-vs-TV disambiguation, curtain-vs-chair ambiguity guard, and honest laptop state (`probable` / `ambiguous`).
- **`src/object_relations.py`**: `merge_overlapping_same_wall_storage_v261` (merges overlapping same-wall wardrobe duplicates with full provenance while protecting side-by-side cabinets) and `classify_scene_overlaps_v261` (`mirror_on_furniture`, `vertical_stack_supported`, `attached_component`, `uncertain_relationship_review`, `adjacent_room` pairs).
- **`src/room_builder.py`**: added `"mirror"` category color and reflective metallic mirror glass PBR finish.
- **`src/texture_extractor.py`**: colour-independent upscale penalty + `2×` native cap before tiling for small bedcover crops (sharper motif scale, zero hue bias) plus source metadata (`bedcover_source_frame`, `bedcover_crop_hw`, `bedcover_upscale_ratio`, `bedcover_laplacian_med`, `bedcover_material_confidence`).
- **`src/scene_reconstructor.py`**: opt-in `relation_policy="v2_6_1_clean"` (`engine_version="2.6.1"`) preserving all previous policies untouched; emits `rejected_semantic_candidates`, `semantic_decision_summary`, `boundary_clamp_trace`, `opening_classification_audit`, and `camera_centers_m`.
- **Three.js Studio (`viewer/editor.mjs`, `viewer/index.html`)**:
  - Added inspector controls for room ownership, support assignment, **Restore Original Object**, rich semantic provenance readout (`decision_state`, `orig → refined`, `attached_to`, frames, alternatives, overlaps).
  - Added optional **Diagnostic Overlays** card (all OFF by default): Boxes, Collisions, Uncertain, Rejected (with one-click restore buttons!), Ownership/Boundaries, Cameras & Trajectory, Supports, and Version Diff summary.
  - Fixed fallback engine badge (`"unknown"` when absent rather than `"sample"` / `"1.0-archived"`), dynamic `display_name || category` labels, and added `v2_6_1_summary.json` auto-discovery.

## 4. Uniform 4-Way Cross-House Benchmark (Identical Strict 1-to-1 Evaluator)

All 12 runs generated fresh via `src.pipeline_runner.run_project(..., style="realistic", playable=True)` and scored with identical `evaluate_reprojection_consistency(..., repair_poses=True, one_to_one=True)`:

| Room | Version | Area (m²) | W/D/Win/P | Rej | Ov Prob (V2.6.1 / Leg) | Total Vol (m³) | Uniq/Elig | Mean IoU | cErr |
|---|---|---:|---|---:|---|---:|---|---:|---:|
| `room_01` | Legacy | `14.9966` | `6/0/0/9` | `0` | `2 / 2` | `0.4592` | `29/65` | `0.5006` | `0.0737` |
| `room_01` | V2.5 | `14.8516` | `6/2/0/6` | `0` | `0 / 0` | `0.0170` | `28/65` | `0.5793` | `0.0705` |
| `room_01` | V2.6 | `14.8516` | `6/2/0/6` | `0` | `0 / 0` | `0.0170` | `28/65` | `0.5793` | `0.0705` |
| `room_01` | **V2.6.1** | **`14.8516`** | **`6/2/0/6`** | **`0`** | **`0 / 0`** | **`0.0170`** | **`28/65`** | **`0.5793`** | **`0.0705`** |
| `room_02` | Legacy | `19.6225` | `6/1/1/17` | `0` | `3 / 3` | `0.5432` | `70/154` | `0.5170` | `0.0667` |
| `room_02` | V2.5 | `22.9862` | `6/1/1/15` | `0` | `0 / 0` | `0.0099` | `61/154` | `0.4756` | `0.0625` |
| `room_02` | V2.6 | `22.9862` | `6/1/1/15` | `0` | `0 / 0` | `0.0099` | `61/154` | `0.4756` | `0.0625` |
| `room_02` | **V2.6.1** | **`22.9862`** | **`6/1/1/15`** | **`0`** | **`0 / 0`** | **`0.0099`** | **`61/154`** | **`0.4756`** | **`0.0625`** |
| `friend_bedroom_01` | Legacy | `13.5345` | `10/1/0/15` | `0` | `3 / 3` | `0.3292` | `64/112` | `0.4624` | `0.1030` |
| `friend_bedroom_01` | V2.5 | `13.0121` | `4/1/0/14` | `0` | `7 / 7` | `0.5965` | `52/103` | `0.5182` | `0.1087` |
| `friend_bedroom_01` | V2.6 | `13.0121` | `4/1/0/14` | `0` | `7 / 7` | `0.5965` | `52/103` | `0.5182` | `0.1087` |
| `friend_bedroom_01` | **V2.6.1** | **`13.0121`** | **`4/1/0/11`** | **`2`** | **`0 / 3`** | **`0.3293`** | **`45/98`** | **`0.5423`** | **`0.0776`** |

> **Honest metric caveat**: On `friend_bedroom_01`, `0.2430 m³` of V2.6.1's `0.3293 m³` overlap volume is the intentional nested `mirror_on_furniture` (`Tv_01 × Cabinet_01`); non-mirror overlap volume fell from `0.5965 → 0.0863 m³` (`−85.5%`). On reprojection, eligible detections shifted `103 → 98` because `Appliance_02` and `Stove_01` were rejected and `Tv_01` refined `tv → mirror`; always interpret `IoU 0.5182 → 0.5423` alongside that denominator change. Also, no physical tape measurements exist for `friend_bedroom_01` — never report internal reprojection metrics as tape-measured accuracy.

### Per-Object Diff (V2.6 → V2.6.1)
- `room_01`: `+0 / -0 / ~2` (`Appliance_01`, `Wardrobe_01` tagged `shared_boundary`; geometry unchanged).
- `room_02`: `+0 / -0 / ~0` (**100% invariant**).
- `friend_bedroom_01`: `-3` (`Appliance_02`, `Stove_01` rejected with restore evidence; `Cabinet_02` merged into `Cabinet_04`), `~4` (`Tv_01` `tv → mirror`, `Counter_01` `z: 0.098 → 1.449 m` `adjacent_room`, `Sink_01` `z: 0.118 → 1.469 m` `adjacent_room`, `Chair_01` `shared_boundary` + `ambiguous`).

### Door Classifications (V2.6.1)
- `room_01`: `Door_01` `probable_door_review_storage_overlap (0.50)`, `Door_02` `confirmed_door (0.00)`.
- `room_02`: `Door_01` `probable_door (0.00)`.
- `friend_bedroom_01`: `Door_01` `ambiguous_sliding_wardrobe_suspected (0.90)`!

### Camera Pose Audit (`friend_bedroom_01`)
- `12/16` repaired via 70/30 held-out PnP (`rot_diff = 0.50°..8.22°`); raw median error (12 repaired) `24.865 px` → repaired `3.605 px` → held-out `3.555 px` (`positive_depth_ratio_val = 1.0`).

## 5. Automated Verification & Packages

- **Full regression suite (`outputs/test_suite_2s3_a9p5/receipt.json`, exit `0`)**:
  - Python: **`342 passed, 2 skipped`** (`154.57 s`; skipped: OS symlink privilege, optional `gradio`)
  - JavaScript (Node): **`21/21 passed`** (`638.1 ms`)
  - Strict saved GLB exports: **`6/6 passed`** (`44.43 s`)
- **Offline Chromium Studio (`outputs/webgl_iroer8ju`, exit `0`)**: passed `--headless --offline --sample`.
- **Unity static compatibility (`tests/test_unity_package.py`)**: **`3/3 passed`** (`0.05 s`; Unity Editor not installed — no runtime claim).
- **Playwright real WebGL Studio audit**: **`21` screenshots** captured across all 3 rooms (`v2_6` & `v2_6_1`), **`0` console errors**, **`0` failed requests**.
- **Privacy scan (`python -m tools.review_changes`)**: `11 changed or new paths. 0 flagged.`
- **Archived artifact check**: `166/166` original input SHA-256 hashes in `colab_baseline_riwljr4z` verified matched (`0` mismatched); `outputs/phase0` (`75` files) and `outputs/room_02` (`154` files) untouched. *(Note: the standalone 231-entry hash list was not located on disk; reporting exact verified `166/166` rather than extrapolating.)*
- **Private review packages (local, gitignored, CRC & checksum verified)**:
  - Lightweight archive: `outputs/review/engine_v2_6_1_lightweight_review.zip` (**`2.32 MB`**, `92` entries, `bad_crc=None`)
  - Complete local folder: `outputs/review/engine_v2_6_1_complete_review/` (**`210` checksummed files**, full GLBs, offline Studio, diagnostics, screenshots)

## 6. Remaining Honest Limitations

- Real bathroom doorway (`friend_bedroom_01` `frame_000/001`) remains un-cut inside the pruned 4-wall room (`C_connecting_hallway`, `1.774 m` beyond `Wall_North`); full multi-room recovery belongs to **Engine V3.0**.
- `friend_bedroom_01` walkthrough view (`1.2 m` clear) faces `Cabinet_04` beside suspected sliding wardrobe `Door_01`; resolving `Door_01` / tightening `Cabinet_04` placement is recommended for V2.7.
- `room_01` occluded east window remains unrecovered automatically (curtain-only review candidate retained safely).
- `bedcover` `2×` native cap tiling produces crisp motif detail (`room_01` `4×4`, `friend_bedroom_01` `3×3`) with a noticeable repeat seam; seamless offset/quilting synthesis is a clean future polish item.
- `room_02` `max_clamp_shift_m = 0.678 m` comes from `_attach_wall_prop_flush` pulling `Cabinet_04`, `Cabinet_02`, and `Counter_01` onto kitchen walls; worth auditing wall-attachment tolerances in V2.7.
- Unity 6 Editor runtime tests remain pending (Editor not installed on workstation).
- Keep V2.6.1 **opt-in experimental**; ready to run reserved holdout validation on `friend_bedroom_02.mp4` only after explicit user sign-off.

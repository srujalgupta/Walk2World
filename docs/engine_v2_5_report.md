# Walk2World Reconstruction Engine V2.5 — Engineering Report

Date: `2026-12-25`
Branch: `checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`)
Engine Policy: opt-in `relation_policy="v2_5_clean"` (legacy defaults strictly preserved; `231/231` archived artifacts unchanged)

## 1. Summary of Changes

Engine V2.5 addresses the three primary geometric, structural, and appearance defects surfaced by the independent Engine V2.4 audit — without hardcoding room layouts, object IDs, hues, or measurements:

1. **Structural Decomposition (`src/structural_decomposition.py`)**
   - `analyze_bimodal_vertical_structure` detects genuine bimodal vertical point distributions (lower work surface + observed air gap + elevated upper shelf) using robust height histograms and valley-depth ratios.
   - `decompose_compound_counters` splits compound counter-plus-shelf structures into a floor-supported lower counter and a separate elevated `*_Shelf_01` prop with reversible `parent_compound_id` and `decomposed_from` provenance.
   - Protects unimodal tall solid furniture (refrigerators, wardrobes, pantries, bookshelves) from over-splitting.
   - On `room_02` kitchen (Mode A, cached T4 inputs): `Counter_04` cleanly decomposed into `Counter_04` (`lower_height_m=0.947 m`) and `Counter_04_Shelf_01` (`elevation=1.413 m`, `height=0.28 m`, `gap=0.40 m`, `confidence=0.902`), resolving both `invalid_appliance_interpenetration` cases (**`2 → 0`**).

2. **Occlusion-Aware Furniture Completion & Wall-Contact Evidence (`src/object_completion.py`)**
   - `compute_robust_multiview_envelope` computes robust `p15`/`p85` multi-view horizontal extents across independent views when close-up border clipping causes visibility-weighted shrinkage, enforcing both camera free-space vetoes and **per-axis edge clamping** against adjacent solid furniture.
   - `evaluate_wall_contact` records evidence-backed `single_wall_contact` / `corner_two_wall_contact` gaps without blindly snapping freestanding furniture into corners.
   - On `room_01` bedroom: `Bed_01` expanded from observed `1.292 × 0.613 × 1.313 m` to `1.535 × 0.613 × 1.620 m` (per-axis clamped cleanly against `Cabinet_01`, `Wall_02` gap `0.247 m → 0.032 m`, `overlaps_problematic=0`).

3. **Colour-Independent Material-Aware Fabric Selection (`src/texture_extractor.py`)**
   - Removed the blue/cool hue tier introduced in V2.4.
   - Replaced with `_score_bed_fabric_region`: border-contrast interior plus unsupervised `k=2` texture-first LAB + Laplacian clustering (`material_cluster_fabric`), larger morphological hole-closing (`21×21`), and interior **median** Laplacian homogeneity scoring (`min_side=56`, fallback `28`).
   - Correctly handles white sheets on blue frames, brown sheets on dark frames, and full-width patterned sheets spanning left/right mask borders above a flat wooden footboard.
   - On `room_01` bedroom: `Bed_01_bedcover_albedo.png` cleanly recovered the authentic patterned floral fabric (`frame_006.jpg`, homogeneity `0.98`, `secondary_rgba=[101, 78, 56]` wooden frame) with zero brown footboard bleed and zero hue bias.

4. **CI Reliability Fix (`tests/test_studio_editor.mjs`)**
   - Fixed the `ac60256` GitHub Actions failure (`ENOENT` on gitignored `outputs/room_02/scene_manifest.json`) by guarding that local-only manifest check with `existsSync(...)`.

5. **Studio Auto-Discovery (`viewer/index.html`)**
   - Added Engine V2.5 selector probe (`outputs/engine_v2_5_20261225/v2_5_summary.json`, skipped under `?room=sample`).

## 2. Mode A Results (Cached Real T4 Inputs, Zero Private Measurements)

| Room | Area (m²) | W/D/Win/P | Overlaps (Total / Prob / Review) | Unique Matched (Total Proj) | Coverage | Mean IoU | Unmatched Entities | Pipeline Time / Peak Mem |
|---|---:|---|---|---|---|---:|---|---|
| `room_01` Bedroom | `14.8516` | `6/2/0/6` | `2 / 0 / 2` (grazing) | `32 / 88` (`32` proj) | `36.36%` | `0.5496` | `[]` | `18.73 s` / `429.2 MB` |
| `room_02` Kitchen | `22.9862` | `6/1/1/15` | `3 / 0 / 1` (review) | `65 / 162` (`79` proj) | `40.12%` | `0.4354` | `[]` | `27.01 s` / `397.7 MB` |

Compared to Engine V2.4 (paired `observation_key` diffs):
- `room_01`: unique coverage **`35.23% → 36.36%`** (`common=30`, `mean IoU 0.5684 → 0.5617`, `newly_matched=2`, `lost=1`).
- `room_02`: unique coverage **`37.65% → 40.12%`** (`common=73`, `median IoU 0.4878 → 0.4927`, `mean center err 0.0872 → 0.0851`, `newly_matched=6`, `lost=2`).
- `room_02` overlap breakdown: `invalid_appliance_interpenetration`: **`2 → 0`**, `embedded_sink_in_counter`: `1`, `resting_on_counter`: `1`, `partially_embedded_appliance_review`: `1`.

## 3. Visual & Package Verification

- **Playwright Headless Chromium (`capture_v25_audit.py`)**: **`11/11` passed**, `0` console errors, `0` failed requests.
  - Bedroom walkthrough clear sightline: `2.76 m` spawn → `2.52 m` moved.
  - Kitchen walkthrough clear sightline: `4.20 m` spawn → `3.96 m` moved.
- **Package A (Lightweight ZIP)**: `outputs/engine_v2_5_lightweight_review_20261225.zip` (`11.93 MB`, `40` unique entries, `0` duplicates, `0` broken links; extraction-verified).
- **Package B (Complete Interactive Offline)**: `outputs/engine_v2_5_complete_review_20261225/` (`44` checksummed files, GLBs + offline viewer + `START_REVIEW.bat`, `0` broken links).
- **Final Frozen-Tree Verification (`outputs/test_suite_96fcxru3/receipt.json`, exit `0`)**: Python **`323 passed, 2 skipped`** (`55.96 s`), Node **`19/19`** (`196.1 ms`), `6/6` strict GLB exports (`21.035 s`), offline Chromium (`outputs/webgl_avs8fcm9`, exit `0`), **`231/231` original SHA-256 hashes matched**, `review_changes`: `14 changed or new paths. 0 flagged.`

## 4. Honest Remaining Defects & Limitations

- `room_02`: `Appliance_02` retains a `partially_embedded_appliance_review` contact beside the window-wall upper cupboard; `Appliance_01` visually protrudes slightly forward of the right-side counter edge; initial walkthrough yaw (`4.2 m` clear) faces the bare wing wall rather than toward the kitchen counter cluster.
- `room_01`: `Appliance_01` × `Wardrobe_01` remains `grazing_contact_review` (`0.0153 m³`); `Bed_01` × `Cabinet_01` has a `0.0016 m³` grazing contact; `Door_02` / `Desk_01` physical proximity (`~0.28 m`) is preserved faithfully; curtained window remains unrecovered automatically (`0` windows).
- External/hardware limitations: uncalibrated Mode A scale uncertainty remains; no new metric-depth weights or public datasets downloaded without approval; no continuous real multi-room video yet; Unity 6 Editor not installed locally.

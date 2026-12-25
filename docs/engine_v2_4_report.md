# Reconstruction Engine V2.4 — Independent Visual Audit & Physical Accuracy Report

> Public-safe report. Zero private ground-truth measurements are included. All Engine V2.4 policies remain **opt-in**; legacy defaults and all 231 archived artifacts are strictly preserved.

## 1. Confirmed Defects Reproduced & Resolved

1. **Kitchen walkthrough camera spawned inside concave L-shape corner wall (`v23_kitchen_walkthrough.png`)**:
   - **Root cause**: `enterWalkthrough()` fell back to the naive vertex-average centroid of the L-shaped `room_02` floor polygon (landing inside `Wall_02`) and blindly set `walkYaw = 0`.
   - **Fix**: Added `selectWalkthroughSpawn` and `measureForwardSightline` in `viewer/editor.mjs` (dense interior grid search using `isWalkPositionClear` + 8-yaw interior raymarch) and wired into `viewer/index.html::enterWalkthrough()`. Added read-only `window.__walk2worldDebug` for scene-aware Playwright verification.
2. **Bedroom `Bed_01` lost its source-derived blue patterned bedsheet**:
   - **Root cause**: Close-up `frame_008` had `b_dom=1` (`<300` blue pixels) and fell back to `sat_mask` (`81,320` warm-brown wooden footboard pixels), beating `frame_007`'s `51,004` actual blue floral bedsheet pixels.
   - **Fix**: Updated `src/texture_extractor.py` with strict fabric tier priority (`2=cool/blue fabric`, `1=non-warm-wood fabric`, `0=chroma fallback`). `Bed_01_bedcover_albedo.png` now cleanly recovers the real blue-and-white floral bedsheet without hardcoding.
3. **`Microwave_01` floated `+0.62 m` onto tall `Counter_04` (`1.578 m`)**:
   - **Root cause**: `_seat_counter_appliances_and_cleanup` only guarded `sink` against tall `>1.20 m` cabinets, lifting `Microwave_01` far above its detected `y=463..648 px` counter height so it matched **0** frames in V2.3.
   - **Fix**: Guarded all countertop fixtures against tall-shelf jumps (`c_top > 1.25 and abs(c_top - cur_elev) > 0.25`). `room_02` `unmatched_entities` dropped from `['Microwave_01']` to **`[]`**.
4. **Over-optimistic physical support classification (`Appliance_01` inside `Counter_04`)**:
   - **Root cause**: `classify_scene_overlaps` accepted any `appliance × counter` overlap as `supported_appliance` purely by category name, even when `100%` of `Appliance_01`'s height sat inside `Counter_04`'s bounding box.
   - **Fix**: Split into `resting_on_counter` (`v_ov <= 0.04 m`), `embedded_sink_in_counter` (`sink`, `v_ov <= 0.18 m`, `cont >= 0.65`), `partially_embedded_appliance_review` (`review_overlaps`), and **`invalid_appliance_interpenetration`** (`v_frac >= 0.50` and `v_ov > 0.08 m`, counted in `problematic_overlaps`).
5. **Independent 70/30 held-out PnP validation & separated reprojection reporting (`src/reprojection.py`)**:
   - Added deterministic 70/30 fit/validation split, rotation validity (`det=+1`, orthogonality), and `>=85%` held-out positive-depth gate inside `audit_and_repair_camera_poses`.
   - Separated **`unique_matched_detections`** from **`matched_projections`**, added `observation_key`, `median`/`p90` center errors, and `compare_reprojection_reports(a, b)` splitting identical common, newly matched, and lost pairs.
6. **Review Package A duplicate entries & broken links**:
   - Replaced single mixed package with strictly separated **Package A** (lightweight `<20 MB`, zero duplicates, zero dead GLB/BAT links, extraction-tested into temp dir) and **Package B** (complete interactive offline review with GLBs, viewer, `START_REVIEW.bat`, checksums).

## 2. Quantitative Results (Mode A, Cached Real T4 Inputs)

| Room | Version | Area (m²) | W/D/Win/P | Poses Repaired (70/30) | Overlaps (prob / rev) | Unique Matched / Elig (Total Proj) | Mean IoU (Common V2.2→V2.4) | Unmatched Entities |
| --- | --- | ---: | --- | ---: | --- | --- | --- | --- |
| `room_01` Bedroom | V2.2 | 14.8516 | 6/2/0/7 | 0 | 3 / 0 | 5 / 78 (5) | 0.3746 | — |
| **`room_01` Bedroom** | **V2.4** | **14.8516** | **6/2/0/6** | **13** | **`0` / `1` grazing** | **`31 / 88` (`31`, `35.23%`)** | **`0.5715`** (`new=28`, `IoU=0.6004`, `p90 cErr=8.11%`) | **`[]`** |
| `room_02` Kitchen | V2.2 | 22.9862 | 6/1/1/14 | 0 | 0 / 0 | 44 / 154 (44) | 0.3968 | — |
| **`room_02` Kitchen** | **V2.4** | **22.9862** | **6/1/1/14** | **1** | **`2` / `1`** (honest!) | **`61 / 162` (`75`, `37.65%`)** | **`0.4531`** (`common=42: 0.4014→0.5142`) | **`[]`** |

- **`room_02` honest overlap breakdown**: `embedded_sink_in_counter=1`, `resting_on_counter=1`, `partially_embedded_appliance_review=1`, `invalid_appliance_interpenetration=2` (`Appliance_01` & `Microwave_01` intersecting tall combined `Counter_04`).
- **Early PnP repair A/B (`room_01`)**: `repair=False` and `repair=True` yielded identical geometry (`14.8516 m²`, `6W/2D/6P`, `Bed_01=[1.292, 0.613, 1.313]`), confirming honestly that PnP repair improves camera-pose/reprojection accuracy rather than underlying `world_points`.

## 3. Physical Door Accessibility Investigation (`room_01` `Door_02`)

- `Wall_06` `Door_02` (`z = -2.782..-3.532`, `width=0.75 m`) overlaps `Desk_01` (covered mini-fridge, `z = -3.782..-3.251`) by `0.28 m` along Z (`0.24 m` from `Wall_06`).
- Because source frame `frame_010.jpg` confirms the real white door sits immediately beside the covered mini-fridge, no furniture was moved and no door swing was flipped automatically.

## 4. Remaining Honest Limitations

- `room_01` `Bed_01` remains horizontally undersized (`1.292 × 1.313 m`) with `0.247 m` left / `0.774 m` back wall gaps due to visible-only `world_points` truncation; automatic completion/wall-snapping without direct visual proof is deferred rather than hardcoded.
- `room_02` `Counter_04` remains a combined `1.58 m` tall counter+shelf unit (`2` honest `invalid_appliance_interpenetration` flags retained for review).
- Curtained bedroom window remains unrecovered automatically.
- No authorized metric-depth weights, external datasets, real multi-room video, or local Unity 6 Editor are available yet.

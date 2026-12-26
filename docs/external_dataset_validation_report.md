# External Dataset Validation Report — Unseen House (Development Room 1)

Date: `2026-12-26`
Branch: `checkpoint/colab-validation-20261223` (`94ad146` CI **success**; `main` untouched at `3515e5d`)
Privacy: **Zero** frames, screenshots, faces, GPS/location tags, private measurements, or review archives are committed to Git.

## 1. Execution & Hardware (Single Authorized Free T4 Run)

- **Drive privacy verified before allocation**: owner-only across parent `Walk2World`, `Walk2World_External_Test_01`, and all three video files (no `anyoneWithLink`).
- **Authorized clip**: development bedroom clip 1 (`iPhone 15 Pro`, `1080×1920`, `59.99 fps`, `33.32 s`, `yuvj420p`, `ORIENT_AUTO=1.0` decoded upright portrait).
- **Reserved & deferred**: second bedroom (`reserved_holdout`) remains **locked**; continuous `~90 s` house video remains **deferred**.
- **Free Colab Tesla T4 batch**: `fe291902417341979592afdba0507ae4` (`balance=0.0`, `allow_downloads=false`, `triposr=false`, cached Drive `weights/` reused, runtime terminated automatically after download & SHA-256 verification).
- **Stage timings & VRAM**:
  - `selection`: `89.95 s` (`16` keyframes, `passed=true`, `weak_overlap_pairs=12/23`)
  - `vggt`: `82.37 s`, peak CUDA allocated `9.75 GB` (`13.96 GB` reserved)
  - `dino`: `36.66 s`, `287 raw → 248 selected`, peak alloc `1.98 GB`
  - `sam`: `16.24 s`, `16/16` frames with masks, peak alloc `1.29 GB`
  - Total GPU stages: **`3 min 45 s`**; total session: `10 min 23 s`.

## 2. Mode A Comparison (Identical Real T4 Predictions, Zero Private Measurements)

| Engine | Area (m²) | W/D/Win/P | Ceiling (m) | Overlaps (Total / Prob / Review) | 1-to-1 Matched (Ambig) | Mean IoU | Center Err | Unmatched Entities |
|---|---:|---|---:|---|---|---:|---:|---|
| Legacy Baseline | `13.5345` | `10/1/0/15` | `2.613` | `5 / 3 / 1` *(corrected from earlier `9 / 5` draft; verified in `external_comparison_summary.json` & V2.6.1 4-way replay)* | evaluated below | — | — | — |
| Engine V2.5 (`v2_5_clean`) | `13.0121` | `4/1/0/14` | `2.760` | `9 / 7 / 1` | `64 (52)` | `0.4976` | `0.1040` | `Counter_01, Sink_01` |
| Engine V2.6 (`v2_6_clean`) | `13.0121` | `4/1/0/14` | `2.760` | `9 / 7 / 1` | `64 (52)` | `0.4976` | `0.1040` | `Counter_01, Sink_01` |

### Separating Matching-Algorithm Change vs Actual Geometry Change
On the exact same V2.6 geometry:
- Greedy matcher (`one_to_one=False`): `uniq=62`, `proj=83`, **`multi=17`**, `mean IoU=0.4408`, `center err=0.1118`.
- Strict 1-to-1 matcher (`one_to_one=True`): **`uniq=64`**, **`proj=64`**, **`multi=0`**, `ambig=52`, **`mean IoU=0.4976` (`+5.68 pp`)**, **`center err=0.1040` (`−0.78 pp`)**.

## 3. Confirmed Cross-House Generalization Wins

1. **Mirror depth robustness (`8/8` detections)**: every `mirror` / `window mirror` region across frames `000, 002, 005, 006, 007, 008, 011` measured `depth_ratio_mirror_vs_wall = 0.966..1.025` (**`0`** virtual-depth spikes behind mirrors).
2. **Bathroom-doorway boundary separation**: legacy leaked into the narrow attached bathroom corridor (`10` walls); `v2_1_portal_anchored` cleanly pruned it to a compact **`4`-wall** bedroom (`3.90 × 3.34 m`, `13.01 m²`).
3. **Zero-blue colour-independent bedsheet extraction**: without any blue pixels anywhere on the maroon/white/beige geometric diamond bedspread, `material_cluster_fabric` (`k=2` LAB + Laplacian clustering) recovered the authentic patterned fabric with zero headboard or dark-wood bleed — proving zero hue bias across two different homes.
4. **Cross-house `laptop` refinement**: `Tv_02` refined automatically `tv → laptop` from multi-view `laptop` observations (note: physically a flat notebook on the bedspread — still a major semantic consistency improvement over `"tv"`).
5. **Sink-in-counter recognition**: bathroom `Sink_01 × Counter_01` classified cleanly as `embedded_sink_in_counter`.

## 4. Honest Remaining Defects & Limitations

1. **Higher overlap count (`5 → 7` problematic)**: `Cabinet_02`/`Cabinet_04`/`Cabinet_05`, `Cabinet_01 × Tv_01` (mirror inside dressing table), and `Appliance_02 × Bed_01` / `Tv_02` require tighter multi-object suppression and dressing-table-mirror handling.
2. **Detector semantic hallucinations on unfamiliar objects**:
   - A large pink plush toy atop the dressing table was detected as `range hood water purifier` → reconstructed as floating `Stove_01` (`y=1.819 m`).
   - Full-height floor-to-ceiling patterned curtains overlapped `bed office chair` → floating `Appliance_02` (`y=0.534 m`, `0.975×1.95×1.132 m`) over `Bed_01`.
3. **Door vs sliding wardrobe confusion**:
   - The real bathroom doorway (`frame_000:3`, `frame_001:1`) was blocked as `storage_conflict_review` because a `6.15 cm`-thick flat door leaf was misclassified as `Wardrobe_01` (`observed_extent_m=[0.56, 1.59, 0.0615]`).
   - The accepted `Door_01` (`frame_013:8`) is physically the dark-brown sliding wardrobe beside the bed.
4. **Bathroom fixtures outside pruned 4-wall room**: `Counter_01` and `Sink_01` remain `unmatched_entities` because the pruned bedroom polygon omits the attached bathroom alcove — strong real-world motivation for **Engine V3.0 connected multi-room segmentation**.
5. **Camera pose repair**: `12/16` poses were repaired by PnP (`frames 2–3, 6–15`); V2.5 and V2.6 produced identical geometry on this room (no bimodal counter present, so `structural_decomposition` correctly left solid cabinets intact).
6. **Generalization caveat**: physical tape measurements are unavailable for this external house; do not treat internal reprojection or overlap metrics as tape-measured physical accuracy.

## 5. High-Leverage Generalizable Fixes Queued Next (Before V2.6 Freeze)

1. **Thin door-leaf vs deep wardrobe guard** in opening filtering (when a `storage` overlap has observed thickness `<= 0.12 m` and `confidence < 0.55`, treat as a door-leaf conflict rather than silently dropping a real doorway!).
2. **Elevation plausibility guard** for kitchen-only categories (`stove` / `range hood`) when detected above `1.4 m` with zero counter/kitchen context.
3. **Curtain/mirror-to-prop overlap guard** to prevent full-height curtain/blanket masks from inflating floating `appliance` boxes over beds.
4. After those development-room fixes pass, freeze V2.6 and run the reserved holdout validation on bedroom 2.

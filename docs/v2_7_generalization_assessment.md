# Walk2World V2.7 Cross-House Generalization Assessment

Evaluates frozen **Engine V2.6.5 RC1 (`ae432ef`)** honestly across **all 4 authorized environments** without changing any reconstruction threshold or tuning against any unseen room:

- `room_01` — original development bedroom (`478×850`, `29.99 fps`, blurry `29.2%`, weak overlap `8/23`)
- `room_02` — original regression kitchen (`478×850`, `29.98 fps`, blurry `8.3%`, weak overlap `3/23`)
- `friend_bedroom_01` — external development bedroom (`1080×1920`, `59.99 fps`, blurry `4.2%`, weak overlap `12/23`)
- **`friend_bedroom_02`** — **blind external validation bedroom** (`1080×1920`, `59.99 fps`, **blurry `0.0%`, weak overlap `1/23`**)

## 1. Side-by-Side Frozen V2.6.5 RC1 Comparison

| Metric | `room_01` | `room_02` | `friend_bedroom_01` | `friend_bedroom_02` (Blind) |
|---|---:|---:|---:|---:|
| Floor area (m²) | `14.8516` | `22.9862` | `13.0121` | `9.8539` |
| Ceiling height (m) | `2.496` | `2.692` | `2.760` | `2.594` |
| Walls | `6` | `6` | `4` | `6` |
| Doors / Ambiguous / Windows | `2 / 0 / 0` | `1 / 0 / 1` | `0 / 1 / 0` | `2 / 0 / 1` |
| Props (`Rejected`) | `6 (0)` | `15 (0)` | `12 (2)` | `12 (0)` |
| Fixed eligible detections | `102` | `172` | `143` | `141` |
| Matched (`Coverage`) | `33 (32.4%)` | `71 (41.3%)` | `57 (39.9%)` | `81 (57.4%)` |
| Matched `mIoU` / Zero-filled `zIoU` | `0.5385 / 0.1742` | `0.4749 / 0.1960` | `0.4626 / 0.1844` | `0.4155 / 0.2387` |
| Center error (`rel diag`) | `0.0699` | `0.0778` | `0.0828` | `0.1022` |
| Raw / Phys overlap vol (m³) | `0.0170 / 0.0170` | `0.0099 / 0.0099` | `0.5178 / 0.2749` | `0.7736 / 0.7736` |
| Legacy / V2.6.1 / Phys overlaps | `0 / 0 / 2` | `0 / 0 / 3` | `4 / 1 / 6` | `5 / 4 / 6` |
| Direct free floor visibility (%) | `91.36%` | `90.62%` | `78.12%` | `48.57%` |
| Boundary abstained | `true` | `false` | `false` | `false` |

## 2. Capability-by-Capability Generalization Verdict

| Capability | Verdict | Evidence Across 4 Rooms |
|---|---|---|
| **VGGT pose & capture-quality scaling** | **Generalized successfully** | Clean parallax (`1/23` weak pairs) yielded `0/16` pose repairs on `friend_bedroom_02` and consistent `57.4%` fixed detection coverage (`81/141`). |
| **Concave / L-shaped room boundary** | **Generalized successfully** | Faithfully captured `friend_bedroom_02`'s real corridor + L-shaped sleeping bay (`6W`, `9.85 m²`) without hallway collapse or over-pruning. |
| **Authoritative Studio selector & rendering** | **Generalized successfully** | Zero stale `"Archived"` labels, exact dynamic readout (`friend_bedroom_02 — Engine 2.6.5 (9.85 m², 2D/1W, 12P)`), `0` console/HTTP errors. |
| **Non-door storage shrine suppression** | **Generalized successfully** | Wooden home shrine (`f06:12`, `f11:11`) cleanly held back as `uncertain` (`storage_conflict_review`) instead of becoming a false door. |
| **Room ownership & bleed prevention** | **Partially generalized** | Zero false `adjacent_room` bleed (`0`) on `friend_bedroom_02`, but tight study alcove caused `6/12` props marked `shared_boundary` and `1` `uncertain_ownership`. |
| **Camera composition / overview visibility** | **Partially generalized** | Safe interior spawn found, but narrow corridor + furniture occlusion dropped direct free-floor visibility to `48.57%` (vs `78–91%` in prior rooms). |
| **Semantic validation (`v2_6_1+`)** | **Failed to generalize** | Rejected **`0`** false positives on `friend_bedroom_02` despite a **ceiling-height `Stove_01` (`y=2.19 m`, `'range hooder'`)** and a **giant `1.54×1.65 m` `Appliance_01`** merging an AC with a curtain! Overfit to `friend_bedroom_01`'s exact compound string/elevation profile. |
| **Duplicate clustering & merging** | **Failed to generalize** | Merged **`0`** duplicates even when `Desk_01` and `Counter_01` had **`footprint_iou=0.786` & `containment_min=1.0`** (`0.223 m³` overlap). |
| **Door vs wardrobe / hinged closet door** | **Failed to generalize** | `Door_02` on `friend_bedroom_02` is a **full-height hinged brown wardrobe door** — the exact same failure class as `friend_bedroom_01`'s sliding wardrobe (`Door_01`). |
| **Window vs framed artwork/portrait** | **Failed to generalize** | Framed wall portrait (`f05/f06/f11`) became `Window_01` while the real curtained window behind the bed was missed. |
| **Derivative texture cache parity** | **Minor bug discovered** | Warm cache hit omitted `props[i].texture_source` (`"blended"`) on all 12 props despite byte-identical geometry (`87.2 s → 15.4 s`). |

## 3. Honest Assessment of Engine Progress (V2.5 → V2.6.5)

Across **all three untouched rooms** (`room_01`, `room_02`, `friend_bedroom_02`), floor polygons, wall counts, and ceilings stayed largely frozen after V2.5. On `friend_bedroom_02`:

1. **`legacy → v2_5/v2_6`** delivered real localization gains (`common=79`, `+0.0123` IoU).
2. **`v2_6_2 → v2_6_3..v2_6_5`** produced **zero change** on `81` common observations (`Δ = 0.0000`); the apparent `+0.0150` `matched_mean_iou` lift came solely from dropping 4 low-IoU `tv` matches after thinning `Tv_01` (`zero_filled_mean_iou` fell `0.2414 → 0.2387`).
3. **Physical overlap volume** actually rose slightly (`legacy 0.7414 → v2_6_5 0.7736 m³`) with `6` unresolved/review pairs because neither duplicate suppression nor AC/curtain separation fired.

## 4. Generalizable Engineering Priorities for Next Development Cycle (V2.8 / V3.0 Prep)

No room-specific hacks should be added. Every fix below is generally motivated across unseen indoor scenes:

1. **Generalize kitchen-only / ceiling-height semantic guards**: any `stove`/`oven`/`range hood`/`water purifier` observation inside a dominant sleeping-room context (presence of `bed` + absence of confirmed `sink`/`refrigerator`), or floating `>1.8 m` with compact aspect ratio, should be reclassified as **`air_conditioner` candidate / `ambiguous_appliance`** rather than a ceiling-mounted stove — preserving raw detector labels and confidence honestly.
2. **Co-located cross-category duplicate merging**: generalize V2.6.2's same-wall storage merge to cover compatible flat-top pairs (`desk` ↔ `counter` ↔ `table`) when `containment_min >= 0.85` and `vertical_overlap_ratio >= 0.80`, retaining both labels in `alternative_semantic_labels`.
3. **Generalize wardrobe-door rejection beyond sliding panels**: check whether a `door` candidate is flush with an interior storage carcass/cabinet alcove (depth discontinuity vs open room depth + hinged handle/frame proximity + parallel cabinetry plane) so both **sliding and hinged wardrobes** are demoted to `ambiguous_opening_candidates`.
4. **Window vs wall-mounted artwork / framed portrait check**: require depth transmission/bright glazing or curtain-rod framing cues before promoting small rectangular wall detections to `window`, lowering false-positive wall-art windows while detecting curtained windows via curtain-anchored hypotheses.
5. **Cross-height AC vs curtain separation**: prevent `air conditioner` (high, wide-and-short `y > 1.8 m`) detections from merging into vertical `curtain`/`wardrobe` point clusters below them.
6. **Bed length/truncation & corridor spurious-prop guard**: avoid creating full-depth `desk` props from thin doorway-jamb slivers inside narrow `<=1.2 m` corridors directly blocking entry door sweeps.
7. **Fix derivative texture cache parity**: persist and restore `props[i].texture_source` inside `src/texture_cache.py` so cold and warm `scene_manifest.json` files are byte-identical.
8. **Keep `friend_full_house_01.mp4` strictly locked** until the next user-authorized Engine V3.0 multi-room milestone.

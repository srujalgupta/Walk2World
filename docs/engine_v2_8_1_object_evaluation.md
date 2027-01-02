# Walk2World Engine V2.8.1 — Object Evaluation, Semantic Fixes & Category Audit

**Date**: 2027-01-02  
**Engine**: Opt-in `relation_policy="v2_8_1_clean"` (`engine_version="2.8.1"`)  
**Evaluator**: Fixed-denominator one-to-one raw-detection reprojection (`room_01=102`, `room_02=172`, `friend_bedroom_01=143`, `friend_bedroom_02=141`).  
**Note**: `friend_bedroom_02` is **post-blind development data** (no longer blind validation). No private measurements entered Mode A inference.

## 1. Opt-In Semantic Corrections in V2.8.1 (`src/semantic_classification.py`)

1. **Curtain/Blinds vs. Low-Confidence Storage (`enable_curtain_vs_storage_reject=True`)**: rejects low-confidence (`< 0.45`) `wardrobe`, `cabinet`, or `bookshelf` clusters only when dominated by a higher-or-equal-scoring `curtain` or `blinds` detection at `IoU >= 0.85` on **`>= 2` distinct frames**. Retains full evidence (`curtain_co_location_hits`, `decision_state="rejected_with_evidence"`, `manual_review_required=True`) for lossless Studio restoration.
2. **Post-Thinning Desktop Monitor Subtype (`apply_monitor_subtype_post_thin_v281()`)**: runs *after* `apply_thin_physical_geometry_v263()`, fixing the V2.8.0 stage-ordering miss where thin displays (`depth <= 0.14 m`) were not yet thinned when the semantic validator ran. On `friend_bedroom_02`, `Tv_01` (`0.38 × 0.258 × 0.044 m`, `elevation_m=0.928 m`) now receives `semantic_subtype="monitor"`, `display_name="Monitor"`, `stylized_asset_hint="monitor"`, with evidence `post_thin_desk_monitor_depth=0.044m_elev=0.93m_host=None`.

## 2. Four-Room Ablation & Fixed-Denominator Results

| Room | Variant | Walls/Doors/Amb/Win/Props | Rej | Mrg | Overlap Vol (m³) | Pen Props | Matched / Eligible | Matched IoU | Zero-Filled IoU | Centre Err |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `room_01` | `v2_6_5` | `6/2/0/0/6` | `0` | `2` | `0.01695` | — | `33/102` | `0.5385` | `0.1742` | `0.0699` |
| `room_01` | `v2_8_0` | `6/2/0/0/6` | `0` | `2` | `0.01695` | — | `33/102` | `0.5385` | `0.1742` | `0.0699` |
| `room_01` | `v2_8_1_clean` | `6/2/0/0/6` | `0` | `2` | `0.01695` | `1` | `33/102` | **`0.5402`** | **`0.1748`** | **`0.0696`** |
| `room_02` | `v2_6_5` / `v2_8_0` / `v2_8_1_clean` | `6/1/0/1/15` | `0` | `1` | `0.00991` | `0` | `71/172` | `0.4749` | `0.1960` | `0.0778` |
| `friend_bedroom_01` | `v2_6_5` / `v2_8_0` / `v2_8_1_clean` | `4/0/1/0/12` | `2` | `0` | `0.27485` | `0` | `57/143` | `0.4626` | `0.1844` | `0.0828` |
| `friend_bedroom_02` | `v2_6_5` | `6/2/0/1/12` | `0` | `0` | `0.77365` | — | `81/141` | `0.4155` | `0.2387` | `0.1022` |
| `friend_bedroom_02` | `v2_8_0` | `6/1/2/0/10` | `1` | `1` | `0.28917` | — | `68/141` | `0.5172` | `0.2494` | `0.0793` |
| `friend_bedroom_02` | `v2_8_1_conc` | `6/1/2/0/10` | `1` | `1` | `0.28464` | **`0`** | `68/141` | `0.5122` | `0.2470` | `0.0794` |
| `friend_bedroom_02` | `v2_8_1_curt` | `6/1/2/0/9` | `2` | `1` | `0.12993` | `2` | `64/141` | **`0.5546`** | **`0.2517`** | **`0.0744`** |
| `friend_bedroom_02` | `v2_8_1_mon` | `6/1/2/0/10` | `1` | `1` | `0.28917` | `2` | `68/141` | `0.5172` | `0.2494` | `0.0793` |
| `friend_bedroom_02` | `v2_8_1_clean` | `6/1/2/0/9` | `2` | `1` | **`0.12540`** | **`0`** | `64/141` | **`0.5469`** | **`0.2482`** | **`0.0750`** |

On `room_01`, all `+0.172 pp` came from `bed` (`3` observations improved, `0` regressed; `bed` mean IoU `0.7341 → 0.7422`, `zero_filled_iou 0.6423 → 0.6494`). Zero observations were reassigned or dropped on `room_01`, `room_02`, or `friend_bedroom_01`.

## 3. Category Breakdown & Leave-One-Category-Out (`friend_bedroom_02`, V2.6.5 → V2.8.1)

| Category | Eligible | Matched (A→B) | Common | Improved / Regressed | Lost | Mean IoU (A→B) | Zero-Filled (A→B) | Common Mean Δ (pp) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `appliance` | `32` | `16 → 11` | `11` | `9 / 1` | `5` | `0.1974 → 0.7102` | `0.0987 → 0.2441` | **`+8.312`** |
| `wardrobe` | `16` | `15 → 11` | `11` | `6 / 4` | `4` | `0.3054 → 0.4695` | `0.2863 → 0.3228` | **`+2.747`** |
| `desk` | `8` | `6 → 6` | `6` | `3 / 2` | `0` | `0.3669 → 0.3899` | `0.2752 → 0.2924` | `+0.216` |
| `bed` | `11` | `11 → 11` | `11` | `0 / 0` | `0` | `0.6757 → 0.6718` | `0.6757 → 0.6718` | `−0.069` |
| `chair` | `12` | `11 → 11` | `11` | `0 / 0` | `0` | `0.6915 → 0.6915` | `0.6338 → 0.6338` | `0.000` |
| `cabinet` | `5` | `2 → 2` | `2` | `0 / 0` | `0` | `0.3380 → 0.3380` | `0.1352 → 0.1352` | `0.000` |
| `counter` | `9` | `9 → 7` | `7` | `0 / 4` | `2` | `0.2456 → 0.1441` | `0.2456 → 0.1121` | `−1.374` |
| `door` | `17` | `8 → 5` | `5` | `0 / 0` | `3` | `0.5312 → 0.6009` | `0.2500 → 0.1767` | `0.000` |
| `window` | `11` | `3 → 0` | `0` | `0 / 0` | `3` | `0.5125 → 0.0000` | `0.1398 → 0.0000` | `0.000` |

**Leave-one-category-out (common observations, V2.6.5 → V2.8.1)**:

- **`without_appliance` (`n=53`): `0.4946 → 0.5130 (+1.835 pp)`** — proves the V2.8.1 gain is **not** solely due to fixing the air conditioner.
- `without_wardrobe` (`n=53`): `0.4774 → 0.5629 (+8.556 pp)`
- `without_cabinet` (`n=62`): `0.4521 → 0.5536 (+10.149 pp)`
- `without_desk` (`n=58`): `0.4570 → 0.5631 (+10.611 pp)`
- `without_door` (`n=59`): `0.4357 → 0.5423 (+10.665 pp)`
- `without_chair` (`n=53`): `0.3982 → 0.5169 (+11.873 pp)`
- `without_bed` (`n=53`): `0.4014 → 0.5210 (+11.956 pp)`
- `without_counter` (`n=57`): `0.4705 → 0.5963 (+12.583 pp)`

## 4. Observation Reassignment & Dropped-Observation Audit (`friend_bedroom_02`)

**Common matched set (`n=64`)**: V2.6.5 **`0.4486`** → V2.8.1 **`0.5469`** (**`+9.83 pp`**).

Notable reassignments (honestly showing both regressions and gains):

- **Regressions**: `f02:d11` (`Wardrobe_01 → Cabinet_02`, `0.6473 → 0.2380`, `−0.4093`), `f03:d08` (`Wardrobe_01 → Cabinet_02`, `0.6306 → 0.2615`, `−0.3691`), `f08:d14` (`Counter_01 → Counter_02`, `0.6438 → 0.2494`, `−0.3944`), `f09:d00` (`Counter_01 → Counter_02`, `0.4260 → 0.1721`, `−0.2539`), `f07:d03` (`Counter_01 → Desk_02`, `0.3643 → 0.1474`, `−0.2169`), `f07:d10` (`Cabinet_02 → Cabinet_01`, `0.3502 → 0.1927`, `−0.1575`), `f09:d09` (`Cabinet_02 → Cabinet_01`, `0.3570 → 0.1964`, `−0.1606`), `f08:d05` (`Counter_02 → Desk_02`, `0.1391 → 0.1248`, `−0.0143`), `f02:d01` (`Stove_01 → Appliance_01`, `−0.0023`), `f04:d05` (`Stove_01 → Appliance_01`, `−0.0346`).
- **Gains**: `f11:d15` (`Wardrobe_01 → Cabinet_01`, `0.0694 → 0.7871`, **`+0.7177`**), `f05:d07` (`Wardrobe_01 → Cabinet_01`, `0.1117 → 0.8114`, **`+0.6997`**), `f06:d08` (`Wardrobe_01 → Cabinet_01`, `0.2873 → 0.7957`, **`+0.5084`**), `f09:d05` (`Wardrobe_01 → Cabinet_02`, `0.3279 → 0.5960`, `+0.2681`), `f07:d05` (`Wardrobe_01 → Cabinet_02`, `0.3043 → 0.5530`, `+0.2487`).

**All `17` dropped observations vs V2.6.5**:

- `3` demoted `Window_01` wall-art detections (`f05:d14`, `f06:d09`, `f11:d13`).
- `3` demoted `Door_02` alcove-cabinet detections (`f07:d09`, `f09:d06`, `f10:d03`).
- `3` rejected duplicate `Stove_01` detections (`f13:d11`, `f14:d11`, `f15:d15`).
- `2` merged duplicate `Counter_01 → Desk_01` detections (`f10:d08`, `f15:d12`).
- `1` rejected curtain-dominated `Wardrobe_01` detection (`f04:d07`, `prev_iou=0.5917`).
- `5` competition / geometry-shift drops (`f02:d08` `range hooder`, `f04:d00` `air conditioner`, `f05:d08` / `f06:d10` / `f11:d10` `cabinet wardrobe`, all previously low-IoU `0.1165–0.2152`).

## 5. Remaining Object-Level Limitations

- `Counter_02` / `Desk_02` on `friend_bedroom_02` have low matched IoU (`0.1474` / `0.1361`) due to narrow corridor sliver and shrine dual-component grouping (`Cabinet_01 × Counter_02`).
- `Tv_01` has `6` eligible raw detections with `0` matched at the threshold because the display is small/thin (`0.38 × 0.258 × 0.044 m`), though its subtype is now accurately labeled `monitor`.
- `friend_bedroom_01` still retains `Cabinet_02 × Cabinet_04` (`0.15218 m³`) and chair-adjacent cabinet overlaps pending generalizable assembly/chair clearance work.

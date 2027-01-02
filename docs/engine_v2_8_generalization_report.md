# Engine V2.8 — Four-Room Generalization & Ablation Report

> **Dataset honesty note:** `friend_bedroom_02` served as the blind validation dataset in **V2.7 (`v2_6_5_rc1`)**. Following blind freeze and review, it is now **post-blind development data** for V2.8. Never report V2.8 metrics on `friend_bedroom_02` as independent blind validation. **`friend_full_house_01.mp4` remains strictly locked.**

## 1. Four-Room Before-and-After Comparison (Fixed Eligible Denominators)

| Room (`n`) | Version | W/D/Amb/Win/P | Rej / Mrg / ESplit | Ov (Leg/V2.6.1/Phys) | Vol (m³) | Matched | `mIoU` | `zIoU` | `cErr` |
|---|---|---|---:|---|---:|---:|---:|---:|---:|
| `room_01` (`102`) | `legacy` | `6/0/0/0/9` | `0 / 0 / 0` | `2 / 2 / N/A` | `0.4592` | `15` | `0.3624` | `0.0533` | `0.1608` |
| `room_01` (`102`) | `v2_6_5` | `6/2/0/0/6` | `0 / 2 / 0` | `0 / 0 / 2` | `0.0169` | `33` | `0.5385` | `0.1742` | `0.0699` |
| **`room_01` (`102`)** | **`v2_8_clean`** | **`6/2/0/0/6`** | **`0 / 2 / 0`** | **`0 / 0 / 2`** | **`0.0169`** | **`33`** | **`0.5385`** | **`0.1742`** | **`0.0699`** |
| `room_02` (`172`) | `legacy` | `6/1/0/1/17` | `0 / 0 / 0` | `3 / 3 / N/A` | `0.5432` | `81` | `0.5009` | `0.2359` | `0.0804` |
| `room_02` (`172`) | `v2_6_5` | `6/1/0/1/15` | `0 / 1 / 0` | `0 / 0 / 3` | `0.0099` | `71` | `0.4749` | `0.1960` | `0.0778` |
| **`room_02` (`172`)** | **`v2_8_clean`** | **`6/1/0/1/15`** | **`0 / 1 / 0`** | **`0 / 0 / 3`** | **`0.0099`** | **`71`** | **`0.4749`** | **`0.1960`** | **`0.0778`** |
| `friend_bedroom_01` (`143`) | `legacy` | `10/1/0/0/15` | `0 / 0 / 0` | `3 / 3 / N/A` | `0.3292` | `68` | `0.4213` | `0.2003` | `0.1102` |
| `friend_bedroom_01` (`143`) | `v2_6_5` | `4/0/1/0/12` | `2 / 0 / 0` | `4 / 1 / 6` | `0.2748` | `57` | `0.4626` | `0.1844` | `0.0828` |
| **`friend_bedroom_01` (`143`)** | **`v2_8_clean`** | **`4/0/1/0/12`** | **`2 / 0 / 0`** | **`4 / 1 / 6`** | **`0.2748`** | **`57`** | **`0.4626`** | **`0.1844`** | **`0.0828`** |
| `friend_bedroom_02` (`141`) | `legacy` | `6/2/0/1/12` | `0 / 0 / 0` | `5 / 5 / N/A` | `0.7414` | `83` | `0.3945` | `0.2322` | `0.1071` |
| `friend_bedroom_02` (`141`) | `v2_6_5` | `6/2/0/1/12` | `0 / 0 / 0` | `5 / 4 / 6` | `0.7736` | `81` | `0.4155` | `0.2387` | `0.1022` |
| **`friend_bedroom_02` (`141`)** | **`v2_8_clean`** | **`6/1/2/0/10`** | **`1 / 1 / 1`** | **`1 / 1 / 3`** | **`0.2892`** | **`68`** | **`0.5172`** | **`0.2494`** | **`0.0793`** |

## 2. Common-Observation Separation (Genuine Improvement vs Observation Removal)

| Room | Common (`v2_6_5` vs `v2_8_clean`) | `v2_6_5` Common IoU | `v2_8_clean` Common IoU | `Δ` | Changed | Lost | Gained |
|---|---:|---:|---:|---:|---:|---|---|
| `room_01` | `33` | `0.5385` | `0.5385` | **`0.0000`** | `0` | `[]` | `[]` |
| `room_02` | `71` | `0.4749` | `0.4749` | **`0.0000`** | `0` | `[]` | `[]` |
| `friend_bedroom_01` | `57` | `0.4626` | `0.4626` | **`0.0000`** | `0` | `[]` | `[]` |
| **`friend_bedroom_02`** | **`68`** | **`0.4394`** | **`0.5172`** | **`+0.0778`** | **`20`** | `13` (demoted/rejected/merged false positives!) | `[]` |

### Why `friend_bedroom_02` Lost `13` Fixed Raw-Detection Matches (Honest Accounting)
- `f02:d08` (ceiling `Stove_01` `'range hooder'`) — **false positive rejected**
- `f05:d14`, `f06:d09`, `f11:d13` (`Window_01` framed family portrait) — **false positive demoted**
- `f07:d09`, `f09:d06`, `f10:d03` (`Door_02` hinged wardrobe door) — **false positive demoted**
- `f04:d00`, `f10:d08`, `f13:d11`, `f14:d11`, `f15:d12`, `f15:d15` — duplicate/boundary observations after pruning `Appliance_01`'s weak curtain outliers and merging `Counter_01` into `Desk_01`.
- **Crucial proof**: even **strictly on the `68` identical common observations**, IoU jumped from `0.4394` to **`0.5172` (`+7.78 pp`)** — proving genuine 3D geometric improvement on real objects (primarily `Appliance_01` snapping from `1.54×1.65 m` down to `0.805×0.232 m`!).

## 3. Step-by-Step Ablation on `friend_bedroom_02` (`n = 141`)

- `v2_8_0` (cache parity only): identical to `v2_6_5` (`81/141`, `mIoU 0.4155`, `zIoU 0.2387`, `vol 0.7736 m³`)
- `v2_8_1` (+ AC elevation outlier pruning & non-circular context): `76/141`, `mIoU 0.5040`, **`zIoU 0.2717 (+3.30 pp)`**, `cErr 0.0759`, `vol 0.5077 m³`
- `v2_8_2` (+ contained duplicate merge): `74/141`, `mIoU 0.5129`, `zIoU 0.2692`, `vol 0.2892 m³` (`1` unresolved collision!)
- `v2_8_3` (+ hinged wardrobe & framed wall art demotion): `68/141`, `mIoU 0.5172`, `zIoU 0.2494` (`6W/1D/2Amb/0Win/10P`)
- `v2_8_clean` (+ camera-frustum visibility & reconciliation): identical geometry + `visibility_mode="camera_frustum_raycast"`, `conservation_error_m2=0.0`, `Δ grid vs exact = −0.0377 m²`.

## 4. Remaining Limitations (Honest)

1. `Cabinet_01 × Counter_02` (`0.1254 m³`, split home shrine) remains `physical_collision_unresolved`.
2. `Chair_01 × Wardrobe_01` (`0.15924 m³`) remains `chair_adjacent_review` (curtain/wall mislabeled as `Wardrobe_01`).
3. `Desk_02` (corridor edge) remains a low-confidence prop blocking `Door_01` sweep.
4. `Bed_01` length remains truncated (`~1.29 m`).
5. Real curtained window behind the bed is still not promoted to an active `window`.
6. `monitor` subtype rule needs to run *after* `apply_thin_physical_geometry_v263()` so `Tv_01` receives `semantic_subtype="monitor"`.
7. **Zero new unseen blind room remains** (only `friend_full_house_01.mp4`, reserved strictly for experimental V3.0 multi-room work).

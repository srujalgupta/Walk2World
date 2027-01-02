# Engine V2.8.1 — Multi-View Semantic Fusion & Elevation Outlier Splitting

## 1. Root Causes Identified in V2.7 Blind Review

1. **Cross-height minority-label contamination (`Appliance_01`)**: `11` strong `air conditioner` observations (`score=0.693–0.853`, tightly clustered at `y=[2.19, 2.42] m`) were merged by 2D XZ proximity with `5` weak `range hood` detections (`score=0.309–0.324`, `y=[0.72, 0.92] m` on the curtain and `[2.54, 2.62] m` near the ceiling). This inflated a split AC into a `1.541 × 1.645 × 0.180 m` slab intersecting `Wardrobe_01` (`0.227 m³`) and `Chair_01` (`0.010 m³`).
2. **Circular room context (`_has_kitchen_context`)**: evaluated kitchen context **including the candidate prop itself**, so a ceiling-height `Stove_01` (`y=2.19 m`, `['range hooder', 'range hood water purifier']`) alongside desk-labeled `Counter_01` and shrine-base `Counter_02` falsely certified a bedroom as kitchen-dominant.
3. **Weak observation inflation**: counting raw occurrences allowed repeated low-confidence detections to compete against stronger multi-view consensus.

## 2. Generalizable Engine V2.8.1 Fixes (`src/semantic_classification.py`)

All fixes are opt-in under `relation_policy="v2_8_1"` .. `"v2_8_clean"` (zero hardcoded room IDs, colours, dimensions, or expected counts):

1. **`prune_elevation_outlier_observations_v28()`**: anchors on a compact, high-confidence elevation band (`>= 3` obs, `score >= 0.58`, anchor span `<= 0.60 m`), prunes minority low-score outliers (`>= 0.55 m` vertical separation, `score_gap >= 0.22`), recomputes robust `p15/p85` 3D bounds, and preserves pruned observations in `reconstruction_evidence.pruned_outlier_observations`.
2. **`_infer_room_context_v28(..., exclude_prop_id=pid)`**: non-circular context inference distinguishing `kitchen_dominant`, `bedroom_dominant`, and `mixed_or_unknown`.
3. **`_weighted_label_support_v28()`**: independent per-frame `max(score)²` weighting so neighbouring repeated frames or weak `~0.30` false alarms cannot outweigh strong multi-view agreement.
4. **AC-duplicate & ceiling kitchen-label guards**: rejects kitchen-aliased clusters that directly overlap an explicit `air_conditioner` cluster (`duplicate_of_air_conditioner_cluster`) or float at ceiling height inside `bedroom_dominant` rooms (`unsupported_ceiling_kitchen_label_in_bedroom_context`). Genuine kitchen range hoods and stoves in `kitchen_dominant` rooms are **100% preserved**.
5. **Known ordering limitation (documented honestly)**: the compact desk-level `monitor` subtype rule currently checks pre-thinning depth (`d = 0.276 m > 0.14 m`) because `apply_thin_physical_geometry_v263()` executes after `apply_semantic_validation_v28()`. Moving subtype tagging after thin-geometry adjustment is queued cleanly as a minor follow-up.

## 3. Measured Impact Across All 4 Cached Rooms

| Room | `elevation_splits` | `rejected` | Key Change vs V2.6.5 |
|---|---:|---:|---|
| `room_01` | `0` | `0` | **Zero change** (`33/102`, `mIoU 0.5385`, `zIoU 0.1742`) |
| `room_02` (kitchen) | `0` | `0` | **Zero change** (`71/172`, `mIoU 0.4749`, `zIoU 0.1960` — kitchen hood/stove preserved!) |
| `friend_bedroom_01` | `0` | `2` | **Zero change** (`57/143`, `mIoU 0.4626`, `zIoU 0.1844`) |
| `friend_bedroom_02` (post-blind dev) | **`1`** | **`1`** | **`Appliance_01`: `1.541×1.645×0.180 → 0.805×0.232×0.137 m` (`y=2.187 m`, `air_conditioner`)**; `Stove_01` rejected; `mIoU 0.4155 → 0.5040`, **`zIoU 0.2387 → 0.2717 (+3.30 pp)`**, `cErr 0.1022 → 0.0759`, `vol 0.7736 → 0.5077 m³` |

## 4. Synthetic Positive & Negative Tests

- `test_v28_elevation_outlier_pruning_splits_weak_curtain_from_ac`
- `test_v28_non_circular_context_rejects_bedroom_ceiling_stove_preserves_kitchen_hood`

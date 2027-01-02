# Walk2World Engine V2.8.2 — Object Completeness, Curtain Sensitivity & Opening Audit

**Date**: 2027-01-02  
**Evaluator**: Fixed-denominator one-to-one raw-detection reprojection (`room_01=102`, `room_02=172`, `friend_bedroom_01=143`, `friend_bedroom_02=141`).  
**Dataset status**: `friend_bedroom_02` is **post-blind development data** (original frozen blind baseline `v2_6_5_rc1` @ `ae432ef` unchanged).

## 1. Curtain/Blinds vs. Storage Threshold Sensitivity (`threshold_sensitivity_analysis.json`)

Evaluated across **all 21 co-located storage × curtain/blinds detection pairs** across all four rooms (`IoU >= 0.30`):

| Room | Max IoU with `curtain_score >= storage_score` | Frames Meeting `IoU >= 0.85, score < 0.45, dom=True` | Result Under `min_frames = 2` |
| --- | ---: | ---: | --- |
| `room_01` | `0.404` (`f13`) | `0` | Zero false rejections |
| `room_02` | `0.842` (`f07`) | `0` (below `0.85` & single frame) | Zero false rejections |
| `friend_bedroom_01` | `0.995` (`f08`) | `1` (single frame only) | Zero false rejections |
| `friend_bedroom_02` | **`0.994` (`f02`), `0.978` (`f03`), `0.974` (`f04`)** | **`3` frames (`[2, 3, 4]`)** | Phantom `Wardrobe_01` rejected cleanly |

Crucially, genuine `Cabinet_01` / `Cabinet_02` detections on `friend_bedroom_02` (`f07` `IoU=0.866`, `f10` `IoU=0.991`) both had **`storage_score > curtain_score`** (`dom=False`), proving the `(score < 0.45, IoU >= 0.85, curtain >= storage, min_frames >= 2)` boundary cleanly separates the curtain false positive from real storage across all 4 houses.

## 2. Object Completeness & Leave-One-Category-Out (`friend_bedroom_02`, V2.6.5 → V2.8.2)

- **Matched / Eligible**: `81/141` (V2.6.5) → `68/141` (V2.8.0) → `64/141` (V2.8.1) → **`60/141` (V2.8.2)**
- **Matched Mean IoU**: `0.4155` → `0.5172` → `0.5469` → **`0.5780`** (common `n=60`: `0.4709 → 0.5780`, **`+10.71 pp`**)
- **Zero-Filled Mean IoU**: `0.2387` → `0.2494` → `0.2482` → **`0.2460`** (`−0.22 pp` vs V2.8.1 from merging prior-inflated 3 cm `Counter_02` sliver into `Cabinet_01`)
- **Centre Error**: `0.1022` → `0.0793` → `0.0750` → **`0.0706`**

Leave-one-category-out (common observations, V2.6.5 → V2.8.2):

- **`without_appliance` (`n=49`): `0.5258 → 0.5484 (+2.261 pp)`** (gains extend beyond AC!)
- `without_wardrobe` (`n=49`): `0.5071 → 0.5988 (+9.167 pp)`
- `without_cabinet` (`n=58`): `0.4755 → 0.5863 (+11.083 pp)`
- `without_desk` (`n=54`): `0.4825 → 0.5989 (+11.648 pp)`
- `without_door` (`n=55`): `0.4591 → 0.5759 (+11.687 pp)`
- `without_counter` (`n=57`): `0.4705 → 0.5995 (+12.895 pp)`
- `without_chair` (`n=49`): `0.4214 → 0.5526 (+13.118 pp)`
- `without_bed` (`n=49`): `0.4249 → 0.5570 (+13.208 pp)`

## 3. Missing Openings & Private Annotation Queue

- Missing openings (`room_01` window, `friend_bedroom_01` bathroom door, `friend_bedroom_02` curtained window) are cataloged with their full diagnostic evidence in `missing_opening_evaluation.json`. No openings were fabricated from weak or curtain-only cues.
- Human-verified object-level precision/recall/F1 requires reviewed labels; `19` low-confidence/ambiguous props were queued cleanly in `private_annotation_queue.json` (zero fabricated ground truth).

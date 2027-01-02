# Walk2World V2.7 Official Blind External Validation Report — `friend_bedroom_02`

> **Sanitized public engineering report.** Contains zero private video files, frames, raw predictions, GLBs, personal identifiers, or private tape measurements. All private artifacts remain strictly local/gitignored inside `outputs/external_blind_02/` and `outputs/review/`.

## 1. Executive Summary

Walk2World executed its **first single-pass blind external validation** on the previously locked unseen recording **`friend_bedroom_02.mp4`** using the **frozen Engine V2.6.5 RC1 (`v2_6_5_rc1`)** implementation at exact Git revision **`ae432ef75de1caf395214df1d966dcccd5a76f01`** (`engine_version="2.6.5"`, `relation_policy="v2_6_5_clean"`).

- **Compute discipline**: exactly **ONE** free-tier Colab Tesla T4 session ran to completion (`190.74 s` GPU stages; runtime released and confirmed `active_assignments: 0`, `rate_per_hour: 0.0`, `balance: 0.0`).
- **Dataset isolation**: **`friend_full_house_01.mp4` remained strictly locked and completely untouched**. Zero engine code edits, zero threshold tuning, zero user hints, and zero private measurements were supplied during automatic Mode A reconstruction.
- **Capture quality**: `friend_bedroom_02` is the **cleanest recording in the project to date** (`1080×1920`, `59.99 fps`, `19.60 s`, `median_sharpness=736.13`, `blurry_fraction=0.0`, `weak_overlap_pairs=1/23`). Failures observed here therefore reflect **genuine reconstruction/semantic limitations**, not blur or poor parallax.
- **Headline finding**: **Spatial structure and camera/Studio infrastructure generalized well** (L-shaped corridor bedroom `9.8539 m²`, `6` walls, `0/16` cameras needing repair, real bed/chair/upper cabinet/entry door/monitor localized, zero false `adjacent_room` bleed, exact authoritative Studio selector). **Semantic validation, duplicate deduplication, opening classification, and AC/window/artwork disambiguation did NOT generalize reliably**: V2.6.5 rejected `0` false positives and merged `0` duplicates on this unseen bedroom, allowing a ceiling-height `Stove_01` (`y=2.19 m`), a giant wall-spanning `Appliance_01` (`1.54×1.65 m`), a duplicate `Desk_01`/`Counter_01` pair (`containment=1.0`), a wardrobe door classified as `Door_02`, and a framed wall portrait classified as `Window_01`.

## 2. Provenance & Blind Freeze Integrity

| Field | Value |
|---|---|
| Frozen candidate | `v2_6_5_rc1` |
| Frozen engine revision | `ae432ef75de1caf395214df1d966dcccd5a76f01` |
| Original freeze source-tree SHA-256 | `7e09bd56ab6e5ea0aabcaf36c3d9b0ac154907f1b48d6b84be1c4fdd9fdf202f` |
| Canonical Git-blob LF SHA-256 | `15ba362e7750035b1703c96fa47488391feba2bb94929b5cc48d18a4fd5b379c` |
| Verification tooling HEAD | `4a1bbcaf450885e7fd6de58388507b36165c1ce2` (`main` untouched at `3515e5d4151c7514ef24b9457bfc3250ddcfabab`) |
| Colab batch ID | `a9b254b5a58e4d77802a33ba665d621a` (`source="github"`, `preset="balanced"`, `preprocess="pad"`, `allow_downloads=false`, `triposr=false`) |
| Authorized input SHA-256 | `646efb23bc3d0e34095ad6e9663d5ad0c8de35098a2f7bbed84f2d445d7c4e7e` |
| Raw artifact SHA-256 check | **`22/22` matched** (`missing=0, mismatched=0`) |
| Frozen Mode A manifest SHA-256 | `3dc81bcc94a54808cfbc3b577042fa7cf5463cddd6e5ea2543573bcf1e88afe7` |
| Frozen fixed observation set | `141` eligible raw detections (`min_score=0.28`, `exclusions={'non_object_or_structural_label': 92}`) |

`blind_freeze_receipt.json` was written and SHA-256 locked immediately after the cold Mode A V2.6.5 RC1 run and **before** any historical replay comparison or visual inspection of source keyframes.

## 3. Single Free-Tier Colab T4 GPU Inference Metrics

- **GPU**: `Tesla T4` (`15,637,086,208 B` / `14.56 GiB` VRAM, `CUDA 13.0`, `PyTorch 2.14.1+cu130`, `Python 3.13.18`)
- **Models (cached, `allow_downloads=false`)**:
  - `facebook/VGGT-1B-Commercial` (`ebb29a53...`)
  - `IDEA-Research/grounding-dino-tiny` (`a2bb814d...`)
  - `facebook/sam2.1-hiera-small` (`ee5bba1d...`)

| Stage | Runtime (s) | Peak CUDA Alloc (GiB) | Peak CUDA Reserved (GiB) | Key Output |
|---|---:|---:|---:|---|
| `selection` | `58.54` | — | — | `16` keyframes, `passed=true`, `errors=[]`, `warnings=[]` |
| `vggt` | `82.75` | `9.75` | `13.96` | `vggt_out.npz`, `pointcloud.ply` |
| `dino` | `35.45` | `1.99` | `2.33` | `264` raw → `233` selected |
| `sam` | `14.01` | `1.07` | `1.93` | `16/16` frames with masks |
| **Total GPU stages** | **`190.74`** | **`9.75`** | **`13.96`** | Runtime released (`active_assignments: 0`) |

An earlier CLI launch attempt exited cleanly during `drivemount` (`gio` headless browser limitation on WSL) with zero GPU work billed and was confirmed terminated before executing the prepared `Walk2World_RunAll.ipynb` via Colab Web UI.

## 4. Cross-Room Capture Quality Comparison

| Room | Role | Resolution | FPS | Duration (s) | Brightness | Median Sharpness | Blurry Fraction | Weak Overlap Pairs |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `room_01` | Original dev bedroom | `478×850` | `29.99` | `22.94` | `102.89` | `74.38` | `0.292` | `8/23` |
| `room_02` | Original regression kitchen | `478×850` | `29.98` | `19.75` | `108.22` | `116.46` | `0.083` | `3/23` |
| `friend_bedroom_01` | External dev bedroom | `1080×1920` | `59.99` | `33.32` | `132.53` | `472.77` | `0.042` | `12/23` |
| **`friend_bedroom_02`** | **Blind validation bedroom** | **`1080×1920`** | **`59.99`** | **`19.60`** | **`128.14`** | **`736.13`** | **`0.000`** | **`1/23`** |

## 5. Frozen 8-Version Replay (`friend_bedroom_02`, Fixed Denominator `n = 141`)

All 8 configurations were replayed locally on CPU using the exact same raw inference predictions and evaluated strictly one-to-one against the single immutable `fixed_obs_set.json` (`141` eligible raw detections). Camera pose repair triggered on **`0/16` frames** (confirming clean multi-view VGGT poses).

| Version | Area (m²) | Ceil (m) | W/D/Amb/Win/P | Rej / Mrg | Ov (Leg / V2.6.1 / Phys) | Raw Vol (m³) | Matched | `mIoU` | `zIoU` | `cErr` |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `legacy` | `9.9059` | `2.581` | `6/2/0/1/12` | `0 / 0` | `5 / 5 / N/A` | `0.7414` | `83/141` | `0.3945` | `0.2322` | `0.1071` |
| `v2_5` | `9.8539` | `2.594` | `6/2/0/1/12` | `0 / 0` | `5 / 5 / N/A` | `0.7736` | `85/141` | `0.4005` | `0.2414` | `0.1051` |
| `v2_6` | `9.8539` | `2.594` | `6/2/0/1/12` | `0 / 0` | `5 / 5 / N/A` | `0.7736` | `85/141` | `0.4005` | `0.2414` | `0.1051` |
| `v2_6_1` | `9.8539` | `2.594` | `6/2/0/1/12` | `0 / 0` | `5 / 4 / N/A` | `0.7736` | `85/141` | `0.4005` | `0.2414` | `0.1051` |
| `v2_6_2` | `9.8539` | `2.594` | `6/2/0/1/12` | `0 / 0` | `5 / 4 / N/A` | `0.7736` | `85/141` | `0.4005` | `0.2414` | `0.1051` |
| `v2_6_3` | `9.8539` | `2.594` | `6/2/0/1/12` | `0 / 0` | `5 / 4 / 6` | `0.7736` | `81/141` | `0.4155` | `0.2387` | `0.1022` |
| `v2_6_4` | `9.8539` | `2.594` | `6/2/0/1/12` | `0 / 0` | `5 / 4 / 6` | `0.7736` | `81/141` | `0.4155` | `0.2387` | `0.1022` |
| **`v2_6_5`** | **`9.8539`** | **`2.594`** | **`6/2/0/1/12`** | **`0 / 0`** | **`5 / 4 / 6`** | **`0.7736`** | **`81/141`** | **`0.4155`** | **`0.2387`** | **`0.1022`** |

### Honest Common-Observation Separation (Metric Illusion vs Real Change)

- **`legacy → v2_6_5`**: `common = 79`, `0.4096 → 0.4219` (**`+0.0123`** genuine gain, `34` changed observations; `Bed_01` improved `+0.03` to `+0.07`, `Desk_01` `+0.10`).
- **`v2_6_2 → v2_6_5`**: `common = 81`, **`0.4155 → 0.4155` (`Δ = 0.0000`, `0` changed observations)**. The apparent `+0.0150` jump in `matched_mean_iou` (`0.4005 → 0.4155`) was **entirely caused by thinning `Tv_01` depth from `0.258 m` to `0.044 m`**, which dropped 4 low-IoU `tv` detections (`f07:d04` `0.069`, `f08:d03` `0.146`, `f09:d04` `0.113`, `f10:d02` `0.058`). `zero_filled_mean_iou` honestly dipped from `0.2414` to `0.2387`.
- **Floor geometry invariance**: floor polygon, ceiling height, walls, openings, and prop counts were **100% unchanged from V2.5 through V2.6.5**.

### Floor Coverage, Visibility, Ownership & Overlaps (V2.6.5)

- **Exact Shapely floor coverage**: polygon `9.8539 m²`, floor-contact union `3.2198 m²` (raw sum `3.8105 m²`, `0.5907 m²` overlap dedup), overhead union `0.8301 m²`, blocking union `3.3971 m²`, navigable free `6.4568 m²`.
- **Actual raycasted floor visibility**: directly observed `3.2215 m²` (`48.57%` of free area), occluded `3.4110 m²`, unknown `0.0000 m²`.
- **Room ownership**: `current_room = 5`, `shared_boundary = 6`, `adjacent_room = 0`, `uncertain_ownership = 1`.
- **Boundary hypotheses**: `3` unique hypotheses (`0` duplicates merged), `selected = current_fitted`, `abstained = false`.
- **Physical overlap audit (`6` pairs, `0.77365 m³` total)**: `4` `physical_collision_unresolved`, `1` `chair_adjacent_review`, `1` `grazing_contact_review`:
  - `Appliance_01 × Wardrobe_01`: `0.22737 m³` (`vertical_overlap = 1.18 m`)
  - `Desk_01 × Counter_01`: `0.22305 m³` (`footprint_iou = 0.7861`, **`containment_min = 1.0`** — unmerged duplicate!)
  - `Chair_01 × Wardrobe_01`: `0.15924 m³` (`vertical_overlap = 1.049 m`)
  - `Cabinet_01 × Counter_02`: `0.12540 m³` (`containment_min = 0.9289` — split home-shrine unit!)
  - `Appliance_01 × Stove_01`: `0.02841 m³` (`vertical_overlap = 0.222 m`)
  - `Appliance_01 × Chair_01`: `0.01018 m³` (`vertical_overlap = 0.282 m`)

## 6. Post-Freeze Human Visual Evaluation (Separate from Frozen Automatic Metrics)

After `blind_freeze_receipt.json` was locked, all 16 authorized source keyframes and `opening_debug_overlay.png` / `floorplan_diagram.png` were inspected qualitatively:

| Entity | Manifest Class / Size (m) | Ownership | Visual Reality (Human Judgement) | Assessment |
|---|---|---|---|---|
| `Bed_01` | `bed` `1.24×0.55×1.29` | `current_room` | Double bed against back wall | **Class right; length truncated** |
| `Chair_01` | `chair` `0.48×1.05×0.48` | `shared_boundary` | Black office chair beside bed | **Correct class; overlaps `Wardrobe_01`** |
| `Cabinet_02` | `cabinet` `0.78×0.46×0.46` (`y=1.35`) | `shared_boundary` | Upper built-in study cabinet | **Correct class & elevation** |
| `Tv_01` | `tv` `0.38×0.26×0.044` (`kenney/laptop`) | `uncertain_ownership` | Flatscreen desktop monitor on desk | **Right location/thinness; asset mapped to laptop** |
| `Desk_01` + `Counter_01` | `desk` + `counter` (`IoU=0.786`) | `shared_boundary` | Single study desk + lower drawer unit | **Exact duplicate (not merged)** |
| `Cabinet_01` + `Counter_02` | `cabinet` + `counter` (`cont=0.929`) | `current_room` | Single tall wooden home shrine + base | **Split into 2 overlapping props** |
| `Wardrobe_01` | `wardrobe` `1.20×1.95×0.46` | `shared_boundary` | Curtain/window region on back wall | **Misclassified curtain/wall merged with props** |
| `Appliance_01` | `appliance` `1.54×1.65×0.18` (`y=0.77`) | `current_room` | Wall-mounted split AC merged with curtain/window | **Severe cross-height false merge** |
| `Stove_01` | `stove` `0.76×0.22×0.45` (`y=2.19`) | `current_room` | Split AC labeled `range hood water purifier` / `range hooder` | **Severe false positive (ceiling-height stove)** |
| `Desk_02` | `desk` `0.55×1.39×0.48` | `shared_boundary` | Corridor wall/doorway edge | **Spurious prop blocking `Door_01` sweep** |
| `Door_01` | `door` (`0.798 m`) | — | Real entry door in corridor | **Correctly detected; sweep blocked by `Desk_02`** |
| `Door_02` | `door` (`0.784 m`) | — | Full-height brown hinged wardrobe door | **False positive (same failure class as `friend_bedroom_01`)** |
| `Window_01` | `window` (`0.550 m`) | — | Framed black-border family portrait on wall | **False positive; real curtained window missed** |

Positive note: the wooden home shrine (`frame_006:12`, `frame_011:11`) was **correctly held back as `uncertain` (`storage_conflict_review`)** rather than turned into a false doorway!

## 7. Cross-Platform & Derivative Texture Cache Parity Findings

1. **Linux (Colab) vs Windows (local) `legacy` parity**: diffs are pure IEEE-754 rounding noise (`~1e-16`), with identical `12` props, `6` walls, `2` doors, `1` window.
2. **Real derivative texture cache parity bug discovered**: cold (`87.22 s`) vs warm (`15.45 s`, **`−82.3%`**) produced **byte-identical geometry and coordinates**, but warm cache hits **omitted `props[i].texture_source` (`"blended"`) on all 12 props**. Fixed in neither frozen file — queued cleanly for the next post-V2.7 engineering batch.

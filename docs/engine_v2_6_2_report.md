# Walk2World Engine V2.6.2 + Studio Report

Date: `2026-12-26`
Branch: `checkpoint/colab-validation-20261223` (base `474ffdf`, CI `51923291296` **success**; `main` untouched at `3515e5d`)
Status: **Opt-in Experimental (`relation_policy="v2_6_2_clean"`, `engine_version="2.6.2"`)** — Legacy & V2.0–V2.6.1 preserved untouched.

## 1. Defects Resolved From Independent V2.6.1 Review

1. **Screenshot identity defect fixed (`viewer/index.html`, `capture_v262_verified_shots.py`)**: prior `friend_bedroom_01/v2_6` shots fell back silently to default `phase0` because `v2_6_summary.json` omitted `friend_bedroom_01`. V2.6.2 adds `window.__walk2worldDebug.getSceneIdentity()` + `loadExplicitPreset(...)` with hard assertions on `activeRoomKey`, `engine_version`, `props_count`, `manifest_url`, `glb_url`, and `total_tri_count > 0`, writing `screenshot_evidence_manifest.json` with SHA-256 hashes of every manifest, GLB, and PNG.
2. **Fixed-denominator reprojection evaluator (`src/evaluation/fixed_reprojection.py`)**: eliminates denominator shift (`112 → 103 → 98`) by building ONE frozen raw-detection observation set per room independent of any manifest's props, categories, or rejections.
3. **`Cabinet_02 → Cabinet_04` merge regression fixed (`src/object_relations.py::merge_overlapping_same_wall_storage_v262`)**: requires shared frames OR `IoU >= 0.55`, compatible horizontal depth (`min/max >= 0.65`), and compatible wall offset (`<= 0.20 m`). Preserves both distinct cabinets with `assembly_candidate_reviews`, restoring `f02:d04` (`0.4726 → 0.8169`), `f03:d02` (`0.3379 → 0.8033`), and `f15:d05` (`0.2897 → 0.7715`).
4. **Sliding-wardrobe door demotion (`src/scene_reconstructor.py`)**: doors flagged `ambiguous_sliding_wardrobe_suspected` (`wardrobe_suspicion_score >= 0.70`) are moved out of active `walls[].openings` into `reconstruction_meta["ambiguous_opening_candidates"]` (no fake wall cutout, no walkthrough facing the wardrobe!).
5. **Single-room `adjacent_room` presentation (`viewer/index.html`)**: preserves `Sink_01` and `Counter_01` in manifests/GLBs at true real-world coordinates (`z ≈ 1.45–1.47 m`) while hiding `adjacent_room` meshes in default single-room view (revealed cleanly via Ownership diagnostic toggle).
6. **Procedural furniture & texture polish (`src/room_builder.py`, `src/texture_extractor.py`)**: sleek thin framed reflective `mirror` geometry (`depth <= 0.045 m`, dark frame + metallic silver glass) and half-period cosine-blended seamless tiling for small bedcover crops (colour-independent, zero hue bias).
7. **Safe versioned derivative texture cache (`src/texture_cache.py`, `src/pipeline_runner.py`)**: strictly separate from protected inference caches; SHA-256 keyed by source images, masks, tile size, prop specs, and algorithm version; atomic writes + corruption fallback + hit/miss provenance.

## 2. 5-Way Fixed-Denominator Benchmark (Identical Frozen Observation Set)

| Room | Version | Area (m²) | W/D/Amb/Win/P | Rej | Mrg/Asm | Ov (Leg/V261) | Vol (m³) | Fixed Match | mIoU | zIoU | cErr |
|---|---|---:|---|---:|---|---|---:|---|---:|---:|---:|
| `room_01` | Legacy | `14.9966` | `6/0/0/0/9` | `0` | `0/0` | `2/2` | `0.4592` | `15/102` | `0.3624` | `0.0533` | `0.1608` |
| `room_01` | V2.5 | `14.8516` | `6/2/0/0/6` | `0` | `2/0` | `0/0` | `0.0169` | `33/102` | `0.5385` | `0.1742` | `0.0699` |
| `room_01` | V2.6 | `14.8516` | `6/2/0/0/6` | `0` | `2/0` | `0/0` | `0.0169` | `33/102` | `0.5385` | `0.1742` | `0.0699` |
| `room_01` | V2.6.1 | `14.8516` | `6/2/0/0/6` | `0` | `2/0` | `0/0` | `0.0169` | `33/102` | `0.5385` | `0.1742` | `0.0699` |
| `room_01` | **V2.6.2** | **`14.8516`** | **`6/2/0/0/6`** | **`0`** | **`2/0`** | **`0/0`** | **`0.0169`** | **`33/102`** | **`0.5385`** | **`0.1742`** | **`0.0699`** |
| `room_02` | Legacy | `19.6225` | `6/1/0/1/17` | `0` | `0/0` | `3/3` | `0.5432` | `81/172` | `0.5009` | `0.2359` | `0.0804` |
| `room_02` | V2.5 | `22.9862` | `6/1/0/1/15` | `0` | `1/0` | `0/0` | `0.0099` | `74/172` | `0.4580` | `0.1971` | `0.0842` |
| `room_02` | V2.6 | `22.9862` | `6/1/0/1/15` | `0` | `1/0` | `0/0` | `0.0099` | `74/172` | `0.4580` | `0.1971` | `0.0842` |
| `room_02` | V2.6.1 | `22.9862` | `6/1/0/1/15` | `0` | `1/0` | `0/0` | `0.0099` | `74/172` | `0.4580` | `0.1971` | `0.0842` |
| `room_02` | **V2.6.2** | **`22.9862`** | **`6/1/0/1/15`** | **`0`** | **`1/0`** | **`0/0`** | **`0.0099`** | **`74/172`** | **`0.4580`** | **`0.1971`** | **`0.0842`** |
| `friend_bedroom_01` | Legacy | `13.5345` | `10/1/0/0/15` | `0` | `0/0` | `3/3` | `0.3292` | `68/143` | `0.4213` | `0.2003` | `0.1102` |
| `friend_bedroom_01` | V2.5 | `13.0121` | `4/1/0/0/14` | `0` | `0/0` | `7/7` | `0.5965` | `69/143` | `0.4634` | `0.2236` | `0.1081` |
| `friend_bedroom_01` | V2.6 | `13.0121` | `4/1/0/0/14` | `0` | `0/0` | `7/7` | `0.5965` | `69/143` | `0.4634` | `0.2236` | `0.1081` |
| `friend_bedroom_01` | V2.6.1 | `13.0121` | `4/1/0/0/11` | `2` | `1/0` | `3/0` | `0.3293` | `61/143` | `0.4701` | `0.2005` | `0.0822` |
| `friend_bedroom_01` | **V2.6.2** | **`13.0121`** | **`4/0/1/0/12`** | **`2`** | **`0/1`** | **`5/1`** | **`0.5178`** | **`57/143`** | **`0.4884`** | **`0.1947`** | **`0.0791`** |

## 3. Common-Observation Comparisons (`friend_bedroom_01`)

- `V2.6 → V2.6.1` (`n=51`): `0.5001 → 0.4631` (**`−0.0370`**, caused by merging distinct `Cabinet_02` into `Cabinet_04` + mirror refinement `f02:d12`).
- `V2.6.1 → V2.6.2` (`n=57`): `0.4657 → 0.4884` (**`+0.0227`**, restoring `f02:d04`, `f03:d02`, and `f15:d05` completely!).
- `V2.6 → V2.6.2` (`n=47`): `0.4974 → 0.4847` (`−0.0127`) — **`46/47` observations identical (`delta = 0.0000`)**; the single diff is `f02:d12` (`raw_label="tv"`) after refining the dressing-table mirror `Tv_01` `tv → mirror`.

## 4. Cold vs Warm Derivative Texture Cache (Measured)

| Room | Cold (s) | Warm (s) | Textures Cold → Warm (s) | Overall Speedup | Cache Status |
|---|---:|---:|---|---:|---|
| `room_01` | `19.71` | **`12.71`** | `7.471 → 0.848` (`8.8×`) | **`−35.5%`** | `verified_derivative_cache_hit` |
| `room_02` | `28.80` | **`19.31`** | `11.021 → 1.326` (`8.3×`) | **`−33.0%`** | `verified_derivative_cache_hit` |
| `friend_bedroom_01` | `23.26` | **`15.05`** | `9.153 → 0.949` (`9.6×`) | **`−35.3%`** | `verified_derivative_cache_hit` |

## 5. Automated Verification

- **Full regression suite (`outputs/test_suite_u4ohahdx/receipt.json`, exit `0`)**: Python **`351 passed, 2 skipped`** (`103.11 s`), Node **`21/21 passed`** (`505.9 ms`), strict saved GLB exports **`6/6 passed`**.
- **Original artifact hashes**: `colab_baseline_riwljr4z` verified **`166/166` matched, `0` mismatched** (`phase0`: `63`, `room_02`: `103`). Workspace counts: `phase0=75`, `room_02=154`, `sample_bedroom*=3` (`sum=232`). No standalone 231-entry JSON manifest exists on disk or in Git history.
- **Locked datasets**: `friend_bedroom_02.mp4` and `friend_full_house_01.mp4` remained untouched.
- **Status**: keep **opt-in experimental**; ready for user review before unlocking reserved `friend_bedroom_02.mp4`.

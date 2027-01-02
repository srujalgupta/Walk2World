# Walk2World Engine V2.8.2 — Four-Room Regression, Cache Parity & Test Evidence Report

**Date**: 2027-01-02  
**Branch**: `checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d4151c7514ef24b9457bfc3250ddcfabab`)  
**Previous CI baseline**: `d4d6390e0f8ac542ddcae14be3f42d6a64eb62b4` (GitHub Actions run `53285711386` `completed / success`, `12/12` steps)  
**Full suite receipt**: `outputs/test_suite_x3mbp1o0/receipt.json` (exit `0`, `2027-01-02T11:16:09.963930+00:00 → 2027-01-02T11:20:43.693903+00:00`)

## 1. Fresh Single-Run Regression Suite

| Check | Status | Exit Code | Wall Time (s) | Exact Counts |
| --- | --- | ---: | ---: | --- |
| `python` (`pytest -q -rs --tb=short -p no:cacheprovider`) | `passed` | `0` | `227.032` | **`407 passed, 2 skipped, 0 failed`** (skips: OS symlink privilege & optional `gradio`) |
| `javascript` (`node --test tests/test_studio.mjs tests/test_studio_editor.mjs`) | `passed` | `0` | `1.018` | **`23 passed, 0 failed`** (`829.3 ms`) |
| `saved_exports` (`scripts.verify_manifest_exports --strict-resources`) | `passed` | `0` | `45.620` | **`6/6` GLB exports verified** (`source_files_unchanged`) |
| Unity Editor runtime | `pending` | — | — | Not installed on host (`UNITY_PATH_CHECK: None []`) |

## 2. Four-Room Ablation Comparison (Identical Policy Config & Fixed Denominators)

| Room | Variant | Walls/Doors/Amb/Win/Props | Overlap Vol (m³) | Pen Props | `cDoor` | `aInt` | Matched / Elig. | mIoU | zIoU | cErr |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `room_01` | `v2_6_5` / `v2_8_0` | `6/2/0/0/6` | `0.01695` | — | — | — | `33/102` | `0.5385` | `0.1742` | `0.0699` |
| `room_01` | `v2_8_1` | `6/2/0/0/6` | `0.01695` | `1` | `1` | — | `33/102` | `0.5402` | `0.1748` | `0.0696` |
| `room_01` | `v2_8_2_audit` / `v2_8_2_clean` | `6/2/0/0/6` | `0.01695` | `1` | `1` | `0` | `33/102` | **`0.5402`** | **`0.1748`** | **`0.0696`** |
| `room_02` | `v2_6_5` / `v2_8_0` / `v2_8_1` | `6/1/0/1/15` | `0.00991` | `0` | `0` | — | `71/172` | `0.4749` | `0.1960` | `0.0778` |
| `room_02` | `v2_8_2_audit` / `v2_8_2_clean` | `6/1/0/1/15` | `0.00991` | `0` | `0` | `0` | `71/172` | `0.4749` | `0.1960` | `0.0778` |
| `friend_bedroom_01` | `v2_6_5` / `v2_8_0` / `v2_8_1` | `4/0/1/0/12` | `0.27197` | `0` | `1` *(bug)* | — | `57/143` | `0.4626` | `0.1844` | `0.0828` |
| `friend_bedroom_01` | `v2_8_2_audit` / `v2_8_2_clean` | `4/0/1/0/12` | `0.27197` | `0` | **`0`** | **`1`** | `57/143` | `0.4626` | `0.1844` | `0.0828` |
| `friend_bedroom_02` | `v2_6_5` | `6/2/0/1/12` | `0.77365` | — | — | — | `81/141` | `0.4155` | `0.2387` | `0.1022` |
| `friend_bedroom_02` | `v2_8_0` | `6/1/2/0/10` | `0.28917` | — | — | — | `68/141` | `0.5172` | `0.2494` | `0.0793` |
| `friend_bedroom_02` | `v2_8_1` | `6/1/2/0/9` | `0.12540` | `0` | `2` *(bug)* | — | `64/141` | `0.5469` | `0.2482` | `0.0750` |
| `friend_bedroom_02` | `v2_8_2_audit` | `6/1/2/0/9` | `0.12540` | `0` | **`1`** | **`1`** | `64/141` | `0.5469` | `0.2482` | `0.0750` |
| `friend_bedroom_02` | **`v2_8_2_clean`** | `6/1/2/0/8` | **`0.00000`** | **`0`** | **`1`** | **`1`** | `60/141` | **`0.5780`** | `0.2460` | **`0.0706`** |

## 3. Cold vs. Warm Cache Parity (`w2w_tex_cache_v2`)

| Room | Cold (s) | Warm (s) | Audit-Only (s) | Speedup | Semantic Diffs |
| --- | ---: | ---: | ---: | ---: | ---: |
| `room_01` | `15.775` | `10.215` | `9.472` | `−35.2%` | **`0`** |
| `room_02` | `20.651` | `11.898` | `11.541` | `−42.4%` | **`0`** |
| `friend_bedroom_01` | `17.605` | `10.112` | `10.130` | `−42.6%` | **`0`** |
| `friend_bedroom_02` | `17.109` | `9.587` | `17.796` | `−44.0%` | **`0`** |
| **Combined** | **`71.140`** | **`41.812`** | — | **`−41.2%`** | **`0`** |

## 4. Protected Assets & Quarantine Integrity

- **Inference caches (`tools.cache_audit --verify-inference`)**: **`4/4` healthy**, `0` missing/empty/corrupt/partial/mismatched, `0` bytes deleted.
- **Frozen V2.7 blind manifest**: exact SHA-256 **`3dc81bcc94a54808cfbc3b577042fa7cf5463cddd6e5ea2543573bcf1e88afe7`** verified in both `outputs/external_blind_02/blind_baseline_v2_6_5/` and `outputs/review/friend_bedroom_02_complete_review/scene_v2_6_5_rc1/`.
- **Stage B quarantine**: manifest present with **`7,758`** entries; zero permanent deletions.
- **Temporary scratch dirs**: `scratch_dirs_found=0` after suite completion; dry-run obsolete `webgl_*` count stays `25` (`16.88 MB`, untouched).
- **Locked recording**: `friend_full_house_01.mp4` strictly untouched.

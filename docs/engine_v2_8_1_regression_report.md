# Walk2World Engine V2.8.1 — Regression, Cache Parity & Test Evidence Report

**Date**: 2027-01-02  
**Branch**: `checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d4151c7514ef24b9457bfc3250ddcfabab`)  
**Previous CI baseline**: `64fd3f77ce4ba66496f6f5b781b6efeec38519e4` (GitHub Actions run `53282109718` `completed / success`)  
**Full suite receipt**: `outputs/test_suite_18x6a265/receipt.json` (exit `0`, `2027-01-02T10:35:06.974500+00:00 → 2027-01-02T10:37:19.156248+00:00`)

## 1. Fresh Single-Run Regression Suite

| Check | Status | Exit Code | Wall Time (s) | Exact Counts |
| --- | --- | ---: | ---: | --- |
| `python` (`pytest -q -rs --tb=short -p no:cacheprovider`) | `passed` | `0` | `101.395` | **`399 passed, 2 skipped, 0 failed`** (`97.36 s`; skips: OS symlink privilege & optional `gradio`) |
| `javascript` (`node --test tests/test_studio.mjs tests/test_studio_editor.mjs`) | `passed` | `0` | `0.596` | **`23 passed, 0 failed`** (`502.94 ms`) |
| `saved_exports` (`scripts.verify_manifest_exports --strict-resources`) | `passed` | `0` | `30.051` | **`6/6` GLB exports verified** (`source_files_unchanged`) |
| Unity Editor runtime | `pending` | — | — | Not executed in this CPU-only environment |

New V2.8.1 automated coverage (`tests/test_engine_v2_8_1.py`): parameterized regression and counterexample tests covering concave polygon wall-face clamping, curtain/blinds vs. low-confidence storage rejection, post-thinning desktop monitor subtype tagging, relationship-independent collision severity, room containment/doorway swing audits, and safe temporary output lifecycle (`disposable_scratch_dir` delete-on-success / preserve-on-error).

## 2. Four-Room Cold vs. Warm Cache Parity (`w2w_tex_cache_v2`)

| Room | Cold (s) | Warm (s) | Speedup | Textures Stage (Cold → Warm) | Files Cached / Restored | Props Metadata | Semantic Manifest Diffs |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| `room_01` | `22.719` | `16.966` | `−25.3%` | `9.875 → 1.043 s` | `46` | `6` | **`0`** |
| `room_02` | `50.875` | `27.949` | `−45.1%` | `25.444 → 2.024 s` | `71` | `15` | **`0`** |
| `friend_bedroom_01` | `45.104` | `25.805` | `−42.8%` | `20.730 → 1.511 s` | `52` | `12` | **`0`** |
| `friend_bedroom_02` | `45.424` | `24.255` | `−46.6%` | `22.002 → 1.513 s` | `53` | `9` | **`0`** |

All four warm runs recorded `reason="verified_derivative_cache_hit"`, `algorithm_version="w2w_tex_cache_v2"`, and **`0` manifest differences** (including `props[i].texture_source` provenance).

## 3. Baseline & Preservation Verification

- **Inference caches (`tools.cache_audit --verify-inference`)**: **`4/4` healthy** (`room_01`, `room_02`, `friend_bedroom_01`, `friend_bedroom_02`), `0` missing, `0` empty, `0` corrupt JSON, `0` partial files, `0` digest mismatches, `0` bytes deleted.
- **Frozen V2.7 blind validation manifest**: exact SHA-256 **`3dc81bcc94a54808cfbc3b577042fa7cf5463cddd6e5ea2543573bcf1e88afe7`** verified intact in both `outputs/external_blind_02/blind_baseline_v2_6_5/` and `outputs/review/friend_bedroom_02_complete_review/scene_v2_6_5_rc1/`.
- **Stage B quarantine**: transaction manifest present and intact (`7,758` entries); zero permanent deletions.
- **Locked recordings**: `friend_full_house_01.mp4` remained strictly untouched (zero open/decode/hash/preview operations).

## 4. Visual Studio Verification

Fresh headless Chromium Playwright capture (`verified_screenshots/`, `screenshot_evidence_manifest.json`):

- **`25/25` unique PNGs**, **`0` console errors**, **`0` failed requests**, **`0` HTTP 400+ responses**.
- Every screenshot passed authoritative `#engineVersionSelect` identity matching across room label, engine version (`Engine V2.8.0` vs `Engine V2.8.1`), floor area, door/window count, and prop count.
- Visually confirmed on `friend_bedroom_02`: `Desk_01` exterior protrusion through `Wall_05` completely eliminated; curtain-dominated `Wardrobe_01` removed revealing `Chair_01` and split `Appliance_01` AC.
- Visually confirmed on `room_01`: `Bed_01` cleanly placed inside floor bounds; `Appliance_01` visibly clips right corner alcove (`0.1935 m`), matching `wall_penetration_report.json`.

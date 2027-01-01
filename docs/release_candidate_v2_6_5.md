# Walk2World Release Candidate — Engine V2.6.5 RC1 (`v2_6_5_rc1`)

- **Candidate ID**: `v2_6_5_rc1`
- **Engine version**: `2.6.5` (opt-in `relation_policy="v2_6_5_clean"`; **not** promoted to default)
- **Base revision**: `dc7d44f96ffe9a944e01991c8b802aa48cda2951` (V2.6.4, CI `51934530973` `success`)
- **Exact tested Git revision**: `ae432ef75de1caf395214df1d966dcccd5a76f01`
- **Source tree SHA-256**: `7e09bd56ab6e...` (full hash recorded in `outputs/release_candidates/v2_6_5/freeze_manifest.json`)
- **GitHub Actions CI (`ae432ef`)**: run `53173054496` — **`completed / success`**
- **Geometry invariance**: V2.6.5 retains the **exact same room boundaries, wall geometry, and object transforms as V2.6.4**. Zero reconstruction thresholds were altered during RC1 verification.

## 1. Resolution of Independent V2.6.5 Review Findings (A–G)

| Finding | Status | Evidence |
|---|---|---|
| **A. Wrong Studio version selector** | **RESOLVED** | `viewer/index.html` (`syncModeUI`) + `viewer/editor.mjs::formatActiveVersionLabel` now bind `#engineVersionSelect` to the active `room_id`, `engine_version`, manifest URL, and floor area (inserting a dynamic option when no archived option matches). All 23 RC1 captures verified free of stale `"Archived"` labels. *(Note: `undefinedW` appeared in the `v2_6_5_summary.json` probe string during the capture because `"windows"` was absent from that JSON; patched in `v2_6_5_summary.json` for future loads — footer correctly shows `2D/0W`, `1D/1W`, `0D/0W`.)* |
| **B. Cold benchmark hit=True** | **RESOLVED** | Replaced with isolated 3× cold (`hit=False` asserted) + 3× warm (`hit=True` asserted) namespaces in `perf_isolated_3x3_v265.json` (`21/21` runs + cold-warm geometry equivalence verified). |
| **C. Release provenance mismatch** | **RESOLVED** | Committed tested source first (`ae432ef`), ran full suite against `ae432ef`, hardened `release_validator.py` to enforce `completed_utc`, `tested_git_revision`, `packaged_git_revision`, `current_git_head`, and `source_tree_sha256`. |
| **D. Missing individual obs records** | **RESOLVED** | Exported complete matched + unmatched records for both V2.6.4 and V2.6.5 (`room_01`: `33+69=102`, `room_02`: `71+101=172`, `friend_bedroom_01`: `57+86=143`). |
| **E. Memory stability inconclusive** | **RESOLVED** | **24-run mixed-room soak (`8 cycles × 3 rooms`)**: early cycles 2–3 median post-GC RSS **`256.05 MB`** → late cycles 7–8 **`254.01 MB`** (**`Δ = −2.04 MB`**), OS file handles **`404 → 404` (`Δ = 0`)**, peak RSS flat **`1424.02 MB`**. |
| **F. Camera ranking (wardrobe bias)** | **RESOLVED** | Separated `selectWalkthroughSpawn` (safe navigation) from `selectInformativeOverviewCandidate` (composition-first: `5–6` visible props, low blank-wall fraction, low single-prop dominance). Captured `#1` overview + all top-5 candidates. |
| **G. 10 HTTP 404 console errors** | **RESOLVED** | Removed speculative legacy sidecar fetches (`opening_diagnostics.json`, `scene_quality_report.json`) when `hasSidecars !== true` and derived `baseFolder` from `manifest`. RC1 Playwright audit: **`console_errors = 0`, `failed_reqs = 0`, `http_400+ = 0`**. |

## 2. Verification Summary (`ae432ef`)

- **Full single-run suite (`outputs/test_suite_z386n_of/receipt.json`, `2027-01-01T17:27:07Z → 17:30:45Z`, exit `0`)**: Python **`372 passed, 2 skipped`** (`90.40 s`), JavaScript **`23/23 passed`** (`331.8 ms`), strict saved GLBs **`6/6 passed`** (`35.32 s`).
- **Repeated-run determinism**: `room_01`, `room_02`, `friend_bedroom_01` — **`3/3 byte_identical = True`**.
- **Protected inference caches**: **`3/3` healthy**, `0` deleted, `0` mismatches.
- **Locked recordings**: `friend_bedroom_02.mp4` and `friend_full_house_01.mp4` remain strictly untouched.
- **Blind validation dry-run**: `outputs/release_candidates/v2_6_5/blind_validation_dry_run.json` (`ready_for_authorized_single_pass`, zero GPU/Colab used).
- **Private review archive**: `outputs/review/v2_6_5_final_freeze_review.zip` (gitignored, `< 20 MB`, strict checksum + CRC + provenance validated).

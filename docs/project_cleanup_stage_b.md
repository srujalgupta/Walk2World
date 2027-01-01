# Project Cleanup Stage B — Controlled Reversible Quarantine Report

- **Mode**: **100% reversible quarantine** (`tools/project_cleanup.py`). **Zero permanent deletions.**
- **Private quarantine root** (outside repo & outside cloud-synced folders):
  `<USER_HOME>\Walk2World_Quarantine\20270101_stage_b\`
- **Frozen V2.6.5 RC1 invariance**: `git diff --stat ae432ef -- src viewer` = **`0` lines changed** (`v2_6_5_final_freeze_review.zip` intact, `bad_crc = None`).
- **Locked recordings**: `friend_bedroom_02.mp4` and `friend_full_house_01.mp4` untouched. Zero GPU/Colab runs.

## 1. Before & After Storage Comparison (Active Workspace, Excl. `.git`)

| Metric | Before Stage B | After Stage B | Delta |
|---|---:|---:|---:|
| Active workspace files | `30,996` | **`23,241`** | `−7,755` *(net incl. new Stage B manifests)* |
| Active workspace size (MB) | `8,418.88` | **`5,372.77`** | **`−3,046.11 MB` (`−36.2%`)** |
| Active workspace size (GB) | `8.222` | **`5.247`** | **`−2.975 GB`** |
| Quarantined files (verified SHA-256) | `0` | **`7,758`** | `7,758 / 7,758` matched |
| Quarantined logical size | `0` | **`3,056.79 MB` (`2.985 GB`)** | Held safely in quarantine |
| **Physical disk space reclaimed** | — | **`0` bytes** | Same-volume move on `C:\` (reclaimed only after future explicit deletion) |

*(Post-cleanup offline Studio smoke test created one new temporary folder `outputs/webgl_4_pgj_3v`, noted separately and not hidden from accounting.)*

## 2. Quarantined Breakdown by Verified Category

| Category | Scope | Size (MB) | Preserved |
|---|---|---:|---|
| `ephemeral_webgl_test` | `26` unreferenced `outputs/webgl_*` dirs | **`726.08`** | `0` protected files or code refs found |
| `redundant_perf_memory_run` | `_alt_perf`, `_mem64`, `_mem_loop`, `_mem_loop_12`, `_isolated_perf_20270101_223442/{runs,soak_24,det}` | **`1,523.06`** | **All `12` isolated derivative texture caches** + all JSON/receipts preserved |
| `duplicate_validation_glb` | `41` `outputs/validation_*` exact-dup GLB dirs (`sig=d70ee9415304`) | **`807.64`** | Canonical `validation_zymjdry0`, `3` unique-GLB dirs, empty dir & **all `41` `report.json` files** preserved |
| **Total quarantined** | **`7,758` files (`989` empty dirs removed)** | **`3,056.79`** | **100% SHA-256 verified** |

## 3. Protected Resources Verified Intact

- `outputs/colab/`, `outputs/external_test_01/`: **`3/3` raw inference caches `healthy: true`**, `0` missing/corrupt/mismatched.
- `outputs/colab_baseline_riwljr4z/`, `outputs/release_candidates/v2_6_5/`, `outputs/private_eval_reports/`, `private_eval/`, `assets_cc0/`, `test_videos/`, `.venv/`, `.git/`: untouched.
- Future historical archive candidates (deferred, **not moved**): `21` dirs / **`2,380.61 MB`** (`Legacy–V2.6.4`).

## 4. Restoration Command

```powershell
python -m tools.project_cleanup --manifest "<USER_HOME>\Walk2World_Quarantine\20270101_stage_b\transaction_manifest.json" --restore
```

## 5. Verification

- `tests/test_project_cleanup.py`: **`3/3` passed** (dry-run, quarantine/verify/restore roundtrip, protected/modified/traversal refusal).
- `tests/test_storage_audit.py`: **`1/1` passed**.
- `tests/test_release_verification_v265.py` + `tests/test_engine_v2_6_5.py`: passed.
- `node --test tests/test_studio.mjs tests/test_studio_editor.mjs`: **`23/23` passed** (`316.3 ms`).
- Offline Chromium Studio (`scripts.verify_studio --sample --headless --channel bundled --offline`): passed.
- Private review archive: `outputs/review/project_cleanup_stage_b_review.zip` (gitignored; contains summaries, inventories, checksums & receipts only — no quarantined payloads).

# V2.7 Post-Cleanup Preflight Report — Integrity & Blind Validation Readiness

- **Recommendation**: **GO** *(ready to request explicit user authorization for ONE free-tier Colab T4 blind validation pass on reserved `friend_bedroom_02.mp4` — **NOT** authorized by this report).*
- **Restrictions honored**: Zero permanent deletions, zero additional quarantine moves, zero cache clears, zero archive migrations, zero changes to frozen V2.6.5 (`src/`, `viewer/`), zero GPU/Colab runs, zero access to locked recordings.

## 1. Stage B CI & Quarantine Re-Verification

- **Stage B CI (`9063616`)**: run `53177465641` — **`completed / success`**.
- **Full quarantine re-hash (`7,758` records, `3,205,272,542` bytes / `3,056.79 MB`)**:
  - `missing_count`: **`0`**
  - `mismatched_count`: **`0`**
  - `extra_unexpected_files_count`: **`0`**
  - `protected_payload_hits`: **`0`**
  - `protected_prefix_hits`: **`0`**
  - File-type classification: `.png=5,508`, `.json=1,371`, `.glb=702`, `.js=78`, `.mjs=60`, `.html=26` (all `26` copied offline Studio viewer bundles inside `outputs/webgl_*`), `.txt=13`.

## 2. Direct Canonical Verification of All 246 Validation GLBs

All `246` quarantined validation GLBs (including the `41` `0_phase0/room_scene.glb` files) were directly matched byte-for-byte & SHA-256 against surviving canonical copies in `outputs/validation_zymjdry0/`, and every canonical GLB loaded cleanly in `trimesh`:

| Canonical GLB Path (outside quarantine) | Matched | Size (bytes) | Loadable | Meshes |
|---|---:|---:|:---:|---:|
| `outputs/validation_zymjdry0/0_phase0/room_realistic.glb` | `41/41` | `5,058,464` | `True` | `35` |
| `outputs/validation_zymjdry0/0_phase0/room_scene.glb` | `41/41` | `21,360` | `True` | `12` |
| `outputs/validation_zymjdry0/0_phase0/room_stylized.glb` | `41/41` | `2,962,248` | `True` | `35` |
| `outputs/validation_zymjdry0/1_room_02/room_realistic.glb` | `41/41` | `7,898,956` | `True` | `101` |
| `outputs/validation_zymjdry0/1_room_02/room_scene.glb` | `41/41` | `30,256` | `True` | `25` |
| `outputs/validation_zymjdry0/1_room_02/room_stylized.glb` | `41/41` | `4,684,220` | `True` | `101` |

## 3. Protected Baseline Correction (`tools/output_catalog.py`, `tools/project_cleanup.py`)

- `outputs/phase0/`, `outputs/room_02/`, and `outputs/validation_zymjdry0/` are now explicitly classified **`("baseline", "protected", "keep_permanently")`** and guarded inside `PROTECTED_EXACT_PREFIXES` (regression tested in `tests/test_project_cleanup.py`).
- **Revised future archive candidates** (deferred, untouched): **`19` dirs / `2,249.14 MB`** (down from `21` dirs / `2,380.61 MB`; `131.47 MB` of original baselines protected).

## 4. Frozen Candidate Reproducibility (`v2_6_5_rc1`, `ae432ef`)

- **LF-normalized `src/` + `viewer/` hash**: detached read-only worktree at `ae432ef` = **`3101f74107ff3171...`** == active working tree **`3101f74107ff3171...`** (**EXACT MATCH**).
- **`git diff --name-status ae432ef -- src viewer`**: **EMPTY (`0` changes)**.
- **Raw-byte 4-dir worktree diff explanation**: `core.autocrlf=true` converted LF-saved working-tree files at freeze time (`7e09bd56...`) into CRLF upon detached checkout (`b2288b4b...`); additionally, Stage A/B added 5 cleanup-only files under `tools/` & `tests/` (`output_catalog.py`, `project_cleanup.py`, `storage_audit.py`, `test_project_cleanup.py`, `test_storage_audit.py`).

## 5. Cached 3-Room Replay & Full Regression Suite

| Room | Runtime (s) | Polygon Match | Props Match | Openings Match | Matched | mIoU (Ref) | GLB Loadable |
|---|---:|:---:|:---:|:---:|---:|---:|:---:|
| `room_01` | `28.70` | `True` | `True` | `True` | `33/102` | `0.5385` (`0.5385`) | `True` |
| `room_02` | `33.96` | `True` | `True` | `True` | `71/172` | `0.4749` (`0.4749`) | `True` |
| `friend_bedroom_01` | `18.63` | `True` | `True` | `True` | `57/143` | `0.4626` (`0.4626`) | `True` |

- **Fresh single-run test suite (`outputs/test_suite_avyrz8id/receipt.json`, `2027-01-01T18:12:42Z → 18:14:13Z`, exit `0`)**: Python **`376 passed, 2 skipped`** (`66.63 s`), JavaScript **`23/23 passed`** (`323.5 ms`), strict saved GLBs **`6/6 passed`** (`21.72 s`).
- **Protected inference caches**: **`3/3` healthy**, `0` missing/corrupt/mismatched.

## 6. Stage C Permanent-Disposal Eligibility (Proposal Only — Nothing Deleted)

| Category | Files | Logical MB | Risk | Recovery |
|---|---:|---:|---|---|
| A. Exact duplicates w/ canonical copies | `246` | `807.64` | Very low | Surviving copies in `outputs/validation_zymjdry0/` |
| B. Reproducible temp benchmark runs | `5,514` | `1,523.06` | Low | Re-run CPU reconstruction from preserved inference caches |
| C. Reproducible WebGL test outputs | `1,998` | `726.08` | Very low | Re-run offline `scripts/verify_studio` |
| D. Unique / ambiguous | `0` | `0.00` | None | Kept in workspace |
| E. Missing / invalid evidence | `0` | `0.00` | None | N/A |
| **Total eligible (requires approval)** | **`7,758`** | **`3,056.79`** | — | **Requires separate explicit user authorization** |

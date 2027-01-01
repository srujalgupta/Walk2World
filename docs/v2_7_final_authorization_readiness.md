# V2.7 Final Authorization Readiness Report

- **Decision**: **`READY_FOR_AUTHORIZATION`** *(zero failed or unresolved mandatory technical gates; expected locked authorization gates remain strictly locked pending explicit user approval).*
- **Frozen candidate**: `v2_6_5_rc1` (`ae432ef75de1caf395214df1d966dcccd5a76f01`).
- **Original `freeze_manifest.json`**: untouched. Zero edits to `src/` or `viewer/`. Zero deletions, zero quarantine changes, zero cache clears, zero GPU/Colab runs, zero access to locked recordings.

## 1. Resolution of Failed Freeze Verification Gate

- **Historical failure preserved**: the previous detached-worktree check (`b2288b4b...`) failed raw comparison against `freeze_manifest.json` (`7e09bd56...`).
- **Exact root cause proven** (`core.autocrlf = true`, no `.gitattributes`):
  - Of the `150` tracked files across `src/`, `viewer/`, `tools/`, `tests/` at `ae432ef`, `23` had `CRLF` endings on disk and `127` had `LF` endings on disk when `freeze_manifest.json` was computed.
  - A fresh detached checkout under `core.autocrlf = true` converts all text files to `CRLF` (`b2288b4b22dcb98616d3076691bf99c177fc5cc6d0551067522db0de9cd2ec74`).
- **Exact original raw hash REPRODUCED**: computing `source_tree_sha256` on the active working tree scoped to the exact `150` tracked files at `ae432ef` reproduces **`7e09bd56ab6e5ea0aabcaf36c3d9b0ac154907f1b48d6b84be1c4fdd9fdf202f`** **bit-for-bit (`True`)**.
- **Immutable canonical Git-blob hash established** (via `git cat-file blob`, zero checkout conversion, never normalizing binary files): **`15ba362e7750035b1703c96fa47488391feba2bb94929b5cc48d18a4fd5b379c`**.
- **4-dir per-file classification (`tools/preflight_gate.py`)**:
  - `exact_match`: **`127`**
  - `crlf_only_text_diff`: **`23`** (text only — zero content or binary diffs)
  - `content_mismatch`: **`0`**
  - `binary_mismatch`: **`0`**
  - `missing_file`: **`0`**
  - `unexpected_extra_file`: **`7`** (all allowlisted post-freeze tooling/test files under `tools/` & `tests/`)
  - `disallowed_extra_files`: **`[]`**

## 2. Strict Preflight Decision Logic (`tools/preflight_gate.py`, `tests/test_preflight_gate.py`)

Separates passed, failed, unresolved mandatory technical gates, verified alternative equivalence checks, and expected locked authorization gates. Any failed or unresolved mandatory technical gate ALWAYS returns `BLOCKED_TECHNICAL_VERIFICATION` — never `READY_FOR_AUTHORIZATION`.

## 3. Exact Future Authorized V2.7 Blind Execution Procedure *(DO NOT RUN UNTIL AUTHORIZED)*

1. Confirm explicit user authorization for **ONE** free-tier Colab T4 session on **`friend_bedroom_02.mp4`** only (`friend_full_house_01.mp4` remains locked for V3.0).
2. Checkout exact frozen revision `ae432ef75de1caf395214df1d966dcccd5a76f01` in Colab (owner-only Drive permissions; reuse existing HF/model caches; **zero auto-retries**).
3. Run single inference pass into isolated namespace `outputs/external_blind_02/<run_id>/inference/` saving `vggt_out.npz`, `detections.json`, `masks.npz`, `keyframes/`. Release Colab runtime immediately after saving & hashing raw predictions.
4. Locally run frozen **Mode A** V2.6.5 (`relation_policy="v2_6_5_clean"`) on the cached predictions with zero hints/measurements; immediately freeze & SHA-256 hash `scene_manifest.json`, all 3 GLBs, and `fixed_obs_set.json`.
5. Replay historical engines (Legacy, V2.5, V2.6, V2.6.2, V2.6.4) locally on the **exact same raw predictions** (zero extra GPU cost).
6. Capture verified Studio screenshots (`overview`, `topdown`, `closeup`, `walk`, `overview_best`, top-5 overview candidates, `diagnostics`) confirming exact selector label, `manifest_sha256`, and `http_400+ = 0`.
7. Package private review archive (gitignored, CRC + SHA-256 verified) and report honest metrics before any code changes. Any V2.7 code change advances the version and reclassifies `friend_bedroom_02.mp4` as regression data thereafter.

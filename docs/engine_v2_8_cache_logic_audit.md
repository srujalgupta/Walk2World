# Engine V2.8.0 — Cache Correctness & Code Logic Audit Report

## 1. Confirmed Derivative Texture Cache Bug Root Cause

During V2.7 blind external validation on `friend_bedroom_02`, cold execution (`87.22 s`) and warm execution (`15.45 s`) produced byte-identical geometry and coordinates, but warm runs omitted **`props[i].texture_source`** on all 12 props (`cache_manifest_diff_before.json`: **`12` diffs**).

### Root Cause
1. **`src/pipeline_runner.py` (`textures()`)** attempted to restore `texture_source` from `cached_tex["props"][pid].get("source")`.
2. **`src/texture_extractor.py`** actually writes `texture_source` directly onto `manifest["props"][i]["texture_source"]` (`"blended"` / `"synthesized"`), **never** into `realistic_textures["props"][pid]["source"]`.
3. **`src/texture_cache.py` (`store_textures_atomically`)** never persisted per-prop texture metadata (`texture_source`, `requires_review`, `bedcover_quality`).

### Additional Cache Defects Fixed in `w2w_tex_cache_v2`
- **Partial frame hashing fixed**: `compute_texture_cache_key()` previously hashed only the first `4,096` bytes + size of each keyframe. Now hashes the **full SHA-256** of every `frame_*.jpg` / `frame_*.png`.
- **Expanded prop signature**: added `original_category`, `room_ownership`, `attached_to`, `elevation_m`, and `yaw_deg`.
- **Durability**: added explicit `flush()` + `os.fsync()` for copied texture files and `cache_entry.json` prior to atomic `os.replace()`.
- **Schema upgrade & safety**: bumped `DERIVATIVE_CACHE_VERSION = "w2w_tex_cache_v2"`, safely rejects legacy `w2w_tex_cache_v1` entries lacking `prop_metadata` (`legacy_cache_version_upgrade`), rejects path traversal (`unsafe_path:*`), tampered bytes (`hash_mismatch:*`), and corrupt JSON (`corrupt_metadata`).
- **No hardcoding**: exact per-prop values produced by `extract_realistic_textures()` are persisted and restored verbatim.

## 2. Cold vs Warm Manifest Parity Proof (After Fix)

| Room | Cold (s) | Warm (s) | Speedup | Manifest Diffs Before | Manifest Diffs After |
|---|---:|---:|---:|---:|---:|
| `room_01` | `41.10` | `23.53` | `−42.7%` | — | **`0`** |
| `room_02` | `52.54` | `27.88` | `−46.9%` | — | **`0`** |
| `friend_bedroom_01` | `25.09` | `14.58` | `−41.9%` | — | **`0`** |
| `friend_bedroom_02` | `26.44` | `14.41` | `−45.5%` | **`12`** | **`0`** |

*(Cold/warm run-to-run variation reflects OS filesystem cache warming in addition to skipping PBR texture extraction.)*

## 3. Repository-Wide Code Logic & Duplication Audit

- **Duplicate SHA-256 helpers consolidated**:
  - `src/texture_cache.py`: removed local `_sha256_file`, now reuses `src.artifact_io.file_digest`.
  - `src/evaluation/pipeline_eval.py`: removed local `_sha256_file`, now reuses `src.artifact_io.file_digest`.
  - `src/evaluation/release_validator.py`: `sha256_file` now delegates directly to `src.artifact_io.file_digest` (preserving public API).
- **Dead helper removed**: removed unused `_fsync_file()` in `src/texture_cache.py`.
- **AST hygiene scan across all `src/**/*.py`**:
  - Mutable default arguments (`[]`, `{}`, `set()`): **`0`**
  - Bare `except:` clauses: **`0`**
  - Narrow typed `except ...: pass` blocks: **`7`** (`ValueError`, `ImportError`, `FileNotFoundError`, `OSError` — zero broad `Exception` swallowing).
- **Historical engine preservation**: zero historical reconstruction policies removed or modified; Legacy through V2.6.5 remain reproducibly selectable.

## 4. Verification

- `tests/test_cache_parity_v28.py` covers all 10 required scenarios (semantic equality, metadata equality, geometry equality, asset equality, missing metadata rejection, corrupt/traversal rejection, tail-byte & config invalidation, interrupted write safety, concurrent writer safety, legacy v1 compatibility).
- Evidence files in the private V2.8 review package: `cache_manifest_diff_before.json`, `cache_manifest_diff_after.json`, `performance_isolation_report.json`.

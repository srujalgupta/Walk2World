# Project Cleanup Stage A — Read-Only Storage & Duplication Audit

- **Mode**: **100% read-only** (zero deletions, zero moves, zero cache clears, zero weight touches, zero frozen V2.6.5 changes, zero GPU/Colab runs, zero locked video access).
- **Reusable utility**: `tools/storage_audit.py` (`tests/test_storage_audit.py`).
- **Private review archive**: `outputs/review/project_cleanup_stage_a_review.zip` (gitignored).

## 1. Total Project Storage Consumption

| Scope | Files | Directories | Size (MB) | Size (GB) |
|---|---:|---:|---:|---:|
| Workspace (excl. `.git`) | `30,987` | `3,832` | **`8,416.69`** | **`8.219`** |
| `.git` metadata | `169` | — | `4.10` | `0.004` |
| **Combined total** | **`31,156`** | — | **`8,420.79`** | **`8.223`** |

## 2. Major Directories

| Directory | Files | Size (MB) | Size (GB) |
|---|---:|---:|---:|
| `outputs/` | `23,445` | `7,924.37` | `7.739` |
| `.venv/` | `7,025` | `347.03` | `0.339` |
| `test_videos/` (authorized dev footage) | `3` | `137.09` | `0.134` |
| `src/` | `132` | `2.53` | `0.002` |
| `tests/` | `161` | `1.93` | `0.002` |
| `assets_cc0/` | `44` | `1.11` | `0.001` |
| `viewer/` | `11` | `1.06` | `0.001` |
| `tools/` | `34` | `0.44` | `0.000` |
| `docs/` | `73` | `0.42` | `0.000` |

## 3. Exact Duplication Summary (SHA-256, Reference — Overlaps Buckets Below)

- **All exact duplicate groups**: `1,493` groups / **`6,384.17 MB`** redundant bytes
- **Duplicate GLB exports**: `133` groups / **`3,157.87 MB`** redundant bytes
- **Duplicate textures & screenshots**: `743` groups / **`2,802.31 MB`** redundant bytes
- **Model weights inside repo**: **`0` files (`0.0 MB`)** — weights remain exclusively in Colab/HF cache.

## 4. Key Bucket Investigations

- **26 obsolete `webgl_*` test directories**: confirmed **`26` dirs, `726.08 MB`, `0` code/test references** — disposable ephemeral browser test runs.
- **`test_suite_*` directories**: `39` total (`6` failed/incomplete; keeping newest 2 frees `0.26 MB` of older logs).
- **Isolated perf/soak temporary runs**: **`1,624.62 MB`** (`_isolated_perf_*`, `_mem_loop*`, `_alt_perf`, `_mem64`).
- **Historical engine outputs (`engine_v2_2..v2_6_4`)**: `20` dirs total (`engine_v2_*`).
- **Historical review packages**: `12` entries (`324.09 MB` in `outputs/review/`).
- **Partial / zero-byte files**: `46` flagged (primarily empty markers / test placeholders).

## 5. Code Duplication & Static Dependency Audit (`88` Python files)

- **AST duplicate function groups**: `2`
- **Unused imports**: `8`
- **Broken internal imports (PEP 420 aware)**: **`0`** (`src.validation` confirmed valid namespace package)
- **Potentially unreferenced scripts**: **`0`**

## 6. Non-Double-Counted Recoverable Storage Estimate

Each byte is assigned to at most **one** disjoint bucket (`232.24 MB` overlap between `_alt_perf/_mem64/_mem_loop` inside `engine_v2_6_4_20261226` and historical engine outputs explicitly subtracted):

| Tier | Bucket | Size (MB) | Size (GB) |
|---|---|---:|---:|
| **Potentially safe to remove** | Isolated perf & soak temp runs | `1,624.62` | `1.587` |
| | Ephemeral `webgl_*` test dirs (`26`) | `726.08` | `0.709` |
| | Disposable `__pycache__` / `.pytest_cache` / temp | `59.58` | `0.058` |
| | Old `test_suite_*` dirs (keep newest 2) | `0.26` | `0.000` |
| | **Removal subtotal** | **`2,410.54`** | **`2.354`** |
| **Safe to archive off-workspace** | Historical engine outputs (excl. temp above) | `2,249.14` | `2.196` |
| | Historical review packages (keep V2.6.5 freeze) | `282.89` | `0.276` |
| | **Archive subtotal** | **`2,532.03`** | **`2.473`** |
| **Combined non-overlapping** | **Removal + Archive** | **`4,942.57`** | **`4.827`** |

> **58.7%** of the workspace is safely removable or archivable **without touching a single raw GPU inference cache, original video, CC0 asset, private evaluation file, Git commit, or frozen V2.6.5 artifact**.

## 7. Recommended Long-Term Layout

- **Protected core (keep locally)**: `src/`, `viewer/`, `tools/`, `scripts/`, `tests/`, `docs/`, `schemas/`, `assets_cc0/`, `private_eval/`, `outputs/colab/*/recovery/*/inference/`, `outputs/external_test_01/*/inference/`, `outputs/colab_baseline_riwljr4z/`, `outputs/release_candidates/v2_6_5/`.
- **Cold archive tier (move off workspace in future Stage B after approval)**: `outputs/engine_v2_2..v2_6_4/`, older `outputs/review/*` archives.
- **Ephemeral tier (safe cleanup in future Stage B after approval)**: `outputs/webgl_*`, old `outputs/test_suite_*`, `outputs/*/_isolated_perf_*`, `outputs/*/_mem_loop*`, `__pycache__`, `.pytest_cache`.

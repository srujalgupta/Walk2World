# Walk2World Engineering Cleanup Report

Date: `2026-12-26`
Branch: `checkpoint/colab-validation-20261223` (base `8ebee56`; `main` untouched at `3515e5d`)
Cache Preservation Policy: **Strictly non-destructive** — zero model weights, inference predictions, caches, historical outputs, review packages, or locked datasets were deleted.

## 1. Repository Inventory & Storage Breakdown (Baseline)

- **Workspace total (excluding `.git`)**: `19,128` files, `5,239.4 MB`.
- **Code/doc files scanned** (`src/`, `scripts/`, `tools/`, `tests/`, `viewer/`, `unity/`, `schemas/`, `docs/`, `notebooks/`, excl. `vendor/` & `__pycache__` & locked datasets): `199` files (`127` Python files, `647` top-level functions, `29,800` lines).
- **Exact SHA-256 duplicate files across code/docs**: **`0`**.
- **Largest modules watchlist (retained without blind rewrite)**:
  - `src/scene_reconstructor.py` (`3,843` lines, `180.9 KB`)
  - `src/room_builder.py` (`1,600` lines, `73.7 KB`)
  - `src/texture_extractor.py` (`1,490` lines, `77.5 KB`)
  - `tools/tester_app.py` (`1,137` lines, `49.9 KB`)
- **`outputs/` breakdown (report-only, zero deletions)**:
  - `other_outputs`: `91` dirs, `3,980` files, `1,780.75 MB`
  - `version_benchmarks`: `9` dirs, `3,543` files, `1,049.32 MB`
  - `ephemeral_webgl_runs`: `26` dirs, `1,998` files, `726.08 MB`
  - `protected_inference_and_colab`: `3` dirs, `1,062` files, `559.04 MB`
  - `review_packages`: `10` dirs, `692` files, `472.02 MB`
  - `protected_original_archives`: `2` dirs (`phase0=75`, `room_02=154`), `229` files, `131.47 MB`
  - `test_suite_receipts`: `32` dirs, `118` files, `0.27 MB`
  - `protected_private_eval`: `1` dir, `8` files, `0.16 MB`
  - Disposable caches (`__pycache__`, `.pytest_cache`): `7` dirs, `3.09 MB` (**report-only, NOT deleted**).

## 2. Duplicate Code Consolidated

- **4 independent 2D box IoU implementations** consolidated into one canonical tested helper `src/geometry_tolerances.py::box_iou_xyxy` (with explicit zero-area and inverted-box guards):
  - `src/opening_classification.py::_box_iou_xyxy`
  - `src/semantic_classification.py::_box_iou_2d`
  - `src/opening_evidence.py::_box_iou_xyxy`
  - `src/reprojection.py::_box_iou`
- Additional duplicate AST pair noted (test-only helpers, retained for fixture isolation):
  - `src/evaluation/production_path_bench.py:_wall_points` vs `src/evaluation/production_path_suite.py:_wall_pts`.

## 3. Unused Imports & Hygiene Cleaned

- Removed verified unused imports:
  - `src/object_relations.py`: `shapely.geometry.Polygon`
  - `src/opening_classification.py`: `numpy as np`
  - `tests/test_engine_v2_6_1.py`: `build_opening_classification_audit`
- Noted 12 UTF-8 BOM (`U+FEFF`) files (Python imports cleanly; noted for future normalization without unnecessary churn).
- Remaining minor unused imports logged for optional follow-up (`src/room_builder.py:apply_stylized_theme_to_image`, `src/validation/quality.py:atomic_json`, `src/evaluation/metrics.py:Point/MODE_B_ASSISTED/MODE_C_PRECISION`, `tools/tester_app.py:asdict`, 4 test files).

## 4. Storage Recovered

- **`0 bytes` deleted** — strictly honored the cache-preservation mandate. `tools/cache_audit.py` reports `3.09 MB` in disposable `__pycache__`/`.pytest_cache` and `726.08 MB` in `26` historical `webgl_*` run folders as dry-run candidates only.

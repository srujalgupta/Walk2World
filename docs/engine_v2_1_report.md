# Reconstruction Engine V2.1 — Engineering Report

> Public-safe report. Zero private ground-truth measurements are included. All Engine V2.1 upgrades remain **opt-in**; legacy defaults are strictly preserved.

## Executive Summary

Engine V2.1 preserves every measurable geometric improvement of Engine V2 while **eliminating the doorway entrance regression**, **eliminating partial-view furniture shrinkage bias**, **adding sloped-ceiling consensus**, **expanding production-path synthetic validation from 4 to 24+ scenarios across 3 splits**, and completing a **36-combination factorial ablation**.

## Reports in This Batch

- [Portal Anchoring Investigation](portal_anchoring_investigation.md)
- [Production-Path Generalization Report (24 scenarios)](production_path_generalization_report.md)
- [Furniture Geometry V2.1 (Visibility-Aware Bounds)](furniture_geometry_v2_1.md)
- [Ceiling Reliability Report (Kitchen Trace + Sloped Ceilings)](ceiling_reliability_report.md)
- [Multi-Room Integration Report](multi_room_integration_report.md)

## Production Modules Added / Updated (All Opt-In)

1. **`src/portal_anchoring.py`** (`boundary_policy="v2_1_portal_anchored"`): multi-hypothesis doorway portal anchoring (`A_retracted_room_wall`, `B_recessed_alcove`, `C_connecting_hallway`, `D_unreliable_candidate`) separating opening recovery from floor-polygon expansion.
2. **`src/observation_bounds.py`** (`prop_bounds_policy="visibility_aware"`): border-clipping, spatial coverage, confidence, and density-invariant multi-view extent estimation with explicit uncertainty metadata.
3. **`src/ceiling_estimation.py`**: sloped-ceiling multi-view normal consensus, angular dispersion, confidence rating, and ceiling-vs-wall upper gap diagnostics.
4. **`src/opening_evidence.py`**: `diagnose_window_evidence` separating `confirmed_window`, `probable_occluded_window`, `curtain_only_observation`, `reflection_candidate`, and `unsupported_opening`.
5. **`src/evaluation/metrics.py`**: `audit_room_dimension_definitions` (AABB, OBB/min-area-rect, dominant wall-to-wall span, interior clear dims, polygon area, rectangularity ratio) plus dimension-only object evaluation guard.
6. **`src/evaluation/production_path_suite.py`**: 24 diverse real-pipeline synthetic point-cloud scenarios across `development`, `validation`, and `held_out_synthetic` splits (original 4 scenarios in `production_path_bench.py` preserved untouched).
7. **`src/multi_room.py`**: shared/duplicate wall detection (`find_shared_and_duplicate_walls`), exterior/unvisited doors (`register_unconnected_door`), and combined deduplicated export (`export_combined_scene`).
8. **`tools/tester_app.py`**: connects `assess_capture_quality` and `processing_profiles` (`fast_preview` / `balanced` / `high_quality`) directly into the user-facing workflow.
9. **`tools/run_new_video.py`**: single reproducible end-to-end Mode A CLI workflow with isolated workspace creation, frozen Mode A manifest, checksums, and zero private GT reads.

## Controlled Factorial Results (`36` kitchen combos + `36` local-only bedroom combos + `19` synthetic combos)

- **Door retention with zero hallway leakage** (`room_01`, across all `12` combos per boundary policy):
  - `evidence_aware`: `2` doors, `16.98 m²` (inflated hallway cell)
  - `v2_doorway_aware`: `1` door, `14.85 m²` (entrance regression)
  - **`v2_1_portal_anchored`**: **`2` doors**, **`14.85 m²`** (zero hallway expansion!)
- **Kitchen (`room_02`) stability**: **`36/36`** combinations retain `6` walls, `1` door, `1` window, `17` props, `0` false anchors.
- **24-scenario production-path synthetic suite** (`96` real-pipeline runs, `0` critical errors):
  - `v2_1_portal_vis` achieves lowest object error across all 3 splits (`2.37%` / `2.11%` / `1.94%`), `100%` opening P/R on `validation`, `100%` recall on `held_out_synthetic`, and raises `held_out_synthetic` Boundary IoU from `0.8574 → 0.8905`.

## Verification Receipts

- **Full regression suite** (`outputs/test_suite_1zi1gw63/receipt.json`, exit `0`):
  - Python: **`304 passed, 2 skipped`** (`127.35 s`, process `132.016 s`)
  - JavaScript: **`17 passed, 0 failed`** (`244.17 ms`, process `0.352 s`)
  - Strict saved-GLB exports: **`6/6 passed`** (`31.916 s`)
- **Offline Chromium Studio** (`outputs/webgl_obp_4_oh`, exit `0`): passed with `--headless --offline --sample`.
- **Original artifact hashes**: **`231/231 SHA-256 matched, 0 mismatched`**.
- **Local interactive review package** (`outputs/engine_v2_1_review_package_20261225`, gitignored): `167` checksummed files including Greybox/Realistic/Stylized GLBs for both cached rooms and SVG floor-plan overlays.
- **Privacy scan** (`python -m tools.review_changes`): `0` flagged.

## Remaining Honest Limitations

- Bedroom curtained window remains automatically unrecovered (surfaced as `probable_occluded_window` for human review).
- Real metric depth foundation model inference (Depth Pro / UniDepth / Metric3D v2) remains disabled pending authorization and license review; zero weights downloaded.
- Continuous multi-room real walkthrough video reconstruction has not yet been executed.
- Unity 6 Editor runtime tests remain pending local Editor availability.

# Walk2World Engine V2.8.2 — Code Logic & Duplicate Code Audit

**Date**: 2027-01-02  
**Branch**: `checkpoint/colab-validation-20261223`  
**Scope**: `src/` and `tools/` (`87` Python modules scanned with UTF-8-SIG AST parsing).

## 1. Repository-Wide AST Audit Summary (`code_logic_audit.json`, `duplicate_code_audit.json`)

| Metric | Count | Status |
| --- | ---: | --- |
| Python modules scanned | `87` | Complete |
| Exact duplicate files (SHA-256) | `0` | Clean |
| Duplicate normalized function bodies (`>= 4` stmts) | `1` | `src/evaluation/production_path_bench.py:25:_wall_points` vs. `src/evaluation/production_path_suite.py:30:_wall_pts` (evaluation fixtures, kept isolated) |
| Mutable default arguments | `0` | Clean |
| Bare `except:` clauses | `0` | Clean |
| Silent `except Exception: pass` handlers | `0` | Clean (initial scan flagged 6 UTF-8 BOM files as parse errors; re-scan with `utf-8-sig` confirmed `0` actual silent handlers) |
| Unused import removed in V2.8.2 | `1` | Removed dead `import math` in `src/boundary_hypotheses.py` |

## 2. Confirmed Logic Bugs Fixed in V2.8.2

### `BUG-V282-01` — Pre-Demotion Doorway Obstruction Ordering (`src/scene_reconstructor.py`)
- **Existing behavior**: `audit_room_containment()` ran before `opening_classification_audit` and `ambiguous_opening_candidates` demoted wardrobe-panel / alcove-cabinet doors out of `walls[].openings`. As a result, `friend_bedroom_01` reported `Door_01` as obstructed despite `0` accepted doors, and `friend_bedroom_02` reported `Door_02` as obstructed despite `1` accepted door and `2` ambiguous openings.
- **Root cause**: Stage-ordering mismatch between containment audit and opening demotion.
- **Fix (opt-in `v2_8_2_audit` / `v2_8_2_clean`)**: Moved `audit_room_containment()` strictly **after** opening demotion and passed `ambiguous_openings` and `rejected_openings` separately. Historical `v2_8_1_clean` ordering remains reproducible for baseline comparison.
- **Regression test**: `tests/test_engine_v2_8_2.py::test_doorway_separation_excludes_ambiguous_and_rejected`.

### `BUG-V282-02` — Fixed Single-Winding Door Swing & Missing Reachability (`src/room_containment.py`)
- **Existing behavior**: Evaluated only one hardcoded swing normal `(uz, -ux)` without verifying whether that side entered the room polygon, and lacked passage width clearance or walkable region connectivity.
- **Fix**: Selects the room-polygon-contained inward normal as primary hypothesis (`inward_confirmed` vs. `hinge_direction_uncertain`), records `alternate_swing_blocker_count`, estimates `clear_passage_width_est_m` and `passage_passable_70cm`, and adds grid BFS `navigation_reachability` (`connected_regions`, `reachable_ratio`, `disconnected_area_m2`).
- **Regression test**: `tests/test_engine_v2_8_2.py::test_doorway_unblocked_and_disconnected_region_detection`.

### `BUG-V282-03` — Reparse-Point / Junction & Active-PID Gaps (`tools/temp_lifecycle.py`)
- **Existing behavior**: V2.8.1 checked `is_symlink()` only, without Windows NTFS `FILE_ATTRIBUTE_REPARSE_POINT` (`0x0400`) junction guards or stale-owner PID liveness reporting inside `_scratch/`.
- **Fix**: Added `_is_symlink_or_junction()` across `os.walk` and cleanup guards, `_is_pid_alive()` owner reporting, `BaseException` failure retention, and label sanitization.
- **Regression test**: `tests/test_engine_v2_8_2.py::test_temp_lifecycle_cleanup_and_error_retention`.

### `OPT-V282-01` — Broad-Phase AABB Pre-Reject (`src/collision_severity.py`, `src/room_containment.py`)
- Added prepared floor-polygon containment fast paths (`inset_prep.contains(fp)`) and bounding-box rejection before exact Shapely `intersection()` calls (zero behavioral change).

## 3. Pipeline Trace Summary

`Video metadata → Keyframe selection → Cached VGGT/DINO/SAM → Multi-view lifting → Alignment & statistical scale → Structural boundary/ceiling → Semantic validation (AC/curtain/monitor) → Duplicate & sliver-counter merging → Concave-clamped completion → Opening classification & demotion → Post-demotion containment & reachability → Derivative texture cache (w2w_tex_cache_v2) → Manifest & 3-mode GLB export → Studio`

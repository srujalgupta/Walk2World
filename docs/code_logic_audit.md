# Walk2World Deep Code Logic & Math Audit

Date: `2026-12-26`
Branch: `checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`)

## 1. Confirmed Logic Bugs Fixed

### Bug 1 (P1 — Studio Crash): Undefined `rebuildScene()` in Save Migration
- **Location**: `viewer/index.html` line `1889` (`migIncompatBtn.onclick`).
- **Root cause**: After `applySaveMigration(project, plan)` succeeded, the handler called `rebuildScene()`, which does not exist anywhere in `viewer/index.html`.
- **Impact**: Clicking **Preview & Migrate** threw `ReferenceError: rebuildScene is not defined` and dropped persistence of migrated edits.
- **Fix**: Replaced `rebuildScene()` with `save()` (which invokes `renderProject()`, refreshes floor plan, diagnostics, overlays, and persists the migrated v2 envelope + backup snapshot).
- **Regression test**: `tests/test_cleanup_logic_audit.py::test_studio_migration_has_no_undefined_rebuildscene`.

### Bug 2 (P1 — Multi-Instance Association): First-Match Observation Indexing Bug
- **Location**: `src/scene_reconstructor.py` (V2.6.1 semantic observation enrichment loop).
- **Root cause**: Scanning `for det in lifted: ... break` matched only the **first** detection sharing `(frame_idx, raw_label)` in `O(P × O × D)` time. In frames with multiple objects of the same raw label (e.g., two `range hood` or `cabinet` detections on opposite walls), an observation could inherit the wrong detection's `box_xyxy` and elevation.
- **Fix**: Pre-index aligned detections by `(frame_idx, raw_label)` once in `O(D)` time and pick the closest unassigned candidate ranked by `(score_diff, 3D_centroid_distance)`.
- **Verification**: Re-profiled across all 3 authorized rooms with identical outputs and zero regressions.

### Bug 3 (P2 — Silent Error Swallowing): 3 `except Exception: pass` Blocks
- **Location**: `src/triposr_runner.py` (lines `68`, `91`, `159`).
- **Root cause**: Broad `except Exception: pass` swallowed unexpected import errors (`rembg`, `torchmcubes`) and `simplify_quadric_decimation` failures silently.
- **Fix**: Narrowed import shims to `except ImportError: pass` and emit explicit `RuntimeWarning` diagnostics on unexpected import or mesh-decimation failures.

### Bug 4 (P2 — Edge-Case Safety): Unchecked Zero-Area / Inverted Boxes in IoU
- **Location**: 4 duplicate IoU helpers across `opening_classification.py`, `semantic_classification.py`, `opening_evidence.py`, and `reprojection.py`.
- **Root cause**: Clamped denominator with `max(1e-6, ...)` instead of explicitly rejecting zero-area or inverted boxes (`x1 <= x0` or `y1 <= y0`).
- **Fix**: Consolidated into `src/geometry_tolerances.py::box_iou_xyxy` with explicit validity guards.
- **Regression test**: `tests/test_cleanup_logic_audit.py::test_canonical_box_iou_edge_cases`.

## 2. Independent Mathematical & Geometry Verification

All checks verified directly on real V2.6.1 manifests and synthetic tests:

| Check | `room_01` | `room_02` | `friend_bedroom_01` | Status |
|---|---:|---:|---:|---|
| `det(R_total)` | `1.000000` | `1.000000` | `1.000000` | Pass (proper SO(3)) |
| `‖RᵀR − I‖∞` | `2.22e-16` | `2.22e-16` | `2.22e-16` | Pass (machine ε) |
| Polygon valid | `True` | `True` | `True` | Pass |
| `area == signed_area` | `14.8516` | `22.9862` | `13.0121` | Pass (consistent CCW winding) |

- **Umeyama `Sim(3)` recovery** (`test_sim3_exact_recovery_and_degenerate_polygon_safety`): exact scale (`1.75`) and `det(R) = 1.0`.
- **Degenerate polygon & zero-size overlap safety**: `classify_prop_room_ownership` returns `uncertain_ownership`; `classify_scene_overlaps_v261` returns `0` without crashing.

## 3. Studio Memory, Listener & Async Race Audit

- `loadRoomPreset`: guarded properly by monotonic `request = ++sequence` cancellation check; disposes discarded GLTFs cleanly if superseded mid-load.
- `disposeNodeTree`: traverses geometries, materials, every texture property (excluding shared `scene.environment`), and closes `ImageBitmap` objects.
- `URL.createObjectURL`: every call is paired with `URL.revokeObjectURL` (`finally` block for GLB blobs, timeout revoke for downloads).
- `requestAnimationFrame`: single animation loop only.
- Diagnostic overlays (`diagOverlayGroup`): disposes geometries and materials on every refresh.
- Remaining minor technical debt: `viewer/index.html` line count is large (`2,320` lines) — splitting overlay rendering into `viewer/overlays.mjs` is a safe future refactor.

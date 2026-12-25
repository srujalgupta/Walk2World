# Studio Editing, Live Cutouts, Persistence & E2E Report (Milestones D–K)

Date: 2026-12-25  
Branch: `checkpoint/colab-validation-20261223` (base: `ebd0087`, CI `51736796850` passed)

## Scope

Integrated Milestones E–K on top of Milestone D (`ebd0087`) into Walk2World
Studio (`viewer/editor.mjs`, `viewer/project.mjs`, `viewer/index.html`, and
`tools/test_suite.py`), verified via real Playwright Chromium `151.0.7922.34`
against both the experimental bedroom (`room_01`) and kitchen (`room_02`),
Node unit tests, full Python/export regression suite, and SHA-256 artifact
hash audit. Legacy reconstruction remains the default.

## Key Engineering Improvements

1. **Modular Studio editor (`viewer/editor.mjs`)** — pure, zero-Three.js
   helpers for unit conversion (`m`/`cm`/`mm`), drift-free multi-reference
   calibration relative to `base`, opening edit/move/resize/remove/hinge/swing
   (clearing stale `signed_angle_deg`), 2D wall cutout specs
   (`buildWallCutoutSpec`), semantic reclassification preserving
   `original_ai_classification`, lossless duplicate merging cleaning orphaned
   `realistic_textures` entries, nested parent-child rotation/scale
   propagation (`transformWithChildren`), walkthrough wall/prop collision checks
   (`isWalkPositionClear`, checking wall segments before `outside_floor`),
   v2 project envelopes with v1 migration, and 5-slot backup snapshot rings.
2. **Hardened project persistence (`viewer/project.mjs`)** — backward-compatible
   `Project.restore` supporting v2 envelopes, legacy v1 raw manifests,
   `studio.calibration_references` replay, `parent_id` chains with cycle
   rejection, `original_ai_classification` / `alternative_semantic_labels`,
   zero-padded manual openings (`Door|Window_Manual_0*[1-9]\d*`), hinge/swing
   edits, and wall opening overlap rejection while keeping all legacy strict
   tamper rejections intact.
3. **Live Studio UI wiring (`viewer/index.html`)**:
   - **Milestone E**: unit selector (`m`/`cm`/`mm`), multi-ref queue with live
     weighted-median preview and conflict/residual readout, Reset Scale to Base,
     and interactive 2-point 3D raycast measurement line.
   - **Milestone F**: real-time 3D wall cutouts via `THREE.Shape` + `holes` +
     `ExtrudeGeometry` with translucent glazing for window cutouts, preserving
     untouched baked PBR walls, plus Edit/Remove controls for existing openings.
   - **Milestone G**: nested parent-child translation/rotation/scale propagation,
     semantic category override preserving original AI detection evidence, and
     automatic `Merge duplicate` button for flagged pairs (`Desk_01`/`Counter_01`).
   - **Milestone H**: Flip Hinge / Flip Swing controls inside Door Sweep Physics
     and collision-aware first-person Walkthrough mode (`WASD`/arrows, drag
     look, `Q`/`Arrow` turn, `E` toggles nearby door, `Esc` exits).
   - **Milestone I**: v2 envelope autosave, 5-slot rotating backup snapshot
     dropdown/restore, duplicate project export, and Reset Original.
   - **Milestone J**: keyboard shortcuts (`Ctrl+Z`/`Ctrl+Y`/`W`/`E`/`R`/`Esc`)
     and in-place `Compare Original` / `Show Edited` toggle with HUD badge.
4. **Test runner (`tools/test_suite.py`)** — now runs both
   `tests/test_studio.mjs` and `tests/test_studio_editor.mjs`.

## Door Orientation Sweep Investigation (Milestone H)

Fresh full-range `1°` sweep measurements via
`src/validation/door_sweep.py` on cached `room_01` (after merging duplicate
`Counter_01` into `Desk_01`) and `room_02`:

| Room / Door | Orientation (`hinge / swing`) | Classification | Max Open | First Hit | Min Clearance |
| --- | --- | --- | --- | --- | --- |
| `room_01` `Door_02` (merged) | `left / inward` (current est.) | `physically_obstructed` | `23.0°` | `24.0°` | `0.0 m` (`Desk_01`) |
| `room_01` `Door_02` (merged) | `right / inward` | `physically_obstructed` | `51.0°` | `52.0°` | `0.0 m` (`Desk_01`) |
| `room_01` `Door_02` (merged) | `left / outward` or `right / outward` | `clear` | `90.0°` | — | `0.299 m` |
| `room_02` `Door_01` (kitchen) | `left / inward` (current est.) | `buffer_warning_only` | `90.0°` | — | `0.011 m` (`Cabinet_01`) |
| `room_02` `Door_01` (kitchen) | `right / inward` | `buffer_warning_only` | `90.0°` | — | `0.0373 m` (`Cabinet_01`) |
| `room_02` `Door_01` (kitchen) | `left / outward` or `right / outward` | `clear` | `90.0°` | — | `0.0621 m` |

## Defects Found & Fixed During Live E2E Testing

1. **Zero-padded manual opening ID regex (`viewer/project.mjs`)** —
   `^(Door|Window)_Manual_[1-9]\d*$` rejected `Window_Manual_01` produced by
   `addManualOpening`. Updated to `^(Door|Window)_Manual_0*[1-9]\d*$`.
2. **Stale `signed_angle_deg` (`viewer/editor.mjs`, `viewer/project.mjs`)** —
   `doorAngle` prefers `signed_angle_deg`, so flipping hinge/swing left doors
   visibly frozen at the old angle. Flip/update helpers now delete
   `signed_angle_deg`.
3. **Orphaned texture metadata on duplicate merge (`viewer/editor.mjs`)** —
   `mergeDuplicateProps` left `realistic_textures.props[dropId]`, causing
   `Project.restore` equality failure on real `room_01` reload. Now cleans up
   both `props` and `triposr_crops` entries.
4. **Spurious 404 console errors on legacy presets (`viewer/index.html`)** —
   Archived `phase0`/`room_02` lack `opening_diagnostics.json` /
   `scene_quality_report.json`. Gating sibling fetch on
   `reconstruction_meta.alignment` / `opening_diagnostics` / `preset.hasDiagnostics`
   eliminated browser 404 noise while keeping live auto-load for current runs.

## Verification Receipts

- **Full regression suite (`outputs/test_suite_xpqugu6b/receipt.json`, exit `0`)**:
  - Python: **`265 passed, 2 skipped in 41.92s`** (process `43.465 s`; skips: `gradio` missing, OS symlink privilege).
  - JavaScript: **`16 passed, 0 failed in 140.27 ms`** (`test_studio.mjs` + `test_studio_editor.mjs`, process `0.204 s`).
  - Strict saved-GLB exports (6 GLBs): **`passed`** (`21.438 s`).
- **Original artifact hashes**: **`231/231` SHA-256 matched, `0` mismatched** (`outputs/continuation_audit/inputs.json`).
- **Playwright Chromium `151.0.7922.34` E2E (`outputs/e2e_studio_20261225/e2e_report_v2.json`, exit `0`)**:
  - `console_errors: []`, `failed_requests: []`.
  - Auto-loaded 10 gates with `Wall_08` curtained window hint and `boundary_uncertainty`.
  - Multi-ref calibration preview/apply/reset (`cm` units, conflict detection `spread 109.0%`).
  - `Window_Manual_01` added & resized on `Wall_08` with visible live 3D cutout (`e2e_01_cutout_1440.png`, `e2e_03_walkthrough_1440.png`).
  - `Tv_01` attached to `Bed_01` and reclassified to `laptop` while preserving `AI orig: tv (0.861)`.
  - `Counter_01` merged into `Desk_01`; `Door_02` flipped `left/inward (23° max)` → `left/outward (90° clear, 0.299 m)`.
  - Full page reload restored v2 project (`Restored browser project (v2).`) with all edits intact and 5 backup snapshots (`e2e_05_reloaded_bedroom_1440.png`).
  - Walkthrough blocked at `Appliance_01` (wall/prop collision active).
  - Kitchen switch reset stale diagnostics (`boundary_uncertainty: unverified`, `occluded_window_review: passed`, `Door_01` `buffer warning only · 0.01 m`, `e2e_04_kitchen_1280.png`).
- **CI**: `ebd0087` (`51736796850`) **completed / success**.

## Remaining Limitations & Next Priorities

- Physical tape measurements of the bedroom (entrance clear width/height, room
  length/width, optional curtained window) are still needed to convert metric
  scale from inferred prior to verified truth.
- `Wall_08` curtained window remains manual-review-only by design.
- Kitchen `Door_01` `0.011 m` clearance is within measurement uncertainty.
- Unity 6 Editor is not installed locally; runtime import/PlayMode testing remains pending.
- Edited Studio v2 envelopes with `manual_created` cutouts are persisted and
  reloaded in Studio; wiring direct backend GLB re-export of Studio `manual_created`
  openings and `original_ai_classification` overrides is the logical next step.

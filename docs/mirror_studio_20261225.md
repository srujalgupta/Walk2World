# Phase 2–9: Mirror/reflection audit & modular Studio integration (2026-12-25)

Base: `fc6f7d6` on `checkpoint/colab-validation-20261223` (CI `51731806689` passed).

## 1. Phase 2 — Mirror & reflection investigation (`room_01` cell `(1,1)`)

Per-cell point-cloud provenance audit (`outputs/mirror_audit_20261225/`):

| Cell | Area (m²) | Inlier Cams | Flat-Floor Frames | Mirror-Frame Pt % | Near Mirrors | Risk Classification |
| --- | ---: | --- | --- | ---: | ---: | --- |
| `room_01 (0,0)` | 14.50 | `[4..14]` | 5 (7,334 pts) | 0.2% | 2 | `low` |
| `room_01 (0,1)` | 4.61 | `[0..3]` | 0 | 66.6% | 4 | `low` (has 4 cameras) |
| `room_01 (0,2)` | 2.87 | `[]` | 0 | 15.3% | 2 | `low` (closed entrance wall) |
| **`room_01 (1,1)`** | **1.43** | **`[]`** | **`0`** | **36.4%** | **4** | **`uncertain_mirror_adjacent`** |
| `room_02 (0,1)` | 5.99 | `[]` | 5 (9,565 pts) | 15.9% | 1 | `low` (floor-supported L-wing) |
| `room_02 (1,0)` | 7.63 | `[0..4]` | 2 (2,581 pts) | 37.8% | 1 | `low` (cameras + floor) |
| `room_02 (1,1)` | 6.00 | `[5..15]` | 5 (7,205 pts) | 0.0% | 0 | `low` |

Key finding: cell `(1,1)` is **NOT** purely a mirror reflection — **63.6%** of its points come from non-mirror frames (`frame_012: 5,428 pts`, `frame_011: 4,890 pts` showing the curved-pattern dark brown bathroom door), warped by depth curvature, plus **36.4%** mirror-frame bleed (`frame_013`/`frame_014`).
Therefore, `src/reflection_diagnostics.py` flags `(1,1)` as `uncertain_mirror_adjacent` (`auto_removed: false`) for human review rather than silently deleting it, and never penalizes zero-camera floor-supported regions like kitchen `(0,1)`.

## 2. Phases 3–9 — Modular Studio integration (`viewer/diagnostics.mjs` + `viewer/index.html`)

Added zero-Three.js ES module `viewer/diagnostics.mjs` mirroring our Python contracts and wired live into `viewer/index.html`:
- **Live Quality Gates Dashboard** (`#qualityCard`): evaluates 8 live gates (`passed`, `warning`, `failed`, `unverified`, `manual_review_required`), `All`/`Issues` filter (`8 -> 4`), clickable entity links selecting directly in 3D.
- **Interactive Door Sweep Physics** (`#doorSweepCard`): live `0°..90°` slider physically swinging the 3D door leaf (`45°` verified visually in Chromium), displaying `clear | buffer_warning_only | physically_obstructed`, `max_achievable_angle_deg`, and `min_clearance_m`.
- **Manual Opening Editor** (`#openingEditorCard`): wall selector, `window`/`door`, offset/width/height/sill validation (bounds, corner clearance, overlap, ceiling), explicit `"manual_created"` provenance, undo/redo, live bottom status update (`2D / 0W -> 2D / 1W`). Visual GLB wall-cutout rebuild requires backend export.
- **Parent-Child Support Links** in Selected Object Inspector (`Attach / Detach`), cycle prevention, propagated translation on Apply, and live support classification (`resting_on_floor`, `resting_on_prop`, `wall_mounted_candidate`, `unverified`).
- **Scene Hierarchy Search** (`#nodeSearch`, fixed post-render persistence after visual screenshot review) + **Bottom Status Strip** (`#bottomStatus`: room, area, scale, overall quality status, door/window/prop counts).

## 3. Verification & Benchmarks

- **Unit tests**: `tests/test_reflection_diagnostics.py` (`2/2` in `0.02 s`), `node --test tests/test_studio.mjs` (`10/10` in `142 ms`).
- **Full regression suite** (`outputs/test_suite_56t8xvwe/receipt.json`, **exit `0`**): Python **`263 passed, 2 skipped`** (`62.24 s`), Node **`10 passed`** (`129 ms`), six strict saved-GLB exports passed (`21.127 s`).
- **Original artifact integrity**: **`231/231` SHA-256 hashes matched** (exit `0`).
- **Playwright Chromium `151.0.7922.34` E2E** (`outputs/webgl_16yvadrm`): `complete: true`, `errors: []`. Load-to-ready (s):
  - `phase0`: Realistic **`1.857`** (vs `2.039`), Stylized **`1.885`** (vs `2.218`), Greybox **`0.890`** (vs `0.923`).
  - `room_02`: Realistic **`2.510`** (vs `2.880`), Stylized **`3.199`** (vs `3.237`), Greybox `1.754` (vs `1.697`).
- **Interactive UI audit** (`outputs/studio_ui_audit_20261225/`): `ERRORS: []`, quality filter `8 -> 4`, door slider `45°`, search filter `2` door rows, manual window `Window_Manual_01 (manual_created)` added (`2D / 1W`). Screenshots visually inspected at `1440×900` and `1280×720`.

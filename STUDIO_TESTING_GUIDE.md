# Studio WebGL verification

## 25 December 2026 — Milestones E–K Full E2E (`viewer/editor.mjs`, live cutouts, walkthrough, v2 recovery)

Playwright Chromium `151.0.7922.34` (`outputs/e2e_studio_20261225/e2e_report_v2.json`,
exit `0`) verified zero console errors and zero failed requests across both
experimental `room_01` and kitchen `room_02`:
- 10 canonical quality gates auto-loaded (`Wall_08` curtained window hint +
  `boundary_uncertainty` warning on `room_01`; reset cleanly on `room_02`).
- Multi-ref calibration (`m`/`cm`/`mm`, weighted-median preview, conflict
  warning, reset), live 3D `Window_Manual_01` wall cutout & resize, `Tv_01 ->
  Bed_01` attach + `laptop` override preserving `AI orig: tv (0.861)`,
  `Counter_01` duplicate merge into `Desk_01`, `Door_02` swing flip (`23° -> 90°`
  clear `0.299 m`), collision-aware walkthrough (`Blocked: prop (Appliance_01)`),
  `Compare Original` toggle, and full reload persistence of v2 envelope + 5-slot
  backup snapshot ring.
- Node unit tests now cover both `tests/test_studio.mjs` and
  `tests/test_studio_editor.mjs` (`16/16` passed).

## 25 December 2026 — Live Quality Gates, Door Sweep Physics, Opening Editor & Parent-Child

Modular `viewer/diagnostics.mjs` is now integrated into `viewer/index.html` and
verified in Playwright Chromium `151.0.7922.34`:
- `outputs/webgl_16yvadrm`: full `verify_studio.py` suite passed (`complete: true`,
  `errors: []`, 10/10 Node tests).
- `outputs/studio_ui_audit_20261225`: exercised Quality Gates `All`/`Issues`
  filter (`8 -> 4`), real 3D Door Sweep slider (`45°`), Node Search (`Door`),
  and Manual Opening Editor (`Window_Manual_01` with `manual_created`
  provenance, live status `2D / 1W`). Screenshots visually inspected at
  `1440×900` and `1280×720`; fixed post-render `#nodeSearch` persistence.

## 24 December recovered evidence and calibration variants

Both sets completed Chromium checks (151.0.7922.34), without captured errors,
in outputs/webgl_h675wypb and outputs/webgl_xjczl4h5. The latter exercised the
experimental bedroom door. Realistic screenshots were inspected for both rooms.
Screenshots include temporary editing/calibration from the test; use untouched
run manifests for quantitative room comparisons. Engine physics remains pending.

## 24 December entity regression

Node tests cover missing calibration targets and replacement templates, including
unchanged scene, undo and redo state. These are model-layer checks; no fresh
rendered browser verification was performed for this batch.

Test both downloaded rooms with `python -m scripts.verify_studio --results
outputs/colab/BATCH/results --headless --channel bundled`. The harness maps
room_01 to the first Studio preset in an isolated server directory. It never
replaces outputs/phase0. Verify the ceiling is hidden in 3/4 and top views,
visible inside, and still present in the GLB. An explicit saved hide takes
precedence. If a room has no door, the test checks the disabled control and
records the missing interaction separately. Inspect screenshots for occlusion
even when pixel variation is high.

On 23 December 2026 the captured pair and the synthetic sample passed in headless
Chromium. See [browser timings and exact evidence folders](BENCHMARK_REPORT.md).
Repeat using `python -m playwright install chromium`, then
`python -m tools.dev webgl sample` and `python -m tools.dev webgl`.
The Node project tests exercise document operations separately.
The following script is prepared for a desktop
with WebGL2, Edge or Chrome, access to unpkg and the two captured room folders.
Run from the repository root in an environment with the CPU dependencies.
Playwright is optional and separate from the runtime requirements.

```powershell
python -m pip install playwright
python -m scripts.verify_studio --channel msedge
```

Use `--channel chrome` for an installed Chrome browser. The test uses a
temporary browser context, starts a loopback server and prints a unique
outputs/webgl_ directory. Check evidence.json for completion and errors.
It verifies the canvas context, edits position, width and rotation, checks
undo/redo and three mode switches, cycles camera and label controls, replaces
a prop with another room template, drags in plan view, calibrates and compares
two downloaded projects across reload and rapid switching. It sends bad GLB
and JSON inputs and exports the edits through the CPU runner. It records
screenshots and request-to-ready durations. These durations include UI and
loader work. Inspect the screenshots even if the assertions pass.

## Manual review

1. Start `python -m http.server 8080 --bind 127.0.0.1` and visit
   `http://127.0.0.1:8080/viewer/` in a fresh profile. See [Studio](docs/studio.md).
2. For both rooms compare Greybox, Realistic and Stylized with a fixed camera,
   lighting and canvas size. Check the floor, door pivots, glass, ceiling visibility,
   materials, shadow edges and label occlusion. Inspect console errors.
3. Select through the hierarchy, viewport and plan. Drag all handles on an
   asymmetric object and verify outline, X/Z, elevation, yaw, scale and undo.
   Replace uses a new ID and keeps the position. Check the original remains
   undoable. Verify all controls can be scrolled into view at 1280×720.
4. Save a project, restart the browser, load the matching preset and import the file.
   Compare calibrated dimensions before and after export. Try loading it into the
   other room and verify rejection. Repeat with browser storage disabled.
5. Throttle the network and cycle modes rapidly 20 times. The last request
   should own the viewport. Compare idle memory after garbage collection,
   draw calls and frame times at cycles 5, 10 and 20. Record renderer, browser
   version, GPU, screenshots and any WebGL warnings. A rising retained count
   warrants inspection of textures, ImageBitmaps and cloned geometry.
6. For the texture comparison, use the same camera via 3/4 View for each file
   in the original folder and corresponding outputs/validation_3rtspi6g folder.
   Open with `?glb=../outputs/room_02/room_realistic.glb` and
   `?glb=../outputs/validation_3rtspi6g/1_room_02/room_realistic.glb`.
   Keep edges and labels equal. Compare UV orientation, normal response,
   roughness and independent material edits. Record actual GPU use separately.

# Opening and calibration investigation - 24 December 2026

## Current status

Local continuation on checkpoint/colab-validation-20261223, base 84d4bcb.
Inherited P0 edits remain uncommitted. No model downloads, GPU allocation,
dependency changes, Git publication or cloud writes.

## Evidence and root causes

Direct inspection of recovered source frames shows a real room door in frames
000/001; frame 008's candidate covers wardrobe furniture; frames 013/014 cover
mirrored wardrobe furniture. The latter should not become room openings.

The original 3D storage rejection used only the median point's expanded X/Z box.
The new helper measures the fraction of opening points inside a rotated volume,
vertical extent, storage confidence and supporting-frame count. Strong conflicts
can reject; weak conflicts remain uncertain and still receive wall association.
Unresolved conflicts cannot automatically punch walls. The helper accepts yaw;
current reconstruction supplies provisional prop orientations before final fitting,
so final orientation feedback remains an open dependency.

Calibration diagnostics reveal the original bedroom selected scale 4.03572966,
matching frame_013:3's mirrored-wardrobe candidate. The observed room door views
suggest 3.67740723 and 3.75902314 under the assumed 2.05 m door-height prior.
None of these are physically measured scales. The diagnostic now records candidate
IDs/heights/scales, alternatives, selected source and final opening decisions.

## Implementation

Added src/opening_evidence.py and regression tests. Added optional calibration
anchor exclusions to reconstruct_scene/calibrate_metric_scale without changing
default scale selection. tools/investigate_calibration.py runs exactly two passes
per room: evidence replay, then a separate replay excluding storage-conflicted
anchors. It regenerates geometry, textures, gameplay and all three GLBs, avoiding
partial rescaling or uncontrolled iteration. This experiment is not automatically
adopted. Historical outputs and reports remain untouched.

Quality diagnostics now flag compatible cross-category duplicates using rotated
footprint IoU, vertical overlap and volume ratio, while respecting support links.
Desk_01/Counter_01 is suspected, not automatically merged. Diagnostic versions
2.0 and 2.1 distinguish findings from archived worker reports. Version 2.1 shares
a 0.02 m floor-containment distance allowance with manifest validation; outside
area measurements remain unbuffered square metres. Wall-gap numerical noise uses
1e-6 m of boundary length. No player-clearance margin was changed.

Added persistent test receipts through tools/test_suite.py and tools/dev.py.
Passed assertion text never overrides a failing process exit. Independent checks
continue after an ordinary failure; interruptions are recorded separately.

## Before and after

| Scene | Area m2 | Doors | Windows | Props | Quality warnings / critical |
| --- | ---: | ---: | ---: | ---: | --- |
| Bedroom evidence replay | 14.996559 | 0 | 0 | 9 | 10 / 0 |
| Bedroom calibration variant | 14.505960 | 1 | 0 | 8 | 7 / 0 |
| Kitchen evidence replay | 19.622520 | 1 | 1 | 17 | 15 / 0 |
| Kitchen calibration variant | 19.622520 | 1 | 1 | 17 | 15 / 0 |

The bedroom variant selected scale 4.7240 and changed the fitted boundary to a
rectangle. Its door is supported by observations 009/010; frame 010 visibly shows
that doorway. The original entrance in 000/001 remains absent. Lower warning
counts do not establish greater physical accuracy. The old saved bedroom remains
separate and is not ground truth. Furniture dimensions and support errors persist.

## Testing and visual review

Four isolated CPU replays completed, plus earlier exploratory exports. Version 2.1
reassessment found the same warning/critical counts above. Both evidence and
variant sets completed Chromium 151.0.7922.34 Studio checks with no captured errors;
the variant exercised the recovered bedroom door. Rendered realistic screenshots
were inspected for both rooms. These screenshots contain temporary Studio test
edits; table values use untouched experimental manifests. This is not Unity or
physical playability verification. Latest receipt-backed CPU results are recorded
in BENCHMARK_REPORT.md; previous interrupted-turn assertion logs are historical.

## Resources and artifacts

No new GPU/VRAM measurements. Local CPU timings are recorded in each run journal.
Matrix: outputs/calibration_experiments/matrix_br02dqva/regression_matrix.json.
Version 2.1 assessments are separate files beside that matrix. Browser evidence:
outputs/webgl_h675wypb and outputs/webgl_xjczl4h5. Offline recovered GPU artifacts
were reverified using the existing --review workflow, creating comparison_ccb7a941.json.

Reproduce the controlled comparison:

```powershell
python -m tools.investigate_calibration outputs/colab/863d53d9252b46b2b3dd7be1331c8990/recovery outputs/colab/863d53d9252b46b2b3dd7be1331c8990/results
python -m tools.dev test
.venv/Scripts/python.exe -m tools.test_suite --python-only
python -m tools.package_review --experiments outputs/calibration_experiments/matrix_br02dqva --screenshots outputs/webgl_xjczl4h5
```

## Remaining issues

No final corrected bedroom is promoted. Window loss, entry-wall placement, bed
mask/proportions, storage classifications, kitchen Cabinet_01 clearance, full
swept-door collision, real Unity tests and physical reference measurements remain
open. The 2D storage filter is unchanged. The scale experiment excludes uncertain
real door views as well as storage; it demonstrates sensitivity, not a robust final
anchor selector. Genuine door evidence needs independent structural validation.

## Synchronization

All work remains local. Existing captures, recovered GPU results, earlier review
packages and Git history are preserved. Public-safe source/report changes are
reviewed with tools.review_changes; private images and GLBs stay in ignored outputs.

## Exact next task

Trace raw point extents and camera rays for the real entrance in frames 000/001
against competing wall-boundary candidates. Compare a measured room/door reference
when available. Retain both calibration variants, add structural support scoring,
and require geometry plus visual evidence before selecting a production result.

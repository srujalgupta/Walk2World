# Reconstruction evidence and remaining uncertainty
## 24 December furniture evidence

[Per-observation provenance](docs/furniture_evidence_20261224.md) now identifies
source masks for dimension and classification review. It preserves geometry and
records inferred extents separately from priors. Review status stays unreviewed.


## 24 December controlled calibration investigation

The [new investigation](docs/opening_calibration_20261224.md) separates source
image interpretation, candidate scale evidence, archived warnings and current
assessments. An isolated bedroom variant recovers the door in frames 009/010,
but not the entrance in 000/001 or the window. It is experimental and does not
replace either archived bedroom. Cross-category duplicate diagnostics now flag
the desk/counter conflict; ambiguous objects are not automatically merged.

## 23 December 2026 — Fresh T4 findings

**The fresh bedroom fit is unsuitable as a replacement for the saved layout.**
All 16 frames now have model coverage. Selected source indices 10, 289,
430 and 590 differ from the older 0, 300, 440 and 601 at the same slots.
This and the detector coverage change prevent attributing the regression
to one model. Of 30 trace entries, six remained uncertain and 24 were
rejected. In frames 000 and 001 the 3D storage test discarded door evidence.
Frames 003–005 agreed on a cluster 0.827 m from Wall_02, beyond the 0.65 m
limit. The 009–010 cluster was close to Wall_06 but too narrow. The final
view lost doorway evidence to storage overlap and mirror filtering.
The remaining uncertain window failed the dimensions check.

The scale still derives from an assumed 2.05 m door height. This cue is
computed before final opening rejection. Updated quality checks flag this
combination explicitly. The unverified 3.295 × 5.561 m bounding box and
9 props include an appliance crossing the floor perimeter and a refrigerator
overlapping storage. Verify class assignments against the original capture.
An isolated CPU replay of those predictions with room_shape=box produced
21.141 m² and no openings, compared with 14.997 m² and no openings for auto.
Box fitting increased intersections from four to six. Retain the automatic
fit for diagnosis. Do not insert a guessed opening. Local replay evidence
is under outputs/colab/863d53d9252b46b2b3dd7be1331c8990/fit_ekfz6q0f.

Kitchen retained 5.045 × 5.400 m bounds and 17 props. There are seven box
intersections and five support warnings. See [playability](PLAYABILITY_REPORT.md)
for the remaining sweep conflict. Both rooms need physical reference lengths.

## Earlier cached review

23 December 2026. CPU replay of saved rooms and existing VGGT, DINO and SAM
outputs. No fresh model inference or independent survey.

The cached comparison in outputs/colab_baseline_riwljr4z flags the bedroom
Tv_01 (0.500 × 0.256 × 0.180 m) using kenney/laptop via the small-screen rule.
The catalog itself groups this laptop with TVs. Both tall Cabinet_01 assignments
use a wardrobe and the bedroom Chair_01 uses a sofa armchair. Confirm these
against source views before replacing them. The new benchmark records these
candidates without changing locked choices. Four orphan kitchen TripoSR meshes
for Counter_01, Counter_02, Refrigerator_01 and Sink_01 remain unassigned.
Matching a filename alone cannot verify pose or object identity.

## Bedroom entrance

**The video shows an entrance. The cache cannot establish its measured wall
position.** The recorded entrance is closed in frame_000 and open in frame_015.
A carved wooden door appears around 011–012, a frosted leaf and curtain around
010 and reflective storage around 014. It is unsafe to count every image of a
leaf as a different room opening. Frame evidence comes from test_videos/room_01.mp4.
All 16 cached JPEGs reproduced byte for byte at source indices
0, 43, 128, 139, 172, 225, 300, 332, 344, 408, 440, 515, 516, 601, 602 and 687.
VGGT processed all 16. Only the eight even views have cached detector and SAM
outputs. The final open view has no detection record.

**The decisive loss occurs at wall association.** In the automatic fit, the
outer X/Z bounds are [−0.993, −5.525] to [1.679, 0.800]. The rectilinear
occupancy and camera-ray fit selects a connected room with the north edge at
Z = −1.455. Early cameras lie outside that polygon. The two frame_000 masks
cluster around Z = +1.917, 3.372 m beyond the fitted edge. They represent
one independent observation. The frame_012 cluster misses by 1.801 m.
The association limit is 0.65 m. These observations survived projection.
Increasing detector sensitivity or weakening consensus cannot repair this fit.
The correct room boundary relative to the approach path remains uncertain.

**A separate resize defect explains how the saved layout could arise.** When
forcing a box, frame_012:0 could attach near the end of the east wall. In the
previous implementation a 2.889 × 3.441 m target trimmed it and placed a
0.750 m door centrally on the north wall at 1.069 m, matching the historical
offset. This reproduction cannot establish the exact historical settings.
The resize now records trimmed openings for review and preserves surviving IDs.
It never moves a cutout to a perpendicular wall. No door was inserted and the
original saved bedroom still contains both doors.

## Disposition of every cached bedroom candidate

IDs use the source frame stem and zero-based detection index. Open the
[overlay](outputs/verified_phase2_n79u2rt6/20261223_101714_ea5816e2/opening_debug_overlay.png),
[rows](outputs/verified_phase2_n79u2rt6/20261223_101714_ea5816e2/opening_candidates.json)
and [fit](outputs/verified_phase2_n79u2rt6/20261223_101714_ea5816e2/opening_diagnostics.json)
together. Green denotes acceptance, amber uncertainty and red rejection.
Unavailable measurements are null. Scores are detector outputs.

| Frame and indices | Last stage and evidence |
| --- | --- |
| 000:1, 000:4 | Wall association uncertain. Scores .334 and .297, 163,167 and 162,660 valid points. Both 3.372 m off north. |
| 000:5 | Label resolves to wall. |
| 002:7, 002:11 | Suppressed by storage overlap before projection. |
| 002:12 | Duplicate wall region in 2D. |
| 004:7 | 23,938 points, west distance .435 m. Projected width about .302 m and vertical span too short. |
| 008:0 | Label resolves to cabinet. |
| 010:0, 010:4 | East door and window accepted, scores .616 and .376, distances .024 and .369 m. Both serialized and exported. |
| 010:7, 010:10 | Nested windows removed in 2D. |
| 012:0 | Score .423, 144,844 points, 1.801 m off north. |
| 012:3 | Full-frame window suppressed. |
| 014:2, 014:3, 014:4 | Reflective area. Door pair .952 m and window .672 m off north. No cached mirror label to trigger reflection suppression. |

### How to interpret the trace

1. Historical pre-SAM boxes and exact model revisions are unavailable. The
   updated worker records prompt groups and post-threshold decisions before SAM.
   The architectural prompt uses box/text limits .28/.24. A mirror containing
   55% of the candidate suppresses it. The worker also records nested-window
   and per-class suppression. Discarded boxes have raw IDs and no mask index.
2. CPU normalization distinguishes doorways, storage and mirrors. It uses .25
   minimum detection score, rejects full-frame windows at .82 of image area,
   and checks nested windows, coincident walls, reflections and storage overlap.
   Cached mask indices stay tied to the original detection order.
3. Large enough opening masks receive one 3 × 3 erosion where at least 200
   pixels survive. The legacy bedroom uses crop projection, finite points and
   confidence ≥ .99. Local trimming at the 15th percentile requires enough
   support and confidence variation. For 000:1 the progression is 253,792 raw,
   250,849 eroded, 186,067 projected and 163,167 retained.
4. Floor RANSAC, leveling and Manhattan yaw precede scaling. The bedroom uses
   an assumed 2.05 m door cue with 3.658633 m per raw unit. The exact transform
   and floor offset are stored before any optional dimension adjustment.
5. Opening proposals require .28 score and 350 points. Image slivers, storage
   interiors and cabinet glass receive separate reasons. Like categories
   cluster within .70 m in X/Z. Wall selection allows .35 m past segment ends.
   Door checks include .85 m wall length, .45 m projected width, .55 m vertical
   span and bounds on top and bottom. Fitted dimensions use priors and clamps.
6. With at least 12 detection views a door below .40 needs two distinct views,
   .36 score and a top of at least 1.70 m. A single-view window then needs .60.
   The legacy bedroom has eight detector views so these extra tests did not run.
   Same-type merging retains observation IDs. Window/door conflicts now use
   actual overlap in both axes, consistent with manifest validation. A transom
   touching the lintel survives. Review narrow overlaps in the overlay.
7. Trace IDs link through resizing to final automatic openings. Manual additions
   are separately marked in scene_manifest.json. The quality step checks exported
   pivots, nodes, box specifications and sampled wall cutouts in each GLB.

## Room results

| Source | X/Z extents, m | Floor m² | Walls / doors / windows / props | Albedo references / listed surfaces | Warnings |
| --- | --- | --- | --- | --- | --- |
| Saved bedroom | 2.888 × 3.441 | 9.938 | 4 / 2 / 1 / 5 | 12 / 12 | 7 |
| Rebuilt bedroom | 2.672 × 4.070 | 10.875 | 4 / 1 / 1 / 5 | 11 / 11 | 3 |
| Saved kitchen | 5.045 × 5.400 | 19.623 | 6 / 1 / 1 / 17 | 25 / 25 | 30 |
| Rebuilt kitchen | 5.045 × 5.400 | 19.623 | 6 / 1 / 1 / 17 | 25 / 25 | 14 |

Zero critical findings across these four cases. All polygons were valid with
no measured boundary gaps at 2 cm tolerance or loose endpoints. Recorded floor
tilt corrections were 10.65° and 18.76° respectively. These are applied rotations.
Residual physical tilt and absolute dimension error are unknown. Kitchen scale
uses multiple cues. The kitchen trace has 2 accepted, 7 uncertain and 22 rejected
observations. The bedroom has 2, 7 and 8. Counts refer to observations.

All four warn on scale and clearance. Saved scenes add five and seventeen
asset reviews. Rebuilt scenes add an uncertain-opening warning. Both kitchens
have six box intersections and five unverified supports. See the affected IDs,
overlap volumes and actions in each scene_quality_report.json. Check actual
fixture meshes and mounting before moving any object. Surface counts cover
floor, walls, doors and props. Image references cannot establish how many pixels
were seen by the camera. No composite accuracy percentage is assigned.

## Reproduce and correct

Run from the repository root with the CPU dependencies. Each invocation creates
a new directory. Omit --reconstruct to export saved geometry.

```powershell
python -m src.pipeline_runner outputs/phase0 --reconstruct --playable
python -m src.pipeline_runner outputs/room_02 --reconstruct --playable
python -m scripts.verify_manifest_exports --strict-resources
```

1. Inspect the fitted perimeter, original frames, masks and overlay. Measure
   the room, wall direction, distance along the wall from start_xz to the first
   jamb, clear width, height, sill and hinge. Resolve perimeter errors first.
2. Create an edits file using the actual room_id, an add array, and for each
   entry wall_id, optional candidate_id and opening. The example is **synthetic**
   and applies only to the sample manifest after substituting its room_id.
   Use type archway for a passage without a leaf. Use mechanism sliding for
   a measured sliding door. Never copy sample dimensions into a captured room.

```json
{"room_id":"sample_only","add":[{"wall_id":"Wall_North","candidate_id":"example",
 "opening":{"id":"Reviewed_01","type":"door","offset_m":2.5,"width_m":0.8,
 "height_m":2.0,"sill_m":0,"hinge_side":"right","swing_direction":"inward"}}]}
```

3. Use `python -m src.pipeline_runner outputs/phase0 --reconstruct --opening-edits measured.json --playable`
   only with measurements for that fitted room. Inspect the new manifest,
   quality and clearance reports and all three GLBs. The add operation checks
   room, bounds, overlap and unique IDs. Candidate IDs are review references.
   Recalibrate or resurvey if wall assignment is still ambiguous.

See [playability](PLAYABILITY_REPORT.md), [benchmarks](BENCHMARK_REPORT.md)
and [fresh inference procedure](GPU_VALIDATION_GUIDE.md).

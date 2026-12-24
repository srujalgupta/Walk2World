# Furniture observation evidence - 24 December 2026

The reconstruction now preserves source-cluster evidence on every generated prop
under the optional `reconstruction_evidence` manifest field. Legacy manifests
remain valid. This records observation IDs, frame filenames and indices, raw and
normalized categories, detector scores, point counts and robust point bounds.
Merged category alternatives and supporting frames survive both transitive
clustering and the existing cross-category absorption path.

Observed point extents, provisional dimensions and final exported dimensions are
separate. Evidence coordinates are the aligned metric reconstruction before final
fitting and room resizing. They remain source evidence when Studio transforms the
object; they are not silently rewritten as independent physical measurements.
A decomposed counter retains its parent cluster observations and its own part bounds.
Scores are detector scores, not calibrated correctness probabilities.

Quality diagnostic version 2.2 exposes these records alongside current geometry,
selected asset and support relationships. Missing evidence in legacy manifests is
null rather than fabricated. Review status starts unreviewed. This batch does not
merge additional objects, change classification thresholds or alter room geometry.

## Verified cached evidence

Two isolated CPU reconstructions use exactly the existing experimental calibration
exclusions. The comparison in outputs/object_evidence_c65etcyi/comparison.json
asserts equal floor, walls, scale, prop categories, centers, sizes, elevations and
yaws against the previous experimental manifests. Both run journals are complete.
Bedroom: 8 props, 33 observation records, 7 warnings and zero critical findings.
Kitchen: 17 props, 94 records, 15 warnings and zero critical findings. Counts include
shared cluster observations for decomposed counter parts, not independent samples.
Both rooms retain their prior door/window counts and floor area.

The bedroom Wardrobe_02 cluster contains only frames 000 and 001, previously
visually verified as the entrance. Its inferred point depth is 0.07157 m while the
final depth prior is 0.46 m. This exposes the source of the competing storage
representation; it does not independently establish the correct entrance wall.
The bed has seven supporting frames and a point depth of 0.65698 m in this
experimental scale, versus final depth 0.657 m. Its short geometry is already in
the reconstructed points, so library substitution alone cannot repair it.
Desk and counter both use frames 002/009/010; their separate detection IDs remain
available for mask-overlap and appearance inspection before any duplicate merge.
Kitchen Cabinet_01 has frames 010/011/013 and cabinet/wardrobe alternatives, giving
a concrete source set for the pending door-clearance review.

## Validation and synchronization

Focused source-cluster and geometry tests: 22 passed, exit 0, 19.90 s before the
interruption. Both cached export comparisons completed without changing geometry.
Full suite results and process receipts are recorded in BENCHMARK_REPORT.md.
No new GPU inference, dependency installation, Unity execution, browser claim or
review-package generation. Existing source-frame inspection is historical evidence.

The previous checkpoint 6ae743f is published and GitHub CI run 51584032533 passed.
The new evidence change is published only after regression receipts and privacy
review. Generated manifests, source images and inference caches remain local.

## Next work

Use paired masks and per-observation extents to determine whether the entrance
storage classification describes the same physical surface as the doorway. Test
structural wall alternatives without treating furniture depth priors as observed
wall support. Inspect the bed's seven frames for perspective compression and mask
coverage. Keep the current experimental room and recovered door unchanged until a
candidate is validated against source geometry, source images and measured references.

## Follow-up leads from the preserved observations

Bed frame_004:0 has a robust observed depth of 1.7451 m (7,263 retained points),
while frame_008:1 has 0.2334 m (19,650 points) and frame_009:5 has 0.1837 m
(12,904 points). Pooling observations before percentile bounds weights these
dense partial views more heavily. Equal-view weighting is a concrete hypothesis
to test; these numbers do not yet prove that 1.7451 m is the correct bed depth.

Desk/counter pairs have nearly matching point counts and extents in all three
shared frames. Compare their masks before deciding whether the categories refer
to the same object. For the missing window, frame_010:15 reaches 3D projection
but has only about 0.099 m inferred span in the calibration variant and fails
the window-dimension guard; other window candidates are full-frame or mirror
rejections. A full visible window aperture has not been established.

A separate deterministic sampling-sensitivity probe used 2,000 points per view
from the same seven retained bed observations. Estimated depth changed from
0.656976 m to 1.192136 m (width 1.297156 to 1.337638 m). No production geometry
was changed or accuracy claimed. Local evidence: outputs/bed_sampling_wvtnz3ii/
comparison.json. This supports testing frame-balanced bounds before adoption.

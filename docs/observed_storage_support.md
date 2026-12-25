# Observed storage bounds and opening conflicts

The reconstruction now reports both provisional-volume containment and observed
point-bound containment for storage conflicts. The source evidence remains in
aligned metric coordinates before final fitting and room resizing. The helper's
`use_observed_bounds=True` flag is enabled only at those reconstruction call sites;
callers with final scene geometry must leave it disabled.

A padded volume can contain a candidate even when the observed surface does not.
When compatible source bounds are present, automatic storage rejection requires
at least 80% containment in both volumes, the existing confidence margin and at
least two supporting frames. Partial observed support or malformed/incompatible
source bounds yields review. Missing evidence retains the legacy policy. No
conflict is automatically converted into a wall opening; all wall, dimension and
consensus checks continue. Bounds are robust point envelopes, not physical proof
of a cabinet, its depth, or independent evidence of an object category.

The additive conflict fields are `decision_basis`, `observed_bounds_status`,
`observed_contained_fraction`, `observed_bounds_m`, and `observed_extent_m`.
They are included in opening_candidates.json and quality opening evidence.
The scene_manifest.json architecture contract and its optional furniture evidence
are unchanged. Archived outputs are not rewritten.

## Bedroom evidence

A cached CPU replay in `outputs/observed_storage_5m0bnzig` preserves the previous
bedroom floor, walls, scale, opening count and furniture geometry exactly. The
entrance candidates frame_000:0 and frame_001:0 still lie 2.408062 m from the
selected wall. Wardrobe_02 has an observed depth of 0.071575 m. Candidate 000:0
has 82.392% provisional containment versus 71.382% observed containment with the
same 4 cm margin. Candidate 001:0 has 82.733% versus 82.722%. Both remain uncertain:
its storage confidence is 0.418 and the structural wall distance remains too large.
These percentages measure point containment, not reconstruction accuracy.

Focused synthetic tests: 28 passed in 16.82 s, exit 0, including density-prior,
malformed-bound, coordinate-space, legacy behavior and reconstruction regressions.
Final full-suite and kitchen results will be recorded in BENCHMARK_REPORT.md.
No new inference, GPU, browser, Unity or physical measurement is claimed.

## Next investigation

Compare original entrance points and camera trajectory with the floor evidence
used to select the perimeter. Keep storage semantics separate from candidate wall
support. Do not extend walls or cut an entrance solely to fit a door detection.
Retain the accepted secondary bedroom door and the kitchen door/window during
any controlled structural experiment.

Both cached replays finished with exact structural, furniture and opening-decision
identity. Bedroom retained 7 warnings and kitchen 15, both zero critical. Current
system tests passed 216/2 skipped and isolated CPU 215/3; Node 9 passed, exit 0.
The Gradio construction test is skipped because Gradio is absent; no live tester
UI verification is claimed. All 231 original artifact hashes still match.

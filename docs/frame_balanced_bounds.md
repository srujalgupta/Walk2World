Ã¯Â»Â¿# Frame-balanced furniture bounds experiment

This opt-in experiment tests whether unequal mask point density biases furniture
bounds. The production default remains `pooled`.

`src.observation_bounds.equal_frame_bounds` assigns equal probability mass to each
source frame, then computes exact weighted empirical percentiles along X/Y/Z.
Within a frame, points share its mass. Multiple detections from one frame are
combined before weighting, so they cannot count as independent views. Nonfinite,
empty or malformed point arrays are rejected. This changes the estimator, not
scale calibration, detection confidence or source points.

Call `run_project` with `reconstruction_config={"prop_bounds_policy":"equal_frame"}`
to generate a separate experiment. Continue to use a fresh runs directory and
matching inference artifacts. The existing optional calibration exclusions can be
supplied independently; do not conflate the two variables.

The reconstruction keeps clustering and semantic filters unchanged. Decomposed
multi-part counters retain pooled bounds, because part-specific visibility weights
have not been established. Counter height bounds remain pooled even for a single
part. Each prop's evidence identifies the actual horizontal/general bounds policy
and height policy. Minimum-dimension priors and final wall attachment still apply.

Synthetic validation compares a full view with a densely repeated partial view:
adding pixels to the partial view must not increase that frame's weight. Invalid
observations fail with clear errors. The preceding sampling probe found a bedroom
bed depth change from 0.657 to 1.192 m, but that was an approximate sampling probe;
full exact-weighted replay results are recorded in BENCHMARK_REPORT.md.

This is an experiment, not a claim of physical accuracy. Segmentation contamination,
incorrect camera geometry and missing coverage can remain after density balancing.
No default change is justified without source-view and geometry validation. Preserve
the previously recovered door and archived scenes when comparing results.

The first broad trial changed furniture bounds before structural fitting and
expanded the bedroom from 14.50596 to 23.453556 m2. That result is rejected and
preserved under outputs/balanced_bounds_ypij8ms9. Furniture priors influence
structural polygon selection. The revised experiment always builds walls and
openings from the existing pooled props, then applies equal-frame bounds before
final furniture fitting. Structural identity must be verified explicitly.

Validation chronology: the full default regression suites passed 202 system tests
and 201 isolated CPU tests with one/two skips and process exit 0. A later focused
20-test run (32.89 s, exit 0) covered the structural-isolation correction, including
exact synthetic floor/wall/scale equality and retained openings. No full-suite
claim is made for the corrected optional branch before that focused check.

Corrected cached replays completed in `outputs/balanced_isolated_ocerzs1e` with
exact structural equality for both rooms. Bedroom estimated bed WHD changes from
[1.297,0.645,0.657] to [1.337,0.700,1.189] m. Warnings decrease 7 to 6 but TV
support remains physically unverified. Kitchen warnings increase 15 to 16 due to
Appliance_02/Counter_03 overlap (0.001252594 m3). Both have zero critical findings.
All opening and prop counts are unchanged. Keep this estimator experimental.
The bedroom floorplan was inspected, not a new browser or Unity session. The
original entrance/window and desk/counter classification still require work.

Six additional strict GLB comparisons on the corrected experimental rooms passed, exit 0; source manifests/resources unchanged. Report: outputs/validation_6z_uqdcc/report.json.

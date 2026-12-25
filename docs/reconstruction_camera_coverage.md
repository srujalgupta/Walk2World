# Reconstruction camera/perimeter consistency

Quality report version 2.3 adds `structure.camera_floor_coverage`. It compares
`camera_centers_m` with `fitted_polygon` from the same opening_diagnostics.json.
Both are aligned metric coordinates before final room resizing. The current
manifest floor is deliberately not used for this comparison; edited or resized
rooms can legitimately use different coordinates and dimensions.

The report records each source frame index, X/Z location, outside flag and distance
to the floor. Outside classification uses the shared 2 cm containment allowance;
distance is measured to the unbuffered floor. It also sums the length and outside
portion of every segment between consecutive camera poses. Retraced segments
count each time, and repeated identical poses contribute no length. A single pose
has no inferred path and a null outside fraction. Concave floors can exclude an
interpolated segment even when its endpoints are inside.

These are reconstructed camera positions and linear interpolation between sampled
poses, not measured camera travel. Pose drift, capture outside the target room,
and perimeter clipping are different possible explanations. A nonzero disagreement
adds the nonfatal `camera_floor_disagreement` warning; it never changes geometry,
expands walls, rejects the capture or creates an opening. Missing diagnostics
leave coverage null. Present but incomplete, malformed or invalid geometry is
reported as unavailable, with a separate warning, rather than zero disagreement.

## Cached-room verification, 25 December 2026

Read-only reassessment of `outputs/observed_storage_5m0bnzig` writes separate reports
to `outputs/camera_coverage_055l5264`. No archived report or scene is overwritten.
Bedroom source floor area: 14.50596 m2. Camera indices 0,1,2,3,15 lie outside;
unbuffered distances are approximately 0.204,0.770,0.536,0.394,1.633 m. Total
interpolated path is 12.577250 m, of which 3.149737 m lies outside the 2 cm allowance.
The bedroom report gains one warning (7 to 8), not a new geometry regression.
Kitchen source floor area: 19.62252 m2; all cameras are inside and its 4.238995 m
interpolated path has zero outside length. It retains 15 warnings. Both zero critical.

The bedroom's broad outer-bound rectangle is 28.809108 m2, but this does not prove
that rectangle is the room. The current occupancy/rectilinear selection retains
14.50596 m2. Review rejected occupancy cells and camera-pose consistency next;
do not adopt the larger rectangle solely to include the missing entrance.

Focused tests passed 14 cases in 2.95 s, exit 0: tolerance, retracing, concave
crossings, repeated poses, invalid data and source/final-coordinate isolation.
Full suite receipts are recorded in BENCHMARK_REPORT.md. No new GPU, Unity or
browser verification is implied by this read-only quality assessment.

## Occupancy cell probe

A read-only cached CPU profile isolated the early-camera cell: occupancy
0.3482142857 versus acceptance threshold 0.35, containing camera indices 0-3.
The retained room cell is 0.8074534161; the fine occupancy has one connected
component. Camera 15 lies outside the initial bounds. Probe:
outputs/perimeter_probe_r_h8indc/cells.json, exit 0, structural geometry unchanged.
An initial probe exited 1 because it compared the entire raw reconstruction with
an enriched playable manifest (extra id/structural/room/door metadata). The corrected
comparison checks actual floor, wall and opening geometry and scale; it passed.
Next: controlled occupancy-threshold sensitivity tests, separating early-camera
cell clipping from camera-15 pose/outside-capture uncertainty. Do not promote a
larger floor or infer an entrance from this threshold observation alone.

# Current Reconstruction Limitations Report

Honest summary of known limitations as of 2026-12-25 (`checkpoint/colab-validation-20261223`):

1. **Monocular metric scale uncertainty (`Mode A`)**: Raw monocular/prior cues
   exhibit a `28.2%` (`room_01`) to `34.6%` (`room_02`) spread across cue types.
   Changing fusion estimators (`weighted_median`, `huber_m_estimator`,
   `confidence_weighted_mean`, `multi_hypothesis_mode`) shifts scale by only
   `0.8–3.5%`. Until metric depth foundation models, EXIF/camera intrinsics, or
   LiDAR/VIO cues are integrated, Mode A scale intervals remain **uncalibrated
   heuristic estimates** and are explicitly labeled as such.
2. **Real-world unseen generalization not yet measured**: Current real evidence
   covers only two captured videos (`room_01` development bedroom, `room_02`
   regression kitchen), with **no private tape-measurement JSON stored locally**
   and **no authorized public dataset downloads** (ARKitScenes/ScanNet/
   Structured3D). Synthetic benchmarks validate math, metrics, and edge cases —
   not real-world video accuracy.
3. **Occluded/curtained openings**: Heavily curtained windows (e.g., `room_01`
   `Wall_08`) remain read-only `manual_review_only` hints rather than automatic
   wall cutouts to avoid punching spurious holes in solid walls.
4. **Mirror reflections & adjacent-room cells**: Conservative mirror-adjacent
   diagnostics (`room_01` cell `(1,1)`) flag uncertainty without auto-deleting
   potentially valid floor geometry.
5. **Cross-category multi-label duplicates & low-res capture**: At `478 × 850`
   input resolution, overlapping detections (e.g., `Desk_01`/`Counter_01`) and
   surface-seated objects (e.g., laptop labeled `tv`) require review or Studio
   merge/reclassify overrides.
6. **Unity 6 Editor runtime unverified**: Unity C# scripts/package metadata
   pass static CPU checks, but Unity Editor is not installed on this workstation.

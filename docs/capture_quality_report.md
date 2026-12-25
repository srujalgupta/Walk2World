# Capture Quality Assistant & Adaptive Selection V2 (Phases 3 & 4)

## CPU-Only Pre-Flight Capture Assistant (`src/capture_assistant.py`)

Runs lightweight OpenCV analysis **before** GPU reconstruction and returns:
- **Readiness states** (never arbitrarily blocking usable captures):
  - `ready_for_reconstruction`
  - `usable_with_warnings`
  - `additional_capture_recommended`
  - `insufficient_evidence` (`< 3` readable frames)
- **Measured CPU signals**: resolution, FPS, duration, median sharpness,
  motion-blur fraction, mean brightness, under/overexposed pixel fractions,
  lighting variance across walkthrough, ORB feature count, consecutive overlap,
  repeated/static frames, fast camera motion, and planar/low-parallax ratio.
- **Explicit `unverified` semantic markers**: floor visibility, ceiling
  visibility, reflective surfaces, and moving objects remain marked
  `"unverified"` until semantic masks exist — never guessed.
- **Timeline & actionable recommendations**: per-sample frame index, timestamp,
  metrics, issue flags, and prioritized user guidance.
- Architecture supports both uploaded video files and future frame-streaming
  live capture guidance.

## Adaptive Keyframe Selection V2 (`best_sequence_v2` in `src/capture_motion.py`)

Multi-objective dynamic-programming selector balancing:
- Sharpness & spatial richness (preserving at least `72%` of each bin's peak sharpness)
- Exposure comfort zone (`65–200` luma)
- Feature overlap continuity (`target_overlap=0.14`)
- Translational baseline novelty & non-planar parallax bonus
- Duplicate/repeat frame rejection (`absdiff < 3.5`)

**Status**: Implemented and unit-tested (`tests/test_capture_assistant.py`); kept
**opt-in** until real-video end-to-end reconstruction quality comparisons are
collected alongside fixed and v1 adaptive sampling.

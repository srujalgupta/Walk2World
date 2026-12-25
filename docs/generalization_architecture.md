# Walk2World Generalization Architecture

## Core Architectural Principle

> **Walk2World must generalize to unseen environments. User-specific physical
> measurements are optional calibration inputs and independent evaluation
> references. They must never become hardcoded reconstruction assumptions.**

Every room, house, bedroom, kitchen, office, apartment, shop, or indoor space
has different dimensions, layouts, furniture, openings, camera devices, and
physical relationships. User-provided tape measurements belong strictly to a
private evaluation dataset (gitignored) or an explicit optional calibration
workflow.

---

## Strict Three-Mode Separation

| Mode | Identifier | Inputs | Purpose | Reported As |
| --- | --- | --- | --- | --- |
| **Mode A — Automatic** | `mode_a_automatic` | Walkthrough video only | Primary end-user experience; estimates poses, geometry, openings, furniture, scale, collisions, and navigation with zero manual measurements | Automatic AI accuracy (with uncertainty ranges & limitations) |
| **Mode B — Assisted** | `mode_b_assisted` | Video + **1** optional physical measurement (e.g., door height, bed width, room length, 2-point distance) | Improves global metric scale when absolute scale cannot be reliably established from video alone | Assisted calibration accuracy (never merged into Mode A) |
| **Mode C — Precision** | `mode_c_precision` | Video + **2+** optional physical measurements (and optional architectural/editing overrides) | Advanced multi-reference calibration, residual/conflict checking, architectural correction, and precise Studio editing | Precision calibrated accuracy (never merged into Mode A) |

Enforcement rules:
- `src/reconstruction_modes.py` classifies manifests deterministically and stores
  mode metadata additively under `reconstruction_meta.mode_info` (preserving
  `scene_manifest.json` V1 compatibility).
- `src/evaluation/metrics.py` (`aggregate_reports`) **refuses** to blend Mode B
  or Mode C outputs into Mode A automatic metrics.
- Dataset split provenance (`development`, `regression`, `held_out_unseen`,
  `synthetic`) is tracked per evaluation report so repeatedly tuned rooms are
  never misreported as unseen generalization samples.

---

## Zero-Overfitting Policy

Never hardcode inside reconstruction logic:
- Specific room dimensions (length, width, area, ceiling height).
- Specific furniture dimensions or positions.
- Specific door or window dimensions or expected counts.
- User room identifiers (`room_01`, bedroom labels, etc.).
- Specific video frame numbers or camera indices.
- Arbitrary thresholds tuned solely to improve one development video.

Existing legacy defaults remain opt-out/backward-compatible for deterministic
regression tests, while new policies (`boundary_policy="evidence_aware"`,
`entrance_policy="evidence_aware"`, `scale_policy="statistical_fusion"`) are
generally motivated, statistically grounded, and evaluated across multiple
environments.

---

## Statistical Multi-Cue Scale Estimation

Common architectural and furniture sizes vary substantially across buildings,
regions, and eras. Mode A treats them as **uncertain statistical prior
distributions** (`PRIOR_DISTRIBUTIONS` in `src/calibration.py`), not fixed
universal constants:

- Correlated multi-view observations of the same physical cue are deduplicated
  before fusion so seeing one door in 10 frames never outvotes independent cues.
- Each cue contributes a scale estimate plus prior relative standard deviation
  (`prior_rel_std`), fused via inverse-variance × confidence weighted median.
- MAD-based outlier rejection flags anomalous cues when ≥ 3 independent cues
  exist.
- Contradictory scale evidence triggers `conflict_detected=True` and reports a
  wider 90% uncertainty interval (`scale_ci90_low`, `scale_ci90_high`).
- Single-cue or conflicting estimates report explicit `confidence_level`
  (`high` / `medium` / `low` / `unverified`) and human-readable `limitations`.
- Future sensor signals (metric depth maps, camera intrinsics/EXIF, ARKit/iOS
  LiDAR depth, visual-inertial odometry) integrate as higher-confidence cues
  with tighter `prior_rel_std` through the exact same `ScaleCue` interface.

---

## Realistic Engineering Targets (Aspirational)

| Metric | Mode A Target (Automatic) | Mode B/C Direction |
| --- | --- | --- |
| Room length / width AbsRel error | `< 10%` | Tighter with 1+ verified reference |
| Ceiling height AbsRel error | `< 10%` | Tighter with vertical reference |
| Furniture dimension AbsRel error | `< 15%` | Tighter with global scale calibration |
| Opening detection precision | `> 90%` | Higher with manual review workflow |
| Opening detection recall | `> 90%` | Higher with manual cutout workflow |
| Critical invalid geometry | `0` | `0` |
| Export stability across modes | `100%` | `100%` |

These are engineering objectives, not guaranteed claims. Actual measured
performance is recorded honestly in `BENCHMARK_REPORT.md` without excluding
failed examples.

---

## Generalization Scope (Layout & Capture Diversity)

Algorithms, fixtures, and evaluation adapters are designed for:
- Small and large rooms; rectangular, L-shaped, U-shaped, irregular, and
  open-plan spaces.
- Varied ceiling heights (low residential to high commercial/loft spaces).
- Zero, single, or multiple doors and windows; hinged and sliding mechanisms.
- Furniture against walls, mid-room islands, empty rooms, cluttered rooms,
  unusual furniture proportions.
- Mirrors/reflective surfaces, curtains/occluded openings.
- Varied lighting conditions, camera devices, aspect ratios, and resolutions.

No object is ever assumed to exist because it appeared in a development room.

---

## Privacy & Ground-Truth Hygiene

- Place private room measurements and evaluation specs under gitignored paths
  (`private_eval/`, `ground_truth_private/`, `*.private.json`, `*.gt.json`).
- Keep original videos under `test_videos/` (gitignored) and generated outputs
  under `outputs/` (gitignored).
- Run `python -m tools.review_changes` before staging every commit.

# Walk2World Evaluation Methodology (Fixed-Denominator Standard)

Date: `2026-12-26` (Engine V2.6.2)

## Why the Earlier Evaluator Shifted Denominators

`src/reprojection.py::evaluate_reprojection_consistency` filtered raw detections to categories present inside each reconstructed manifest. When semantic refinement changed `tv → laptop` / `tv → mirror` or rejected `stove`, the eligible count shifted (`112 → 103 → 98` on `friend_bedroom_01`), making raw mean IoU and coverage non-comparable across engine versions.

## Fixed-Denominator Standard (`src/evaluation/fixed_reprojection.py`)

1. Build **one frozen eligible observation set** per room purely from raw `detections.json` (`min_score = 0.28`, excluding structural labels, invalid/zero-area/inverted boxes) using a constant canonical vocabulary (`FIXED_EVALUABLE_MAP`).
2. Score every engine version (`Legacy`, `V2.5`, `V2.6`, `V2.6.1`, `V2.6.2`) using **strict global 1-to-1 assignment** sorted deterministically by `(exact_cat_match, iou, -center_err, obs_id, entity_id)`.
3. Always report together:
   - `fixed_eligible_count` (constant per room: `room_01=102`, `room_02=172`, `friend_bedroom_01=143`)
   - `matched_count` / `coverage_ratio` (explicitly labeled **detection coverage**, NOT true ground-truth recall!)
   - `matched_mean_iou` (matched pairs only)
   - `zero_filled_mean_iou` (unmatched eligible observations scored `0.0`)
   - `compare_fixed_reports(...)` **common-observation mean IoU** (identical `obs_id` set).
4. Always keep Mode A (automatic) strictly separated from Mode B (single measurement) and Mode C (multiple references / manual edits). Never report internal reprojection IoU as tape-measured physical accuracy.

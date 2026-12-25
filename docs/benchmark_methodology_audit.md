# Benchmark Methodology Audit (Phase 2)

## Scope

This audit examines the initial 28-room synthetic benchmark generated at commit
`430b29e` (`outputs/generalization_baseline_20261225/synthetic_benchmark.json`).

## Findings — What the v1 Synthetic Benchmark Actually Demonstrates

| Question | Finding | Implication |
| --- | --- | --- |
| Do predictions originate from perturbed ground truth? | **Yes.** `_perturb_to_mode_a()` applied a single uniform random scale factor `s ~ N(1.0, 0.10)` plus small zero-mean prop jitter (`±6 cm` center, `±6%` size). | Does **not** simulate anisotropic depth distortion, wrong wall angles, missing walls, adjacent-room leakage, mirrors, or real detector failures. |
| Are simulated errors primarily uniform scale? | **Yes.** Floor polygon, walls, openings, and ceiling shared one identical scalar `s`. | Uniform scale errors dominate room/area/boundary error; real VGGT/DINO/SAM errors are strongly non-uniform. |
| Do measurement references leak into Mode A? | **No.** Mode A (`pred_a`) never saw `assisted_ref` or `precision_refs`. | Mode A isolation itself is clean. |
| Are Mode B/C `0.00%` errors mathematically guaranteed by construction? | **Yes.** Because `pred_a` was `s * GT` with **zero** noise on the measured `room_length` / `ceiling_height`, dividing by `s` recovers `GT` exactly (`0.00%` room/ceiling/area error, `1.000` boundary IoU, `100%` opening P/R). | Proves algebraic correctness of uniform calibration scaling — **NOT** real-world reconstruction or calibration accuracy! |
| Is opening matching overly dependent on scale? | **Yes.** Matching used a fixed `0.65 m` center-distance threshold in world coordinates. In v1, Mode A's `79.46%` opening P/R came from uniform scale shifting opening midpoints past `0.65 m` — not from missing/spurious detections. | Must distinguish genuine detection/occlusion errors from pure global-scale drift. |
| Do evaluation metrics remain valid with missing/extra objects? | **Partially.** `_prf1` counts TP/FP/FN properly, but greedy distance matching ignores category compatibility during assignment, and `mean_dim_abs_rel` averages only over matched objects (so missing half the objects does not penalize dimension error). | Always report detection P/R/F1 alongside matched dimension error, and use optimal/category-aware tie-breaking plus failure rates. |
| Were realistic measurement noise and non-uniform errors included? | **No.** Real tape measurements have endpoint/human error (`±1–2%`), and real rooms suffer partial coverage, missing doors/windows, wrong classifications, duplicates, and wall-angle skew. | Replaced by the independent-error realistic synthetic suite in `src/evaluation/realistic_synthetic.py`. |

## Key Rule Going Forward

> Never cite v1 synthetic Mode B/C `0%` errors or synthetic Mode A scores as
> end-to-end real-world video reconstruction accuracy.

Every benchmark report must explicitly declare its `evaluation_kind`:
- `synthetic_geometry` — perturbed/corrupted synthetic layouts (algorithm & metric validation)
- `cached_prediction` — CPU replay of saved GPU inference outputs (`room_01`, `room_02`)
- `rendered_synthetic_video` — full video pipeline on rendered synthetic scenes
- `real_end_to_end_video` — full video pipeline on real unseen walkthrough captures

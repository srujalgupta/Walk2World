# Production-Path Generalization Report (Engine V2.1)

> **Evaluation provenance**: `synthetic_geometry` — executes the REAL `reconstruct_scene(...)` pipeline end-to-end on synthesized `vggt_out.npz`, `masks.npz`, and `detections.json`. This validates computational geometry and reconstruction logic, **NOT** real-world video inference accuracy.

## 1. Expanded 24-Scenario Suite (`src/evaluation/production_path_suite.py`)

Preserves all 4 original scenarios in `src/evaluation/production_path_bench.py` untouched while adding 24 diverse reproducible scenarios across three independent splits:

- **`development` (8)**: rectangular, rotated 30° rectangle, L-shaped, U-shaped, narrow corridor, recessed entrance portal, multiple doors on one wall, windowless room.
- **`validation` (8)**: connecting hallway, open doorway, closed door, large window, open-plan room, non-perpendicular walls, partial camera coverage, false-positive door.
- **`held_out_synthetic` (8)**: missing floor patch, mirror/reflection FP door, occluded wall, camera trajectory outlier, partial ceiling visibility, sloped ceiling, rotated + corner furniture, one-side-only furniture.

## 2. Verified 24-Scenario Split Results (`outputs/engine_v2_1_ablation_20261225/suite_24_results.json`)

| Split (n=8 each) | Variant | Room dim AbsRel | Ceiling AbsRel | Area AbsRel | Boundary IoU | Obj dim AbsRel | Opening P / R | Critical errors |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| `development` | `baseline_legacy` | 7.27% | 2.77% | 6.59% | 0.8111 | 3.98% | 0.875 / 0.875 | 0 |
| `development` | `ea_stat_scale` | 6.78% | **2.29%** | 6.62% | 0.8104 | 4.19% | 0.875 / 0.875 | 0 |
| `development` | `v2_doorway_aware` | 6.86% | 2.49% | 9.01% | **0.8166** | 2.40% | 0.875 / 0.875 | 0 |
| `development` | **`v2_1_portal_vis`** | 6.86% | 2.49% | 9.01% | **0.8166** | **2.37%** | 0.875 / 0.875 | **0** |
| `validation` | `baseline_legacy` | 4.93% | 4.08% | 6.72% | 0.8723 | 6.29% | 0.875 / 0.875 | 0 |
| `validation` | `ea_stat_scale` | 2.88% | **2.06%** | **2.43%** | 0.9047 | 3.26% | **1.000 / 1.000** | 0 |
| `validation` | `v2_doorway_aware` | **2.61%** | 2.57% | 3.23% | **0.9197** | 2.18% | **1.000 / 1.000** | 0 |
| `validation` | **`v2_1_portal_vis`** | **2.61%** | 2.57% | 3.23% | **0.9197** | **2.11%** | **1.000 / 1.000** | **0** |
| `held_out_synthetic` | `baseline_legacy` | 4.37% | 4.70% | 7.77% | 0.8574 | 3.96% | 0.938 / 1.000 | 0 |
| `held_out_synthetic` | `ea_stat_scale` | 4.37% | 4.70% | 7.77% | 0.8574 | 3.96% | 0.938 / 1.000 | 0 |
| `held_out_synthetic` | `v2_doorway_aware` | **3.07%** | 4.70% | **5.12%** | **0.8905** | 2.10% | 0.938 / 1.000 | 0 |
| `held_out_synthetic` | **`v2_1_portal_vis`** | **3.07%** | 4.70% | **5.12%** | **0.8905** | **1.94%** | 0.938 / 1.000 | **0** |

## 3. Key Takeaways

- Zero critical invalid geometry errors across all **96** real-pipeline executions (`24 × 4`).
- `v2_1_portal_vis` outperforms legacy **and** V2 on furniture dimension accuracy across all three independent splits (`2.37%`, `2.11%`, `1.94%`).
- `held_out_synthetic` room dimension error drops **`4.37% → 3.07%`**, area error drops **`7.77% → 5.12%`**, and Boundary IoU rises **`0.8574 → 0.8905`**.
- `validation` achieves **`1.000` precision and `1.000` recall** on doors and windows.
- Remaining known limitation: synthetic geometry scenarios do not yet simulate real neural segmentation errors, reflective glare in RGB, or continuous multi-room video drift.

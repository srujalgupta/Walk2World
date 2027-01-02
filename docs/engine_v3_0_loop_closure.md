# Walk2World Engine V3.0 Alpha — Global Pose Graph & Loop Closure

**Module**: `src/pose_graph.py`  
**Solver**: `scipy.optimize.least_squares` with robust `soft_l1` loss over `[tx, ty, tz, rx, ry, rz, log_s]` per free node.

## 1. Graph Formulation

- **Nodes**: Reconstruction windows storing `Sim(3)` transforms `T_i` mapping local coordinates → global frame (`p_global = s_i * (R_i @ p_local) + t_i`).
- **Anchor**: First node (or designated anchor) stays fixed to eliminate gauge ambiguity.
- **Edges**: Sequential, shared-frame, revisit-loop, scale, and structural relative constraints `T_ab = T_b^{-1} ∘ T_a`.
- **Disconnected components**: Explicitly tracked via Union-Find. `global_alignment_complete` is `False` whenever any node remains outside the anchored component.

## 2. Independent Loop-Closure Verification

`verify_loop_closure_proposal()` checks before admitting any loop edge:
1. Valid nodes (no self-loops), proper rotation (`det(R) ≈ 1`), finite in-bounds scale.
2. Minimum inlier count, inlier ratio, and alignment RMSE.
3. Perceptual aliasing margin (`appearance_similarity - second_best_similarity >= 0.08`) to reject visually similar bedrooms/corridors.
4. Compatible layout geometry (`layout_similarity >= 0.55` when supplied).
5. Geometric consistency against the current odometry estimate (max translation, rotation, and scale jumps).

## 3. Verified Circular Walkthrough Improvement

On the 4-window circular walkthrough fixture (`outputs/engine_v3_0_alpha_20270102/loop_closure_before_after.json`):

| Metric | Before Loop Closure | After Optimization | Change |
| --- | ---: | ---: | ---: |
| Translation RMSE | `0.158125 m` | **`0.006022 m`** | **`−96.2%`** |
| Rotation RMSE | `3.750000°` | **`2.093022°`** | **`−44.2%`** |
| Solver status | — | `converged` | — |

Visual plot: `verified_screenshots/08_loop_closure_before_after.png`.

# Blind Validation Protocol — Reserved Held-Out Environment (Engine V2.7 Candidate)

> **Status**: Preparation only. Reserved recordings (`friend_bedroom_02.mp4`, `friend_full_house_01.mp4`) have **NOT** been opened, decoded, previewed, inspected, or processed in any way.

## 1. Purpose

Engine V2.6.5 stabilizes the reconstruction, evaluation, visibility, material, and Studio foundations across the three authorized development environments (`room_01`, `room_02`, `friend_bedroom_01`). Further tuning on those three rooms risks overfitting thresholds and scale priors. Before any Engine V2.7 geometry or multi-room changes, a single blind, frozen-engine validation pass must be executed on the reserved second external bedroom (`friend_bedroom_02.mp4`).

## 2. Pre-Flight Freeze Requirements (Before Touching Reserved Footage)

1. Freeze the exact Git commit hash (`engine_revision`) and policy dictionary (`relation_policy="v2_6_5_clean"`, plus exact `boundary_policy`, `entrance_policy`, `scale_policy`, `ceiling_policy`, `prop_bounds_policy`).
2. Confirm a clean working tree (`git status`), green CI on the frozen commit, and `0` privacy findings (`python -m tools.review_changes`).
3. Confirm inference cache integrity on existing datasets and record baseline checksums.
4. Keep any private ground-truth measurements for `friend_bedroom_02.mp4` strictly sealed outside Git (`private_eval/`, gitignored) until **after** automatic Mode A predictions are frozen and hashed.

## 3. Single-Pass Blind Execution Procedure

1. **Authorized authorization step**: Obtain explicit user authorization before running GPU/Colab inference (no paid compute or automatic retries).
2. **One-time inference**: Run the frozen VGGT + Grounding DINO + SAM extraction pipeline on `friend_bedroom_02.mp4` into an isolated cache directory (never mixing with `room_01`, `room_02`, or `friend_bedroom_01`).
3. **One-time Mode A reconstruction**: Run Engine V2.6.5 (`relation_policy="v2_6_5_clean"`) **without** any parameter changes, room hints, or measurement inputs.
4. **Immediate Mode A freeze**: Compute and record SHA-256 hashes of:
   - Raw inference outputs (`vggt_out.npz`, detections, masks)
   - `scene_manifest.json`
   - `room_scene.glb`, `room_stylized.glb`, `room_realistic.glb`
   - Frozen evaluation observation set (`fixed_obs_set.json`)
5. **Fresh visual inspection**: Capture verified Studio screenshots (overview, top-down, interior closeup, walkthrough, top 5 ranked camera candidates, diagnostics overlay, and raycasted floor visibility PNG) confirming exact `manifest_sha256` and `glb_sha256` identity.
6. **Independent evaluation (only after freeze)**:
   - Reprojection metrics under the fixed-denominator one-to-one evaluator (coverage, matched IoU, zero-filled IoU, centre error, common-room vs adjacent-room breakdown).
   - Structural diagnostics: floor tilt, ceiling tilt, `fx/fy`, boundary hypothesis abstention margin, actual frustum-occluded floor visibility %, camera composition scores.
   - Physical relationship audit: raw observed overlap volume vs physical collider overlap volume vs unresolved collisions.
   - Private Mode A/B/C evaluation (if physical measurements are later supplied): strictly local gitignored JSON/Markdown reports; calibrate Mode B/C **only** after Mode A is frozen.

## 4. Pass / Investigate / Rollback Criteria (Generalizability)

| Signal | Healthy Generalization | Requires Investigation |
|---|---|---|
| Camera forensics (`fx/fy`, floor tilt) | `fx/fy ∈ [0.97, 1.03]`, floor tilt `< 2.0°` | Extreme skew or inverted portrait metadata |
| Pose repair ratio | Majority stable or repaired held-out error `< 6 px` | Held-out reprojection diverges (`> 10 px`) |
| Unresolved physical collisions | `0` unresolved (or `≤ 2` clearly flagged ambiguous) | Systematic unflagged interpenetration across props |
| Boundary abstention | Abstains cleanly when margin `< 0.25`; no distorted narrow slivers | Severe aspect distortion or cameras outside polygon |
| Material / rendering | No specular streaks, black textures, or missing GLB meshes | Broken PBR maps or missing assets |
| Semantic honesty | Uncertain objects kept as probable/ambiguous, not deleted | Genuine large furniture silently dropped |

## 5. Rules Preventing Benchmark Leakage

- Do **not** adjust any V2.6.5 threshold, heuristic, or prompt and re-run on `friend_bedroom_02.mp4` while continuing to call the result "blind".
- Any code change triggered by findings on `friend_bedroom_02.mp4` advances the engine version (e.g., V2.7.0) and marks `friend_bedroom_02.mp4` as a **development/regression** set thereafter; true blind claims then require a newly unseen recording.
- `friend_full_house_01.mp4` remains strictly reserved for experimental Engine V3.0 multi-room reconstruction and must NOT be accessed during V2.7 single-room validation.

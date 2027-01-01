# External Blind Validation Runbook — `friend_bedroom_02.mp4` (Single-Pass)

> **STRICT AUTHORIZATION GATE**: Do **NOT** execute any step involving `friend_bedroom_02.mp4` until the user explicitly authorizes: (1) unlocking `friend_bedroom_02.mp4`, and (2) running **one** free-tier Colab/GPU inference session. `friend_full_house_01.mp4` remains strictly locked for experimental Engine V3.0.

## 1. Pre-Flight Checklist (Local, Zero GPU)

1. Confirm working tree clean on `checkpoint/colab-validation-20261223` and latest CI run is `completed / success`.
2. Read `outputs/release_candidates/v2_6_5/freeze_manifest.json` and confirm:
   - `candidate_id == "v2_6_5_rc1"`
   - `engine_version == "2.6.5"`
   - `opt_in_default_promoted == false`
   - `source_tree_sha256` matches current `src/`, `viewer/`, `tools/`, `tests/`.
3. Verify existing authorized inference caches remain untouched (`python -m tools.cache_audit --verify-inference`).
4. Confirm isolated target namespace does not collide with existing caches:
   `outputs/external_blind_02/<run_id>/inference/`

## 2. Single Authorized GPU Inference Pass (Colab T4, Free Tier Only)

1. Select the exact frozen Git revision recorded in `freeze_manifest.json`.
2. Upload/mount **only** `friend_bedroom_02.mp4` (owner-only Drive permissions; never public).
3. Run VGGT + Grounding DINO + SAM extraction **once** — **no automatic retries** on quota/OOM failure.
4. Immediately save raw predictions (`vggt_out.npz`, `detections.json`, `masks.npz`, `keyframes/`), compute SHA-256 checksums, and release the Colab runtime.
5. Never reuse/overwrite `room_01`, `room_02`, or `friend_bedroom_01` caches.

## 3. Local Mode A Reconstruction & Immediate Freeze

1. Run **frozen** Engine V2.6.5 (`relation_policy="v2_6_5_clean"`) on the cached predictions with zero room hints or measurement inputs.
2. Freeze and SHA-256 hash `scene_manifest.json`, all 3 GLBs, and the frozen fixed observation inventory (`fixed_obs_set.json`) **before** inspecting any private tape measurements.
3. Capture verified Studio screenshots (overview, topdown, closeup, walk, `overview_best`, top-5 overview candidates, diagnostics) asserting exact `version_select_label`, `engine_version`, `manifest_sha256`, `room_area_m2`, and `0` unexpected HTTP 400+ responses.
4. Run comparative replays of historical engines (Legacy, V2.5, V2.6, V2.6.2, V2.6.4) on the **exact same raw predictions** without re-running GPU inference.

## 4. Failure Recovery & Post-Run Governance

- If inference fails mid-way, stop immediately, preserve partial logs, release the runtime, and report the blocker — do **not** retry automatically.
- If a defect is discovered on `friend_bedroom_02.mp4`, do **not** tune V2.6.5 and re-report it as blind. Advance to Engine V2.7.0 and reclassify `friend_bedroom_02.mp4` as a regression dataset thereafter.
- Keep all private footage, raw predictions, measurements, and review archives strictly outside Git (`private_eval/`, `outputs/`).

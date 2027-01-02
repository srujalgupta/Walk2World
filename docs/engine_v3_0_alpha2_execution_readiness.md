# Walk2World Engine V3.0 Alpha 2 — Future Real GPU Execution Runbook

> [!CAUTION]
> **DO NOT EXECUTE** any command below until the user issues explicit single-session authorization! `friend_full_house_01.mp4` remains strictly **LOCKED**. One session authorization permits **ONE** free-tier T4 session only — no unlimited reruns and no paid fallback.

## Separated 8-Stage Authorization & Execution Sequence

1. **Free-tier availability check (CPU/API only)** — verify `balance=0.0`, no active paid assignments.
2. **Owner-only Drive permission check** — confirm recording and destination folder are strictly owner-only.
3. **Explicit GPU allocation (`1 × Tesla T4`)** — verify `nvidia-smi` shows T4 (`~14.56 GiB` usable), `>= 20 GB` free disk, pinned model weights cached locally on Drive.
4. **Authorized real input decoding** — verify SHA-256 of `friend_full_house_01.mp4`, run adaptive keyframe selection targeting **`conservative` (`W=12, O=4, 52–68 unique keyframes, 6–8 windows`)** for safe `2.0–2.4 GiB` T4 headroom.
5. **Sequential model inference (checkpointed per window/frame)** —
   - Stage A: Run VGGT independently per window (unload GPU memory between windows: `gc.collect(); torch.cuda.empty_cache()`). Abort cleanly if free VRAM `< 8.5 GiB` before any window.
   - Stage B: Unload VGGT; run Grounding DINO **once per unique `global_frame_id`**.
   - Stage C: Unload DINO; run SAM 2.1 **once per unique `global_frame_id`**.
6. **Artifact persistence & SHA-256 verification** — write atomic checkpoints (`run_manifest.json`, `window_plan.json`, `global_frames.json`, `windows/window_XXX/`, `shared_assets/`, `diagnostics/`) directly to owner-only Drive; record SHA-256 receipt.
7. **Immediate runtime termination** — terminate Colab runtime and verify `active_assignments: 0` (manual fallback: Runtime → Disconnect and delete runtime).
8. **Local CPU reconstruction, first-result freeze & evaluation** — download artifacts incrementally with `.partial` staging + SHA-256 check, run `house_pipeline` locally on CPU, **freeze the first Mode A automatic result** before any tuning or private measurements, and package review evidence.

## Prepared Exact Authorization Wording

> "I authorize ONE free-tier Tesla T4 Colab session (`balance=0.0`, no paid fallback) using the `conservative` V3.0 Alpha 2 profile (`W=12, O=4`) to decode and run sequential VGGT/DINO/SAM inference on `friend_full_house_01.mp4`, verify SHA-256 receipts, persist outputs to owner-only Drive, and terminate the runtime immediately afterward."

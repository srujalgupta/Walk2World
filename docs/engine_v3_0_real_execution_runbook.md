# Walk2World Engine V3.0 Alpha — Future Real Full-House Execution Runbook

> [!CAUTION]
> **`friend_full_house_01.mp4` remains strictly LOCKED.** This runbook prepares a future user-authorized run only. Do **NOT** access the recording, allocate GPU compute, or run paid services without explicit written authorization.

## 1. Planning Estimates (Approx. 90 s Continuous Walkthrough — Unverified Until Executed)

Based on `src/window_planner.py` dry-run planning & prior single-room Tesla T4 measurements (`~190 s` for 16-frame `friend_bedroom_02.mp4`):

| Resource | Estimate (Planning Assumption) |
| --- | --- |
| Candidate keyframes | `64–96` frames (adaptive selection dropping pauses/blur) |
| Reconstruction windows | `6–8` windows (`window_size=16`, `overlap=5` frames) |
| Peak GPU VRAM (Tesla T4) | `~8.6–13.9 GB` (fits free 15 GB T4 with per-window unloading) |
| Peak CPU RAM | `~3.5–4.5 GB` |
| Temporary storage | `~1.5–3.0 GB` (inference + keyframes + derivative caches) |
| Model inference time | `~7–14 min` total (checkpointed per window) |
| Local CPU reconstruction time | `~90–140 s` warm (all windows + pose graph + GLB + nav) |
| Checkpoint interval | Every completed window (`window_checkpoint.json` atomic write) |

## 2. Mandatory Pre-Execution Safety Checklist

1. **Free-tier Tesla T4 verification**: confirm `balance=0.0`, no paid units, no automatic paid fallback.
2. **Owner-only Drive permissions**: verify Drive folder/file sharing is strictly owner-only before reading.
3. **Explicit input authorization**: record user approval unlocking `friend_full_house_01.mp4` in private registry.
4. **Revision freeze**: pin exact Git SHA prior to inference; do not tune code mid-run.
5. **Output checksum receipt**: compute SHA-256 of every downloaded raw inference artifact (`vggt_out.npz`, `masks.npz`, `detections.json`, `keyframes/`).
6. **Runtime release**: terminate & confirm `active_assignments: 0` immediately after raw inference downloads complete.
7. **First-result freeze**: archive the **first automatic Mode A multi-room reconstruction** (`house_manifest.json`, `house.glb`, `house_navigation.json`, SHA-256 receipt) **before** any tuning or private evaluation.
8. **Resume / failure recovery**: rerun `run_house_pipeline()` with the same `cache_dir`; verified completed windows are reused automatically (`corrupt_checkpoint_json` auto-rebuilds).
9. **Independent Mode A/B/C evaluation**: keep any private physical measurements strictly outside Git and Mode A.

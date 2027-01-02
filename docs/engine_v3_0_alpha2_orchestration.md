# Walk2World Engine V3.0 Alpha 2 — Multi-Window Orchestration & 16-Failure Rehearsal

**Modules**: `src/multi_window_orchestrator.py`, `src/house_rehearsal.py`, `tools/rehearse_v3_house.py`

## 1. Canonical Artifact Layout

```text
run_manifest.json
window_plan.json
global_frames.json
windows/
  window_000/  (vggt_out.npz, vggt_checkpoint.json)
  window_001/  ...
shared_assets/
  detections/  (deduplicated per unique global_frame_id!)
  masks/       (deduplicated per unique global_frame_id!)
checkpoints/
diagnostics/
```

- **VGGT** runs independently per window (preserving window-specific multi-view context).
- **DINO & SAM** run **once per unique `global_frame_id`** (`96` runs, not `144`, for a 96-frame 9-window schedule!).
- **Hard GPU Gate**: `backend="gpu_t4"` raises `PermissionError` without `AUTHORIZED_SINGLE_T4_*` token.

## 2. 90-Second CPU Rehearsal (`rehearsal_report.json`)

- **Real production code**: window planning, orchestration/checkpointing, alignment, pose graph, segmentation, shared geometry, navigation, GLB export/reload.
- **Simulated CPU**: mock VGGT/DINO/SAM callbacks (`simulated_gpu: true`).
- Result: `9` windows, `96` unique DINO/SAM runs, `glb_valid: true`, `nav_status: "navigable"`.

## 3. All 16 Mandatory Failure & Recovery Tests: **`16 / 16 PASSED`**

Missing prediction window, corrupt checkpoint rebuild, duplicate frame-ID rejection, inconsistent window coordinate rejection, disconnected trajectory reporting, weak overlap rejection, missing mask (`incomplete_missing_masks`), missing texture fallback provenance, interrupted reconstruction halt, restart after checkpoint (`1 hit / 1 miss`), config-change rejection, simulated CUDA OOM (`window_000` preserved), insufficient disk space abort, truncated download SHA-256 detection, incorrect checksum fail-closed, and interrupted export leaving zero corrupt GLB.

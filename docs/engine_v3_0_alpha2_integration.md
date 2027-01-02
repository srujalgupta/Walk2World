# Walk2World Engine V3.0 Alpha 2 — Pipeline Integration Audit

**Date**: 2027-01-02  
**Engine**: `3.0.0-alpha.2` (experimental opt-in; V3.0 Alpha 1 @ `de7d0a3` and V2.8.2 RC1 @ `63914d2` preserved)

## 1. Gaps Identified in V3.0 Alpha 1 & Closed in Alpha 2

| Gap in Alpha 1 | Alpha 2 Resolution | Commit |
| --- | --- | --- |
| Window coverage math mismatch (`64–96` frames claimed in `6–8` windows at `W=16, O=5`) | Exact formula `W + (N-1)*(W-O)` + verified `build_exact_frame_schedule()` (`96` frames requires `>= 9` windows) | `1e27c70` |
| No real-cache → V3.0 adapter (`vggt_out.npz`, `masks.npz`, `detections.json`) | `src/real_inference_adapter.py` with SHA-256 verification, extrinsic → camera center & derived camera-frame depth | `72127e3` |
| Single-room-only Colab runner (`tools/colab_job.py::run_room`) | `src/multi_window_orchestrator.py` with canonical multi-window tree, DINO/SAM dedup across shared frames, VGGT isolation & hard GPU auth gate | `72127e3` |
| Procedural-only `house.glb` textures | `src/house_textures.py` + `mode="video_derived"` in `src/house_exporter.py` with real room PBRs & dual-sided opposite-face shared walls | `64c8726` |
| Blanket planar rejection & no end-to-end 16-failure rehearsal | `assess_correspondence_observability()`, `src/house_rehearsal.py`, `tools/rehearse_v3_house.py` | `13510d1` |

Full machine-readable trace: `outputs/engine_v3_0_alpha2_20270102/real_inference_integration_audit.json`, `pipeline_execution_trace.md`, and `production_dependency_graph.json`.

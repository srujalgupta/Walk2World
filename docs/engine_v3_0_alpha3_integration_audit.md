# Walk2World Engine V3.0 Alpha 3 — Integration Audit

**Date**: 2027-01-02  
**Engine**: `3.0.0-alpha.3` (closes the independent Alpha 2 review finding)  
**Preserved References**: Alpha 1 (`de7d0a3`), Alpha 2 (`f0594ce`), V2.8.2 RC1 (`63914d2`), V2.6.5 RC1 (`ae432ef`)

## 1. Confirmed Root Causes of the Alpha 2 Review Finding

1. **Rehearsal shortcut (`src/house_rehearsal.py::run_90s_cpu_rehearsal`)**: Alpha 2 ran `MultiWindowOrchestrator` to generate 9 windows, then discarded them and called `run_house_pipeline()` with 4 hardcoded `_make_rect_room()` fixtures and `pose_edges=None`. **Fixed**: rehearsal now generates raw independent local-frame windows (GT isolated) and feeds them strictly into `src/window_house_bridge.py::reconstruct_house_from_windows()`.
2. **Misleading status classification (`src/house_pipeline.py:210-217`)**: `direct_fixture_poses` previously emitted `global_alignment_complete=True` despite `edge_count=0` and `4` disconnected components (`3` unanchored). **Fixed (`27c483c`)**: explicit `alignment_mode`, `direct_fixture_poses_used`, `automatic_alignment_complete`, `fixture_layout_valid`, `all_required_windows_integrated`, `all_components_anchored`, and `house_export_valid`.
3. **Missing automatic window-to-house bridge (`src/window_house_bridge.py`)**: **Added (`3d90e5c`)**.
4. **Missing executable production GPU worker (`tools/multi_window_gpu_worker.py`)**: **Added (`523d914`)**.
5. **Wall-dominated interior camera framing (`viewer/house_studio.html`)**: **Fixed (`b78389e`, `5ba3dfa`)** via `selectBestInteriorViewpoint()` scoped to room-owned furniture & portals.

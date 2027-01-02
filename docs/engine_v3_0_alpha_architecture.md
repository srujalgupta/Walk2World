# Walk2World Engine V3.0 Alpha — Architecture

**Date**: 2027-01-02  
**Engine Version**: `3.0.0-alpha.1` (opt-in experimental)  
**Single-Room Baseline Preserved**: `v2_8_2_rc1` (`relation_policy="v2_8_2_clean"`, Git `63914d22b39f9df73073b87dc148bb94b59b3723`)  
**Historical Frozen Reference**: `v2_6_5_rc1` (`ae432ef75de1caf395214df1d966dcccd5a76f01`)  
**Scope**: CPU-only engineering & synthetic multi-room validation. Zero GPU inference, zero access to locked `friend_full_house_01.mp4`.

## 1. End-to-End Pipeline

```text
Continuous Walkthrough Video (future authorized run)
  -> src/window_planner.py        Adaptive keyframe selection & overlapping windows
  -> Single-room inference        VGGT / DINO / SAM (reused V2.8.2 cache contract)
  -> src/multi_room.py            Weighted RANSAC + IRLS Sim(3) window alignment
  -> src/pose_graph.py            Global Sim(3) pose graph & loop-closure verification
  -> src/room_segmentation.py     Spatial room segmentation & revisit merging
  -> src/shared_geometry.py       Shared wall reconciliation & reciprocal portals
  -> src/cross_room_objects.py    Global object identity reconciliation
  -> src/house_scale.py           Consistent global scale & Mode A/B/C isolation
  -> src/house_navigation.py      Connected multi-room navigation & BFS pathing
  -> src/house_exporter.py        Connected textured house.glb + strict validation
  -> viewer/house_studio.html     Experimental offline Studio House Mode
  -> unity/                       Right-handed +Y-up House_<id>/Room_<id> hierarchy
```

## 2. Module Responsibilities

| Module | Purpose |
| --- | --- |
| `schemas/house_manifest.schema.json` | JSON Schema Draft 2020-12 contract (`walk2world_house_v3_alpha`) |
| `src/house_manifest.py` | Validation, deterministic serialization, stable SHA-256 IDs, legacy upgrades |
| `src/window_planner.py` | Pure-metadata adaptive keyframe selection, overlap graph & resource estimation |
| `src/multi_room.py` | Exact Umeyama `Sim(3)` (preserved) + robust `align_windows_sim3_robust()` |
| `src/pose_graph.py` | SciPy `least_squares` Sim(3) pose graph + independent loop-closure verifier |
| `src/room_segmentation.py` | Conservative room type labeling, corridor/bathroom separation, revisit merging |
| `src/shared_geometry.py` | Dual-appearance shared wall dedup + reciprocal 1-to-1 portal association |
| `src/cross_room_objects.py` | Canonical global object identity preserving local IDs, ownership & merge history |
| `src/house_scale.py` | Uniform global scale without warping rooms; Mode A/B/C isolation |
| `src/house_navigation.py` | Multi-room connected walkability, portal bridging, solid-wall blocking |
| `src/house_exporter.py` | Connected `house.glb` export with `share_textures` & reload fidelity checks |
| `src/house_pipeline.py` | Incremental window caching, atomic checkpoints, recovery & complete telemetry |
| `viewer/house.mjs` & `viewer/house_studio.html` | Offline experimental House Mode preserving single-room `viewer/index.html` |

## 3. Backward Compatibility & Contracts

- Single-room `scene_manifest.json` V1 remains untouched and default.
- Legacy `walk2world_building_v1` and `walk2world_house_v3_experimental` convert cleanly via `upgrade_legacy_building_to_v3_alpha()`.
- Single-room Studio (`viewer/index.html`) defaults strictly to single-room mode with a non-intrusive link to `house_studio.html`.
- All V3.0 Alpha outputs carry `"experimental": true` and explicit `"is_synthetic": true` when generated from synthetic fixtures.

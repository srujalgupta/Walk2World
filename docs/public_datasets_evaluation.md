# Public Indoor Reconstruction Datasets — Licensing, Access & Suitability

> **No large datasets have been downloaded.** This document records verified
> official licensing, access requirements, available annotations, and adapter
> readiness so future held-out evaluations can be authorized cleanly.

## Summary Matrix

| Dataset | License / Terms | Access Requirements | Key Annotations | Walk2World Suitability | Status |
| --- | --- | --- | --- | --- | --- |
| **ScanNet / ScanNet++** | ScanNet Terms of Use (non-commercial research & educational use; commercial entities require employer agreement) | Formal registration & approval request via official ScanNet portal; PI/affiliation verification | 3D camera poses, reconstructed surface meshes, instance semantic segmentations, 3D bounding boxes / CAD mappings (ScanNet++ adds laser scans & 33MP DSLR views) | **High** — real handheld video trajectories + metric ground-truth meshes & 3D boxes across diverse rooms | Adapter stub ready; **not downloaded** |
| **ARKitScenes** | Apple data/software copyright terms (research, development & evaluation under repository terms) | Direct access via `apple/ARKitScenes` GitHub repository (no manual waitlist); accept repository terms | Stationary laser-scanner GT depth maps, iOS LiDAR RGB-D frames & camera trajectories, manually labeled 3D oriented furniture bounding boxes | **Very High** — real consumer phone/iPad captures with metric depth, poses, and oriented 3D furniture boxes | Adapter stub ready; **not downloaded** |
| **Matterport3D** | Matterport EULA for Academic Use (non-commercial academic use only; strict redistribution restrictions) | Signed EULA submission or Matterport Developer account request (e.g., AI Habitat access) | Building-scale RGB-D panoramas, camera poses, textured 3D meshes, floor plans, room categories, 2D/3D semantic instance segmentations | **Medium-High** — multi-room building layouts & floor plans; panoramic rather than ordinary handheld walkthrough video | Adapter stub ready; **not downloaded** |
| **Replica** | Replica Dataset Research Terms (non-commercial research & education) | Public download via Meta/Facebook Research repo upon agreeing to research-use terms | Photorealistic 3D meshes, HDR textures, semantic/instance segmentations, planar mirror/glass properties, navmeshes | **High (small held-out set)** — mirrors/glass annotations & navmeshes ideal for reflection + navigation tests | Adapter stub ready; **not downloaded** |
| **Hypersim** | Creative Commons Attribution-ShareAlike 3.0 (`CC BY-SA 3.0`) | Freely accessible via Apple `ml-hypersim` download scripts (no gating; full dataset ~1.9 TB — selectively fetch subsets if authorized) | Per-pixel GT depth, surface normals, dense semantic instance segmentations, intrinsic image decomposition (diffuse/illumination/specular), camera params | **High** — lighting/material diversity & GT depth; permissive CC BY-SA license; requires careful subset selection due to size | Adapter stub ready; **not downloaded** |
| **Structured3D** | Structured3D Terms of Use (Data) / MIT License (Code) | **Gated**: submit official agreement form before download links are issued | 3D junctions, lines, planes, room layouts, 3D bounding boxes, semantic/instance labels, panoramic & pinhole views across lighting/furnishing configs, depth/normals/albedo | **Very High** — exact structural layout, doors/windows, floor plans, and empty vs furnished pairs | Adapter stub ready; **not downloaded** |

## Recommended Evaluation Split Strategy

1. **Development set** (used for debugging & diagnostics, NOT generalization claims):
   - Private bedroom video (`room_01`, private measurements stored gitignored locally).
2. **Regression set** (checked on every algorithm change):
   - Private kitchen video (`room_02`, distinct layout, multi-object clutter, door/window).
3. **Synthetic stress-test set** (`src/evaluation/synthetic_rooms.py`, zero downloads):
   - Randomized rectangular, L-shaped, U-shaped, irregular, open-plan, empty, and cluttered rooms with exact known ground truth.
4. **Independent held-out public sets** (only after explicit user authorization & terms acceptance):
   - Priority 1: **ARKitScenes** (small curated subset of consumer mobile videos — bedrooms, kitchens, living rooms, offices).
   - Priority 2: **ScanNet** (held-out validation scenes with verified trajectories & 3D boxes).
   - Priority 3: **Structured3D** (pinhole subsets for multi-door, L-shape, empty vs furnished layout accuracy).
   - Priority 4: **Replica** (mirror/glass reflection & navmesh regression testing).

## Usage Policy

- Never commit downloaded dataset payloads, frames, meshes, or private annotations to Git.
- Always record the exact dataset name, subset ID, split (`held_out_unseen`), and license attribution in `BENCHMARK_REPORT.md` when future evaluations are run.
- Always verify whether a dataset license permits commercial or redistribution use before bundling any sample assets.

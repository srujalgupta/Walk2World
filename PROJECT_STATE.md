# Walk2World — Project Context & Current State

> **Handoff Summary:** This file captures all decisions, architecture, verified links, and progress from our initial research + Phase 0 setup session so any new Antigravity Project chat inside `Walk2World` has full context immediately.

## 1. Project Vision & V1 Scope
- **Name:** `Walk2World`
- **Goal:** Convert a 20–45s smartphone room walkthrough `.mp4` video into a **clean, separated, editable `.glb` 3D map** (`Floor` at `Y=0`, `Walls` with real door/window cutouts, edge-hinged `Doors`, and floor-snapped `Props`) usable in **Unity, Unreal, and Godot**—supporting **both Realistic PBR and Stylized CC0 modes**.
- **V1 Guardrail:** Nail **1 indoor room** cleanly first before multi-room stitching in V2.
- **Team Profile:** 3–5 beginners (3rd-year B.Tech IT); primary language **Python (~90%)**, with lightweight **Unity C#** (`Milestone 3`) and **Three.js / Next.js** (`Milestone 4`).

## 2. Connected Accounts & Cloud Paths
- **GitHub Repo:** `https://github.com/srujalgupta/Walk2World` (`main` branch)
- **Google Drive Shared Folder:** `https://drive.google.com/drive/folders/1FJtIYHj9L3cDYiN-kAMXZSmjbIymYf8X`
  - Colab path: `/content/drive/MyDrive/Walk2World` (`test_videos/`, `weights/`, `outputs/`, `assets_cc0/`)
  - *(Security note: tighten Drive sharing from `anyoneWithLink = writer` to Restricted for teammates only.)*
- **Google Colab Notebook:** `https://colab.research.google.com/drive/1pzdASJzDrkBCeb9aqVoYuTi5zm3N-Sr3`
  - GitHub mirror: `https://colab.research.google.com/github/srujalgupta/Walk2World/blob/main/notebooks/Walk2World_Phase0.ipynb`
- **Hugging Face Secret:** `HF_TOKEN` stored in Colab **Secrets (`🔑`)** with `facebook/VGGT-1B-Commercial` license accepted.

## 3. Commercial-Safe & Colab-T4 Tech Stack
- **3D Reconstruction:** `facebook/VGGT-1B-Commercial` (cached in Drive `weights/vggt_1b_commercial`, forced PyTorch SDPA for Tesla T4 `sm_75`, `pose_encoding_to_extri_intri` for poses).
- **2D Detection & Segmentation:** `IDEA-Research/grounding-dino-tiny` + `facebook/sam2.1-hiera-small` (Apache 2.0, cached in local Colab `/content/hf_cache/` to avoid Drive FUSE `safetensors` mmap issues).
- **Geometry & Room Builder:** `Open3D`, `Shapely`, `trimesh`, `NumPy`, `OpenCV` (`src/room_builder.py` uses Shapely rectangle decomposition—zero external `mapbox-earcut` dependency).
- **Realistic Props (Milestone 2):** `TripoSR` (MIT, using SAM 2 masks directly instead of `rembg`; `skimage.measure.marching_cubes` fallback if `torchmcubes` fails).
- **Stylized Assets & PBR (Milestone 2):** `Kenney` + `Quaternius` + `Poly Haven` API (all CC0).
- **Unity Integration (Milestone 3):** Requires `com.unity.cloud.gltfast` (`glTFast`) + `MapStudioImporter.cs` for colliders, hinged doors, and FPS controller.

## 4. Current Progress (Completed)
- **Research & Proposal Docs (`docs/`):**
  - `docs/project_research_and_plan.md`
  - `docs/deep_planning_and_tech_audit.md`
  - `docs/team_project_proposal.md`
  - `docs/walk2world_deep_engineering_playbook.md`
  - `docs/Walk2World_Project_Proposal.pdf`
- **Local Starter Repo (`C:\Users\KRISH\.gemini\antigravity\scratch\Walk2World`):**
  - `src/preflight_check.py`, `src/scene_reconstructor.py`, `src/room_builder.py`, `schemas/sample_manifest.json`, `viewer/index.html`, `tests/test_room_builder.py`, `tests/test_scene_reconstructor.py` (`pytest` passes 8/8).
- **Phase 0 End-to-End Smoke Test (Verified Completed on Colab T4):**
  - Uploaded room walkthrough video passed pre-flight + keyframe extraction.
  - `VGGT-1B-Commercial` generated `pointcloud.ply` and `vggt_out.npz` in `Walk2World/outputs/phase0/`.
  - `Grounding DINO + SAM 2.1` segmented 8 keyframes (`floor`, `wall`, `ceiling`, `door`, `window`, `bed`, `chair`, `desk`, `cabinet`, `tv`) into `detections.json`, `masks.npz`, and `masks_preview/`.
- **Milestone 1: Greybox Scene Reconstruction (Completed):**
  - Built `src/scene_reconstructor.py` + Colab Stage 3 cell in `notebooks/Walk2World_Phase0.ipynb` (plus `mode="pad"` update for future Colab runs so portrait videos retain full floor/ceiling FOV).
  - Normalized compound Grounding DINO labels (`wall window`, `door cabinet`, `desk table`, `desk cabinet`, `chair sofa`), filtered 2D false-positive overlaps, mapped masks cleanly across both VGGT `crop` and `pad` modes, leveled the floor plane via RANSAC (`10.65°` correction -> `Y = 0`), auto-calibrated metric scale from doorway height (`3.6588 m/unit`), aligned Manhattan walls, added general rectilinear multi-wall polygon extraction (`room_shape="auto"` supporting 4, 6, 8+ unequal walls for L-shapes/alcoves/rectangles without assuming square proportions), added optional `--width-m` / `--length-m` / `--square` proportion overrides (`2.89m × 3.44m` on Phase 0), punched real door/window cutouts, merged/oriented/floor-snapped props (`Bed_01`, `Cabinet_01`, `Chair_01`, `Desk_01`, `Tv_01`), and added live **Room Size (Meters)** controls in `viewer/index.html`.
  - *Capture note:* Avoid starting a walkthrough video close-up facing a flat closed door (start looking diagonally across 2 walls/a corner so VGGT estimates wide-angle `fx/W ≈ 1.0` instead of telephoto `1.57`, preventing aisle Z-stretching).

## 5. Immediate Next Step: Milestone 2
Add Dual Visual Modes (**Realistic PBR** + **Stylized CC0**) on top of `scene_manifest.json` + `src/room_builder.py`:
1. **Realistic Mode:** Extract and de-light wall/floor texture patches (`OpenCV`) + generate top 3–5 hero prop `.glb` meshes via `TripoSR` (MIT, using `SAM 2` masks directly + `skimage.measure.marching_cubes` fallback).
2. **Stylized Mode:** Map detected prop categories to pre-normalized CC0 `Kenney` / `Quaternius` furniture assets + `Poly Haven` CC0 materials with metric UV tiling (`1 UV unit = 1 meter`).
3. **Viewer Toggle:** Add a 1-click **Realistic vs. Stylized** switcher in `viewer/index.html`.

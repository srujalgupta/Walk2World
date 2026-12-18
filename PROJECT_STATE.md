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
  - `src/preflight_check.py`, `src/scene_reconstructor.py`, `src/room_builder.py`, `schemas/sample_manifest.json`, `viewer/index.html`, `tests/test_room_builder.py`, `tests/test_scene_reconstructor.py` (`pytest` passes 13/13).
  - Local PC hardware note: `NVIDIA GeForce RTX 5050 Laptop GPU` (`8,151 MiB` VRAM) currently runs `torch 2.12.0+cpu`; AI inference currently runs on Colab T4 (`notebooks/Walk2World_Phase0.ipynb`).
- **Phase 0 End-to-End Smoke Test (Completed & Verified):**
  - Fast sequential `cap.grab()`/`cap.read()` keyframe sampling with spatial-richness & Frame-0 anchor selection (`src/preflight_check.py`, `1.21 s` for 16 keyframes on `room_02.mp4`).
  - `VGGT-1B-Commercial` (`mode="pad"`), focused 3-group `Grounding DINO` + 2D NMS, and `SAM 2.1` segmented `room_01` (`outputs/phase0/`) and kitchen `room_02` (`outputs/room_02/`).
- **Milestone 1: Greybox Scene Reconstruction + Kitchen Refinement (Completed & Verified):**
  - Built `src/scene_reconstructor.py` + Stage 3 Colab integration + schema validator `validate_manifest` in `src/room_builder.py`.
  - Accuracy & polish completed: interior SAM mask erosion + per-mask VGGT confidence gating, multi-frame consensus (`total_keyframes >= 12`), short-cabinet-door & sliver calibration guards, L-shaped hollow counter decomposition (`_decompose_hollow_prop_points`), wall-attached slabs & cupboards (`_attach_wall_prop_flush` ~5 mm flush), elevated upper wall cupboards (`Cabinet_01`), counter-seated `Sink_01`/`Stove_01`, and cross-type opening cleanup.
  - Polished `viewer/index.html` with CAD edges, soft shadows, floating 3D object labels, camera presets (`3/4 View`, `Top Plan`, `Inside`), WebGL disposal, and live Room Size controls.
  - Verified both `room_01` (`4` walls, `3` openings, `5` props, `scale 3.6588`) and `room_02` kitchen (`6` walls, `4` openings, `10` props, `5.19m × 4.31m`, `scale 3.9987`), plus `sample_bedroom_01.glb` (`13/13` pytest, `0` browser console errors).

- **Milestone 2: Dual Visual Modes — Realistic PBR + Stylized CC0 (Completed & Verified):**
  - Built `src/asset_library.py` and cached/normalized 27 CC0 Kenney Furniture Kit `.glb` prefabs (`y=0` bottom-center pivot, `+Z` forward, lit PBR materials, incl. countertop `sink_countertop`/`stove_countertop`) + 5 Poly Haven 512px CC0 PBR texture packs (`floor_wood`, `floor_tile`, `wall_plaster`, `door_wood`, `counter_stone`) + `low_poly`/`ps1_retro`/`horror` presets in `assets_cc0/`.
  - Built `src/texture_extractor.py` for occlusion-masked wall/floor/door/prop patch extraction, LAB illumination de-lighting, 4-phase seamless tiling, glTF-compliant roughness/normal synthesis, and SAM 2 RGBA hero prop crops (`triposr_crops/`).
  - Built `src/triposr_runner.py` (MIT TripoSR hero prop `.glb` generator with `skimage.measure.marching_cubes` fallback for `torchmcubes`) and integrated Stage 4 into `notebooks/Walk2World_Phase0.ipynb` + `src/phase2_pipeline.py`.
  - Upgraded `src/room_builder.py` (`greybox`, `realistic`, `stylized`, metric `1 UV unit = 1 meter` UVs, modular tiled kitchen counters, hinged handles) and upgraded `viewer/index.html` with a 1-click **Realistic / Stylized / Greybox** switcher preserving camera & scale.
  - Verified locally across `room_01`, `room_02`, and `sample_bedroom_01` (`19/19` pytest, `0` browser console/page errors in Playwright).

## 5. Immediate Next Step: Milestone 3 (Unity 1-Click Importer)
Write `unity/MapStudioImporter.cs` + `DoorInteractable.cs` using `com.unity.cloud.gltfast` (`glTFast`) to auto-attach `MeshCollider`/`BoxCollider`, pivot `Door_*` hinges, configure lighting, and spawn a playable First-Person Controller.

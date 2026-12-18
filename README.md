# Walk2World

**Turn any smartphone room walkthrough video into a clean, separated, editable 3D game map for Unity, Unreal, or Godot.**

## Repository Structure
- `notebooks/Walk2World_Phase0.ipynb` — Google Colab T4 GPU pipeline (Drive caching, Pre-Flight Check, `VGGT-1B-Commercial` via PyTorch SDPA, `Grounding DINO` + `SAM 2.1`, Milestone 1 `.glb`, and Milestone 2 `TripoSR` + PBR/Stylized `.glb` export).
- `src/preflight_check.py` — Checks video duration, brightness, and motion blur; samples sharp keyframes.
- `src/scene_reconstructor.py` — Milestone 1 pipeline turning `vggt_out.npz` + `masks.npz` + `detections.json` into a floor-leveled, metric-scaled `scene_manifest.json` + separated `.glb`.
- `src/asset_library.py` — CC0 asset manager (`assets_cc0/`) normalizing Kenney Furniture Kit `.glb` meshes (`y=0` bottom-center pivot, `+Z` forward, lit PBR) and Poly Haven CC0 PBR materials (`low_poly`, `ps1_retro`, `horror`).
- `src/texture_extractor.py` — Extracts, perspective-crops, de-lights, and tiles wall/floor/door/prop PBR textures from video keyframes + generates SAM 2 RGBA hero prop crops for `TripoSR`.
- `src/triposr_runner.py` — Commercial-safe MIT `TripoSR` hero prop mesh generator with `skimage.measure.marching_cubes` fallback.
- `src/room_builder.py` — Converts `scene_manifest.json` into separated `.glb` scenes in **Greybox**, **Realistic PBR**, or **Stylized CC0** modes with metric UVs (`1 UV unit = 1 meter`).
- `src/phase2_pipeline.py` — End-to-end Milestone 2 orchestrator exporting `room_scene.glb`, `room_realistic.glb`, and `room_stylized.glb`.
- `schemas/sample_manifest.json` — Example V1 scene contract used for parallel Unity/Three.js testing.
- `viewer/index.html` — Interactive browser 3D room studio with **1-click Realistic vs. Stylized vs. Greybox** switching.

## Quick Local Test (Zero AI Weights Needed)
```powershell
pip install -r requirements-local.txt
python -m src.room_builder schemas/sample_manifest.json --out outputs/sample_bedroom_01.glb
python -m src.phase2_pipeline outputs/phase0
python -m http.server 8080
```
Open `http://localhost:8080/viewer/` in your browser to toggle **Realistic / Stylized / Greybox**, inspect nodes, rotate furniture, and swing doors.

## Team Rules
- **Never commit `.mp4` videos or model checkpoints (`.safetensors` / `.pt` / `.ply`)** to GitHub—store them in your shared `Walk2World` Google Drive folder.
- **Never paste `HF_TOKEN` into code or notebooks**—store it in Google Colab **Secrets (`HF_TOKEN`)**.

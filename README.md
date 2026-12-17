# Walk2World

**Turn any smartphone room walkthrough video into a clean, separated, editable 3D game map for Unity, Unreal, or Godot.**

## Repository Structure
- `notebooks/Walk2World_Phase0.ipynb` — Google Colab T4 GPU pipeline (Drive caching, Pre-Flight Check, `VGGT-1B-Commercial` via PyTorch SDPA, `Grounding DINO` + `SAM 2.1`).
- `src/preflight_check.py` — Checks video duration, brightness, and motion blur; samples sharp keyframes.
- `src/room_builder.py` — Converts `scene_manifest.json` into a clean separated `.glb` (`Floor`, `Walls` with doorway/window cutouts, hinged `Door_01`, and floor-snapped `Props`).
- `schemas/sample_manifest.json` — Example V1 scene contract used for parallel Unity/Three.js testing.
- `viewer/index.html` — Lightweight browser 3D room inspector (Three.js).

## Quick Local Test (Zero AI Weights Needed)
```powershell
pip install -r requirements-local.txt
python -m src.room_builder schemas/sample_manifest.json --out outputs/sample_bedroom_01.glb
python -m http.server 8080
```
Open `http://localhost:8080/viewer/` in your browser to inspect the room, toggle nodes, rotate furniture, and swing `Door_01`.

## Team Rules
- **Never commit `.mp4` videos or model checkpoints (`.safetensors` / `.pt` / `.ply`)** to GitHub—store them in your shared `Walk2World` Google Drive folder.
- **Never paste `HF_TOKEN` into code or notebooks**—store it in Google Colab **Secrets (`HF_TOKEN`)**.

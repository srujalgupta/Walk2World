# Walk2World

See [current verification and remaining work](DEVELOPMENT_STATUS.md).
Run these from the project root with the CPU environment selected. The VS Code
**Tasks → Run Task** menu includes regression, Studio, sign-in and Colab tasks.

| Goal | Command |
| --- | --- |
| Inspect dependencies and WSL | `python -m tools.dev doctor` |
| CPU, Node and available saved GLB checks | `python -m tools.dev test` |
| Check locally and prepare a private notebook | `python -m tools.dev preflight` |
| Serve Studio on loopback | `python -m tools.dev studio` |
| Browser tests with bundled Playwright Chromium | `python -m tools.dev webgl sample` or omit `sample` for saved rooms |
| Validate the sample or a manifest | `python -m tools.dev validate schemas/sample_manifest.json` |
| Reconstruct cached predictions | `python -m tools.dev cached` |
| Export three GLBs per saved room | `python -m tools.dev export` |
| Compare existing folders | `python -m tools.dev benchmark OLD_RUN NEW_RUN` |
| Generate the Unity test fixture | `python -m tools.dev unity-fixture` |
| Prepare an all-room worker | `python -m tools.dev worker` |
| Check Git and remote branches | `python -m tools.dev sync-status` |
| Preview mounted Drive changes | `python -m tools.dev sync-dry MOUNTED_ROOT BATCH` |
| Write a local revision and job inventory | `python -m tools.dev report` |

[Colab setup, authorization and recovery](GPU_VALIDATION_GUIDE.md) cover
the separate live run. Preparation needs local test videos and uses no quota.

**Turn any smartphone room walkthrough video into a clean, separated, editable 3D game map for Unity, Unreal, or Godot.**

## Phase 2 verification

Start with the [doorway evidence](RECONSTRUCTION_QUALITY_REPORT.md) and
[player clearance report](PLAYABILITY_REPORT.md). See the [measured results](BENCHMARK_REPORT.md)
and [engineering handover](ENGINEERING_HANDOVER.md) for local artifacts and limitations.
Reproduce pending runtime checks with the [GPU](GPU_VALIDATION_GUIDE.md),
[Studio](STUDIO_TESTING_GUIDE.md) and [Unity](UNITY_TESTING_GUIDE.md) guides.

## Repository Structure
- `notebooks/Walk2World_Phase0.ipynb` — prepared Colab workflow for a verified local bundle, checkpointed VGGT, Grounding DINO and SAM 2.1 stages, then playable GLB export. TripoSR is optional.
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
python -m src.pipeline_runner outputs/phase0
python -m http.server 8080
```
Open `http://localhost:8080/viewer/` to edit preset rooms. See the
[Studio guide](docs/studio.md) for calibration, saving projects and playable export.

The runner prints a new directory under `outputs/runs/<source>/`. See
[reconstruction and resume](docs/runs.md) before working with saved rooms.

Add `--playable` for the [Unity importer](unity/README.md). The package awaits
Unity compilation and play testing.

## Team Rules

- **Codex / Antigravity continuity:** Read [PROJECT_STATE.md](PROJECT_STATE.md),
  [ENGINEERING_HANDOVER.md](ENGINEERING_HANDOVER.md),
  [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md), and [CHANGELOG.md](CHANGELOG.md)
  before editing. Update all four after each significant batch and during long work;
  preserve existing history and inherited changes. See [AGENTS.md](AGENTS.md).
- **Validate scenes before export:** `python -m src.manifest_validation path/to/scene_manifest.json`.
  See [validation behavior](docs/manifest_validation.md) and
  [measured baselines](BENCHMARK_REPORT.md).
- **Never commit `.mp4` videos or model checkpoints (`.safetensors` / `.pt` / `.ply`)** to GitHub—store them in your shared `Walk2World` Google Drive folder.
- **Never paste `HF_TOKEN` into code or notebooks**—store it in Google Colab **Secrets (`HF_TOKEN`)**.

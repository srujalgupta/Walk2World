# Walk2World Studio

Run `python -m http.server 8080 --bind 127.0.0.1` at the repository root
and open `http://127.0.0.1:8080/viewer/`. Use a trusted local network context.
The server can read the workspace and the viewer loads Three.js 0.169 from unpkg.
The preset URLs use the existing GLBs and their matching V1 source manifests.
The sample uses schemas/sample_manifest.json. A custom self-contained GLB
opens in temporary preview mode.

1. Choose a preset. Select furniture in the hierarchy, 3D view or plan.
2. Change X, Z, base elevation, size and yaw. Apply values or use the handles.
   Drag furniture in the plan, align centres with another prop, or snap to the
   nearest wall. Check placements near corners and doors for overlap.
3. Duplicate, add a room template, or delete furniture. Hiding is a Studio
   visibility preference. Delete an object to exclude it from GLB exports.
   Swing Door changes the initial state used by the playable importer.
4. For metric calibration, select a wall length or door height and enter the
   measured metres. This scales all dimensions about the origin. The area
   updates in square metres. Measurement uncertainty remains unknown.
   Stretch preview is a temporary visual distortion. Reset it to use handles.
5. Switch modes. Local storage keeps the scene per preset and browser origin.
   Undo history covers 60 actions in the current project session. Save project
   downloads the V1 scene with Studio metadata. To load it, select the matching
   original room and use Load project. Keep a copy before clearing browser data.

## Build an edited room

Pass the downloaded JSON separately from its original room directory.

```powershell
python -m src.pipeline_runner outputs/phase0 --studio-manifest "$HOME/Downloads/phase0_bedroom_01.studio.json" --playable
python -m src.pipeline_runner outputs/room_02 --studio-manifest "$HOME/Downloads/room_02.studio.json" --playable
python -m src.pipeline_runner schemas --studio-manifest "$HOME/Downloads/sample_bedroom_01.studio.json" --runs-dir outputs/studio --playable
```

Use the printed run folder for the GLBs and Unity manifest. The runner records
the edited file hash, keeps source assets and recalculates gameplay. Reconstruction
would discard manual changes and cannot be combined with this option.
The original projection geometry and camera scale stay available for textures.

## Verification

Run `node --test tests/test_studio.mjs` and the Python suite. Then exercise
dragging, all three gizmos, save/reload, undo, rapid mode changes under network
throttling, blocked local storage and invalid GLBs in a WebGL browser. Check
the selected object and camera after each mode change. Inspect exported GLBs
and door interaction separately in Unity. Structural plan edits, collision-aware
walkthrough and source-frame review remain future work. The original diagram
image is static. The small editable plan reflects current furniture positions.

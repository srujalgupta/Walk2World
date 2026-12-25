# Reconstructing and exporting rooms

## Optional adaptive sampling

Run `python -m scripts.compare_capture` to compare fixed, balanced and hybrid sampling
in a fresh outputs folder. For a single video use, for example,
`python -m src.preflight_check test_videos/room_01.mp4 --out outputs/my_new_frames --preset balanced`.
Choose a fresh directory. The light, balanced and detail presets use at most
8, 16 and 24 frames respectively. Hybrid uses at most 16 with a sharpness
constraint per bin. The original fixed count remains the default.
The notebook exposes the same FRAME_PRESET setting. Use new inference outputs
with a changed frame set. Old masks and camera arrays are indexed to the old views.

The adaptive method scores consecutive ORB matches alongside sharpness,
brightness and spatial detail. A homography can fit a rotating camera or a
flat surface. Its inlier ratio does not establish translation or room coverage.
Review the motion advice in keyframes_meta.json. Capture more views if few
distinct frames survive. Presets limit frame count without measuring available
GPU memory. Compare on the target GPU before switching production defaults.

## CPU processing

### Manual and generated props

Set `stylized_asset_id` and `stylized_asset_id_locked: true` together to choose
a library asset for both rendered modes. The lock suppresses automatic counter
tiling and TripoSR generation for that prop. A missing locked mesh keeps its
ID and falls back to a box. Unlock to resume normal geometry selection.
Generated props with a recorded crop digest require a matching file under
`realistic_textures.triposr_crops` as well as a valid mesh checksum. Changing
or losing that crop forces fallback for review. Legacy meshes without a crop
digest can render after validation, with review still required.

### Environment and command line

Use Python 3.14 on Windows to reproduce the tested CPU environment.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-cpu.lock.txt
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
.venv\Scripts\python.exe -m src.pipeline_runner outputs/phase0
.venv\Scripts\python.exe -m src.pipeline_runner outputs/room_02 --reconstruct --video test_videos/room_02.mp4
```

The local requirements list runtime packages. The dev list adds pytest. The CPU
snapshot pins direct dependencies. Optional inference additions live in
`requirements-inference.txt`. Use a separate GPU worker with compatible torch,
VGGT and TripoSR source checkouts. The notebook checks CUDA before inference.
Run `python -m scripts.package_worker` to include the actual local changes.
See the [GPU validation guide](../GPU_VALIDATION_GUIDE.md) for revision checks.

Each invocation creates a unique run. Repeat the same command with
`--resume <printed-directory>` to check inputs, code, dependencies, stage keys
and artifact hashes. A changed source or edited output manifest requires a new
run. Use the edited directory as source to retain edits. Prior commands
`phase2_pipeline` and `scene_reconstructor` still write in place by default.
Use the isolated runner for captured rooms.

The runner creates scene_quality_report.json, playability_report.json,
collision_diagnostics.json and walkability_debug.png. Use --radius, --height
and --margin in metres. With --reconstruct it also records the opening trace,
fit and overlay. See [measured corrections](../RECONSTRUCTION_QUALITY_REPORT.md)
for --opening-edits and [clearance interpretation](../PLAYABILITY_REPORT.md).

By default a saved scene keeps its geometry, textures and explicit hero references.
Reconstruction uses cached VGGT, masks and detections, regenerates textures from
matching cached frames and records exact raw-to-metric alignment. Provide
`reconstruction_config` to Python's `run_project` for custom reconstruction.
Video identifies the input for checksum comparison. GPU inference remains in Colab.
Old caches without provenance issue journal warnings. Missing frames can result
in synthesized textures. Supplying a video alone cannot establish frame correspondence.
New notebook captures record source hashes, frame indices, model evidence,
GPU timing and memory. Existing VGGT weights have hashes and may lack a revision.
The CPU journal records stage durations, process peak working set where available
and null for unavailable per-stage memory. Explicit TripoSR requires a provisioned
worker and eligible crops. New meshes are checked before publication. Invalid
references fall back to library assets or boxes and are flagged for review.

Reconstruction can retain assignments when room, category, dimensions, orientation
and position agree uniquely. Missing or changed identities need review. Never
assign old meshes using filenames alone. Inspect `orphan_assets`, `stages` and
`warnings` in run_manifest.json. See BENCHMARK_REPORT.md for historical differences.

### Source-cluster furniture evidence

New reconstructions retain optional `reconstruction_evidence` on props and expose
it in quality report version 2.2. Observations refer to frame/detection IDs and
robust point extents before final fitting and room resizing; they are not ground
truth or current Studio dimensions. Decomposed parts may share source observations.
See [furniture evidence](furniture_evidence_20261224.md) for the verified scope.

### Opt-in frame-balanced bounds

Set `prop_bounds_policy="equal_frame"` in `run_project` reconstruction_config for
a separate [frame-balanced experiment](frame_balanced_bounds.md). The default
remains pooled point bounds. Existing inference is reused without model execution.

### Observed storage conflicts

New opening diagnostics distinguish padded provisional furniture volumes from
observed metric bounds. See [the containment policy and coordinate contract](observed_storage_support.md).
A review conflict does not create an opening; source bounds remain pre-fit evidence.

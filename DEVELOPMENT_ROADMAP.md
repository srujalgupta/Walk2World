# Development roadmap

## 2026-12-23 — Colab transfer correction verified locally

The installed CLI's Jupyter contents client requires content/ relative
to server root. tools/run_colab_tests.py now uses that prefix for the worker,
inventory and result parts. It stops on quota and rate errors even during file
transfers. tests/test_colab_workflow.py checks both directions and three quota
responses. Code commit 0c3e02787138a672a73b25e6e06ef60b29cda247 passed 148/1
and 147/2 locally (passed/skipped). All 231 input hashes matched. No dependency
change. GitHub Actions 51301010524 passed at initial remote checkpoint 96bff68.
The code commit worker passed local preparation and resume. Its SHA-256 is
7af0650d9eb731590f1ae06a4d7b893fb1210eae0baf52d76406b89636c65578.
Refresh the worker after documentation commits. Verify the latest branch
with git ls-remote and the Actions page. The next external step is Google
sign-in from VS Code. No GPU, Drive or Unity execution has been verified.

Next verify account status, Drive identity and snapshots before the approved
free T4 test. Review comparison_*.json for scale and doorway regressions,
then inspect new source views before modifying the room fit. Keep Unity
Edit Mode, Play Mode and measured dimensions as separate milestones.

## 2026-12-23 — Remote checkpoint verified, CLI transfer correction in progress

Nine commits pushed to checkpoint/colab-validation-20261223. Fetched
96bff68787487fc5ead64010a27354e138d6d37e matched HEAD and all 88 changes.
Remote main remains 3515e5d. Actions run 51301010524 started. Local 75-file
worker 13257512de2245aea4ade4b5d8fba0f4daec2afe2f314ed784c44515e220f9d7
passed checksum and resume. Git and Drive source preparation passed offline.
CLI 0.8.1 contents API uses paths relative to server root. Correct CLI uploads
and downloads to use content/ and strengthen tests. Recheck CI, package again
and verify the follow-up push. WSL ADC absent. No allocation or Drive writes.

## 2026-12-23 — Publication regression complete

Both Git probes now isolate stdin after five intermittent WinError 50
failures. Full reruns passed 145 system and 144 isolated, with one and two
skips respectively. Node passed 8. Six strict GLB checks matched. Offline
Colab tests exercised packaging, a simulated job, checkpoint reuse, tamper
rejection and bounded transfer retries. No live inference. Updated README,
GPU, Studio and Unity guides, benchmark, reconstruction and playability
reports. Scan found no flags across 88 paths before final documentation edits.
Next repeat the scan, publish the approved branch and check GitHub Actions.
WSL account check is blocked pending interactive Google sign-in.

After CI, verify the intended Drive cache and video hashes, then execute one approved free batch if available. Unity and physical survey remain independent open tests.

## 2026-12-23 — Final local verification and checkpoint publication started

The offline Colab tests passed simulated transfers, review and recovery.
scripts/package_worker.py now captures Git stderr to avoid an invalid handle
under Windows pytest. Added checks for result revision mismatch, local Drive
settings, unreferenced meshes and category review. VS Code preflight now
runs CPU checks before packaging. Pending repeat suites, privacy scan, guides,
approved branch push and Actions verification. Keep cloud execution gated on
sign-in, free capacity and existing cached weights. No new dependencies.

## 2026-12-23 — Captured and public browser checks passed

The Playwright fixture now passes after the bounded journal retry. See
BENCHMARK_REPORT.md for measured times and output directories. The first
87-path publication scan passed after correcting a false match on the scanner's
own pattern. User approved Git synchronization and the verified worker plus
a free T4 job only. No paid use or model downloads. Dedicated WSL ADC is still
absent. Next cover offline transport, session and job recovery with tests,
reverify the publication set, commit logically and verify the checkpoint
branch on origin. Keep main untouched.

## 2026-12-23 — Automation implementation resumed and browser evidence checked

tools/run_colab_tests.py, tools/colab_bootstrap.py, tools/colab_job.py,
tools/drive_sync.py, tools/benchmarks.py, tools/dev.py, tools/review_changes.py,
.vscode/tasks.json and .github/workflows/cpu.yml now exist. Packaging includes
the shared job and a sanitized notebook. The prior template is preserved at
outputs/before_automation__oh4txs1. Both captured Studio rooms passed the
standalone Playwright suite with six screenshots in outputs/webgl_eo9bc1ny.
The public fixture failed once on a Windows journal file lock. src/artifact_io.py
now retries transient Windows sharing errors. The rerun stopped before reporting.
Next rerun the fixture, test account guards, receipts, packaging and recovery,
then refresh the guides and DEVELOPMENT_STATUS.md. CLI account check failed.
No cloud writes, commits, pushes or GPU requests.

## 2026-12-23 — Baseline verified and Colab automation started

Baseline 127/1 and 126/2, 8 Node, 6 GLBs, 231 originals and two replayed rooms.
Local checkpoint/colab-validation-20261223 at 3515e5d is uncommitted.
Updated AGENTS.md and ignore rules, redacted a profile path. Official CLI 0.8.1
installed in an isolated WSL user environment. No OS keyring. Verified SDK
596.0.1 under ~/.local/share/walk2world for separate ADC login. Authentication
and cloud approval pending. Added headless and sample paths to the Studio tests.
Next check runtime results, implement the reviewed worker, explicit free-account
checks, Drive transfers and CI. No installed project dependency changes.

## 2026-12-23 — VS Code, Colab, CI and synchronization review started

Inherited main at 3515e5d matches fetched origin/main, the only remote branch.
75 changed or untracked paths before this batch. WSL2 Ubuntu 24.04.4 has
Python 3.12.3 without pip or colab. Windows Python 3.14.4 has CPU torch and
Playwright. No connected in-app browser, Unity editor, Drive desktop or Google
default credentials found. Node 8 passed, pip check clean, 231 originals and
70 archived files match. Python and strict export checks running. Next isolate
the official CLI in WSL, verify its account limits, prepare a safe checkpoint,
test cached rooms and Studio, add workflow, sync, CI and central status.
First commit, push and cloud write require user approval. No paid compute.

## 2026-12-23 — Phase 2 CPU verification and handover

Final checks passed with system Python 127 / 1 skipped, CPU .venv 126 / 2,
8 Node tests, 6 strict saved-room GLB comparisons and 231/231 original hashes.
Both cached reconstructions resumed with identical manifests. No new installed
dependencies, weight downloads, commits, pushes or capture changes. WebGL
interaction, Unity compilation, GPU inference and survey measurements remain
open. See [benchmarks](BENCHMARK_REPORT.md) for timings and limitations.

### Next milestones in order

1. Measure both bedroom door locations, hinge sides, wall lengths and bed
   clearance. Run the pinned fixed-16 comparison on both videos per
   [GPU_VALIDATION_GUIDE.md](GPU_VALIDATION_GUIDE.md). Trace frame_015 and
   compare competing perimeter fits against the measured room.
2. Verify the east door and kitchen cabinet in [Unity](UNITY_TESTING_GUIDE.md).
   Record actual controller dimensions, contact points and repeated import
   behavior. Retain measured geometry separately from gameplay variants.
3. Run [Studio verification](STUDIO_TESTING_GUIDE.md) and inspect saved edit
   reload, screenshots, repeated switches and browser resource use.
4. Compare balanced and hybrid downstream with identical inference revisions.
   Keep fixed sampling until geometry, openings, texture and memory evidence
   justify a change. Audit legacy mesh associations and new room data before
   expansion.

See the [P0 review](ENGINEERING_HANDOVER.md#p0-verification) and
[reconstruction](RECONSTRUCTION_QUALITY_REPORT.md) and
[playability](PLAYABILITY_REPORT.md) reports for current limits.

## 2026-12-23 — Final CPU replay complete and handover in progress

System Python 127 passed / 1 skipped, CPU .venv 126 / 2 and pip check clean,
Node 8 passed. Six strict GLB checks passed under outputs/validation_zymjdry0.
231 original files matched. Both outputs/verified_phase2_n79u2rt6 runs
reconstructed, exported and resumed successfully with zero critical findings.
The 70-file archive in outputs/worker_f14ifw1i matched its local sources.
See RECONSTRUCTION_QUALITY_REPORT.md and BENCHMARK_REPORT.md. Next complete
playability, GPU and stabilization notes and verify documentation links.
No real inference, interactive WebGL, Unity or physical measurement results.

## 2026-12-23 — P0 fixes applied and final regression started

17 focused opening and worker tests passed before the final schema changes.
Both videos passed preflight with 478 × 850 warnings. src/pipeline_runner.py
checks worker inputs, frame order, revisions and broader asset fingerprints.
src/opening_diagnostics.py includes pre-SAM rejection evidence and regenerates
gameplay on reviewed edits. src/scene_reconstructor.py checks overlap in both
axes. schemas/scene_manifest.schema.json and src/manifest_validation.py check
gameplay and collider references. src/validation/quality.py checks door boxes.
Added tests/test_inference_cache.py and expanded opening and playable tests.
The notebook constrains torch during optional setup. No dependency changes here.
Next verify both Python environments, Node, preserved hashes, archive contents
and the four quality reports. Finish the reports and record remaining checks.

## 2026-12-23 — GPU worker extracted and P0 checks in progress

notebooks/Walk2World_Phase0.ipynb now loads a checked archive built by
scripts/package_worker.py. src/gpu_inference.py isolates model lifetimes and
records pre-SAM decisions. src/inference_cache.py writes checked stage outputs.
scripts/compare_runs.py compares structural results. Previous notebook preserved
under outputs/notebook_before_z2g56nqg. Next verify the inference contract,
interruption recovery and overlap behavior, then package and run both suites.
No weight transfers, package installations or GPU inference.

## 2026-12-23 — Sampling evaluated and GPU preparation started

scripts/compare_capture.py and scripts/frame_evidence.py now record timestamps,
blur, repeated views and only exact-match historical labels. src/capture_motion.py
and src/preflight_check.py add opt-in hybrid selection with a per-bin sharpness
floor. Four tests passed. Verified all original bedroom keyframes from the video.
Kitchen labels remain unverified. Balanced had strongest overlap, hybrid kept
more sharpness and fixed was fastest. No default change. Next bind Colab to a
verified local archive, separate model lifetimes, record revisions, checkpoint
intermediate outputs and audit P0 before final tests. No weights downloaded.

## 2026-12-23 — Export recovery verified and runtime test kits prepared

The interrupted kitchen export resumed in outputs/recovery_v_yzljzb. A second
resume reused all four stages. All four runs have zero critical export errors
and 7 / 3 / 30 / 14 warnings (saved and reconstructed bedroom, then kitchen).
scripts/verify_studio.py and STUDIO_TESTING_GUIDE.md cover browser verification.
The Unity importer keeps an existing ImportedRoom with the same room_id.
Added unity/Tests, scripts/unity_fixture.py and UNITY_TESTING_GUIDE.md.
Fixture CPU export passed. Browser script syntax, control IDs and Unity JSON
checked. Neither WebGL nor Unity ran. Optional Playwright was not installed here.
Next compare real video selections and frame coverage, prepare the local revision
bundle and Colab checkpoint workflow, and finish P0 review.

## 2026-12-23 — Runtime and export verification resumed

Three runs under outputs/phase2__ixihfqg completed and resumed. Cached kitchen
12c05b30 stopped inside export. Preserve that partial folder and resume a copy.
viewer/index.html now releases shared resources once per tree and supports template
replacement via viewer/project.mjs. Eight Node tests passed before interruption.
Next complete the WebGL fallback script and Unity duplicate guard, engine tests
and sample, then evaluate capture and prepare GPU validation. No new installs.

## 2026-12-22 — Quality and resource checks added, runtime verification started

Added src/validation/quality.py and tests/test_quality.py. The runner journals
scene_quality_report.json and compares exported nodes, mesh data, pivots, wall
samples and collider poses. Two focused tests passed and all six resource checks
passed in scripts/verify_manifest_exports.py. Fixed overlay text width failure,
added coverage and restarted four runs under outputs/phase2__ixihfqg.
Browser discovery returned no connected browsers. No Unity Editor or compiler
was found. Next prepare the local WebGL script, Unity duplicate import guard,
Edit and Play tests and sample instructions. No runtime tests claimed.

## 2026-12-22 — Clearance diagnosis complete and quality reporting started

src/validation/playability.py separates reserved spawn area and actual door
poses. src/playable.py reuses the result. src/pipeline_runner.py fingerprints
nested modules and records capsule settings plus JSON and PNG reports.
Four playable and 11 walkability/journal tests passed. Default saved bedroom
is connected when closed but Door_02 loses access when open. Kitchen Door_01
sweep overlaps Cabinet_01. No real objects moved. Next add consistency and
exported collider/texture checks, run four isolated exports and compare GLBs.
No new dependencies.

## 2026-12-22 — Opening evidence traced and clearance analysis started

Fresh tests/test_openings.py result 12 passes in 17.18 s. Cached bedroom
has 17 candidates, 2 accepted, 7 uncertain and 8 rejected or normalized away.
The entrance is visible in frames 000 and 015. Frame 015 had no cached detection
pass. The automatic perimeter excludes the frame 000 and 012 clusters by
3.372 and 1.801 m. The old box resize could rehome a trimmed side door to
the exact saved north offset 1.069 m. Its historical origin is unproven.
Removed this relocation. src/scene_reconstructor.py and src/opening_diagnostics.py
preserve the trace. src/pipeline_runner.py journals overlays and supports
--opening-edits. Kitchen retained 6 walls, 17 props and 2 openings.
Next separate spawn safety from path connectivity and verify against synthetic
and captured scenes. No new dependencies.

## 2026-12-22 — Phase 2 opening investigation started

Fresh baseline before edits at 3515e5d with inherited working tree. System
100 passed / 1 skipped, isolated CPU 99 / 2, Node 7 passes, six strict GLB
comparisons passed, 231 original hashes matched. Trace points to wall association.
Next instrument cached detections through resize and export, inspect masks and
camera coverage, compare box and automatic fits, and test both rooms. Then
validate player clearance, scene quality, runtimes, sampling and GPU readiness.
Preserve all historical files and isolate new runs. No dependency changes.

## 2026-12-22 — Asset precedence and final CPU verification

Locked library IDs now win in realistic and stylized exports and skip TripoSR.
Missing locked assets fall back to boxes without losing the selected ID.
Recorded source crop hashes must match before using generated geometry. Legacy
meshes without crop evidence remain flagged. Studio copies retain crop references.
See docs/runs.md. No dependency changes in this fix.

System Python passed 100 with one skip. The isolated CPU environment passed
99 with two skips and pip check passed. Seven Studio Node tests passed.
Six saved GLBs passed strict resolved-material and payload comparisons again.
All 231 original hashes match. See BENCHMARK_REPORT.md for durations and skips.
WebGL interaction, Unity compilation and real GPU inference remain unverified.

Next trace the missing north door using the original phase0 detections and
cached reconstruction. Compare the candidates before and after wall fitting,
consensus and target resizing. Add a focused regression before changing thresholds.
Preserve the saved bedroom and inspect disconnected player clearance separately.

Reproduction and monitoring commands are in ENGINEERING_HANDOVER.md.
After the door investigation, compare browser mode switching against edited
JSON, test controller clearance and hinges in Unity 6, then compare fixed
and balanced captures with matched inference settings on a GPU.

## 2026-12-22 — Capture selection verified and asset precedence review started

src/capture_motion.py scores sequences across bins. src/preflight_check.py
adds optional budgets, motion advice and atomic JPEG writes. Notebook exposes
FRAME_PRESET with fixed default. scripts/compare_capture.py repeated both trials.
Balanced reduced weak pairs from 6 to 5 and 7 to 1, at a cost in sharpness and
time. See docs/runs.md and BENCHMARK_REPORT.md. Tests in tests/test_capture_motion.py.
97 Python passes, one skip in 68.34 s. Six Node passes. Notebook syntax only.
Next close two P0 asset issues identified on review. Check hero source crop
hashes when reusing generated geometry and respect manually locked library
selections. Test fallback, preservation and the full suite. No dependency changes.

## 2026-12-22 — Adaptive capture comparison in progress

Added src/capture_motion.py, optional light/balanced/detail budgets and motion
advice in src/preflight_check.py. Three focused tests passed, including the new
tests/test_capture_motion.py. The first greedy trial in outputs/capture_jyg0xoiz
had 8 weak pairs in the kitchen versus 7 with fixed sampling, and 6 versus 6 in
the bedroom. Input checksums matched. Next score sequences across bins, rerun
both videos with the same metrics and verify regressions. Fixed remains default.
No inference or hardware budget claim.

## 2026-12-22 — Shared GLB resources verified and adaptive selection started

src/glb_resources.py now consolidates repeated image and texture descriptors
in both src/room_builder.py exporters. The hook skips extensions and retains
samplers. Two tests in tests/test_glb_resources.py passed. scripts/verify_manifest_exports.py
verified binary identity and resolved materials on six GLBs. Kitchen realistic
went from 171 entries to 30 with 7,960 bytes saved. CPU timing was mixed.
See BENCHMARK_REPORT.md. No dependencies added. Next implement opt-in adaptive
capture sampling and overlap diagnostics in src/preflight_check.py. Verify
synthetic cases, both original videos in isolated directories, and full suite.
Retain fixed sampling for compatibility pending GPU evidence.

## 2026-12-22 — Studio CPU checks complete and GLB optimization started

Studio presets now use persistent manifests with history, furniture handles,
plan dragging, template copies, alignment, visibility, door state and calibration.
See docs/studio.md for --studio-manifest export. Six Node tests passed. Python
passed 92 with one skip in 61.70 s. Both edited captures resumed and all six
GLBs matched tested transforms. The first export exposed an omitted camera scale
schema field, now covered. All 231 originals unchanged. WebGL remains untested.
Next consolidate duplicate image and texture entries using Trimesh's export
hook. Kitchen realistic has 171 image entries but only 30 distinct binary
views. Measure before/after size and loading, check material references and
run regressions. No new installation planned.

## 2026-12-22 — Studio implementation in progress

viewer/project.mjs now holds V1 scene edits, undo, redo, wall snapping,
calibration and restore checks. viewer/index.html has new controls with wiring
still in progress. src/pipeline_runner.py accepts --studio-manifest and uses the
source room as its asset root. src/room_builder.py respects edited elevation.
No installed dependency changes. Next finish viewer wiring and check Node tests,
edited CPU exports, reload, original checksums and regression suite. No new
test pass is claimed at this intermediate checkpoint.

## 2026-12-22 — Unity package prepared and Studio batch started

The local unity package targets Unity 6.0 with glTFast 6.12.1 and Input System 1.11.2.
The editor imports a selected prefab and sibling scene, binds colliders and doors
by ID, checks spawn and adds lighting and a first-person player. See unity/README.md.
Six GLBs passed data checks (14 bedroom and 27 kitchen collider targets per mode).
Package and assembly JSON parsed. No Unity or C# compiler is installed, so engine
behavior is pending. Next test durable Studio editing, save/load, calibration and
mode changes. The browser connection reported zero available browsers.

## 2026-12-22 — Playable export verified and Unity integration started

The new --playable option in src/pipeline_runner.py uses src/playable.py,
room_builder, manifest_validation and the V1 schema to derive a ceiling, independent
windows, archways, door settings, estimated supports, colliders and player spawn.
Legacy previews keep their topology. Four focused tests passed. Full CPU suite
passed 90 with one symlink skip. All six playable GLBs have matching collider nodes.
Original hashes matched for 231 files. The bedroom has disconnected clearance
regions. Test navigation in engine. Next prepare the Unity package, validate its
contract and document engine testing separately. No local Unity or C# compiler found.

## 2026-12-22 — CPU stabilization verified and playable geometry started

A2–A5 local batch on main 3515e5d. New artifact_io, asset_lifecycle and pipeline_runner
modules integrate with preflight, reconstruction, texture projection, TripoSR and
export. Exact transforms and pre-resize geometry survive projection. Only unique
exact geometry matches inherit hero assignments. Orphans remain under review.
The new journal uses content hashes and isolated runs. See docs/runs.md.

Four cached runs resumed all stages. Twelve GLBs exported and 231 original file
checksums matched. The bedroom north door is still missing after a default rebuild
and reapplying saved dimensions. The saved manifest remains authoritative.
Initial suite passed 85 with one skip. Final focused suite passed 11. The clean
CPU venv passed 85 with two skips (Windows symlink privilege and optional torch).
pip check passed. The Colab notebook compiles. New model metadata and GPU execution
still need real Colab testing. Next implement and test explicit playable export,
ceiling, doors, collision, entity relationships and safe spawn.

## 2026-12-22 — CPU pipeline verification in progress

Codex added hero mesh checks, conservative ID reuse, exact projection data, atomic writes,
a run journal and local dependency lists. Initial results were 28 focused passes and
81 full passes with one skip and three warnings. Ten journal and lifecycle checks then
passed. Counter_02 has degenerate faces. All four kitchen assets remain unassigned.
Next run both cached rooms in fresh destinations, verify resume and rerun the full suite.

## 2026-12-22 - A2/A5/A3 continuation started

Active batch: validated hero-asset lifecycle and exact alignment, followed by isolated
resumable runs and environment separation. Preserve inherited changes and captured
outputs. Pending checks: CPU lifecycle/alignment/cache regressions, complete local
suite, isolated saved-room exports. No model downloads or GPU/Unity claims.


The table below records the 22 December 2026 baseline. The latest dated
checkpoints above and the [P0 review](ENGINEERING_HANDOVER.md#p0-verification)
supersede its test totals and priorities.

| Task | Status | Dependencies / acceptance criteria |
| --- | --- | --- |
| P0 audit and continuity | Complete | Diff/inventory checked; 25 tests pass on approved retry; history retained. |
| A1 manifest validation | Core batch complete | Typed V1 schema, finite values, IDs, geometry, openings, transforms and safe references; fatal/warning/quality reports. 75 passed / 1 skipped; six saved exports retain metrics/nodes. File-content integrity/default-match checks continue in A2. |
| A2 hero asset lifecycle | CPU verified, GPU pending | Manual precedence and mesh/crop digests covered. Preserve four unassigned kitchen files pending provenance. Verify real TripoSR separately. |
| A3 reproducibility | CPU verified, GPU pending | A1/A2; versioned run/input/config/model/dependency/artifact metadata, atomic writes, cache invalidation and resume; preserve successful outputs. |
| A4 environments | CPU verified, GPU pending | Record actual environments; separate CPU/GPU/dev requirements and verified pins; optional AI tests; clean installs; preserve CUDA/PyTorch. |
| A5 exact alignment | CPU verified, GPU pending | Persist rotation/offset/scale/conventions and shape adjustments; reuse for textures; coordinate regressions; explicit legacy fallback. |
| B game-ready geometry | CPU exports verified | Check bedroom navigation connectivity, support propagation and engine collisions. |
| C Unity importer | Package prepared | Compile and test hierarchy, collisions, spawn, lighting and door hinges in Unity 6. |
| D persistent Studio | Core edits verified in Node and Python | Verify WebGL interactions, add structural plan editing, frame review and walkthrough. |
| E reconstruction quality | Adaptive sampling CPU verified | Compare downstream GPU accuracy and memory, then address semantic coverage, tracking and room constraints. |
| F materials / hero quality | Pending | A2/A5; multi-view evidence, provenance, material editing and consistent styles; validated meshes. |
| G optimization | Resource sharing verified | Compare memory and runtime in WebGL and Unity. CPU timing results were mixed. |
| H maintainability | Incremental | Tested boundaries, structured errors/logging, configuration, atomic artifacts and automation; no massive refactor. |
| I privacy / licensing | Pending | Safe references in A1; isolated storage, limits, secret hygiene, authoritative license inventory before commercial distribution. |
| J benchmarks | Export and capture comparisons verified | scripts/verify_manifest_exports.py and scripts/compare_capture.py. More captures, memory metrics and physical ground truth still needed. |
| P3 expansion | Deferred | Stable core first; multi-room, language editing, other engines, backend, hybrid rendering, collaboration. |

## Batch history

- 2026-12-22 A1 completion: 51 new cases; full suite 75 passed / 1 skipped / 3
  diagnostic warnings. Both saved manifests clean; six exports preserve byte size,
  triangles, images and semantic nodes. Source checksums unchanged. Next: A2 orphan
  hero lifecycle/provenance; then A3/A5 and A4. GPU/Unity/browser work still pending.

- 2026-12-22 A1 checkpoint: schema/module/regressions written; verification running.
  Acceptance and full-suite/saved-artifact checks are not yet complete.

- 2026-12-22: replaced historical "Unity next" sequencing with the user's P0
  stabilization order. A1 started; later phases are planned, not completed.

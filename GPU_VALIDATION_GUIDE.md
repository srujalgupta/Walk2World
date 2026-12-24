# Walk2World Colab validation

## 24 December local cache verification

Cache staging now streams hashes into unique temporary files and atomically
publishes verified bytes. Invalid candidates are skipped; invalid local targets
are repaired only from a verified source. Interruptions and disk-full failures
clean this invocation's temporary files and preserve existing targets. Files left
by a hard process kill are ignored, not automatically deleted across processes.
Malformed balance data now blocks eligibility verification with a validation error.
These changes have synthetic CPU coverage only; no GPU rerun was performed.

## Completed T4 batch, local review only

The 23 December attended run completed both rooms on Drive. Its local CLI
journal stopped at executing. A server check later found no assignments.
Always check the account before assuming an interrupted run still exists.
When completed.json and exports are available, recover them before allocating.
An existing complete result set now goes directly to local review on resume
even after the checkout changes. A partial live resume still checks source
and input digests before allowing an allocation.

```powershell
$Batch = "863d53d9252b46b2b3dd7be1331c8990"
python -m tools.run_colab_tests --review $Batch --recovery-dir "outputs/colab/$Batch/recovery"
python -m scripts.verify_studio --results "outputs/colab/$Batch/results" --headless --channel bundled
```

The optional recovery directory contains ROOM/completed.json and
ROOM/inference with the original job, revision lock, checkpoints, manifest,
keyframes and model products. Keep the CPU export separately at
outputs/colab/BATCH/results/ROOM. Verification compares the original video
and archived worker hashes, checks the benchmark receipt and stage journals,
then hashes all required prediction files. Preview masks are optional.
The normal CLI result archive contains the export and embedded inference
journal. Use review without --recovery-dir when only the export is available.
Do not publish private videos, auth URLs, folder IDs or local inventories.

## Windows setup verified 23 December 2026

Existing WSL2 Ubuntu 24.04.4, x86-64, Python 3.12.3. The
[official Colab CLI](https://github.com/googlecolab/google-colab-cli)
targets Linux and macOS. This workstation uses the Linux CLI in Ubuntu
from VS Code PowerShell. CLI 0.8.1 runs from
`~/.local/share/walk2world/colab/bin/colab` in an isolated Python environment.
The [Google Cloud SDK archive](https://docs.cloud.google.com/sdk/docs/downloads-versioned-archives)
596.0.1 was verified against SHA-256
`77015f376a25d58a628cb6ccffd7f3341a62a09739d1a42689820a9e2c996eec`.
It runs from `~/.local/share/walk2world/google-cloud-sdk/bin/gcloud`.
No global PATH, CUDA or system torch changes. The WSL keyring did not persist
interactive OAuth. The default uses Application Default Credentials in
`~/.config/walk2world-gcloud`. Keep credentials and browser codes outside Git and chat.

## Run from the repository root

1. Select the Python environment in VS Code. Run `python -m tools.dev preflight`
   to run regression checks then package the worker. After tests have passed,
   `python -m tools.run_colab_tests --all-rooms` prepares only. Replace
   `--all-rooms` with repeated `--room room_01.mp4` options for a subset.
   Default is fixed selection with padding. Use `--preset light`, `balanced`,
   `hybrid` or `detail` for a separate experiment. Record any `--preprocess crop`.
2. Keep the printed batch ID. The private directory `outputs/colab/BATCH` holds
   plan.json, launch.py, worker.zip and Walk2World_RunAll.ipynb. The default
   archive includes the current source, public assets and Git base revision.
   Any changed archive or video hash blocks resume, including repacking after
   a documentation commit. Prepare again after changing HEAD.
3. Confirm the intended Drive account and folder. Default root is
   `/content/drive/MyDrive/Walk2World`. Set `--drive-root` at preparation for a
   different mount. W2W_DRIVE_ID or the drive_id field of the ignored
   outputs/walk2world.local.json supplies the expected folder ID. DriveFS may
   lack that attribute. Verify the folder manually in that case. Video SHA-256
   checks against test_videos are mandatory in all cases.
4. Use `python -m tools.run_colab_tests --login`. Complete Google's prompts
   in the browser and terminal. Then `python -m tools.run_colab_tests --check`
   checks the tested CLI version and requires zero balance, usage rate
   and assignments. The same CLI's Python client checks the unrounded balance
   before allocation, after allocation and again after Drive mounting. Keep
   its virtual environment intact. While the T4 is active, the runner expects
   one assignment and zero paid balance. The rate can be positive even with
   a zero balance. Google describes the free-tier policy under
   [resource limits](https://research.google.com/colaboratory/faq.html).
   Verify **free account and no billing** separately. Capacity
   remains unknown until allocation. Observe [Colab limits](https://research.google.com/colaboratory/faq.html).
5. For an authorized free run only, replace BATCH in
   `python -m tools.run_colab_tests --resume BATCH --execute --confirm-free --retries 1`.
   Approve Drive mounting if prompted and promptly press Enter in the
   requesting terminal. Under WSL, setsid --wait routes the CLI fallback
   prompt to that terminal. A remote probe must see MyDrive, test_videos and
   weights before the upload proceeds. This requests one uniquely named T4,
   checks CUDA and model pins, runs selected rooms and retrieves verified parts.
   The retry limit (0–3) applies to file transfers. Detected quota and rate
   limits stop immediately. The CLI targets content/ relative to the Jupyter
   server root for both uploads and downloads. Never repeat a quota failure.
   Default execution timeout is 3600 seconds. Check session_*.json for released
   and confirm in Colab Manage Sessions if cleanup failed or the terminal died.
   Release only the identified test runtime.

For attended validation in VS Code, run
`python -m tools.run_colab_tests --all-rooms --execute --confirm-free`
only after confirming eligibility and completing local tests. Keep the
terminal visible. If the Drive consent URL appears without a browser,
open it privately in the browser, choose the same account and press Enter
in the requesting terminal immediately after approval. Expired prompts
belong to released sessions. A successful Google login alone does not mount
Drive. If the session list is empty after stop but usage counters still show
activity, wait for them to clear before considering another request.

## Weights, sources and recovery

The existing Drive layout is supported read-only. src/model_cache.py records
published file identities for the [VGGT](https://huggingface.co/facebook/VGGT-1B-Commercial/tree/ebb29a532abe92960eeb6903a5530f16990ef4ab),
[DINO](https://huggingface.co/IDEA-Research/grounding-dino-tiny/tree/a2bb814dd30d776dcf7e30523b00659f4f141c71) and
[SAM](https://huggingface.co/facebook/sam2.1-hiera-small/tree/ee5bba1d82bb8749febdf90f45e84b687142ba03)
image models. The worker stages only required local files from weights/
vggt_1b_commercial, grounding_dino_tiny and sam2_1_hiera_small. It checks
Git blob IDs for configuration and tokenizer files and SHA-256 for safetensors
before loading them. No .pt fallback is used. Preserve the original directories.
Snapshots with different revisions use the standard layout below.

Use existing authorized snapshots on Drive. No model downloads or TripoSR are
enabled. The worker installs inference dependencies constrained to the runtime's
torch and checks out pinned VGGT code. Expected snapshot directories are
`weights/vggt_snapshots/models--facebook--VGGT-1B-Commercial/snapshots/SHA`
and `weights/hf_cache/models--ORG--MODEL/snapshots/SHA` for
IDEA-Research/grounding-dino-tiny and facebook/sam2.1-hiera-small.
Use `--lock revisions.json` or Drive weights/revisions.json with full 40-character
pins for vggt, dino, sam and vggt_code. Without a lock, each model must have
exactly one cached revision. The worker resolves and records VGGT code HEAD.
Missing caches require separate provisioning. Preserve previous files.

For a reviewed public source use `--commit FULL_SHA` on preparation. This
fetches the exact commit in Colab and verifies the detached checkout. For
an already authorized Drive archive use `--drive-worker` and
`workers/ARCHIVE_SHA256/worker.zip`. The default transfers only the verified
worker and launch instructions directly to the runtime.

If CLI access is unavailable, open the generated private **Walk2World_RunAll.ipynb**
in Colab, select an available free T4, Run All once and authorize Drive.
The default notebook embeds the worker. The repository notebook is a template.
Disconnect and delete the test runtime after saving results or on failure.
Use one execution path per batch. Retain the same notebook for checkpoint
recovery with matching inputs, software and revisions in a clean runtime.

Check `outputs/ROOM/runs/BATCH/inference` on Drive for job, device, stage
checkpoints and inference evidence. completed.json identifies the CPU export.
The batch also records benchmarks/BATCH/{revisions,rooms}.json.
CLI downloads include three GLBs, manifest, run journal and reports under
`outputs/colab/BATCH/results/ROOM`. Review locally with
`python -m tools.run_colab_tests --review BATCH`. Add
`--baseline outputs/colab/PREVIOUS/results` to compare to another batch.
Inspect comparison_*.json and confirm geometry and asset changes in source views.
For interrupted transfers prefer retrieving completed results from mounted
Drive before requesting more compute. Preview using
`python -m tools.drive_sync MOUNTED_ROOT BATCH --download`. Add `--apply`
to download into the local batch and validate. Omitting `--download` previews
a worker and notebook upload, which requires separate approval before applying.
Conflicts stop the transfer. A partial file must match a prefix of its source.

<details>
<summary>Historical single-room procedure, superseded by the batch workflow above</summary>

## Reproducible single-room GPU validation

23 December 2026. Local nvidia-smi reported an RTX 5050 Laptop GPU with
8,151 MiB. System torch 2.12.0+cpu reported CUDA unavailable. The isolated
CPU environment has no torch. No notebook execution on Colab, downloads of
model weights, paid compute, installation or external transfer took place.
The following procedure requires an authorized runtime and authorized data.

## Verify the intended software

The local snapshot for this pass is
[worker.zip](outputs/worker_f14ifw1i/worker.zip) with SHA-256
`b339fa0dc3e87c8095be2ed730ca336e72a90439895ae4ceadbb5fbd2d63c760`.
Its base commit is 3515e5d4151c7514ef24b9457bfc3250ddcfabab. The archive
includes local edits absent from that commit. All 70 listed files matched
their digests and local copies. All eight Python notebook cells compiled.
Selection through inference metadata also ran locally for both videos with
mock model files and simulated CUDA counters, including a checkpoint replay.

1. From the project root run the following when preparing a new snapshot.
   Always use the hash printed for that archive. ZIP timestamps can change.
   The worker includes Python sources, schemas, dependency lists, the notebook,
   the comparison script and local CC0 library assets. Review worker.json.
   Videos, model files, captured outputs and Git history are excluded.

```powershell
python -m scripts.package_worker
python -m scripts.compare_capture test_videos/room_01.mp4 test_videos/room_02.mp4
python -m scripts.compare_capture test_videos/room_03.mp4
```

2. Use the last command only after adding that future capture. When authorized,
   place the chosen archive at MyDrive/Walk2World/worker.zip and each approved
   video under MyDrive/Walk2World/test_videos/. Keep archived snapshots and
   previous results separate. Open notebooks/Walk2World_Phase0.ipynb extracted
   from that same ZIP in a **clean** Colab GPU session.
3. Set BUNDLE_SHA256 to the chosen archive digest and VIDEO_NAME to the filename
   including extension. Use a unique filename stem containing letters, digits,
   underscores or hyphens. The stem becomes the room ID. Leave RESUME_ID and
   REVISION_LOCK at None for the first job. Leave RUN_TRIPOSR false. The optional
   hero path requires a separately provisioned checkout and model authorization.
4. Keep ALLOW_WEIGHT_DOWNLOADS false unless separately authorized. For cached
   runs provision a compatible Hugging Face snapshot layout in
   MyDrive/Walk2World/weights/vggt_snapshots for VGGT and /content/hf_cache
   for DINO and SAM. The latter is runtime-local. Old loose files are not
   automatically trusted as pinned snapshots. If permitted to fetch weights,
   confirm model access and put HF_TOKEN in Colab Secrets only, then opt in.
   The setup also needs network access for packages, VGGT source and initial
   revision discovery. A supplied revisions.json avoids model metadata lookup.
5. Run the notebook cells in order. The worker checks CUDA, validates ZIP and
   member hashes, extracts to a clean directory and checks imported source paths.
   It constrains the existing torch version and installs requirements-inference.txt
   in the Colab runtime. Stop on a dependency failure or stale imports. Record
   driver, Python and package versions, and save the printed job directory.
   The initial resolution records model commit hashes and a detached VGGT
   checkout. Keep revisions.json and job.json with the artifacts. Package
   versions are recorded for comparison. A universal GPU lockfile has not
   been tested.

## Test matrix

Use a separate job and clean runtime for each row. After the first job set
REVISION_LOCK to its absolute Drive revisions.json path. Compare identical
GPU type, worker digest, preprocessing and package versions. Record deviations.

| VIDEO_NAME | FRAME_PRESET | Purpose |
| --- | --- | --- |
| room_01.mp4 | None | Fixed 16 bedroom baseline, review first and last views |
| room_02.mp4 | None | Fixed 16 kitchen regression |
| Each original separately | "balanced", then "hybrid" in separate jobs | Matched 16-view budget |
| room_03.mp4 or another approved filename | None first | New capture baseline before adaptive trials |

The default PREPROCESS_MODE is "pad". The historical bedroom cache was
interpreted as "crop". If investigating preprocessing, run a separate crop
control and keep all other inputs constant. The original eight-view detector
subset, missing historical revisions and any changed selection limit causal
claims. Never mix masks, camera arrays and JPEGs from different jobs.

## Checkpoints and recovery

The inference source is under MyDrive/Walk2World/outputs/<stem>/<job-id>.
Selection, VGGT, DINO and SAM use distinct checkpoints. Each writes from a
temporary directory, checks copied bytes and records completion. The models
load sequentially. CUDA peaks are allocated and reserved bytes per stage,
excluding memory held by other processes. Stage seconds include artifact I/O.
DINO records raw post-threshold decisions before SAM. Inspect keyframe metadata,
pointcloud.ply, pre_sam_decisions.json, detections.json, masks_preview and the
completed inference_manifest.json. The final cell runs the CPU pipeline into a
new sibling runs directory and prints its path.

- After an interruption with a valid job.json, set RESUME_ID to that 32-character
  job ID and repeat in a clean runtime with identical inputs. Restore local model
  caches for unfinished stages. A changed job, missing completed artifact or
  checksum mismatch requires a new ID. Preserve the failed job for diagnosis.
- For an out-of-memory failure, record the stage and runtime. Start a new job
  with "light" (up to 8 views) or a larger authorized GPU. Do not combine
  different frame budgets as equivalent measurements. No VRAM minimum has
  been demonstrated. Verify both first and last doorway views before accepting.
- If CPU export alone fails, keep the completed inference folder intact.
  Retry only the last cell for a new isolated run, or use the local CLI below
  after copying the complete job into a new folder. CPU --resume requires
  identical sources, configuration, dependencies and paths.

## Compare fresh results

On a workstation, copy each authorized completed source folder to a separate
directory, for example fresh/room_01 and fresh/room_02. The example assumes
those folders contain inference_manifest.json directly. Use the original
videos to verify their hashes. Omit the illustrative future room until available.

```powershell
python -m src.pipeline_runner fresh/room_01 --video test_videos/room_01.mp4 --reconstruct --playable
python -m src.pipeline_runner fresh/room_02 --video test_videos/room_02.mp4 --reconstruct --playable
python -m src.pipeline_runner fresh/room_03 --video test_videos/room_03.mp4 --reconstruct --playable
python -m scripts.compare_runs outputs/phase0 outputs/verified_phase2_n79u2rt6/20261223_101714_ea5816e2 fresh/runs/room_01/NEW_RUN_ID
python -m scripts.compare_runs outputs/room_02 outputs/verified_phase2_n79u2rt6/20261223_101732_1989d842 fresh/runs/room_02/NEW_RUN_ID
```

Replace NEW_RUN_ID with the printed CPU directory name. Compare by wall position
and category across room IDs. Check raw masks, camera paths, floor extents,
measured lengths, opening support and misses, repeated props, material references,
walkability and all three renders at a common camera. Record each stage duration,
CUDA peaks, revisions and failures in BENCHMARK_REPORT.md. Measure recall only
against independently labeled openings. The comparison script summarizes
structure and journal data. It cannot establish physical accuracy or visual quality.

</details>

# Walk2World — Project Context & Current State

## 2027-01-02 - Alpha 4 mask/lifecycle milestone verified (Codex)

Implemented src/mask_artifacts.py; modified GPU callbacks, gpu_inference session
reuse, orchestrator staged execution and numeric historical callback fixture.
CPU verification: 8 new numerical/production-factory tests and 9 existing
orchestrator/worker tests passed. One corrupt mask reruns only SAM once; warm
resume initializes zero models. Exception cleanup checked at all three stages.
GPU allocation/performance NOT TESTED. Evidence: outputs/engine_v3_0_alpha4_20270102.
Remaining: furniture/structure/strict segmentation/portal/connectivity integration,
real cached replay, full regression/Studio/review package. Next: evidence bridge.


## 2027-01-02 - Alpha 4 critical integration corrections in progress (Codex)

Scope: repair numerical SAM persistence and cache validation; stage model lifetimes;
connect masks to furniture; remove unsupported architectural/portal confirmations;
separate automatic evidence from fixture hints; verify graph connectivity. Then
run CPU synthetic/cache/regression/Studio checks and assemble private review evidence.
Baseline: clean ed87ec7 on checkpoint/colab-validation-20261223. Earlier Alpha 3
readiness claims are historical and are superseded pending executable verification.
Pending: all Alpha 4 checks; no GPU, Colab, downloads, locked recording access,
or protected-output overwrites authorized. Commits/pushes are authorized by the
current request after tests and privacy review. Next: canonical mask artifacts and
production callback lifecycle tests.


## 2027-01-02 - Engine V3.0 Alpha 3 Complete: Automatic Window-to-House Bridge, Executable GPU Worker, Honest Alignment Status & Scored Interior Framing (Antigravity)

Closed the independent Alpha 2 review finding (`rehearsal_report.json` fixture shortcut & misleading `global_alignment_complete=True` flag) across focused commits `27c483c`, `3d90e5c`, `523d914`, `b78389e`, `5ba3dfa` (CPU-only; zero GPU runs; **`friend_full_house_01.mp4` strictly locked**; Alpha 1 @ `de7d0a3`, Alpha 2 @ `f0594ce`, V2.8.2 RC1 @ `63914d2` preserved):

- **Status semantics fixed (`27c483c`, `src/house_pipeline.py`)**: `direct_fixture_poses` now strictly reports `direct_fixture_poses_used=True`, `automatic_alignment_complete=False`, `global_alignment_complete=False`, `all_components_anchored=False`, and lists unanchored disconnected nodes.
- **Automatic window-to-house bridge (`3d90e5c`, `src/window_house_bridge.py`, `src/synthetic_multiview_fixture.py`)**: reads ONLY raw multi-window NPZ/JSON/checkpoint files (zero fixture poses/adjacency/room counts). Verified **9-window independent-local-frame house**: `direct_fixture_poses_used=False`, **`8` accepted edges connecting `9` nodes**, **`1` anchored component**, **`4` inferred rooms**, doorway-plane clipping yielding **`navigation.is_fully_connected=True`**, **`max_t_err=0.0440 m`**, **`house_export_valid=True`**. Verified conservative (`W=12, O=4`) rehearsals across **`52, 60, 64, 68`** frames + missing final window + **4/4 real caches** with independent synthetic transforms (`scale_err=0.0000`).
- **Executable production multi-window GPU worker (`523d914`, `tools/multi_window_gpu_worker.py`)**: wires real `src/gpu_inference.py` (`geometry`, `detect`, `segment`) callbacks with sequential unloading, VRAM guards, hard `AUTHORIZED_SINGLE_T4_*` token check, and strict refusal of mock backends in production mode (CPU dependency-injection verified; live T4 untested).
- **Rehearsal shortcut removed & scored interior views (`b78389e`, `5ba3dfa`)**: `src/house_rehearsal.py::run_90s_cpu_rehearsal()` now runs the genuine automatic bridge (`16/16` failure-recovery tests green); `selectBestInteriorViewpoint()` in `viewer/house.mjs` targets room-owned furniture & doors instead of blank walls.
- **Docs**: `docs/engine_v3_0_alpha3_{integration_audit,automatic_alignment,gpu_worker,conservative_rehearsal,visual_validation,release_readiness}.md`.

## 2027-01-02 - Engine V3.0 Alpha 2 Complete: Real Cached Replay, Multi-Window Orchestrator, Exact Window Math, Dual-Sided Video Textures & 16-Failure Rehearsal (Antigravity)

Implemented opt-in experimental **Engine V3.0 Alpha 2** (`3.0.0-alpha.2`; CPU-only; zero GPU/Colab runs; zero deletions; V3.0 Alpha 1 @ `de7d0a3` and `v2_8_2_rc1` @ `63914d2` preserved untouched; **`friend_full_house_01.mp4` strictly locked**):

- **Window math correction & T4 GPU planning (`1e27c70`)**: fixed Alpha 1 `64–96 / 6–8` mismatch using exact `W + (N-1)*(W-O)` (`6→71, 7→82, 8→93, 9→104`; validated across `32..160` frames); calibrated 3 T4 planning profiles from real 4-room receipts (`conservative` `W=12, O=4` yields **`2.02–2.40 GiB`** margin vs `balanced` `0.21–0.61 GiB` matching `room_02`'s real `14.025 GiB` reservation).
- **Real cached inference adapter & multi-window orchestrator (`72127e3`)**: `src/real_inference_adapter.py` (SHA-256 verified replay across all **4/4 real caches**: `144` correspondences, exact `RMSE=0.0 m`, synthetic `1.35×` recovered `1.346–1.353×` @ `0.016 m`, clearly tagged non-independent subset replay); `src/multi_window_orchestrator.py` (canonical multi-window tree, DINO/SAM dedup once per unique frame, VGGT isolation, hard `AUTHORIZED_SINGLE_T4_*` GPU gate).
- **Video-derived house textures & dual-sided shared walls (`64c8726`)**: `src/house_textures.py` + `mode="video_derived"` in `src/house_exporter.py` (`3.77 MB` GLB, `30` embedded real PBR images, `31` provenance entries, `0` fallbacks, `2` non-coplanar opposite-face wall skins) + dynamic cross-room ownership update in `viewer/house.mjs`; offline Playwright **`7/7` unique PNGs** (`0` console/HTTP 400+/external errors).
- **90 s rehearsal, 16-failure suite, planar observability & `Desk_02` forensics (`13510d1`)**: **`9` windows / `96` DINO runs / `16/16` failure-recovery tests passed**; `assess_correspondence_observability()` distinguishes planar vs collinear; selective single-window cache invalidation verified (`2/2` warm → `1 hit / 1 miss`). `Desk_02` (`friend_bedroom_02`) audited honestly: `conf=0.36`, `2` edge-clipped frames, `0.046 m` observed width inflated `11.9×`; diagnostic removal drops `reachable_ratio` `0.4795 → 0.4505` (preserved, never auto-deleted).
- **Docs**: `docs/engine_v3_0_alpha2_{integration,cached_replay,orchestration,texture_baking,gpu_planning,performance,regression,execution_readiness}.md`.

## 2027-01-02 - Engine V3.0 Alpha: Connected Multi-Room Architecture, Pose Graph, Loop Closure, House GLB, Navigation & Studio House Mode (Antigravity)

Implemented opt-in experimental **Engine V3.0 Alpha** (`engine_version="3.0.0-alpha.1"`, `walk2world_house_v3_alpha`; CPU-only engineering & synthetic validation; zero GPU/Colab runs; zero deletions; Legacy, `v2_6_5_rc1` @ `ae432ef`, and **`v2_8_2_rc1` @ `63914d2` preserved untouched**; **`friend_full_house_01.mp4` strictly locked**):

- **Baseline freeze (`outputs/engine_v3_0_alpha_20270102/v2_8_2_baseline_record.json`)**: `v2_8_2_rc1` recorded with exact Git SHA `63914d22b39f9df73073b87dc148bb94b59b3723`, source tree SHA-256, and `4/4` verified room manifest checksums.
- **Core V3.0 Alpha modules**: `schemas/house_manifest.schema.json`, `src/house_manifest.py`, `src/window_planner.py`, `src/multi_room.py` (`align_windows_sim3_robust()` preserving exact `align_overlapping_windows_sim3()`), `src/pose_graph.py`, `src/room_segmentation.py`, `src/shared_geometry.py`, `src/cross_room_objects.py`, `src/house_scale.py`, `src/house_navigation.py`, `src/house_exporter.py`, `src/house_pipeline.py`, `src/evaluation/multi_room_suite.py`.
- **Telemetry gap fixed (`src/pipeline_runner.py`)**: root cause of V2.8.2 `stages_s={}` / `texture_cache=null` was aggregation lookup mismatch (`run_manifest.json` had valid `stages[name].runtime_seconds` and `w2w_tex_cache_v2` records); `run_project()` now always writes top-level `stages_s`, `performance`, and non-null `texture_cache`.
- **Studio House Mode (`viewer/house.mjs`, `viewer/house_studio.html`, `viewer/index.html` link)**: offline Three.js multi-room viewer verified via Playwright Chromium (**`0` console errors, `0` failed requests, `0` HTTP 400+, `0` external requests, `9/9` unique PNGs**, doorway crossing allowed, solid wall blocked, cross-room edit save/reload persisted, disconnected warning shown).
- **Verified results (synthetic CPU-only)**: **`40/40`** synthetic multi-room scenarios passed; loop closure RMSE **`0.1581 → 0.0060 m (−96.2%)`** (`3.75° → 2.09°`); `connected_4room` GLB valid & **`100%`** navigable; warm pipeline **`4/4`** cache hits (`identical=True`); **`4/4`** authorized raw inference caches healthy (`0` deleted).
- **Docs**: `docs/engine_v3_0_{alpha_architecture,window_management,global_alignment,loop_closure,room_segmentation,shared_geometry,house_export,navigation,performance,synthetic_validation,real_execution_runbook,alpha_release_assessment}.md`.

## 2027-01-02 - Engine V2.8.2 Verified Across All 4 Cached Rooms: Post-Demotion Doorway Fix, 0.0 m³ Overlap on FB02, Perf Proof & V3.0 Synthetic Readiness (Antigravity)

Implemented opt-in **Engine V2.8.2** (`relation_policy="v2_8_2_clean"`, `engine_version="2.8.2"`, audit-only `v2_8_2_audit`; zero GPU/Colab runs; zero deletions; Legacy, `v2_6_5_rc1` @ `ae432ef` / manifest `3dc81bcc...`, V2.8.0 @ `64fd3f7`, and V2.8.1 @ `d4d6390` preserved; **`friend_full_house_01.mp4` strictly locked**):

- **Doorway ordering & reachability (`BUG-V282-01/02`, `src/room_containment.py`, `src/scene_reconstructor.py`)**: moved `audit_room_containment()` strictly **after** opening demotion, separating confirmed doors from ambiguous/rejected openings (`friend_bedroom_01` `cDoor: 1 → 0, aInt=1`; `friend_bedroom_02` `cDoor: 2 → 1, aInt=1`), adding inward swing selection, clear passage width, and BFS reachability (`room_02` `1.0000`).
- **Sliver counter merge (`src/object_relations.py::merge_sliver_counter_in_cabinet_v282`)**: merged prior-inflated `3 cm` `Counter_02` sliver into `Cabinet_01` (`merged_aliases: ["Counter_02"]`), eliminating the final overlap on `friend_bedroom_02` (**`vol: 0.77365 → 0.00000 m³`, `−100.0%` vs V2.6.5**, `60/141 @ 0.5780`, `zIoU 0.2460`, `cErr 0.0706`, `without_appliance +2.261 pp`).
- **Controlled perf proof (`perf_controlled_v280_vs_v281.json`, `20` fresh alternating subprocesses)**: V2.8.0 `50.043 s` vs V2.8.1 `50.585 s` (**`+1.1%`**, `friend_bedroom_02` **`−3.3%`** faster) — earlier `+18.1%` gap was transient OS contention.
- **Hardened lifecycle, AST audit & V3.0 synthetic suite**: `tools/temp_lifecycle.py` (NTFS junction/reparse + PID guards), `87`-file UTF-8-SIG audit (`0` dup files, `0` mutable defaults, `0` bare/silent excepts), `10/10` synthetic V3.0 scenarios (`docs/engine_v3_0_synthetic_readiness.md`).
- **Verification**: `outputs/test_suite_x3mbp1o0/receipt.json` exit `0` (**`407 passed, 2 skipped` Python, `23/23` Node, `6/6` strict GLBs**); `4/4` inference caches healthy; **`0/0/0/0`** cold/warm manifest diffs (`41.81 s` combined warm); Stage B quarantine intact (`7,758` entries). Unity Editor not installed (`pending`).
- **Reports**: `docs/engine_v2_8_2_{code_logic_audit,performance_report,dimension_report,geometry_report,completeness_report,regression_report,release_assessment}.md`, `docs/engine_v3_0_synthetic_readiness.md`.

## 2027-01-02 - Engine V2.8.1 Verified Across All 4 Cached Rooms: Concave Clamping, Curtain Rejection, Monitor Subtype & Containment Audits (Antigravity)

Implemented opt-in **Engine V2.8.1** (`relation_policy="v2_8_1_clean"`, `engine_version="2.8.1"`, ablation variants `v2_8_1_conc`, `v2_8_1_curt`, `v2_8_1_mon`; zero GPU/Colab runs; zero deletions; Legacy, `v2_6_5_rc1` @ `ae432ef` / blind manifest `3dc81bcc...`, and V2.8.0 @ `64fd3f7` preserved; **`friend_full_house_01.mp4` strictly locked**; `friend_bedroom_02` is post-blind dev data):

- **Concave polygon wall-face clamp (`src/object_completion.py`)**: replaced `poly.bounds` clamping with `poly.buffer(-wall_inset_m)` + 14-step per-side bisection. Fixed `Desk_01` `0.33 m` protrusion through `Wall_05` (`friend_bedroom_02` penetrating props **`2 → 0`**, outside vol **`0.1345 → 0.0000 m³`**) and lifted `room_01` `bed` IoU (`0.7341 → 0.7422`, overall **`mIoU 0.5385 → 0.5402`**, `0` regressions).
- **Curtain/blinds vs. low-conf storage & post-thin monitor subtype (`src/semantic_classification.py`)**: rejects `<0.45` `wardrobe`/`cabinet`/`bookshelf` dominated by `curtain`/`blinds` (`IoU>=0.85` on `>=2` frames), removing phantom `Wardrobe_01` and cutting `friend_bedroom_02` overlap vol **`0.28917 → 0.12540 m³` (`−83.8%` vs V2.6.5)**; `apply_monitor_subtype_post_thin_v281()` tags `Tv_01` (`0.044 m` deep, `y=0.928 m`) as `monitor`.
- **New audits & lifecycle tools**: `src/collision_severity.py`, `src/room_containment.py`, `tools/temp_lifecycle.py` (dry-run only: `0` deleted, `25` obsolete `webgl_*` dirs / `16.88 MB`).
- **4-room fixed-denominator & LOCO**: `room_01` **`33/102 @ 0.5402`** (`pen=1`: `Appliance_01` `0.1935 m`), `room_02` `71/172 @ 0.4749` (`pen=0`), `friend_bedroom_01` `57/143 @ 0.4626` (`pen=0`), `friend_bedroom_02` `64/141 @ 0.5469` (`zIoU 0.2482`, `cErr 0.0750`, common `n=64` **`+9.83 pp`**, **`without_appliance` `n=53` `+1.835 pp`**, `pen=0`, `Cabinet_01 × Counter_02` honestly flagged `multi_component_storage_candidate=true`).
- **Verification**: `outputs/test_suite_18x6a265/receipt.json` exit `0` (**`399 passed, 2 skipped` Python, `23/23` Node, `6/6` strict GLBs**); `4/4` inference caches healthy; **`0` cold/warm manifest diffs** across all 4 rooms (`w2w_tex_cache_v2`); **`25/25` unique Studio PNGs** (`0` console errors, `0` failed reqs, `0` HTTP 400+). Unity Editor runtime remains pending.
- **Reports**: `docs/engine_v2_8_1_{scale_audit,geometry_report,object_evaluation,regression_report,release_assessment}.md`.

## 2027-01-02 - Engine V2.8.0 Verified Across All 4 Cached Rooms: 0-Diff Cache Parity, AC Split, Duplicate Merge & Opening Cleanup (Antigravity)

Implemented opt-in **Engine V2.8.0** (`relation_policy="v2_8_clean"`, ablation policies `v2_8_0`..`v2_8_4`; zero GPU runs; zero edits to frozen `v2_6_5_rc1` outputs at `ae432ef` / manifest `3dc81bcc...`; **`friend_full_house_01.mp4` strictly locked**; `friend_bedroom_02` now post-blind development data):

- **V2.8.0 Cache Parity & Code Logic Audit (`src/texture_cache.py`, `src/pipeline_runner.py`, `docs/engine_v2_8_cache_logic_audit.md`)**: upgraded to `w2w_tex_cache_v2` persisting exact per-prop `texture_source`/`requires_review` metadata, full SHA-256 keyframe hashing, expanded `prop_sig`, `flush()`/`os.fsync()`, and consolidated duplicate SHA-256 helpers (`pipeline_eval.py`, `release_validator.py`). **`diffs = 0` across ALL 4 rooms** (`room_01`: `41.10→23.53 s`, `room_02`: `52.54→27.88 s`, `friend_bedroom_01`: `25.09→14.58 s`, `friend_bedroom_02`: `26.44→14.41 s`; down from `12` missing `texture_source` diffs!). AST audit: `0` mutable defaults, `0` bare excepts.
- **V2.8.1 Semantic Fusion & AC/Curtain Split (`src/semantic_classification.py`, `docs/engine_v2_8_semantic_improvements.md`)**: upstream `prune_elevation_outlier_observations_v28()`, non-circular `_infer_room_context_v28()`, `max(score)²` per-frame weighting, AC-duplicate & bedroom ceiling kitchen-label rejection. On `friend_bedroom_02`: `Appliance_01` `1.541×1.645×0.180 → 0.805×0.232×0.137 m` (`y=2.187 m`, `air_conditioner`), `Stove_01` rejected cleanly (`duplicate_of_air_conditioner_cluster`), **`zIoU 0.2387 → 0.2717 (+3.30 pp)`**.
- **V2.8.2–V2.8.4 Duplicates, Openings & Floor Visibility (`src/object_relations.py`, `src/opening_classification.py`, `src/floor_visibility.py`, `docs/engine_v2_8_geometry_improvements.md`)**: merged `Desk_01×Counter_01` (`containment_min=1.0`, `frame_overlap=1.0`), demoted hinged wardrobe `Door_02` & framed portrait `Window_01` into `ambiguous_opening_candidates` (`6W/1D/2Amb/0Win/10P`), added `camera_frustum_raycast` mode + conservation (`0.0 m²` error) + grid-vs-exact reconciliation (`Δ = −0.0377 m²`).
- **4-Room Fixed-Denominator Comparison (`docs/engine_v2_8_generalization_report.md`)**: **zero regressions** on `room_01` (`33/102`, `mIoU 0.5385`), `room_02` (`71/172`, `mIoU 0.4749`), and `friend_bedroom_01` (`57/143`, `mIoU 0.4626`); `friend_bedroom_02` common-obs (`n=68`) **`0.4394 → 0.5172 (+7.78 pp)`**, overlap vol **`0.7736 → 0.2892 m³ (−62.6%)`**, unresolved collisions **`4 → 1 (−75.0%)`**.
- **Release status (`docs/engine_v2_8_release_assessment.md`)**: qualified as opt-in experimental RC; `friend_full_house_01.mp4` stays locked awaiting explicit user authorization for V3.0.

## 2027-01-02 - V2.7 Official Blind External Validation Complete (`friend_bedroom_02`, Frozen V2.6.5 RC1) (Antigravity)

Executed the **single authorized free-tier Colab T4 GPU session** (`a9b254b5a58e4d77802a33ba665d621a`, `190.74 s` GPU stages, runtime released / `active_assignments: 0`) on previously locked **`friend_bedroom_02.mp4`** using frozen **`v2_6_5_rc1`** (`ae432ef75de1caf395214df1d966dcccd5a76f01`, `relation_policy="v2_6_5_clean"`, zero tuning/hints). **`friend_full_house_01.mp4` remains strictly locked.**

- **Integrity & blind freeze**: `22/22` raw inference SHA-256 verified; Mode A V2.6.5 RC1 manifest SHA-256 **`3dc81bcc94a54808cfbc3b577042fa7cf5463cddd6e5ea2543573bcf1e88afe7`** locked in `blind_freeze_receipt.json` **before** historical replays or keyframe visual inspection. All `4/4` inference caches healthy (`0` deleted, quarantine intact).
- **Capture quality (cleanest room yet)**: `1080×1920`, `59.99 fps`, `19.60 s`, `median_sharpness=736.13`, `blurry=0.0`, `weak_overlap=1/23`, **`repaired_cameras=0/16`**.
- **8-version fixed-denominator replay (`n=141`)**: `legacy` `9.9059 m²`, `83/141`, `mIoU 0.3945`, `zIoU 0.2322`, `vol 0.7414 m³` → `v2_5..v2_6_2` `9.8539 m²`, `85/141`, `mIoU 0.4005`, `zIoU 0.2414`, `vol 0.7736 m³` → `v2_6_3..v2_6_5` `9.8539 m²`, `6W/2D/0Amb/1Win/12P`, `81/141`, `mIoU 0.4155`, `zIoU 0.2387`, `cErr 0.1022` (`v2_6_2→v2_6_5` common `n=81`, `Δ=0.0000`; `+0.0150` lift solely from thinning `Tv_01` dropping 4 low-IoU `tv` matches; `legacy→v2_6_5` common `n=79`, **`+0.0123`** genuine gain).
- **Honest generalization verdict (`docs/external_blind_02_validation_report.md`, `docs/v2_7_generalization_assessment.md`)**: L-shaped corridor geometry (`9.85 m²`), pose quality, shrine door suppression, zero false `adjacent_room` bleed, and authoritative Studio selector **generalized**. Semantic validation (`0` rejections: ceiling-height `Stove_01` at `y=2.19 m`, giant AC/curtain `Appliance_01`), duplicate merging (`0` merged: `Desk_01×Counter_01` `cont=1.0`), wardrobe-door rejection (`Door_02` = hinged wardrobe), and framed-art window rejection (`Window_01` = portrait) **failed to generalize**. Real bug found: warm derivative texture cache hit omitted `props[i].texture_source` (cold `87.22 s` → warm `15.45 s`).
- **Frozen `src/` & `viewer/`**: 100% untouched vs `ae432ef`.

## 2027-01-01 - V2.7 Final Authorization Readiness: failed freeze gate resolved -> READY_FOR_AUTHORIZATION (Antigravity)

- **Root cause of detached-worktree hash diff (`b2288b4b...` vs `7e09bd56...`)**: `core.autocrlf = true` with no `.gitattributes`; `23` of `150` files at `ae432ef` were CRLF on disk and `127` were LF. Fresh checkout converted all text files to CRLF.
- **Exact original raw hash REPRODUCED**: active workspace scoped to the `150` files tracked at `ae432ef` yields **`7e09bd56ab6e5ea0aabcaf36c3d9b0ac154907f1b48d6b84be1c4fdd9fdf202f`** (`True`). Immutable canonical Git-blob LF hash: **`15ba362e7750035b1703c96fa47488391feba2bb94929b5cc48d18a4fd5b379c`** (`127` exact, `23` CRLF-only text, `0` content/binary/missing diffs, `7` allowlisted post-freeze `tools/`+`tests/` files).
- **Strict gate logic (`tools/preflight_gate.py`, `tests/test_preflight_gate.py`)**: blocks on any failed/unresolved mandatory technical gate (`BLOCKED_TECHNICAL_VERIFICATION`), reports locked auth gates separately (`READY_FOR_AUTHORIZATION`).
- **Docs**: `docs/v2_7_final_authorization_readiness.md`. Frozen `src/` & `viewer/` 100% untouched (`ae432ef`).

## 2027-01-01 - V2.7 Final Preflight Complete: GO for requesting blind bedroom authorization (Antigravity)

Completed full post-cleanup verification (`docs/v2_7_post_cleanup_preflight.md`, zero deletions/moves/GPU/locked access):
- **Quarantine re-verified**: **`7,758 / 7,758` SHA-256 matched**, `0` missing, `0` mismatched, `0` extra, `0` protected hits.
- **Canonical validation GLBs**: **`246 / 246` matched** (6-group table, all `6/6` canonical GLBs in `validation_zymjdry0/` `trimesh`-loadable, including all `41` `0_phase0/room_scene.glb`).
- **Baseline protection fixed (`tools/output_catalog.py`, `tools/project_cleanup.py`)**: `phase0`, `room_02`, and `validation_zymjdry0` now explicitly `protected`; revised future archive candidates **`19` dirs / `2,249.14 MB`**.
- **Frozen `ae432ef` equivalence**: LF-normalized `src/`+`viewer/` hash exact match (`3101f74107ff3171`), `0` changes in `src/`/`viewer/`; cached 3-room replay exact match (`33/102 @ 0.5385`, `71/172 @ 0.4749`, `57/143 @ 0.4626`).
- **Full suite (`outputs/test_suite_avyrz8id/receipt.json`, exit `0`)**: Python **`376 passed, 2 skipped`**, Node **`23/23`**, **`6/6`** GLBs, `3/3` inference caches healthy.
- **Stage C eligibility**: `7,758` files / `3,056.79 MB` eligible (proposal only; nothing deleted). **GO** to request explicit user authorization for one blind T4 pass on `friend_bedroom_02.mp4`.

## 2027-01-01 - Project Cleanup Stage B complete: 3.06 GB reversibly quarantined, 0 deletions, RC1 intact (Antigravity)

Executed controlled, 100% reversible Stage B quarantine (`tools/project_cleanup.py`, `tools/output_catalog.py`, `tests/test_project_cleanup.py`):
- **Active workspace (excl. `.git`)**: `8,418.88 MB (30,996 files)` → **`5,372.77 MB (23,241 files)`** (**`−36.2%`**).
- **Quarantined (`<USER_HOME>\Walk2World_Quarantine\20270101_stage_b\`)**: **`7,758` files / `3,056.79 MB`** (`726.08` `webgl_*`, `1,523.06` perf/mem runs, `807.64` exact-dup `validation_*` GLBs); **`7,758 / 7,758` SHA-256 verified**; physical disk reclaimed = `0` bytes (same-volume quarantine).
- **Protected & untouched**: all `3/3` raw inference caches (`healthy: true`), all `12` isolated derivative texture caches, all `41` `validation_*` `report.json`s + canonical/unique GLBs, `v2_6_5_final_freeze_review.zip` (`bad_crc=None`), **`0` lines changed in frozen `src/`/`viewer/` vs `ae432ef`**.
- **Deferred future cold-archive candidates**: `21` historical dirs (`2,380.61 MB`, not moved).
- **Post-cleanup checks**: `project_cleanup`, `storage_audit`, `release_verification_v265`, `engine_v2_6_5` Python passed; Node **`23/23`**; offline Chromium Studio passed. Docs: `docs/project_cleanup_stage_b.md`, `docs/storage_management.md`, `docs/archive_and_recovery.md`.

## 2027-01-01 - Engine V2.6.5 RC1 Final Freeze Verification Complete (Antigravity)

Resolved all 7 independent V2.6.5 review findings (A–G) at exact `tested_git_revision = ae432ef75de1caf395214df1d966dcccd5a76f01` (CI `53173054496` **`completed / success`**; zero changes to V2.6.5 automatic reconstruction geometry; `main` untouched at `3515e5d`; locked videos untouched; zero GPU/Colab runs):

- **Authoritative Studio selector + 0 HTTP 400+ (`viewer/editor.mjs`, `viewer/index.html`)**: fixed stale `"Archived"` selector mismatch (`formatActiveVersionLabel` + dynamic `<option>`), fixed `updateModeUI()` → `syncModeUI()`, eliminated all 10 bogus 404s (`console_errors=0`, `failed_reqs=0`, `http_400+=0` across `23/23` unique fresh shots).
- **Camera separation**: kept `selectWalkthroughSpawn` safe for navigation; added `selectInformativeOverviewCandidate` (`5–6` visible props, `wall=0.15–0.40` on `friend_bedroom_01`).
- **Hardened provenance & release validator (`src/evaluation/release_validator.py`)**: requires `completed_utc`, `tested_git_revision`, `packaged_git_revision`, `current_git_head`, `source_tree_sha256`, and screenshot `manifest_sha256` match (`tests/test_release_verification_v265.py`).
- **Isolated 3×3 cold/warm perf**: all `9/9` cold `hit=False` (`22.66–81.91 s`), all `9/9` warm `hit=True` (textures **`6–10×` faster**; `room_02` median `41.31 → 16.12 s`, `friend_bedroom_01` `26.27 → 14.60 s`).
- **24-run mixed-room memory soak**: early cycles 2–3 median **`256.05 MB`** → late cycles 7–8 **`254.01 MB`** (**`Δ = −2.04 MB`**), OS handles **`404 → 404` (`Δ = 0`)**, peak flat **`1424.02 MB`**.
- **Complete obs export + determinism**: `room_01 33+69=102`, `room_02 71+101=172`, `friend_bedroom_01 57+86=143`; **`3/3 byte_identical = True`**.
- **Immutable freeze candidate**: `outputs/release_candidates/v2_6_5/freeze_manifest.json` (`v2_6_5_rc1`), `blind_validation_dry_run.json`, [docs/release_candidate_v2_6_5.md](docs/release_candidate_v2_6_5.md), [docs/external_validation_runbook.md](docs/external_validation_runbook.md).
- **Fresh full suite (`outputs/test_suite_z386n_of/receipt.json`, exit `0`)**: Python **`372 passed, 2 skipped`**, Node **`23/23`**, **`6/6`** strict GLBs, `3/3` inference caches healthy (`0` deleted).

## 2027-01-01 - Engine V2.6.5 + Studio verified: camera/distortion forensics, boundary dedup/abstention, raycasted floor visibility, glare fix & blind validation readiness (Antigravity)

Built & verified opt-in **Engine V2.6.5** (`relation_policy="v2_6_5_clean"`, `engine_version="2.6.5"`) on `checkpoint/colab-validation-20261223` (base `dc7d44f`, CI `51934530973` **success** — 8 consecutive green runs; `main` untouched at `3515e5d`; zero GPU runs; zero cache deletions; locked videos untouched):

- **Camera & spatial distortion forensics (`docs/camera_geometry_audit.md`, `docs/spatial_distortion_analysis.md`)**: verified `mode="pad"`, `(cx, cy)=(259.0, 259.0)`, `fx/fy ∈ [0.9963, 1.0024]`, `det(R)=1.0`, orthogonality error `2e-16`, floor tilt `0.177°–0.683°`, ceiling tilt `0.531°–1.310°` — **no pipeline calibration bug**; remaining `room_01` scale/aspect error comes from raw monocular VGGT `world_points` uncertainty.
- **Boundary deduplication & abstention (`src/boundary_hypotheses.py`, `docs/boundary_selection_policy.md`)**: `_canonical_poly_key` merges duplicate polygons preserving `generation_methods` provenance. `room_01` merged `1` duplicate → `4` unique hypotheses and **abstained** (`margin=0.1039 < 0.25`) instead of promoting the aspect-distorted 4-wall candidate.
- **Actual frustum/occlusion-aware floor visibility (`src/floor_visibility.py`, `docs/floor_visibility_methodology.md`)**: raycasts walls + floor-contact furniture (`room_01`: **`91.36%`** free direct / `0.94 m²` occluded; `room_02`: **`90.62%`** / `1.72 m²`; `friend_bedroom_01`: **`78.12%`** / `1.69 m²`).
- **Countertop glare fix (`src/asset_library.py`, `src/room_builder.py`)**: opt-in `disable_roughness_map=True, roughnessFactor=0.62` on stylized `counter_stone` (CC0 untouched; Legacy–V2.6.4 preserved) — visually verified overhead white streaks **100% eliminated** in `room_02_counter_compare_v265.png`.
- **Studio fixes & top-5 cameras (`viewer/editor.mjs`, `viewer/index.html`)**: fixed `loadRoomPreset` stale-cache bug (`url === activeManifestUrl`); added `selectTopCameraCandidates` / `getTopCameraCandidates(5)` and captured 5 distinct eye-level `friend_bedroom_01` viewpoints using verified `(-sin(yaw), 0, -cos(yaw))` forward vector (`22/22` unique fresh PNG hashes).
- **12-run mixed-room memory loop (`docs/memory_stability_report.md`)**: peak RSS flat **`1247.56 MB`**, post-GC RSS `196.86 → 248.02 MB` (`+51.16 MB`, cycle 4 median `10.096 s`).
- **Fresh single-run suite (`outputs/test_suite_or2v2o8q/receipt.json`, exit `0`)**: Python **`367 passed, 2 skipped`**, Node **`22/22`**, **`6/6`** strict GLBs, `3/3` inference caches healthy (`0` deleted).
- **Freeze recommendation**: ready to freeze V2.6.5 for a single blind validation pass on reserved `friend_bedroom_02.mp4` (`docs/blind_validation_protocol.md`, pending explicit user authorization).

## 2026-12-26 - Engine V2.6.4 + Studio verified: exact floor coverage, boundary hypotheses, stage-pure mirror audit, memory stability, alternating perf & strict release validator (Antigravity)

Built & verified opt-in **Engine V2.6.4** (`relation_policy="v2_6_4_clean"`, `engine_version="2.6.4"`) on `checkpoint/colab-validation-20261223` (base `419bd28`, CI `51932704411` **success** — 7 consecutive green runs; `main` untouched at `3515e5d`; zero GPU runs; zero cache deletions; locked videos untouched):

- **Resolved independent V2.6.3 review findings A–I**:
  - `src/floor_coverage.py`: exact Shapely union clipped to room polygon (`room_01`: **`3.6845`**, `room_02`: **`4.7461`**, `friend_bedroom_01`: **`4.4694 m²`** vs old whole-cell `11.529`/`14.462`/`9.454 m²`) + colour-coded PNG diagrams.
  - `src/boundary_hypotheses.py`: independent scoring without circular furniture bias (`room_02` & `friend_bedroom_01` rank `#1` `current_fitted`; `room_01` `pruned_small_zero_cam_recess` 4-wall `13.8089 m²` scores `1.9654` vs 6-wall `1.8615`).
  - `src/furniture_assemblies.py` + `src/physical_relationships.py`: atomic `raw_observation_geometry` fixes stage-mixing (`friend_bedroom_01` raw **`0.51781 m³`** exact match to V2.6.2 → physical **`0.27485 m³`**, `−46.9%`, `0` unresolved).
  - **Memory loop (`docs/memory_stability_report.md`)**: live RSS plateaus **`151.2 → 156.6 MB`** (`commit` flat `1094.7 → 1097.2 MB`) — **zero leak**!
  - **Controlled alternating warm perf (`room_01`)**: `V2.6.2` **`9.685 s`**, `V2.6.3` **`9.335 s`**, `V2.6.4` **`9.370 s`** (proves earlier `27–34 s` was transient CPU contention).
  - `src/evaluation/release_validator.py`: strict receipt timestamp + status + `engine_version` + SHA-256 validator (fixes stale 24 Dec receipt defect!).
  - Local-only private `room_01` Mode A/B/C eval saved strictly in gitignored `outputs/private_eval_reports/` (Mode A SHA-256 frozen first).
- **Fresh single-run test suite (`outputs/test_suite__p3dqbw1/receipt.json`, exit `0`)**: Python **`360 passed, 2 skipped`** (`57.65 s`), Node **`22/22`**, `6/6` strict GLBs, `3/3` inference caches healthy.
- **Reports**: `docs/engine_v2_6_4_report.md`, `docs/floor_coverage_methodology.md`, `docs/memory_stability_report.md`.

## 2026-12-26 - Engine V2.6.3 + Studio verified: furniture assemblies, thin mirror front mount, kitchen wall-attach cap, parametric furniture & 20-ray camera composition (Antigravity)

Built & verified opt-in **Engine V2.6.3** (`relation_policy="v2_6_3_clean"`, `engine_version="2.6.3"`) on `checkpoint/colab-validation-20261223` (base `4fcbee8`, CI `51927062336` **success** — 6 consecutive green runs; `main` untouched at `3515e5d`; zero GPU runs; zero cache deletions; locked videos untouched):

- **Core engine modules added**: `src/furniture_assemblies.py`, `src/physical_relationships.py`, `src/parametric_furniture.py`, plus `build_floor_coverage_heatmap` (`src/boundary_estimation.py`) and evidence-gated `_attach_wall_prop_flush_v263` (`src/scene_reconstructor.py`).
- **Measured 6-way fixed-denominator benchmark (`outputs/engine_v2_6_3_20261226/benchmark_6way_fixed.json`)**:
  - `room_01` (`n=102`): `14.8516 m²`, `6W/2D/0Win/6P`, `33/102`, `mIoU 0.5385`, `cErr 0.0699` (zero regression; `cell(1,1)` holds `Wardrobe_01`; `Appliance_01 × Wardrobe_01 = 0.01531 m³` honestly flagged `unresolved`).
  - `room_02` (`n=172`): `22.9862 m²`, `6W/1D/1Win/15P`, max wall-attach shift **`0.678 → 0.400 m (−41.0%)`**, `71/172`, `mIoU 0.4580 → 0.4749 (+0.0169)`, `cErr 0.0842 → 0.0778`, `unresolved = 0`. Floor heatmap proves `8.525 m²` L-leg is camera-traversed free space.
  - `friend_bedroom_01` (`n=143`): `13.0121 m²`, `4W/0D/1Amb/0Win/12P`, **`2` non-destructive assemblies**, front-mounted thin mirror (`0.355 → 0.045 m`, `Cabinet_01 × Tv_01: 0.24308 → 0.00000 m³`), total physical overlap **`0.51781 → 0.27485 m³ (−46.9%)`**, `unresolved = 0`, `57/143`, `mIoU 0.4626` (honest trade-off vs V2.6.2's `0.4884` after moving mirror to visible front face).
- **Studio & visual QA**: 20-ray `scoreCameraFrustumComposition` (`-32°..+10°`, `1.75 m` occluder, `assembly_id` dedup; `friend_bedroom_01` sightline `1.2 → 2.52 m`), Pass #2 fixed bed mattress skirt UVs & front-mounted reflective mirror (`27/27` verified shots, `0` console errors, `0` failed reqs).
- **Cold → 3× Warm derivative texture cache**: `textures` **`13.7–14.7×` faster** (`−35.1%` to `−39.8%` overall cold→warm; `cold_warm_geometry_equivalent=true` on all 3 rooms).
- **Reports**: `docs/engine_v2_6_3_report.md`, `docs/geometry_accuracy_audit.md`, `docs/physical_relationship_engine.md`, `docs/furniture_assembly_system.md`, `docs/camera_composition.md`.

## 2026-12-26 - Engine V2.6.2 + Studio verified: fixed evaluator, cabinet merge fix, sliding-wardrobe demotion, derivative texture cache & verified screenshots (Antigravity)

Built & verified opt-in **Engine V2.6.2** (`relation_policy="v2_6_2_clean"`, `engine_version="2.6.2"`) on `checkpoint/colab-validation-20261223` (base `474ffdf`, CI `51923291296` **success** — 5 consecutive green runs; `main` untouched at `3515e5d`; zero GPU runs; zero cache deletions; locked videos untouched):

- **Fixed independent review defects**:
  - `src/evaluation/fixed_reprojection.py`: frozen raw-detection observation set per room (`room_01=102`, `room_02=172`, `friend_bedroom_01=143`) — eliminates denominator shifts across all 5 versions (`Legacy | V2.5 | V2.6 | V2.6.1 | V2.6.2`).
  - `src/object_relations.py::merge_overlapping_same_wall_storage_v262`: fixed `Cabinet_02 → Cabinet_04` regression (`f02:d04 0.4726→0.8169`, `f03:d02 0.3379→0.8033`, `f15:d05 0.2897→0.7715`; common-obs `V2.6.1→V2.6.2` `n=57` `0.4657→0.4884`, **`+0.0227`**; `V2.6→V2.6.2` `46/47` identical, sole diff `f02:d12` `tv→mirror`).
  - `src/scene_reconstructor.py`: demotes `ambiguous_sliding_wardrobe_suspected` doors out of active `walls[].openings` into `ambiguous_opening_candidates` (`friend_bedroom_01`: `doors 1→0`, `ambiguous_openings 1`).
  - `viewer/index.html` + `viewer/editor.mjs`: `getSceneIdentity()` / `loadExplicitPreset()` with hard identity assertions (fixes V2.6.1 fallback screenshot defect!), hides `adjacent_room` meshes in default single-room view (revealed via Ownership toggle), `v2_6_2_summary.json` probe.
  - `src/room_builder.py` & `src/texture_extractor.py`: thin framed reflective `mirror` (`depth <= 0.045 m`) + cosine-blended seamless bedcover tiling (zero colour bias).
  - `src/texture_cache.py` + `src/pipeline_runner.py`: atomic, SHA-256-verified derivative texture cache (**measured cold → warm**: `room_01 19.71→12.71 s` (`−35.5%`), `room_02 28.80→19.31 s` (`−33.0%`), `friend_bedroom_01 23.26→15.05 s` (`−35.3%`)!).
- **Verification**: `outputs/test_suite_u4ohahdx/receipt.json` exit `0` (**`351 passed, 2 skipped`** Python, **`21/21`** Node, **`6/6`** strict GLBs); `166/166` `colab_baseline_riwljr4z` input SHA-256 hashes verified matched (`phase0=75`, `room_02=154`, `sample_bedroom*=3` untouched).
- **Reports**: `docs/engine_v2_6_2_report.md`, `docs/evaluation_methodology.md`, `docs/visual_validation_report.md`, `docs/known_limitations.md`.

## 2026-12-26 - Deep engineering cleanup, logic/math audit & non-destructive cache safety (Antigravity)

Completed comprehensive non-destructive engineering cleanup & audit integrated into Engine V2.6.1 on `checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`; **zero caches/weights/inference/historical outputs deleted**):

- **P1/P2 bugs fixed**:
  - `viewer/index.html:1889`: fixed `ReferenceError: rebuildScene is not defined` inside save-migration confirmation handler (`save()` now renders + persists migrated v2 project + backup).
  - `src/scene_reconstructor.py`: replaced `O(P×O×D)` first-match observation lookup with `O(D)` `(frame_idx, raw_label)` pre-indexing ranked by `(score_diff, 3D_centroid_distance)` (fixes multi-instance box/elevation mismatches).
  - `src/triposr_runner.py`: replaced 3 silent `except Exception: pass` blocks with `except ImportError` + `RuntimeWarning` diagnostics.
- **Duplicate consolidation & hygiene**: consolidated 4 duplicate 2D box IoU implementations into `src/geometry_tolerances.py::box_iou_xyxy` (explicit zero-area & inverted-box guards); removed verified unused imports in `object_relations.py`, `opening_classification.py`, and `tests/test_engine_v2_6_1.py`.
- **Non-destructive cache safety (`tools/cache_audit.py`)**: dry-run-by-default audit utility with protected-path, symlink, and traversal guards; verified **`3/3` authorized inference caches healthy** (`0` missing, `0` corrupt, `0` digest mismatches, `0` deleted); reported `7` disposable dirs (`3.09 MB`) & `26` `webgl_*` dirs (`726.08 MB`) untouched.
- **Math & profiling**: `det(R)=1.000000`, `‖RᵀR−I‖∞=2.22e-16`, `area == signed_area` across all 3 real rooms; exact `Sim(3)` recovery; profiled `reconstruct_scene` (`5.8–6.6 s`, `396–427 MB` peak RAM) vs texture/GLB export (`~75–85 s`, `90%+` of wall-clock).
- **Reports**: `docs/engineering_cleanup_report.md`, `docs/code_logic_audit.md`, `docs/performance_optimization_report.md`, `docs/cache_management.md`.

## 2026-12-26 - Engine V2.6.1 + Studio verified across all 3 authorized rooms (Antigravity)

Implemented & verified opt-in **Engine V2.6.1** (`relation_policy="v2_6_1_clean"`, `engine_version="2.6.1"`) and Studio inspection/diagnostics on `checkpoint/colab-validation-20261223` (base `7f32225`; `main` untouched at `3515e5d`; zero GPU runs; `friend_bedroom_02.mp4` & `friend_full_house_01.mp4` kept locked):

- **Key root-cause fixes**:
  - `src/room_ownership.py`: pre-clamp ownership prevents cross-wall teleportation (`friend_bedroom_01` `Sink_01` & `Counter_01` were at raw `z=+1.34..1.54 m`, dragged `1.31..1.41 m` through `Wall_North` by legacy clamping; now preserved at `z=+1.449..1.469 m` as `adjacent_room`, `clamp_shift_m=0.0`).
  - `src/semantic_classification.py` (`apply_semantic_validation_v261`): explicit decision states; rejected `Appliance_02` (cross-height blanket + ceiling-fan `range hood` merge) and `Stove_01` (compound conflicting `range hood water purifier` floating at `1.82 m`) with full restore evidence; preserved genuine AC `Appliance_01` (`probable`); refined `Tv_01` `tv → mirror` (`attached_to="Cabinet_01"`); kept `Tv_02` `laptop` honest as `probable`.
  - `src/opening_classification.py`: flagged `friend_bedroom_01 Door_01` as `ambiguous_sliding_wardrobe_suspected (0.90)` vs `room_01 Door_02` `confirmed_door (0.00)` and `room_02 Door_01` `probable_door (0.00)`.
  - `src/object_relations.py`: `merge_overlapping_same_wall_storage_v261` (merged `Cabinet_02` → `Cabinet_04`, `0.152 m³`, preserving provenance) + `classify_scene_overlaps_v261` (`mirror_on_furniture`, `vertical_stack_supported`, `attached_component`, `uncertain_relationship_review`).
  - `src/room_builder.py` & `src/texture_extractor.py`: added reflective `"mirror"` PBR material and colour-independent `2×` native cap upscale penalty for crisp bedcovers (both maroon diamond and navy floral verified).
  - `viewer/editor.mjs` & `viewer/index.html`: ownership/support/restore controls, semantic provenance readout, 7 optional diagnostic overlays (default OFF), rejected-candidate ghost boxes + restore buttons, honest `"unknown"` engine badge fallback, `v2_6_1_summary.json` discovery.
- **Uniform 4-way benchmark (`room_01`, `room_02`, `friend_bedroom_01`, identical strict 1-to-1 eval)**: zero regressions on `room_01` (`14.8516 m²`, `6W/2D/0Win/6P`, `0` prob overlaps) and `room_02` (`22.9862 m²`, `6W/1D/1Win/15P`, `0` prob overlaps, `+0/-0/~0` vs V2.6); `friend_bedroom_01` problematic overlaps **`7 → 0`** (`7 → 3` under unmodified legacy eval), non-mirror overlap vol `0.5965 → 0.0863 m³`, `cErr 0.1087 → 0.0776` (`52/103 → 45/98`, denominator shift disclosed).
- **Verification**: `outputs/test_suite_2s3_a9p5/receipt.json` exit `0` (**`342 passed, 2 skipped`** Python, **`21/21`** Node, **`6/6`** strict GLBs), offline Chromium (`outputs/webgl_iroer8ju`, exit `0`), Unity static `3/3`, Playwright **`21` shots / `0` errors / `0` failed reqs**, privacy scan `0 flagged`, `166/166` `colab_baseline_riwljr4z` input SHA-256 hashes verified matched (`phase0=75`, `room_02=154` untouched).
- **Review packages (local, gitignored)**: `outputs/review/engine_v2_6_1_lightweight_review.zip` (`2.32 MB`, `92` entries, CRC OK) & `outputs/review/engine_v2_6_1_complete_review/` (`210` checksummed files). Report: `docs/engine_v2_6_1_report.md`.

## 2026-12-26 - Real free T4 external validation (unseen house development room 1) (Antigravity)

Completed the **single authorized free Tesla T4 Colab run** (`fe291902417341979592afdba0507ae4`, `balance=0.0`, `allow_downloads=false`, Drive privacy verified **owner-only**, runtime auto-terminated, `94ad146` CI **success**) on the external development bedroom clip (`iPhone 15 Pro`, `1080×1920`, `59.99 fps`, `33.32 s`, mirror + attached bathroom doorway; `friend_bedroom_02` stays **locked**, `friend_full_house_01` stays **deferred**):

- **GPU timings & VRAM**: `selection` `89.95 s`, `vggt` `82.37 s` (`9.75 GB` alloc / `13.96 GB` res), `dino` `36.66 s` (`287→248`), `sam` `16.24 s` (`16/16` masks).
- **Mirror depth robustness (`8/8`)**: `depth_ratio_mirror_vs_wall = 0.966..1.025` (**`0`** virtual-depth spikes behind mirrors).
- **Legacy → V2.5/V2.6 (identical real T4 predictions)**: `10 walls (13.53 m²)` leaking bathroom tail → **`4 walls (13.01 m²)`** clean rectangle; `Tv_02` refined **`tv → laptop`**; **`Bed_01` zero-blue maroon/beige geometric bedspread** cleanly recovered via colour-independent `k=2` clustering; `Sink_01 × Counter_01` classified `embedded_sink_in_counter`.
- **1-to-1 vs greedy matching (same geometry)**: `multi_assigned: 17 → 0`, `uniq: 62 → 64`, `mean IoU: 0.4408 → 0.4976 (+5.68 pp)`, `center err: 0.1118 → 0.1040`.
- **Honest defects found**: `overlaps_problematic 5 → 7`, `Stove_01` (`y=1.819 m` pink plush toy labeled `range hood`), `Appliance_02` (curtain over bed), `Door_01` (sliding wardrobe), real bathroom door blocked by `6.15 cm` `Wardrobe_01`, bathroom fixtures `Counter_01/Sink_01` outside pruned 4-wall room.
- **Report**: `docs/external_dataset_validation_report.md`.

## 2026-12-25 - Engine V2.6, external dataset prep & V3.0 multi-room foundation (Antigravity)

Built & CPU-verified opt-in **Engine V2.6** (`relation_policy="v2_6_clean"`), **external dataset registration/isolation**, dataset-driven **Colab batch automation**, and experimental **Engine V3.0 multi-room foundation** on `checkpoint/colab-validation-20261223` (`5213e00` CI **success**; `main` untouched at `3515e5d`):

1. **External Dataset Discovery & Isolation (`src/dataset_registry.py`)**: located `My Drive/Walk2World/Walk2World_External_Test_01/` (`friend_bedroom_01.mp4` development, `friend_bedroom_02.mp4` **locked** reserved holdout, `friend_full_house_01.mp4` **deferred** multi-room). Cross-device inspection confirmed `1080×1920`, `59.99 fps`, `yuvj420p`, `24 mm f/1.78`, `rotation_deg=270` header decoded upright portrait `1920×1080` by OpenCV `ORIENT_AUTO=1.0` (`sharpness=472.77`, `weak_overlap=13/23`).
2. **Engine V2.6 Strict 1-to-1 Reprojection (`src/reprojection.py`)**: eliminated V2.5 greedy multi-entity stealing (`room_02` `multi_assigned: 11 → 0`, `Sink_01` no longer steals `water purifier`, `unique_matched: 65 → 66/162`, `mean IoU: 0.4354 → 0.4675`, `center err: 0.0875 → 0.0712`, `ambiguous_candidates=33`).
3. **Coordinate Round-Trip Audit (`tests/test_coordinate_roundtrip.py`)**: automated `world_m ↔ raw_vggt`, portrait `crop`/`pad`/`stretch`, and near-plane clipping tests.
4. **Informative Walkthrough Viewpoint Scoring (`viewer/editor.mjs`)**: `scoreWalkthroughViewpoint` scores visible furniture + openings + open sightline instead of bare wall distance (20th JS test added).
5. **Dataset-Driven Colab Prep (`tools/run_colab_tests.py`, `tools/colab_job.py`)**: added `--videos-dir`, `--drive-videos-subpath`, and `plan_temporal_windows`; Colab CLI verified idle/free (**no cloud write or GPU run executed yet pending explicit user approval**).
6. **Experimental Engine V3.0 Multi-Room Foundation (`src/multi_room.py`, `tests/test_multi_room_v3.py`)**: Umeyama `Sim(3)` overlapping-window alignment, trajectory cut/drift segmentation, room-revisit loop closure, opposite-side shared doorway association, and Unity-compatible `export_house_bundle`.
7. **Final verification (`outputs/test_suite_rqdd0ds6/receipt.json`, exit `0`)**: Python **`333 passed, 2 skipped`** (`90.91 s`), Node **`20/20`** (`321.3 ms`), `6/6` strict GLB exports, offline Chromium (`outputs/webgl_15hidp49`, exit `0`), Playwright kitchen walkthrough framing verified (`camera_clear=true`, `4.2 m` framing slab/sink/cupboards/fridge/microwave/shelf!), **`231/231` original hashes**, `review_changes` **`19 changed, 0 flagged`**. Report: `docs/engine_v2_6_and_external_prep_report.md`.

## 2026-12-25 - Engine V2.5 verified: Structural decomposition, furniture completion, colour-independent fabric clustering & CI fix (Antigravity)

Completed & verified opt-in Reconstruction Engine V2.5 (`relation_policy="v2_5_clean"`) on
`checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`; `231/231` archived hashes preserved):

1. **Structural Decomposition (`src/structural_decomposition.py`)**: splits bimodal compound counter+shelf (`room_02` `Counter_04` → `0.947 m` lower counter + `0.40 m` air gap + `Counter_04_Shelf_01` at `1.413 m`, `conf=0.902`), protecting unimodal tall solid furniture. `room_02` `invalid_appliance_interpenetration`: **`2 → 0`**.
2. **Occlusion-Aware Furniture Completion & Wall Contact (`src/object_completion.py`)**: robust multi-view `p15/p85` envelope with free-space veto & **per-axis edge clamping** (`room_01` `Bed_01` `1.292×0.613×1.313 m → 1.535×0.613×1.620 m`, `Wall_02` gap `0.247 m → 0.032 m`, `overlaps_problematic=0`).
3. **Colour-Independent Material-Aware Fabric Selection (`src/texture_extractor.py`)**: removed V2.4 blue hue tier; texture-first `k=2` LAB + Laplacian clustering with `21×21` close and median-Laplacian homogeneity recovers crisp patterned floral `Bed_01_bedcover_albedo.png` (`frame_006.jpg`, homogeneity `0.98`, zero brown wood bleed, zero hue bias).
4. **CI Reliability Fix (`tests/test_studio_editor.mjs`)**: guarded gitignored `outputs/room_02/scene_manifest.json` with `existsSync(...)` to fix `ac60256` step 7 failure.
5. **Reprojection & Visual Verification**: `room_01` `32/88` (`36.36%` cov, `IoU=0.5496`, `unmatched=[]`); `room_02` `65/162` (`40.12%` cov, `79` proj, `unmatched=[]`); Playwright **`11/11` passed** (`0` errors); Package A (`11.93 MB`, `40` unique entries) & Package B (`44` checksummed files) verified.
6. **Final verification (`outputs/test_suite_96fcxru3/receipt.json`, exit `0`)**: Python **`323 passed, 2 skipped`** (`55.96 s`), Node **`19/19`** (`196.1 ms`), `6/6` strict GLB exports (`21.035 s`), offline Chromium (`outputs/webgl_avs8fcm9`, exit `0`), **`231/231` original hashes**, `review_changes` **`0 flagged`**. Report: `docs/engine_v2_5_report.md`.

## 2026-12-25 - Engine V2.4 verified: Walkthrough spawn fix, blue bedsheet recovery, Microwave_01 fix, honest support audit & dual verified packages (Antigravity)

Completed & verified opt-in Reconstruction Engine V2.4 on
`checkpoint/colab-validation-20261223` (`a02a871` CI **success**; `main` untouched at `3515e5d`):

1. **P0 Walkthrough Camera & Visual Testing (`viewer/editor.mjs`, `viewer/index.html`)**:
   - Fixed L-shaped `room_02` walkthrough spawn landing inside `Wall_02` (naive
     vertex-average centroid + `walkYaw=0`). Added `selectWalkthroughSpawn`,
     `measureForwardSightline` (8-yaw raymarch), and `window.__walk2worldDebug`.
2. **P0 Blue Floral Bedsheet Recovery (`src/texture_extractor.py`)**:
   - Fixed `frame_008` brown footboard overwriting `frame_007` blue bedsheet
     via strict fabric tier priority (`cool/blue > non-warm-wood > fallback`).
3. **P0 `Microwave_01` Floating Fix & Honest Physical Support (`src/scene_reconstructor.py`, `src/object_relations.py`)**:
   - Guarded all countertop fixtures against tall-shelf jumps (`>1.25 m`,
     `>0.25 m` delta): `room_02` `unmatched_entities` dropped to **`[]`**.
   - Split `supported_appliance` into `resting_on_counter`,
     `embedded_sink_in_counter`, `partially_embedded_appliance_review`, and
     `invalid_appliance_interpenetration` (`room_02` honestly reports `2`
     problematic + `1` review instead of masking `Appliance_01`/`Microwave_01`
     inside tall `Counter_04`).
4. **P1 70/30 Held-Out PnP Validation & Exact Reprojection Pair-Diff (`src/reprojection.py`)**:
   - Added 70/30 fit/validation split, rotation validity, `>=85%` positive-depth
     check, `unique_matched_detections` vs `matched_projections`, `p90` error,
     `observation_key`, and `compare_reprojection_reports`.
   - `room_02`: **`common=42` `0.4014 → 0.5142` IoU**, **`61/162` unique (`75` proj)**, `unmatched=[]`.
   - `room_01`: **`13`** 70/30-validated poses repaired, **`31/88` (`35.23%`)**, `new=28` `IoU=0.6004`, `unmatched=[]`.
   - Early PnP A/B (`room_01`): geometry identical (`repair=False/True`), confirming PnP repairs camera/reprojection consistency rather than `world_points`.
5. **Dual Verified Packages**: Package A (`engine_v2_4_lightweight_review_20261225.zip`,
   `11.89 MB`, `44` unique entries, `0` duplicates, `0` broken links) & Package B
   (`engine_v2_4_complete_review_20261225/`, `46` checksummed files, `0` broken
   links). Report: `docs/engine_v2_4_report.md`.
6. **Final verification (`outputs/test_suite_l5i9jics/receipt.json`, exit `0`)**:
   Python **`320 passed, 2 skipped`** (`57.16 s`), Node **`19/19`** (`186.2 ms`),
   `6/6` strict GLB exports (`21.383 s`), scene-aware Playwright walkthrough
   audit **`11/11` passed** (`0` errors), offline Chromium
   (`outputs/webgl_r1kgftgn`, exit `0`, `17 s`), **`231/231` original hashes**.

## 2026-12-25 - Engine V2.3 verified: PnP pose repair, laptop semantics, split-storage dedup, guarded counter continuity & Studio migration (Antigravity)

Completed & verified opt-in Reconstruction Engine V2.3 on
`checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`; legacy
defaults & all `231` archived artifacts preserved):

1. **P0 Camera Pose Self-Consistency & Multi-View Reprojection (`src/reprojection.py`, `src/multiview_refinement.py`)**:
   - Discovered VGGT `pose_head` (`extrinsic`) diverged from `world_points` by
     `11.5°–50.3°` (`142–523 px`) on frames `02–11` of `room_01` (vs clean
     `0.18°–2.07°` on `room_02`).
   - Added `audit_and_repair_camera_poses` (PnP RANSAC repair when divergent),
     true 3D near-plane (`z=0.05`) edge clipping, full coverage/per-class/
     per-frame metrics, `cv2.clipLine` overlays, and opt-in bounded
     `refine_props_multiview` with strict no-regression guard.
   - **`room_01`**: `14/16` poses repaired; reprojection matches **`5 → 34`**
     (`6.41% → 38.64%` coverage); mean IoU **`0.3746 → 0.5777` (`0.6066` post-ref)**;
     `door=0.7398`, `bed=0.7304`, `wardrobe=0.6702`, `center err 9.13% → 5.45%`.
   - **`room_02`**: `1/16` pose repaired; matches **`44 → 71`**
     (`28.57% → 35.19%`); mean IoU **`0.3968 → 0.4497` (`0.4663` post-ref)**.
2. **P0 Bedroom Overlap Resolution & Context-Aware Semantics (`src/object_relations.py`, `src/semantic_classification.py`, `src/asset_library.py`, `src/room_builder.py`)**:
   - Added `analyze_split_storage_duplicates` & `grazing_contact_review`;
     merged mirrored `Wardrobe_01 × Refrigerator_01` losslessly (`room_01`
     problematic overlaps **`3 → 0`**, `1` grazing contact retained).
   - Stopped flattening raw multi-view `'laptop'` detections into `"tv"` via
     context-aware classification: `Tv_01` refined **`tv → laptop`** (`kenney/laptop`
     mapped & mattress-seated); `Appliance_01` (unlikely low-elevation range
     hood), `Desk_01`, and `Wardrobe_01` flagged `manual_review_required`.
3. **P0 Generalizable Kitchen Counter Continuity & Studio Migration (`src/scene_reconstructor.py`, `viewer/project.mjs`, `viewer/index.html`)**:
   - Added opt-in `relation_policy="v2_3_clean"` & `_connect_collinear_counters_v23`
     (depth/height/wall alignment, contradictory appliance/door/tall-cabinet
     blocking, under-counter base-cabinet support, merge confidence `0.675`,
     reversible `merged_counter_segments`). Kitchen `room_02` stays at **`0`**
     problematic overlaps (`6W/1D/1W/14P`).
   - Added `planSaveMigration` / `applySaveMigration`, Studio migration preview
     & backup UI, Engine V2.3 auto-discovery (`?room=sample` guarded), and
     dynamic `Laptop` label display.
   - Fixed `src/evaluation/metrics.py::object_metrics` dimension-only `None` height handling.
4. **Docs**: `docs/engine_v2_3_report.md`.
5. **Final frozen verification (`outputs/test_suite_w9c53yvj/receipt.json`, exit `0`)**:
   Python **`316 passed, 2 skipped`** (`91.00 s`), Node **`18/18`** (`160.3 ms`),
   `6/6` strict GLB exports (`24.855 s`), offline Chromium
   (`outputs/webgl_uqmv65vc`, exit `0`, `21 s`), **`231/231` original SHA-256
   hashes matched, `0` mismatched**.
   Local review package: `outputs/engine_v2_3_review_package_20261225/`
   (`86` checksummed files, `17` Playwright WebGL shots, `review_lightweight.zip`
   = `14.0 MB`).

Exact next task: verify GitHub Actions CI after push; authorize optional metric
depth weights or unseen public dataset evaluation; record continuous multi-room
walkthrough video; Unity 6 Editor runtime tests when installed.

## 2026-12-25 - Engine V2.2 verified: Kitchen overlap cleanup, counter continuity, PBR roughness fix, Studio version selector, reprojection & `310/2` suite (Antigravity)

Built, visually verified in live WebGL Studio, and passed full regression on
`checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`; legacy
defaults preserved):

1. **P0 Studio Version Selector & UI/Cache Fixes (`viewer/index.html`)**:
   - Commit `09afab0`: eliminated stale browser GLB disk-cache mismatch by
     fetching preset GLBs with `cache: "no-store"` (fixing `"GLB and room
     manifest disagree"` on Room 1 / Greybox).
   - Added live **Reconstruction Version Selector** (`#engineVersionSelect`)
     and **Engine Version Badge** (`#versionBadge`) distinguishing Archived
     (`phase0`/`room_02`) from **Engine V2.2** exports (`outputs/engine_v2_2_20261225/`).
   - Separated `Add Copy from Room` (`#templates`) below the inspector so the
     template dropdown never sits above the selected object readout.
   - Preserved incompatible `localStorage` saves under `:incompatible_backup`
     with a **Download Incompatible Save** recovery button.
2. **P0 Kitchen Reconstruction & Overlap Elimination (`src/object_relations.py`, `src/scene_reconstructor.py`)**:
   - Added `analyze_upper_cabinet_duplicates`, `classify_scene_overlaps`, and
     `audit_entrance_orientation` plus opt-in `relation_policy="v2_2_clean"`
     and `_connect_collinear_counters`.
   - **`room_02` kitchen (Engine V2.2)**: **`0` problematic overlaps** (down
     from `2` archived / `1` V2.1), duplicate upper cupboard
     `Cabinet_03 × Cabinet_06` merged losslessly, fragmented window-wall slab
     unified into a continuous L-shaped countertop, **`6W / 1D / 1W / 14P`**.
   - **`room_01` bedroom (Engine V2.2)**: `14.85 m²`, `6W / 2D / 0W / 7P`,
     `Desk_01 × Counter_01` merged losslessly (`alternative_semantic_labels`
     preserved).
3. **P1 PBR Material Realism, Lighting & Reprojection (`src/texture_extractor.py`, `src/reprojection.py`)**:
   - Fixed speckled granite specular fireflies by smoothing luminance before
     roughness modulation and clamping per-surface physical roughness bands
     (`counter`/`stone`: `0.48..0.77`). Upgraded Studio shadows (`2048×2048`
     PCFSoft, `radius=2.5`, `environmentIntensity=0.50`, `exposure=0.96`).
   - Added generalized multi-view reprojection evaluator (`room_02`: `44`
     matched projections, `mean IoU=0.3968`, `center err=5.72%`; `room_01`:
     `5` matched, `mean IoU=0.3746`, `center err=9.13%`).
4. **Verification**:
   - Full suite (`outputs/test_suite_0vha8s53/receipt.json`, exit `0`): Python
     **`310 passed, 2 skipped`** (`157.14 s`), Node **`17/17`** (`427.8 ms`),
     `6/6` strict GLB exports (`62.37 s`).
   - Live WebGL Studio screenshots visually inspected: overlapping upper
     cupboard removed, continuous granite slab unified, specular glare gone,
     version badge live, `0` console errors, `0` failed requests.
   - Local interactive review package (`outputs/engine_v2_2_review_package_20261225`,
     gitignored): `34` checksummed files with `START_REVIEW.bat`, `README.txt`,
     GLBs, audits, and `review_lightweight.zip` (`218.0 KB`).
   - Original artifacts: **`231/231` SHA-256 matched, `0` mismatched**.
   - Report: `docs/engine_v2_2_report.md`.

Exact next task: verify GitHub Actions CI after push; review remaining 3
mirror-adjacent bedroom corner overlaps (`Appliance_01`, `Refrigerator_01`,
`Wardrobe_01`) and semantic reclassification UX (`Tv_01` laptop, `Desk_01`
covered mini-fridge); authorize optional metric depth weights or public dataset
subset; Unity 6 Editor runtime tests when installed.

## 2026-12-25 - Engine V2.1 verified: Portal anchoring, visibility-aware bounds, 24-scenario suite, 36-combo factorial & `304/2` suite (Antigravity)

Completed & verified opt-in Reconstruction Engine V2.1 on
`checkpoint/colab-validation-20261223` (`origin` verified at `3118b13`;
`main` untouched at `3515e5d`; legacy defaults preserved):

1. **Doorway portal anchoring (`src/portal_anchoring.py`, opt-in `boundary_policy="v2_1_portal_anchored"`)**:
   separates opening recovery from floor-polygon expansion via 4 explicit
   hypotheses (`A_retracted_room_wall`, `B_recessed_alcove`,
   `C_connecting_hallway`, `D_unreliable_candidate`). Recovers **`2/2` legitimate
   `room_01` doors** (`Door_01` scored **`0.9348`** on `Wall_03`, `0.715 m` out,
   `thickness=5.9 cm`, `normal_align=1.000`, `158,008` coplanar wall pts,
   `2/2` clean interior rays) while preserving compact **`14.85 m²`** V2 floor
   (`6` walls, zero hallway leakage). `room_02` kitchen stays `6W / 1D / 1W / 17P`
   with `0` false anchors.
2. **Visibility-aware furniture extent estimation (`src/observation_bounds.py`, opt-in `prop_bounds_policy="visibility_aware"`)**:
   weights observations by border clipping, 3D spatial coverage, detector score,
   and frame count (density-invariant). Cuts synthetic `dense_partial_bed_bias`
   shrinkage drift **`0.062 m → 0.004 m`** (`pooled` vs `visibility_aware`),
   beats legacy and V2 on object dims in all 3 splits of the 24-scenario suite,
   and reduces local-only bedroom bed L/W/H relative errors (zero GT in Git).
3. **Sloped ceiling, window diagnostics, dimension audit, capture/profile wiring, multi-room & CLI workflow**:
   `src/ceiling_estimation.py` (sloped-ceiling normal consensus + kitchen
   `3.083 m → 2.692 m` root-cause trace), `src/opening_evidence.py`
   (`diagnose_window_evidence`), `src/evaluation/metrics.py`
   (`audit_room_dimension_definitions`), `src/evaluation/production_path_suite.py`
   (24 scenarios, 3 splits, `96` runs / `0` critical errors), `src/multi_room.py`
   (shared-wall dedup, exterior doors, combined export), `tools/tester_app.py`
   (capture assistant + profile dropdown), `tools/run_new_video.py`.
4. **Verification**:
   - Full suite (`outputs/test_suite_1zi1gw63/receipt.json`, exit `0`): Python
     **`304 passed, 2 skipped`** (`127.35 s`), Node **`17 passed`** (`244 ms`),
     `6/6` strict GLB exports (`31.9 s`).
   - Offline Chromium Studio (`outputs/webgl_obp_4_oh`, exit `0`).
   - Original artifacts: **`231/231` SHA-256 matched, `0` mismatched**.
   - Local interactive review package (`outputs/engine_v2_1_review_package_20261225`,
     gitignored): `167` checksummed files + 3-mode GLBs + SVG floor-plan overlays.
   - Reports: `docs/engine_v2_1_report.md` and 5 focused reports.

Exact next task: verify GitHub Actions CI after push; authorize optional real
metric depth model (Depth Pro / UniDepth) or held-out ARKitScenes/Structured3D
subset if desired; record real continuous multi-room walkthrough video; Unity 6
Editor runtime tests when installed.

## 2026-12-25 - Engine V2 verified (CI 51762182053 passed): Plane-filtered ceiling, boundary v2, production-path synthetic point-cloud bench & controlled ablations (Antigravity)

GitHub Actions CI `51762182053` (`af9e084`) **completed / success** (4th
consecutive green run). Completed & verified opt-in production reconstruction
improvements on `checkpoint/colab-validation-20261223` (`main` untouched at
`3515e5d`; legacy defaults preserved):

1. **Root-cause forensics (`outputs/engine_v2_forensics_20261225/`)**:
   - **Boundary elongation**: `room_01` sparse `cams=[]` hallway cell `(0,2)`
     (`occ=0.347`, `flr=0.12`) had been promoted by `evidence_aware` opening-ray
     logic; by contrast, `room_02`'s real camera-free corner `(0,1)` has
     `occ=0.738`, `flr=0.43`.
   - **Ceiling underestimation**: per-mask median pooling mixed tilted/
     wall-contaminated ceiling masks (`1.91 m` medians) with flat horizontal
     ceiling planes (`2.48–2.55 m` p90).
   - **Dense close-up furniture bias**: 2 of 7 `Bed_01` views held `50.3%` of
     all bed points (`44,470 / 88,359`), hijacking pooled `p05..p95` quantiles.
2. **Production code added (opt-in)**:
   - `src/ceiling_estimation.py` (`ceiling_policy="plane_filtered"`): per-frame
     SVD plane fitting + `|n_y| >= 0.85` horizontality filter before
     upper-consensus ceiling estimation.
   - `src/boundary_estimation.py` (`boundary_policy="v2_doorway_aware"`):
     corroborated floor/occupancy requirement (`occ >= 0.50` or `flr >= 0.22`)
     for camera-free core cells; disables promoting sparse `cams=[]` opening-ray
     hallway cells into floor polygons.
   - `src/evaluation/production_path_bench.py`: executes real
     `reconstruct_scene(...)` on synthetic `vggt_out.npz` / `masks.npz` /
     `detections.json` (`clean_room`, `tilted_ceiling_masks`,
     `dense_partial_bed_bias`, `outlier_camera`).
3. **Controlled ablation (`docs/engine_v2_ablation_report.md`,
   `outputs/engine_v2_ablation_20261225/public_ablation.json`)**:
   - Production-path synthetic point clouds: `ceiling_policy="plane_filtered"`
     cut ceiling error **`~44%`** (`6.70% → 3.74%`) across all 4 scenarios with
     `0` critical errors.
   - `room_02` kitchen regression: retained all `6` walls, `1` door, `1` window,
     `17` props, `0` critical errors (`ceiling_v2`: `3.083 m → 2.692 m`).
   - Local-only private eval (`outputs/private_eval_reports/`, strictly
     gitignored): `combined_v2` substantially cut room length elongation error,
     improved ceiling error, and reduced bed W/L/H truncation errors via
     `equal_frame` bounds; honest trade-off noted (`2 → 1` doors when outer
     wall retracts past the entrance point cluster).

Verification (clean frozen-tree single-run receipt):
- **`outputs/test_suite_eje_klzr/receipt.json` (exit `0`)**: Python
  **`294 passed, 2 skipped`** (`114.96 s`, process `118.268 s`), Node
  **`17 passed`** (`384.68 ms`, process `0.579 s`), `6/6` strict saved-GLB
  exports (`58.394 s`).
- Original artifacts: **`231/231` SHA-256 matched, `0` mismatched**.
- Privacy review (`python -m tools.review_changes`): `0` flagged.

Exact next task: verify CI on push; decouple **doorway portal anchoring** from
floor-cell promotion so `v2_doorway_aware` retains both supported doors without
elongating the outer wall; evaluate authorized free-T4 **UniDepth V2 / Depth Pro**
or **ARKitScenes / Structured3D** subset only after user approves exact model/
dataset name, size, license, and storage requirements.

## 2026-12-25 - Continuation from e7efd3c verified (CI 51760460676 passed): Failure taxonomy, private eval harness (local only), capture assistant, selection v2, metric depth interface, LOO calibration, multi-room foundation & processing profiles (Antigravity)

GitHub Actions CI `51760460676` (`e7efd3c`) **completed / success** (including
`--offline` Chromium Studio + `test_studio_editor.mjs`).

Completed & verified on `checkpoint/colab-validation-20261223` (`main` untouched
at `3515e5d`):
1. **Failure taxonomy & Mode B vs C analysis (Phases 2 & 10)**: analyzed all
   `27/72` Mode A failures in `outputs/realistic_benchmark_20261225/failure_and_bc_analysis.json`.
   Top failure contributors: `low_boundary_iou` (`23/27`),
   `high_global_or_aniso_scale_error` (`22/27`), `misclassified_object` (`18/27`),
   `wall_angle_skew` (`16/27`), `duplicate_furniture` (`15/27`),
   `anisotropic_depth_distortion` (`14/27`), `missing_or_occluded_window`
   (`12/27`). Proved Mode C (`4.52%`) regressed vs Mode B (`3.66%`) on `29/72`
   scenes (`19` with `>5%` ref spread) due to **anisotropic distortion** when
   averaging horizontal length and vertical height references.
2. **Private physical evaluation (Phase 11, local gitignored only)**: stored
   user measurements in gitignored `private_eval/bedroom.private.json` and
   froze Mode A predictions *before* loading GT into
   `outputs/private_eval_reports/bedroom_private_eval_report.json` (zero
   private values committed to Git). Key qualitative finding: boundary
   over-extension along the room's longest axis (not global scale alone) and
   slightly underestimated ceiling crops drove the largest discrepancies; single
   unverified boundary-length calibration degrades global scale when boundary
   geometry is distorted.
3. **CPU capture quality assistant & adaptive selection v2 (Phases 3 & 4)**:
   added `src/capture_assistant.py` (`ready_for_reconstruction`,
   `usable_with_warnings`, `additional_capture_recommended`,
   `insufficient_evidence`, timeline + actionable tips, honest `unverified`
   semantic markers) and opt-in `best_sequence_v2` in `src/capture_motion.py`.
   Documented in `docs/capture_quality_report.md`.
4. **Metric depth provider interface & research audit (Phase 5)**: added
   `src/metric_depth.py` (`DisabledMetricDepthProvider`,
   `CachedNpzDepthProvider`, `align_metric_depth_to_raw_scale` with MAD
   outlier rejection; zero downloads) and `docs/metric_depth_integration.md`
   noting non-commercial weight licenses (AMLR / CC-BY-NC-4.0 / academic) for
   Depth Pro, UniDepth, and Metric3D v2.
5. **Leave-one-out multi-reference calibration (Phase 10)**: added
   `calibrate_with_leave_one_out` in `src/calibration.py` flagging outlier
   references and 2-ref non-majority conflicts using only observable agreement.
6. **Multi-room foundation (Phase 13) & processing profiles (Phase 15)**:
   added `src/multi_room.py` (`BuildingManifest`, adjacency graph, doorway
   camera-transition detector; `docs/multi_room_architecture.md`) and
   `src/processing_profiles.py` (`fast_preview`, `balanced`, `high_quality`).
7. **New tests**: `tests/test_capture_assistant.py`,
   `tests/test_metric_depth.py`, `tests/test_multi_room.py`,
   `tests/test_loo_and_profiles.py`.

Verification (clean frozen-tree single-run receipt):
- **`outputs/test_suite_knqbpgxi/receipt.json` (exit `0`)**: Python
  **`291 passed, 2 skipped`** (`87.45 s`, process `90.846 s`), Node
  **`17 passed`** (`362.73 ms`, process `0.518 s`), `6/6` strict saved-GLB
  exports (`57.926 s`).
- Original artifacts: **`231/231` SHA-256 matched, `0` mismatched**.
- Privacy review (`python -m tools.review_changes`): `0` flagged (`private_eval/`
  and `outputs/private_eval_reports/` strictly gitignored).

Exact next task: verify GitHub Actions CI after pushing; target **boundary
over-extension & ceiling-crop estimation** in `src/boundary_estimation.py` /
`src/scene_reconstructor.py` across both real cached rooms and production-path
synthetic point-cloud tests; authorize optional research-only UniDepth V2 /
Depth Pro T4 test or ARKitScenes/Structured3D held-out subset; Unity 6 runtime
tests when Editor is installed.

## 2026-12-25 - Continuation from 430b29e verified: Benchmark audit, 72-room realistic suite, 4-method scale audit, offline Studio, v2 GLB cutout export, real dataset adapters & multi-project workspace (Antigravity)

GitHub CI `51758019798` (`430b29e`) passed (`completed / success`). Completed
and verified all achievable offline CPU/browser milestones on
`checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`):

1. **Benchmark audit (`docs/benchmark_methodology_audit.md`)**: documented that
   the v1 28-room uniform-scale synthetic suite mathematically guaranteed `0%`
   Mode B/C error and conflated global scale drift with opening detection loss.
2. **Realistic independent-error synthetic suite
   (`src/evaluation/realistic_synthetic.py`, upgraded `src/evaluation/metrics.py`)**:
   72 rooms across `development` (16), `validation` (20), and
   `held_out_synthetic` (36) splits injecting anisotropic X/Y/Z distortion,
   wall-angle skew, missing/FP doors, occluded/missing windows, adjacent-room
   leakage/partial coverage, misclassifications, duplicates, mirror ghosts, and
   `±1.5%` tape-measure noise. Exact same imperfect reconstruction fed to Mode A,
   B, and C. Added category-aware object matching, mean/median/p90/max/failure-rate
   stats, and `by_archetype`/`by_room_size`/`by_capture_quality` breakdowns plus
   strict `evaluation_kind` segregation.
3. **Scale intelligence & uncertainty audit (`src/calibration.py`,
   `docs/automatic_scale_evaluation.md`)**: tagged all 11 priors
   `origin="heuristic_engineering_prior_unvalidated"`; added
   `build_scale_evidence_report`, `compare_scale_fusion_methods`
   (`weighted_median`, `huber_m_estimator`, `confidence_weighted_mean`,
   `multi_hypothesis_mode`), `evaluate_interval_coverage`, and explicit
   uncalibrated interval labels (`estimated_uncertainty_interval_uncalibrated`,
   `evidence_quality`). Finding: fusion methods disagree by only `3.49%`
   (`room_01`) / `0.84%` (`room_02`), while raw cue ranges span `28.2%` /
   `34.6%`. Held-out synthetic coverage: `36/36` (`100%`, mean width `48.0%` —
   conservative/over-covering). Updated Studio readout wording in
   `viewer/diagnostics.mjs`.
4. **Offline Studio (`viewer/vendor/three/`, `viewer/index.html`,
   `scripts/verify_studio.py --offline`, `docs/offline_studio_guide.md`,
   `.github/workflows/cpu.yml`)**: vendored pinned `three@0.169.0` minimal ES
   modules (7 files, `907 kB`, MIT `LICENSE.txt` preserved). Removed external
   CDN dependence completely. Verified real offline Playwright Chromium
   `151.0.7922.34` (`outputs/webgl_8yb05b35/evidence.json`, exit `0`):
   `offline_mode: true`, `blocked_external_requests: []`, `errors: []`,
   Greybox `2.09 s` / Realistic `2.32 s` / Stylized `3.61 s`, screenshot
   `sample_Realistic.png` visually inspected.
5. **Studio v2 backend GLB export (`tests/test_studio_v2_export.py`)**: verified
   end-to-end `run_project(..., studio_manifest=v2_envelope, playable=True)`
   exports all 3 GLBs (`room_scene.glb`, `room_realistic.glb`,
   `room_stylized.glb`), **cuts `Window_Manual_01` directly into `Wall_South`
   GLB mesh geometry** (`face count` strictly increases), adds glazing node,
   preserves semantic override + `original_ai_classification` + `parent_id`,
   classifies as Mode B, and produces `0` critical errors.
6. **Real dataset adapters, eval provenance & multi-project workspace**:
   implemented functional local-folder `ARKitScenesAdapter` &
   `Structured3DAdapter` (`src/evaluation/real_dataset_adapters.py`, zero
   downloads, strict RGB-only vs GT isolation),
   `src/evaluation/pipeline_eval.py` (explicit `evaluation_kind` provenance),
   and `src/project_workspace.py` (isolated multi-project manager with path
   containment and zero hardcoded room IDs). Added
   `docs/dataset_integration_guide.md`, `docs/real_world_validation_guide.md`,
   and `docs/reconstruction_limitations.md`.

Verification receipts:
- Full suite (`outputs/test_suite_ex5e2izk/receipt.json`): `282 passed, 1 failed`
  (trimesh node lookup in new test fixed -> `test_studio_v2_export.py` rerun
  `1/1 passed` in `19.46 s`, exit `0`; effective **`283 passed, 2 skipped`**),
  Node **`17 passed`** (`exit 0`), `6/6` strict saved-GLB exports (`exit 0`).
- Original artifacts: **`231/231` SHA-256 matched, `0` mismatched**.
- Privacy scan (`python -m tools.review_changes`): `32 changed or new paths. 0 flagged.`
- Private ground-truth note: no private measurement JSON files exist locally;
  ready to run immediately via `python -m src.evaluation.runner eval --gt <private.json>`.

Exact next task: verify GitHub Actions CI (including `--offline` Chromium test)
after pushing; run private bedroom evaluation when user places local
gitignored JSON measurement file; integrate metric depth model (when authorized)
or authorized held-out ARKitScenes/Structured3D subset; Unity 6 runtime tests
when Unity Editor is installed.

## 2026-12-25 - Generalization architecture, 3-mode separation, statistical scale fusion & benchmark framework verified (Antigravity)

Synchronized baseline on `checkpoint/colab-validation-20261223` at `4c60a04`
(up to date with `origin/checkpoint/colab-validation-20261223`; `main` untouched
at `3515e5d`). Core architectural principle permanently codified in `AGENTS.md`
and `docs/generalization_architecture.md`:
> "Walk2World must generalize to unseen environments. User-specific physical
> measurements are optional calibration inputs and independent evaluation
> references. They must never become hardcoded reconstruction assumptions."

Completed & verified:
1. **Docs & privacy hygiene**: added `docs/generalization_architecture.md`,
   `docs/public_datasets_evaluation.md` (verified official licensing/access/
   annotations for ScanNet/ScanNet++, ARKitScenes, Matterport3D, Replica,
   Hypersim, Structured3D — zero downloads), and added `private_eval/`,
   `ground_truth_private/`, `*.private.json`, `*.gt.json` to `.gitignore`.
2. **Strict 3-mode contract (`src/reconstruction_modes.py`)**: formalizes
   `mode_a_automatic` (video only), `mode_b_assisted` (1 optional measurement),
   and `mode_c_precision` (2+ optional measurements), with deterministic
   `classify_reconstruction_mode`, schema-valid `reconstruction_meta.mode_info`,
   and uniform scaling helpers. Fixed measurement ID regex compliance (`_`
   separator instead of `+`).
3. **Statistical multi-cue scale fusion (`src/calibration.py` + opt-in
   `scale_policy="statistical_fusion"` in `src/scene_reconstructor.py`)**:
   added `PRIOR_DISTRIBUTIONS` (population mean/std/p10/p90 across 11
   architectural/furniture families), `prior_scale_cue`,
   `estimate_statistical_scale_fusion` (inverse-variance weighting, correlated
   cue deduplication, MAD outliers, conflict flags, single-cue epistemic floor
   `>= 10%`, calibrated 90% confidence intervals, `confidence_level`, and
   `limitations`). Legacy default (`scale_policy="legacy"`) preserved.
4. **Reusable generalization benchmark framework (`src/evaluation/`)**:
   `metrics.py` (AbsRel, room dims, exact polygon area, boundary IoU/chamfer/
   Hausdorff, opening P/R/F1, object WHD/placement/class accuracy, collision/
   nav, runtime/memory, strict refusal to report Mode B/C as Mode A, segregated
   `(mode, dataset_split)` aggregation), `synthetic_rooms.py` (rectangular,
   L-shaped, open-plan, irregular, empty, cluttered, hinged/sliding doors,
   varied ceiling heights & oversized props), `dataset_adapters.py` (read-only
   registry + `PrivateMeasurementAdapter` + `PublicDatasetAdapterStub`), and
   `runner.py` CLI. Fixed polygon-area bug caught on non-rectangular rooms.
5. **Studio mode & uncertainty display (`viewer/diagnostics.mjs`,
   `viewer/index.html`)**: added `detectReconstructionMode` and
   `summarizeScaleUncertainty`, rendered in `#roomSummary`.

Verification (all genuine local CPU checks):
- Full suite (`outputs/test_suite_k4ujg_iu/receipt.json`, exit `0`): Python
  **`276 passed, 2 skipped`** (`153.34 s`, process `157.256 s`), Node
  **`17 passed`** (`226.65 ms`, process `0.338 s`), `6/6` strict saved-GLB
  exports passed (`32.381 s`).
- Original artifacts: **`231/231` SHA-256 hashes matched, `0` mismatched**.
- Synthetic Mode A/B/C benchmark (`outputs/generalization_baseline_20261225/synthetic_benchmark.json`,
  28 diverse rooms, simulated `scale_sigma=0.10`): Mode A `room_dim=6.97%`,
  `area=13.92%`, `iou=0.8667`, `opening_P/R=79.46%`; Mode B `room_dim=0.00%`,
  `area=0.00%`, `iou=1.000`, `opening_P/R=100%`; Mode C `room_dim=0.00%`,
  `area=0.001%`, `iou=0.99999`, `opening_P/R=100%` (`0` critical geometry
  errors across all modes).
- Cached CPU Mode A baseline (`outputs/generalization_baseline_20261225/cached_mode_a_comparison.json`,
  zero GT fed): `room_01` (`development`) `legacy=4.0357` vs
  `statistical_fusion=4.0160 m/u` (CI90 `3.162–4.870`, `±12.9%`, `low`,
  2 doors / 0 wins / 8 props); `room_02` (`regression`) `legacy=4.0315` vs
  `statistical_fusion=4.3308 m/u` (CI90 `3.507–5.154`, `±11.6%`, `low`,
  1 door / 1 win / 17 props).
- Privacy review (`python -m tools.review_changes`): `22 changed or new paths. 0 flagged.`
- Sandbox Chromium note: `python -m tools.dev webgl sample` failed only on
  `unpkg.com` `ERR_NAME_NOT_RESOLVED` (offline sandbox, no CDN access); inline
  module syntax verified separately via `node --check` and CI will run live
  Chromium with network access on push.

Exact next task: verify GitHub Actions CI (including live Chromium Studio test)
after pushing this commit; evaluate private held-out bedroom/kitchen tape
measurements strictly via `python -m src.evaluation.runner eval --gt <private.json>`
outside Git; optionally authorize a small ARKitScenes / Structured3D / ScanNet
held-out subset for real-world unseen-house accuracy measurement; backend GLB
re-export of Studio v2 `manual_created` cutouts; Unity 6 Editor runtime tests.

## 2026-12-25 - CI fix for Studio v2 envelopes (`fc99c19` follow-up) (Antigravity)

GitHub Actions run `51738111439` (`fc99c19`) passed Python and Node tests but
failed step 8 (`Test Studio in Chromium with the synthetic sample`). Root causes:
- `src/pipeline_runner.py` (`--studio-manifest`) expected raw v1 manifests
  rather than Studio v2 project envelopes (`walk2world_studio_project: true`,
  `schema_version: 2`). Now unwraps v2 envelopes and strips stale `gameplay`,
  `modes`, and `floorplan_diagram`.
- `scripts/verify_studio.py` expected pre-v2 status text and top-level
  `edit["studio"]`. Updated to accept v2 status strings and unwrap `edit["scene"]`.
- `viewer/editor.mjs` keeps `"Invalid Studio project file or different source
  room."` wording on malformed/empty JSON imports.
Verified locally: `python -m tools.dev webgl sample` passed (`outputs/webgl_8f7m5fj_`,
`complete: true`, `errors: []`, exported v2 envelope through `pipeline_runner`
to `exports/20261225_120212_5c5a117a`), Node `16/16` passed (`128 ms`),
`test_py_js_parity.py` + `test_manifest_validation.py` `54 passed, 1 skipped`.

## 2026-12-25 - Milestones E–K verified: Live cutouts, editor, walkthrough, v2 recovery & E2E (Antigravity)

Previous `ebd0087` passed GitHub CI `51736796850`. Implemented and wired
Milestones E–K across `viewer/editor.mjs`, `viewer/project.mjs`,
`viewer/index.html`, `tests/test_studio_editor.mjs`, and `tools/test_suite.py`:
- **Milestone E**: `m`/`cm`/`mm` unit conversion, drift-free multi-reference
  calibration queue with weighted-median preview & conflict/residual readout,
  Reset Scale to Base, and interactive 2-point 3D raycast measurement line.
- **Milestone F**: live 3D wall cutouts (`THREE.Shape` + `holes` +
  `ExtrudeGeometry` + window glazing) preserving untouched baked PBR walls,
  plus Edit/Remove controls for existing openings.
- **Milestone G**: nested parent-child rotation/scale propagation
  (`transformWithChildren`), semantic category override preserving
  `original_ai_classification`, and lossless duplicate merge UI (cleans
  orphaned `realistic_textures` entries).
- **Milestone H**: Flip Hinge / Flip Swing controls clearing stale
  `signed_angle_deg`, full-range orientation audit (`room_01` `Door_02`
  merged: `left/inward 23°` -> `right/inward 51°` -> `outward 90° clear
  0.299 m`; `room_02` `Door_01`: `left/inward 0.011 m` -> `outward 0.0621 m`),
  and collision-aware first-person Walkthrough (`WASD`, mouse look, `Q`/arrows,
  `E` toggles nearby door, `Esc` exits).
- **Milestone I**: v2 project envelope autosave, backward-compatible v1
  migration, 5-slot backup snapshot ring, duplicate export, Reset Original, and
  hardened `Project.restore` (fixed `Window_Manual_01` regex, opening overlap
  rejection, circular `parent_id` rejection).
- **Milestone J**: keyboard shortcuts (`Ctrl+Z`/`Ctrl+Y`/`W`/`E`/`R`/`Esc`) and
  in-place `Compare Original` / `Show Edited` toggle with HUD badge.
- **Milestone K Verification**:
  - Full suite (`outputs/test_suite_xpqugu6b/receipt.json`, exit `0`): Python
    **`265 passed, 2 skipped`** (`41.92 s`), Node **`16 passed`** (`140 ms`),
    6 strict saved-GLB exports passed (`21.438 s`).
  - Original artifacts: **`231/231` SHA-256 hashes matched, `0` mismatched**.
  - Playwright Chromium `151.0.7922.34` E2E (`outputs/e2e_studio_20261225/e2e_report_v2.json`,
    exit `0`): `console_errors: []`, `failed_requests: []`, full reload
    restored v2 edits (`Tv_01 · laptop`, `Window_Manual_01` cutout, merged
    `Counter_01` removed, `Door_02` flip `23° -> 90°`), kitchen reset stale
    diagnostics, 5 screenshots inspected (`1440×900` & `1280×720`).
- See `docs/studio_e2e_milestones_20261225.md`. Next: backend GLB re-export of
  Studio v2 `manual_created` cutouts & semantic overrides, physical room tape
  measurements, and Unity 6 Editor runtime verification when installed.

## 2026-12-25 - Milestone D verified: 10-gate Python/JS parity & sibling diagnostics (Antigravity)

Previous `b405905` passed GitHub CI `51733783946`. Aligned both Python
(`src/validation/quality_gates.py`) and Studio (`viewer/diagnostics.mjs`) to the
exact same **10 canonical gates** (adding `boundary_uncertainty` to Python and
`floor_area_drift` + `export_integrity` to Studio). Studio (`viewer/index.html`)
now auto-loads sibling `opening_diagnostics.json` and `scene_quality_report.json`
guarded by `request === sequence`, clearing stale diagnostics on room switches
or custom GLBs. Added automated parity test `tests/test_py_js_parity.py`.
Verified: `test_py_js_parity.py` + `test_generalization_suite.py` `11/11` passed
(`1.17 s`, exit `0`); `node --test tests/test_studio.mjs` `10/10` passed
(`143 ms`, exit `0`). Next: Milestones E–K.

## 2026-12-25 - Batch 4 started from b405905: Milestones D–K Studio & consistency push (Antigravity)

Verifying CI for `b405905` on `checkpoint/colab-validation-20261223` (`main`
untouched at `3515e5d`). Proceeding directly into Milestone D (auto-load sibling
`opening_diagnostics.json`, stale-diagnostic prevention, 9-gate Python-JS
parity), Milestone E (multi-reference + unit conversion + 2-point calibration
UI), Milestone F (live 3D wall cutouts + move/resize/remove openings), Milestone
G (nested parent-child + semantic reclassification + duplicate merge review),
Milestone H (hinge/swing editing + collision-aware walkthrough), Milestone I
(autosave/backup/recovery/versioning), Milestone J (shortcuts, comparison toggle,
UX), and Milestone K (full E2E Playwright + Python/Node/GLB/hash verification).
Legacy defaults stay preserved.

## 2026-12-25 - Milestone C (Phases 2–9, 16) verified: Reflection audit & Studio integration (Antigravity)

Previous `fc6f7d6` passed GitHub CI `51731806689`.
- **Phase 2 (`src/reflection_diagnostics.py`, `outputs/mirror_audit_20261225/`)**:
  audited bedroom cell `(1,1)` (`1.43 m2`, `0` cams, `0` flat-floor frames) —
  found **63.6%** non-mirror curved door-wall points (`frame_011`/`012`) +
  **36.4%** mirror-frame points (`frame_013`/`014`). Flags `(1,1)` as
  `uncertain_mirror_adjacent` (`auto_removed: false`) without penalizing
  kitchen `(0,1)` (5 flat-floor frames).
- **Phases 3–9 (`viewer/diagnostics.mjs`, `viewer/index.html`)**: integrated
  live Quality Gates Dashboard (8 gates, `All`/`Issues` filter, clickable
  entity links), Interactive Door Sweep Physics (`0°..90°` live 3D leaf slider +
  clearance/max-angle readout), Manual Opening Editor (bounds/overlap validation,
  `"manual_created"` provenance, undo/redo), Parent-Child Attach/Detach with
  propagated moves & cycle prevention, Hierarchy Search Filter (persistence fix
  after visual audit), and Bottom Status Strip.
- **Verification**:
  - Full suite (`outputs/test_suite_56t8xvwe/receipt.json`, exit `0`): Python
    **`263 passed, 2 skipped`** (62.24 s), Node **`10 passed`** (129 ms), 6 strict
    saved-GLB exports passed (21.127 s).
  - Original artifacts: **`231/231` SHA-256 hashes matched** (exit `0`).
  - Playwright Chromium `151.0.7922.34` E2E (`outputs/webgl_16yvadrm`):
    `complete: true`, `errors: []`; load times improved (`phase0` Realistic
    `1.857 s` vs `2.039 s`, `room_02` Realistic `2.510 s` vs `2.880 s`).
  - Interactive UI audit (`outputs/studio_ui_audit_20261225/`): `ERRORS: []`,
    all panels exercised and visually inspected at `1440×900` and `1280×720`.
- See `docs/mirror_studio_20261225.md`. Next: wire `opening_diagnostics.json`
  fetch into Studio so `occluded_window_review` and `boundary_uncertainty` show
  live diagnostics from exported folders, add multi-reference calibration UI
  rows, and integrate physical measurements when supplied.

## 2026-12-25 - Batch 3 started from fc6f7d6: Mirror reflection audit & Studio integration (Antigravity)

Synchronizing and verifying CI for `fc6f7d6` on
`checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`).
Scope across logical milestones: (1) Phase 2 general mirror/reflection-aware
diagnostics on bedroom cell `(1,1)` (`1.4301 m2`, `0` cameras, `41.88%` occ)
without room/cell hardcoding, comparing `room_01` and `room_02`; (2) Phases
3–9 modular Studio JS integration (`viewer/diagnostics.mjs` + `viewer/index.html`):
live quality-gates dashboard wired to actual manifest + optional `quality_gates`
/ `opening_diagnostics`, multi-reference calibration, manual window/door editor
with provenance + undo/redo, parent-child prop transforms, interactive full-range
door-swing slider with clearance readout, and save/recovery hardening;
(3) Phase 16 Playwright Chromium E2E verification across modes/workflows +
screenshots, full Python/Node/GLB regressions, `231/231` hash audit, and
continuous branch pushes. Legacy defaults stay preserved.

## 2026-12-25 - Milestone B (Phases 5–7, 9, 11, 12) verified (Antigravity)

Previous Milestone A commit `2dbf7fe` passed GitHub CI `51731271939`.
- **Phases 5 & 6 (`src/object_relations.py`)**: cross-category multi-label
  duplicate detection & lossless merge (`alternative_semantic_labels`) + structured
  physical support inference. On `room_01`: flags `Desk_01`/`Counter_01`
  (`IoU=0.8767`, `shared_frames=[2,9,10]`, `same_object_multi_label`) and links
  `Tv_01 -> Bed_01` (`vertical_gap=0.0`, `h_dist=0.0255 m`). On `room_02`: `[]`
  false duplicates; links `Appliance_02 -> Counter_03` (`0.027 m`) and wall-mounted
  upper cabinets/shelves.
- **Phase 7 (`src/validation/door_sweep.py`)**: full-range `1°` / `1%` door-swing
  collision analysis. Proves kitchen `Door_01` vs `Cabinet_01` has **`0` physical
  leaf collisions** across `0°..90°` (`min_clearance=0.011 m`, `buffer_warning_only`);
  bedroom `Door_01` entrance is **`clear`** (`90°`, `1.6675 m` clearance);
  `Door_02` hits `Desk_01` at `24°` (`20°` with duplicate `Counter_01`).
- **Phase 11 (`src/validation/quality_gates.py`)**: 9 non-suppressed quality
  gates (`passed | warning | failed | unverified | manual_review_required`).
  Results saved under `outputs/quality_gates_20261225.json`.
- **Phase 9 (`tests/test_generalization_suite.py`)**: deterministic synthetic
  fixtures (L-shape, leakage, multi-scale outliers, repeated same-class props,
  curtain-only hint, quality gates, sliding sweep, scale consistency).
- **Phase 12 (`tests/test_unity_package.py`)**: static CPU checks of Unity 6
  package metadata, `.asmdef` files, C# scripts, and `SceneManifestLoader.cs`
  contract fields (`schema_version`, `room_id`, `walls`, `openings`, `gameplay`,
  `colliders`, `spawn_xyz`, `modes`). No Unity runtime claim.
- Verified: full suite **`261 passed, 2 skipped`** (42.29 s), Node **`9 passed`**
  (119 ms), 6 strict saved-GLB exports passed; all exit `0`
  (`outputs/test_suite_2uczrsyq/receipt.json`). Privacy scan: 7 paths, 0 flagged.
- See `docs/relations_sweep_gates_20261225.md`. Next: Phase 8/10 Studio UI
  integration for reviewable window hints, multi-reference calibration, and
  quality-gate panel; incorporate physical measurements once provided.

## 2026-12-25 - Milestone A (Phases 2, 3, 4) verified: Scale/area factorial, multi-cue calibration & 2-door consistency (Antigravity)

Verified GitHub CI `51730215870` (`e91731b`) completed with `success`.
- **Phase 2 (`outputs/scale_area_audit_20261225/`)**: 2×2+2 controlled factorial
  proves `calib_legacy -> calib_ea` (`14.5060 -> 23.4183 m2`, `+61.44%`) has
  **`0.00 m2` scale contribution** — 100% comes from cells `(0,1)` (`+4.6072 m2`),
  `(0,2)` (`+2.8732 m2`), and `(1,1)` (`+1.4301 m2`). Comparing `fresh_ea` vs
  `calib_ea`: raw pre-scale area differs by only **`0.28%`** (`1.0524` vs
  `1.0494 u2`); metric scale ratio `4.7240 / 4.0357 = 1.1705x` causes **`+37.02%`**
  area difference. Point-cloud/boundary overlay generated.
- **Phase 3 (`src/calibration.py`)**: standalone weighted-median estimator with
  correlated-observation deduplication, MAD outlier flagging, conflict reporting,
  and multi-reference manual calibration (`calibrate_from_references`). 5 tests
  in `tests/test_calibration.py`.
- **Phase 4 (`src/scene_reconstructor.py`)**: traced missing east door in
  `fresh_ea` to `raw_w = 0.407 m < 0.45 m` (`frame_009:4`/`010:7` clipped at right
  image edge `x2 = 477/478 px`, `6 mm` from `Wall_07`). General border-clipped
  multi-view door check (`entrance_policy="evidence_aware"`) now recovers **2 doors
  in BOTH `fresh_ea` (`17.140 m2`) AND `calib_ea` (`23.418 m2`)**, while keeping
  `room_02` kitchen 100% invariant (`19.623 m2`, 1/1, 17 props).
- Verified: focused 32 passed (2.20 s); full suite `246 passed, 2 skipped`
  (40.78 s), Node `9 passed` (124 ms), 6 strict exports passed; all exit `0`
  (`outputs/test_suite_j83eknm5/receipt.json`). See
  `docs/scale_area_decomposition_20261225.md`.

## 2026-12-25 - Batch 2 started from e91731b: Scale/area decomposition, multi-cue calibration, support & collision (Antigravity)

Synchronizing and verifying CI `51730215870` for `e91731b` on
`checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`).
Scope across logical milestones: (1) Phase 2 controlled bedroom area/scale
decomposition (`boundary_policy` × `scale_policy`) with point-cloud/boundary
visual overlays; (2) Phase 3 multi-cue weighted-median scale estimation with
independent-object deduplication & uncertainty reporting; (3) Phase 4 root-cause
trace of why calibrated vs fresh `evidence_aware` yields 2 doors vs 1 door;
(4) Phase 5/6 semantic cross-category duplicate resolution (`Desk_01`/`Counter_01`,
`Tv_01` laptop on `Bed_01`, `Appliance_01`/`Wardrobe_01`) and structured support
relationships; (5) Phase 7 continuous/adaptive door-swing collision analysis
(exact first-collision angle, max angle, penetration depth); (6) Phase 8/10
Studio quality/window-review/calibration improvements verified in Chromium;
(7) Phase 9/11/12 synthetic generalization fixtures, automated regression quality
gates, and Unity package validation checks. Legacy defaults stay preserved.

## 2026-12-25 - Milestone 3: Furniture duplicate cleanup, 45° door-swing, scale propagation & Studio verified (Antigravity)

Completed Milestone 3 on `checkpoint/colab-validation-20261223`:
- Opt-in `entrance_policy="evidence_aware"` drops unanimous flat door-duplicate
  storage props after structural fitting and logs them in
  `opening_diagnostics.json["suppressed_door_duplicate_props"]`. On `room_01`,
  phantom `Wardrobe_02` (7.2 cm) is cleanly removed (`props: 8 -> 7`). On
  `room_02`, 0 props are suppressed (all 17 retained).
- Added `door_pose_at_fraction`, `partially_open` (`45°` / 50% slide) state, and
  `partial_leaf_intersections` to `src/validation/playability.py`. On `room_01`,
  `Door_01` (entrance) has `0` sweep/45° intersections and `0.232 m` open
  threshold reachability; `Door_02` hits `Desk_01`/`Counter_01` at both 45° and
  90°. On `room_02`, `Door_01` clears the 45° leaf (`partial_leaf_intersections: []`)
  and touches `Cabinet_01` only in the full 90° sweep buffer.
- `apply_target_room_dimensions` now fails closed (`ValueError`) on non-finite
  or `<= 0.5 m` targets; added `tests/test_scale_propagation.py` (3 tests) and
  `tests/test_walkability.py` (2 parameterized 45° tests).
- Verified: focused 39 passed (2.34 s, exit 0); full system `241 passed, 2 skipped`
  (43.15 s), Node `9 passed` (159 ms), 6 strict saved-GLB exports passed; all
  exit 0 (`outputs/test_suite_vcet4f4o/receipt.json`). Original hashes: `231/231`
  matched. Playwright Chromium `151.0.7922.34` Studio (`outputs/webgl_lyyaalis`):
  `complete: true`, `errors: []`, screenshots visually inspected for both rooms.
- Previous Milestone 2 commit `497f2d5` passed GitHub CI `51729499317`;
  Milestone 1 commit `7a96e25` passed CI `51728688818`.
- Unity Editor remains absent from PATH / standard Program Files paths.
- See `docs/scale_playability_20261225.md`. Next: user-provided physical room
  measurements to confirm bedroom scale (`1.918 m` median camera Y suggests
  ~20% overestimate at `scale=4.724`), manual confirmation of curtained window
  (`Wall_08`), bed/laptop/desk-counter semantics review, and Unity Editor run.

## 2026-12-25 - Milestone 3: Furniture duplicate cleanup, 45° door-swing & scale propagation started (Antigravity)

Milestone 2 committed and pushed as `497f2d5` (`7a96e25` CI `51728688818`
passed). Scope: (1) drop unanimous flat door-duplicate storage props (such as
phantom `Wardrobe_02` beside the recovered bedroom entrance) under opt-in
`entrance_policy="evidence_aware"`, recording them transparently; (2) add
`partially_open` (`45°` / 50% slide) door state checks to
`src/validation/playability.py`; (3) add scale/dimension propagation regression
tests (`tests/test_scale_propagation.py`) and complete physical-measurement
recommendations; (4) verify all 231 original artifact hashes and Studio check
if Playwright is available. Pending: tests, docs, commit and push.

## 2026-12-25 - Milestone 2: Both bedroom doors recovered (opt-in) & window hints verified (Antigravity)

Added multi-view architectural opening-ray borderline cell promotion in
`src/boundary_estimation.py`, flat door-vs-storage dominance safeguard
(`is_flat_door_duplicate_storage`, `allow_flat_door_duplicate`) and read-only
`curtained_window_hints` in `src/opening_evidence.py`, wired as opt-in
`entrance_policy="legacy" | "evidence_aware"` (default `"legacy"`) in
`src/scene_reconstructor.py`. Added 3 new regression tests across
`tests/test_boundary_estimation.py` and `tests/test_opening_evidence.py`.

Cached results (`outputs/entrance_recovery_20261225/comparison.json` and full
exports `outputs/evidence_aware_experiment_20261225/`):
- `room_01` calib variant + `evidence_aware`: **2 doors recovered** — entrance
  `Door_01` (`Wall_02`, `0.865×2.15 m`, directly reachable from spawn) AND
  secondary `Door_02` (`Wall_07`, `0.75×1.95 m`); `23.4183 m2`, outside cams
  `[15]`, reachable `3.668 -> 9.545 m2`, 0 critical / 8 warnings.
- `room_01` default (fresh GPU) + `evidence_aware`: `0 -> 1` door (`Door_01`
  entrance `0.75×2.048 m`), `14.9966 -> 17.1400 m2`, reachable `3.983 -> 5.714 m2`.
- `room_02` kitchen: 100% invariant (`19.6225 m2`, 6 walls, 1 door / 1 window,
  17 props, 0 outside cams, 0 outliers, 0 critical / 15 warnings).
- `curtained_window_hints` (read-only `manual_review_only`): accurately flags
  `room_01` `Wall_08` (`frame_009:0/7`, `frame_010:1/5`, sliver `frame_010:15`,
  sill `0.939 m`, top `1.929 m`) without inventing a wall cutout.
- Visual inspection of exported `floorplan_diagram.png` and `walkability_debug.png`
  confirmed straight reachable path from spawn to `Door_01` entrance and revealed
  phantom `Wardrobe_02` still remaining beside `Door_01`.

Verification: focused 33 passed (4.06 s, exit 0); full system `236 passed, 2 skipped`
(44.94 s), Node 9 passed (255 ms), six strict saved-GLB exports passed; all exit 0.
Receipt: `outputs/test_suite_huaimsqd/receipt.json`. Privacy scan: 9 paths, 0 flagged.
Milestone 1 commit `7a96e25` pushed; CI `51728688818` running/verified next.
See `docs/entrance_window_trace_20261225.md`. Next (Milestone 3): P0/P1 scale
propagation & diagnostics, phantom `Wardrobe_02` cleanup, and 45° partially-open
door-swing collision checks.

## 2026-12-25 - Milestone 2: Entrance recovery safeguard & curtained-window hints started (Antigravity)

Milestone 1 committed and pushed as `7a96e25` on
`checkpoint/colab-validation-20261223`. Scope: (1) multi-view architectural
opening-ray support for borderline cells in `src/boundary_estimation.py`;
(2) general flat door-vs-storage dominance safeguard in `src/opening_evidence.py`
and opt-in `entrance_policy="evidence_aware"` in `src/scene_reconstructor.py`
(default `"legacy"`); (3) read-only curtained-window review hints (never
auto-cutting walls); (4) regression tests and before/after comparisons on both
cached rooms. Pending: tests, full regression, docs, commit and push.

## 2026-12-25 - Milestone 1: Evidence-aware boundary estimation verified (Antigravity)

Controlled occupancy-threshold sensitivity (33%–37%), grid-resolution (0.10–0.40 m),
and origin-offset (0–11 cm) sweeps on both cached rooms completed under
`outputs/occupancy_sensitivity_20261225/` with OpenCV visual overlays.
Key findings: (1) bedroom cell `(0,1)` at `34.82%` (cameras `0..3`) disconnected
cell `(0,2)` (`38.10%`, entrance door `frame_000:0`/`frame_001:0`); at `34.8%`,
entrance moves from `2.408 m` to `0.137 m` from `Wall_02`, revealing the next
blocker (`storage_conflict_review` from flat 7.2 cm duplicate `Wardrobe_02`).
(2) A `5.5 cm` grid-origin shift flips `(0,1)` from `34.82%` to `41.96%` and
`(0,2)` from `38.10%` to `34.52%`, proving single-grid hard thresholds are fragile.
(3) Camera 15 is a VGGT pose outlier (`step=3.950 m`, `nearest=2.192 m`, outside
outer bounds) looking out through the open entrance into the dark hallway.
(4) Kitchen (`room_02`) is invariant across all thresholds, resolutions, and offsets.

Added `src/boundary_estimation.py` (multi-offset 2×2 occupancy consensus, robust
camera pose outlier filtering, evidence-gated borderline promotion, 4-connected
component selection, uncertainty diagnostics) wired as opt-in
`boundary_policy="legacy" | "evidence_aware"` (default `"legacy"`) in
`src/scene_reconstructor.py`, plus 8 tests in `tests/test_boundary_estimation.py`.
Cached comparison (`outputs/boundary_comparison_20261225/comparison.json`):
`room_01` calib variant: `14.5060 -> 20.5459 m2`, outside cams `[0,1,2,3,15] -> [15]`,
path outside `3.150 -> 1.651 m`, reachable `3.668 -> 7.199 m2`, outlier `[15]`
detected. `room_01` default: `14.9966 -> 17.1400 m2`, entrance distance
`0.718 -> 0.137 m`. `room_02` kitchen: unchanged (`19.6225 m2`, 1/1, 17 props,
0 outliers). Fixed non-finite pose check when `n < min_cameras`.
Tests: focused 45 passed (4.20 s, exit 0); full system `233 passed, 2 skipped`
(66.08 s), Node 9 passed (185 ms), six strict saved-GLB exports passed; all exit 0.
Receipt: `outputs/test_suite_0h67vs1l/receipt.json`. See
`docs/boundary_estimation_20261225.md`. Next (Milestone 2): trace/fix the flat
door-vs-wardrobe duplicate (`Wardrobe_02`), add curtained-window review hint,
add partially-open 45° door-swing checks, and evaluate scale propagation.

## 2026-12-25 - P0 occupancy sensitivity, boundary & opening investigation started (Antigravity)

Verified GitHub sync on `checkpoint/colab-validation-20261223` at `fb68e3c`
(remote clean, `main` unchanged at `3515e5d`). GitHub Actions run `51726077241`
completed with `success`. Scope: (1) controlled occupancy-threshold sensitivity
experiments (33%, 34%, 34.5%, 34.8%, 34.9%, 35%, 35.5%, 36%, 37%) on both
cached rooms (`room_01` and `room_02`), keeping all other parameters fixed;
(2) grid resolution and grid-origin offset sensitivity; (3) independent camera-15
investigation; (4) evidence-aware boundary estimation experiments without
bedroom-specific hardcoding; (5) full entrance and window candidate pipeline
trace; (6) scale, furniture classification/duplicate, playability/door-swing,
and Studio/Unity availability checks. Preserving all archived outputs, 231
original artifacts, and the experimental bedroom's supported secondary door.
Unity Editor confirmed absent from PATH and standard Program Files paths.
No GPU allocation, weight downloads, CUDA/PyTorch edits, or cloud writes.
Pending: sensitivity measurements, visual overlays, focused/full regression
tests, documentation updates, and logical commits/pushes to this branch.

## 2026-12-25 - Camera/perimeter quality diagnostics verified

A read-only cached CPU profile isolated the early-camera cell: occupancy
0.3482142857 versus acceptance threshold 0.35, containing camera indices 0-3.
The retained room cell is 0.8074534161; the fine occupancy has one connected
component. Camera 15 lies outside the initial bounds. Probe:
outputs/perimeter_probe_r_h8indc/cells.json, exit 0, structural geometry unchanged.
An initial probe exited 1 because it compared the entire raw reconstruction with
an enriched playable manifest (extra id/structural/room/door metadata). The corrected
comparison checks actual floor, wall and opening geometry and scale; it passed.
Next: controlled occupancy-threshold sensitivity tests, separating early-camera
cell clipping from camera-15 pose/outside-capture uncertainty. Do not promote a
larger floor or infer an entrance from this threshold observation alone.

Quality version 2.3 now reports source-space camera/floor disagreement through
src/validation/reconstruction_support.py and src/validation/quality.py. It compares
recorded cameras only with the recorded pre-resize fitted polygon, never the final
resized/edited manifest. Missing data stays unknown; malformed data is explicitly
unavailable. The warning is nonfatal and never changes floor/walls/openings.
Tests in tests/test_reconstruction_support.py cover concavity, retraced and repeated
poses, the 2 cm tolerance, invalid data and source/final-coordinate isolation.
Focused 14 passed in 2.95 s; full system 225 passed/2 skipped in 105.86 s; isolated
CPU 224/3 in 100.57 s. Node 9 and six strict saved-GLB comparisons passed; all exit 0.
Receipts: outputs/test_suite_0a9v9x36 (system) and outputs/test_suite_gbebanc1 (isolated).
Same optional Gradio/torch/OS-privilege skips as the prior batch; no live UI claim.
Separate read-only assessments in outputs/camera_coverage_055l5264: bedroom has
camera indices 0,1,2,3,15 outside the fit and 3.149737 of 12.577250 m interpolated
path outside; warnings 7 to 8. Kitchen has no camera/path disagreement, 4.238995 m
path, 15 warnings unchanged. Both zero critical. This is consistency evidence,
not a measured room-size or camera-trajectory accuracy result. No archived output
was rewritten; all 231 original hashes match. See docs/reconstruction_camera_coverage.md,
docs/manifest_validation.md and BENCHMARK_REPORT.md for limits and measurements.
Previous c3af1a6 passed GitHub CI 51725262559. No dependency/model/cloud changes,
new GPU/Unity/browser execution or review packages. Publish under standing approval.
Next: inspect occupancy cells containing the omitted entrance/early cameras and
separate sparse cell rejection from outlying camera poses before changing geometry.

## 2026-12-25 - Camera coverage comparison completed; full tests running

Implemented source-space camera/perimeter assessment in
src/validation/reconstruction_support.py and quality report 2.3. Missing source
files remain unknown; malformed/incomplete data gets an explicit unavailable
warning. Geometry and opening decisions are unchanged. Focused 14 tests passed
in 2.95 s, exit 0, including concave crossings, retraced segments and coordinate
isolation. Separate cached reports: outputs/camera_coverage_055l5264. Bedroom has
five camera centers outside and 3.149737 m of its 12.577250 m interpolated path
outside the tolerance; warnings 7 to 8. Kitchen has none outside, path 4.238995 m,
warnings unchanged at 15. Both zero critical. These are reconstructed poses, not
physical measurements; outside capture/pose drift remain alternative explanations.
Full regression is running. No geometry/export rewrite or inference was needed.
Next after checks: publish this diagnostic, then trace occupancy cell rejection
before testing any structural selection change.

## 2026-12-25 - Camera/perimeter coverage diagnostics started

Storage safeguard c3af1a6 pushed and remote verified; main unchanged. Read-only
analysis of its cached bedroom found five reconstructed camera centers outside
the fitted pre-resize floor (indices 0,1,2,3,15), versus none in the kitchen.
The bedroom outer bounds cover 28.809108 m2 but the selected polygon 14.50596 m2.
This does not prove a larger room: pose drift and travel outside the room remain
possible. Scope: expose source-space camera/perimeter consistency in quality
reports, including per-frame distance and segment-wise interpolated path coverage.
Never compare pre-resize cameras to the resized/final floor. No layout repair or
new door is authorized by this diagnostic alone. Pending concave/retraced-path,
missing/malformed data, coordinate-isolation tests, existing-room reassessment,
regression checks and publication. Preserve all prior artifacts and reports.

## 2026-12-25 - Observed storage support safeguard verified

src/opening_evidence.py now records observed versus provisional containment and
requires compatible observed support for automatic storage rejection when that
evidence is present. Incompatible/malformed evidence and prior-only conflicts
remain reviewable. Legacy props without evidence keep their prior behavior.
Both pre-fit call sites in scene_reconstructor.py opt in explicitly; final scene
coordinates must not be compared against the archived pre-fit source bounds.
Eight additional cases in tests/test_opening_evidence.py cover padding, consensus,
coordinate mismatch, malformed bounds and legacy compatibility. The focused
reconstruction group passed 28 tests in 16.82 s, process exit 0.
Both cached CPU replays in outputs/observed_storage_5m0bnzig completed, exit 0:
floor/walls/scale, all prop geometry and every opening status/reason unchanged.
Bedroom 1 door/0 windows/8 props, 7 warnings; kitchen 1/1/17, 15 warnings; zero
critical. The entrance still lies 2.408062 m from its selected wall. Its first
candidate has 82.392% provisional versus 71.382% observed containment. These are
point fractions, not accuracy measurements. Original 231 hashes still match.
Fresh full suites including inherited tester tests: system 216 passed/2 skipped,
102.74 s; isolated CPU 215/3, 102.93 s; Node 9 passed; all completed processes exit 0.
Gradio is absent in both environments; symlink privilege tests skip, and isolated
CPU also skips the optional torch shim. Real Gradio, GPU and Unity are unverified.
Receipts: outputs/test_suite_xmrvdh0g and outputs/test_suite_icxa_a9g. Six strict saved-GLB comparisons also passed, process exit 0.
Previous published dcaaa54 passed GitHub CI 51724584141.
Docs: docs/observed_storage_support.md, docs/runs.md; benchmark/status synchronized.
No new browser run, dependencies, model downloads, cloud writes or review packages.
Next: instrument floor/perimeter selection against entrance points and camera
trajectory to explain the selected north boundary, preserving both rooms' openings.

## 2026-12-25 - Observed storage support safeguard started

Published dcaaa54 (strict experimental exports) and f0def68 (frame-balanced bounds)
to the existing development branch; remote verified, main remains 3515e5d.
Preserved intervening shared tester-app commits 2c34438, d580496, 8486b55, 880f563.
Scope: distinguish observed storage bounds from padded provisional volume when
assessing door conflicts. Require observed support for confident rejection when
compatible evidence exists; ambiguous padded-only conflicts remain reviewable.
No automatic wall holes or change to inferred structure is intended. Entrance
frames 000/001 are still 2.408 m from the selected wall in the previous variant;
this safeguard does not claim to recover that entrance. Pending synthetic prior-
inflation/coordinate checks, both cached-room reconstruction comparisons, current
full regression including the inherited tester app, privacy review and branch push.
No weights/dependency changes, GPU/cloud runtime or review packages.

## 2026-12-24 - Frame-balanced bounds verified as an opt-in experiment

Six additional strict GLB comparisons on the corrected experimental rooms passed, exit 0; source manifests/resources unchanged. Report: outputs/validation_6z_uqdcc/report.json.

Added src/observation_bounds.py and tests/test_observation_bounds.py; wired the
optional prop_bounds_policy into scene_reconstructor.py with a structural-identity
regression in tests/test_scene_reconstructor.py. Pooled remains the default.
The first trial enlarged bedroom area to 23.453556 m2 and was rejected; archived
outputs/balanced_bounds_ypij8ms9 is preserved. The correction computes structure
from pooled props before applying equal-frame furniture bounds.
Both corrected cached replays in outputs/balanced_isolated_ocerzs1e preserve floor,
walls, scale and openings exactly. Bedroom remains 14.50596 m2, 1 door/0 windows/
8 props; bed size changes from [1.297,0.645,0.657] to [1.337,0.700,1.189] m.
Kitchen remains 19.62252 m2, 1 door/1 window/17 props. Warnings: bedroom 7 to 6,
kitchen 15 to 16, zero critical. The kitchen adds Appliance_02/Counter_03 overlap;
the removed bedroom TV support warning does not prove physically correct support.
No default promotion or measured-accuracy claim; the original entrance and window
remain unresolved. Source artifacts: 231/231 original hashes matched again.
Full pre-isolation default suites: system 202 passed/1 skipped, isolated 201/2;
Node 9 and six strict saved-GLB checks passed, all exit 0. The later corrected
optional branch passed 20 focused tests in 32.89 s and both cached replays, exit 0.
See BENCHMARK_REPORT.md and docs/frame_balanced_bounds.md for actual evidence and
chronology. Unity availability rechecked; no Editor found in standard locations.
No new GPU, Unity or browser execution, dependency changes or review packages.
Previous commit 508e375 passed GitHub CI 51608376065. Standing branch push approval
applies. Next: investigate entrance wall support using observed storage bounds
separately from minimum-depth priors; preserve the accepted secondary door and
compare both rooms before any production change.

## 2026-12-24 - Frame-balanced bounds experiment started

Furniture evidence commit 508e3755652e757d3bd2c7206c2c6b9e5338b37e pushed and
remote verified; CI 51608376065 in progress. Scope: opt-in equal-frame quantile
bounds to test observed dense-mask sampling bias. Preserve pooled default and
multi-part counter behavior. Pending density-invariance tests, both cached rooms,
geometry/quality comparison and regression receipts before the next push.
No new review packages, dependencies or GPU execution.

## 2026-12-24 - Furniture source evidence verified

Implemented optional per-prop reconstruction_evidence and quality version 2.2:
source IDs, categories/scores, point counts, robust bounds, cluster alternatives
and separate observed/provisional dimensions. See docs/furniture_evidence_20261224.md.
Both cached experimental rooms retain identical floor, walls, scale, prop geometry
and counts in outputs/object_evidence_c65etcyi; 33 bedroom and 94 kitchen observation
records retained (counter parts share source records). No classification/shape fix
is claimed. Bedroom remains 1 door/0 windows/8 props, kitchen 1/1/17.
System 197 passed/1 skipped (142.91 s), isolated 196/2 (136.20 s), Node 9; exits 0.
All 231 original hashes match. Six strict saved-GLB comparisons also passed, exit 0.
Receipts: test_suite_zvc323a2 and test_suite_eu79etsd.
Previous published checkpoint 6ae743f passed GitHub CI 51584032533.
No dependency changes, new GPU/Unity/browser run or review packages.
Next: compare frame-balanced versus pooled point bounds for bed geometry and
paired desk/counter masks, then investigate entrance wall support independently
of inflated storage depth priors. Publish this tested batch under standing approval.

## 2026-12-24 - Tester app UI redesign and smart-cutaway 3D viewer completed (Antigravity)

Added self-contained `tools/tester_viewer.html` (Three.js 0.169) embedded via
`iframe srcdoc` in `tools/tester_app.py`: default 3/4 cutaway with hidden
ceiling and camera-facing Smart Walls auto-hide across 360 degrees, Top Plan,
Inside eye-level view with WASD/Arrow walking, Realistic/Stylized/Greybox
switching preserving camera pose, door swing (button + click), object click
inspection, labels toggle, and fullscreen. Redesigned `tools/tester_app.py`
with a Walk2World Dark Studio theme, hero status badge, KPI metric cards,
larger 560 px 3D stage, tabbed bug reporting, `Raw GLB Fallback` (`gr.Model3D`),
and `allowed_paths` scoped to tester/output directories. Fixed missing
`facebookresearch/vggt` clone in `notebooks/Walk2World_Tester.ipynb` Cell 1.
Zero edits to `src/`, `schemas/`, `viewer/index.html`, or `scene_manifest.json`.
Verification: `python -m pytest -v -p no:cacheprovider tests/test_tester_app.py`
passed 6/6 (1 optional `gradio` skip) in 7.22 s; `py_compile`, notebook JSON
(4 cells), `node --check` on extracted `tester_viewer.html` module, and
`tools.review_changes` (8 paths, 0 flagged) all passed. Limits: live `gradio.live`
iframe file-loading, WebGL Smart Walls rendering, and mobile layout require
manual browser verification in Colab. Next: pull updated branch in Colab and
retest the kitchen video in the new cutaway 3D viewer.

## 2026-12-24 - Tester app UI redesign and smart-cutaway 3D viewer batch started (Antigravity)

Real Colab live test (`gradio.live`) confirmed end-to-end upload, preflight,
and GPU launch; user feedback flagged two UX issues: (1) default `gr.Model3D`
shows the opaque exterior shell/ceiling so testers must zoom through walls to
look inside, and (2) default Gradio styling looks plain. Also fixed missing
`facebookresearch/vggt` clone in `notebooks/Walk2World_Tester.ipynb` Cell 1
(verified JSON, 4 cells). Scope: add self-contained
`tools/tester_viewer.html` (Three.js 0.169 with default 3/4 cutaway, automatic
ceiling hide, camera-facing smart walls, Top Plan, Inside eye-level + WASD,
Realistic/Stylized/Greybox switcher, door swing, labels, object click info,
and fullscreen), redesign `tools/tester_app.py` with a dark studio theme,
KPI metric cards, larger 3D stage, and bug-report tab while keeping
`gr.Model3D` as fallback. Preserve `src/`, `schemas/`, `viewer/index.html`,
and `scene_manifest.json`. Pending: unit tests, syntax/HTML verification,
and pushing verified updates to `checkpoint/colab-validation-20261223`.

## 2026-12-24 - Portable single-screen tester app completed (Antigravity)

Added optional single-screen Gradio tester app (`tools/tester_app.py`),
`requirements-tester.txt`, `notebooks/Walk2World_Tester.ipynb`,
`docs/tester_app.md`, and `tests/test_tester_app.py`. Zero edits to `src/`,
`schemas/`, or `scene_manifest.json`; no packages installed locally, no weights
downloaded, no cloud writes, commits, or pushes. Preserves all inherited work.
Key decisions: module-level `@spaces.GPU` wrapper when `SPACE_ID` is set;
reads real V1 `floor.polygon_xz` area and `walls[*].openings`; keeps saved
rooms (`outputs/phase0`, `outputs/room_02`, `outputs/colab/*/results/*`)
read-only by writing review ZIPs/bug reports under `outputs/tester_runs/`;
skips `torch` import during `preflight_only`; deletes raw copied video after
each run and prunes old tester folders (`W2W_KEEP_RUNS`).
Verification: `python -m pytest -v -p no:cacheprovider tests/test_tester_app.py`
passed 5/5 (1 optional `gradio` skip) in 16.69 s, exit 0; `py_compile` and
notebook JSON (4 cells) passed; read-only `collect_run_bundle` matched
`outputs/phase0` (9.94 m2, 4 walls, 2 doors, 1 window, 5 props, 3 GLBs, 13
gallery images) and `outputs/room_02` (19.62 m2, 6 walls, 1 door, 1 window,
17 props). Limits: `gradio` UI render, live HF ZeroGPU run, and Colab launch
remain untested. Next: user verifies whether ZeroGPU appears on their Hugging
Face account, sets `HF_TOKEN` Secret and `W2W_TESTER_PASSCODE`, and runs one
test upload (or runs `notebooks/Walk2World_Tester.ipynb` on Colab as backup).

## 2026-12-24 - Portable single-screen tester app batch started (Antigravity)

Preserving inherited uncommitted furniture-evidence edits untouched. Scope:
add an optional single-screen Gradio tester app (`tools/tester_app.py`) for
friend/manual testing without requiring Drive uploads per video, supporting
Hugging Face Spaces ZeroGPU (free 24/7 link), Colab/Kaggle share links, and
local CPU preflight + existing-run review. Add `requirements-tester.txt`,
`notebooks/Walk2World_Tester.ipynb`, `docs/tester_app.md`, and unit tests
(`tests/test_tester_app.py`). Keep `scene_manifest.json`, core `src/` pipeline
contracts, and existing uncommitted changes untouched. No weight downloads,
cloud writes, commits, pushes, or CUDA/PyTorch changes. Pending: CPU unit
tests, synthetic preflight/ZIP/bug-report tests, and optional Gradio check.

## 2026-12-24 - Published checkpoint and furniture evidence batch started

Origin checkpoint/colab-validation-20261223 verified at 6ae743f204a36a812352ef4e2b3c6ace205ae489;
main remains 3515e5d. Published commits: 9ad55b5 cache/Studio safeguards, a3e02a6
opening/calibration diagnostics, 6ae743f test receipts and handover. CI run
51584032533 is in progress (not yet claimed passed).
Next scope: preserve observation IDs, source categories/scores and measured point
extents through furniture clustering. This supports bed dimensions and duplicate
classification review without changing geometry or deleting unusual objects.
Pending synthetic merge/provenance tests, CPU reconstruction and full regression;
push tested improvements under the user's standing branch authorization.
No new review packages, GPU use or private artifact publication.

## 2026-12-24 - Authorized GitHub synchronization started

User explicitly authorized committing and pushing completed verified work to
checkpoint/colab-validation-20261223, then synchronizing meaningful tested
improvements as development proceeds. Main and private artifacts remain excluded.
Scope: review inherited 33-file batch, privacy scan, logical commits, push and
remote-SHA/CI verification. Existing receipts establish 194/1 system, 193/2 CPU,
Node 9 and six saved-GLB comparisons, all exit 0; four later focused checks pass.
No additional review packages in the next phase, as requested. After publication,
resume entrance/window/scale and furniture evidence investigation.

## 2026-12-24 - Opening experiments and verification completed

CPU VERIFIED: storage volume/confidence diagnostics, optional calibration anchor
exclusions, suspected cross-category duplicates, shared 2 cm floor tolerance,
versioned quality reports and persistent process-exit test receipts. See
[opening/calibration batch](docs/opening_calibration_20261224.md) for files,
commands, decisions and limits. Schema contract preserved; no dependencies added.
System 194 passed/1 skipped, isolated 193/2, Node 9; all process exits 0 in
outputs/test_suite_pyozmqj0 and outputs/test_suite_7ftzgu91. Six strict saved GLB
comparisons passed. Later packaging/receipt focused tests: 4 passed, exit 0.
All 231 originals match and archived GPU recovery review passed offline.
WEBGL VERIFIED: both evidence/variant sets complete without captured errors;
variant bedroom door exercised. Screenshots visually inspected. No Unity claim.
EXPERIMENTAL: bedroom variant has 1 door, 0 windows, 8 props, 14.50596 m2,
7 warnings/0 critical. Kitchen retains 1 door/window, 17 props, 19.62252 m2.
No variant promoted; apparent improvements do not establish physical accuracy.
No commit, push, cloud writes, GPU allocation or weight downloads.
Next: score boundary candidates using actual entrance views 000/001 and camera
rays, separate physical door anchors from storage, and obtain measured references
when available. Bed proportions, missing window and kitchen sweep remain open.

## 2026-12-24 - Verification receipts and review completion started

Recovered browser completion receipts for both evidence and calibration variants
(no captured errors). Final pytest logs show 192/1 system and 191/2 isolated, but
the turn interruption lost process handles and their exit codes. Do not infer
normal shutdown from passed assertions. Scope: persist suite exit receipts in the
existing developer test workflow, rerun CPU checks, inspect rendered screenshots,
finish comparison documentation and refresh private review packages.

## 2026-12-24 - Evidence replay and tolerance follow-up

Four controlled CPU reconstructions completed under outputs/calibration_experiments/
matrix_br02dqva. Bedroom calibration variant recovers one visually supported door
(frames 009/010), area 14.50596 m2, 8 props, 7 warnings; remains experimental.
Kitchen stays 19.62252 m2 with one door/window and 17 props. Source views confirm
frames 000/001 show a room door, 008 storage, 013/014 mirrored storage.
System 191/1 and isolated 190/2 passed with exit 0. Browser check running.
Next unify the 2 cm floor containment tolerance across quality and validation,
test negligible versus meaningful overhang, then update final reports/packages.

## 2026-12-24 - Opening evidence continuation started

Preserve inherited P0 fixes and review packages. Scope: inspect recovered source
views, add evidence-aware 3D storage filtering and cross-category diagnostics,
record calibration uncertainty, and export isolated CPU experiments for both rooms.
Pending: synthetic regressions, original artifact integrity, full CPU/Node checks,
quantitative comparison and local visual review. No inference or cloud writes.

## 2026-12-24 - P0 local recovery and validation batch completed

CPU VERIFIED: atomic verified model-cache copies, fallback candidate search and
repair of truncated targets; malformed Colab usage responses fail closed.
Studio missing entities produce structured errors without changing scene/history.
Files: src/model_cache.py, tools/run_colab_tests.py, viewer/project.mjs,
tests/test_model_cache.py, tests/test_colab_workflow.py, tests/test_studio.mjs.
Added tools/package_review.py and tests/test_package_review.py for local split ZIPs.
Full system 184 passed/1 skipped (48.63 s), isolated 183/2 (54.84 s), both exit 0;
Node 9 passed. Additional packaging regression 1 passed (0.23 s). All 231 original
hashes match; isolated pip check clean. No dependency changes.
Read-only origin check: checkpoint 84d4bcb, main 3515e5d. No commit/push/cloud write.
Cached audit: four reported doors rejected in 3D, frame_014:3 rejected in 2D.
Bedroom area 14.996559 m2, no openings, desk/counter IoU 0.953670, bed depth 0.65 m.
Kitchen area 19.62252 m2; Cabinet_01 has no elevation field (defaults to floor).
These are cached measurements, not physical accuracy or fresh reconstruction.
See docs/p0_batch_20261224.md and BENCHMARK_REPORT.md.
Exact next task: inspect the five doorway masks against their matching source
views, trace both 2D and 3D storage decisions and calibration anchors, then
implement evidence-aware filtering with false-door regressions and isolated CPU
replays of both rooms. No corrected geometry or Unity/GPU verification claimed.

## 2026-12-24 - P0 recovery batch progress

Baseline system pytest: 164 passed, 1 skipped, exit 0 (47.13 s).
Confirmed poisoned-cache retry using HEAD source and synthetic files; both
attempts failed despite a valid later candidate. Verified temporary publication
now replaces invalid targets and preserves valid targets. First focused run:
41 passed, exit 0 (10.27 s). Expanded scope to malformed Colab balance responses
and missing Studio entities; final system/isolated/Node checks pending.
Opening suppression confirmed as X/Z-only in code; geometry changes remain pending.

## 2026-12-24 - P0 cache recovery batch started

Clean baseline: checkpoint/colab-validation-20261223 at 84d4bcb.
Scope: reproduce and repair poisoned model-cache retries using verified atomic
local copies; inspect the opening filter and establish fresh Windows tests.
Pending: interruption, corruption, fallback candidate, disk-full and repeat-run
regressions; full system/isolated CPU and Node checks. No dependency changes,
GPU allocation, downloads or cloud writes. Reconstruction changes remain pending.

## 2026-12-23 — Completed T4 review, offline checks and Studio fixes

Real Colab batch 863d53d9252b46b2b3dd7be1331c8990 at a71f713 produced
two complete scenes. Drive recovery verified both videos, 44 inputs to CPU
reconstruction, 160 journaled outputs, and six GLBs. Google reported no
active sessions. Local cleanup cause is unknown. No additional GPU request.
Commit cf656bf adds offline recovery checks, completed-batch review across
revisions, lost opening alerts and door-based scale review. e53c858 adds
Studio ceiling cutaways and browser tests of downloaded rooms. System pytest
164 passed / 1 skipped, isolated 163 / 2, Node 8 passed, pip check clean.
Both fresh scenes passed browser testing under outputs/webgl_c38gvg5u.
All 231 original hashes matched. No dependency changes. The bedroom remains
unusable for entrance traversal and the kitchen door sweep conflicts with
Cabinet_01. Next label source views and evaluate the storage filter and wall
association on recovered CPU inputs, preserving all original exports.

Open DEVELOPMENT_STATUS.md and the local Room_review.html under this batch. The local session journal is stale. The Drive completion receipts and checked artifacts supersede it.

## 2026-12-23 — Studio ceiling obstruction found during fresh-room validation

Initial screenshots in outputs/webgl_t3lba4qb reveal the generated ceiling
covers both interiors in the default view. The canvas spread test missed
this. Next use a view-only cutaway for overhead cameras, verify the ceiling
returns inside, and retest both scenes. No GLB geometry or persisted edits
should change. Automatic and box fits of the same fresh bedroom predictions
both yielded zero openings. Do not invent a doorway or adopt the larger fit.

## 2026-12-23 — Both real T4 runs recovered and verified

Retrieved the completed Drive batch without another allocation. Both run
journals matched their inference manifests, input hashes, model checkpoints,
export receipts and batch benchmark. Verified 44 inference files and 160
export-stage files including all six GLBs. Local review comparison_6d3deae3.json
passed with zero critical errors. The new bedroom lost both saved doors and its
window. The kitchen retained its opening counts but Cabinet_01 obstructs the
door. Next test Studio on these exact results, flag opening losses and scale
uncertainty, and ensure completed batches can be reviewed across Git revisions
without an allocation. Keep all original and recovered results intact.

## 2026-12-23 — Drive recovery started after interrupted local monitoring

The Windows runner is no longer present. Its last local status is
executing and released=false. Google's assignment list and usage both show
zero active assignments, zero hourly usage and zero paid balance. The CLI
history has no stop receipt for this session. The authorized Drive listing
shows both room completion receipts, inference files, exports and a batch
rooms.json. Recover and verify this batch without requesting another GPU.
Preserve the original journal and write separate evidence of reconciliation.

## 2026-12-23 — Attended Drive mount and worker upload confirmed

The user launched batch 863d53d9252b46b2b3dd7be1331c8990 at Git
a71f7139de148c5ff1be4035a330c2292e5d1f2f, worker SHA-256
2069c5f971ca559599484b92938d095c6387bb68e60a553490df7f76cf483d37.
Drive mounted, the project ID matched and upload completed at zero paid
balance. The CLI listed room_01 selection and VGGT checkpoints in its
versioned Drive directory. Monitor this session only, collect stage evidence,
verify downloaded exports and confirm cleanup. No concurrent allocation.

## 2026-12-23 — Colab device confirmed, Drive gate still pending

Code a258a40e1d91ebf700a11591cdfbe21b62c18788 is on the checkpoint
branch. GitHub Actions 51306479677 passed. The 76-file worker and both local
videos were rechecked. Corrected session confirmed Tesla T4 and CUDA 13.0
with zero paid balance. New Drive confirmation did not reach the CLI before
the 420 s limit. No upload for this session. All three session journals show
released. The last termination was recorded at 10:16:31 UTC. Google listed
zero assignments after cleanup while usage counters initially lagged.
No inference, new GLB, Drive result or model download. All 231 original
hashes matched. Next run from the user's interactive VS Code terminal with
a fresh Drive prompt and immediate Enter, or use one private Run All notebook.
Never run both or automatically retry a quota failure.

## 2026-12-23 — Updated worker ready for authenticated validation

src/model_cache.py validates existing VGGT, DINO and SAM files against
published metadata. src/gpu_inference.py and tools/colab_job.py use verified
runtime-local copies. tools/run_colab_tests.py detaches the WSL Drive prompt
from /dev/tty using setsid --wait and checks the mount before uploading.
tests/test_colab_workflow.py covers cache layouts, tampering, failed mounts
and balance guards. System 161 passed / 1 skipped, isolated 160 / 2. A WSL
stdin probe passed. No new package dependencies. Next validate the corrected
worker on the approved job and record whether real inference succeeds.

## 2026-12-23 — Existing model cache compatibility started

Read-only folder metadata from the supplied Drive link lists both videos
and all three existing model caches. VGGT is a flat directory, Grounding DINO
and SAM use individual Hugging Face caches. The previous defaults only searched
vggt_snapshots and hf_cache. Implement verified reads of the existing layout
using published file identities, test tamper rejection, and require successful
mount evidence. No new weight downloads, cache writes or Drive sharing changes.

## 2026-12-23 — Drive consent succeeded but mounting failed

CLI reported Drive consent success at 10:02:56 UTC. The Windows
wrapper's stdin pipe did not reach the CLI's separate WSL /dev/tty prompt.
After the user's confirmation, Enter was delivered to the verified batch
terminal using a one-off elevated WSL operation. No persistent system setting
changed. The CLI log showed ValueError mount failed even though drivemount
exited zero. Worker upload succeeded, then the launcher's root check stopped
before any model stage. Runtime released, exact balance, rate and assignments
all zero. Full tests passed 157/1 system and 156/2 isolated. Next route
interactive stdin via setsid --wait on WSL and require mount evidence before
upload. Check authorized Drive inputs without assuming the folder is missing.

## 2026-12-23 — Live CUDA device verified, awaiting Drive consent

tools/run_colab_tests.py verifies the precise paid balance using the
installed CLI client, requiring zero balance and the expected assignment
count after allocation and again after mounting Drive. Added coverage in
tests/test_colab_workflow.py. All 29 workflow tests passed locally.
Colab accepted another T4 request after the precautionary release. At zero
paid balance and one assignment the live CUDA 13.0 probe identified Tesla T4,
15,527,116,800 bytes free of 15,637,086,208. This is a device check only.
A local wrapper opened the official Drive prompt in Windows. Consent, video
and cache checks, model execution and cleanup remain pending.

## 2026-12-23 — First T4 allocation released before work

Official CLI returned READY, 0.00 balance, 1.32 units/hour and one
assignment. A local guard required an idle rate after allocation and stopped
the session before mounting Drive, probing CUDA or uploading code. Stop
succeeded. Exact post-release balance, rate and assignments were all zero.
Google Colab FAQ says an exhausted balance reverts to free rules. Separate
idle checks from live checks, verify unrounded balance and one assignment
before proceeding with the approved job. No quota failure or inference.

## 2026-12-23 — Authenticated Colab preflight started

User completed Google sign-in locally. Official CLI account check reports
zero balance, usage and assignments. Remote HEAD 6eaec943b5a218e7ca218e803e0659c81e6b74a0
and worker cdfffc24feb24a3856a3cb9282b9b123d8ed8b4de364a8c75a506f069f000dee
passed the revision and video checks again. Check free eligibility and the
Drive consent flow before one approved T4 attempt. No quota retries, billing
changes or weight downloads. Record actual results, release and any blocker.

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

See DEVELOPMENT_STATUS.md for the current checklist and links to evidence. No changes to main or original room files.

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

### Current state

The entrance is visible. Cached evidence cannot place it confidently on the
fitted bedroom boundary. The automatic result remains one door and one window.
The saved bedroom retains two doors. The resize defect that moved a trimmed
door to an unrelated wall is fixed. Initial bedroom clearance is connected.
The open east door remains inaccessible with the default capsule. The kitchen
keeps six walls, two openings and seventeen props. Inspect the cabinet sweep.

Use [reconstruction evidence](RECONSTRUCTION_QUALITY_REPORT.md) and
[clearance findings](PLAYABILITY_REPORT.md). Keep fixed sampling by default.
Next verify doorway measurements and the first and last detector views with
the [GPU procedure](GPU_VALIDATION_GUIDE.md). [Studio](STUDIO_TESTING_GUIDE.md)
and [Unity](UNITY_TESTING_GUIDE.md) verification can proceed independently.
The latest [handover](ENGINEERING_HANDOVER.md) identifies the exact sources,
runtime assumptions and archived worker. Earlier notebook and release claims
below are historical.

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

Current runnable entry points are python -m src.pipeline_runner for isolated
exports, the preset editor under viewer/ and the local package in unity/.
See docs/studio.md and unity/README.md. Fixed capture sampling remains default.
The new adaptive preset improves measured overlap at a cost in time and sharpness.
Open work includes structural floor-plan editing, browser walkthrough,
multi-frame tracking, material review, measurements and licensing inventory.
Older sections below are development history.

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


## Current checkpoint — 2026-12-22 (Codex)

This dated section supersedes historical status claims below; earlier history is
preserved. Read ENGINEERING_HANDOVER.md, DEVELOPMENT_ROADMAP.md, CHANGELOG.md and
BENCHMARK_REPORT.md before resuming in either Codex or Antigravity.

- Architecture: video/preflight -> Colab AI caches -> CPU semantic geometry -> V1
  manifest -> textures/assets -> three GLB modes -> Three.js viewer.
- Baseline: 25 tests passed in 48.55s after an approved Windows temp-permission
  retry. Real TripoSR/GPU, browser and Unity execution not performed this session.
- Completed this batch: A1 schema/finite/geometry/reference validation, structured
  severity reports, export/Phase 2 integration, CLI and 51 new regression cases.
  Five invalid audit cases now fail; far-outside furniture is a quality concern.
- Final full suite: **75 passed, 1 skipped, 3 warnings in 57.03s**. Symlink creation
  was unavailable on Windows; warnings are explicit unchecked optional files in
  floor-plan calls without an asset root. Focused suite: 53 passed, 1 skipped.
- Both saved manifests validate with zero findings. All six isolated exports retain
  original byte/triangle/image counts and semantic nodes; source checksums match.
- Added `jsonschema==4.26.0` to local and Colab dependencies; no packages installed
  or CUDA/PyTorch changed. Local torch is 2.12.0+cpu; CUDA unavailable to torch.
- Saved bedroom: 4 walls / 3 openings / 5 props; kitchen: 6 / 2 / 17. No ceiling;
  four orphan kitchen hero files. Exact alignment and reproducible runs are absent;
  durable viewer editing and Unity remain pending.
- Inherited uncommitted reconstruction/texture changes are preserved. Starting
  branch `main`, HEAD `3515e5d`; no commit or push by Codex.
- Next: A2 hero lifecycle/provenance and stale-reference regressions, followed by
  run metadata/exact alignment and environment separation. File-content integrity,
  stable IDs across reconstruction and model/engine execution remain unverified.
- Historical commercial-license claims below were not reverified this session.

---

> **Handoff Summary:** This file captures all decisions, architecture, verified links, and progress from our initial research + Phase 0 setup session so any new Antigravity Project chat inside `Walk2World` has full context immediately.

## 1. Project Vision & V1 Scope
- **Name:** `Walk2World`
- **Goal:** Convert a 20–45s smartphone room walkthrough `.mp4` video into a **clean, separated, editable `.glb` 3D map** (`Floor` at `Y=0`, `Walls` with real door/window cutouts, edge-hinged `Doors`, and floor-snapped `Props`) usable in **Unity, Unreal, and Godot**—supporting **both Realistic PBR and Stylized CC0 modes**.
- **V1 Guardrail:** Nail **1 indoor room** cleanly first before multi-room stitching in V2.
- **Team Profile:** 3–5 beginners (3rd-year B.Tech IT); primary language **Python (~90%)**, with lightweight **Unity C#** (`Milestone 3`) and **Three.js / Next.js** (`Milestone 4`).

## 2. Connected Accounts & Cloud Paths
- **GitHub Repo:** `https://github.com/srujalgupta/Walk2World` (`main` branch)
- **Google Drive Shared Folder:** `local reference in outputs/walk2world.local.json`
  - Colab path: `/content/drive/MyDrive/Walk2World` (`test_videos/`, `weights/`, `outputs/`, `assets_cc0/`)
  - *(Security note: tighten Drive sharing from `anyoneWithLink = writer` to Restricted for teammates only.)*
- **Google Colab Notebook:** `local reference in outputs/walk2world.local.json`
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
- **Local Starter Repo (`Walk2World/`, user profile path redacted):**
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

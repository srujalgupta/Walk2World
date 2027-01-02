# Benchmark report

## 2027-01-02 - Alpha 4 mask/lifecycle milestone verified (Codex)

Implemented src/mask_artifacts.py; modified GPU callbacks, gpu_inference session
reuse, orchestrator staged execution and numeric historical callback fixture.
CPU verification: 8 new numerical/production-factory tests and 9 existing
orchestrator/worker tests passed. One corrupt mask reruns only SAM once; warm
resume initializes zero models. Exception cleanup checked at all three stages.
GPU allocation/performance NOT TESTED. Evidence: outputs/engine_v3_0_alpha4_20270102.
Remaining: furniture/structure/strict segmentation/portal/connectivity integration,
real cached replay, full regression/Studio/review package. Next: evidence bridge.


## 2027-01-02 - Engine V3.0 Alpha 3: automatic window-to-house bridge, executable GPU worker, honest status & scored interior views

- **Scope**: CPU-only automatic multi-window validation. **Zero GPU runs, zero access to locked `friend_full_house_01.mp4`.** Alpha 1 (`de7d0a3`), Alpha 2 (`f0594ce`), and V2.8.2 RC1 (`63914d2`) preserved unchanged.
- **Full single-run suite (`outputs/test_suite_x8w6fgsh/receipt.json`, `2027-01-02T12:31:54Z → 12:33:49Z`, exit `0`)**:
  - Python: **`451 passed, 2 skipped`** (`90.33 s`)
  - JavaScript: **`23/23`** (`327.3 ms`) + **`3/3`** (`95.4 ms`, `test_house_studio.mjs`) = **`26/26` total**
  - Strict saved GLB exports: **`6/6` passed** (`22.14 s`)
  - Inference caches (`cache_audit_report.json`): **`4/4` healthy** (`0` deleted)
- **Genuine 9-window automatic reconstruction (`auto_9w_diagnostics.json`)**: `direct_fixture_poses_used=False`, `alignment_mode="automatic_pose_graph"`, `input_window_count=9`, `pose_graph_node_count=9`, **`accepted_edge_count=8`**, `connected_component_count=1`, `anchored_component_count=1`, `automatic_alignment_complete=True`, **`inferred_room_count=4`**, **`max_translation_err_m=0.043989 m`**, `house_export_valid=True`, `navigation.is_fully_connected=True`.
- **Conservative profile (`W=12, O=4`) automatic rehearsals (`conservative_rehearsals.json`)**: `52, 60, 64, 68` unique frames all passed with `direct_fixture_poses_used=False`, `automatic_alignment_complete=True`, `glb_valid=True`.
- **4-room real cached prediction bridge replay (`real_cached_auto_bridge_replay.json`, `real_cached_predictions_with_synthetic_transforms`)**: `room_01`/`room_02`/`friend_bedroom_01`/`friend_bedroom_02` all `direct_fixture_poses_used=False`, `automatic_alignment_complete=True`, **`scale_err=0.00000`**.
- **Failure recovery (`failure_recovery_16_report.json`)**: **`16 / 16` passed**.
- **Offline Playwright (`house_studio_alpha3_playwright.json`)**: **`7/7` unique PNGs**, `0` console/failed/HTTP 400+/external errors; scored room-owned interior views frame real bed/wardrobe and kitchen fridge/counter instead of blank walls.
- Details: `docs/engine_v3_0_alpha3_*.md`.

## 2027-01-02 - Engine V3.0 Alpha 2 integration, real cached replay, GPU profiles, video-derived textures & 16-failure rehearsal

- **Scope**: CPU-only integration & rehearsal. **Zero GPU runs, zero access to locked `friend_full_house_01.mp4`.** V3.0 Alpha 1 (`de7d0a3`) and V2.8.2 RC1 (`63914d2`) preserved unchanged.
- **Full single-run suite (`outputs/test_suite_dk3moof2/receipt.json`, `2027-01-02T12:08:31Z → 12:10:22Z`, exit `0`)**:
  - Python: **`438 passed, 2 skipped`** (`86.67 s`)
  - JavaScript: **`23/23`** (`317.4 ms`) + **`3/3`** (`96.1 ms`, `test_house_studio.mjs`) = **`26/26` total**
  - Strict saved GLB exports: **`6/6` passed** (`21.54 s`)
  - Inference caches (`cache_audit_report.json`): **`4/4` healthy** (`0` deleted, `0` corrupt, `0` digest mismatches)
- **Window math correction (`window_coverage_validation.json`, `W+(N-1)*(W-O)`)**: `W=16, O=5` → `6:71, 7:82, 8:93, 9:104` (`96` unique frames require `>= 9` windows); validated across `32, 48, 64, 72, 80, 96, 120, 160` frames.
- **T4 planning profiles (`gpu_resource_profiles.json`, 90 s estimate)**: `conservative` (`W=12, O=4, 52–68 frames, 6–8 windows`, VRAM margin **`2.02–2.40 GiB`**, `low` risk), `balanced` (`W=16, O=5, 64–96 frames, 6–9 windows`, margin **`0.21–0.61 GiB`**, `high_oom_risk`), `high_detail` (`W=16, O=6, 96–128 frames, 9–13 windows`, margin **`0.21–0.61 GiB`**).
- **4-room real cached inference subset replay (`cached_inference_replay_report.json`, non-independent split)**: `room_01`/`room_02`/`friend_bedroom_01`/`friend_bedroom_02` all `144` corresp., exact `RMSE=0.0000 m`, synthetic `1.35×` recovered `1.3462–1.3531×` (`RMSE 0.0164–0.0165 m`).
- **90 s CPU rehearsal & 16 failure/recovery tests (`rehearsal_report.json`)**: `9` windows, `96` unique DINO/SAM runs, `glb_valid=True`, **`16/16` passed**.
- **Video-derived house GLB (`texture_baking_comparison.json`, synthetic layout from cached `room_01` + `room_02`)**: `greybox` (`11,604 B`), `textured` (`26,532 B`, `8` imgs), **`video_derived` (`3,951,708 B`, `30` real embedded PBR imgs, `31` provenance refs, `0` fallbacks, `reload_valid=True`)**, **`dual_solid_video_derived` (`3,949,060 B`, `shared_dual_faces=2`, `reload_valid=True`)**.
- **Selective single-window invalidation (`alpha2_perf_and_cache_parity.json`)**: warm `2/2` hits → modify `win_b` → **`1 hit / 1 miss`** (`True`).
- **`Desk_02` navigation forensics (`desk_02_and_navigation_audit.json`)**: `conf=0.36`, `2` edge-clipped frames, `0.046 m` observed width inflated `11.9×`; diagnostic removal drops `reachable_ratio` `0.4795 → 0.4505` (preserved honestly).
- **Offline Playwright comparative screenshots (`house_studio_alpha2_playwright.json`)**: **`7/7` unique PNGs**, `0` console/failed/HTTP 400+/external errors.
- Details: `docs/engine_v3_0_alpha2_*.md`.

## 2027-01-02 - Engine V3.0 Alpha CPU architecture, 40-scenario synthetic suite, House GLB, loop closure & regression receipt

- **Scope**: CPU-only synthetic multi-room validation. **Zero GPU runs, zero access to locked `friend_full_house_01.mp4`.** Single-room default (`v2_8_2_rc1` @ `63914d2`) preserved unchanged.
- **Full single-run suite (`outputs/test_suite_3stiyton/receipt.json`, `2027-01-02T11:45:17Z → 11:47:03Z`, exit `0`)**:
  - Python: **`415 passed, 2 skipped`** (`79.39 s`)
  - JavaScript: **`23/23`** (`330.0 ms`, `test_studio.mjs` + `test_studio_editor.mjs`) + **`3/3`** (`106.2 ms`, `test_house_studio.mjs`) = **`26/26` total**
  - Strict saved GLB exports: **`6/6` passed** (`23.58 s`)
  - Unity Editor runtime: **pending** (not installed on host)
- **40-scenario deterministic synthetic multi-room suite (`seed=20270102`)**: **`40 / 40 PASSED`** (incl. negative/abstention cases for bad loops, similar-room aliasing, missing windows, weak/no overlap, collinear/planar/reflection/scale-bound rejection, closed doors, solid walls, ambiguous wardrobe doors, cache corruption & partial-run resume).
- **Sim(3) pose graph loop closure (`loop_closure_before_after.json`)**: translation RMSE **`0.158125 → 0.006022 m (−96.2%)`**, rotation RMSE **`3.7500 → 2.0930° (−44.2%)`**, status `converged`.
- **Incremental multi-room pipeline & cache parity (`house_perf_and_cache_parity.json`)**:
  - `connected_4room` cold (incl. GLB export): `0.20096 s` (`0/4` hits), GLB reload **`valid=True`**, navigation **`navigable` (`reachable=1.0`, `1` component)**
  - `connected_4room` warm: `0.15859 s` (**`4/4` cache hits**, `identical=True`)
  - `disconnected_2comp`: honestly reported **`2` components**, `status=partially_navigable`
- **90-second synthetic window planner dry-run (`window_planner_dry_run_90s.json`, planning estimates only)**: `8` windows, `1` segment, `16` max frames/window, est CPU RAM `3540.0 MB`, est peak VRAM `8640.0 MB`, est GPU `416.0 s`, est CPU `92.0 s`, `fits_budget=True`.
- **Offline Playwright House Mode verification (`house_studio_playwright_report.json`)**: `console_errors=0`, `failed_requests=0`, `http_400_plus=0`, `external_blocked=0`, **`9/9` unique PNGs**, doorway traversal allowed, solid wall blocked, cross-room edit save/reload persisted.
- **Inference cache health (`tools/cache_audit.py --verify-inference`)**: **`4/4` healthy** (`0` deleted, `0` corrupt, `0` digest mismatches).
- **Telemetry fix (`src/pipeline_runner.py`)**: root cause of V2.8.2 `stages_s={}` / `texture_cache=null` was aggregation lookup mismatch (`run_manifest.json` had valid stage timings & `w2w_tex_cache_v2` records); `run_project()` now always writes top-level `stages_s`, `performance`, and non-null `texture_cache`.
- Details: `docs/engine_v3_0_*.md`.

## 2027-01-02 - Engine V2.8.2 4-room ablation, controlled perf proof, cache parity & regression suite

- **Fresh single-run suite (`outputs/test_suite_x3mbp1o0/receipt.json`, `2027-01-02T11:16:09Z → 11:20:43Z`, exit `0`)**: Python **`407 passed, 2 skipped`** (`227.032 s`), Node **`23/23`** (`1.018 s`), **`6/6`** strict GLBs (`45.620 s`), `4/4` inference caches healthy. Unity Editor not installed.
- **Controlled 20-trial alternating subprocess perf (`V2.8.0` vs `V2.8.1`)**: `room_01` `11.186→11.255 s (+0.6%)`, `room_02` `15.026→14.997 s (−0.2%)`, `friend_bedroom_01` `14.096→14.916 s (+5.8%)`, `friend_bedroom_02` `9.735→9.417 s (−3.3%)`; combined **`50.043 → 50.585 s (+1.1%)`**, post-GC RSS flat `147.9–155.4 MB`.
- **Cold → Warm cache parity (`w2w_tex_cache_v2`, `0` manifest diffs on all 4 rooms)**: `room_01` `15.775→10.215 s`, `room_02` `20.651→11.898 s`, `friend_bedroom_01` `17.605→10.112 s`, `friend_bedroom_02` `17.109→9.587 s` (**`71.140 → 41.812 s`, `−41.2%`**).
- **4-room fixed-denominator eval (`v2_8_1 → v2_8_2_clean`)**:
  - `room_01` (`n=102`): `33/102`, `mIoU 0.5402`, `zIoU 0.1748`, `cErr 0.0696`, `vol 0.01695 m³`, `pen=1`, `cDoor=1, aInt=0`, `reachable=0.9745`.
  - `room_02` (`n=172`): `71/172`, `mIoU 0.4749`, `zIoU 0.1960`, `cErr 0.0778`, `vol 0.00991 m³`, `pen=0`, `cDoor=0, aInt=0`, **`reachable=1.0000`**.
  - `friend_bedroom_01` (`n=143`): `57/143`, `mIoU 0.4626`, `zIoU 0.1844`, `cErr 0.0828`, `vol 0.27197 m³`, `pen=0`, **`cDoor=0, aInt=1`**, `reachable=0.7755`.
  - `friend_bedroom_02` (post-blind dev, `n=141`): `60/141`, **`mIoU 0.5780`**, `zIoU 0.2460`, **`cErr 0.0706`**, **`vol 0.00000 m³` (`−100.0%` vs V2.6.5)**, `pen=0`, **`cDoor=1, aInt=1`**, `reachable=0.4795` (common `n=60`: `0.4709 → 0.5780`, **`+10.71 pp`**; LOCO `without_appliance` `n=49`: **`0.5258 → 0.5484`, `+2.261 pp`**).
- Details: `docs/engine_v2_8_2_*.md`, `docs/engine_v3_0_synthetic_readiness.md`.

## 2027-01-02 - Engine V2.8.1 4-room ablation, cache parity, containment & regression suite

- **Fresh single-run suite (`outputs/test_suite_18x6a265/receipt.json`, `2027-01-02T10:35:06Z → 10:37:19Z`, exit `0`)**: Python **`399 passed, 2 skipped`** (`101.395 s`), Node **`23/23`** (`0.596 s`), **`6/6`** strict GLBs (`30.051 s`), `4/4` inference caches healthy. Unity Editor runtime pending.
- **Cold → Warm cache parity (`w2w_tex_cache_v2`, `0` manifest diffs on all 4 rooms)**:
  - `room_01`: `22.719 → 16.966 s` (`−25.3%`, tex `9.875 → 1.043 s`, `diffs=0`)
  - `room_02`: `50.875 → 27.949 s` (`−45.1%`, tex `25.444 → 2.024 s`, `diffs=0`)
  - `friend_bedroom_01`: `45.104 → 25.805 s` (`−42.8%`, tex `20.730 → 1.511 s`, `diffs=0`)
  - `friend_bedroom_02`: `45.424 → 24.255 s` (`−46.6%`, tex `22.002 → 1.513 s`, `diffs=0`)
- **4-room fixed-denominator eval (`v2_6_5 → v2_8_0 → v2_8_1_clean`)**:
  - `room_01` (`n=102`): `33/102`, **`mIoU 0.5385 → 0.5402 (+0.172 pp)`**, `zIoU 0.1742 → 0.1748`, `cErr 0.0699 → 0.0696`, `vol 0.01695 m³`, `pen=1` (`Appliance_01`, `0.02979 m³`), `obsD=1`.
  - `room_02` (`n=172`): `71/172`, `mIoU 0.4749`, `zIoU 0.1960`, `cErr 0.0778`, `vol 0.00991 m³`, **`pen=0`**, `obsD=0` (zero regression).
  - `friend_bedroom_01` (`n=143`): `57/143`, `mIoU 0.4626`, `zIoU 0.1844`, `cErr 0.0828`, `vol 0.27485 m³`, **`pen=0`**, `obsD=1` (zero regression).
  - `friend_bedroom_02` (post-blind dev, `n=141`): `v2_6_5` `81/141 mIoU 0.4155 zIoU 0.2387 vol 0.77365 m³` → `v2_8_0` `68/141 mIoU 0.5172 zIoU 0.2494 vol 0.28917 m³` → `v2_8_1_conc` `68/141 mIoU 0.5122 pen=0` → `v2_8_1_curt` `64/141 mIoU 0.5546 pen=2` → **`v2_8_1_clean` `64/141 mIoU 0.5469 zIoU 0.2482 cErr 0.0750 vol 0.12540 m³ (−83.8% vs V2.6.5) pen=0 outV=0.0000 m³ obsD=2`** (common `n=64`: `0.4486 → 0.5469`, **`+9.83 pp`**; LOCO `without_appliance` `n=53`: **`0.4946 → 0.5130`, `+1.835 pp`**).
- **Scale uncertainty (`metric_scale_audit.json`, Mode A statistical priors only)**: `room_01` `12.02% 1σ` (`low`), `room_02` `7.52%` (`medium`), `friend_bedroom_01` `8.30%` (`medium`, rejected `door_2` outlier), `friend_bedroom_02` `6.90%` (`medium`).
- Details: `docs/engine_v2_8_1_{scale_audit,geometry_report,object_evaluation,regression_report,release_assessment}.md`.

## 2027-01-02 - Engine V2.8.0 4-room ablation, cache parity & floor visibility accounting

- **Cold → Warm cache parity (`w2w_tex_cache_v2`, recursive JSON diff)**:
  - `room_01`: `41.10 → 23.53 s` (`−42.7%`, `diffs=0`)
  - `room_02`: `52.54 → 27.88 s` (`−46.9%`, `diffs=0`)
  - `friend_bedroom_01`: `25.09 → 14.58 s` (`−41.9%`, `diffs=0`)
  - `friend_bedroom_02`: `26.44 → 14.41 s` (`−45.5%`, `diffs=0`; down from `12` missing `texture_source` diffs in V2.6.5)
- **4-room fixed-denominator eval (`v2_6_5 → v2_8_clean`)**:
  - `room_01` (`n=102`): `33/102`, `mIoU 0.5385`, `zIoU 0.1742`, `cErr 0.0699`, `vol 0.0169 m³` (common `n=33`, `Δ=0.0000`).
  - `room_02` (`n=172`): `71/172`, `mIoU 0.4749`, `zIoU 0.1960`, `cErr 0.0778`, `vol 0.0099 m³` (common `n=71`, `Δ=0.0000`).
  - `friend_bedroom_01` (`n=143`): `57/143`, `mIoU 0.4626`, `zIoU 0.1844`, `cErr 0.0828`, `vol 0.2748 m³` (common `n=57`, `Δ=0.0000`).
  - `friend_bedroom_02` (post-blind dev, `n=141`): `v2_6_5` `81/141 mIoU 0.4155 zIoU 0.2387 vol 0.7736 m³` → `v2_8_1` `76/141 mIoU 0.5040 zIoU 0.2717 cErr 0.0759 vol 0.5077 m³` → `v2_8_2` `74/141 mIoU 0.5129 zIoU 0.2692 vol 0.2892 m³` → **`v2_8_clean` `68/141 mIoU 0.5172 zIoU 0.2494 cErr 0.0793 vol 0.2892 m³` (`6W/1D/2Amb/0Win/10P`, common `n=68` `+0.0778`, unresolved `4 → 1`)**.
- **Floor visibility reconciliation (`friend_bedroom_02`, `camera_frustum_raycast`)**: exact `navigable_free=6.5280 m²` vs `grid_free=6.4903 m²` (`Δ = −0.0377 m²`), `conservation_error=0.0 m²` at `0.11/0.22/0.33 m` (`34.44% / 38.69% / 32.79%`).
- Details: `docs/engine_v2_8_{cache_logic_audit,semantic_improvements,geometry_improvements,generalization_report,release_assessment}.md`.

## 2027-01-02 - V2.7 blind external validation (`friend_bedroom_02`, frozen `v2_6_5_rc1` @ `ae432ef`)

- **GPU session (`a9b254b5a58e4d77802a33ba665d621a`, Tesla T4, `allow_downloads=false`, released `active_assignments=0`)**: `selection 58.54 s`, `vggt 82.75 s` (`9.75 GiB` alloc / `13.96 GiB` res), `dino 35.45 s` (`264→233`), `sam 14.01 s` (`16/16` masks); total `190.74 s`.
- **Capture quality**: `1080×1920`, `59.99 fps`, `19.60 s`, `median_sharpness=736.13`, `blurry=0.0`, `weak_overlap=1/23`, `repaired_cameras=0/16`.
- **8-version fixed-denominator replay (`n=141`, identical raw predictions `22/22` SHA-256 verified)**:
  - `legacy`: `9.9059 m²`, `ceil 2.581 m`, `6/2/0/1/12`, `vol 0.7414 m³`, `83/141`, `mIoU 0.3945`, `zIoU 0.2322`, `cErr 0.1071`.
  - `v2_5`–`v2_6_2`: `9.8539 m²`, `ceil 2.594 m`, `6/2/0/1/12`, `vol 0.7736 m³`, `85/141`, `mIoU 0.4005`, `zIoU 0.2414`, `cErr 0.1051`.
  - `v2_6_3`–`v2_6_5`: `9.8539 m²`, `ceil 2.594 m`, `6/2/0/1/12`, `vol 0.7736 m³`, `phys_ov 6`, `81/141`, `mIoU 0.4155`, `zIoU 0.2387`, `cErr 0.1022`.
- **Common-obs separation**: `legacy → v2_6_5` (`n=79`): `0.4096 → 0.4219 (+0.0123)`; `v2_6_2 → v2_6_5` (`n=81`): `0.4155 → 0.4155 (Δ=0.0000)` (4 dropped `tv` matches after thinning `Tv_01`).
- **Local CPU timing & floor visibility (`v2_6_5`)**: cold `87.22 s` → warm `15.45 s` (`−82.3%`; warm cache hit bug omits `props[i].texture_source`); raycasted direct free floor `3.2215 m²` (`48.57%`), occluded `3.4110 m²`.
- Details: `docs/external_blind_02_validation_report.md`, `docs/v2_7_generalization_assessment.md`.

## 2027-01-01 - V2.7 final authorization readiness verification

- **4-dir frozen source equivalence (`src/`, `viewer/`, `tools/`, `tests/` vs `ae432ef`)**: original raw hash **`7e09bd56...` reproduced bit-for-bit (`True`)**; immutable canonical Git-blob LF hash **`15ba362e...`** (`127` exact, `23` CRLF-only text, `0` content/binary/missing diffs, `7` allowlisted post-freeze `tools/`+`tests/` files).
- **Strict preflight gate tests (`tests/test_preflight_gate.py`)**: **`6/6 passed` (`0.08 s`)**. Details: `docs/v2_7_final_authorization_readiness.md`.

## 2027-01-01 - V2.7 post-cleanup preflight replay & full regression suite

- **Full suite (`outputs/test_suite_avyrz8id/receipt.json`, exit `0`)**: Python **`376 passed, 2 skipped`** (`66.63 s`), Node **`23/23`** (`323.5 ms`), **`6/6`** strict GLBs (`21.72 s`).
- **Cached 3-room replay vs frozen V2.6.5**: `room_01` `33/102` (`mIoU 0.5385`, `28.70 s`), `room_02` `71/172` (`mIoU 0.4749`, `33.96 s`), `friend_bedroom_01` `57/143` (`mIoU 0.4626`, `18.63 s`) — exact match across geometry, transforms, openings, and metrics.
- **Quarantine & canonical GLBs**: `7,758/7,758` SHA-256 verified; `246/246` canonical GLBs matched (`6/6` loadable). Details: `docs/v2_7_post_cleanup_preflight.md`.

## 2027-01-01 - Project Cleanup Stage B storage accounting (reversible quarantine, zero deletions)

- Active workspace (excl. `.git`): `8,418.88 MB (30,996 files)` → **`5,372.77 MB (23,241 files)`** (`−3,046.11 MB` / `−36.2%`).
- Reversibly quarantined (`<USER_HOME>\Walk2World_Quarantine\20270101_stage_b\`): **`7,758` files / `3,056.79 MB`** (`webgl_*` `726.08 MB`, perf/mem runs `1,523.06 MB`, duplicate `validation_*` GLBs `807.64 MB`).
- Post-move SHA-256 verification: **`7,758 / 7,758` matched**. Physical disk reclaimed: **`0` bytes** (same volume `C:\`).
- Deferred historical archive candidates: `21` dirs / `2,380.61 MB`. Details: `docs/project_cleanup_stage_b.md`.

## 2027-01-01 - Engine V2.6.5 RC1 isolated 3×3 cold/warm perf, 24-run memory soak & determinism (`ae432ef`)

- **Fresh single-run suite (`outputs/test_suite_z386n_of/receipt.json`, `2027-01-01T17:27:07Z → 17:30:45Z`, exit `0`)**: Python **`372 passed, 2 skipped`** (`90.40 s`), Node **`23/23`** (`331.8 ms`), **`6/6`** strict GLBs (`35.32 s`).
- **Isolated 3× Cold (`hit=False`) vs 3× Warm (`hit=True`) (`perf_isolated_3x3_v265.json`)**:
  - `room_01`: cold median `23.64 s` (`22.66–33.82`, tex `9.56–10.43 s`) vs warm `14.03–47.68 s` (tex `1.08–1.97 s`; trials #2/#3 hit transient OS CPU contention).
  - `room_02`: cold median `41.31 s` (`28.66–81.91`, tex `14.42–32.87 s`) vs warm median **`16.12 s`** (`stdev 0.017 s`, tex `1.61–1.72 s`, **`−61.0%`**).
  - `friend_bedroom_01`: cold median `26.27 s` (`24.68–33.66`, tex `11.52–12.21 s`) vs warm median **`14.60 s`** (`stdev 0.116 s`, tex `1.19–1.22 s`, **`−44.4%`**).
- **24-run mixed-room memory soak (`memory_loop_24run_v265.json`)**: early cycles 2–3 median **`256.05 MB`** → late cycles 7–8 **`254.01 MB`** (**`Δ = −2.04 MB`**), OS handles **`404 → 404` (`Δ = 0`)**, peak RSS flat **`1424.02 MB`**, late median wall **`15.84 s`**.
- **Repeated-run determinism**: `room_01`, `room_02`, `friend_bedroom_01` — **`3/3 byte_identical = True`**.
- **Complete matched + unmatched obs exports**: `room_01 33+69=102`, `room_02 71+101=172`, `friend_bedroom_01 57+86=143`.

## 2027-01-01 - Engine V2.6.5 fixed-denominator parity, floor visibility, cold/warm perf & 12-run memory loop

- **Fresh single-run test suite (`outputs/test_suite_or2v2o8q/receipt.json`, `2027-01-01T16:43:03Z → 16:47:27Z`, exit `0`)**: Python **`367 passed, 2 skipped`** (`186.42 s`), Node **`22/22`** (`581.4 ms`), **`6/6`** strict GLB exports (`34.09 s`).
- **Fixed-denominator parity (V2.6.4 → V2.6.5)**:
  - `room_01`: `33/102`, `mIoU=0.5385`, `zIoU=0.1742`, common Δ **`0.0000`** (`33/33`), `unres=1`, dedup merged `1`, **abstained** (`margin=0.1039 < 0.25`).
  - `room_02`: `71/172`, `mIoU=0.4749`, `zIoU=0.1960`, common Δ **`0.0000`** (`71/71`), `unres=0`, dedup merged `0`, `selected=current_fitted`.
  - `friend_bedroom_01`: `57/143`, `mIoU=0.4626`, `zIoU=0.1844`, common Δ **`0.0000`** (`57/57`), `raw=0.51781 m³`, `phys=0.27485 m³`, `unres=0`, dedup merged `1`.
- **Raycasted actual floor visibility**: `room_01` `9.9839 m²` (**91.36%** of free, `0.9437 m²` occluded); `room_02` `16.6650 m²` (**90.62%**, `1.7240 m²` occluded); `friend_bedroom_01` `6.0241 m²` (**78.12%**, `1.6868 m²` occluded).
- **Cold → Warm perf (`perf_cold_warm_v265.json`)**: `room_01` `15.47 → 9.37 s` (warm median), `room_02` `20.04 → 11.13 s`, `friend_bedroom_01` `17.79 → 10.19 s`.
- **12-run mixed-room memory loop (`memory_loop_12run_v265.json`)**: peak RSS flat **`1247.56 MB`**, post-GC RSS `196.86 → 248.02 MB` (`+51.16 MB`), private commit `1122.75 → 1170.39 MB` (`+47.64 MB`), cycle 4 median **`10.096 s`**.
- Full details: `docs/engine_v2_6_5_report.md`, `docs/memory_stability_report.md`.

## 2026-12-26 - Engine V2.6.4 controlled alternating perf, memory stability & exact floor coverage

- **Fresh single-run test suite (`outputs/test_suite__p3dqbw1/receipt.json`, exit `0`)**: Python **`360 passed, 2 skipped`** (`57.65 s`), Node **`22/22`** (`281.0 ms`), `6/6` strict GLB exports (`22.21 s`).
- **Controlled alternating warm perf (`room_01`, zero `tracemalloc`)**: `V2.6.2` **`9.685 s`** (`9.55, 9.82`), `V2.6.3` **`9.335 s`** (`9.34, 9.33`), `V2.6.4` **`9.370 s`** (`9.35, 9.39`).
- **V2.6.4 Cold → Warm**: `room_01` `15.83 → 9.69 s`, `room_02` `20.41 → 11.22 s`, `friend_bedroom_01` `17.61 → 10.23 s`.
- **Memory stability (`docs/memory_stability_report.md`)**: live RSS post-GC `151.2 → 156.6 MB`, commit `1094.7 → 1097.2 MB`, peak `571.0 → 587.1 MB` (zero leak).
- **Exact floor coverage**: `room_01 3.6845 / 14.8516 m²`, `room_02 4.7461 / 22.9862 m²`, `friend_bedroom_01 4.4694 / 13.0121 m²`.
- **Stage-pure mirror collision (`friend_bedroom_01`)**: raw **`0.51781 m³`** (exact V2.6.2 match) → phys **`0.27485 m³`** (`−46.9%`, `0` unresolved).
- Full details: `docs/engine_v2_6_4_report.md`.

## 2026-12-26 - Engine V2.6.3 6-way fixed-denominator benchmark & cold vs 3× warm cache trials

- **Fixed-denominator 6-way eval (`room_01=102`, `room_02=172`, `friend_bedroom_01=143`)**:
  - `room_01`: `33/102`, `mIoU=0.5385`, `zIoU=0.1742`, `cErr=0.0699`, `physVol=0.01695 m³`, `unres=1` (zero regression).
  - `room_02`: `71/172`, **`mIoU=0.4749 (+0.0169 vs V2.6.2)`**, **`cErr=0.0778 (−7.6%)`**, max wall-attach **`0.678 → 0.400 m`**, `physVol=0.00991 m³`, **`unres=0`**.
  - `friend_bedroom_01`: `57/143`, `mIoU=0.4626` (front-mounted thin mirror trade-off vs `0.4884`), `asm=2`, **`physVol=0.51781 → 0.27485 m³ (−46.9%)`**, **`unres=0`**.
- **Cold vs 3× Warm derivative texture cache (`cold_warm_geometry_equivalent=true` on all 3 rooms)**:
  - `room_01`: cold `43.055 s` → warm median **`27.174 s`** (`27.097–27.777 s`, `textures 17.299 → 1.179–1.422 s`, **`−36.9%`**).
  - `room_02`: cold `51.782 s` → warm median **`33.576 s`** (`29.135–34.108 s`, `textures 26.161 → 1.906–2.136 s`, **`−35.2%`**).
  - `friend_bedroom_01`: cold `51.839 s` → warm median **`31.199 s`** (`30.656–32.459 s`, `textures 22.476 → 1.505–1.697 s`, **`−39.8%`**).
- Full details: `docs/engine_v2_6_3_report.md`.

## 2026-12-26 - Engine V2.6.2 5-way fixed-denominator benchmark & cold/warm texture cache

- **Full regression (`outputs/test_suite_u4ohahdx/receipt.json`, exit `0`)**: Python **`351 passed, 2 skipped`** (`103.11 s`), Node **`21/21`** (`505.9 ms`), `6/6` strict GLB exports.
- **Cold vs Warm derivative texture cache (`src/texture_cache.py`, identical quality)**:
  - `room_01`: `19.71 → 12.71 s` (`textures: 7.471 → 0.848 s`, **`−35.5%`**)
  - `room_02`: `28.80 → 19.31 s` (`textures: 11.021 → 1.326 s`, **`−33.0%`**)
  - `friend_bedroom_01`: `23.26 → 15.05 s` (`textures: 9.153 → 0.949 s`, **`−35.3%`**)
- **Fixed-denominator 5-way eval (`room_01=102`, `room_02=172`, `friend_bedroom_01=143`)**:
  - `room_01` V2.5–V2.6.2: `33/102`, `mIoU=0.5385`, `zIoU=0.1742`, `cErr=0.0699` (Legacy `15/102`, `0.3624`).
  - `room_02` V2.5–V2.6.2: `74/172`, `mIoU=0.4580`, `zIoU=0.1971`, `cErr=0.0842` (Legacy `81/172`, `0.5009`).
  - `friend_bedroom_01`: V2.6 `69/143 mIoU=0.4634 cErr=0.1081` → V2.6.1 `61/143 mIoU=0.4701 cErr=0.0822` → **V2.6.2 `57/143 mIoU=0.4884 zIoU=0.1947 cErr=0.0791`** (`doors: 1→0`, `amb: 1`, `asm_reviews: 1`, `V2.6.1→V2.6.2` common `n=57` **`+0.0227`**; `V2.6→V2.6.2` `46/47` identical).
- Full details: `docs/engine_v2_6_2_report.md`, `docs/evaluation_methodology.md`.

## 2026-12-26 - Stage-level CPU profiling & post-fix invariance (Engine V2.6.1)

- **Baseline → post-fix profiler (`tracemalloc` + `time.perf_counter()`, cached Mode A, identical quality)**:
  - `room_01`: `reconstruct 6.021 → 5.813 s`, `overlap 0.7 ms`, `reproj 0.560 → 0.552 s`, `peak RAM 426.4 MB` (`6 props, 28 matched, IoU=0.5793`).
  - `room_02`: `reconstruct 6.025 → 6.028 s`, `overlap 1.6 ms`, `reproj 0.344 → 0.337 s`, `peak RAM 396.0 MB` (`15 props, 61 matched, IoU=0.4756`).
  - `friend_bedroom_01`: `reconstruct 6.602 → 6.641 s`, `overlap 1.4 ms`, `reproj 0.378 → 0.374 s`, `peak RAM 427.5 MB` (`11 props, 45 matched, IoU=0.5423`).
- **Bottleneck confirmed**: texture extraction + 3-mode GLB export account for `~90–92%` (`~75–85 s`) of full `run_project` runtime. Details: `docs/performance_optimization_report.md`.

## 2026-12-26 - Engine V2.6.1 uniform 4-way cross-house benchmark (cached Mode A, strict 1-to-1 eval)

- **Full regression (`outputs/test_suite_2s3_a9p5/receipt.json`, exit `0`)**: Python **`342 passed, 2 skipped`** (`154.57 s`), Node **`21/21`** (`638.1 ms`), `6/6` strict GLB exports (`44.43 s`), offline Chromium (`outputs/webgl_iroer8ju`, exit `0`), Unity static `3/3`, Playwright **`21` screenshots / `0` console errors / `0` failed requests**.
- **Uniform 4-way comparison (identical inputs & identical `evaluate_reprojection_consistency(..., repair_poses=True, one_to_one=True)`)**:
  - `room_01`: Legacy `14.9966 m² / 6/0/0/9 / prob=2 / 29/65 IoU=0.5006 cErr=0.0737` → V2.5/V2.6/V2.6.1 **`14.8516 m² / 6/2/0/6 / prob=0 / 28/65 IoU=0.5793 cErr=0.0705`**.
  - `room_02`: Legacy `19.6225 m² / 6/1/1/17 / prob=3 / 70/154 IoU=0.5170 cErr=0.0667` → V2.5/V2.6/V2.6.1 **`22.9862 m² / 6/1/1/15 / prob=0 / 61/154 IoU=0.4756 cErr=0.0625`**.
  - `friend_bedroom_01`: Legacy `13.5345 m² / 10/1/0/15 / prob=3 / vol=0.3292 / 64/112 IoU=0.4624 cErr=0.1030` → V2.5/V2.6 `13.0121 m² / 4/1/0/14 / prob=7 / vol=0.5965 / 52/103 IoU=0.5182 cErr=0.1087` → **V2.6.1 `13.0121 m² / 4/1/0/11 / rej=2 / prob=0 (leg=3) / vol=0.3293 (non-mirror 0.0863) / 45/98 IoU=0.5423 cErr=0.0776`**.
- **GLB sizes (V2.6.1)**: `room_01` `19 KB / 1.97 MB / 5.50 MB`; `room_02` `31 KB / 3.75 MB / 7.47 MB`; `friend_bedroom_01` `19 KB / 3.17 MB / 6.77 MB`.
- **Note**: `friend_bedroom_01` has no tape measurements; reprojection denominator shifted `103 → 98` after rejecting `Appliance_02`/`Stove_01` and refining `Tv_01`. Full details: `docs/engine_v2_6_1_report.md`.

## 2026-12-26 - External unseen-house development room 1 (real Tesla T4, Mode A)

- **Batch**: `fe291902417341979592afdba0507ae4` (`iPhone 15 Pro`, `1080×1920`, `59.99 fps`, `33.32 s`, `balance=0.0`, `allow_downloads=false`, `triposr=false`).
- **GPU stages**: `selection` `89.95 s`, `vggt` `82.37 s` (`9.75 GB` alloc / `13.96 GB` res), `dino` `36.66 s` (`287→248`), `sam` `16.24 s` (`16/16` masks); total GPU `3m45s`, session `10m23s`.
- **Mirror depth audit (`8/8`)**: `ratio 0.966–1.025`, `0` false depth behind mirror.
- **Comparison (identical T4 predictions)**: Legacy `10W/1D/0W/15P` (`13.53 m²`, `2.613 m`, `5` prob overlaps) → V2.5/V2.6 `4W/1D/0W/14P` (`13.01 m²`, `2.760 m`, `7` prob overlaps, `Tv_02` `tv→laptop`, `unmatched=['Counter_01','Sink_01']`).
- **Matching vs geometry (same V2.6 geometry)**: greedy `uniq=62, proj=83, multi=17, IoU=0.4408, cErr=0.1118` → 1-to-1 `uniq=64, proj=64, multi=0, ambig=52, IoU=0.4976, cErr=0.1040`.

## 2026-12-25 - Engine V2.6 strict 1-to-1 reprojection & external video preflight

- **Final frozen-tree suite (`outputs/test_suite_rqdd0ds6/receipt.json`, exit `0`)**: Python **`333 passed, 2 skipped`** (`90.91 s`), Node **`20/20`** (`321.3 ms`), `6/6` strict GLB exports, offline Chromium (`outputs/webgl_15hidp49`, exit `0`), Playwright V2.6 kitchen walkthrough framing verified (`4.2 m` clear, major appliances/openings framed), **`231/231`** hashes, `review_changes` **`19 changed, 0 flagged`**.
- **Engine V2.6 Mode A metrics (cached real T4 inputs, public-safe)**:
  - `room_01` Bedroom (`14.8516 m²`, `6W/2D/0W/6P`, `53.6 s`, `429.2 MB`): `overlaps: 0 prob / 2 grazing`; `unique_matched = 32/88` (`36.36%`), `multi_assigned = 0`, `ambiguous = 11`, `mean IoU = 0.5450`, `cErr = 0.0692`, `unmatched = []`.
  - `room_02` Kitchen (`22.9862 m²`, `6W/1D/1W/15P`, `68.38 s`, `397.7 MB`): `overlaps: 0 prob / 1 review`; `unique_matched = 66/162` (`40.74%`), `multi_assigned = 0` (`11 → 0`), `ambiguous = 33`, `mean IoU = 0.4675` (`+3.21 pp` vs V2.5), `cErr = 0.0712` (`−1.63 pp` vs V2.5), `unmatched = []`.
- **External development clip preflight (CPU-only, private video gitignored)**: `1080×1920`, `59.99 fps`, `33.32 s`, `yuvj420p`, `sharpness = 472.77`, `brightness = 132.53`, `weak_overlap_pairs = 13/23` (`passed = true`).

## 2026-12-25 - Engine V2.5 structural decomposition, furniture completion & colour-independent fabric

- **Final frozen-tree suite (`outputs/test_suite_96fcxru3/receipt.json`, exit `0`)**:
  Python **`323 passed, 2 skipped`** (`57.655 s`), Node **`19/19`** (`196.1 ms`),
  `6/6` strict GLB exports (`21.035 s`), offline Chromium (`outputs/webgl_avs8fcm9`, exit `0`),
  **`231/231`** original SHA-256 hashes matched, `review_changes` **`14 changed, 0 flagged`**.
- **Engine V2.5 metrics (Mode A, cached real T4 inputs, public-safe)**:
  - `room_01` Bedroom (`14.8516 m²`, `6W/2D/0W/6P`, `18.73 s`, `429.2 MB`):
    `Bed_01` `1.292×0.613×1.313 m → 1.535×0.613×1.620 m` (`Wall_02` gap `0.032 m`);
    `overlaps: 0 prob / 2 grazing`; `unique_matched = 32/88` (`36.36%`), `mean IoU = 0.5496`,
    `p90 cErr = 12.03%`, `unmatched=[]`; `Bed_01_bedcover_albedo.png` (`material_cluster_fabric`,
    `frame_006.jpg`, zero hue bias).
  - `room_02` Kitchen (`22.9862 m²`, `6W/1D/1W/15P`, `27.01 s`, `397.7 MB`):
    `Counter_04` decomposed (`0.947 m` lower + `0.40 m` gap + `Counter_04_Shelf_01` `1.413 m`,
    `conf=0.902`); `overlaps: 0 prob / 1 review` (`invalid_appliance_interpenetration: 2 → 0`,
    `embedded_sink_in_counter=1`, `resting_on_counter=1`); `unique_matched = 65/162` (`40.12%`,
    `79` proj), `mean IoU = 0.4354`, `unmatched=[]`.
- **Visual audit (`capture_v25_audit.py`)**: **`11/11` passed**, `0` console errors, `0` failed requests;
  walkthrough clear sightlines: Bedroom `2.76 m → 2.52 m`, Kitchen `4.20 m → 3.96 m`.
- **Packages**: Package A `11.93 MB` (`40` unique entries, `0` duplicates, `0` broken links) & Package B (`44` checksummed files, `0` broken links).

## 2026-12-25 - Engine V2.4 visual/physical audit fixes & 70/30 held-out PnP validation

- **Final frozen-tree suite (`outputs/test_suite_l5i9jics/receipt.json`, exit `0`)**:
  Python **`320 passed, 2 skipped`** (`57.16 s`), Node **`19/19`** (`186.2 ms`),
  `6/6` strict GLB exports (`21.383 s`), Playwright walkthrough audit **`11/11`**,
  offline Chromium (`outputs/webgl_r1kgftgn`, exit `0`, `17 s`), **`231/231`** hashes.
- **CI baseline**: `a02a871` **completed / success** via GitHub Actions API.
- **Engine V2.4 metrics (Mode A, cached real T4 inputs)**:
  - `room_01` Bedroom (`14.8516 m²`, `6W/2D/0W/6P`, `13` held-out PnP poses):
    `unique_matched = 31/88` (`35.23%`), `mean IoU = 0.5715` (`new=28`, `IoU=0.6004`,
    `p90 cErr=8.11%`), `unmatched=[]`, `overlaps: 0 prob / 1 grazing`.
  - `room_02` Kitchen (`22.9862 m²`, `6W/1D/1W/14P`, `1` held-out PnP pose):
    `unique_matched = 61/162` (`75` proj, `37.65%`), `common=42: 0.4014 → 0.5142` IoU,
    `unmatched=[]` (`Microwave_01` fixed!), honest overlaps: `2`
    `invalid_appliance_interpenetration`, `1` `partially_embedded_appliance_review`,
    `1` `embedded_sink_in_counter`, `1` `resting_on_counter`.
- **Early PnP A/B (`room_01`)**: identical geometry with/without early repair.

## 2026-12-25 - Engine V2.3 PnP pose repair, multi-view reprojection, overlaps & semantics

- **Final frozen-tree suite (`outputs/test_suite_w9c53yvj/receipt.json`, exit `0`)**:
  Python **`316 passed, 2 skipped`** (`91.00 s`), Node **`18/18`** (`160.3 ms`),
  `6/6` strict GLB exports (`24.855 s`), offline Chromium (`outputs/webgl_uqmv65vc`,
  exit `0`, `21 s`), **`231/231` original SHA-256 hashes matched**.
- **Baseline frozen-tree suite on `75ef530`** (`outputs/test_suite_4tgg0uik/receipt.json`, exit `0`; GitHub Actions **`success`**).
- **Engine V2.3 reprojection, overlaps & runtime (Mode A, cached real T4 inputs)**:
  - `room_01` Bedroom (`14.8516 m²`, `6W/2D/0W/6P`, `24.86 s`, `429 MB`):
    `14/16` poses repaired; matches **`5 → 34`** (`38.64%` cov); mean IoU
    **`0.3746 → 0.5777` (`0.6066` post-ref, `4` props accepted)**; center err
    **`9.13% → 5.45%`**; problematic overlaps **`3 → 0`** (`1` grazing);
    `door=0.7398`, `bed=0.7304`, `wardrobe=0.6702`, `desk=0.6549`,
    `cabinet=0.5962`.
  - `room_02` Kitchen (`22.9862 m²`, `6W/1D/1W/14P`, `34.77 s`, `397 MB`):
    `1/16` pose repaired; matches **`44 → 71`** (`35.19%` cov); mean IoU
    **`0.3968 → 0.4497` (`0.4663` post-ref, `7` props accepted)**; problematic
    overlaps **`0`**; `Counter_01 + Counter_03` merge conf `0.675`;
    `refrigerator=0.7084`, `stove=0.6093`, `cabinet=0.5953`, `window=0.3998`.

## 2026-12-25 - Engine V2.2 kitchen overlap cleanup, reprojection & `310/2` suite

- **Full regression (`outputs/test_suite_0vha8s53/receipt.json`, exit `0`)**:
  Python **`310 passed, 2 skipped`** (`157.14 s`, process `161.951 s`), Node
  **`17 passed`** (`427.8 ms`, process `0.611 s`), `6/6` strict saved-GLB
  exports (`62.374 s`).
- **Original artifacts**: **`231/231` SHA-256 matched, `0` mismatched**.
- **Engine V2.2 overlap & multi-view reprojection (cached T4 CPU, Mode A)**:
  - `room_02` kitchen (`22.9862 m²`, `6W/1D/1W/14P`): total overlaps **`7 → 4`**,
    problematic overlaps **`2 → 1 → 0`** (all `4` remaining are valid
    `supported_appliance`), `Cabinet_03 × Cabinet_06` merged losslessly, `44`
    reprojection matches (`mean IoU = 0.3968`, `mean center err = 5.72%`).
  - `room_01` bedroom (`14.8516 m²`, `6W/2D/0W/7P`): total overlaps **`4 → 3`**,
    `Desk_01 × Counter_01` merged losslessly, `5` reprojection matches
    (`mean IoU = 0.3746`, `mean center err = 9.13%`).
- **Live WebGL Studio**: Engine V2.2 Kitchen & Bedroom screenshots visually
  confirmed (`0` console errors, `0` failed requests).

## 2026-12-25 - Engine V2.1 controlled factorial ablation, 24-scenario suite & `304/2` suite

- **Full regression (`outputs/test_suite_1zi1gw63/receipt.json`, exit `0`)**:
  Python **`304 passed, 2 skipped`** (`127.35 s`, process `132.016 s`), Node
  **`17 passed`** (`244.17 ms`, process `0.352 s`), `6/6` strict saved-GLB
  exports (`31.916 s`).
- **Offline Chromium Studio (`outputs/webgl_obp_4_oh`, exit `0`)**: passed
  `--headless --offline --sample`.
- **Original artifacts**: **`231/231` SHA-256 matched, `0` mismatched**.
- **24-scenario production-path synthetic suite** (`docs/production_path_generalization_report.md`,
  `96` real-pipeline runs, `0` critical errors):
  - `development`: obj dim `3.98% → 2.40% → 2.37%`, IoU `0.8111 → 0.8166`.
  - `validation`: room dim `4.93% → 2.61%`, obj dim `6.29% → 2.11%`, IoU
    `0.8723 → 0.9197`, opening P/R `0.875/0.875 → 1.000/1.000`.
  - `held_out_synthetic`: room dim `4.37% → 3.07%`, area `7.77% → 5.12%`,
    IoU `0.8574 → 0.8905`, obj dim `3.96% → 1.94%`, opening P/R `0.938/1.000`.
- **Synthetic `dense_partial_bed_bias` invariance (GT `[1.60, 0.60, 2.00]`)**:
  drift vs `clean_room`: `pooled` `-0.062 m` → `equal_frame` `-0.014 m` →
  `visibility_aware` **`-0.004 m`**.
- **36-combo factorial on `room_02` kitchen (public-safe)**: **`36/36`** retain
  `6` walls, `1` door, `1` window, `17` props, `0` false anchors; `4` unique
  `(area, ceil)` tuples (`19.6225/2.870`, `22.2556/2.650`, `22.9827/3.083`,
  `22.9862/2.692`).
- **Local-only bedroom factorial**: stored strictly inside gitignored
  `outputs/private_eval_reports/bedroom_factorial_v21.json` (zero private
  measurements in Git).

## 2026-12-25 - Engine V2 controlled production ablation & clean `294/2` suite

- **Clean frozen-tree regression suite (`outputs/test_suite_eje_klzr/receipt.json`,
  exit `0`)**: Python **`294 passed, 2 skipped`** (`114.96 s`, process
  `118.268 s`), Node **`17 passed`** (`384.68 ms`, process `0.579 s`), `6/6`
  strict saved-GLB exports (`58.394 s`).
- **Original artifacts**: **`231/231` SHA-256 matched, `0` mismatched**.
- **Production-path synthetic point-cloud benchmark** (`docs/engine_v2_ablation_report.md`,
  `reconstruct_scene` executed directly across 4 scenarios):
  - `ceiling_policy="plane_filtered"` reduced ceiling error **`6.70% → 3.74%`**
    (**`~44%` reduction**) across all 4 scenarios (`clean_room`,
    `tilted_ceiling_masks`, `dense_partial_bed_bias`, `outlier_camera`).
  - `0` critical geometry errors and `1/1` door retained across all scenarios.
- **`room_02` kitchen regression (cached T4 CPU, public-safe)**:
  - `baseline_legacy`: `19.6225 m²`, `2.870 m` ceil, `6W / 1D / 1W / 17P`, `0` critical.
  - `ea_boundary_stat_scale`: `22.9827 m²`, `3.083 m` ceil, `6W / 1D / 1W / 17P`, `0` critical.
  - `combined_v2`: `22.9862 m²`, **`2.692 m`** ceil, `6W / 1D / 1W / 17P`, `0` critical.
- **Local-only private bedroom ablation**: stored strictly inside gitignored
  `outputs/private_eval_reports/bedroom_ablation.json` (zero personal values
  committed).
- **CI**: `af9e084` (`51762182053`), `e7efd3c` (`51760460676`), `430b29e`
  (`51758019798`), `4c60a04` (`51740223839`) all **completed / success**.

## 2026-12-25 - Clean single-run suite (`291/2`), failure taxonomy & Mode B vs C analysis

- **Clean frozen-tree regression suite (`outputs/test_suite_knqbpgxi/receipt.json`,
  exit `0`)**: Python **`291 passed, 2 skipped`** (`87.45 s`, process `90.846 s`),
  Node **`17 passed`** (`362.73 ms`, process `0.518 s`), `6/6` strict saved-GLB
  exports (`57.926 s`).
- **Original artifacts**: **`231/231` SHA-256 matched, `0` mismatched**.
- **Phase 2 Mode A failure taxonomy (`72`-room `synthetic_geometry` suite,
  `outputs/realistic_benchmark_20261225/failure_and_bc_analysis.json`)**:
  `27/72` failures (`37.5%`). Co-occurring failure flags: `low_boundary_iou`
  (`23`), `high_global_or_aniso_scale_error` (`22`), `misclassified_object` (`18`),
  `wall_angle_skew` (`16`), `duplicate_furniture` (`15`),
  `anisotropic_depth_distortion` (`14`), `missing_or_occluded_window` (`12`),
  `false_positive_door` (`6`), `missing_door` (`5`), `adjacent_room_leakage` (`2`).
- **Phase 10 Mode B vs Mode C paired analysis (same `72`-room suite)**:
  Mode B mean room dim **`3.66%`** vs Mode C **`4.52%`** (`mean C-B = +0.87%`);
  Mode C worse on `29/72` scenes, better on `15`, tied on `28`. **`19/29`**
  regressions had ref spread `> 5%` due to anisotropic distortion across
  horizontal vs vertical references.
- **Private physical evaluation (`room_01`)**: executed strictly locally into
  gitignored `outputs/private_eval_reports/bedroom_private_eval_report.json`
  (zero personal dimensions published in Git).
- **CI**: `e7efd3c` (`51760460676`), `430b29e` (`51758019798`), and `4c60a04`
  (`51740223839`) all **completed / success**.

## 2026-12-25 - Realistic 72-room synthetic suite, 4-method scale audit, offline Studio & v2 GLB export

- **Full regression suite**: `outputs/test_suite_ex5e2izk/receipt.json` (`282 passed,
  1 failed` new test trimesh lookup, fixed & rerun `tests/test_studio_v2_export.py`
  `1/1 passed` in `19.46 s`, exit `0`; effective **`283 passed, 2 skipped`**),
  Node **`17 passed`** (`exit 0`), `6/6` strict saved-GLB exports (`exit 0`).
- **Original artifacts**: **`231/231` SHA-256 matched, `0` mismatched**.
- **Offline Playwright Chromium `151.0.7922.34`** (`outputs/webgl_8yb05b35/evidence.json`,
  exit `0`): `offline_mode: true`, `blocked_external_requests: []`, `errors: []`,
  Greybox **`2.09 s`**, Realistic **`2.32 s`**, Stylized **`3.61 s`**.
- **Realistic 72-room independent-error synthetic suite** (`outputs/realistic_benchmark_20261225/report.json`,
  `development=16`, `validation=20`, `held_out_synthetic=36`, **synthetic
  geometry validation only — NOT real-world video accuracy**):

| Bucket | Rooms | Failure rate | Room dim (mean / med / p90 / max) | Boundary IoU (mean / med) | Obj dim (mean / med / p90) | Opening P / R | Exact cls acc |
| --- | ---: | ---: | --- | --- | --- | --- | ---: |
| `mode_a_automatic__synthetic` | 72 | 37.5% | 12.99% / 8.52% / 25.94% / 70.79% | 0.7574 / 0.7853 | 20.96% / 15.52% / 35.51% | 61.20% / 52.89% | 70.23% |
| `mode_b_assisted__synthetic` | 72 | 8.33% | 3.66% / 2.62% / 6.57% / 23.16% | 0.8591 / 0.8951 | 13.06% / 11.74% / 22.92% | 79.01% / 67.36% | 77.39% |
| `mode_c_precision__synthetic` | 72 | 9.72% | 4.52% / 3.33% / 8.92% / 20.89% | 0.8643 / 0.9078 | 12.99% / 11.48% / 21.00% | 78.31% / 67.59% | 76.32% |

  - Mode A by capture quality: `good` `7.97%` (open F1 `0.799`), `moderate`
    `11.87%` (open F1 `0.564`), `poor` `19.61%` (open F1 `0.286`).
  - Held-out synthetic interval coverage (`n=36`, nominal `90%`): **`36/36`
    (`100%`)**, mean relative width **`48.0%`** (conservative; labeled uncalibrated).
- **4-method scale fusion comparison (cached T4 CPU cues, zero GT fed)**:
  - `room_01` (`development`, 5 cues, raw range **`28.2%`**): `weighted_median=4.0160`,
    `huber=4.1094`, `conf_mean=4.1471`, `multi_hyp=4.0068` (**max disagreement `3.49%`**).
  - `room_02` (`regression`, 6 cues, raw range **`34.6%`**): `weighted_median=4.3308`,
    `huber=4.3562`, `conf_mean=4.3557`, `multi_hyp=4.3200` (**max disagreement `0.84%`**).
- **CI**: `430b29e` (`51758019798`) and `4c60a04` (`51740223839`) **completed / success**.

## 2026-12-25 - Generalization architecture, Mode A/B/C separation & statistical scale fusion

- **Full regression suite (`outputs/test_suite_k4ujg_iu/receipt.json`, exit `0`)**:
  Python **`276 passed, 2 skipped`** (`153.34 s`, process `157.256 s`), Node
  **`17 passed`** (`226.65 ms`, process `0.338 s`), `6/6` strict saved-GLB
  exports passed (`32.381 s`).
- **Original artifacts**: **`231/231` SHA-256 hashes matched, `0` mismatched**.
- **Randomized synthetic benchmark** (`outputs/generalization_baseline_20261225/synthetic_benchmark.json`,
  `28` rooms across rectangular/L-shaped/open-plan/irregular layouts &
  bedroom/kitchen/office/living/shop/empty/windowless_shop archetypes, simulated
  `scale_sigma=0.10` — **synthetic validation only, NOT real-world accuracy**):

| Bucket | Rooms | Room dim AbsRel | Ceil AbsRel | Area AbsRel | Boundary IoU | Opening P / R | Object dim AbsRel | Placement err (m) | Exact cls acc | Critical errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `mode_a_automatic__synthetic` | 28 | 6.97% | 6.97% | 13.92% | 0.8667 | 79.46% / 79.46% | 16.24% | 0.3104 | 85.42% | 0 |
| `mode_b_assisted__synthetic` | 28 | 0.00% | 0.00% | 0.00% | 1.0000 | 100.00% / 100.00% | 6.94% | 0.0758 | 95.14% | 0 |
| `mode_c_precision__synthetic` | 28 | 0.00% | 0.00% | 0.001% | 0.99999 | 100.00% / 100.00% | 6.94% | 0.0758 | 95.14% | 0 |

- **Cached CPU Mode A baselines** (`outputs/generalization_baseline_20261225/cached_mode_a_comparison.json`,
  recovered T4 predictions, **zero ground-truth measurements fed**):
  - `room_01` (`development`, `evidence_aware` boundary/entrance): `legacy`
    `4.0357 m/u` (`17.1400 m²`, `2.475 m`, `2D/0W/8P`, `8.05 s`) vs
    `statistical_fusion` **`4.0160 m/u`** (`16.9774 m²`, `2.463 m`, `2D/0W/8P`,
    `7.32 s`), 5 independent cues, CI90 **`[3.162, 4.870]`**, `±12.9%`,
    `confidence_level: low`.
  - `room_02` (`regression`, `evidence_aware` boundary/entrance): `legacy`
    `4.0315 m/u` (`19.6225 m²`, `2.870 m`, `1D/1W/17P`, `7.30 s`) vs
    `statistical_fusion` **`4.3308 m/u`** (`22.9827 m²`, `3.083 m`, `1D/1W/17P`,
    `7.64 s`), 6 independent cues, CI90 **`[3.507, 5.154]`**, `±11.6%`,
    `confidence_level: low`.
- **Browser note**: offline sandbox blocked `unpkg.com` (`ERR_NAME_NOT_RESOLVED`)
  during `tools.dev webgl sample`; live Chromium verification runs in GitHub CI.

## 2026-12-25 - Milestones E–K: Studio editor, live cutouts, door flips & E2E verification

- Full suite (`outputs/test_suite_xpqugu6b/receipt.json`, exit `0`): Python
  **`265 passed, 2 skipped`** (`41.92 s`, process `43.465 s`), Node **`16 passed`**
  (`140.27 ms`, process `0.204 s`), 6 strict saved-GLB exports passed (`21.438 s`).
- Original artifacts: **`231/231` SHA-256 hashes matched, `0` mismatched**.
- Door orientation sweep (`src/validation/door_sweep.py`):
  - `room_01` `Door_02` (merged `Desk_01`): `left/inward` `23.0°` (`24.0°` hit),
    `right/inward` `51.0°` (`52.0°` hit), `outward` **`90.0°` clear (`0.299 m`)**.
  - `room_02` `Door_01` (kitchen): `left/inward` `0.011 m` buffer,
    `right/inward` `0.0373 m` buffer, `outward` **`90.0°` clear (`0.0621 m`)**.
- Playwright Chromium `151.0.7922.34` E2E (`outputs/e2e_studio_20261225/e2e_report_v2.json`,
  exit `0`): `console_errors: []`, `failed_requests: []`, full v2 reload
  persistence verified, `5` backup snapshots, kitchen stale-diagnostic reset
  verified.
- CI: `ebd0087` (`51736796850`) **completed / success**.

## 2026-12-25 - Milestone C: Reflection audit, Studio integration & browser benchmarks

- Full suite (`outputs/test_suite_56t8xvwe/receipt.json`, exit `0`): Python
  **`263 passed, 2 skipped`** (62.24 s, process 65.052 s), Node **`10 passed`**
  (129 ms, process 0.203 s), 6 strict saved-GLB exports passed (21.127 s).
- Original artifacts: **`231/231` SHA-256 hashes matched** (exit `0`).
- Playwright Chromium `151.0.7922.34` Studio (`outputs/webgl_16yvadrm`,
  `complete: true`, `errors: []`):
  - `phase0`: Realistic **`1.857 s`** (prior `2.039 s`), Stylized **`1.885 s`**
    (prior `2.218 s`), Greybox **`0.890 s`** (prior `0.923 s`).
  - `room_02`: Realistic **`2.510 s`** (prior `2.880 s`), Stylized **`3.199 s`**
    (prior `3.237 s`), Greybox `1.754 s` (prior `1.697 s`).
- Interactive panel audit (`outputs/studio_ui_audit_20261225/`, `ERRORS: []`):
  quality filter `8 -> 4`, door slider `45°`, search filter `2` door rows,
  manual window `Window_Manual_01` (`2D / 1W`).
- CI: `fc6f7d6` (`51731806689`), `2dbf7fe` (`51731271939`), `e91731b`
  (`51730215870`) all **completed / success**.

## 2026-12-25 - Milestones A & B: Scale decomposition, relations, full-range sweeps & gates

- **Scale/area factorial (`outputs/scale_area_audit_20261225/`)**:
  `calib_legacy` (`14.5060 m2`) → `calib_ea` (`23.4183 m2`, `+61.44%`): **`0.00 m2`
  scale contribution**, 100% boundary cells `(0,1) +4.6072`, `(0,2) +2.8732`,
  `(1,1) +1.4301 m2`. Raw pre-scale area `fresh_ea` (`1.0524 u2`) vs `calib_ea`
  (`1.0494 u2`) = **`0.28%` diff**; metric scale ratio `4.7240 / 4.0357 = 1.1705x`
  drives `+37.02%` area ratio.
- **Door consistency (Phase 4)**: border-clipped check under opt-in
  `entrance_policy="evidence_aware"` recovers **2 doors in both** `fresh_ea`
  (`17.140 m2`) and `calib_ea` (`23.418 m2`); kitchen stays `19.623 m2`, `1/1`.
- **Full-range door sweeps (Phase 7)**: `room_01` `Door_01` `clear` (`90°`,
  `1.6675 m`); `Door_02` `physically_obstructed` at `20°` (`24°` after merging
  duplicate `Counter_01`); `room_02` `Door_01` `buffer_warning_only` (`90°`,
  **`0` physical hits**, `0.011 m` clearance from `Cabinet_01`).
- **Full suite receipts**:
  - Milestone A (`outputs/test_suite_j83eknm5/receipt.json`): `246 passed, 2 skipped`
    (40.78 s), Node `9` (124 ms), 6 strict exports; all exit `0`.
  - Milestone B (`outputs/test_suite_2uczrsyq/receipt.json`): **`261 passed, 2 skipped`**
    (42.29 s, process 43.996 s), Node **`9 passed`** (119 ms, process 0.181 s),
    6 strict exports (21.15 s); all exit `0`.
- **CI**: `2dbf7fe` (`51731271939`), `e91731b` (`51730215870`), `497f2d5`
  (`51729499317`), `7a96e25` (`51728688818`) all **completed / success**.

## 2026-12-25 - Milestone 3: Duplicate cleanup, 45° door-swing, scale propagation & Studio

Exports: `outputs/milestone3_experiment_20261225/`.
- `room_01` (`evidence_aware`): `23.4183 m2`, 8 walls, 2 doors (`Door_01`
  entrance clear at 45°/90°, `0.232 m` threshold reach; `Door_02` blocked by
  `Desk_01`/`Counter_01`), 7 props (`Wardrobe_02` 7.2 cm phantom suppressed),
  `initial/closed: 10.054 m2`, `partially_open (45°): 9.592 m2`,
  `open (90°): 9.354 m2`, 0 critical / 8 warnings.
- `room_02` (`evidence_aware`): `19.6225 m2`, 6 walls, 1 door / 1 window, 17
  props (`0` suppressed), `Door_01` `partial_leaf_intersections: []`,
  `sweep_intersections: ["Cabinet_01"]`, `initial/closed: 7.349 m2`,
  `partially_open (45°): 7.234 m2`, `open (90°): 7.209 m2`, 0 critical / 15 warnings.

Verification:
- Focused: `39 passed` (2.34 s, exit 0).
- Full suite (`outputs/test_suite_vcet4f4o/receipt.json`): Python `241 passed, 2 skipped`
  (43.15 s, process 44.961 s), Node `9 passed` (159 ms, process 0.266 s), 6 strict
  saved-GLB exports passed (27.072 s); all exit `0`.
- Original artifacts: `231/231` SHA-256 hashes matched.
- Playwright Chromium `151.0.7922.34` Studio (`outputs/webgl_lyyaalis`):
  `complete: true`, `errors: []`. Mode load-to-ready seconds:
  `phase0`: Realistic `2.039`, Stylized `2.218`, Greybox `0.923`;
  `room_02`: Realistic `2.880`, Stylized `3.237`, Greybox `1.697`.
- Previous CI: `497f2d5` (`51729499317`) and `7a96e25` (`51728688818`) success.
- Unity Editor not installed. No GPU inference or physical survey claim.

## 2026-12-25 - Entrance recovery & curtained-window hints (Milestone 2)

Opt-in `boundary_policy="evidence_aware"` + `entrance_policy="evidence_aware"`
(`outputs/entrance_recovery_20261225/comparison.json`, full exports
`outputs/evidence_aware_experiment_20261225/`):

- `room_01` calib variant: `14.5060 -> 23.4183 m2`, walls `4 -> 8`, doors
  `1 -> 2` (`Door_01` entrance `0.865×2.15 m` at `0.137 m` from `Wall_02`,
  `Door_02` east `0.75×1.95 m`), outside cams `[0,1,2,3,15] -> [15]`, reachable
  `3.668 -> 9.545 m2`, 0 critical / 8 warnings.
- `room_01` default (fresh GPU): `14.9966 -> 17.1400 m2`, doors `0 -> 1`
  (`Door_01` entrance `0.75×2.048 m`), reachable `3.983 -> 5.714 m2`.
- `room_02` kitchen: exact invariance (`19.6225 m2`, 6 walls, 1 door / 1 window,
  17 props, 0 outside cams, 0 outliers, `7.349 m2` reachable, 0 critical / 15 warnings).
- `curtained_window_hints`: `room_01` `Wall_08` (`frame_009:0/7`, `frame_010:1/5`,
  sliver `frame_010:15`, sill `0.939 m`, top `1.929 m`, `manual_review_only`).

Verification: focused 33 passed (4.06 s, exit 0); full system `236 passed, 2 skipped`
(44.94 s, process 46.825 s), Node 9 passed (255 ms, process 0.826 s), 6 strict
saved-GLB exports passed (22.335 s); all exit 0. Receipt:
`outputs/test_suite_huaimsqd/receipt.json`. Same optional Gradio/OS-symlink skips.
No GPU/Unity/physical-survey claim.

## 2026-12-25 - Controlled occupancy sensitivity & evidence-aware boundary (Milestone 1)

Controlled sweeps (33%–37%, res 0.10–0.40 m, offset 0–11 cm) ran read-only on
recovered Tesla T4 CPU inputs (`outputs/occupancy_sensitivity_20261225/`).
Baseline `room_01` cell `(0,1)` (`34.82%`, cameras `0..3`) disconnected `(0,2)`
(`38.10%`, entrance rays); a `5.5 cm` origin shift flipped `(0,1)` to `41.96%`
and `(0,2)` to `34.52%`. Camera 15 had `step=3.950 m` and `nearest=2.192 m`
(outlier). Kitchen (`room_02`) was invariant across all settings.

Opt-in `boundary_policy="evidence_aware"` comparison
(`outputs/boundary_comparison_20261225/comparison.json`):

- `room_01` calib variant: `14.5060 -> 20.5459 m2`, walls `4 -> 6`, outside cams
  `[0,1,2,3,15] -> [15]`, path outside `3.150 -> 1.651 m`, reachable
  `3.668 -> 7.199 m2`, outliers `[15]`. Entrance distance `2.408 -> 0.840 m`
  (`cell (0,2)` dipped to `34.29% ± 3.07%` after dropping outlier rays).
- `room_01` default (no exclusions): `14.9966 -> 17.1400 m2`, walls `6 -> 8`,
  reachable `3.983 -> 5.516 m2`, entrance distance `0.718 -> 0.137 m`
  (now blocked by `storage_conflict_review` from flat 7.2 cm `Wardrobe_02`).
- `room_02` kitchen: exact invariance (`19.6225 m2`, 6 walls, 1 door/1 window,
  17 props, 0 outside cams, `0.000 m` path outside, `7.349 m2` reachable,
  0 camera outliers).

Verification: focused 45 passed (4.20 s, exit 0); full system `233 passed, 2 skipped`
(66.08 s, process 70.039 s), Node 9 passed (185 ms, process 0.301 s), six strict
saved-GLB exports passed (30.084 s); all exit 0. Receipt:
`outputs/test_suite_0h67vs1l/receipt.json`. Same optional Gradio/OS-symlink skips.
No GPU/Unity/browser claim or physical survey accuracy claim.

## 2026-12-25 - Camera/perimeter quality version 2.3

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

Focused 14 tests passed in 2.95 s, exit 0. Full system 225 passed/2 skipped,
105.86 s (process 109.102 s); isolated CPU 224/3, 100.57 s (process 101.990 s).
Node 9 passed, process 0.544 s. All exited 0. Six strict saved-GLB comparisons
passed, exit 0. Receipts: outputs/test_suite_0a9v9x36 and outputs/test_suite_gbebanc1.
Concurrent test workloads are not a speed benchmark. Gradio is missing in both;
symlink privilege unavailable; isolated CPU also lacks the optional torch shim.

Read-only cached export assessments (not reconstruction or GPU inference) wrote
outputs/camera_coverage_055l5264; bedroom 0.196 s, kitchen 0.239 s. Bedroom fitted
area 14.50596 m2, outside camera indices [0,1,2,3,15], distances [0.203678,
0.769675,0.535987,0.393779,1.632858] m. Segment-wise interpolated path 12.577250 m,
outside length 3.149737 m (fraction 0.25043132). Kitchen area 19.62252 m2,
4.238995 m interpolated path, none outside. Shared containment allowance 0.02 m.
Bedroom gains only camera_floor_disagreement (7 to 8 warnings); kitchen stays 15;
both zero critical. Pose drift/outside capture can also explain disagreements.
No source geometry was changed. Original hashes 231/231 matched. No new browser,
Unity, GPU, memory or physical-accuracy measurement. Previous c3af1a6 passed
[CI](https://github.com/srujalgupta/Walk2World/actions/runs/51725262559).

## 2026-12-25 - Observed storage support regression

Six strict archived GLB comparisons passed, exit 0, 32.36 s.
Previous dcaaa54 passed [CI](https://github.com/srujalgupta/Walk2World/actions/runs/51724584141).

Focused synthetic/reconstruction tests: 28 passed, 16.82 s, exit 0. Full system
suite: 216 passed/2 skipped, 102.74 s (process 105.429 s), exit 0. Isolated CPU:
215/3, 102.93 s (process 104.427 s), exit 0. Node 9 passed, process 0.635 s, exit 0.
Receipts: outputs/test_suite_xmrvdh0g and outputs/test_suite_icxa_a9g. Workloads
overlapped; timings are not optimization comparisons. Gradio missing in both,
symlink privilege unavailable, optional torch shim missing in isolated environment.
No live Gradio/browser or real TripoSR inference verification is implied.

Two cached CPU replays in outputs/observed_storage_5m0bnzig completed with exit 0.
Bedroom run room_01/20261225_100107_3a935ecd; kitchen room_02/20261225_100128_d30b42eb.
Against the prior pooled furniture-evidence variants, both preserve exact floor,
walls, scale, prop dimensions/placement/category and opening status/reason.
Bedroom 1 door/0 windows/8 props, 7 warnings/0 critical; kitchen 1/1/17, 15/0.
Entrance frame_000:0 provisional containment 0.8239171975, observed 0.7138216561;
frame_001:0 0.8273344664 versus 0.8272197242. Shared storage observed depth
0.0715745668 m; both still uncertain and 2.4080623374 m from selected wall.
All 231 archived input hashes matched again. No new GPU/Unity/physical measurements.

## 2026-12-24 - Frame-balanced furniture bounds CPU experiment

Six additional strict GLB comparisons on the corrected experimental rooms passed, exit 0; source manifests/resources unchanged. Report: outputs/validation_6z_uqdcc/report.json.

Pre-isolation full suites: system 202 passed/1 skipped, 221.23 s (process 227.559 s);
isolated CPU 201/2, 217.89 s (process 222.307 s). Node 9 passed; six archived GLB
strict-resource comparisons passed (83.602 s). All processes exited 0. Receipts:
outputs/test_suite_4ilwknpt and outputs/test_suite_xrbl6o5i. Later structural-isolation
correction: focused 20 passed in 32.89 s, exit 0. Concurrent workloads make these
unsuitable as performance comparisons. The full suites preceded the optional-branch
correction; the focused test and real cached replays exercised that correction.

Rejected broad trial outputs/balanced_bounds_ypij8ms9: bedroom area 14.50596 to
23.453556 m2 (+8.947596), four extra walls; kitchen area -0.002376 m2. Furniture
bounds fed structural selection, causing unacceptable changes. No promotion.
Corrected replays outputs/balanced_isolated_ocerzs1e completed on CPU, exit 0.
Room_01 run 20261224_202612_f7b73b37: floor/walls/scale exact match, 14.50596 m2,
1 door/0 windows/8 props. Bed WHD [1.337,0.700,1.189] m versus prior
[1.297,0.645,0.657]. Warnings 7 to 6; removed TV support warning is not verified
support. Room_02 run 20261224_202700_ab95a3a8: structure exact match, 19.62252 m2,
1 door/1 window/17 props. Warnings 15 to 16; new Appliance_02/Counter_03 overlap
0.001252594 m3. Both zero critical. Bedroom floorplan inspected locally; no new
browser gameplay. All 231 original input hashes match. These are inference-derived
sizes, not surveyed dimensions. No new GPU, Unity or memory measurements.
Previous commit 508e375 passed [CI](https://github.com/srujalgupta/Walk2World/actions/runs/51608376065).

## 2026-12-24 - Furniture evidence regression

System pytest: 197 passed/1 skipped, 142.91 s, process exit 0; isolated: 196/2,
136.20 s, exit 0. Six strict saved-GLB comparisons passed with exit 0. Process durations 149.616 s and 139.205 s; workloads overlapped
and timings are not an optimization comparison. Node 9 passed, exit 0. Receipts:
outputs/test_suite_zvc323a2 and outputs/test_suite_eu79etsd. Focused 22 tests passed
in 19.90 s before the interruption. Original hashes: 231/231 matched.
Both cached experimental reconstructions preserved geometry exactly while retaining
33/94 observation records (shared counter-cluster records are repeated by part).
Bedroom 7 warnings/0 critical; kitchen 15/0. Bed observed pooled depth 0.65698 m;
frame_004:0 alone spans 1.7451 m. These inferred extents are not surveyed lengths.
No fresh GPU, Unity, browser or memory measurement. Prior published 6ae743f passed
[GitHub CI](https://github.com/srujalgupta/Walk2World/actions/runs/51584032533).

## 2026-12-24 - Receipt-backed continuation and experimental comparison

System pytest: 194 passed/1 skipped, 82.72 s; process 85.692 s, exit 0. Isolated
CPU: 193 passed/2 skipped, 74.00 s; process 76.513 s, exit 0. Concurrent workloads
mean these are not speed comparisons. Node 9 and six strict saved-GLB comparisons
exit 0. Receipts: outputs/test_suite_pyozmqj0/receipt.json and
outputs/test_suite_7ftzgu91/receipt.json. Later packaging/receipt checks: 4 passed
in 1.54 s, exit 0. Original 231 hashes match; offline GPU recovery verified again.
Earlier interrupted-turn logs show 192/1 and 191/2 but their exit codes were lost;
the fresh receipt-backed runs supersede them. No Windows fatal exit reproduced.

Four controlled CPU replays in outputs/calibration_experiments/matrix_br02dqva:
bedroom evidence 14.996559 m2, 0 doors/windows, 9 props, 10 warnings; variant
14.505960 m2, 1 door/0 windows, 8 props, 7 warnings. Both zero critical. Kitchen
both 19.622520 m2, 1 door/1 window, 17 props, 15 warnings, zero critical.
Version 2.1 assessments confirm these counts. This is not measured accuracy.

Chromium 151.0.7922.34 completion receipts: outputs/webgl_h675wypb (evidence),
outputs/webgl_xjczl4h5 (variants); no captured errors. Realistic/stylized/greybox
load-to-ready seconds: bedroom evidence 2.089/2.396/1.121, variant
2.771/2.918/1.348; kitchen evidence 2.706/3.307/1.920, variant
2.606/3.289/1.820. Screenshots inspected; temporary Studio edits affect previews.
No new GPU, Unity, peak-memory or frame-rate measurement.

## 2026-12-24 - Local P0 verification

Windows system baseline pytest: 164 passed, 1 skipped, 47.13 s, exit 0.
After cache/balance/Studio fixes: 184 passed, 1 skipped, 48.63 s, exit 0.
Isolated CPU with PowerShell output redirection: 183 passed, 2 skipped,
54.84 s, exit 0. Runs overlapped; durations are not performance comparisons.
Skips: privileged symlink creation; isolated optional torch shim. Node 9 passed
in 193.06 ms. Packaging regression separately passed in 0.23 s. Pip check clean.
All 231 original artifact hashes match outputs/continuation_audit/inputs.json.
No Windows abnormal shutdown reproduced in these runs; root cause remains unknown.
Cache corruption, interrupted writes, ENOSPC and replace failure are synthetic
fixtures. No model weights or new GPU/Unity/browser executions were used.
Cached numeric inspection in outputs/p0_audit_49zkbzyq/cached_audit.json confirms
bedroom area 14.996559 m2, 0 doors/0 windows/9 props; desk/counter footprint IoU
0.953670074; bed dimensions 1.108 x 0.551 x 0.65 m; appliance base 0.571 m and
0.05184 m2 outside floor. Kitchen area 19.62252 m2, 1 door/1 window/17 props.
No scene geometry changed; these figures are estimates, not physical measurements.

## 2026-12-23 — Local checks after recovery

Windows Python passed 164 with one skip in 163.09 s. Isolated Python passed
163 with two skips in 155.10 s. Both skipped privileged symlink creation and
the isolated environment skipped the torch shim. Node passed eight and
isolated pip check was clean. All 231 preserved input hashes matched again.
Initial browser run outputs/webgl_t3lba4qb showed that ceilings obscured the
interiors despite a nonblank canvas. After the view-only cutaway change,
Chromium 151.0.7922.34 completed both rooms in outputs/webgl_c38gvg5u with
no captured errors and both edited exports had zero critical findings.
The bedroom door control was disabled and the kitchen door interaction ran.

| Fresh result | Realistic s | Stylized s | Greybox s |
| --- | ---: | ---: | ---: |
| Bedroom | 2.637 | 2.770 | 1.240 |
| Kitchen | 3.363 | 4.466 | 2.650 |

These browser timings cover mode request through ready state under local
load. Hardware rendering and Unity frame rates were not measured. The
local Room_review.html links to the unedited GLBs. Its before/after images
are browser screenshots with a temporary prop edit. Both ceiling states and
all three modes loaded in Chromium. Nine local link targets per state existed.

## 2026-12-23 — Completed real Colab inference and local recovery

Batch `863d53d9252b46b2b3dd7be1331c8990` ran worker
`2069c5f971ca559599484b92938d095c6387bb68e60a553490df7f76cf483d37`
at a71f7139de148c5ff1be4035a330c2292e5d1f2f. Both job records match the
local video hashes, batch, CUDA 13.0, Tesla T4, Drive ID confirmation,
fixed 16-view selection with padding and the archived worker. Colab used
Python 3.13.18, torch 2.14.1+cu130, transformers 5.24.1 and trimesh 5.2.6.
Model pins match src/model_cache.py. VGGT code was a288dd0f14786c93483e45524328726ab7b1b4ce.
TripoSR and weight downloads were disabled.

| Room | Selection s | VGGT s | DINO s | SAM s | VGGT peak allocated / reserved GB | CPU geometry / textures / export / quality s |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Bedroom | 5.27 | 78.61 | 34.78 | 10.75 | 10.469 / 14.984 | 5.06 / 12.87 / 11.62 / 0.44 |
| Kitchen | 4.64 | 66.23 | 29.54 | 11.04 | 10.534 / 15.060 | 6.12 / 18.06 / 23.36 / 0.60 |

Times are stage wall times including synchronization and artifact handling.
GB uses decimal units. Neither room exceeded the 15.637 GB reported device
capacity. The small gap to peak reserved memory warrants caution with larger
frame budgets. No independent room measurements or frame-rate tests.

| Room | Saved → fresh area m² | Doors / windows / props before → after | Fresh GLB triangles grey / real / styled | Fresh size in bytes grey / real / styled |
| --- | --- | --- | --- | --- |
| Bedroom | 9.938 → 14.997 | 2 / 1 / 5 → 0 / 0 / 9 | 220 / 2740 / 2740 | 16880 / 6102564 / 2639404 |
| Kitchen | 19.623 → 19.623 | 1 / 1 / 17 → 1 / 1 / 17 | 532 / 5988 / 5980 | 33888 / 7881848 / 4785296 |

The local supervisor stopped recording while the remote job continued.
The CLI later reported zero sessions, zero balance and zero usage. No
stop receipt is available for this particular session. Read-only Drive
recovery matched both completion receipts and benchmarks, all 44 inference
artifacts and 160 journaled export-stage files. The archived Windows
session journal was left unchanged. Detailed local evidence lives in
`outputs/colab/863d53d9252b46b2b3dd7be1331c8990/comparison_d0649a47.json`.
Reassessment found zero critical errors and 10 bedroom / 15 kitchen warnings.
The original bedroom report had nine warnings before the new scale check.

Re-export in outputs/validation_cwzs6t3g preserved inputs, nodes and triangle
counts for all six models. Both greyboxes passed strict resource equality.
Four shaded GLBs differed at the binary level. Decoded RGBA values and mesh
buffers matched for both realistic scenes and the stylized bedroom. The
stylized kitchen differed in one channel by one level on each of two 512²
images and a single float by 8.93e−18. All material definitions matched.
No replacement of archived GPU outputs.

## 2026-12-23 — Corrected session and CI

[GitHub Actions 51306479677](https://github.com/srujalgupta/Walk2World/actions/runs/51306479677)
passed on a258a40 including public Chromium. The verified worker had 76
payload files. The third allocation repeated the live Tesla T4 device probe
with CUDA 13.0 and the same available and total memory. Its fresh Drive prompt
timed out after 420 seconds. No worker was uploaded in this session. CLI
termination was recorded at 10:16:31 UTC. Server assignment list was empty
after stop while the consumption endpoint still showed one assignment for
several checks. No model runtimes, room predictions or paid charges can be
inferred from these device checks.

## 2026-12-23 — Model cache and mount regression

After unrounded usage enforcement, Windows Python passed 157 with one skip
in 68.39 s and isolated Python passed 156 with two skips in 64.93 s. After
adding legacy cache verification and rejecting false mount success, the full
system suite passed 161 with one skip in 58.33 s. The isolated suite passed
160 with two skips in 54.89 s. The same optional torch and Windows symlink
limitations apply. Cache tests used small synthetic files. A separate WSL
setsid --wait check confirmed redirected Enter reaches the stdin fallback.
The supplied Drive listing showed both named video files, the VGGT flat
model folder and DINO and SAM snapshot directories. No binary model data
was downloaded to the workstation. Listing metadata does not verify hashes.

## 2026-12-23 — First authenticated T4 checks

The official CLI returned two READY responses. The first session was released
before workload execution because an interim guard expected a zero hourly
rate even while allocated. A second session reported exactly zero paid units,
1.32 units/hour and one assignment. torch.cuda reported CUDA 13.0, Tesla T4,
15,527,116,800 bytes free of 15,637,086,208. Drive consent propagated after
a delayed WSL terminal acknowledgment. The CLI logged mount failed despite
exit zero. Source transfer succeeded but the launcher's folder check stopped
before inference. Both sessions were terminated and account usage returned
to 0 balance, 0 rate, 0 assignments. These are allocation and device checks.
The reported rate alone is not a billing record.

## 2026-12-23 — Transfer paths and quota handling

After correcting remote paths, system Python passed 148 with one skip in
56.99 s. Isolated Python passed 147 with two skips in 53.77 s, with the same
skip reasons as below. The fake session now enforces the server's content/
prefix. Simulated 429, quota and RESOURCE_EXHAUSTED responses each used one
attempt with three retries configured. A dry run against a temporary local
mount created no files. All 231 original SHA-256 values matched again.

[GitHub Actions run 51301010524](https://github.com/srujalgupta/Walk2World/actions/runs/51301010524)
passed at 96bff68 on Ubuntu, including source checks, fixture generation, CPU,
Node and synthetic Chromium tests. That run predates the CLI path change.
No live Google service, private room or Unity Editor was exercised in CI.

## 2026-12-23 — Publication regression

Windows system Python passed 145, skipped 1 in 104.59 s. The isolated CPU
environment passed 144, skipped 2 in 99.28 s. Both skipped symlink creation
without privileges. Only the isolated environment skipped the torch shim.
A previous system repeat failed five tests with WinError 50 on inherited
Git stdin. Both packaging and environment recording now use DEVNULL.
Node passed 8 in 0.442 s and CPU pip check was clean. Six strict resource
comparisons passed in outputs/validation_yb3c1q6p. Offline job coverage
simulated models, CUDA, transport and session cleanup. No live T4 evidence.

Comparing the saved bedroom with CPU run 699d13d7 changed the estimated
width by −0.216 m, depth by +0.629 m and floor area by +0.937432 m².
It lost one unconfirmed doorway. The kitchen db31ea59 retained dimensions
and counts. Prop counts were unchanged in both. These measurements describe
model differences only. See RECONSTRUCTION_QUALITY_REPORT.md for asset flags.

## 2026-12-23 — Interactive Studio regression

The project Playwright suite ran in headless Chromium on both captured scenes
(outputs/webgl_eo9bc1ny). No page or console errors were recorded. Six screenshots
showed distinct geometry and shaded surfaces. The test selected and edited a prop,
operated a door, switched modes, undid and redid changes, replaced an asset,
dragged in plan, calibrated, reloaded matching JSON, exercised invalid inputs
and re-exported both edits. The test used a WebGL2 context. These are browser
measurements under heavy concurrent load. No hardware rendering or GPU inference
is inferred from them.

| Preset | Realistic s | Stylized s | Greybox s |
| --- | --- | --- | --- |
| Bedroom | 7.608 | 11.343 | 8.100 |
| Kitchen | 10.260 | 13.565 | 6.945 |
| Synthetic public sample | 2.473 | 4.059 | 2.192 |

The sample first hit WinError 5 replacing run_manifest.json after edits. An
interrupted retry had no final evidence. The completed rerun in outputs/webgl_nosnimyf
used Chromium 151.0.7922.34 with reduced pixel density, passed edited export
and logged no errors. Timings cover the button click through the ready status.
No retained resource or long-duration memory conclusion.

## 2026-12-23 — Synchronization baseline

Windows system Python 3.14.4 passed 127 / skipped 1 in 51.66 s, isolated CPU
passed 126 / skipped 2 in 47.35 s. Same symlink and optional torch skips.
Node 24.14.1 passed eight in .240 s. pip check clean. All 231 originals
and 70 previous worker files verified. Six strict GLBs passed again in
outputs/validation_kowqr51l. Both outputs/colab_baseline_riwljr4z cached
runs completed and resumed with equal manifests. Bedroom 699d13d7 retained
2 accepted, 7 uncertain and 8 rejected, 0 critical and 3 warnings. Kitchen
db31ea59 retained 2, 7 and 22, 0 critical and 14 warnings. No new predictions.

## 2026-12-23 — Supplemental CPU checks

All 28 local library props loaded with finite positive extents, catalog
dimensions within .001 units and matching triangle counts. Pillow verified
and decoded all 15 catalog images and 42 bedroom and 77 kitchen image paths
referenced by the two saved manifests. This checks readability and catalog
consistency. Material semantics and licensing still require independent review.

Notebook cell indices 4–7 ran locally twice per video with real fixed selection,
16 views per room, placeholder predictions and simulated CUDA counters.
The first harness attempt omitted CUDA statistics and stopped with a missing
peak field. With simulated counters each mock stage ran once per room and the
repeat reused checkpoints. Both inference records passed CPU input verification.
No Colab setup, model or CUDA execution occurred. scripts/compare_runs.py read
the four real saved and reconstructed scenes. A static review corrected the
Studio script's PBR and CC0 badge strings. Checked script syntax, 19 control
references and all three badges. No browser interaction occurred.

## 2026-12-23 — Final cached reconstruction replay

Fresh isolated runs in outputs/verified_phase2_n79u2rt6. Both reloaded with
identical manifests and one journal reuse for each of four stages.

| Run | Geometry s | Textures s | Export s | Quality s | Accepted / uncertain / rejected | Critical / warning |
| --- | --- | --- | --- | --- | --- | --- |
| Bedroom 20261223_101714_ea5816e2 | 3.4342 | 9.0943 | 4.1261 | .1918 | 2 / 7 / 8 | 0 / 3 |
| Kitchen 20261223_101732_1989d842 | 5.2617 | 14.1111 | 12.7662 | .3337 | 2 / 7 / 22 | 0 / 14 |

The final assessor also reread all twelve earlier playable exports and reproduced
the four warning totals. Repeated radius, hinge and swing experiments agreed
with the [clearance report](PLAYABILITY_REPORT.md). All timings are local CPU
measurements with existing prediction files.

## 2026-12-23 — Phase 2 regression and packaged worker

| Check | Prior baseline | Fresh result |
| --- | --- | --- |
| System Python | 100 passed, 1 skipped | 127 passed, 1 skipped in 56.98 s |
| CPU .venv | 99 passed, 2 skipped | 126 passed, 2 skipped in 57.54 s, pip check clean |
| Node Studio data tests | 7 passed | 8 passed in 0.327 s |
| Strict GLB comparisons | 6 passed | 6 passed |
| Original file SHA-256 | 231 matched | 231 matched |

Both Python runs skipped Windows symlink creation due to privileges. The CPU
environment also skipped the torch-only TripoSR shim. The suites ran concurrently.
17 focused opening and inference tests passed before the last schema changes.
Detector outputs, SAM tensors, worker retries and CUDA counters were simulated.
All 70 worker source and asset digests matched local files and all eight code
cells compiled. Archive size 1,019,778 bytes. Both original videos passed CPU
preflight with a low-resolution warning (478 × 850). No fresh model predictions,
GPU measurements, browser frames, screenshots or Unity results.

Final strict checks in outputs/validation_zymjdry0/report.json matched resolved
documents and binary payloads. One serialization trial per version in seconds.

| Room and mode | GLB bytes before → after | Seconds before → after |
| --- | --- | --- |
| Bedroom grey | 21,360 → 21,360 | .0074 → .0027 |
| Bedroom realistic | 5,059,956 → 5,058,464 | 1.9827 → 2.0238 |
| Bedroom stylized | 2,963,088 → 2,962,248 | 1.2350 → 1.1003 |
| Kitchen grey | 30,256 → 30,256 | .0123 → .0072 |
| Kitchen realistic | 7,906,916 → 7,898,956 | 6.9478 → 6.9928 |
| Kitchen stylized | 4,685,556 → 4,684,220 | 1.7289 → 1.7010 |

Counts agree with the December 22 resource table. Kitchen realistic retained
94 materials, 171 bindings and 30 unique images. Image and texture entries each
fell from 171 to 30, a 7,960 byte file reduction. The unique RGBA8 estimate
remains 30 MiB. Timing differences are too variable for a performance claim.

## 2026-12-23 — Capture comparison and recovered exports

python -m scripts.compare_capture stored exact timestamps, video digests and
camera steps in outputs/capture_ci3qbd3f/report.json. Each mode saved 16 views.
No repeated pairs under the image-change rule. Blur counts use sharpness <55.

| Video / strategy | Seconds | Weak pairs / 15 | Median overlap | Median sharpness | Blurry | Exact JPEG matches / labelled |
| --- | --- | --- | --- | --- | --- | --- |
| Room 1 fixed | 2.453 | 6 | .0533 | 127.795 | 1 | 12 / 5 |
| Room 1 balanced | 5.871 | 5 | .1100 | 121.345 | 2 | 10 / 5 |
| Room 1 hybrid | 3.804 | 6 | .0833 | 126.765 | 1 | 12 / 6 |
| Room 2 fixed | 2.504 | 7 | .0300 | 166.680 | 1 | 0 / 0 |
| Room 2 balanced | 6.191 | 1 | .1050 | 132.610 | 1 | 0 / 0 |
| Room 2 hybrid | 4.120 | 6 | .0333 | 166.240 | 1 | 0 / 0 |

All 16 historical bedroom JPEGs reproduced exactly from room_01.mp4.
The entrance views correspond to frame indices 0 and 687. All kitchen nearest
indices agreed with fixed selection, but bytes differed, so labels were withheld.
Bedroom detector labels on the matched subset included floor in 4 / 4 / 5,
wall in 5 / 5 / 6, door tokens in 5 / 4 / 5 and bed in 3 / 3 / 3 views.
These include false positives. Visual review of 96 thumbnails found the entrance,
bed, curtained window and closed wood door in all bedroom sets. All kitchen
sets showed floor, walls, stove, sink and window. Fixed included a fuller
final view through the opening than either adaptive run. Raw camera steps
are relative to the cached poses only. No physical parallax, semantic recall
or GPU reconstruction accuracy established. Fixed remains default.
Four capture tests passed. First comparison failed on a NumPy integer in
the JSON report, corrected before the measured rerun.

Four isolated playable runs completed with 12 GLBs and zero critical findings.
Review warnings by scene were 7 / 3 for saved / reconstructed bedroom and
30 / 14 for kitchen. The interrupted kitchen export was preserved, copied
under outputs/recovery_v_yzljzb and resumed successfully twice. Node 8 passes.
The synthesized Unity fixture exported at outputs/unity_fixture_j134ljlo.
No browser or engine tests ran.

## 2026-12-22 — GLB resources and quality checks

Six strict passes (outputs/validation_3rtspi6g/report.json). Each before/after
pair preserved every resolved material, factor, texture slot, UV accessor, node
and binary payload. PNG integrity checked. Counts and timings below refer to
one run, unoptimized serialization first on the same built scene. MiB assumes
RGBA8 per entry without mipmaps. Actual unique decoded byte estimates were
unchanged. No render or memory speedup inferred.

| Room / mode | Materials | Bindings | Image entries and naive MiB | Unique MiB | Serialize seconds |
| --- | --- | --- | --- | --- | --- |
| Bedroom grey | 12 | 0 | 0 | 0 | .0204 → .0085 |
| Bedroom realistic | 31 | 51 | 51 → 24 | 24 | 3.8053 → 3.8024 |
| Bedroom stylized | 21 | 27 | 27 → 12 | 12 | 2.3689 → 2.1511 |
| Kitchen grey | 25 | 0 | 0 | 0 | .0423 → .0127 |
| Kitchen realistic | 94 | 171 | 171 → 30 | 30 | 14.2512 → 14.0905 |
| Kitchen stylized | 26 | 39 | 39 → 15 | 15 | 3.5808 → 3.4728 |

Two synthetic quality tests passed in 4.94 s. Initial runs of both saved rooms
exported without critical errors. A text width tuple in the overlay broke
cached reconstructions. Corrected indexing and added an overlay regression.

## 2026-12-22 — Phase 2 baseline and geometry investigation

System Python 100 passes / 1 skip in 169.02 s, .venv 99 / 2 in 159.93 s,
Node 7 / 0. Concurrent runs. Prior skips reproduced. Six strict comparisons
in outputs/validation_s0hs5oj_/report.json passed, including realistic kitchen
171 → 30 descriptors. Original SHA-256 list matched 231/231 before changes.

Cached trace tests passed 12/12. Automatic room 1 had 17 rows (2 accepted,
7 uncertain, 8 filtered), room 2 had 31 (2, 7, 22). Target box experiment
2.889 × 3.441 m produced a centered 0.75 m door at offset 1.069 m before
removing orphan relocation. Afterwards it retained two supported openings.
The historical manifest remains intact.

Saved-room capsule 0.28 m radius, 1.75 m height, 0.025 m margin. Bedroom
initial reachable area 1.2252 m², 1.3643 without horizontal margin, 5.9538
without furniture or leaves. Safe-spawn patches 0.0500 and 0.00166 m².
All doors open gave 0.4344 reachable and 0.2342 isolated. Kitchen gave
7.3508 initial and 7.2107 open, both connected. See PLAYABILITY_REPORT.md.
Four existing gameplay tests and 11 walkability/journal tests passed.

## 2026-12-22 — Final asset selection regression

| Environment | Passed | Skipped | Duration |
| --- | --- | --- | --- |
| System Python | 100 | 1 | 67.53 s |
| Isolated CPU .venv | 99 | 2 | 73.30 s |
| Node Studio tests | 7 | 0 | 0.371 s |

Both Python runs skipped the Windows symlink privilege case. Only the isolated
environment skipped the optional mocked torch test. Its pip check passed.
Tests cover stale source crops, locked selections, missing assets, schema
metadata and duplicate crop references. No model was loaded for those tests.
The viewer module passed syntax and static control ID checks. Notebook Python
cells passed compilation with notebook magic and shell commands excluded.

Final repeat of `python -m scripts.verify_manifest_exports --strict-resources`
gave six equivalent resolved documents and binary payloads in
outputs/validation_jtze30g5/report.json. The identity comparison is with the
two original saved scenes. All 231 files in outputs/continuation_audit/inputs.json
still matched their recorded SHA-256 checksums. No browser interaction, C#
compilation, Unity runtime, Colab execution or fresh GPU inference was available.

## 2026-12-22 — Adaptive selection on original videos

Reproduce with `python -m scripts.compare_capture`. Both preflights passed
with 478 × 850 resolution warnings. The initial greedy trial gave 6 and 8 weak
transitions. The final sequence scorer reproduced 5 and 1 in two runs
(outputs/capture_zznzppe6 and outputs/capture_3aht6x2y/report.json).
Each selection contained 16 frames, with no detected repeats. The table uses
the latter run and includes selection and JPEG writing time.

| Video and method | Weak pairs / 15 | Median overlap | Median sharpness | CPU wall time s |
| --- | --- | --- | --- | --- |
| Room 1 fixed | 6 | 0.0533 | 127.795 | 2.609 |
| Room 1 balanced | 5 | 0.1100 | 121.345 | 5.873 |
| Room 2 fixed | 7 | 0.0300 | 166.680 | 2.596 |
| Room 2 balanced | 1 | 0.1050 | 132.610 | 6.424 |

Overlap is the fraction of ORB keypoints in the preceding saved view with a
ratio-tested match consistent with a fitted homography. Below 0.025 is weak.
Sharpness is normalized Laplacian variance at selection. More overlap here
costs sharpness and time. Physical translation, room coverage, reconstruction
accuracy and VRAM remain unknown. Synthetic tests cover a frozen video,
translation, weak features, sequence choice and refusal to overwrite a cache.
Python passed 97 with one skip in 68.34 s. Six Node tests passed separately.

## 2026-12-22 — Descriptor sharing on existing rooms

`python -m scripts.verify_manifest_exports --strict-resources --load-repeats 4`
produced outputs/validation_ywdjtmj1/report.json. All six resolved JSON documents
and SHA-256 hashes of the GLB binary chunks matched the originals. Image data
already shared buffer views, so only the JSON descriptors shrink. Each count
below applies to both image and texture descriptors.

| Room / mode | Before → after | Bytes before → after | Triangles | Median Trimesh load ms before → after | Export s |
| --- | --- | --- | --- | --- | --- |
| Bedroom greybox | 0 → 0 | 21360 → 21360 | 372 | 6.24 → 5.33 | 0.155 |
| Bedroom realistic | 51 → 24 | 5059956 → 5058464 | 1914 | 44.48 → 25.97 | 4.666 |
| Bedroom stylized | 27 → 12 | 2963088 → 2962248 | 1914 | 23.66 → 22.90 | 2.954 |
| Kitchen greybox | 0 → 0 | 30256 → 30256 | 440 | 11.04 → 9.65 | 0.310 |
| Kitchen realistic | 171 → 30 | 7906916 → 7898956 | 5968 | 81.73 → 87.49 | 17.400 |
| Kitchen stylized | 39 → 15 | 4685556 → 4684220 | 5960 | 58.26 → 61.39 | 4.742 |

Four alternating loads per file, local CPU and warm filesystem. Timing varies
even on unchanged greybox files. No consistent load speed benefit demonstrated.
Peak memory, GPU use, browser decoding and engine performance unmeasured.

## 2026-12-22 — Studio project round trip

Six Node tests passed on the sample and both local manifests. Python passed
92 tests with one symlink skip in 61.70 s. The viewer module parsed and all
static control IDs resolved. The first cross-language trial failed on a
missing projection scale schema field. The corrected run in
outputs/studio_audit/0a97df87 moved each first prop by 0.04 m along X,
set yaw to 15 degrees, opened the first door and calibrated by 1.05.
After JSON reload both scenes validated, exported and resumed. All six GLBs
matched the edited X/Z translation and cosine of yaw within 1e-6 and contained
every collider target. Bedroom clearance is still disconnected. All 231 original
files matched. No WebGL, GPU or Unity execution is implied.

## 2026-12-22 — Playable exports

Bedroom greybox / realistic / stylized counts rose to 456 / 1926 / 1926 triangles
and kitchen to 532 / 5988 / 5980 with ceiling and separate windows. The same
0.28 m radius and 1.75 m capsule fits both scenes. Bedroom clearance splits into
several regions. These are geometric checks. Engine traversal remains untested.
All six GLBs loaded with collider targets present. Four focused passes and
90 full passes with one Windows symlink skip in 34.26 s. All 231 inputs unchanged.

## 2026-12-22 — Cached CPU runs before game geometry

Four isolated runs under outputs/continuation_audit/runs, each followed by one
verified resume. The six saved-scene exports matched A1 byte sizes, semantic
nodes, image and triangle counts. All 231 original files retained their hashes.

| Run suffix | Source and action | Seconds | Resume seconds | Grey / real / styled triangles |
|---|---|---:|---:|---|
| 4eeb92e2 | Bedroom saved | 6.78 | 0.48 | 372 / 1914 / 1914 |
| f573bec9 | Bedroom reconstructed | 17.37 | 0.57 | 312 / 1566 / 1566 |
| 37dd8925 | Kitchen saved | 14.60 | 1.05 | 440 / 5968 / 5960 |
| 928270e6 | Kitchen reconstructed | 36.95 | 1.20 | 440 / 5968 / 5960 |

Single observations with other CPU work running. The bedroom default was
2.672 × 4.070 m with two openings. Reapplying 2.889 × 3.441 m targets retained
two openings and a shifted perimeter. The saved north door was absent in both.
Both used door calibration (3.6586 versus saved 3.6588). Historical parameters
remain unknown. Kitchen geometry counts stayed stable. Realistic kitchen bytes
changed from 7,906,916 to 7,909,844. No ground truth or fresh inference.

Kitchen orphan inspection found degenerate faces in Counter_02. Counter_01,
Refrigerator_01 and Sink_01 passed legacy mesh checks with 28,644, 38,676 and
37,032 triangles respectively. All exceed the new generation target of 16,000.
No saved file was attached or replaced.

## 2026-12-22 — After A1 stabilization

`python -m scripts.verify_manifest_exports` successfully exported both saved rooms
in all three modes to `outputs/validation_8vu6kpjt/`. Full report: `report.json`
inside that directory. Every byte-size, triangle and embedded-image count matches
the baseline table below. Semantic node names also match. Exported mesh vertices
and node transforms are finite; eight input manifests/GLBs retain their checksums.

| Room | Mode | Export seconds (single run) |
| --- | --- | ---: |
| Bedroom | Greybox | 0.172 |
| Bedroom | Realistic | 6.034 |
| Bedroom | Stylized | 2.190 |
| Kitchen | Greybox | 0.217 |
| Kitchen | Realistic | 20.575 |
| Kitchen | Stylized | 5.355 |

These times cover validation/build/export, not loading the result for inspection,
model inference or texture extraction. No prior comparable timings were collected;
do not interpret this as a speed improvement or accuracy benchmark.

Validation improvement: five malformed audit cases now produce fatal findings;
the far-outside prop produces a geometry quality concern and remains editable.
Both unmodified saved manifests have zero findings with asset roots supplied.

Tests: baseline 25 passed (48.55s); focused 53 passed / 1 skipped (7.12s);
final **75 passed / 1 skipped / 3 warnings (57.03s)**. Real symlink test skipped for
Windows privileges; three warnings concern unchecked optional files in floor-plan
calls without an asset root. Permission-blocked initial runs are documented in
ENGINEERING_HANDOVER.md; only successful approved retries supply final results.
No GPU/Unity/browser or physical-ground-truth verification added by this batch.

---

## 2026-12-22 — Before A1 stabilization

Read-only saved GLB JSON inspection; indexed triangle counts. No captured outputs
were regenerated or overwritten.

| Room | Mode | Bytes | Triangles | Embedded images |
| --- | --- | ---: | ---: | ---: |
| Bedroom (`phase0`) | Greybox | 21,360 | 372 | 0 |
| Bedroom | Realistic | 5,059,956 | 1,914 | 51 |
| Bedroom | Stylized | 2,963,088 | 1,914 | 27 |
| Kitchen (`room_02`) | Greybox | 30,256 | 440 | 0 |
| Kitchen | Realistic | 7,906,916 | 5,968 | 171 |
| Kitchen | Stylized | 4,685,556 | 5,960 | 39 |

Bedroom: 4 walls / 3 openings / 5 props; kitchen: 6 / 2 / 17. No Ceiling nodes
or realistic_mesh references; kitchen has four unreferenced hero GLBs. Counts match
the supplied audit. Older PROJECT_STATE.md counts describe previous runs.

All six audit probes were accepted: NaN opening width, negative wall thickness,
NaN yaw, far-outside prop, unsupported schema, negative scale. Baseline tests:
25 passed in 48.55s on the approved full-suite retry.

No physical ground truth or measured accuracy; no fresh model inference, browser
timings, peak memory, or Unity run. Test time is not pipeline throughput.

A separate deterministic sampling-sensitivity probe used 2,000 points per view
from the same seven retained bed observations. Estimated depth changed from
0.656976 m to 1.192136 m (width 1.297156 to 1.337638 m). No production geometry
was changed or accuracy claimed. Local evidence: outputs/bed_sampling_wvtnz3ii/
comparison.json. This supports testing frame-balanced bounds before adoption.

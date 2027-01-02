# Walk2World development status

## 2027-01-02 - Alpha 4 mask/lifecycle milestone verified (Codex)

Implemented src/mask_artifacts.py; modified GPU callbacks, gpu_inference session
reuse, orchestrator staged execution and numeric historical callback fixture.
CPU verification: 8 new numerical/production-factory tests and 9 existing
orchestrator/worker tests passed. One corrupt mask reruns only SAM once; warm
resume initializes zero models. Exception cleanup checked at all three stages.
GPU allocation/performance NOT TESTED. Evidence: outputs/engine_v3_0_alpha4_20270102.
Remaining: furniture/structure/strict segmentation/portal/connectivity integration,
real cached replay, full regression/Studio/review package. Next: evidence bridge.


## 2027-01-02 - Engine V3.0 Alpha 3 Complete: Genuine Automatic Bridge & GPU Worker Verified (Antigravity)

- **Commits**: `27c483c`, `3d90e5c`, `523d914`, `b78389e`, `5ba3dfa`.
- **Automatic 9-window 4-room house**: `direct_fixture_poses_used=False`, **`8` accepted edges**, `1` anchored component, `max_t_err=0.0440 m`, `4` rooms, `glb_valid=True`, `nav_connected=True`.
- **Conservative (`W=12, O=4`)**: `52/60/64/68` frames passed automatically. **Real caches (4/4)**: `scale_err=0.0000`. **`16/16` failures passed.** **GPU worker**: real `gpu_inference` callbacks wired & CPU preflight-verified (live T4 untested). **14/14 CPU readiness conditions PASS.**

## 2027-01-02 - Engine V3.0 Alpha 2 Integration & GPU Readiness Complete (Antigravity)

- **Milestones pushed**: `1e27c70` (M1 window math/GPU profiles), `72127e3` (M2 real-cache adapter/orchestrator), `64c8726` (M3 video-derived textures/dual-sided shared walls), `13510d1` (M4 90 s rehearsal/16 failures/observability).
- **Verified**: `4/4` real caches replayed (`exact_rmse=0.0`, `syn_1.35x` `0.016 m`), `16/16` failure/recovery passed, `video_derived` GLB (`30` embedded PBR images, `shared_dual_faces=2`, `reload_valid=True`), `7/7` unique offline Playwright screenshots (`0` errors), selective single-window invalidation verified. **`friend_full_house_01.mp4` strictly locked.**

## 2027-01-02 - Engine V3.0 Alpha CPU Architecture & 40-Scenario Validation Complete (Antigravity)

- **Experimental multi-room (`3.0.0-alpha.1`)**: `40/40` deterministic synthetic scenarios passed; loop closure RMSE `0.1581 → 0.0060 m (−96.2%)`; connected 4-room `house.glb` valid & `100%` navigable; warm house pipeline `4/4` cache hits (`identical=True`).
- **Studio House Mode**: offline Playwright verified (`0` console/failed/HTTP 400+/external errors, `9/9` unique PNGs, portal crossing allowed, solid wall blocked, edit save/reload persisted).
- **Baselines & safety**: `v2_8_2_rc1` (`63914d2`) frozen locally (`4/4` SHA-256 matched); `4/4` inference caches healthy; **`friend_full_house_01.mp4` strictly locked**; Unity Editor not installed (`pending`).

## 2027-01-02 - Engine V2.8.2 Verified Across All 4 Cached Rooms (Antigravity)

- **Suite (`outputs/test_suite_x3mbp1o0/receipt.json`, exit `0`)**: Python **`407 passed, 2 skipped`**, Node **`23/23`**, **`6/6`** strict GLBs, `4/4` caches healthy, **`0/0/0/0`** cold/warm diffs (`41.81 s` warm).
- **4-room metrics (`v2_8_2_clean`)**: `room_01` `33/102 @ 0.5402` (`cDoor=1, aInt=0`), `room_02` `71/172 @ 0.4749` (`reachable=1.0`), `friend_bedroom_01` `57/143 @ 0.4626` (`cDoor=0, aInt=1`), `friend_bedroom_02` (post-blind dev) `60/141 @ 0.5780` (**`vol=0.00000 m³`**, `cDoor=1, aInt=1`, `without_appliance +2.261 pp`).
- **Reports**: `docs/engine_v2_8_2_*.md`, `docs/engine_v3_0_synthetic_readiness.md`. **`friend_full_house_01.mp4` strictly locked.** Unity Editor not installed.

## 2027-01-02 - Engine V2.8.1 Verified Across All 4 Cached Rooms (Antigravity)

- **Test suite (`outputs/test_suite_18x6a265/receipt.json`, exit `0`)**: Python **`399 passed, 2 skipped`**, Node **`23/23`**, **`6/6`** strict GLBs, `4/4` inference caches healthy, **`0/0/0/0`** cold/warm manifest diffs, **`25/25`** unique Studio PNGs (`0` console/HTTP 400+ errors).
- **4-room metrics (`v2_8_1_clean`)**: `room_01` `33/102 @ 0.5402` (`+0.172 pp`, `pen=1`), `room_02` `71/172 @ 0.4749` (`pen=0`), `friend_bedroom_01` `57/143 @ 0.4626` (`pen=0`), `friend_bedroom_02` (post-blind dev) `64/141 @ 0.5469` (`zIoU 0.2482`, `cErr 0.0750`, vol **`0.1254 m³`**, `pen=0`, `without_appliance` **`+1.835 pp`**).
- **Reports**: `docs/engine_v2_8_1_{scale_audit,geometry_report,object_evaluation,regression_report,release_assessment}.md`. **`friend_full_house_01.mp4` strictly locked.** Unity runtime pending.

## 2027-01-02 - Engine V2.8.0 Verified Across All 4 Cached Rooms (Antigravity)

- **Cache parity (`w2w_tex_cache_v2`)**: **`0` cold/warm manifest diffs** on all 4 rooms (`12 → 0` on `friend_bedroom_02`), `−41.9%` to `−46.9%` warm speedup.
- **4-room fixed-denominator eval**: `room_01` `33/102 @ 0.5385`, `room_02` `71/172 @ 0.4749`, `friend_bedroom_01` `57/143 @ 0.4626` (`Δ=0.0000` on all 3); `friend_bedroom_02` (post-blind dev) `68/141` (`mIoU 0.5172`, common **`+0.0778`**, vol **`0.7736 → 0.2892 m³`**, unresolved **`4 → 1`**).
- **Reports**: `docs/engine_v2_8_{cache_logic_audit,semantic_improvements,geometry_improvements,generalization_report,release_assessment}.md`. **`friend_full_house_01.mp4` strictly locked.**

## 2027-01-02 - V2.7 Blind External Validation Complete (`friend_bedroom_02`, Frozen V2.6.5 RC1) (Antigravity)

- **GPU session**: single authorized free T4 (`a9b254b5a58e4d77802a33ba665d621a`, `190.74 s` GPU stages, runtime released / `active_assignments: 0`). **`friend_full_house_01.mp4` strictly locked.**
- **Blind Mode A baseline (`ae432ef`, manifest `3dc81bcc...`)**: `9.8539 m²`, `6W/2D/0Amb/1Win/12P`, `0/16` cameras repaired, `81/141` (`mIoU 0.4155`, `zIoU 0.2387`, `cErr 0.1022`; `v2_6_2→v2_6_5` common `Δ=0.0000`, `legacy→v2_6_5` `+0.0123`), `direct_free=48.57%`, `4/4` inference caches healthy.
- **Reports**: `docs/external_blind_02_validation_report.md`, `docs/v2_7_generalization_assessment.md`. Frozen `src/` & `viewer/` untouched.

## 2027-01-01 - V2.7 Final Authorization Readiness: READY_FOR_AUTHORIZATION (Antigravity)

- **Freeze gate resolved**: exact original raw hash `7e09bd56...` reproduced (`True`); canonical Git-blob LF hash `15ba362e...`; `127` exact, `23` CRLF-only text, `0` content/binary/missing diffs, `7` allowlisted post-freeze `tools/`+`tests/`.
- **Strict gate logic**: `tools/preflight_gate.py` + `tests/test_preflight_gate.py` (`6/6`).
- **Frozen `src/` & `viewer/`**: 100% untouched vs `ae432ef`.

## 2027-01-01 - V2.7 Final Preflight Verified — GO (Antigravity)

- **Quarantine**: `7,758/7,758` SHA-256 verified (`0` missing/mismatched/extra/protected). **Canonical GLBs**: `246/246` matched (`6/6` `trimesh`-loadable).
- **Baselines protected**: `phase0`, `room_02`, `validation_zymjdry0` (`19` archive candidates / `2,249.14 MB`).
- **Frozen `ae432ef` & replay**: LF-normalized `src/`+`viewer/` exact match (`3101f74107ff3171`); 3-room cached replay exact match (`33/102 @ 0.5385`, `71/172 @ 0.4749`, `57/143 @ 0.4626`).
- **Full suite (`outputs/test_suite_avyrz8id/receipt.json`, exit `0`)**: Python **`376/2`**, Node **`23/23`**, **`6/6`** GLBs, `3/3` inference caches healthy.

## 2027-01-01 - Project Cleanup Stage B Complete (Antigravity)

- **Active workspace**: `8.222 GB → 5.247 GB` (`−36.2%`); **`7,758` files (`3,056.79 MB`)** reversibly quarantined (`100%` SHA-256 verified; `0` deletions; `0` caches cleared).
- **Protected & RC1**: `3/3` inference caches `healthy: true`; `src/`/`viewer/` **`0` lines changed vs frozen `ae432ef`**.
- **Post-cleanup verification**: Python cleanup/storage/RC1/V2.6.5 tests passed, Node **`23/23`**, offline Chromium Studio passed.

## 2027-01-01 - Engine V2.6.5 RC1 Final Freeze Verified (Antigravity)

- **Tested Git SHA / CI**: `ae432ef` (`53173054496`) **`completed / success`**.
- **Suite (`outputs/test_suite_z386n_of/receipt.json`, exit `0`)**: Python **`372 passed, 2 skipped`**, Node **`23/23`**, **`6/6`** strict GLBs, **`3/3`** byte-identical determinism.
- **Playwright RC1**: **`23/23` unique shots**, authoritative selector verified, **`console_errors=0`**, **`failed_reqs=0`**, **`http_400+=0`**.
- **24-run soak**: early `256.05 MB` → late `254.01 MB` (`Δ = −2.04 MB`), handles `404 → 404`, peak flat `1424.02 MB`.
- **Freeze & runbook**: `outputs/release_candidates/v2_6_5/freeze_manifest.json`, `docs/release_candidate_v2_6_5.md`, `docs/external_validation_runbook.md`.

## 2027-01-01 - Engine V2.6.5 + Studio verified across all 3 rooms (Antigravity)

- **CI baseline**: `dc7d44f` (`51934530973`) **completed / success** (8 consecutive green runs).
- **Fresh single-run test suite (`outputs/test_suite_or2v2o8q/receipt.json`, exit `0`)**: Python **`367 passed, 2 skipped`**, Node **`22/22`**, **`6/6`** strict GLBs.
- **Forensics**: `fx/fy ∈ [0.9963, 1.0024]`, `(cx, cy)=(259.0, 259.0)`, `det(R)=1.0`, floor tilt `0.177°–0.683°` (no calibration bug).
- **Boundary & visibility**: `room_01` dedup `1` + abstained (`margin=0.1039`); direct free floor: `room_01 91.36%`, `room_02 90.62%`, `friend_bedroom_01 78.12%`.
- **Visual fix & parity**: `room_02` countertop white specular streaks eliminated (`disable_roughness_map=True`); common-obs IoU Δ **`0.0000`** across all 3 rooms (`33/33`, `71/71`, `57/57`); `22/22` unique fresh PNGs.
- **Caches & packages**: `3/3` inference caches healthy (`0` deleted); `engine_v2_6_5_lightweight_review.zip` (`2.75 MB`, `53` checksums) & `engine_v2_6_5_complete_review/` (`76` checksums) strictly validated.

## 2026-12-26 - Engine V2.6.4 + Studio verified across all 3 rooms (Antigravity)

- **CI baseline**: `419bd28` (`51932704411`) **completed / success** (7 consecutive green runs).
- **Fresh single-run test suite (`outputs/test_suite__p3dqbw1/receipt.json`, exit `0`)**: Python **`360 passed, 2 skipped`**, Node **`22/22`**, `6/6` strict GLBs.
- **Exact floor coverage**: `room_01 3.6845`, `room_02 4.7461`, `friend_bedroom_01 4.4694 m²`.
- **Stage-pure collision**: `friend_bedroom_01` raw **`0.51781 m³`** → phys **`0.27485 m³`** (`0` unresolved).
- **Memory & perf**: zero leak (`151.2 → 156.6 MB` live RSS); alternating warm `V2.6.4 9.370 s` vs `V2.6.2 9.685 s`.

## 2026-12-26 - Engine V2.6.3 + Studio verified across all 3 rooms (Antigravity)

- **CI baseline**: `4fcbee8` (`51927062336`) **completed / success** (6th consecutive green run).
- **6-way fixed-denominator benchmark**:
  - `room_01`: `33/102`, `mIoU=0.5385`, `cErr=0.0699` (zero regression).
  - `room_02`: max wall-attach **`0.678 → 0.400 m (−41.0%)`**, `mIoU 0.4580 → 0.4749 (+0.0169)`, `cErr 0.0842 → 0.0778`, `unresolved=0`.
  - `friend_bedroom_01`: `2` non-destructive assemblies, front-mounted thin mirror (`0.355 → 0.045 m`), physical overlap **`0.51781 → 0.27485 m³ (−46.9%)`**, `unresolved=0`, `57/143`, `mIoU=0.4626`.
- **Visual QA Pass #2**: `27/27` verified shots (`0` errors, `0` failed reqs); `colab_baseline_riwljr4z` `166/166` matched; `3/3` inference caches healthy (`0` deleted).

## 2026-12-26 - Engine V2.6.2 + Studio verified across all 3 rooms (Antigravity)

- **CI baseline**: `474ffdf` (`51923291296`) **completed / success** (5th consecutive green run).
- **Fixed-denominator 5-way benchmark**: zero regressions on `room_01` (`33/102`, `mIoU=0.5385`) and `room_02` (`74/172`, `mIoU=0.4580`); `friend_bedroom_01` `Cabinet_02 → Cabinet_04` regression resolved (`V2.6.1→V2.6.2` `+0.0227` common-obs IoU; `Door_01` demoted to `ambiguous_opening_candidates`).
- **Derivative texture cache (measured cold → warm)**: `room_01 19.71→12.71 s (−35.5%)`, `room_02 28.80→19.31 s (−33.0%)`, `friend_bedroom_01 23.26→15.05 s (−35.3%)`.
- **Full suite (`outputs/test_suite_u4ohahdx/receipt.json`, exit `0`)**: Python **`351 passed, 2 skipped`**, Node **`21/21`**, `6/6` strict GLBs.

## 2026-12-26 - Engineering cleanup, logic audit & cache safety complete (Antigravity)

- **Strictly non-destructive**: `0 bytes` deleted; `tools/cache_audit.py --verify-inference` confirmed **`3/3` authorized inference caches healthy** (`0` corrupt/missing/mismatched).
- **Bugs fixed**: `viewer/index.html:1889` (`rebuildScene()` → `save()`), `src/scene_reconstructor.py` (indexed closest-match V2.6.1 observation lookup), `src/triposr_runner.py` (3 silent `except Exception: pass` → warnings).
- **Consolidated**: 4 duplicate IoU helpers → `src/geometry_tolerances.py::box_iou_xyxy`; `tests/test_cleanup_logic_audit.py` added.
- **Reports**: `engineering_cleanup_report.md`, `code_logic_audit.md`, `performance_optimization_report.md`, `cache_management.md`.

## 2026-12-26 - Engine V2.6.1 + Studio verified across all 3 rooms (Antigravity)

- **Opt-in `relation_policy="v2_6_1_clean"` (`engine_version="2.6.1"`)**: zero regressions on `room_01` (`14.8516 m²`, `6W/2D/0Win/6P`, `0` prob) and `room_02` (`22.9862 m²`, `6W/1D/1Win/15P`, `0` prob, `+0/-0/~0` vs V2.6).
- **`friend_bedroom_01` (unseen)**: `rej=2` (`Appliance_02`, `Stove_01` restorable), `Tv_01` `tv → mirror`, `Cabinet_02` merged into `Cabinet_04`, `Sink_01`/`Counter_01` preserved outside `Wall_North` (`adjacent_room`, `clamp_shift_m=0.0`), `Door_01` flagged `ambiguous_sliding_wardrobe_suspected (0.90)`, problematic overlaps `7 → 0` (`7 → 3` legacy eval), non-mirror vol `0.5965 → 0.0863 m³`.
- **Verification**: `outputs/test_suite_2s3_a9p5/receipt.json` exit `0` (`342 passed, 2 skipped` Python, `21/21` Node, `6/6` GLBs), offline Chromium (`outputs/webgl_iroer8ju`), Unity static `3/3`, Playwright `21` shots (`0` errors), privacy scan `0 flagged`, `166/166` `colab_baseline_riwljr4z` SHA-256 hashes verified.
- **Packages**: `outputs/review/engine_v2_6_1_lightweight_review.zip` (`2.32 MB`, `92` entries) & `outputs/review/engine_v2_6_1_complete_review/` (`210` files). Report: `docs/engine_v2_6_1_report.md`.

## 2026-12-26 - External T4 validation complete for development room 1 (Antigravity)

- **CI baseline**: `5213e00`, `d29c478`, `94ad146` — **3 consecutive `completed / success` runs**.
- **Authorized free T4 run**: `fe291902417341979592afdba0507ae4` (`0` critical errors, `3m45s` GPU stages, runtime released, Drive owner-only verified).
- **Results**: `8/8` mirrors clean (`0.966–1.025`), `10 → 4` walls (`13.01 m²`), zero-blue patterned bedspread recovered, `Tv_02` `tv → laptop`, 1-to-1 matcher `multi: 17 → 0` (`IoU 0.4408 → 0.4976`). Honest defects documented in `docs/external_dataset_validation_report.md`.
- **Reserved / deferred**: bedroom 2 locked; full-house 90 s video deferred.

## 2026-12-25 - Engine V2.6, external prep & V3.0 foundation (Antigravity)

- **CI baseline**: `5213e00` **completed / success** (`51812327244`).
- **External dataset**: located `Walk2World_External_Test_01/` (`friend_bedroom_01.mp4` dev inspected, `friend_bedroom_02.mp4` locked, `friend_full_house_01.mp4` deferred); Colab CLI verified idle/free (no cloud write/GPU run yet pending user approval).
- **Engine V2.6 (`relation_policy="v2_6_clean"`)**: `room_02` `multi_assigned: 11 → 0`, `unique_matched: 65 → 66/162`, `mean IoU: 0.4354 → 0.4675`, `cErr: 0.0875 → 0.0712`, `overlaps_problematic=0` in both rooms.
- **V3.0 foundation**: `Sim(3)` window alignment, cut/drift segmentation, room revisits, shared doorways, Unity-compatible `export_house_bundle`.
- **Final verification (`outputs/test_suite_rqdd0ds6/receipt.json`, exit `0`)**: Python **`333 passed, 2 skipped`**, Node **`20/20`**, `6/6` strict GLB exports, offline Chromium (`outputs/webgl_15hidp49`, exit `0`), Playwright kitchen walkthrough framing verified (`4.2 m` clear, full kitchen visible!), **`231/231`** hashes, `0` flagged. Report: `docs/engine_v2_6_and_external_prep_report.md`.

## 2026-12-25 - Engine V2.5 verified: Structural decomposition, furniture completion, colour-independent fabric & CI fix (Antigravity)

- **CI fix**: guarded gitignored `outputs/room_02/scene_manifest.json` in `tests/test_studio_editor.mjs` (resolves `ac60256` step 7 failure).
- **Opt-in Engine V2.5 (`relation_policy="v2_5_clean"`)**:
  - `room_02`: `Counter_04` decomposed (`0.947 m` + `0.40 m` gap + `Counter_04_Shelf_01` `1.413 m`, `conf=0.902`); `invalid_appliance_interpenetration`: **`2 → 0`**; `65/162` unique matched (`40.12%` cov, `79` proj, `unmatched=[]`).
  - `room_01`: `Bed_01` completed (`1.292×0.613×1.313 m → 1.535×0.613×1.620 m`, `Wall_02` gap `0.032 m`); `0` problematic overlaps (`2` grazing); crisp floral bedsheet recovered via colour-independent `k=2` clustering; `32/88` unique matched (`36.36%` cov, `unmatched=[]`).
- **Visual & packages**: Playwright **`11/11`** (`0` errors); Package A `11.93 MB` (`40` unique entries, `0` broken links) & Package B (`44` checksummed files, `0` broken links).
- **Final verification (`outputs/test_suite_96fcxru3/receipt.json`, exit `0`)**: Python **`323 passed, 2 skipped`**, Node **`19/19`**, `6/6` strict GLB exports, offline Chromium (`outputs/webgl_avs8fcm9`, exit `0`), **`231/231`** hashes, `0` flagged. Report: `docs/engine_v2_5_report.md`.

## 2026-12-25 - Engine V2.4 verified: Walkthrough spawn fix, blue bedsheet, Microwave_01, honest support audit & dual packages (Antigravity)

- **CI baseline**: `a02a871` **completed / success**.
- **Fixes**: `selectWalkthroughSpawn` fixes L-shaped `Wall_02` walkthrough
  spawn; strict fabric tier recovers blue floral `Bed_01`; `Microwave_01` no
  longer floats (`unmatched_entities=[]` both rooms); honest overlap classes
  flag `2` `invalid_appliance_interpenetration` inside tall `Counter_04`;
  70/30 held-out PnP validation + separated unique/total reprojection diffs.
- **Final verification (`outputs/test_suite_l5i9jics/receipt.json`, exit `0`)**:
  Python **`320 passed, 2 skipped`**, Node **`19/19`**, `6/6` strict GLB exports,
  Playwright walkthrough **`11/11`**, offline Chromium (`outputs/webgl_r1kgftgn`,
  exit `0`), **`231/231`** hashes.
- **Report**: `docs/engine_v2_4_report.md`.

## 2026-12-25 - Engine V2.3 verified: PnP pose repair, semantics, split-storage dedup, guarded counter continuity & migration (Antigravity)

- **CI baseline**: `75ef530` **completed / success** via GitHub Actions API.
- **Opt-in Engine V2.3 (`relation_policy="v2_3_clean"`, `repair_camera_poses=True`)**:
  - `room_01`: `14/16` divergent poses repaired, reprojection matches **`5→34`**
    (`38.64%` cov), mean IoU **`0.5777` (`0.6066` post-ref)**, problematic
    overlaps **`3→0`** (`1` grazing), `Tv_01` **`tv→laptop`**.
  - `room_02`: `1/16` pose repaired, matches **`44→71`** (`35.19%` cov),
    mean IoU **`0.4497` (`0.4663` post-ref)**, problematic overlaps **`0`**,
    `Counter_01 + Counter_03` merged with confidence `0.675`.
- **Studio**: `planSaveMigration`/`applySaveMigration` preview & backup UI,
  Engine V2.3 selector auto-discovery (`?room=sample` guarded), `Laptop` label.
- **Final verification (`outputs/test_suite_w9c53yvj/receipt.json`, exit `0`)**:
  Python **`316 passed, 2 skipped`**, Node **`18/18`**, `6/6` strict GLB exports,
  offline Chromium (`outputs/webgl_uqmv65vc`, exit `0`), **`231/231`** hashes.
- **Report**: `docs/engine_v2_3_report.md`.

## 2026-12-25 - Engine V2.2 verified: Kitchen overlap cleanup, PBR fix, Studio version selector & `310/2` suite (Antigravity)

- **Opt-in Engine V2.2 (`relation_policy="v2_2_clean"`)**: `room_02` kitchen
  `0` problematic overlaps (merged `Cabinet_03 × Cabinet_06`, unified window
  slab, `6W/1D/1W/14P`, `44` reprojection matches / `mean IoU=0.3968`);
  `room_01` bedroom `14.85 m²`, `6W/2D/0W/7P` (merged `Desk_01 × Counter_01`).
- **PBR & Studio UX**: eliminated granite specular fireflies, upgraded
  lighting/contact shadows (`2048×2048` PCFSoft), added live Reconstruction
  Version selector/badge, separated template dropdown, added incompatible-save
  backup/download, and pushed stale-GLB cache fix (`09afab0`).
- **Full suite (`outputs/test_suite_0vha8s53/receipt.json`, exit `0`)**:
  Python **`310 passed, 2 skipped`**, Node **`17/17`**, `6/6` strict GLB exports,
  `231/231` original hashes matched. Report: `docs/engine_v2_2_report.md`.

## 2026-12-25 - Engine V2.1 verified: Portal anchoring, visibility-aware bounds, 24-scenario suite & `304/2` suite (Antigravity)

- **Opt-in upgrades (legacy defaults preserved)**: `src/portal_anchoring.py`
  (`2/2` `room_01` doors with `14.85 m²` compact floor), `visibility_aware`
  bounds (`0.062 m → 0.004 m` partial-view shrinkage drift), sloped ceilings,
  window occlusion diagnostics, room dimension audit, 24-scenario suite (`96`
  runs / `0` critical), `36`-combo kitchen factorial (`36/36` invariant
  `6W/1D/1W/17P`), capture/profile UI wiring, multi-room dedup, `tools/run_new_video.py`.
- **Full suite (`outputs/test_suite_1zi1gw63/receipt.json`, exit `0`)**:
  Python **`304 passed, 2 skipped`**, Node **`17/17`**, `6/6` strict GLB exports,
  offline Chromium (`outputs/webgl_obp_4_oh`), `231/231` original hashes matched.
- **Reports**: `docs/engine_v2_1_report.md` and 5 companion reports.

## 2026-12-25 - Engine V2 verified: Plane-filtered ceiling, boundary v2, production-path bench & `294/2` suite (Antigravity)

- **CI**: `af9e084` (`51762182053`) **completed / success** (4th consecutive green run).
- **Production upgrades (opt-in, legacy defaults preserved)**:
  `src/ceiling_estimation.py` (`~44%` lower ceiling error on real pipeline),
  `boundary_policy="v2_doorway_aware"` (`room_02` invariant, `room_01`
  hallway elongation cut with honest `2 → 1` door trade-off noted), and
  `src/evaluation/production_path_bench.py`.
- **Clean single-run suite (`outputs/test_suite_eje_klzr/receipt.json`, exit `0`)**:
  Python **`294 passed, 2 skipped`**, Node **`17/17`**, `6/6` strict GLB exports,
  `231/231` original hashes matched.

## 2026-12-25 - Capture assistant, selection v2, metric depth interface, LOO calibration, multi-room foundation & clean 291/2 suite (Antigravity)

- **CI**: `e7efd3c` (`51760460676`) **completed / success** (including
  `--offline` Chromium Studio + `test_studio_editor.mjs`).
- **Clean single-run suite (`outputs/test_suite_knqbpgxi/receipt.json`, exit `0`)**:
  Python **`291 passed, 2 skipped`**, Node **`17/17`**, `6/6` strict GLB exports,
  `231/231` original hashes matched.
- **Delivered**: Phase 2/10 failure taxonomy & Mode B vs C paired analysis,
  local-only gitignored private eval harness, `src/capture_assistant.py`,
  `best_sequence_v2`, `src/metric_depth.py` + license audit,
  `calibrate_with_leave_one_out`, `src/multi_room.py`,
  `src/processing_profiles.py`, and 3 new docs (`capture_quality_report.md`,
  `metric_depth_integration.md`, `multi_room_architecture.md`).

## 2026-12-25 - Offline Studio, realistic 72-room synthetic suite, scale audit, v2 GLB export & adapters (Antigravity)

- **Offline Studio**: vendored pinned `three@0.169.0` (7 files, `907 kB`, MIT
  license); verified in real Chromium with external network blocked
  (`outputs/webgl_8yb05b35`, `errors: []`, `blocked_external_requests: []`).
- **Benchmark & scale audit**: audited v1 synthetic flaws
  (`docs/benchmark_methodology_audit.md`), shipped 72-room independent-error
  3-split suite (`src/evaluation/realistic_synthetic.py`), 4-method scale fusion
  comparison (`docs/automatic_scale_evaluation.md`), and uncalibrated interval
  labels.
- **Studio v2 GLB export**: verified real `Window_Manual_01` wall cutout,
  semantic override, parent-child link, Mode B tag, and all 3 GLBs
  (`tests/test_studio_v2_export.py` passed).
- **Adapters & multi-project**: functional `ARKitScenesAdapter` /
  `Structured3DAdapter`, `pipeline_eval.py`, `project_workspace.py`, and 6 guides.
- Verified: effective `283` Python passed / `2` skipped, Node `17/17`, `6/6`
  strict exports, `231/231` original hashes matched, privacy scan `0` flagged.

## 2026-12-25 - Generalization architecture, 3 modes, statistical scale fusion & benchmark framework (Antigravity)

- Codified unseen-environment generalization principle permanently in `AGENTS.md`
  and `docs/generalization_architecture.md`; verified public dataset licensing
  & access matrix in `docs/public_datasets_evaluation.md` (zero downloads).
- Added `src/reconstruction_modes.py` (strict Mode A / B / C separation),
  statistical prior distributions & CI90 fusion in `src/calibration.py`
  (opt-in `scale_policy="statistical_fusion"` in `src/scene_reconstructor.py`),
  reusable `src/evaluation/` benchmark package, and Studio mode/uncertainty
  summary readout.
- Full suite (`outputs/test_suite_k4ujg_iu/receipt.json`, exit `0`): Python
  **`276 passed, 2 skipped`**, Node **`17 passed`**, `6/6` strict GLB exports.
  Original hashes: **`231/231` matched**. Privacy scan: `22` paths, `0` flagged.
- Synthetic Mode A/B/C (28 diverse rooms) and cached CPU Mode A baselines
  (`room_01` development, `room_02` regression, zero GT fed) recorded in
  `BENCHMARK_REPORT.md`.

## 2026-12-25 - Milestones E–K verified: Live cutouts, editor, walkthrough & v2 persistence (Antigravity)

- Wired `viewer/editor.mjs` into `viewer/index.html` and upgraded
  `viewer/project.mjs` (`Project.restore`) with backward-compatible v1/v2
  persistence, drift-free multi-ref calibration (`m`/`cm`/`mm`), 2-pt 3D measure,
  live 3D wall cutouts, nested parent-child rotation/scale, semantic override,
  duplicate merge, hinge/swing flips, collision-aware walkthrough, 5-slot backup
  snapshots, keyboard shortcuts, and compare-original toggle.
- Full suite (`outputs/test_suite_xpqugu6b/receipt.json`, exit `0`): **`265 passed,
  2 skipped`**, Node **`16 passed`**, 6 strict exports passed. `231/231`
  original hashes matched. Playwright Chromium E2E (`outputs/e2e_studio_20261225/e2e_report_v2.json`,
  exit `0`): `console_errors: []`, `failed_requests: []`.
- See `docs/studio_e2e_milestones_20261225.md`.

## 2026-12-25 - Milestone C: Reflection diagnostics & live Studio integration verified (Antigravity)

- `src/reflection_diagnostics.py`: flags `room_01 (1,1)` (`1.43 m2`, `63.6%`
  curved non-mirror door wall + `36.4%` mirror-frame pts, `0` cams / `0` floor
  frames) as `uncertain_mirror_adjacent` (`auto_removed: false`); kitchen
  `(0,1)` stays `low`.
- `viewer/diagnostics.mjs` + `viewer/index.html`: live Quality Gates (`8` gates),
  Door Sweep Physics (`0°..90°` live 3D leaf slider), Manual Opening Editor,
  Parent-Child Attach/Detach, Search Filter, and Bottom Status Strip.
- Full suite (`outputs/test_suite_56t8xvwe/receipt.json`): **`263 passed, 2 skipped`**,
  Node **`10 passed`**, 6 strict exports passed, all exit `0`. `231/231` original
  hashes matched. Playwright Chromium E2E (`outputs/webgl_16yvadrm`) + panel
  audit (`outputs/studio_ui_audit_20261225/`) passed with `0` errors.
- See `docs/mirror_studio_20261225.md`.

## 2026-12-25 - Milestones A & B verified (Antigravity)

- **Milestone A (`2dbf7fe`, CI `51731271939` passed)**: controlled area/scale
  factorial (`outputs/scale_area_audit_20261225/`), `src/calibration.py`
  (weighted median, correlated-cue deduplication, MAD outliers, manual refs),
  and border-clipped east-door fix (`fresh_ea` AND `calib_ea` both recover 2 doors;
  kitchen invariant).
- **Milestone B**: `src/object_relations.py`, `src/validation/door_sweep.py`
  (kitchen `Door_01` has `0` physical collisions, `1.1 cm` clearance; bedroom
  entrance `Door_01` clear with `1.67 m`), `src/validation/quality_gates.py`
  (9 explicit gates), synthetic generalization suite, and Unity static checks.
- Full suite (`outputs/test_suite_2uczrsyq/receipt.json`): **`261 passed, 2 skipped`**,
  Node **`9 passed`**, 6 strict saved-GLB exports passed; all exit `0`.
  Original artifact hashes `231/231` matched (Milestone 3 check).
  Unity Editor not installed (no runtime claim).

## 2026-12-25 - Milestone 3: Furniture duplicate cleanup, 45° door-swing, scale propagation & Studio verified (Antigravity)

Clean opt-in `evidence_aware` reconstruction removes phantom `Wardrobe_02` on
`room_01` (`props: 8 -> 7`, both real doors intact, `Door_01` entrance clear at
45° and 90° with `0.232 m` open threshold reachability) while leaving `room_02`
kitchen completely untouched (`17` props, `Door_01` clears 45° leaf).
Full suite: `241 passed, 2 skipped` (43.15 s), Node `9 passed`, 6 strict exports
passed (`outputs/test_suite_vcet4f4o/receipt.json`). `231/231` original hashes
match. Playwright Chromium Studio (`outputs/webgl_lyyaalis`): `complete: true`,
`errors: []`, visually inspected. Unity Editor not installed.
See `docs/scale_playability_20261225.md`.

## 2026-12-25 - Milestone 2: Both bedroom doors recovered (opt-in) & window hints verified (Antigravity)

Opt-in `boundary_policy="evidence_aware"` + `entrance_policy="evidence_aware"`
recovers **both** real bedroom doors (`Door_01` entrance + `Door_02` east) in
the calibration variant (`23.4183 m2`, reachable `9.545 m2`, outside cams `[15]`),
recovers the entrance (`0 -> 1` door) in the fresh GPU default, and keeps the
kitchen 100% invariant (`19.6225 m2`, 1 door / 1 window, 17 props, 0 outliers).
Read-only `curtained_window_hints` flags the occluded east window (`Wall_08`).
Tests: 236 passed/2 skipped (44.94 s), Node 9 passed, 6 strict saved-GLB exports
passed, all exit 0 (`outputs/test_suite_huaimsqd/receipt.json`).
See `docs/entrance_window_trace_20261225.md`.

## 2026-12-25 - Milestone 1: Evidence-aware boundary estimation verified (Antigravity)

Controlled occupancy-threshold (33%–37%), grid-resolution (0.10–0.40 m), and
origin-offset (0–11 cm) sweeps on both cached rooms completed with visual
overlays under `outputs/occupancy_sensitivity_20261225/`. Added opt-in
`src/boundary_estimation.py` (`boundary_policy="evidence_aware"`, default
`"legacy"`), camera-15 statistical outlier detection, and 8 regression tests.
System tests: 233 passed/2 skipped (66.08 s), Node 9 passed, 6 strict saved-GLB
exports passed, all exit 0 (`outputs/test_suite_0h67vs1l/receipt.json`).
See `docs/boundary_estimation_20261225.md`. Next: flat door-vs-storage duplicate
safeguard (`Wardrobe_02`), curtained-window review hint, scale propagation, and
45° door-swing checks.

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

## 24 December evidence/calibration continuation

Uncommitted working tree based on 84d4bcb. Latest receipt-backed results: system
194/1, isolated CPU 193/2, Node 9, six strict GLB checks, all exit 0. Four later
focused packaging/receipt checks passed. Original hashes: 231/231. Browser
evidence and calibration variants complete without errors; Unity remains pending.
Bedroom experimental variant recovers one door but lacks the original entrance
and window. See [current report](docs/opening_calibration_20261224.md).
Next: structural boundary/anchor evidence, not automatic adoption of this variant.

## 24 December local checkpoint (uncommitted)

Base 84d4bcb, branch checkpoint/colab-validation-20261223; origin matches that
base by read-only ls-remote. Local fixes and pending scope are recorded in
[batch report](docs/p0_batch_20261224.md). System 184/1, isolated 183/2, Node 9;
all processes exit 0. Packaging has one additional focused pass. Last GPU and
Unity status below remain historical. Next: evidence-aware opening/scale repair.

23 December 2026. Branch `checkpoint/colab-validation-20261223` starts at
verified origin/main `3515e5d4151c7514ef24b9457bfc3250ddcfabab`.
The [remote checkpoint](https://github.com/srujalgupta/Walk2World/tree/checkpoint/colab-validation-20261223)
was verified at `a71f7139de148c5ff1be4035a330c2292e5d1f2f` for this GPU batch.
[Ubuntu CI passed](https://github.com/srujalgupta/Walk2World/actions/runs/51307630266)
for that worker base. Follow-up code revisions are cf656bf and e53c858.
[Check the current branch runs](https://github.com/srujalgupta/Walk2World/actions?query=branch%3Acheckpoint%2Fcolab-validation-20261223)
for subsequent commits. Use `python -m tools.dev sync-status` and
`python -m tools.dev report` for current remote SHA, HEAD, changed path
count, local worker revisions and comparisons. Main remains separate.

The 76-file worker that actually ran has SHA-256
`2069c5f971ca559599484b92938d095c6387bb68e60a553490df7f76cf483d37`.
The private [interactive review](outputs/colab/863d53d9252b46b2b3dd7be1331c8990/Room_review.html)
and [verified comparison](outputs/colab/863d53d9252b46b2b3dd7be1331c8990/comparison_d0649a47.json)
are on the development workstation. Read the [GPU guide](GPU_VALIDATION_GUIDE.md)
for offline verification. No GPU rerun is required to inspect this batch.

| Area | Latest evidence |
| --- | --- |
| Implemented | Manifest validation, reconstruction and clearance diagnostics, journal recovery, three exports, Studio edits, Unity package, CLI and Run All workflow |
| Locally tested | Windows Python 164 passed / 1 skipped, isolated 163 / 2, all 231 original hashes matched. Node 8 passed, isolated pip check clean |
| Cached reconstruction | outputs/colab_baseline_riwljr4z/20261223_103720_699d13d7 and 20261223_103740_db31ea59 both resumed, 0 critical, 3 and 14 warnings |
| Browser verified | Both fresh rooms passed Playwright Chromium with the ceiling cutaway in all modes. No bedroom door available to exercise. [Benchmarks](BENCHMARK_REPORT.md) include times and output paths |
| Experimental | Adaptive selection and opening placement. Bedroom entrance, sweep conflicts, kitchen support and four orphan meshes require review |
| GPU verified | Tesla T4 CUDA 13.0. Both videos completed VGGT, DINO and SAM, and generated all six GLBs. No Unity or survey claim |
| Drive verified | Mounted folder ID matched. Retrieved both completed results after interruption. All 44 inference and 160 journaled output files verified. Zero assignments on the server. Local stop receipt missing |
| Unity pending | [CPU fixture and engine tests](UNITY_TESTING_GUIDE.md) prepared. No Editor run |
| Physical survey pending | No measured reference dimensions. [Reconstruction](RECONSTRUCTION_QUALITY_REPORT.md) and [clearance](PLAYABILITY_REPORT.md) describe remaining findings |

Next label bedroom doorway and storage observations against source views,
check physical reference lengths, then replay the recovered predictions on CPU.
The new bedroom has no accepted openings. Keep the saved scenes intact. Preserve
scene_manifest.json as the interchange contract and all original captures.

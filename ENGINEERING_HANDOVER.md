# Engineering handover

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


## 2027-01-02 - Engine V3.0 Alpha 3 Complete — Ready for First Authorized Free-Tier T4 Run (Antigravity)

- Focused commits on `checkpoint/colab-validation-20261223`: `27c483c` (M1 honest alignment status), `3d90e5c` (M2 automatic window-to-house bridge + doorway-plane clipping), `523d914` (M3 executable production GPU worker), `b78389e` (M4 genuine rehearsal + multi-seed robustness + scored interior framing), `5ba3dfa` (room-owned interior target fix).
- **All 14/14 CPU-verifiable readiness conditions PASS** (item #15 live T4 execution intentionally held for separate user authorization). **`friend_full_house_01.mp4` strictly locked.**
- **Next**: review `outputs/review/engine_v3_0_alpha3_lightweight_review.zip` & `engine_v3_0_alpha3_complete_review/`; decide on explicit single-session free-tier T4 authorization (`conservative`, `W=12, O=4`) using `tools/multi_window_gpu_worker.py`.

## 2027-01-02 - Engine V3.0 Alpha 2 Complete (Antigravity)

- Opt-in **`3.0.0-alpha.2`** on `checkpoint/colab-validation-20261223` (milestones `1e27c70`, `72127e3`, `64c8726`, `13510d1`). V3.0 Alpha 1 (`de7d0a3`) and `v2_8_2_rc1` (`63914d2`) untouched. **`friend_full_house_01.mp4` strictly locked**; zero GPU runs.
- Closed all Alpha 1 integration gaps: exact window math + T4 profiles (`conservative` `W=12, O=4` recommended), real 4-cache inference adapter, multi-window orchestrator with DINO/SAM dedup & hard GPU auth gate, video-derived dual-sided `house.glb` textures, 90 s CPU rehearsal + `16/16` failure-recovery tests, planar-vs-collinear observability, selective window invalidation, `Desk_02` forensic audit (`reach_with=0.4795` vs `without_diag=0.4505` — preserved), and `7/7` unique offline Playwright comparative screenshots (`0` errors).
- **Next**: review `outputs/review/engine_v3_0_alpha2_lightweight_review.zip` & `engine_v3_0_alpha2_complete_review/`; decide whether to grant explicit single-session free-tier T4 authorization (`docs/engine_v3_0_alpha2_execution_readiness.md`).

## 2027-01-02 - Engine V3.0 Alpha CPU Architecture Complete (Antigravity)

- Opt-in experimental **`3.0.0-alpha.1`** (`walk2world_house_v3_alpha`). Single-room defaults (`v2_8_2_rc1` @ `63914d2`) and `v2_6_5_rc1` (`ae432ef`) untouched. **`friend_full_house_01.mp4` strictly locked**; zero GPU/Colab runs.
- Added house manifest schema/validator, adaptive window planner, robust weighted RANSAC+IRLS `Sim(3)` alignment, SciPy `least_squares` Sim(3) pose graph & loop-closure verifier, conservative room segmentation, shared wall & reciprocal doorway reconciliation, cross-room object identity, global scale manager (Mode A/B/C isolated), connected navigation, connected `house.glb` exporter, incremental window pipeline, 40-scenario synthetic suite, and offline Studio House Mode (`viewer/house.mjs`, `viewer/house_studio.html`).
- Fixed `src/pipeline_runner.py` top-level `stages_s` / `performance` / non-null `texture_cache`.
- Verified: **`40/40`** synthetic scenarios, **`9/9`** offline Playwright House Mode shots (`0` errors), **`4/4`** inference caches healthy, **`26/26`** Node tests. Unity Editor not installed (`pending`).
- **Next**: review `outputs/review/engine_v3_0_alpha_lightweight_review.zip` & `engine_v3_0_alpha_complete_review/`; decide on explicit authorization for first real free-tier T4 run on `friend_full_house_01.mp4` (`docs/engine_v3_0_real_execution_runbook.md`).

## 2027-01-02 - Engine V2.8.2 Complete Across All 4 Cached Rooms (Antigravity)

- Opt-in **`relation_policy="v2_8_2_clean"`** (`engine_version="2.8.2"`, audit-only `v2_8_2_audit`). Legacy, frozen `v2_6_5_rc1` (`ae432ef` / manifest `3dc81bcc...`), V2.8.0 (`64fd3f7`), and V2.8.1 (`d4d6390`) untouched.
- **Key fixes**: post-demotion doorway audit + dual swing + BFS reachability (`BUG-V282-01/02`), `merge_sliver_counter_in_cabinet_v282()` (`friend_bedroom_02` overlap vol **`0.00000 m³`**), NTFS junction/PID guards in `tools/temp_lifecycle.py`, broad-phase AABB & prepared polygon fast paths, dead `math` import removed (`src/boundary_hypotheses.py`), controlled 20-trial perf proof (`+1.1%` vs V2.8.0 — OS contention confirmed), `10/10` synthetic V3.0 tests.
- **Verified**: `outputs/test_suite_x3mbp1o0/receipt.json` (`407/2` Python, `23/23` Node, `6/6` GLBs), `4/4` caches healthy, `0/0/0/0` cold/warm diffs (`41.81 s` warm), quarantine intact (`7,758` entries). Unity Editor not installed (`pending`).
- **Next**: review `outputs/review/engine_v2_8_2_lightweight_review.zip` & `engine_v2_8_2_complete_review/`; decide whether to authorize V3.0 multi-room run on locked `friend_full_house_01.mp4`.

## 2027-01-02 - Engine V2.8.1 Complete Across All 4 Cached Rooms (Antigravity)

- Opt-in **`relation_policy="v2_8_1_clean"`** (`engine_version="2.8.1"`, ablations `v2_8_1_conc`, `v2_8_1_curt`, `v2_8_1_mon`). Legacy, frozen `v2_6_5_rc1` (`ae432ef` / manifest `3dc81bcc...`), and V2.8.0 (`64fd3f7`) untouched & reproducible.
- **Key fixes**: concave L-polygon wall clamp (`src/object_completion.py` — eliminated `Desk_01` `Wall_05` protrusion & boosted `room_01` `0.5385→0.5402`), curtain-dominated low-conf storage rejection (`friend_bedroom_02` vol **`0.2892→0.1254 m³`, `−83.8%` vs V2.6.5**), post-thinning `monitor` subtype (`Tv_01`), plus `src/collision_severity.py`, `src/room_containment.py`, `tools/temp_lifecycle.py` (dry-run only).
- **Verified**: `outputs/test_suite_18x6a265/receipt.json` (`399/2` Python, `23/23` Node, `6/6` GLBs), `4/4` caches healthy, `0/0/0/0` cold/warm manifest diffs, `25/25` unique Studio PNGs (`0` console errors / `0` HTTP 400+), Stage B quarantine intact (`7,758` entries). Unity Editor runtime pending.
- **Next**: inspect `outputs/review/engine_v2_8_1_lightweight_review.zip` & `engine_v2_8_1_complete_review/`; decide on remaining `room_01` `Appliance_01` alcove clip, `friend_bedroom_01` cabinet overlaps, or explicit authorization for V3.0 multi-room work on locked `friend_full_house_01.mp4`.

## 2027-01-02 - Engine V2.8.0 Complete Across All 4 Cached Rooms (Antigravity)

- Opt-in **`relation_policy="v2_8_clean"`** (`engine_version="2.8.0"`, ablation steps `v2_8_0..v2_8_4`). Legacy and frozen `v2_6_5_rc1` (`ae432ef` / blind manifest `3dc81bcc...`) remain untouched & reproducible.
- **Cache parity fixed (`w2w_tex_cache_v2`)**: **`0` diffs** across all 4 rooms (`−42%` to `−47%` warm speedup); full keyframe SHA-256, `fsync`, per-prop `texture_source` provenance, `file_digest` consolidation.
- **4-room metrics**: `room_01`/`room_02`/`friend_bedroom_01` **`Δ=0.0000`**; `friend_bedroom_02` (post-blind dev) common-obs (`n=68`) **`+0.0778`** (`0.4394→0.5172`), overlap vol **`0.7736→0.2892 m³ (−62.6%)`**, unresolved **`4→1 (−75%)`**, `6W/1D/2Amb/0Win/10P`.
- **Minor follow-ups**: move `monitor` subtype tag after `apply_thin_physical_geometry_v263()`; multi-component base+upper shrine (`Cabinet_01×Counter_02`); corridor sliver guard (`Desk_02`); bed length truncation (`Bed_01`); curtained window recovery.
- **Next**: review `outputs/review/engine_v2_8_lightweight_review.zip` & `engine_v2_8_complete_review/`, then decide whether to authorize V3.0 multi-room run on locked `friend_full_house_01.mp4`.

## 2027-01-02 - V2.7 Official Blind External Validation Complete (`friend_bedroom_02`) (Antigravity)

- Single authorized free T4 run (`a9b254b5a58e4d77802a33ba665d621a`) **complete & runtime released** (`0` active assignments, `0` balance, `0` rate). **`friend_full_house_01.mp4` remains strictly locked.**
- Frozen Mode A `v2_6_5_rc1` (`ae432ef`) manifest SHA-256 `3dc81bcc94a54808cfbc3b577042fa7cf5463cddd6e5ea2543573bcf1e88afe7` locked in `blind_freeze_receipt.json` before replays/visual inspection; `22/22` raw hashes verified; `4/4` inference caches healthy.
- Key findings (`docs/external_blind_02_validation_report.md`, `docs/v2_7_generalization_assessment.md`): clean L-shaped boundary (`9.8539 m²`, `6W`), `0/16` cameras repaired, `81/141` (`mIoU 0.4155`, `zIoU 0.2387`; `v2_6_2→v2_6_5` common `Δ=0.0000`), `0` rejections (`Stove_01` at `y=2.19 m`, giant `Appliance_01`), `0` merges (`Desk_01×Counter_01` `cont=1.0`), `Door_02`=wardrobe, `Window_01`=portrait, cache-hit bug omitting `props[i].texture_source`.
- **Next**: review `outputs/review/friend_bedroom_02_blind_review.zip` & `friend_bedroom_02_complete_review/`, then scope generalizable **Engine V2.8** fixes (no room hardcoding) for ceiling-height appliance/stove, cross-height AC/curtain split, co-located flat-top dedup, hinged-wardrobe door demotion, wall-art vs window gating, and texture-cache `texture_source` parity.

## 2027-01-01 - V2.7 Final Authorization Readiness: READY_FOR_AUTHORIZATION (Antigravity)

- Resolved failed `frozen_worktree_hash_verified` gate: exact original raw hash `7e09bd56...` **reproduced** (`True`) over the `150` files tracked at `ae432ef`; immutable Git-blob LF hash `15ba362e...` established (`127` exact, `23` CRLF-only text, `0` content/binary/missing diffs).
- Added `tools/preflight_gate.py` & `tests/test_preflight_gate.py` (`6/6`) ensuring failed/unresolved mandatory gates always yield `BLOCKED_TECHNICAL_VERIFICATION`.
- **Next**: await explicit user authorization for ONE free-tier Colab T4 run on `friend_bedroom_02.mp4` (`docs/v2_7_final_authorization_readiness.md`).

## 2027-01-01 - V2.7 Final Preflight Complete — GO (Antigravity)

- Verified Stage B CI (`53177465641` `success`), `7,758/7,758` quarantine SHA-256s (`0` missing/extra/protected), `246/246` canonical GLBs (`6/6` loadable), protected `phase0`/`room_02`/`validation_zymjdry0` (revised archive: `19` dirs / `2,249.14 MB`), LF-normalized `src/`+`viewer/` exact match to `ae432ef` (`3101f74107ff3171`), exact 3-room cached replay parity, and full suite (`376/2` Python, `23/23` Node, `6/6` GLBs).
- **Next**: await explicit user authorization for ONE free-tier Colab T4 blind validation run on reserved `friend_bedroom_02.mp4` (`docs/external_validation_runbook.md`).

## 2027-01-01 - Project Cleanup Stage B Complete (Antigravity)

- Reversibly quarantined **`7,758` files (`3,056.79 MB`)** to `<USER_HOME>\Walk2World_Quarantine\20270101_stage_b\` (`100%` SHA-256 verified; `0` permanent deletions; `0` caches cleared; `0` physical disk bytes reclaimed yet on same volume `C:\`).
- Active workspace dropped `8.222 GB → 5.247 GB` (`−36.2%`). Frozen `src/` & `viewer/` remain **100% identical to `ae432ef`**.
- Restore anytime via: `python -m tools.project_cleanup --manifest "<USER_HOME>\Walk2World_Quarantine\20270101_stage_b\transaction_manifest.json" --restore`.
- **Next**: ready for V2.7 blind validation on reserved `friend_bedroom_02.mp4` once user authorizes one free Colab T4 run (`docs/external_validation_runbook.md`).

## 2027-01-01 - Engine V2.6.5 RC1 Final Freeze Ready (Antigravity)

- **Tested candidate**: `v2_6_5_rc1` at `ae432ef75de1caf395214df1d966dcccd5a76f01` (CI `53173054496` `success`).
- **All 7 review findings (A–G) resolved** with zero changes to automatic V2.6.5 geometry (`room_01`/`room_02`/`friend_bedroom_01` identical to V2.6.4 geometry): authoritative selector, 0 HTTP 400+ errors, isolated 3×3 cold/warm perf, 24-run soak (`Δ = −2.04 MB`, handles `404→404`), matched+unmatched obs export, separated overview camera, strict `release_validator.py`, `freeze_manifest.json`, and blind validation dry-run.
- **Fresh suite (`outputs/test_suite_z386n_of/receipt.json`, exit `0`)**: Python `372/2`, Node `23/23`, `6/6` GLBs, `3/3` byte-identical determinism, `3/3` caches healthy.
- **Final private archive**: `outputs/review/v2_6_5_final_freeze_review.zip` (gitignored, `< 20 MB`, strictly validated).
- **Next**: await explicit user review & authorization before unlocking `friend_bedroom_02.mp4` for ONE free-tier Colab T4 blind validation run (`docs/external_validation_runbook.md`).

## 2027-01-01 - Engine V2.6.5 + Studio verified (Antigravity)

- Added opt-in `relation_policy="v2_6_5_clean"` (`engine_version="2.6.5"`):
  - `src/boundary_hypotheses.py`: canonical polygon deduplication (`_canonical_poly_key`) + confidence-based abstention (`min_margin_to_override=0.25`; `room_01` abstained cleanly at `margin=0.1039`).
  - `src/floor_visibility.py`: planar raycasted floor visibility replacing `1.8 m` circles (`direct/occluded/unknown/occupied` + PNGs).
  - `src/asset_library.py` + `src/room_builder.py`: optional `disable_roughness_map=True, roughnessFactor=0.62` for `counter_stone` (eliminates `room_02` overhead white glare without touching `assets_cc0`).
  - `viewer/editor.mjs` + `viewer/index.html`: added `selectTopCameraCandidates` / `getTopCameraCandidates(5)`, `v2_6_5_summary.json` probe, and fixed `loadRoomPreset` cache reuse (`url === activeManifestUrl`).
  - `tests/test_engine_v2_6_5.py` (`7/7`), `docs/blind_validation_protocol.md` (prep only; reserved footage untouched).
- **Verified**: `outputs/test_suite_or2v2o8q/receipt.json` (`367 passed, 2 skipped`, Node `22/22`, `6/6` GLBs), `3/3` inference caches healthy (`0` deleted), `22/22` unique fresh WebGL screenshots, 12-run mixed-room memory loop (`peak=1247.56 MB`, cycle 4 median `10.096 s`).
- **Packages (local gitignored)**: `engine_v2_6_5_lightweight_review.zip` (`2.75 MB`, `54` entries, `53` checksums, `bad_crc=None`) & `engine_v2_6_5_complete_review/` (`76` checksummed files, strictly validated).
- **Next**: verify CI on push, review V2.6.5 archive, and await explicit user authorization before running a single blind validation pass on reserved `friend_bedroom_02.mp4` (`docs/blind_validation_protocol.md`).

## 2026-12-26 - Engine V2.6.4 + Studio verified (Antigravity)

- Added opt-in `relation_policy="v2_6_4_clean"` (`engine_version="2.6.4"`):
  - `src/floor_coverage.py` (exact polygon union + PNGs), `src/boundary_hypotheses.py` (non-circular scoring), `src/evaluation/release_validator.py` (rejects stale receipts/mismatched versions).
  - Atomic `raw_observation_geometry` fixes stage-mixing in mirror collision audit (`raw = 0.51781 m³`, `phys = 0.27485 m³`).
  - Proven zero memory leak (`live RSS 151.2 → 156.6 MB`) and zero perf regression (`V2.6.4 9.37 s` vs `V2.6.2 9.69 s`).
  - Fresh single-run suite `outputs/test_suite__p3dqbw1/receipt.json` (`360 passed, 2 skipped`, Node `22/22`, `6/6` GLBs).
  - Honest note: `counter_stone` specular streaks come from the `assets_cc0` roughness map texture (`roughnessFactor × texture.G`).
- **Next**: verify CI on push; review `engine_v2_6_4_lightweight_review.zip` before deciding on V2.6.5 (counter roughness map + mirror mounting) or blind reserved validation on `friend_bedroom_02.mp4`.

## 2026-12-26 - Engine V2.6.3 + Studio verified (Antigravity)

- Added opt-in `relation_policy="v2_6_3_clean"` (`engine_version="2.6.3"`):
  - `src/furniture_assemblies.py`: non-destructive assemblies (`Assembly_01` on `Wall_West`, `Assembly_02` on `Wall_South`) + thin front-mounted mirror (`0.355 → 0.045 m`).
  - `src/physical_relationships.py`: raw vs physical OBB collision audit (`friend_bedroom_01` `0.51781 → 0.27485 m³`, `0` unresolved; `room_02` `0` unresolved; `room_01` `1` unresolved honestly flagged).
  - `src/parametric_furniture.py` + `src/room_builder.py`: opt-in multi-part procedural generators (`geometry_source="procedural"`, crisp bed skirt + top floral/geometric sheet, doors, handles, legs, toe-kicks, fridge split, mirror).
  - `src/scene_reconstructor.py::_attach_wall_prop_flush_v263`: capped `room_02` wall-attach shift **`0.678 → 0.400 m`**, `mIoU 0.4580 → 0.4749`, `cErr 0.0842 → 0.0778`.
  - `src/boundary_estimation.py::build_floor_coverage_heatmap`: cell coverage + wall evidence.
  - `viewer/editor.mjs` + `viewer/index.html`: 20-ray 3D frustum camera composition (`-32°..+10°`), assembly/thin-surface inspector fields, `v2_6_3_summary.json` probe.
- **Next**: verify CI on push; review `engine_v2_6_3_lightweight_review.zip` before authorizing `friend_bedroom_02.mp4` holdout or V2.6.4 polish (`counter_stone` roughness `0.30 → 0.50`, batch RSS release).

## 2026-12-26 - Engine V2.6.2 + Studio verified (Antigravity)

- Added opt-in `relation_policy="v2_6_2_clean"` (`engine_version="2.6.2"`):
  - `src/evaluation/fixed_reprojection.py`: fixed-denominator raw-detection evaluator + `compare_fixed_reports`.
  - `src/object_relations.py::merge_overlapping_same_wall_storage_v262`: resolves `Cabinet_02 → Cabinet_04` regression (`+0.0227` common-obs IoU vs V2.6.1; `46/47` identical vs V2.6).
  - `src/scene_reconstructor.py`: demotes `ambiguous_sliding_wardrobe_suspected` doors into `ambiguous_opening_candidates`.
  - `src/room_builder.py` (thin framed reflective `mirror`), `src/texture_extractor.py` (cosine-blended seamless bedcover tiling).
  - `src/texture_cache.py` + `src/pipeline_runner.py`: versioned derivative texture cache (`−33.0%` to `−35.5%` warm-run speedup; `8.3–9.6×` faster textures!).
  - `viewer/index.html` + `viewer/editor.mjs`: `getSceneIdentity()`, `loadExplicitPreset()`, default-hidden `adjacent_room` meshes revealed via Ownership toggle, `v2_6_2_summary.json` probe.
  - Tests: `tests/test_engine_v2_6_2.py` (`4/4`); full suite `351 passed, 2 skipped` Python, `21/21` Node, `6/6` strict GLBs (`outputs/test_suite_u4ohahdx/receipt.json`).
- **Next**: verify CI on push; review `engine_v2_6_2_lightweight_review.zip` before authorizing reserved holdout validation on `friend_bedroom_02.mp4`.

## 2026-12-26 - Deep engineering cleanup, logic audit & cache safety (Antigravity)

- **Bug fixes (`fix:`)**: fixed undefined `rebuildScene()` in `viewer/index.html:1889` (`→ save()`); replaced first-match `O(P×O×D)` observation lookup in `src/scene_reconstructor.py` with indexed closest-match `O(D)`; replaced 3 silent `except Exception: pass` blocks in `src/triposr_runner.py` with warnings.
- **Refactoring & cache utility (`refactor:`)**: consolidated 4 duplicate IoU helpers into `src/geometry_tolerances.py::box_iou_xyxy`; removed verified unused imports; added read-only `tools/cache_audit.py` (`3/3` inference caches verified healthy, `0` bytes deleted); added `tests/test_cleanup_logic_audit.py` (`5/5`).
- **Reports (`docs:`)**: `docs/engineering_cleanup_report.md`, `docs/code_logic_audit.md`, `docs/performance_optimization_report.md`, `docs/cache_management.md`.
- **Review archive**: `outputs/review/engineering_cleanup_logic_audit.zip` (local, gitignored).

## 2026-12-26 - Engine V2.6.1 + Studio verified (Antigravity)

- Added opt-in `relation_policy="v2_6_1_clean"` (`engine_version="2.6.1"`) preserving Legacy & V2.0–V2.6 untouched:
  - `src/room_ownership.py`, `src/opening_classification.py` (new)
  - `src/semantic_classification.py` (`apply_semantic_validation_v261`), `src/object_relations.py` (`merge_overlapping_same_wall_storage_v261`, `classify_scene_overlaps_v261`), `src/room_builder.py` (`mirror` PBR), `src/texture_extractor.py` (upscale penalty + `2×` native cap tiling), `src/scene_reconstructor.py`.
  - `viewer/editor.mjs` + `viewer/index.html` (ownership/support/restore controls, semantic provenance, 7 optional diagnostic overlays, honest `"unknown"` badge, `v2_6_1_summary.json` probe).
  - Tests: `tests/test_engine_v2_6_1.py` (`9/9`) and 21st JS test in `tests/test_studio_editor.mjs`.
- **Full suite (`outputs/test_suite_2s3_a9p5/receipt.json`, exit `0`)**: Python `342 passed, 2 skipped`, Node `21/21`, `6/6` strict GLB exports, offline Chromium (`outputs/webgl_iroer8ju`, exit `0`), Unity static `3/3`, Playwright `21` shots (`0` errors).
- **Important forensic corrections**: `Sink_01`/`Counter_01` raw coords were `0.92..1.12 m` outside `Wall_North` (legacy clamped them inside); `Appliance_02` was bed-blanket + ceiling-fan `range hood` cross-height merge; `friend_bedroom_01` Legacy `ov_prob=3` (not `5`); `12/23` weak pairs came from pre-selection `stages.selection.details.stats.motion`.
- **Report & packages**: `docs/engine_v2_6_1_report.md`, `outputs/review/engine_v2_6_1_lightweight_review.zip` (`2.32 MB`), `outputs/review/engine_v2_6_1_complete_review/` (`210` files).
- **Next task**: verify GitHub Actions CI after push; decide whether to authorize V2.7 polish (walkthrough vs `Door_01` wardrobe placement, seamless bedcover repeat, `room_02` wall-snap audit) or unlock reserved `friend_bedroom_02.mp4` validation.

## 2026-12-26 - External unseen-house T4 validation (development room 1) (Antigravity)

- Executed authorized free T4 batch `fe291902417341979592afdba0507ae4` (`94ad146` CI **success**, owner-only Drive permissions verified, runtime auto-terminated).
- Fixed hardcoded `test_videos` in `tools/colab_bootstrap.py` and `tools/run_colab_tests.py` recovery check (`94ad146`).
- Raw `inference/` archived locally (gitignored) under `outputs/external_test_01/friend_bedroom_01/inference/`; compared legacy baseline, V2.5, and V2.6 on identical GPU predictions.
- Key next generalizable V2.6 fixes before freeze: (1) thin door-leaf (`<=0.12 m` observed depth) vs deep wardrobe guard, (2) high-elevation kitchen-only category plausibility guard (`stove`/`range hood`), (3) curtain/mirror-to-prop overlap suppression.
- Report: `docs/external_dataset_validation_report.md`.

## 2026-12-25 - Engine V2.6, external prep & V3.0 foundation (Antigravity)

- `src/dataset_registry.py`: private registry, OpenCV decoded-dim + ffprobe metadata (no GPS/location), fail-closed reserved-holdout lock, `plan_temporal_windows`.
- `src/reprojection.py`: opt-in `one_to_one=True` conflict-free assignment (`room_02` `multi_assigned: 11 → 0`, `IoU 0.4354 → 0.4675`, `cErr 0.0875 → 0.0712`, `Sink_01` purifier fix).
- `src/scene_reconstructor.py`: added opt-in `relation_policy="v2_6_clean"` (`engine_version="2.6"`).
- `viewer/editor.mjs` + `viewer/index.html`: `scoreWalkthroughViewpoint` (visible props + openings + sightline) and Engine V2.6 auto-discovery probe.
- `tools/run_colab_tests.py` + `tools/colab_job.py`: `--videos-dir` / `--drive-videos-subpath` for `Walk2World_External_Test_01` (dry-run ready; awaiting user approval before `--execute --confirm-free`).
- `src/multi_room.py`: experimental V3.0 helpers (`align_overlapping_windows_sim3`, `estimate_trajectory_segments`, `detect_room_revisits`, `associate_shared_doorways`, `export_house_bundle`).
- Tests: `tests/test_coordinate_roundtrip.py`, `tests/test_multi_room_v3.py`, `tests/test_engine_v2_6.py`, and 20th JS test in `tests/test_studio_editor.mjs`.
- Report: `docs/engine_v2_6_and_external_prep_report.md`.

## 2026-12-25 - Engine V2.5 verified (Antigravity)

Built & verified opt-in Engine V2.5 (`relation_policy="v2_5_clean"`) on `checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`):
- `src/structural_decomposition.py`: bimodal counter+shelf decomposition (`room_02` `Counter_04` → lower `0.947 m` + `0.40 m` gap + `Counter_04_Shelf_01` `1.413 m`, `conf=0.902`; `invalid_appliance_interpenetration: 2 → 0`).
- `src/object_completion.py`: multi-view `p15/p85` envelope completion with free-space veto & per-axis edge clamping (`room_01` `Bed_01` `1.292×0.613×1.313 m → 1.535×0.613×1.620 m`, `overlaps_problematic=0`).
- `src/texture_extractor.py`: colour-independent texture-first `k=2` LAB + Laplacian fabric clustering (removed V2.4 blue hue tier; crisp floral `Bed_01_bedcover_albedo.png` from `frame_006.jpg`, zero brown wood bleed).
- `src/scene_reconstructor.py`: wired opt-in `relation_policy="v2_5_clean"` (aligned `lifted` points, decomposition, completion, appliance re-seating, `engine_version="2.5"` audit metadata).
- `viewer/index.html`: added Engine V2.5 selector discovery (`?room=sample` guarded).
- `tests/test_studio_editor.mjs`: guarded gitignored `outputs/room_02/scene_manifest.json` with `existsSync` (fixes `ac60256` CI step 7).
- `tests/test_engine_v2_5.py`: 3 tests covering bimodal decomposition + solid protection, multi-view completion + veto + wall contact, and colour-independent fabric clustering (incl. full-width sheet above flat footboard).
- Report: `docs/engine_v2_5_report.md`. Dual packages built locally (gitignored): `engine_v2_5_lightweight_review_20261225.zip` (`11.93 MB`, `40` unique entries) & `engine_v2_5_complete_review_20261225/` (`44` checksummed files).

## 2026-12-25 - Engine V2.4 verified (Antigravity)

Resolved independent Engine V2.3 visual/physical audit findings on
`checkpoint/colab-validation-20261223` (`a02a871` CI **success**; `main` untouched):
- `viewer/editor.mjs` + `viewer/index.html`: `selectWalkthroughSpawn` +
  `measureForwardSightline` fix concave L-shape `Wall_02` walkthrough spawn;
  `window.__walk2worldDebug` powers scene-aware Playwright checks.
- `src/texture_extractor.py`: strict fabric-vs-wood tier priority recovers real
  blue floral `Bed_01_bedcover_albedo.png`.
- `src/scene_reconstructor.py`: fixed `Microwave_01` tall-shelf jump bug
  (`room_02` `unmatched_entities: []`).
- `src/object_relations.py`: honest physical-support sub-classification
  (`invalid_appliance_interpenetration`, `partially_embedded_appliance_review`,
  `embedded_sink_in_counter`, `resting_on_counter`).
- `src/reprojection.py`: 70/30 held-out PnP validation, separated unique vs
  total projection counts, `compare_reprojection_reports`.
- Report: `docs/engine_v2_4_report.md`.

## 2026-12-25 - Engine V2.3 verified (Antigravity)

Built & verified opt-in Engine V2.3 on `checkpoint/colab-validation-20261223`
(`origin` synced at `75ef530`, CI **success**; `main` untouched at `3515e5d`):
- `src/reprojection.py` + `src/multiview_refinement.py`: PnP RANSAC pose repair
  (fixed `14/16` divergent `room_01` frames, `11.5°–50.3°`), near-plane box
  clipping, coverage/per-class metrics, `cv2.clipLine` overlays, and bounded
  no-regression refinement (`room_01` matches `5→34`, IoU `0.375→0.578→0.607`;
  `room_02` matches `44→71`, IoU `0.397→0.450→0.466`).
- `src/semantic_classification.py` + `src/asset_library.py` + `src/room_builder.py`:
  context-aware refinement (`Tv_01`: `tv→laptop` using `kenney/laptop`, low
  range-hood downgrade + `manual_review_required` flags).
- `src/object_relations.py` + `src/scene_reconstructor.py` (`relation_policy="v2_3_clean"`):
  split-storage dedup (`Wardrobe_01 × Refrigerator_01`, `room_01` problematic
  overlaps `3→0`), `_connect_collinear_counters_v23` with contradiction checks
  & reversible provenance (`Counter_01 + Counter_03`, conf `0.675`, `room_02`
  problematic overlaps `0`).
- `viewer/project.mjs` + `viewer/index.html`: `planSaveMigration` /
  `applySaveMigration`, migration preview UI, Engine V2.3 selector discovery.
- `src/evaluation/metrics.py`: fixed `None` height in dimension-only eval.
- Final receipt `outputs/test_suite_w9c53yvj/receipt.json` (exit `0`): Python
  **`316 passed, 2 skipped`**, Node **`18/18`**, `6/6` strict GLB exports,
  offline Chromium (`outputs/webgl_uqmv65vc`, exit `0`), **`231/231`** hashes.
- Report: `docs/engine_v2_3_report.md`. Review package:
  `outputs/engine_v2_3_review_package_20261225` (gitignored).

## 2026-12-25 - Engine V2.2 verified (Antigravity)

Completed & visually verified opt-in Engine V2.2 on
`checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`):
- `09afab0`: Studio preset GLB `cache: "no-store"` fix.
- `src/object_relations.py` + `src/scene_reconstructor.py` (`relation_policy="v2_2_clean"`):
  upper-cabinet duplicate merge (`Cabinet_03 × Cabinet_06`), cross-category
  duplicate merge (`Desk_01 × Counter_01`), `_connect_collinear_counters`,
  `classify_scene_overlaps`, `audit_entrance_orientation`. Kitchen `room_02`
  now has **`0` problematic overlaps** (`4` valid `supported_appliance`).
- `src/texture_extractor.py`: smoothed luminance + physical roughness bands
  eliminating granite specular fireflies.
- `src/reprojection.py`: multi-view reprojection consistency (`room_02`: `44`
  matches, `mean IoU=0.3968`).
- `viewer/index.html`: live Reconstruction Version selector/badge, separated
  `Add Copy from Room` template block, incompatible-save backup/download,
  `2048×2048` PCFSoft shadows & softer lighting.
- Full suite (`outputs/test_suite_0vha8s53/receipt.json`, exit `0`): Python
  **`310 passed, 2 skipped`**, Node **`17/17`**, `6/6` strict GLB exports,
  `231/231` original hashes matched. Review package:
  `outputs/engine_v2_2_review_package_20261225` (`34` files, `START_REVIEW.bat`).

## 2026-12-25 - Engine V2.1 verified (Antigravity)

Built & verified opt-in Reconstruction Engine V2.1 on
`checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`):
- `src/portal_anchoring.py` (`boundary_policy="v2_1_portal_anchored"`): recovers
  both `room_01` doors (`Door_01` `A_retracted_room_wall` score `0.9348`) with
  zero hallway expansion (`14.85 m²`, `6` walls). Kitchen `36/36` factorial
  combos preserve `6W / 1D / 1W / 17P`.
- `src/observation_bounds.py` (`prop_bounds_policy="visibility_aware"`): cuts
  partial-view shrinkage drift `0.062 m → 0.004 m`, best object accuracy across
  all 3 splits of 24-scenario suite (`2.37% / 2.11% / 1.94%`).
- `src/ceiling_estimation.py` (sloped ceiling consensus + kitchen trace),
  `src/opening_evidence.py` (`diagnose_window_evidence`),
  `src/evaluation/metrics.py` (`audit_room_dimension_definitions`),
  `src/evaluation/production_path_suite.py` (24 scenarios, 3 splits),
  `src/multi_room.py` (shared-wall dedup, exterior doors, combined export),
  `tools/tester_app.py` (capture assistant + profiles),
  `tools/run_new_video.py`.
- Full suite (`outputs/test_suite_1zi1gw63/receipt.json`, exit `0`): Python
  **`304 passed, 2 skipped`**, Node **`17/17`**, `6/6` strict GLB exports,
  offline Chromium (`outputs/webgl_obp_4_oh`), `231/231` original hashes matched.
- Review package: `outputs/engine_v2_1_review_package_20261225` (gitignored,
  `167` checksummed files). Zero private values in Git.

## 2026-12-25 - Engine V2 verified (Antigravity)

CI `51762182053` (`af9e084`) passed. Delivered opt-in production upgrades:
- `src/ceiling_estimation.py` (`ceiling_policy="plane_filtered"`): cuts
  synthetic production-path ceiling error `~44%` (`6.7% → 3.7%`).
- `src/boundary_estimation.py` (`boundary_policy="v2_doorway_aware"`): blocks
  sparse `cams=[]` hallway spurs while preserving supported empty rooms
  (`room_02` kitchen unchanged: `6` walls, `1` door, `1` window, `17` props,
  `0` critical errors). Honest trade-off: `room_01` entrance cluster drops when
  wall retracts past snap threshold (decoupling portal anchoring is next).
- `src/evaluation/production_path_bench.py`, `tests/test_engine_v2.py`,
  `docs/engine_v2_ablation_report.md`.
- Clean single-run receipt `outputs/test_suite_eje_klzr/receipt.json` (exit `0`):
  Python **`294 passed, 2 skipped`**, Node **`17/17`**, `6/6` strict GLB
  exports, `231/231` original hashes matched. Zero private numbers in Git.

## 2026-12-25 - Continuation from e7efd3c verified (Antigravity)

CI `51760460676` (`e7efd3c`) passed. Delivered & verified:
- Phase 2/10 failure taxonomy (`outputs/realistic_benchmark_20261225/failure_and_bc_analysis.json`):
  `27/72` Mode A failures dominated by `low_boundary_iou` (`23`) &
  `high_global_or_aniso_scale_error` (`22`); Mode C worse than Mode B on
  `29/72` scenes (`19` with `>5%` ref spread) from anisotropic distortion.
- Phase 11 local-only private eval (`private_eval/bedroom.private.json` &
  `outputs/private_eval_reports/`, strictly gitignored; zero private values in
  Git or tracked docs): froze Mode A before loading GT; identified boundary
  elongation and underestimated ceiling crop as primary real-world error modes.
- `src/capture_assistant.py`, `best_sequence_v2` in `src/capture_motion.py`,
  `docs/capture_quality_report.md`.
- `src/metric_depth.py`, `docs/metric_depth_integration.md` (verified AMLR /
  CC-BY-NC-4.0 / academic non-commercial licenses; zero weights downloaded).
- `calibrate_with_leave_one_out` in `src/calibration.py`.
- `src/multi_room.py`, `docs/multi_room_architecture.md`,
  `src/processing_profiles.py`.
- Tests: `test_capture_assistant.py`, `test_metric_depth.py`,
  `test_multi_room.py`, `test_loo_and_profiles.py`.

Clean single-run receipt `outputs/test_suite_knqbpgxi/receipt.json` (exit `0`):
Python **`291 passed, 2 skipped`**, Node **`17/17`**, `6/6` strict GLB exports;
`231/231` original hashes matched; privacy scan `0` flagged.
Next: push & verify CI; improve boundary over-extension & ceiling-height
estimation generally across both cached rooms + synthetic point-cloud tests.

## 2026-12-25 - Continuation from 430b29e verified (Antigravity)

CI `51758019798` (`430b29e`) passed. Delivered & verified:
- `docs/benchmark_methodology_audit.md`, `docs/automatic_scale_evaluation.md`,
  `docs/offline_studio_guide.md`, `docs/dataset_integration_guide.md`,
  `docs/real_world_validation_guide.md`, `docs/reconstruction_limitations.md`.
- `src/evaluation/realistic_synthetic.py` (72 rooms, 3 splits, anisotropic/
  skew/opening/leakage/duplicate/ghost/tape-noise errors, identical scene across
  Modes A/B/C) + upgraded `src/evaluation/metrics.py` (category-aware matching,
  mean/median/p90/max/failure-rate, `by_archetype`/`by_room_size`/
  `by_capture_quality`, `evaluation_kind` segregation).
- `src/calibration.py`: unvalidated prior provenance,
  `build_scale_evidence_report`, `compare_scale_fusion_methods` (4 methods),
  `evaluate_interval_coverage`, uncalibrated interval wording.
- `viewer/vendor/three/` (pinned `three@0.169.0`, 7 files, 907 kB + MIT
  license) + `viewer/index.html` local importmap + `scripts/verify_studio.py
  --offline` + CI updated to run `--offline` and `test_studio_editor.mjs`.
- `src/evaluation/real_dataset_adapters.py` (`ARKitScenesAdapter`,
  `Structured3DAdapter`), `src/evaluation/pipeline_eval.py`,
  `src/project_workspace.py`.
- Tests: `tests/test_realistic_synthetic.py`, `tests/test_studio_v2_export.py`,
  `tests/test_dataset_adapters.py`, `tests/test_project_workspace.py`.

Verified: `outputs/webgl_8yb05b35` offline Chromium (`errors: []`,
`blocked_external_requests: []`, screenshot inspected);
`outputs/test_suite_ex5e2izk` + `test_studio_v2_export.py` rerun (`283` Python
passed / `2` skipped, Node `17/17`, `6/6` strict GLB exports); `231/231`
original hashes matched; `tools.review_changes` `32` paths, `0` flagged.
Note: `tools/review_changes.py` updated to permit `.js` for vendored Three.js.
Next: push & verify CI; run private GT JSON when provided; authorize held-out
public dataset subset or metric-depth integration.

## 2026-12-25 - Generalization architecture & benchmark framework verified (Antigravity)

Baseline clean at `4c60a04` (`checkpoint/colab-validation-20261223`, `main`
untouched at `3515e5d`). Implemented & verified:
- `AGENTS.md`, `.gitignore`, `docs/generalization_architecture.md`,
  `docs/public_datasets_evaluation.md` (verified ScanNet/ScanNet++,
  ARKitScenes, Matterport3D, Replica, Hypersim, Structured3D licensing/access;
  no downloads).
- `src/reconstruction_modes.py`: strict Mode A / Mode B / Mode C contract,
  deterministic classifier, schema-valid `mode_info`, uniform scaling helpers.
- `src/calibration.py` + opt-in `scale_policy="statistical_fusion"` in
  `src/scene_reconstructor.py` (legacy default preserved): 11 statistical prior
  distributions, inverse-variance fusion, single-cue epistemic floor, CI90
  ranges, conflict/outlier flags, limitations.
- `src/evaluation/` (`metrics.py`, `synthetic_rooms.py`, `dataset_adapters.py`,
  `runner.py`): reusable multi-metric evaluator with strict `(mode, split)`
  segregation and exact polygon area computation for non-rectangular rooms.
- `viewer/diagnostics.mjs` + `viewer/index.html`: `detectReconstructionMode` and
  `summarizeScaleUncertainty` shown in `#roomSummary`.
- New tests: `tests/test_reconstruction_modes.py`,
  `tests/test_evaluation_framework.py`, plus expansions to
  `tests/test_calibration.py` and `tests/test_studio_editor.mjs`.

Verified: `outputs/test_suite_k4ujg_iu/receipt.json` (exit `0`) — Python `276
passed, 2 skipped`, Node `17 passed`, `6/6` strict GLB exports; `231/231`
original hashes matched; `tools.review_changes` `22` paths, `0` flagged.
Cached Mode A (`outputs/generalization_baseline_20261225/cached_mode_a_comparison.json`)
and 28-room synthetic Mode A/B/C (`synthetic_benchmark.json`) completed exit `0`.
Sandbox Chromium blocked `unpkg.com` (`ERR_NAME_NOT_RESOLVED`); inline module
checked with `node --check`, and GitHub CI runs live Chromium on push.
Next: monitor CI on push; evaluate private GT JSON locally via
`python -m src.evaluation.runner eval --gt <private.json>`; optionally authorize
held-out public dataset subset.

## 2026-12-25 - CI fix for Studio v2 envelopes (Antigravity)

CI `51738111439` (`fc99c19`) failed step 8 (sample Chromium Studio check).
Updated `src/pipeline_runner.py` to unwrap Studio v2 envelopes cleanly and
strip stale `gameplay`/`modes`/`floorplan_diagram`; updated
`scripts/verify_studio.py` for v2 status text and envelope shape; aligned
`viewer/editor.mjs` error string for invalid/empty imports. Verified locally:
`python -m tools.dev webgl sample` exit `0` (`outputs/webgl_8f7m5fj_`,
`complete: true`, `errors: []`), Node `16/16` (`128 ms`), pytest `54 passed,
1 skipped` (`2.73 s`).

## 2026-12-25 - Milestones E–K verified (Antigravity)

CI `51736796850` (`ebd0087`) passed. Completed `viewer/editor.mjs`,
`viewer/project.mjs` (v2 envelope + manual openings/calibration/semantics/
parent-child replay + overlap & cycle guards), `viewer/index.html` (live 3D wall
cutouts, multi-ref calibration UI, 2-pt measure, reclassify, duplicate merge,
hinge/swing flips, collision-aware walkthrough, backup snapshots, shortcuts,
compare-original toggle, zero-404 sibling diagnostics gating),
`tests/test_studio_editor.mjs`, `tools/test_suite.py`, and
`docs/studio_e2e_milestones_20261225.md`.
Caught & fixed 4 real defects during live E2E: `Window_Manual_01` regex, stale
`signed_angle_deg`, orphaned `realistic_textures` on duplicate merge, and 404
console noise on legacy `phase0`/`room_02`.
Verified: full suite `265 passed, 2 skipped`, Node `16 passed`, 6 strict exports
passed (`outputs/test_suite_xpqugu6b/receipt.json`, exit `0`); `231/231`
original hashes matched; Playwright E2E (`outputs/e2e_studio_20261225/e2e_report_v2.json`,
exit `0`, `console_errors: []`, `failed_requests: []`).
Next: backend GLB re-export of Studio v2 envelopes (`manual_created` cutouts &
semantic overrides), physical room measurements, Unity 6 Editor runtime tests.

## 2026-12-25 - Milestone D verified: 10-gate Python/JS parity & sibling diagnostics (Antigravity)

Aligned `src/validation/quality_gates.py` and `viewer/diagnostics.mjs` to 10
canonical gates; wired sibling `opening_diagnostics.json` /
`scene_quality_report.json` fetch in `viewer/index.html` with stale-diagnostic
reset on room switch/custom GLB. Added `tests/test_py_js_parity.py`. Verified
`11/11` pytest (`1.17 s`) and `10/10` Node (`143 ms`), exit `0`. CI `51733783946`
(`b405905`) passed. Next: Milestones E–K.

## 2026-12-25 - Batch 4 started from b405905 (Antigravity)

Verifying CI for `b405905`, then executing Milestones D–K sequentially with
continuous tests, docs, commits, and branch pushes. Legacy defaults preserved.

## 2026-12-25 - Milestone C (Phases 2–9, 16) verified (Antigravity)

CI `51731806689` (`fc6f7d6`) passed. Added `src/reflection_diagnostics.py`,
`tests/test_reflection_diagnostics.py`, modular `viewer/diagnostics.mjs`, live
Studio UI integration in `viewer/index.html` (Quality Gates, Door Sweep Slider,
Manual Opening Editor, Parent-Child Attach/Detach, Search Filter with post-render
persistence fix, Bottom Status Strip), expanded `tests/test_studio.mjs` (`10/10`),
and `docs/mirror_studio_20261225.md`.
Verified: full suite `263 passed, 2 skipped`, Node `10 passed`, 6 strict exports
passed, all exit `0` (`outputs/test_suite_56t8xvwe/receipt.json`); `231/231`
original hashes matched; Playwright E2E (`outputs/webgl_16yvadrm`) + interactive
panel audit (`outputs/studio_ui_audit_20261225/`) both `errors: []`.
Next: fetch optional `opening_diagnostics.json` inside Studio for live window
hints & boundary uncertainty, add multi-reference calibration rows, and apply
physical room measurements once supplied.

## 2026-12-25 - Batch 3 started from fc6f7d6 (Antigravity)

Verifying CI for `fc6f7d6`, then investigating bedroom cell `(1,1)` mirror
reflection evidence (Phase 2) and integrating quality gates, multi-reference
calibration, manual opening editor, parent-child prop links, and interactive
door-swing analysis into Walk2World Studio (`viewer/`), verified via Playwright
Chromium. Legacy defaults preserved.

## 2026-12-25 - Milestone B (Phases 5–7, 9, 11, 12) verified (Antigravity)

CI `51731271939` (`2dbf7fe`) passed. Added `src/object_relations.py`,
`src/validation/door_sweep.py`, `src/validation/quality_gates.py`,
`tests/test_object_relations.py`, `tests/test_generalization_suite.py`,
`tests/test_unity_package.py`, and `docs/relations_sweep_gates_20261225.md`.
Key findings: kitchen `Door_01` has `0` physical leaf collisions (`1.1 cm`
clearance, `buffer_warning_only`); `room_01` `Door_01` entrance clear (`1.67 m`);
`Door_02` blocked by `Desk_01` at `24°` (`20°` pre-merge); `Tv_01 -> Bed_01`
(`0.000 m` vertical gap); `Desk_01`/`Counter_01` `same_object_multi_label`
(`IoU=0.8767`, `shared_frames=[2,9,10]`). Full suite: `261 passed, 2 skipped`,
Node `9 passed`, 6 strict exports passed, all exit `0`
(`outputs/test_suite_2uczrsyq/receipt.json`).

## 2026-12-25 - Milestone A (Phases 2, 3, 4) verified (Antigravity)

CI `51730215870` (`e91731b`) passed. Completed controlled area/scale factorial
(`outputs/scale_area_audit_20261225/`), `src/calibration.py` + 5 unit tests, and
border-clipped multi-view door check in `src/scene_reconstructor.py` (opt-in
`entrance_policy="evidence_aware"`). Both `room_01_fresh_ea` (`17.140 m2`) and
`room_01_calib_ea` (`23.418 m2`) now recover both real doors; `room_02` kitchen
invariant. Full suite: `246 passed, 2 skipped`, Node `9 passed`, 6 strict exports
passed, all exit `0` (`outputs/test_suite_j83eknm5/receipt.json`). Next: commit
Milestone B (`src/object_relations.py`, `src/validation/door_sweep.py`,
synthetic robustness suite, automated quality gates & Unity static validation).

## 2026-12-25 - Batch 2 started from e91731b (Antigravity)

Starting Phase 0 CI verification (`51730215870`), then Phase 2 controlled
bedroom scale/area decomposition (`9.94` vs `14.51` vs `15.00` vs `17.14` vs
`23.42 m2`), Phase 3 multi-cue scale estimation, Phase 4 2-door vs 1-door trace,
Phase 5/6 semantic duplicates & support relationships, Phase 7 full-range door
swing collision analysis, Phase 8/10 Studio UX, and Phase 9/11/12 synthetic
robustness, quality gates, and Unity package checks. Legacy defaults preserved.

## 2026-12-25 - Milestone 3: Furniture duplicate cleanup, 45° door-swing, scale propagation & Studio verified (Antigravity)

- `src/scene_reconstructor.py`: drops unanimous flat door-duplicate props under
  opt-in `entrance_policy="evidence_aware"` (`room_01` `Wardrobe_02` removed,
  `room_02` untouched); `apply_target_room_dimensions` rejects invalid targets.
- `src/validation/playability.py`: adds `door_pose_at_fraction`, `partially_open`
  (`45°` / 50% slide) state, and `partial_leaf_intersections`.
- Tests: `tests/test_scale_propagation.py` (3) and `tests/test_walkability.py` (2).
- Receipts: focused 39 passed (2.34 s); full system `241 passed, 2 skipped`
  (43.15 s), Node `9 passed`, 6 strict exports passed, all exit 0
  (`outputs/test_suite_vcet4f4o/receipt.json`). `231/231` original hashes match.
- Studio WebGL (`outputs/webgl_lyyaalis`): `complete: true`, `errors: []`,
  visually inspected both 2-door bedroom & kitchen across modes.
- Previous CI: `497f2d5` (`51729499317`) and `7a96e25` (`51728688818`) success.
- See `docs/scale_playability_20261225.md`. Exact next task: integrate physical
  bedroom measurements when provided, decide on promoting `evidence_aware` after
  scale confirmation, resolve Desk_01/Counter_01 + laptop-on-bed semantics, and
  run Unity Editor tests when available.

## 2026-12-25 - Milestone 3: Furniture duplicate cleanup, 45° door-swing & scale propagation started (Antigravity)

Milestone 2 pushed as `497f2d5`. Scope: suppress phantom flat door-duplicate
props under opt-in `entrance_policy="evidence_aware"`, add `partially_open`
(`45°`) door checks in `src/validation/playability.py`, add scale propagation
regression tests, check 231 original hashes, and verify Studio if available.

## 2026-12-25 - Milestone 2: Both bedroom doors recovered (opt-in) & window hints verified (Antigravity)

Implemented multi-view opening-ray borderline cell promotion (`src/boundary_estimation.py`),
flat door-vs-storage dominance safeguard and read-only `curtained_window_hints`
(`src/opening_evidence.py`), and opt-in `entrance_policy="evidence_aware"`
(`src/scene_reconstructor.py`, default `"legacy"`).
- `room_01` calib variant + `evidence_aware`: **2 doors** (`Door_01` entrance +
  `Door_02` east), `23.4183 m2`, reachable `9.545 m2`, outside cams `[15]`, 0 critical.
- `room_01` default + `evidence_aware`: **1 door** (`Door_01` entrance), `17.1400 m2`.
- `room_02` kitchen: unchanged (`19.6225 m2`, 1 door / 1 window, 17 props, 0 outliers).
- `curtained_window_hints`: flags occluded `Wall_08` window (`frame_009:0/7`,
  `frame_010:1/5`, sliver `frame_010:15`) as `manual_review_only`.
Full tests: `236 passed, 2 skipped` (44.94 s), Node 9 passed, 6 strict exports
passed, all exit 0 (`outputs/test_suite_huaimsqd/receipt.json`).
See `docs/entrance_window_trace_20261225.md`. Next: Milestone 3 — scale
propagation checks, phantom `Wardrobe_02` deduplication, 45° door-swing checks.

## 2026-12-25 - Milestone 2: Entrance recovery safeguard & curtained-window hints started (Antigravity)

Milestone 1 pushed at `7a96e25`. Scope: multi-view opening-ray borderline cell
support, flat door-vs-storage dominance safeguard (`Wardrobe_02` root cause),
opt-in `entrance_policy="evidence_aware"`, and read-only curtained-window review
hints. Pending: focused & full regressions, cached comparisons, commit and push.

## 2026-12-25 - Milestone 1: Evidence-aware boundary estimation verified (Antigravity)

Completed controlled occupancy-threshold (33%–37%), grid resolution (0.10–0.40 m),
and origin-offset (0–11 cm) experiments plus camera-15 analysis on both cached
rooms (`outputs/occupancy_sensitivity_20261225/`). Added
`src/boundary_estimation.py`, opt-in `boundary_policy` in
`src/scene_reconstructor.py` (default `"legacy"`), 8 regression tests in
`tests/test_boundary_estimation.py`, and `docs/boundary_estimation_20261225.md`.
`room_01` calib variant moves outside cameras `[0,1,2,3,15] -> [15]`, path outside
`3.150 -> 1.651 m`, reachable `3.668 -> 7.199 m2`. `room_01` default moves entrance
distance `0.718 -> 0.137 m`. `room_02` kitchen is unchanged (`19.6225 m2`, 1/1,
0 outliers). Full system: 233 passed/2 skipped (66.08 s), Node 9 passed, 6 strict
saved-GLB exports passed, all exit 0 (`outputs/test_suite_0h67vs1l/receipt.json`).
Next: Milestone 2 — flat door-vs-storage duplicate safeguard (`Wardrobe_02`),
curtained-window review hint, scale propagation tests, and 45° door-swing check.

## 2026-12-25 - P0 occupancy sensitivity, boundary & opening investigation started (Antigravity)

Verified GitHub sync on `checkpoint/colab-validation-20261223` at `fb68e3c`
(remote clean, `main` unchanged at `3515e5d`). GitHub Actions run `51726077241`
completed with `success`. Scope: controlled occupancy-threshold sensitivity
(33%..37%), grid resolution/offset sensitivity, camera-15 analysis, general
evidence-aware boundary estimation, full entrance and window candidate tracing,
scale/furniture/playability/door-swing and Studio checks using recovered T4
predictions on CPU. Preserving all archived outputs and original artifacts.
Unity Editor absent from PATH and standard Program Files directories. Pending:
experiments, regressions, overlays, docs, logical commits and pushes.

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

For exact reproduction see GPU_VALIDATION_GUIDE.md and BENCHMARK_REPORT.md.
Local batch files include results/ROOM, recovery/ROOM/inference, the retained
comparison_d0649a47.json and Room_review.html. The linked Drive folder allowed
unauthenticated reads. No permissions were changed. Keep all batch data private.
Only review the captured outputs locally. Rebuilding a new worker is unnecessary
for review. The original server execution predates both follow-up fixes.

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

The original live attempt used batch d3738c1668eb4b43a143818b04cab66c.
The corrected attempt used 397c85ab4e9b4e17a71889399b0744a8. Find local
journals under outputs/colab/BATCH. Do not reuse temporary consent wrappers.
Use tools.run_colab_tests directly. Repack at the latest HEAD. The Drive
listing confirmed filenames only. Require successful mounting, folder
validation and hash verification before reporting any usable inputs.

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

Use python -m tools.dev report to locate the current worker. Compare its
worker.json base_commit to git rev-parse HEAD, then use --resume BATCH without
--execute to verify inputs. The all-room CLI batch and generated notebook are
alternatives. Do not run both. Transfer approval excludes standalone notebook
publication and new model downloads.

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

Follow GPU_VALIDATION_GUIDE.md. Repack after the final commit because worker.json records HEAD. Never reuse an older archive after a changed checkout.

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

### Start here

The shared contract is scene_manifest.json. Use Python 3.14 on this Windows
workstation and the existing .venv for CPU-only work. Use src.pipeline_runner
from the repository root. Avoid legacy in-place entry points on captures.
Git HEAD remains 3515e5d4151c7514ef24b9457bfc3250ddcfabab with inherited and
new uncommitted work. Include untracked files when transferring the development
tree. The packaged worker is a subset for inference.

| Local evidence under outputs/ | Contents |
| --- | --- |
| phase2__ixihfqg/20261222_235406_8326fd3c | Saved bedroom playable export |
| phase2__ixihfqg/20261222_235450_0868e05d | Saved kitchen playable export |
| verified_phase2_n79u2rt6/20261223_101714_ea5816e2 | Final bedroom reconstruction, opening overlay and clearance |
| verified_phase2_n79u2rt6/20261223_101732_1989d842 | Final kitchen reconstruction, opening overlay and clearance |
| phase2__ixihfqg/20261222_235526_12c05b30 | Earlier interrupted kitchen run, leave intact |
| recovery_v_yzljzb/20261222_235526_12c05b30 | Recovered copy with two successful resumes |
| capture_ci3qbd3f/report.json and validation_zymjdry0/report.json | Selection and strict GLB comparisons |
| worker_f14ifw1i/worker.zip | Verified local notebook, Python, schemas, requirements and library |
| notebook_before_z2g56nqg/Walk2World_Phase0.ipynb | Previous working notebook before extraction |
| unity_fixture_j134ljlo/runs/20261223_100236_8b1823d0 | Synthetic CPU sample for Unity |

### P0 verification

| Objective | Evidence and limits |
| --- | --- |
| Manifest validation | V1 schema and src/manifest_validation.py cover finite values, graph, geometry, paths, gameplay shape, capsule, spawn and collider targets. Tests include stale boxes and broken links. Engine physics remains separate. |
| Generated meshes | src/asset_lifecycle.py validates self-contained GLB, dimensions, face and material limits. Missing or stale crop and mesh hashes force fallback. Four unassigned kitchen assets remain quarantined from reuse by name. No live TripoSR run. |
| Provenance | Explicit library locks and source/crop evidence retained. Offline checks covered 28 catalog meshes and 134 image paths including library maps. Legacy source history and visual identity remain partial. |
| Stable identity | Unique, exact category and geometric signature matches retain prop assignments. Renumbering and overlap tests cover conservative reuse. Changed geometry, ambiguous objects and opening ordinals across independent fits require review. |
| Checkpoints | CPU geometry, textures, export and quality replayed for both rooms. Earlier interrupted export recovered on a copy. Model stages have simulated failure and reuse coverage. Real Drive interruption remains untested. |
| Cache invalidation | SHA-256 covers nested modules, schema, selected inputs, referenced textures, library and edit files. Changes can require a full new job. Frame ordering, video and revision conflicts fail for worker records. Historic caches lack these guarantees. |
| Exact alignment | Rebuilt scenes record full rotation, floor offset, scale and convention. Texture extraction reuses the transform and pre-adjustment geometry. Legacy saved scenes without it cannot supply exact transforms. |
| Reproduction metadata | run_manifest.json retains settings, input and artifact hashes, environment and timings. New worker records prompts, revisions, CUDA and job identity. No validated GPU dependency lock yet. |
| Environments | Separate CPU lock, developer and inference requirements. Isolated pip check passed. Local torch is CPU-only. The Colab setup constrains torch. |
| Warnings | Read run_manifest.json, opening_candidates.json, scene_quality_report.json, playability_report.json and collision_diagnostics.json together. A completed run can still carry review findings. |
| Regression | See BENCHMARK_REPORT.md. Windows symlink privileges and optional torch account for skips. Node does not exercise rendering. |

### Next work

Measure the bedroom wall ends, jamb offsets and door swings. Compare a fixed
16-view authorized GPU job to the cached reconstruction, including detections
for frame_015, the fitted north edge, camera centers and east-door route.
Use [the GPU guide](GPU_VALIDATION_GUIDE.md). Run the same kitchen control.
Review [all candidates](RECONSTRUCTION_QUALITY_REPORT.md) and
[collision trials](PLAYABILITY_REPORT.md) before changing room constraints.
Run [Studio](STUDIO_TESTING_GUIDE.md) and [Unity](UNITY_TESTING_GUIDE.md) on
supported desktops. Preserve logs and new results beside the existing history.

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

Initial diagnostic evidence in outputs/opening_lyoud3z7. Cached DINO data
is post-filter only. No threshold changes or automatic new cutouts.
Overlay legend uses green accepted, yellow uncertain and red rejected.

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

This fix touched src/asset_lifecycle.py, src/room_builder.py, src/triposr_runner.py,
schemas/scene_manifest.schema.json, viewer/project.mjs, docs/runs.md,
tests/test_asset_lifecycle.py, tests/test_manifest_validation.py and
tests/test_studio.mjs. Missing or changed crop evidence never triggers a new
model download. Run python -m pytest -q -rs -p no:cacheprovider, repeat with
.venv/Scripts/python.exe, node --test tests/test_studio.mjs and
python -m scripts.verify_manifest_exports --strict-resources.
The final validation report lives under outputs/validation_jtze30g5.

For the next comparison, use python -m src.pipeline_runner outputs/phase0
--reconstruct in a fresh run. The saved bedroom has three openings.
Reconstruction had two even after applying the previous target width and length.
Inspect src/scene_reconstructor.py and the evidence for each opening, avoiding
room-specific overrides. Existing run journals fingerprint source files, so use
new runs after source changes. Keep the four orphan kitchen GLBs untouched.
Follow docs/studio.md and unity/README.md when interactive runtimes are available.
All work remains local, including untracked modules and documentation. No push.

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

Changed viewer/index.html, viewer/project.mjs, src/pipeline_runner.py,
src/room_builder.py, schemas/scene_manifest.schema.json, tests/test_studio.mjs,
tests/test_run_journal.py, tests/test_manifest_validation.py, README.md and
docs/{studio,manifest_validation}.md. Three.js TransformControls uses the same
0.169 CDN. Loads use a request counter, dispose stale trees and parse local
buffers directly. Custom preview and temporary stretch stay separate. Studio
hiding affects editing only. Structural plan edits, walkthrough, calibrated
confidence and source-frame review remain open. Test steps in docs/studio.md.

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

Added unity/package.json, editor/runtime asmdefs, Walk2WorldImporter.cs,
SceneManifestLoader.cs, PlayerController.cs and DoorInteractable.cs. Follow the
manual test sequence in unity/README.md, particularly reflected X, doors and spawn.
The existing 90-pass CPU result precedes the C# addition.

## 2026-12-22 — Playable export verified and Unity integration started

The new --playable option in src/pipeline_runner.py uses src/playable.py,
room_builder, manifest_validation and the V1 schema to derive a ceiling, independent
windows, archways, door settings, estimated supports, colliders and player spawn.
Legacy previews keep their topology. Four focused tests passed. Full CPU suite
passed 90 with one symlink skip. All six playable GLBs have matching collider nodes.
Original hashes matched for 231 files. The bedroom has disconnected clearance
regions. Test navigation in engine. Next prepare the Unity package, validate its
contract and document engine testing separately. No local Unity or C# compiler found.

Run python -m src.pipeline_runner outputs/phase0 --playable. See outputs/playable/
20261222_211328_9d322fed and 20261222_211334_35bd7ac1. The first bedroom attempt
refused spawn because it reserved a full circle per door. The corrected sweep
uses the actual angle plus hardware clearance and retains radius 0.28 m.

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

Modified src/{asset_library,phase2_pipeline,preflight_check,room_builder,
scene_reconstructor,texture_extractor,triposr_runner,manifest_validation}.py,
schemas/scene_manifest.schema.json, notebook, README, requirements-local, test_phase2.
Added requirements-dev.txt, requirements-inference.txt, requirements-cpu.lock.txt,
tests/test_asset_lifecycle.py and tests/test_run_journal.py. Shapely minimum is 2.1.
Use python -m pytest -q -rs -p no:cacheprovider. Inputs and verification journals
are under outputs/continuation_audit. Old runs precede later source changes and
will reject resume after the implementation changes. See BENCHMARK_REPORT.md.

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


## Current handover — 2026-12-22, A1 batch complete

Resume here; the earlier checkpoints below preserve session history. Branch remains
`main`, starting/current HEAD `3515e5d`. Changes are uncommitted; nothing pushed.
Inherited modifications in `scene_reconstructor.py` and `texture_extractor.py` were
left intact. Original videos, source manifests and saved GLBs were preserved.

### What changed and why

- `src/manifest_validation.py`: non-mutating structured `errors`, `warnings`, and
  `quality_concerns`; CLI JSON report; ValueError/None-compatible validator.
- `schemas/scene_manifest.schema.json`: Draft 2020-12 V1 contract with typed fields,
  required version, positive dimensions, colors/material ranges, references and
  extensible metadata. Finite-value checks are explicit because JSON parsers can
  admit NaN/infinity and JSON Schema alone does not guarantee finite geometry.
- `src/room_builder.py`: delegates validation and supplies asset roots before scene
  building. `src/phase2_pipeline.py`: validates input and enriched manifest before
  saving. Original exported geometry remains unchanged.
- `tests/test_manifest_validation.py`: 51 regression cases for audit gaps, malformed
  fields, unique IDs, 2D opening overlap, nonfatal edited placements, relationships,
  unsafe/missing references and preservation of an existing export on invalid input.
- `requirements-local.txt` and the Colab install cell: added `jsonschema==4.26.0`,
  already installed locally. No package installation/model download/environment swap.
- `scripts/verify_manifest_exports.py`: creates a fresh output folder, compares six
  GLBs, checks finite meshes/transforms and source checksums. No inference or source
  mutation. `docs/manifest_validation.md` and README explain usage and limitations.
- Continuity: AGENTS.md, PROJECT_STATE.md, ENGINEERING_HANDOVER.md,
  DEVELOPMENT_ROADMAP.md, CHANGELOG.md, BENCHMARK_REPORT.md and
  `docs/initial_engineering_audit.md` retain decisions, evidence and pending work.

The schema is separate from geometry/export to allow future editor/importer reuse.
Unusual object placements, internal walls and overhangs are review findings, not
universal errors. Missing optional files retain existing fallback behavior; escaping
paths always fail. Exact alignment and inherited reconstruction heuristics were not
changed in this batch. Stable IDs are checked within a manifest, not across reruns.

### Verification and reproduction

```powershell
python -m pytest tests/test_manifest_validation.py tests/test_room_builder.py -q -p no:cacheprovider
python -m pytest -q -p no:cacheprovider
python -m src.manifest_validation outputs/phase0/scene_manifest.json
python -m src.manifest_validation outputs/room_02/scene_manifest.json
python -m scripts.verify_manifest_exports
git diff --check
```

- Baseline: 25 passed in 48.55s. Focused: **53 passed, 1 skipped in 7.12s**.
- Full suite: **75 passed, 1 skipped, 3 warnings in 57.03s**. The skip is real
  symlink creation lacking Windows privileges. Three warnings enumerate optional
  files whose existence cannot be checked by floor-plan calls without an asset root.
- Both saved manifests: valid, zero errors/warnings/quality findings.
- Six exports: identical byte size, triangle/image counts and semantic node names;
  finite vertices/transforms; eight source manifests/GLBs unchanged by SHA-256.
  Report: `outputs/validation_8vu6kpjt/report.json` (ignored generated output).
- Initial sandbox tests and export verification encountered Windows permissions;
  approved retries passed. Failed export attempt left a new, unused
  `outputs/validation_tpuxy7tx` directory; it was not deleted. No golden files touched.
- The sandbox also could not reopen the generated report; an approved read confirmed
  `source_files_unchanged=True` and six results. Use the normal user permission context
  to inspect that generated folder; no permissions were changed by this batch.
- New Python files and every notebook code cell compile; notebook JSON valid.
  `git diff --check` passed. Colab cells were not executed.
- Local runtime check: torch **2.12.0+cpu**, `torch.version.cuda=None`,
  `torch.cuda.is_available()=False`, despite the installed NVIDIA GPU. No AI inference.

### Exact next recommended task and cautions

Start A2 in an isolated output directory: trace generation -> manifest save ->
reconstruction -> export for the four orphan kitchen files. Add a CPU regression
that preserves validated hero references/provenance for genuinely matched stable
entities and rejects stale/corrupt mismatches. Do not attach old meshes solely by
filename, force TripoSR for every object, or undo the inherited eligible-category rule.

After A2, implement run metadata/cache invalidation and persisted exact alignment
with coordinate tests, then finish CPU/GPU/dev environment separation. The saved
bedroom has target width/length metadata, but full historical parameters/model
revisions are unknown; don't replace it with a default reconstruction as "better".

Remaining: file-content/mesh integrity, default library-match validation, run history,
atomic artifact writes, ceiling/collisions/relationships at runtime, persistent editor,
and Unity integration. JSON validation is not a resource-isolation sandbox. GPU,
real TripoSR (including actual marching cubes), Colab, browser and Unity validation
remain pending; the original AI test is mocked. No physical accuracy claims or
fresh commercial-license verification. Full dependency locking/clean install pending.

---

## 2026-12-22 — Baseline and start of A1 (Codex)

Status: baseline recorded; A1 code implemented, verification in progress. Interruption checkpoint.

- Branch `main`; starting HEAD `3515e5d` (Phase 1 polish). No commit/push by Codex.
- Inherited uncommitted work: `src/scene_reconstructor.py` (perimeter bounds, sink
  cleanup, cupboard/opening clearance) and `src/texture_extractor.py` (hero categories
  restricted to bed/sofa/chair/lamp). Preserve it; Codex did not author these changes.
- The supplied private ChatGPT URL was inaccessible. The master attachment supplied
  development scope; this file and the roadmap retain actionable context.
- Eight Python modules, 25 tests, Colab notebook, Three.js HTML viewer, 28 prop
  assets, five material packs, two videos and two cached rooms. No Unity package.
- Direct probes confirmed acceptance of NaN opening width, negative wall thickness,
  NaN yaw, far-outside furniture, unsupported version and negative scale. Placement
  must be a review concern rather than universally fatal.
- Four kitchen TripoSR files lack manifest references. Reconstruction creates a
  fresh manifest; no run history proves when references were lost. Do not reconnect
  by filename alone. No real generation performed in this session.
- Texture extraction accepts `reconstruction_meta.alignment`, but reconstruction
  never writes it; fallback alignment uses differently filtered points.
- Viewer source has transient edits, no load sequencing, unreleased custom URLs,
  and uncapped pixel ratio. Browser interaction testing is pending.

### Environment and tests

Windows / PowerShell; Python 3.14.4; trimesh 5.2.5; Shapely 2.2.0; NumPy 2.4.4;
SciPy 1.17.1; OpenCV 4.13.0.92; Pillow 12.3.0; requests 2.34.0; pytest 9.1.1;
jsonschema 4.26.0; torch distribution 2.12.0. scikit-image is absent.
GPU inventory: RTX 5050 Laptop, 8,151 MiB, driver 610.91. No GPU inference.
Unity not found at standard Hub Editor path; engine execution pending.

```powershell
python -m pytest -q -p no:cacheprovider
```

- First sandbox run: 17 passed, 8 temp-directory fixture permission errors.
- Approved outside-sandbox retry: **25 passed in 48.55s**.
- TripoSR test uses a mock model and substitutes marching cubes when scikit-image
  is absent. This does not verify real TripoSR or GPU execution.
- `.pytest_cache` is sandbox-inaccessible; disable its plugin. No cache deletion.

### Exact next task

Implement A1 with JSON Schema and a separate validation module while preserving
`src.room_builder.validate_manifest` and existing V1 manifests. Separate fatal,
recoverable and quality findings; add regressions and isolated saved-room export
checks. Update all four continuity files and benchmarks. Avoid changing inherited
reconstruction/texture heuristics, golden outputs or system environments.

### A1 implementation checkpoint

Added `schemas/scene_manifest.schema.json`, `src/manifest_validation.py` and
`tests/test_manifest_validation.py`; `room_builder.py` imports the compatibility
validator and passes asset roots before building. Added jsonschema 4.26.0 to local
requirements (already installed here). No installed environment changed.
Schema/finite/geometry/reference checks are non-mutating. Optional missing files
warn; overlaps/invalid dimensions/types/IDs/unsafe paths fail; placement/enclosure
are quality concerns. Focused tests are running. Next: address failures, wire the
Colab dependency, run full tests and isolated saved-room exports, record results.

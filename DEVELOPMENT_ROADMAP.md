# Development roadmap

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


## 2027-01-02 - Engine V3.0 Alpha 3 Complete (14/14 CPU Conditions PASS — Ready for First Real T4 Run) (Antigravity)

Resolved all Alpha 2 review findings: honest alignment status flags, genuine zero-fixture `window_house_bridge.py` (`9` windows → `8` edges → `4` rooms → connected GLB/nav, `max_t_err=0.044 m`), executable `tools/multi_window_gpu_worker.py` wiring real `src/gpu_inference.py` callbacks with hard auth/no-mock guards, conservative `52/60/64/68` rehearsals, and room-owned scored interior camera framing. **Next**: proceed directly to first user-authorized free-tier T4 validation on `friend_full_house_01.mp4` (`conservative`, `W=12, O=4`).

## 2027-01-02 - Engine V3.0 Alpha 2 Complete (Ready for Single-Session T4 Authorization Request) (Antigravity)

Completed real cached inference integration, multi-window orchestrator with DINO/SAM dedup & hard GPU auth gate, corrected window math (`W+(N-1)*(W-O)`), conservative/balanced/high-detail T4 VRAM profiles, dual-sided video-derived `house.glb` textures, 90 s CPU rehearsal, 16-failure recovery suite, planar-vs-collinear observability, and `Desk_02` forensics. **`friend_full_house_01.mp4` strictly locked.** **Next**: user review of Alpha 2 packages and explicit single-session free T4 authorization decision (`conservative`, `W=12, O=4`).

## 2027-01-02 - Engine V3.0 Alpha CPU Architecture Verified (Experimental Alpha Freeze Candidate) (Antigravity)

Delivered opt-in experimental V3.0 Alpha CPU architecture (`walk2world_house_v3_alpha`, `3.0.0-alpha.1`) with `40/40` synthetic multi-room scenarios, connected `house.glb` export, multi-room navigation, incremental window caching, telemetry fix, offline Studio House Mode, 12 engineering docs, and future real-run safety runbook. **`friend_full_house_01.mp4` strictly locked.** **Next**: review V3.0 Alpha packages and decide on explicit authorization for one free-tier T4 run on `friend_full_house_01.mp4` (plus future real multi-window GPU runner & dual-sided texture baking).

## 2027-01-02 - Engine V2.8.2 Verified (Experimental Freeze Candidate) & V3.0 Synthetic Foundation (Antigravity)

Completed V2.8.2 across all 4 authorized cached rooms (`0` GPU runs, `0` deletions, `friend_full_house_01.mp4` strictly locked): resolved doorway ordering (`BUG-V282-01/02`), eliminated final `friend_bedroom_02` overlap (`0.00000 m³`), disproved V2.8.1 perf regression via 20-trial alternating profiling (`+1.1%`), validated curtain threshold across 21 pairs in 4 rooms, hardened NTFS junction/PID temp lifecycle, and passed 10/10 synthetic V3.0 multi-room tests. **Next**: user review of V2.8.2 packages and explicit authorization decision for real Engine V3.0 development on `friend_full_house_01.mp4`.

## 2027-01-02 - Engine V2.8.1 Verified (Opt-In Experimental RC) (Antigravity)

Completed V2.8.1 across all 4 authorized cached rooms (`0` GPU runs, `0` deletions, `friend_full_house_01.mp4` strictly locked): concave polygon wall-face clamp (`Desk_01` protrusion gone; `room_01` `mIoU 0.5385 → 0.5402`), curtain/blinds vs. low-conf storage rejection (`friend_bedroom_02` overlap vol **`−83.8%` vs V2.6.5**), post-thinning `monitor` subtype (`Tv_01`), relationship-independent collision severity & room containment/doorway swing audits, and safe temp lifecycle tooling. **Next**: user review of V2.8.1 packages; optional follow-ups (`room_01` `Appliance_01` corner clip, `friend_bedroom_01` cabinet overlaps, shrine multi-component assembly, bed length truncation) or explicit authorization for Engine V3.0 multi-room work on `friend_full_house_01.mp4`.

## 2027-01-02 - Engine V2.8.0 Verified (Opt-In Experimental RC) (Antigravity)

Completed V2.8.0–V2.8.4 across all 4 authorized cached rooms (`0` new GPU runs, `0` deletions, `friend_full_house_01.mp4` strictly locked): fixed derivative texture cache parity (`0/0/0/0` diffs), AC/curtain elevation outlier split, non-circular bedroom/kitchen context & AC-duplicate rejection, contained cross-category duplicate merge, hinged wardrobe & framed-art opening demotion, and camera-frustum floor visibility accounting. **Next**: user review of V2.8 packages; minor `monitor`/shrine/corridor/curtain polish or user-authorized Engine V3.0 multi-room development on `friend_full_house_01.mp4`.

## 2027-01-02 - V2.7 Official Blind External Validation Complete (`friend_bedroom_02`) (Antigravity)

Completed single-pass blind validation on unseen `friend_bedroom_02.mp4` (`a9b254b5a58e4d77802a33ba665d621a`, frozen `v2_6_5_rc1` @ `ae432ef`, runtime released, `friend_full_house_01.mp4` strictly locked). Clearly separated what generalized (L-shaped geometry, clean poses, shrine suppression, authoritative Studio selector, zero false `adjacent_room` bleed) from what failed (semantic false-positive rejection, cross-category flat-top dedup, hinged-wardrobe door demotion, wall-art vs window, `texture_source` cache-hit parity). **Next**: Engine V2.8 generalizable fixes validated across all 4 cached rooms (zero new GPU runs required) before unlocking `friend_full_house_01.mp4` for V3.0 multi-room work.

## 2027-01-01 - V2.7 Final Authorization Readiness: READY_FOR_AUTHORIZATION (Antigravity)

Resolved the freeze hash discrepancy (`7e09bd56...` reproduced bit-for-bit over `150` tracked files at `ae432ef`; immutable Git-blob hash `15ba362e...`; `0` content/binary diffs), added strict `tools/preflight_gate.py` decision logic (`6/6` tests), and documented the exact single-pass V2.7 execution procedure. Stopped before GPU/Colab/locked recordings awaiting explicit authorization.

## 2027-01-01 - V2.7 Final Preflight Complete — GO for Blind Validation Request (Antigravity)

All post-cleanup integrity checks passed (`7,758/7,758` quarantine, `246/246` canonical GLBs, `3/3` replay parity, `376/2` Python + `23/23` Node + `6/6` GLBs, baselines protected). **Next**: stop until explicit user authorization unlocks `friend_bedroom_02.mp4` for one blind T4 validation pass.

## 2027-01-01 - Project Cleanup Stage B Complete (Antigravity)

Reversibly quarantined `3,056.79 MB` (`7,758` files) of ephemeral WebGL, repeated perf/soak runs, and exact-dup validation GLBs while preserving all caches, inference outputs, baseline evidence, and frozen V2.6.5 RC1 (`ae432ef`). Next: optional future cold archival (`21` dirs / `2,380.61 MB`) or user-authorized single blind T4 validation pass on reserved `friend_bedroom_02.mp4` (`docs/external_validation_runbook.md`).

## 2027-01-01 - Engine V2.6.5 RC1 Frozen & Blind Validation Ready (Antigravity)

Completed final release verification (findings A–G resolved at `ae432ef`, CI `53173054496` green, 3×3 isolated cold/warm perf, 24-run soak `Δ = −2.04 MB` / handles `404→404`, complete obs export, `3/3` determinism, `372/2` Python + `23/23` Node + `6/6` GLBs, `0` HTTP 400+ errors, `freeze_manifest.json`, `external_validation_runbook.md`). **Next**: stop here until explicit user authorization unlocks `friend_bedroom_02.mp4` for one blind T4 validation pass (V2.7); `friend_full_house_01.mp4` stays reserved for V3.0.

## 2027-01-01 - Engine V2.6.5 + Studio verified & blind validation ready (Antigravity)

Completed opt-in Engine V2.6.5: camera/distortion forensics (no calibration bug found), canonical boundary deduplication + abstention (`room_01` abstains at `margin=0.1039`), raycasted frustum-occluded floor visibility (`78.1–91.4%` free direct), `counter_stone` roughness glare fix (`disable_roughness_map=True`), Studio `loadRoomPreset` URL check + top-5 camera candidates (`22/22` unique fresh PNGs), 12-run mixed-room memory loop (`peak=1247.56 MB`), `367/2` Python + `22/22` Node + `6/6` GLBs, and `docs/blind_validation_protocol.md`. **Next**: verify CI, freeze V2.6.5, and (only after explicit user authorization) execute one blind validation pass on reserved `friend_bedroom_02.mp4` before Engine V3.0 multi-room work on `friend_full_house_01.mp4`.

## 2026-12-26 - Engine V2.6.4 + Studio verified (Antigravity)

Resolved all 9 independent V2.6.3 findings (A–I): exact polygon floor coverage (`src/floor_coverage.py`), non-circular boundary hypotheses (`src/boundary_hypotheses.py`), stage-pure mirror/collision geometry (`raw = 0.51781 m³ → phys = 0.27485 m³`), zero-leak memory proof (`151.2 → 156.6 MB`), alternating warm perf proof (`V2.6.4 9.37 s < V2.6.2 9.69 s`), strict release receipt validator (`src/evaluation/release_validator.py`), and local-only private Mode A/B/C eval. Fresh suite: `360/2` Python, `22/22` Node, `6/6` GLBs. Next: verify CI, review V2.6.4 ZIP, then decide on `counter_stone` roughness texture fix vs reserved `friend_bedroom_02.mp4` validation.

## 2026-12-26 - Engine V2.6.3 + Studio verified (Antigravity)

Delivered opt-in Engine V2.6.3 focusing ~80% on fundamental engine correctness and realism: non-destructive furniture assemblies (`src/furniture_assemblies.py`), hierarchical physical collision engine (`src/physical_relationships.py`), evidence-gated kitchen wall attachment (`0.678 → 0.400 m`, `room_02` IoU `0.4580 → 0.4749`), floor coverage heatmap, front-mounted thin reflective mirror (`0.24308 → 0.00000 m³` interpenetration), parametric multi-part furniture (`src/parametric_furniture.py`), and 20-ray 3D frustum camera composition (`friend_bedroom_01` sightline `1.2 → 2.52 m`). Next: verify CI, independent review of V2.6.3 archive, V2.6.4 polish (`counter_stone` roughness `0.30 → 0.50`, batch RSS cleanup), or authorized reserved validation on `friend_bedroom_02.mp4`.

## 2026-12-26 - Engine V2.6.2 + Studio verified (Antigravity)

Resolved all independent V2.6.1 review defects: fixed-denominator evaluator (`src/evaluation/fixed_reprojection.py`), identity-verified paired screenshot harness (`getSceneIdentity()` / `loadExplicitPreset()`), evidence-gated cabinet merge fixing `Cabinet_02 → Cabinet_04` regression, sliding-wardrobe door demotion, default-hidden `adjacent_room` meshes in single-room view, thin framed reflective mirror, cosine-blended seamless bedcover tiling, and derivative texture cache (`−33%` to `−35.5%` warm-run speedup across all 3 rooms, hitting `12.7–19.3 s`!). Next: verify CI, independent review of V2.6.2 archive, then authorized blind holdout validation on `friend_bedroom_02.mp4`.

## 2026-12-26 - Deep engineering cleanup, logic audit & cache safety (Antigravity)

Completed full repo inventory (`19,128` files / `5,239.4 MB`, `0` SHA-256 code dupes), fixed Studio `rebuildScene()` crash, multi-instance observation indexing bug, and 3 silent `except Exception: pass` blocks, consolidated 4 duplicate IoU helpers into `src/geometry_tolerances.py::box_iou_xyxy`, added strictly non-destructive `tools/cache_audit.py` (`3/3` inference caches healthy, `0` deleted), verified math/geometry (`det(R)=1`, `2.22e-16`), and profiled `reconstruct_scene` (`5.8–6.6 s`) vs texture/GLB (`~75–85 s`). Next: CI verification, optional PBR texture caching / V2.7 polish, then user-authorized reserved holdout validation on `friend_bedroom_02.mp4`.

## 2026-12-26 - Engine V2.6.1 + Studio verified (Antigravity)

Delivered opt-in Engine V2.6.1 (`room_ownership.py`, `opening_classification.py`, `apply_semantic_validation_v261`, `classify_scene_overlaps_v261`, mirror PBR, bedcover upscale cap, and Studio inspection/diagnostics/restore UI). Uniform 4-way benchmark across all 3 authorized rooms confirms zero regressions on `room_01`/`room_02` and major cleanups on `friend_bedroom_01` (`7 → 0` problematic overlaps, `7 → 3` legacy eval, `Appliance_02` & `Stove_01` rejected with restore evidence, `Tv_01` `tv → mirror`, `Sink_01`/`Counter_01` preserved `adjacent_room`, `Door_01` flagged sliding wardrobe `0.90`). Verified `342/2` Python, `21/21` Node, `6/6` GLBs, offline Chromium, `21` Playwright shots (`0` errors). Next: CI verification, optional V2.7 polish (`Door_01` wardrobe demotion/walkthrough, seamless bedcover tiling, `room_02` wall-snap audit), then user-approved reserved holdout validation on `friend_bedroom_02.mp4`.

## 2026-12-26 - External T4 validation complete for development room 1 (Antigravity)

Completed first unseen-house real T4 validation (`fe291902417341979592afdba0507ae4`): proved `8/8` mirror depth stability, `10 → 4` wall boundary separation, zero-blue maroon/beige fabric generalization, automatic `tv → laptop` refinement, and `+5.68 pp` IoU (`17 → 0` multi-assigned) from 1-to-1 matching. Identified 3 high-leverage generalizable V2.6 fixes (thin door-leaf vs wardrobe, high-elevation kitchen-only guard, curtain/mirror prop overlap suppression) before freezing V2.6 for reserved bedroom 2 validation and V3.0 full-house multi-room reconstruction.

## 2026-12-25 - Engine V2.6, external prep & V3.0 foundation (Antigravity)

Completed CPU-side Engine V2.6 (`one_to_one` reprojection fixing `11` multi-entity steals, coordinate round-trip audit, informative walkthrough viewpoint scoring), external dataset registry with locked reserved holdout (`friend_bedroom_02`), dataset-driven Colab dry-run prep (`Walk2World_External_Test_01/friend_bedroom_01.mp4`), and experimental Engine V3.0 multi-room foundation (`Sim(3)` window alignment, cuts/drift, revisits, shared doorways, house bundle). Next: authorize one free T4 Colab baseline run for `friend_bedroom_01.mp4`, refine V2.6 on development data, freeze V2.6, run reserved `friend_bedroom_02.mp4` validation, then experimental V3.0 on `friend_full_house_01.mp4`.

## 2026-12-25 - Engine V2.5 verified (Antigravity)

Implemented bimodal structural decomposition (`Counter_04` → counter + air gap + shelf, `0` problematic overlaps in both rooms), occlusion-aware furniture completion with per-axis edge clamping (`Bed_01` recovered horizontal bounds), colour-independent texture-first `k=2` fabric clustering (removed blue hue bias), CI `existsSync` fix for `ac60256`, and verified dual review packages. Next: kitchen walkthrough initial framing toward counters, remaining `Appliance_02` / `Appliance_01` edge polish, authorized metric depth / public dataset evaluation, real continuous multi-room video, Unity 6 Editor testing.

## 2026-12-25 - Engine V2.4 verified (Antigravity)

Fixed concave L-shaped walkthrough spawn (`selectWalkthroughSpawn`), recovered
source-derived blue floral `Bed_01` texture, stopped `Microwave_01` floating
onto tall `Counter_04` (`unmatched_entities=[]` in both rooms), added honest
physical-support sub-classification, 70/30 held-out PnP validation, separated
unique-vs-total reprojection diffs, and built verified dual review packages.

## 2026-12-25 - Engine V2.3 verified (Antigravity)

Repaired divergent VGGT camera poses via PnP RANSAC (`room_01` `14/16` frames,
reprojection matches `5→34`, IoU `0.375→0.607`; `room_02` matches `44→71`, IoU
`0.397→0.466`), eliminated remaining bedroom problematic overlaps (`3→0`,
mirrored `Wardrobe_01 × Refrigerator_01` merged losslessly), added context-aware
semantics (`Tv_01` `tv→laptop`), guarded kitchen counter continuity with
reversible provenance, added Studio migration preview/recovery, and fixed
dimension-only `None` height handling. Next: CI verification, authorized metric
depth / public dataset evaluation, real continuous multi-room video, Unity 6
Editor testing.

## 2026-12-25 - Engine V2.2 verified (Antigravity)

Eliminated overlapping kitchen upper cupboards, unified fragmented window-wall
granite slab (`0` problematic kitchen overlaps), fixed granite PBR roughness
fireflies, added multi-view reprojection & entrance orientation audits, added
live Studio Reconstruction Version selector, fixed template dropdown confusion,
and added incompatible-save backup recovery. Verified `310/2` Python, `17/17`
Node, `6/6` strict GLB, live WebGL screenshots, `231/231` hashes. Next: CI check,
bedroom mirror-adjacent corner review, authorized metric depth or public
dataset evaluation, continuous multi-room video, Unity 6 Editor testing.

## 2026-12-25 - Engine V2.1 verified (Antigravity)

Eliminated Engine V2 entrance regression via opt-in multi-hypothesis doorway
portal anchoring (`v2_1_portal_anchored`), added `visibility_aware` furniture
bounds, sloped-ceiling consensus, window occlusion diagnostics, room dimension
definition audit, 24-scenario production-path suite (3 splits), 36-combo
factorial ablation, capture/profile integration, multi-room shared-wall dedup,
and reproducible Mode A workflow CLI (`tools/run_new_video.py`). Verified
`304/2` Python, `17/17` Node, `6/6` strict GLB, offline Chromium, `231/231`
original hashes. Next: CI verification, authorized metric depth or public
dataset evaluation, continuous multi-room video, Unity 6 Editor testing.

## 2026-12-25 - Engine V2 verified (Antigravity)

Completed root-cause forensics, production-path synthetic point-cloud benchmark,
opt-in `ceiling_policy="plane_filtered"` (`~44%` lower ceiling error on real
pipeline), opt-in `boundary_policy="v2_doorway_aware"`, controlled 6-variant
ablation across 3 suites, and clean `294/2` single-run suite. Next: decouple
doorway portal anchoring from floor expansion; request user approval for any
new metric depth weights or public dataset subset before downloading.

## 2026-12-25 - Continuation from e7efd3c verified (Antigravity)

Completed failure taxonomy & Mode B/C paired analysis, local-only private eval
workflow (gitignored), CPU capture assistant & adaptive keyframe selection v2,
metric depth provider interface & license audit, leave-one-out multi-ref
calibration, multi-room building foundation, and processing quality profiles.
Clean single-run receipt: `291 passed, 2 skipped` Python, `17/17` Node, `6/6`
strict GLB exports, `231/231` original hashes (`outputs/test_suite_knqbpgxi`).
Next: verify CI, reduce boundary elongation & ceiling-crop bias generally, run
authorized metric-depth / public dataset evaluations, Unity 6 runtime tests.

## 2026-12-25 - Continuation from 430b29e verified (Antigravity)

Completed benchmark audit, 72-room independent-error realistic synthetic suite,
4-method scale fusion & uncalibrated uncertainty audit, fully offline Studio
with vendored `three@0.169.0` (verified in blocked-network Chromium), Studio v2
real GLB wall-cutout export test, functional ARKitScenes/Structured3D adapters,
evaluation-kind provenance, multi-project workspace isolation, and 6 new
guides/reports. Next: verify CI on push, evaluate private measurements when
supplied, authorize metric-depth or held-out public dataset evaluation, and
run Unity 6 Editor runtime tests when installed.

## 2026-12-25 - Generalization architecture, 3 modes, statistical scale & benchmark framework verified (Antigravity)

Codified unseen-environment generalization across `AGENTS.md`, `.gitignore`,
`docs/generalization_architecture.md`, and `docs/public_datasets_evaluation.md`.
Shipped `src/reconstruction_modes.py` (Mode A/B/C), statistical prior fusion
with CI90 uncertainty in `src/calibration.py` (opt-in in
`src/scene_reconstructor.py`), `src/evaluation/` benchmark package + 28-room
synthetic suite + read-only public dataset registry, and Studio mode/uncertainty
readout. Verified `276 passed, 2 skipped` Python, `17/17` Node, `6/6` strict GLB
exports, `231/231` original hashes (`outputs/test_suite_k4ujg_iu/receipt.json`,
exit `0`). Next: CI check on push, private GT evaluation via CLI, optional
held-out ARKitScenes/Structured3D/ScanNet subset, backend GLB v2 re-export,
Unity 6 runtime tests.

## 2026-12-25 - CI fix: Studio v2 envelope unwrapping in pipeline & harness (Antigravity)

Fixed CI run `51738111439` (`fc99c19`) step 8 by supporting Studio v2 project
envelopes directly in `src/pipeline_runner.py --studio-manifest` and updating
`scripts/verify_studio.py` assertions (`outputs/webgl_8f7m5fj_` passed, exit `0`).

## 2026-12-25 - Milestones E–K verified (Antigravity)

Completed modular Studio editor, multi-ref calibration (`m`/`cm`/`mm`) + 2-point
3D measure, live 3D wall cutouts, nested parent-child rotation/scale, semantic
reclassification, duplicate merge, hinge/swing flips, collision-aware
walkthrough, v2 envelope autosave/backups, shortcuts, compare-original toggle,
and full Playwright Chromium E2E (`outputs/e2e_studio_20261225/`). Verified
`265/2` pytest, `16/16` Node, 6 strict exports (`outputs/test_suite_xpqugu6b`),
`231/231` hashes, exit `0`. Next: backend GLB re-export of Studio v2 edits,
physical room measurements, and Unity 6 Editor runtime testing.

## 2026-12-25 - Milestone D verified (Antigravity)

Completed 10-gate Python/JS parity, sibling `opening_diagnostics.json` +
`scene_quality_report.json` auto-load with stale-state reset, and
`tests/test_py_js_parity.py`. Verified `11/11` pytest, `10/10` Node, exit `0`.

## 2026-12-25 - Batch 4 started from b405905 (Antigravity)

Starting Milestones D–K: sibling diagnostics & 9-gate Py/JS parity, multi-ref
calibration UI, live 3D wall cutouts, nested parent-child & semantics, hinge
editing & walkthrough collision, project recovery, UX/shortcuts, and full E2E.

## 2026-12-25 - Milestone C (Phases 2–9, 16) verified (Antigravity)

Completed conservative mirror/reflection audit (`room_01 (1,1)` flagged
`uncertain_mirror_adjacent`, not deleted) and modular Studio integration
(`viewer/diagnostics.mjs` + `viewer/index.html`) verified in Playwright
Chromium (`outputs/webgl_16yvadrm`, `outputs/studio_ui_audit_20261225/`).
Full suite `263/2`, Node `10`, 6 strict exports, `231/231` hashes all exit `0`.

## 2026-12-25 - Batch 3 started from fc6f7d6 (Antigravity)

Investigating bedroom cell `(1,1)` mirror/reflection geometry (Phase 2), then
integrating live quality gates, multi-reference calibration, manual opening
editor, parent-child transforms, and interactive door physics into Studio
(Phases 3–16).

## 2026-12-25 - Milestone B (Phases 5–7, 9, 11, 12) verified (Antigravity)

Completed `src/object_relations.py`, `src/validation/door_sweep.py`,
`src/validation/quality_gates.py`, synthetic generalization fixtures, and Unity
static package checks (`261/2` system, Node `9`, 6 strict exports, all exit `0`,
`outputs/test_suite_2uczrsyq`). Next: Studio UI integration for quality gates,
curtained-window review/placement, multi-reference calibration, and physical
room measurements.

## 2026-12-25 - Milestone A (Phases 2, 3, 4) verified (Antigravity)

Completed controlled area/scale decomposition (`+61.44%` = 100% boundary cells
within calib; `fresh_ea` vs `calib_ea` = `0.28%` raw shape diff + `37.02%` scale
ratio), `src/calibration.py`, and border-clipped door consistency fix (2 doors in
both `fresh_ea` and `calib_ea`). Full suite `246/2`, Node `9`, 6 strict exports,
all exit `0` (`outputs/test_suite_j83eknm5`).

## 2026-12-25 - Batch 2 started from e91731b (Antigravity)

Verifying CI `51730215870`, then executing Phases 2–12 across logical tested
milestones: scale/area decomposition, multi-cue scale calibration, east-door
consistency trace, semantic duplicates & support relations, full-angle door
collision analysis, Studio review UX, synthetic fixtures, and quality gates.

## 2026-12-25 - Milestone 3: Furniture duplicate cleanup, 45° door-swing, scale propagation & Studio verified (Antigravity)

Completed opt-in flat door-duplicate prop cleanup (`Wardrobe_02` removed on
`room_01`, `0` suppressed on `room_02`), `partially_open` (`45°` / 50% slide)
door checks, fail-closed resize validation, `241/2` system + Node 9 + 6 strict
exports + Playwright Studio (`outputs/webgl_lyyaalis`) + `231/231` original
hash check. See `docs/scale_playability_20261225.md`. Next: physical bedroom
measurements, curtained window confirmation, furniture semantics (`Desk_01`/
`Counter_01`, `Tv_01` laptop on bed), and Unity Editor runtime testing.

## 2026-12-25 - Milestone 3: Furniture duplicate cleanup, 45° door-swing & scale propagation started (Antigravity)

Milestone 2 pushed as `497f2d5`. Adding opt-in phantom door-duplicate prop
cleanup, `partially_open` (45°) door-swing validation, scale propagation tests,
original hash audit, and Studio check.

## 2026-12-25 - Milestone 2: Both bedroom doors recovered (opt-in) & window hints verified (Antigravity)

Recovered both real bedroom doors opt-in (`entrance_policy="evidence_aware"`,
`boundary_policy="evidence_aware"`) while keeping kitchen 100% invariant and
preserving mirrored-wardrobe rejection. Added read-only `curtained_window_hints`.
Full tests: 236/2 system, Node 9, 6 strict exports, all exit 0
(`outputs/test_suite_huaimsqd`). Next: Milestone 3 — scale propagation tests,
phantom `Wardrobe_02` removal, and 45° mid-swing door clearance validation.

## 2026-12-25 - Milestone 2: Entrance recovery safeguard & curtained-window hints started (Antigravity)

Milestone 1 pushed at `7a96e25`. Implementing P0 entrance recovery (multi-view
opening-ray boundary support + flat door-vs-storage dominance safeguard) and
read-only curtained-window review hints. Default legacy path remains unchanged.

## 2026-12-25 - Milestone 1: Evidence-aware boundary estimation verified (Antigravity)

Completed P0 controlled occupancy sensitivity (33%–37%), grid resolution/offset
sweeps, camera-15 outlier diagnosis, and opt-in `src/boundary_estimation.py`
(`boundary_policy="evidence_aware"`, default `"legacy"`). Verified 233/2 system,
Node 9, 6 strict saved-GLB exports, all exit 0 (`outputs/test_suite_0h67vs1l`).
See `docs/boundary_estimation_20261225.md`. Next: Milestone 2 — flat door vs
wardrobe duplicate safeguard, curtained-window review hint, scale propagation,
and 45° mid-swing door clearance tests.

## 2026-12-25 - P0 occupancy sensitivity, boundary & opening investigation started (Antigravity)

Verified GitHub sync on `checkpoint/colab-validation-20261223` at `fb68e3c`
(remote clean, `main` unchanged at `3515e5d`, CI `51726077241` success).
Starting P0 controlled occupancy-threshold sensitivity (33%..37%), grid
resolution/offset analysis, camera-15 investigation, evidence-aware boundary
estimation, entrance/window tracing, and P0/P1 scale, furniture, playability,
and Studio/regression checks. No GPU inference, weight downloads, or cloud writes.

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

Do not widen the wall distance threshold without evidence. The box replay still found no door and increased the intersection count. Surveyed dimensions and Unity checks remain pending.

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

After an attended upload, inspect revisions.json, room checkpoints, the
three GLBs per room and the comparison report. Verify clearance and uncertain
openings against the captured footage before changing the fitting algorithm.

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

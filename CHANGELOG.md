# Changelog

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


## 2027-01-02 - Engine V3.0 Alpha 3: automatic window-to-house bridge, executable GPU worker, honest status & scored interior framing (Antigravity)

- `src/house_pipeline.py` (`27c483c`): separated `direct_fixture_poses` from `automatic_alignment_complete` / `global_alignment_complete` / `all_components_anchored`.
- `src/window_house_bridge.py` & `src/synthetic_multiview_fixture.py` (`3d90e5c`): genuine zero-fixture multi-window reconstruction bridge with SHA-256 verification, pairwise `Sim(3)`, `Sim3PoseGraph`, room segmentation, doorway-plane clipping, shared geometry, GLB export, and navigation.
- `tools/multi_window_gpu_worker.py` (`523d914`): executable production worker wiring real `src/gpu_inference.py` callbacks with sequential GPU cleanup, VRAM checks, hard auth token gate, and strict refusal of mock backends in production mode.
- `src/house_rehearsal.py`, `tools/rehearse_v3_house.py`, `viewer/house.mjs`, `viewer/house_studio.html` (`b78389e`, `5ba3dfa`): wired rehearsal to automatic bridge (removed fixture shortcut) and added room-owned `selectBestInteriorViewpoint()`.
- Added `tests/test_engine_v3_0_alpha3_m{1,2,3,4}.py` and 6 `docs/engine_v3_0_alpha3_*.md` reports.

## 2027-01-02 - Engine V3.0 Alpha 2: real cache adapter, multi-window orchestrator, exact window math, dual-sided video textures & 16-failure rehearsal (Antigravity)

- `src/window_planner.py` & `src/gpu_planning.py` (`1e27c70`): fixed window coverage math (`W+(N-1)*(W-O)`) across `32..160` frames and added evidence-based T4 planning profiles (`conservative`, `balanced`, `high_detail`).
- `src/real_inference_adapter.py` & `src/multi_window_orchestrator.py` (`72127e3`): SHA-256 verified cached replay adapter, canonical multi-window tree, DINO/SAM deduplication per unique frame, VGGT window isolation, and hard `AUTHORIZED_SINGLE_T4_*` GPU gate.
- `src/house_textures.py`, `src/house_exporter.py`, `viewer/house.mjs` (`64c8726`): evidence-based texture scoring, room-isolated video-derived PBR loading, dual-sided non-coplanar shared-wall faces, and dynamic cross-room object ownership updates on edit.
- `src/multi_room.py`, `src/house_rehearsal.py`, `tools/rehearse_v3_house.py` (`13510d1`): `assess_correspondence_observability()`, 90 s CPU rehearsal, and 16-failure recovery suite.
- Added `tests/test_engine_v3_0_alpha2_m{1,2,3,4}.py` and 8 `docs/engine_v3_0_alpha2_*.md` reports.

## 2027-01-02 - Engine V3.0 Alpha: connected multi-room architecture, pose graph, loop closure, house GLB, navigation & Studio House Mode (Antigravity)

- Added `schemas/house_manifest.schema.json`, `src/house_manifest.py`, `src/window_planner.py`, `src/pose_graph.py`, `src/room_segmentation.py`, `src/shared_geometry.py`, `src/cross_room_objects.py`, `src/house_scale.py`, `src/house_navigation.py`, `src/house_exporter.py`, `src/house_pipeline.py`, and `src/evaluation/multi_room_suite.py`.
- Extended `src/multi_room.py` with `align_windows_sim3_robust()` (weighted RANSAC + IRLS, reflection/collinearity/planarity/scale-bound guards) preserving exact `align_overlapping_windows_sim3()`.
- Fixed `src/pipeline_runner.py` to always populate top-level `stages_s`, `performance`, and non-null `texture_cache`.
- Added offline Studio House Mode (`viewer/house.mjs`, `viewer/house_studio.html`) and non-breaking link in `viewer/index.html`.
- Added `tests/test_engine_v3_0_alpha.py`, `tests/test_house_studio.mjs`, and 12 `docs/engine_v3_0_*.md` reports.

## 2027-01-02 - Engine V2.8.2: post-demotion doorway audit, sliver counter merge, junction-safe temp lifecycle & V3.0 synthetic suite (Antigravity)

- `src/room_containment.py` & `src/scene_reconstructor.py`: fixed `BUG-V282-01/02` by running containment strictly after opening demotion on `v2_8_2_audit` / `v2_8_2_clean`, separating confirmed/ambiguous/rejected openings, selecting inward swing direction, estimating clear passage width, adding BFS reachability, and adding prepared-polygon + AABB fast paths.
- `src/object_relations.py`: added opt-in `merge_sliver_counter_in_cabinet_v282()` (merges prior-inflated `<=0.12 m` tall / `<=0.15 m` deep slivers inside taller cabinets with `>=85%` containment and `>=75%` frame overlap, preserving `merged_aliases`).
- `src/collision_severity.py`: added broad-phase AABB overlap rejection before Shapely `intersection()`.
- `src/boundary_hypotheses.py`: removed unused `math` import.
- `tools/temp_lifecycle.py`: added Windows NTFS reparse-point/junction guards (`_is_symlink_or_junction`), PID liveness check, and `BaseException` failure retention.
- `viewer/index.html`: added `v2_8_2_summary.json` Studio discovery probe.
- Added `tests/test_engine_v2_8_2.py` (`8` tests incl. 10 cache scenarios & 10 synthetic V3.0 scenarios) and `docs/engine_v2_8_2_*.md` + `docs/engine_v3_0_synthetic_readiness.md`.

## 2027-01-02 - Engine V2.8.1: concave wall clamp, curtain/storage disambiguation, post-thin monitor subtype & containment/severity audits (Antigravity)

- `src/object_completion.py`: added opt-in `clamp_to_concave_polygon=True` (`wall_inset_m=0.07`) using `poly.buffer(-wall_inset_m)` and 14-step per-side bisection to prevent expansion through interior L-notch walls.
- `src/semantic_classification.py`: added opt-in `enable_curtain_vs_storage_reject=True` (rejects `<0.45` `wardrobe`/`cabinet`/`bookshelf` dominated by `curtain`/`blinds` at `IoU>=0.85` on `>=2` frames with full evidence) and post-thinning `apply_monitor_subtype_post_thin_v281()`.
- `src/collision_severity.py` (new): relationship-independent collision severity metrics (`pct_a/b_occupied`, containment, penetration depth, min XZ separation, severity grade, `multi_component_storage_candidate`).
- `src/room_containment.py` (new): exact outside-room area/volume, wall penetration depth, and doorway swing obstruction audit.
- `tools/temp_lifecycle.py` (new): `disposable_scratch_dir()` context manager (delete-on-success, preserve-on-error) and read-only `audit_obsolete_temp_dirs()`.
- `src/scene_reconstructor.py` & `viewer/index.html`: wired opt-in `v2_8_1_conc`, `v2_8_1_curt`, `v2_8_1_mon`, and `v2_8_1_clean` (`engine_version="2.8.1"`) and added `v2_8_1_summary.json` Studio probe.
- Added `tests/test_engine_v2_8_1.py` and 5 `docs/engine_v2_8_1_*.md` reports.

## 2027-01-02 - Engine V2.8.0: cache parity, logic audit, semantic fusion, duplicate merge, opening gating & frustum visibility (Antigravity)

- `src/texture_cache.py` & `src/pipeline_runner.py`: upgraded to `w2w_tex_cache_v2` persisting exact per-prop metadata (`texture_source`, `requires_review`, `bedcover_quality`), full SHA-256 keyframe hashing, expanded `prop_sig`, `flush()`/`os.fsync()`, legacy v1 rejection, and `file_digest` reuse.
- `src/evaluation/pipeline_eval.py` & `src/evaluation/release_validator.py`: consolidated duplicate SHA-256 helpers to `src.artifact_io.file_digest`.
- `src/semantic_classification.py`: added `prune_elevation_outlier_observations_v28()`, non-circular `_infer_room_context_v28()`, `_weighted_label_support_v28()`, AC-duplicate & bedroom ceiling kitchen-label rejection, and desktop `monitor` subtype.
- `src/object_relations.py`: added opt-in `allow_contained_high_frame_overlap` for `analyze_cross_category_duplicates()` / `merge_confirmed_duplicates()`.
- `src/opening_classification.py`: added `evaluate_hinged_wardrobe_door_v28()` and `evaluate_window_vs_wall_art_v28()`.
- `src/floor_visibility.py`: added `visibility_mode`, explicit grid counts, `conservation_error_m2`, and `estimated_visible_free_pct`.
- `src/scene_reconstructor.py`, `src/room_builder.py`, `viewer/index.html`: wired opt-in `v2_8_0`..`v2_8_clean` (`engine_version="2.8.0"`), countertop glare inheritance, and `v2_8_summary.json` Studio discovery.
- Added `tests/test_cache_parity_v28.py`, `tests/test_engine_v2_8.py`, and 5 `docs/engine_v2_8_*.md` reports.

## 2027-01-02 - V2.7 blind external validation report & generalization assessment (`friend_bedroom_02`) (Antigravity)

- Added `docs/external_blind_02_validation_report.md` and `docs/v2_7_generalization_assessment.md` documenting single-pass free T4 blind validation of frozen `v2_6_5_rc1` (`ae432ef`) on `friend_bedroom_02.mp4` (`a9b254b5a58e4d77802a33ba665d621a`, zero tuning, zero edits to frozen `src/`/`viewer/`, `friend_full_house_01.mp4` locked).

## 2027-01-01 - V2.7 final authorization readiness: strict preflight gate & 4-dir blob equivalence (Antigravity)

- Added `tools/preflight_gate.py` (binary-safe Git-blob comparison + strict `READY_FOR_AUTHORIZATION` / `BLOCKED_TECHNICAL_VERIFICATION` decision logic) and `tests/test_preflight_gate.py` (`6/6`).
- Added `docs/v2_7_final_authorization_readiness.md` documenting exact reproduction of `7e09bd56...`, canonical LF Git-blob hash `15ba362e...`, and the exact future single-pass V2.7 execution procedure.

## 2027-01-01 - V2.7 post-cleanup preflight: protect original baselines & verify quarantine/GLBs/replay (Antigravity)

- `tools/output_catalog.py` & `tools/project_cleanup.py`: classified and guarded `outputs/phase0/`, `outputs/room_02/`, `outputs/validation_zymjdry0/`, and `sample_bedroom*` as permanently protected baseline resources.
- `tests/test_project_cleanup.py`: added regression assertions for protected baseline classification.
- Added `docs/v2_7_post_cleanup_preflight.md` (quarantine `7,758/7,758`, canonical GLBs `246/246`, LF-normalized frozen `ae432ef` match, 3-room replay parity, Stage C eligibility report).

## 2027-01-01 - Project Cleanup Stage B: reversible quarantine, output catalog & storage docs (Antigravity)

- Added `tools/project_cleanup.py` (`--dry-run` default, `--quarantine`, `--verify`, `--restore`; no permanent deletion; symlink/traversal/protected-path guards) and `tests/test_project_cleanup.py` (`3/3`).
- Added `tools/output_catalog.py` read-only storage classifier.
- Added `docs/project_cleanup_stage_b.md`, `docs/storage_management.md`, and `docs/archive_and_recovery.md`.
- Zero edits to frozen `src/` or `viewer/` (`ae432ef`).

## 2027-01-01 - Engine V2.6.5 RC1: release verification, Studio selector, 0-404 audit, overview camera & strict provenance (Antigravity)

- `viewer/editor.mjs` & `viewer/index.html`: added `formatActiveVersionLabel` and `selectInformativeOverviewCandidate`; synced `#engineVersionSelect` authoritatively with active scene (dynamic option fallback); fixed `updateModeUI()` → `syncModeUI()`; eliminated speculative legacy sidecar fetches causing 404 console logs (`http_400+=0`).
- `src/evaluation/release_validator.py`: added `compute_source_tree_sha256`, `validate_provenance`, required `completed_utc` (ordered after staleness check), exit-code checks, and screenshot `manifest_sha256` validation.
- Added `tests/test_release_verification_v265.py` (`5/5`), JS test #23 in `tests/test_studio_editor.mjs`, `docs/release_candidate_v2_6_5.md`, `docs/external_validation_runbook.md`, and updated `docs/memory_stability_report.md` & `docs/known_limitations.md`.

## 2027-01-01 - Engine V2.6.5 + Studio: forensics, boundary dedup/abstention, raycasted floor visibility, glare fix & camera candidates (Antigravity)

- `src/boundary_hypotheses.py`: added `_canonical_poly_key` deduplication (start/winding/collinear invariant, `generation_methods` provenance) and confidence-based abstention (`min_margin_to_override=0.25`).
- `src/floor_visibility.py`: new 2D planar raycasting module estimating mutually exclusive `occupied`, `directly_observed`, `occluded`, and `unknown` floor areas + diagnostic PNG renderer.
- `src/asset_library.py` & `src/room_builder.py`: added optional `disable_roughness_map=True` (`roughnessFactor=0.62`) for stylized `counter_stone` in V2.6.5, eliminating overhead white specular streaks without modifying `assets_cc0`.
- `src/scene_reconstructor.py`: wired opt-in `relation_policy="v2_6_5_clean"` (`engine_version="2.6.5"`) across all policy branches including semantic validation, assemblies, boundary dedup, and `floor_visibility_actual`.
- `viewer/editor.mjs` & `viewer/index.html`: added `selectTopCameraCandidates` / `getTopCameraCandidates(5)`, `v2_6_5_summary.json` discovery probe, and fixed `loadRoomPreset` cache reuse (`url === activeManifestUrl`).
- Added `tests/test_engine_v2_6_5.py` (`7/7`) and docs: `engine_v2_6_5_report.md`, `camera_geometry_audit.md`, `spatial_distortion_analysis.md`, `boundary_selection_policy.md`, `floor_visibility_methodology.md`, `generalization_audit.md`, `blind_validation_protocol.md`, updated `memory_stability_report.md` and `known_limitations.md`.

## 2026-12-26 - Engine V2.6.4 + Studio: exact floor coverage, boundary hypotheses, stage-pure mirror geometry, memory/perf proofs & strict release validator (Antigravity)

- `src/floor_coverage.py`: exact Shapely polygon-clipped floor coverage metrics (`quad_segs=16`, zero double counting) + colour-coded PNG diagrams.
- `src/boundary_hypotheses.py`: non-circular independent floor-polygon scoring across candidate hypotheses.
- `src/evaluation/release_validator.py`: strict receipt timestamp/status, `engine_version`, and SHA-256 validator rejecting stale receipts.
- `src/furniture_assemblies.py` & `src/physical_relationships.py`: atomic `raw_observation_geometry` snapshot preventing stage mixing.
- `src/scene_reconstructor.py` & `src/room_builder.py`: opt-in `relation_policy="v2_6_4_clean"` (`engine_version="2.6.4"`) and `counter_stone` `roughness_override=0.50` test.
- `viewer/index.html`: added `v2_6_4_summary.json` discovery probe.
- Added `tests/test_engine_v2_6_4.py` (`4/4`) and docs: `engine_v2_6_4_report.md`, `floor_coverage_methodology.md`, `memory_stability_report.md`.

## 2026-12-26 - Engine V2.6.3 + Studio: furniture assemblies, physical collision engine, thin front-mounted mirror, kitchen wall-attach cap, parametric furniture & 20-ray camera composition (Antigravity)

- `src/furniture_assemblies.py`: non-destructive parent-child assemblies and thin-surface geometry separation (`mirror` `0.355 → 0.045 m`, front-mounted flush on host cabinet).
- `src/physical_relationships.py`: raw observed-extent vs oriented physical-collider overlap audit with honest `physical_collision_unresolved` flagging.
- `src/parametric_furniture.py` & `src/room_builder.py`: opt-in multi-part procedural furniture (`geometry_source="procedural"`, crisp bed skirt + top fabric sheet, doors, handles, legs, toe-kicks, fridge split, mirror).
- `src/scene_reconstructor.py`: opt-in `relation_policy="v2_6_3_clean"` (`engine_version="2.6.3"`) and evidence-gated `_attach_wall_prop_flush_v263` (`room_02` max shift `0.678 → 0.400 m`).
- `src/boundary_estimation.py`: added `build_floor_coverage_heatmap`.
- `viewer/editor.mjs` & `viewer/index.html`: 20-ray `scoreCameraFrustumComposition` (`-32°..+10°`, `1.75 m` occluder, `assembly_id` dedup), `getCameraCompositionReport()`, assembly/thin-surface inspector readout, `v2_6_3_summary.json` probe.
- Added `tests/test_engine_v2_6_3.py` (`5/5`), 22nd JS test in `tests/test_studio_editor.mjs`, and 5 new V2.6.3 engineering docs.

## 2026-12-26 - Engine V2.6.2 + Studio: fixed evaluator, cabinet merge fix, wardrobe demotion, mirror/tiling polish & derivative texture cache (Antigravity)

- `src/evaluation/fixed_reprojection.py`: frozen raw-detection fixed-denominator reprojection evaluator + `compare_fixed_reports`.
- `src/object_relations.py`: `merge_overlapping_same_wall_storage_v262` (evidence-gated merge preserving distinct cabinets with `assembly_candidate_reviews`).
- `src/scene_reconstructor.py`: added opt-in `relation_policy="v2_6_2_clean"` (`engine_version="2.6.2"`), demoting `ambiguous_sliding_wardrobe_suspected` doors into `ambiguous_opening_candidates`.
- `src/room_builder.py` & `src/texture_extractor.py`: sleek thin framed reflective `mirror` geometry and cosine-blended seamless bedcover tiling.
- `src/texture_cache.py` & `src/pipeline_runner.py`: atomic SHA-256-verified derivative texture cache (`texture_cache_dir`, `−33.0%` to `−35.5%` warm-run speedup).
- `viewer/index.html` & `viewer/editor.mjs`: `getSceneIdentity()`, `loadExplicitPreset()`, default-hidden `adjacent_room` meshes revealed via Ownership toggle, `v2_6_2_summary.json` probe.
- Added `tests/test_engine_v2_6_2.py` (`4/4`) and docs: `engine_v2_6_2_report.md`, `evaluation_methodology.md`, `visual_validation_report.md`, `known_limitations.md`.

## 2026-12-26 - Engineering cleanup, logic/math audit, IoU consolidation & cache audit utility (Antigravity)

- `viewer/index.html`: fixed `ReferenceError: rebuildScene is not defined` inside save-migration confirmation handler (`→ save()`).
- `src/scene_reconstructor.py`: replaced `O(P×O×D)` first-match observation lookup with `O(D)` `(frame_idx, raw_label)` pre-indexing ranked by `(score_diff, 3D_centroid_distance)`.
- `src/triposr_runner.py`: replaced 3 silent `except Exception: pass` blocks with `except ImportError` + `RuntimeWarning` diagnostics.
- `src/geometry_tolerances.py`: added canonical `box_iou_xyxy` (explicit zero-area/inverted-box guards); reused in `opening_classification.py`, `semantic_classification.py`, `opening_evidence.py`, and `reprojection.py`.
- Removed verified unused imports in `src/object_relations.py`, `src/opening_classification.py`, and `tests/test_engine_v2_6_1.py`.
- Added strictly read-only `tools/cache_audit.py`, `tests/test_cleanup_logic_audit.py`, and 4 engineering audit reports (`engineering_cleanup_report.md`, `code_logic_audit.md`, `performance_optimization_report.md`, `cache_management.md`).

## 2026-12-26 - Engine V2.6.1 + Studio: semantic validation, room ownership, opening differentiation & diagnostics (Antigravity)

- `src/room_ownership.py`: pre-clamp ownership states (`current_room`, `shared_boundary`, `adjacent_room`, `uncertain_ownership`) + `summarize_boundary_clamp_trace` preventing cross-wall teleportation.
- `src/opening_classification.py`: `evaluate_door_vs_wardrobe`, `is_thin_storage_artifact`, and `build_opening_classification_audit`.
- `src/semantic_classification.py`: additive `apply_semantic_validation_v261` with decision states, cross-height cluster guard, compound conflicting kitchen-label guard, mirror-vs-TV co-location disambiguation, curtain-vs-chair ambiguity guard, and honest laptop confidence.
- `src/object_relations.py`: `merge_overlapping_same_wall_storage_v261` and `classify_scene_overlaps_v261`.
- `src/room_builder.py` & `src/texture_extractor.py`: reflective `"mirror"` PBR material, `2×` native cap upscale penalty for crisp bedcovers, and bedcover quality metadata.
- `src/scene_reconstructor.py`: wired opt-in `relation_policy="v2_6_1_clean"` (`engine_version="2.6.1"`).
- `viewer/editor.mjs` & `viewer/index.html`: ownership/support/restore controls, semantic provenance readout, 7 optional diagnostic overlays (default OFF), rejected-candidate restore list, honest `"unknown"` badge fallback, and `v2_6_1_summary.json` discovery.
- Added `tests/test_engine_v2_6_1.py` (`9/9`), 21st JS test in `tests/test_studio_editor.mjs`, and `docs/engine_v2_6_1_report.md`.

## 2026-12-26 - Colab subpath fix (`94ad146`) & external unseen-house T4 validation (Antigravity)

- `tools/colab_bootstrap.py` & `tools/run_colab_tests.py`: honored `drive_videos_subpath` and `local_videos_dir` during bootstrap & recovery verification (`49/49` Colab tests passed).
- Executed authorized free Tesla T4 batch `fe291902417341979592afdba0507ae4` on external development bedroom 1; archived public-safe metrics & findings in `docs/external_dataset_validation_report.md` (zero private images, tags, or archives committed).

## 2026-12-25 - Engine V2.6, external dataset registry, Colab prep & V3.0 multi-room foundation (Antigravity)

- `src/dataset_registry.py`: private dataset registry, cross-device video metadata (OpenCV decoded dims + ffprobe, no GPS/location), fail-closed reserved holdout lock, `plan_temporal_windows`.
- `src/reprojection.py`: opt-in `one_to_one=True` conflict-free assignment with `ambiguous_candidates` logging.
- `src/scene_reconstructor.py`: added opt-in `relation_policy="v2_6_clean"` (`engine_version="2.6"`).
- `viewer/editor.mjs` & `viewer/index.html`: `scoreWalkthroughViewpoint` informative framing and Engine V2.6 auto-discovery probe.
- `tools/run_colab_tests.py` & `tools/colab_job.py`: `--videos-dir` and `--drive-videos-subpath` support.
- `src/multi_room.py`: experimental V3.0 `align_overlapping_windows_sim3`, `estimate_trajectory_segments`, `detect_room_revisits`, `associate_shared_doorways`, and `export_house_bundle`.
- Added `tests/test_coordinate_roundtrip.py`, `tests/test_multi_room_v3.py`, `tests/test_engine_v2_6.py`, 20th JS test, and `docs/engine_v2_6_and_external_prep_report.md`.

## 2026-12-25 - Engine V2.5: Structural decomposition, furniture completion, colour-independent fabric & CI fix (Antigravity)

- `src/structural_decomposition.py`: bimodal counter+shelf decomposition with reversible `parent_compound_id` provenance and unimodal solid furniture protection.
- `src/object_completion.py`: robust multi-view `p15/p85` envelope completion with free-space veto, per-axis edge clamping, and `evaluate_wall_contact`.
- `src/texture_extractor.py`: replaced V2.4 blue hue tier with colour-independent texture-first `k=2` LAB + Laplacian clustering, `21×21` close, and median-Laplacian homogeneity scoring.
- `src/scene_reconstructor.py`: wired opt-in `relation_policy="v2_5_clean"` (aligned `lifted` points, decomposition, completion, appliance re-seating, `engine_version="2.5"` audit metadata).
- `viewer/index.html`: added Engine V2.5 selector discovery (`?room=sample` guarded).
- `tests/test_studio_editor.mjs`: guarded gitignored `outputs/room_02/scene_manifest.json` with `existsSync(...)`.
- Added `tests/test_engine_v2_5.py` (3 tests) and `docs/engine_v2_5_report.md`.

## 2026-12-25 - Engine V2.4: Walkthrough spawn fix, bedsheet recovery, Microwave_01 fix, honest support audit & 70/30 PnP validation (Antigravity)

- `viewer/editor.mjs` & `viewer/index.html`: added `selectWalkthroughSpawn`,
  `measureForwardSightline`, `window.__walk2worldDebug`, and Engine V2.4 discovery.
- `src/texture_extractor.py`: strict non-wood fabric tier priority recovers
  `Bed_01_bedcover_albedo.png` blue floral bedsheet.
- `src/scene_reconstructor.py`: guarded all countertop fixtures against tall
  `>1.25 m` shelf jumps (`Microwave_01` `unmatched_entities=[]`).
- `src/object_relations.py`: honest physical-support sub-classification
  (`resting_on_counter`, `embedded_sink_in_counter`,
  `partially_embedded_appliance_review`, `invalid_appliance_interpenetration`).
- `src/reprojection.py`: 70/30 held-out PnP validation, separated
  `unique_matched_detections` vs `matched_projections`, `p90` error,
  `observation_key`, and `compare_reprojection_reports`.
- Added `tests/test_engine_v2_4.py` (4 tests), JS walkthrough spawn test (19th
  JS test), and `docs/engine_v2_4_report.md`.

## 2026-12-25 - Engine V2.3: PnP pose repair, context-aware semantics, split-storage dedup, guarded counter continuity & Studio migration (Antigravity)

- `src/reprojection.py`: `audit_and_repair_camera_poses`, near-plane box clipping,
  coverage/per-class/per-frame metrics, category aliasing, `cv2.clipLine` overlays.
- `src/semantic_classification.py`: context-aware refinement (`laptop` vs `tv`
  strict majority, low-elevation range-hood downgrade, `manual_review_required`).
- `src/multiview_refinement.py`: bounded coordinate-search refinement with
  strict no-regression guard.
- `src/object_relations.py`: `analyze_split_storage_duplicates` and
  `grazing_contact_review`.
- `src/scene_reconstructor.py`: opt-in `relation_policy="v2_3_clean"`,
  `repair_camera_poses`, and `_connect_collinear_counters_v23` with depth/height/
  appliance/door/tall-cabinet checks, base-cabinet support, merge confidence, and
  reversible `merged_counter_segments` provenance.
- `src/asset_library.py` & `src/room_builder.py`: `"laptop": "kenney/laptop"`
  and mattress-top seating.
- `src/evaluation/metrics.py`: skip `None` heights in dimension-only eval.
- `viewer/project.mjs` & `viewer/index.html`: `planSaveMigration` /
  `applySaveMigration`, migration preview UI, Engine V2.3 selector discovery,
  dynamic `Laptop` label.
- Added `tests/test_engine_v2_3.py` (6 tests), Node migration test (18th JS
  test), and `docs/engine_v2_3_report.md`.

## 2026-12-25 - Engine V2.2: Kitchen dedup & counter continuity, PBR roughness fix, reprojection & Studio version selector (Antigravity)

- `src/object_relations.py` & `src/scene_reconstructor.py` (opt-in
  `relation_policy="v2_2_clean"`): `analyze_upper_cabinet_duplicates`,
  `merge_confirmed_duplicates(..., include_upper_cabinets=True)`,
  `classify_scene_overlaps`, `audit_entrance_orientation`,
  `_connect_collinear_counters`, and `reconstruction_meta.engine_version` /
  `policies` / `overlap_audit` metadata.
- `src/texture_extractor.py`: smoothed luminance roughness modulation with
  per-surface physical roughness bands (fixes speckled granite fireflies) and
  category-specific `surface_kind` tags.
- `src/reprojection.py`: multi-view source-to-reconstruction projection audit.
- `viewer/index.html`: live Reconstruction Version selector & badge, separated
  `Add Copy from Room` block, incompatible-save backup & download button,
  `2048×2048` PCFSoft shadows & softer lighting (`envIntensity=0.50`).
- Added `tests/test_engine_v2_2.py` (6 tests) and `docs/engine_v2_2_report.md`.
- Verified: `outputs/test_suite_0vha8s53/receipt.json` (`310/2` Python, `17/17`
  Node, `6/6` strict GLB, exit `0`), `231/231` original hashes matched.

## 2026-12-25 - Engine V2.1: Portal anchoring, visibility-aware bounds, 24-scenario suite, factorial ablation & workflow CLI (Antigravity)

- `src/portal_anchoring.py` & `src/scene_reconstructor.py` (opt-in
  `boundary_policy="v2_1_portal_anchored"`): multi-hypothesis doorway portal
  anchoring (`A_retracted_room_wall` / `B_recessed_alcove` /
  `C_connecting_hallway` / `D_unreliable_candidate`).
- `src/observation_bounds.py` & `src/scene_reconstructor.py` (opt-in
  `prop_bounds_policy="visibility_aware"`): clipping-, coverage-, score-, and
  density-invariant multi-view extent estimation with uncertainty metadata.
- `src/ceiling_estimation.py`: sloped-ceiling consensus & ceiling-vs-wall diagnostics.
- `src/opening_evidence.py`: `diagnose_window_evidence`.
- `src/evaluation/metrics.py`: `audit_room_dimension_definitions` & dim-only GT guard.
- `src/evaluation/production_path_suite.py`: 24-scenario 3-split real-pipeline suite.
- `src/multi_room.py`: shared-wall deduplication, exterior doors & combined export.
- `tools/tester_app.py`: wired capture assistant & processing profiles.
- `tools/run_new_video.py`: reproducible isolated Mode A CLI workflow.
- Added `tests/test_engine_v2_1.py` (10 tests) and 6 docs under `docs/`.
- Verified: `outputs/test_suite_1zi1gw63/receipt.json` (`304/2` Python, `17/17`
  Node, `6/6` strict GLB, exit `0`), offline Chromium (`outputs/webgl_obp_4_oh`),
  `231/231` original hashes matched.

## 2026-12-25 - Engine V2: Plane-filtered ceiling, boundary v2, production-path benchmark & ablations (Antigravity)

- `src/ceiling_estimation.py`, `src/scene_reconstructor.py` (opt-in
  `ceiling_policy="plane_filtered"`): per-observation SVD plane fitting +
  horizontality gating (`|n_y| >= 0.85`).
- `src/boundary_estimation.py`, `src/scene_reconstructor.py` (opt-in
  `boundary_policy="v2_doorway_aware"`): floor/occupancy corroboration for
  camera-free cells, disabling sparse `cams=[]` opening-ray hallway promotion.
- `src/evaluation/production_path_bench.py` & `tests/test_engine_v2.py`: real
  `reconstruct_scene(...)` synthetic point-cloud benchmarks.
- `docs/engine_v2_ablation_report.md`: public-safe controlled 6-variant
  ablation report (no private bedroom dimensions).
- Verified: clean single-run `outputs/test_suite_eje_klzr/receipt.json`
  (`294 passed, 2 skipped` Python, `17/17` Node, `6/6` strict GLB exports, all
  exit `0`), `231/231` original hashes matched.

## 2026-12-25 - Capture assistant, selection v2, metric depth interface, LOO calibration, multi-room foundation & failure taxonomy (Antigravity)

- `src/capture_assistant.py`, `src/capture_motion.py` (`best_sequence_v2`),
  `docs/capture_quality_report.md`: lightweight CPU pre-flight assistant with
  readiness states, timeline diagnostics, honest `unverified` semantic markers,
  and opt-in multi-objective keyframe selection v2.
- `src/metric_depth.py`, `docs/metric_depth_integration.md`: modular metric
  depth provider protocol, cached `.npz` loader, MAD multi-frame scale
  alignment, and verified licensing/T4 audit (no weights downloaded).
- `src/calibration.py`: added `calibrate_with_leave_one_out` for observable
  multi-reference consistency & conflict explanation.
- `src/multi_room.py`, `docs/multi_room_architecture.md`: foundational
  `BuildingManifest` graph, shared walls/doors, and doorway transition detector.
- `src/processing_profiles.py`: explicit `fast_preview`, `balanced`, and
  `high_quality` quality profiles with documented trade-offs.
- Added `tests/test_capture_assistant.py`, `tests/test_metric_depth.py`,
  `tests/test_multi_room.py`, `tests/test_loo_and_profiles.py`.
- Verified: clean single-run `outputs/test_suite_knqbpgxi/receipt.json`
  (`291 passed, 2 skipped` Python, `17/17` Node, `6/6` strict GLB exports, all
  exit `0`), `231/231` original hashes matched, privacy scan `0` flagged.

## 2026-12-25 - Offline Studio, realistic benchmark, scale audit, v2 GLB export & dataset adapters (Antigravity)

- `viewer/vendor/three/` + `viewer/index.html` + `tools/review_changes.py` +
  `scripts/verify_studio.py --offline` + `.github/workflows/cpu.yml`: vendored
  pinned `three@0.169.0` (7 files, 907 kB, MIT `LICENSE.txt`); verified 100%
  offline Playwright Chromium run (`outputs/webgl_8yb05b35`, `errors: []`,
  `blocked_external_requests: []`).
- `src/evaluation/realistic_synthetic.py` & `src/evaluation/metrics.py`: 72-room
  3-split independent-error synthetic suite, category-aware object matching,
  mean/median/p90/max/failure-rate stats, archetype/size/quality breakdowns,
  and strict `evaluation_kind` separation.
- `src/calibration.py` & `viewer/diagnostics.mjs`: prior-origin tagging,
  `build_scale_evidence_report`, `compare_scale_fusion_methods` (4 methods),
  `evaluate_interval_coverage`, and honest uncalibrated interval labels.
- `src/evaluation/real_dataset_adapters.py`, `src/evaluation/pipeline_eval.py`,
  `src/project_workspace.py`: functional ARKitScenes & Structured3D adapters
  (zero downloads), evaluation provenance wrapper, and isolated multi-project
  workspace manager.
- Added tests (`test_realistic_synthetic.py`, `test_studio_v2_export.py`,
  `test_dataset_adapters.py`, `test_project_workspace.py`) and 6 guides/reports.
- Verified: `283` Python passed / `2` skipped, Node `17/17`, `6/6` strict GLB
  exports, `231/231` original hashes matched, privacy scan `0` flagged.

## 2026-12-25 - Generalization architecture, 3 modes, statistical scale fusion & benchmark framework (Antigravity)

- `AGENTS.md`, `.gitignore`, `docs/generalization_architecture.md`,
  `docs/public_datasets_evaluation.md`: permanently codified unseen-environment
  generalization principle, Mode A/B/C separation, zero-overfitting policy,
  private eval ignore rules, and verified public dataset licensing/access table.
- `src/reconstruction_modes.py`: explicit `mode_a_automatic`, `mode_b_assisted`,
  `mode_c_precision` classification, schema-safe `mode_info`, and scaling APIs.
- `src/calibration.py` & `src/scene_reconstructor.py`: added
  `PRIOR_DISTRIBUTIONS`, `prior_scale_cue`, `estimate_statistical_scale_fusion`
  (CI90, conflict/outlier flags, single-cue epistemic floor, limitations), and
  opt-in `scale_policy="statistical_fusion"` (legacy default preserved).
- `src/evaluation/` (`__init__.py`, `metrics.py`, `synthetic_rooms.py`,
  `dataset_adapters.py`, `runner.py`): reusable multi-metric evaluator with
  strict `(mode, split)` separation, exact polygon area handling, 28-room
  synthetic suite, and read-only dataset registry + private GT JSON loader.
- `viewer/diagnostics.mjs` & `viewer/index.html`: added
  `detectReconstructionMode` and `summarizeScaleUncertainty` readout.
- Tests: added `tests/test_reconstruction_modes.py`,
  `tests/test_evaluation_framework.py`; expanded `tests/test_calibration.py` and
  `tests/test_studio_editor.mjs`.
- Verified: Python `276 passed, 2 skipped`, Node `17/17`, `6/6` strict GLB
  exports (`outputs/test_suite_k4ujg_iu/receipt.json`, exit `0`), `231/231`
  original hashes matched, privacy scan `0` flagged.

## 2026-12-25 - CI fix: Studio v2 envelope support in pipeline_runner & verify_studio (Antigravity)

- `src/pipeline_runner.py`: unwrap Studio v2 envelopes (`walk2world_studio_project:
  true`, `schema_version: 2`) passed to `--studio-manifest` and strip stale
  `gameplay`/`modes`/`floorplan_diagram`.
- `scripts/verify_studio.py`: accept v2 status messages and read `edit["scene"]`.
- `viewer/editor.mjs`: keep `"Invalid Studio project file or different source
  room."` message on malformed/empty JSON imports.
- Verified: `python -m tools.dev webgl sample` (`outputs/webgl_8f7m5fj_`,
  exit `0`, `errors: []`), Node `16/16`, targeted pytest `54 passed, 1 skipped`.

## 2026-12-25 - Milestones E–K verified (Antigravity)

- Added `viewer/editor.mjs` and `tests/test_studio_editor.mjs` (unit conversion,
  drift-free multi-ref calibration, opening editing/cutout spec, hinge/swing
  toggles clearing stale `signed_angle_deg`, semantic override, duplicate merge
  cleaning orphaned textures, nested parent-child rotation/scale, walkthrough
  collision, v2 envelopes + 5-slot backup ring).
- Upgraded `viewer/project.mjs` `Project.restore` for v2 envelopes,
  `calibration_references`, `parent_id` chains (cycle guard),
  `original_ai_classification`, `alternative_semantic_labels`, zero-padded
  manual openings (`Window_Manual_01`), and overlap rejection.
- Wired Milestones E–J into `viewer/index.html` and gated sibling diagnostic
  fetches on current pipeline metadata to eliminate legacy 404 console errors.
- Updated `tools/test_suite.py` to include `tests/test_studio_editor.mjs`.
- Added `docs/studio_e2e_milestones_20261225.md`.
- Verified: `265 passed, 2 skipped`, Node `16 passed`, 6 strict exports,
  `231/231` hashes, Playwright Chromium E2E `0` errors (all exit `0`).

## 2026-12-25 - Milestone D verified (Antigravity)

- Aligned `src/validation/quality_gates.py` and `viewer/diagnostics.mjs` to 10
  canonical quality gates (`boundary_uncertainty`, `floor_area_drift`,
  `export_integrity`).
- Auto-loaded sibling `opening_diagnostics.json` & `scene_quality_report.json`
  in `viewer/index.html` with stale-diagnostic reset on room switches.
- Added `tests/test_py_js_parity.py` (`11/11` focused pytest, `10/10` Node).

## 2026-12-25 - Batch 4 started from b405905 (Antigravity)

Started Milestones D–K from `b405905` (sibling diagnostics, Py/JS parity,
interactive multi-ref calibration, live 3D wall cutouts, nested parent-child,
semantic editing, hinge/walkthrough, recovery, UX, and full E2E verification).

## 2026-12-25 - Milestone C (Phases 2–9, 16) verified (Antigravity)

- Added `src/reflection_diagnostics.py` and `tests/test_reflection_diagnostics.py`.
- Added modular `viewer/diagnostics.mjs` and wired live Quality Gates, Door
  Sweep Physics slider, Manual Opening Editor, Parent-Child Attach/Detach,
  Search Filter (with post-render persistence fix), and Bottom Status Strip
  into `viewer/index.html`.
- Expanded `tests/test_studio.mjs` (`10 passed`). Verified `263 passed, 2 skipped`,
  6 strict exports, `231/231` original hashes, and Playwright Chromium E2E +
  interactive panel screenshots (`errors: []`).

## 2026-12-25 - Batch 3 started from fc6f7d6 (Antigravity)

Started Phase 2 mirror/reflection audit of cell `(1,1)` and modular Studio
integration of quality gates, multi-reference calibration, manual opening editor,
parent-child transforms, and interactive door-swing analysis.

## 2026-12-25 - Milestone B (Phases 5–7, 9, 11, 12) verified (Antigravity)

- Added `src/object_relations.py` (cross-category multi-label duplicate analysis/
  lossless merge and physical support inference).
- Added `src/validation/door_sweep.py` (full-range `1°` / `1%` door-swing analysis).
- Added `src/validation/quality_gates.py` (9 non-suppressed regression gates).
- Added `tests/test_object_relations.py`, `tests/test_generalization_suite.py`,
  `tests/test_unity_package.py`, and `docs/relations_sweep_gates_20261225.md`.
- Verified: `261 passed, 2 skipped`, Node `9 passed`, 6 strict exports passed,
  all exit `0` (`outputs/test_suite_2uczrsyq/receipt.json`).

## 2026-12-25 - Milestone A (Phases 2, 3, 4) verified (Antigravity)

- Added `src/calibration.py` and `tests/test_calibration.py` (weighted median,
  correlated-cue deduplication, MAD outliers, conflict reporting, manual refs).
- Fixed border-clipped multi-view door width check in `src/scene_reconstructor.py`
  under opt-in `entrance_policy="evidence_aware"` so both `fresh_ea` and `calib_ea`
  recover both real bedroom doors.
- Added `docs/scale_area_decomposition_20261225.md`. Verified `246 passed, 2 skipped`,
  Node `9 passed`, 6 strict exports passed, all exit `0`
  (`outputs/test_suite_j83eknm5/receipt.json`).

## 2026-12-25 - Batch 2 started from e91731b (Antigravity)

Started systematic continuation from `e91731b`: scale/area decomposition,
multi-cue calibration, east-door consistency trace, semantic duplicates and
support relations, full-angle door-swing analysis, Studio UX, synthetic suite,
and automated quality gates.

## 2026-12-25 - Milestone 3: Furniture duplicate cleanup, 45° door-swing, scale propagation & Studio verified (Antigravity)

- `src/scene_reconstructor.py`: suppress unanimous flat door-duplicate storage
  props under opt-in `entrance_policy="evidence_aware"` (logged in
  `opening_diagnostics.json`); fail closed on invalid `apply_target_room_dimensions`.
- `src/validation/playability.py`: add `door_pose_at_fraction`, `partially_open`
  (`45°` / 50% slide) state, and `partial_leaf_intersections`.
- Added `tests/test_scale_propagation.py` and 45° door-swing tests in
  `tests/test_walkability.py`.
- Verified: `241 passed, 2 skipped`, Node `9 passed`, 6 strict exports passed,
  `231/231` original hashes matched, Playwright Chromium Studio
  (`outputs/webgl_lyyaalis`) passed with 0 errors.

## 2026-12-25 - Milestone 3: Furniture duplicate cleanup, 45° door-swing & scale propagation started (Antigravity)

Started Milestone 3 on top of `497f2d5`: phantom flat door-duplicate prop
cleanup (opt-in), `partially_open` (45°) door-swing checks, scale propagation
regression tests, and 231-artifact integrity verification.

## 2026-12-25 - Milestone 2: Both bedroom doors recovered (opt-in) & window hints verified (Antigravity)

- Added multi-view architectural opening-ray borderline cell promotion to
  `src/boundary_estimation.py`.
- Added `is_flat_door_duplicate_storage` and read-only `curtained_window_hints`
  to `src/opening_evidence.py`, wired via opt-in `entrance_policy="evidence_aware"`
  (default `"legacy"`) in `src/scene_reconstructor.py`.
- Added 3 regression tests and `docs/entrance_window_trace_20261225.md`.
- Verified: 236 passed/2 skipped (44.94 s), Node 9 passed, 6 strict exports
  passed, all exit 0 (`outputs/test_suite_huaimsqd/receipt.json`).

## 2026-12-25 - Milestone 2: Entrance recovery safeguard & curtained-window hints started (Antigravity)

Started Milestone 2 on top of `7a96e25`: multi-view opening-ray borderline cell
support, flat door-vs-storage dominance safeguard, and read-only curtained-window
review hints.

## 2026-12-25 - Milestone 1: Evidence-aware boundary estimation verified (Antigravity)

- Added `src/boundary_estimation.py` with statistical camera pose outlier
  filtering, 2×2 multi-offset occupancy consensus, evidence-gated borderline
  promotion, 4-connected component selection, and per-cell uncertainty diagnostics.
- Wired opt-in `boundary_policy="legacy" | "evidence_aware"` (default `"legacy"`)
  into `src/scene_reconstructor.py` without changing baseline behavior.
- Added `tests/test_boundary_estimation.py` (8 tests) and
  `docs/boundary_estimation_20261225.md`.
- Verified: 233 passed/2 skipped (66.08 s), Node 9 passed, 6 strict saved-GLB
  exports passed, all exit 0 (`outputs/test_suite_0h67vs1l/receipt.json`).

## 2026-12-25 - P0 occupancy sensitivity, boundary & opening investigation started (Antigravity)

Verified clean baseline at `fb68e3c` on `checkpoint/colab-validation-20261223`
(CI `51726077241` success; `main` unchanged at `3515e5d`). Started controlled
occupancy-threshold sensitivity experiments, camera-15 analysis, evidence-aware
boundary design, and entrance/window/scale/furniture/playability investigation.
Pending experimental outputs, regression tests, docs and branch pushes.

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

Updated the status index, GPU and Studio guides, benchmark, reconstruction and playability reports. The comparison page and private results remain outside Git.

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

Updated the status index, benchmark report and guides. Offline test results are separate from GPU evidence.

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

- Added structured opening evidence, manual measurements, pre-SAM linkage
  and overlap checks. Removed automatic cross-wall door relocation on resize.
- Added configurable clearance, path, collision and export quality checks.
  The gameplay schema now rejects stale colliders and invalid spawns.
- Added optional hybrid capture comparison, verified worker packaging,
  sequential inference checkpoints and structural comparison commands.
- Updated Studio replacement and resource cleanup, Unity duplicate handling,
  fixture and runtime tests. Corrected the standalone Studio script's badge
  checks for realistic PBR and stylized CC0. Live testing remains pending.
- Added reconstruction, clearance, GPU, Studio and Unity reports and updated
  README.md, docs/runs.md and docs/manifest_validation.md. Reviewed the
  [P0 objectives](ENGINEERING_HANDOVER.md#p0-verification). Next measure
  bedroom openings and run the matched GPU and engine verification matrix.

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

Changed the asset lifecycle, room builder, TripoSR eligibility, scene schema,
Studio model, run instructions and Python/Node tests. No original capture,
generated room or model weights were replaced.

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


## 2026-12-22 — A1 validation stabilization completed (Codex)

- Replaced permissive checks with a V1 JSON Schema plus explicit finite numeric,
  geometry, unique-ID, opening-overlap, transform and relationship validation.
- Added structured fatal/warning/quality reports and a read-only validation CLI.
  Far-outside or overhanging furniture is reviewable. Unsafe asset paths fail;
  missing optional resources warn and retain exporter fallback behavior.
- Preserved `src.room_builder.validate_manifest` compatibility; integrated asset
  roots into scene building and validation before Phase 2 saves.
- Added 51 regression cases, six-mode/room export verification, validation docs,
  initial engineering audit, README links and synchronized continuity documents.
- Added jsonschema 4.26.0 to local requirements and Colab's dependency cell;
  no installed packages, CUDA/PyTorch, model weights or inherited edits changed.
- Tests: focused 53 passed / 1 skipped (7.12s); full 75 passed / 1 skipped / 3
  warnings (57.03s), versus baseline 25 passed (48.55s). Skip: OS symlink privileges.
  Warnings: optional file existence unchecked in floor-plan-only validation calls.
- Both saved manifests validate cleanly; all six isolated exports match previous
  byte sizes, triangles, image counts and semantic nodes. Source SHA-256 unchanged.
  Notebook cells compile; JSON and `git diff --check` pass. No GPU/browser/Unity run.
- Remaining and next: A2 hero lifecycle/provenance/content validation, then exact
  alignment/run metadata/environment separation. No commit or push performed.

## 2026-12-22 — A1 implementation checkpoint

- Added a V1 JSON Schema, non-mutating structured validation reports, geometry and
  reference checks, export integration and regressions. Verification is pending.
- Added local jsonschema 4.26.0 requirement; no system package changes.

## 2026-12-22 — Continuity and baseline (Codex)

- Added AGENTS.md continuity rules, ENGINEERING_HANDOVER.md,
  DEVELOPMENT_ROADMAP.md and BENCHMARK_REPORT.md; added a dated project-state
  checkpoint while preserving the previous narrative.
- Reproduced six validation gaps and recounted saved GLBs.
- Baseline: 25 passed in 48.55s after an approved temp-permission retry. Real
  TripoSR/GPU, browser and Unity validation remain pending.
- A1 started as the next batch; no production code changed at this checkpoint.
- Inherited reconstruction and texture edits remain preserved.

## Earlier development history

Original narrative remains in PROJECT_STATE.md and docs/. Existing commits:

- `3515e5d`: scale trigger, hallway trimming, elevated appliances, diagram title.
- `518c9c2`: TripoSR ViT mapping for transformers v5.
- `bf6f246`: rembg import fallback for Colab.
- `ae2d769`: VGGT precision, opening filtering, scale and manifest checks.
- `b7008f1`: textures, glTF compliance, wall corners and assets.
- `03faa74`: paneled doors, PBR, diagrams and reconstruction improvements.

These are historical commit descriptions, not fresh GPU/engine verification.

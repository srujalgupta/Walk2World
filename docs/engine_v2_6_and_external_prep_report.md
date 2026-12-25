# Walk2World Engine V2.6, External Dataset Prep & Engine V3.0 Multi-Room Foundation

Date: `2026-12-25`
Branch: `checkpoint/colab-validation-20261223` (`5213e00` CI **success**; `main` untouched at `3515e5d`)
All Engine V2.6 and V3.0 capabilities are **opt-in / experimental**; legacy defaults and all `231` archived original artifacts are preserved.

## 1. External Dataset Discovery & Strict Isolation

- Located `My Drive/Walk2World/Walk2World_External_Test_01/` via the authenticated `gdrive` plugin (read-only):
  - `friend_bedroom_01.mp4` (`132.0 MB`, role: `development`) — downloaded locally to gitignored `test_videos/external_test_01/` for CPU cross-device metadata & capture-quality analysis.
  - `friend_bedroom_02.mp4` (`77.6 MB`, role: `reserved_holdout`) — **locked**; NOT downloaded or inspected prior to Engine V2.6 freeze.
  - `friend_full_house_01.mp4` (`370.5 MB`, role: `multi_room_experimental`) — **deferred** until reserved holdout validation completes.
- **Note on Drive permissions**: `Walk2World_External_Test_01` currently reports `anyoneWithLink: writer` (left unchanged per policy; user advised to tighten sharing if desired).
- **Private dataset registry (`src/dataset_registry.py`)**: records SHA-256, codec, resolution, actual OpenCV decoded dimensions, orientation, FPS, stripped camera metadata (no GPS/location tags), dataset role, and enforces fail-closed `assert_dataset_allowed(...)` against locked holdouts.
- **Cross-device finding**: The external smartphone recording differs sharply from the original `478×850` / `30 fps` clips (`1080×1920`, `59.99 fps`, `yuvj420p`, `rotation_deg=270` header while OpenCV `ORIENT_AUTO=1.0` decodes upright portrait `1920×1080`, `24 mm f/1.78`, gimbal stabilization). Sharpness (`472.77`) and brightness (`132.53`) are strong, while fast panning produces `weak_overlap_pairs = 13/23` (`passed: true` with overlap warning).

## 2. Engine V2.6 Upgrades (Opt-In `relation_policy="v2_6_clean"`)

1. **Strict 1-to-1 Reprojection Assignment (`src/reprojection.py`)**:
   - Diagnosed the exact cause of V2.5's `11` multi-assigned kitchen detections (including `Sink_01` stealing a `water purifier` detection and `Appliance_01` stealing `stove induction stove`): greedy per-entity matching ran with replacement.
   - Added `one_to_one=True` conflict-free assignment sorted by `(exact_category_match, iou)`, eliminating all multi-entity stealing (`11 → 0`) while logging ambiguous secondary candidates cleanly.
   - Verified on cached V2.5 `room_02`: `unique_matched` **`65 → 66 / 162`**, `multi_assigned` **`11 → 0`**, `mean IoU` **`0.4354 → 0.4675`**, `mean center err` **`0.0875 → 0.0712`**, `Sink_01` no longer steals `water purifier`.
2. **Coordinate-System Round-Trip Audit (`tests/test_coordinate_roundtrip.py`)**:
   - Automated tests covering `world_m ↔ raw_vggt` (zero double-scaling, `det(R)=1`), `crop`/`pad`/`stretch` projection round-trips for portrait smartphone aspect ratios, and 3D near-plane (`z = 0.05`) clipping.
3. **Informative Walkthrough Viewpoint Scoring (`viewer/editor.mjs`)**:
   - Upgraded `selectWalkthroughSpawn` with `scoreWalkthroughViewpoint` (12-yaw search scoring **visible major furniture + openings + open sightline** instead of pure distance), preventing L-shaped rooms from spawning staring at bare wing walls.
   - Added the 20th JavaScript test in `tests/test_studio_editor.mjs`.
4. **Dataset-Driven Colab Automation (`tools/run_colab_tests.py`, `tools/colab_job.py`)**:
   - Added `--videos-dir` and `--drive-videos-subpath` so authorized external subfolders like `Walk2World_External_Test_01` can run directly on an approved free T4 runtime without renaming or re-uploading videos.
   - Added `plan_temporal_windows(...)` for bounded overlapping temporal windows (e.g. 5 × 24 s windows with 6 s overlap for 90 s recordings).
   - **No cloud write or GPU allocation executed yet** — awaiting explicit user approval to launch the free T4 baseline run on `friend_bedroom_01.mp4`.
- **Final Frozen-Tree Verification (`outputs/test_suite_rqdd0ds6/receipt.json`, exit `0`)**: Python **`333 passed, 2 skipped`** (`90.91 s`), Node **`20/20`** (`321.3 ms`), `6/6` strict GLB exports, offline Chromium (`outputs/webgl_15hidp49`, exit `0`), Playwright kitchen walkthrough framing verified (`4.2 m` clear sightline framing slab, sink, cupboards, door, fridge, microwave, and decomposed shelf), **`231/231` original SHA-256 hashes matched**, `review_changes`: `19 changed or new paths. 0 flagged.`

## 3. Experimental Engine V3.0 Multi-Room Foundation (`src/multi_room.py`)

Implemented behind opt-in experimental helpers (does not replace the single-room engine):
- `align_overlapping_windows_sim3`: exact Umeyama `Sim(3)` similarity transform (`s, R, t`, RMSE, `det(R)`) for aligning overlapping temporal windows.
- `estimate_trajectory_segments`: detects abrupt cuts, low-overlap jumps, and drift spikes.
- `detect_room_revisits`: recognizes loop-closure revisits to previously seen rooms without creating duplicate room nodes.
- `associate_shared_doorways`: matches opposite-side doorway observations by proximity, width, and normal alignment (marking low-margin candidates `uncertain`).
- `export_house_bundle`: unified connected-house JSON bundle with deduplicated shared walls and Unity-compatible room hierarchy.
- Synthetic multi-room regression suite: `tests/test_multi_room_v3.py`.

## 4. Next Steps (Requires Explicit User Authorization for Free T4 Cloud Run)

1. Confirm authorization for one free Tesla T4 Colab run (`tools/run_colab_tests.py --videos-dir test_videos/external_test_01 --drive-videos-subpath Walk2World_External_Test_01 --room friend_bedroom_01.mp4 --execute --confirm-free`) to establish the frozen V2.5 external baseline on `friend_bedroom_01.mp4` (`weights/` cached on Drive; zero paid units confirmed).
2. Inspect `friend_bedroom_01` real results (including bathroom/mirror doorway edge case!), refine V2.6 only on development rooms, then **freeze V2.6**.
3. Run reserved validation on `friend_bedroom_02.mp4` using both frozen V2.5 and V2.6, followed by experimental V3.0 processing of `friend_full_house_01.mp4`.

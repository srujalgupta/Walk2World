# Walk2World Engine V3.0 Alpha — Experimental Release Assessment

**Date**: 2027-01-02  
**Engine**: `3.0.0-alpha.1` (opt-in experimental)  
**Single-Room Baseline Preserved**: `v2_8_2_rc1` (`relation_policy="v2_8_2_clean"`, Git `63914d22b39f9df73073b87dc148bb94b59b3723`)  
**Historical Reference**: `v2_6_5_rc1` (`ae432ef75de1caf395214df1d966dcccd5a76f01`)

## 1. Summary Verdict

- **V3.0 Alpha CPU Architecture Freeze**: **READY (Experimental Alpha Freeze)** — all 18 planned phases of CPU-side architecture, validation, benchmarking, telemetry fixes, Studio House Mode, documentation, and review packaging are implemented and verified without altering V2.8.2 defaults.
- **Authorization for First Real Full-House Validation (`friend_full_house_01.mp4`)**: **READY TO REQUEST EXPLICIT AUTHORIZATION** — CPU-side planning, windowing, alignment, pose graph, loop closure, segmentation, shared geometry, navigation, GLB export, recovery, and runbook safety checklists are in place. **No real-world multi-room success is claimed yet**; the recording remains strictly locked.

## 2. Key Verified Receipts

- **V2.8.2 baseline frozen locally**: `outputs/engine_v3_0_alpha_20270102/v2_8_2_baseline_record.json` (`4/4` manifest SHA-256 matched).
- **Synthetic multi-room suite**: **`40 / 40 PASSED`** (incl. negative/abstention tests for bad loops, similar rooms, collinear/planar/reflection/no-overlap alignments, closed doors, solid walls, ambiguous wardrobe doors, cache corruption, and resume).
- **Loop closure improvement**: translation RMSE **`0.1581 → 0.0060 m (−96.2%)`**, rotation RMSE **`3.75° → 2.09° (−44.2%)`**.
- **Incremental house cache parity**: `connected_4room` warm run **`4/4` cache hits**, `identical=True`.
- **Telemetry gap resolved**: `src/pipeline_runner.py` now always emits top-level `stages_s`, `performance`, and non-null `texture_cache`.
- **Authorized inference caches**: `4/4` healthy (`0` deleted, Stage B quarantine untouched).

## 3. Remaining Technical Blockers / Pending Items

1. **Zero real continuous multi-room video validation yet** (`friend_full_house_01.mp4` strictly locked pending explicit user authorization).
2. **Real multi-window GPU orchestration** (windowed VGGT/DINO/SAM runner on T4) untested on a 90 s+ recording.
3. **Single-room V2.8.2 physical & geometry items remaining**: `room_01` `Appliance_01` corner clip (`0.1935 m`), `Door_02 × Desk_01`, `friend_bedroom_01` zero-shared-frame `Cabinet_02 × Cabinet_04` (`0.15218 m³`), missing bathroom doorway / curtained windows, `friend_bedroom_02` `Desk_02` corridor pinch (`reachable=0.4795`), conservative bed truncation (`1.226 × 0.550 × 1.286 m`), and anisotropic Mode A dimensional errors (cannot be cured by one uniform scale factor).
4. **Unity Editor runtime verification**: pending (Unity Editor not installed on host).
5. **Cross-room real texture baking**: synthetic `house.glb` uses procedural tile/solid PBR materials; real per-face dual-sided video-texture baking awaits real full-house inputs.

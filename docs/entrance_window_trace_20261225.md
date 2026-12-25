# Entrance recovery & occluded window trace (2026-12-25)

Base: `7a96e25` on `checkpoint/colab-validation-20261223`.
Kind: Read-only CPU experiments on recovered Tesla T4 inference predictions (no GPU allocation, no weight downloads, no modification of archived outputs).

## 1. Root cause of missing bedroom entrance (`frame_000:0`, `frame_001:0`)

Source frames `frame_000.jpg` and `frame_001.jpg` show the closed dark-brown striped entrance door; `frame_015.jpg` shows the same door open looking out into the hallway/living room. Tracing through all pipeline stages found **two** exact gates:

1. **Boundary clipping (Gate 1)**: At the legacy 35% threshold, cell `(0,1)` (`34.82%`, cameras `0..3`) disconnected cell `(0,2)` (`38.10%`, entrance door rays). With `boundary_policy="evidence_aware"` plus multi-view opening-ray borderline promotion (`>= 2` inlier opening frames, `occ_mean >= 0.30`, `occ_max >= 0.35`, `ray2_frac >= 0.20`, `floor_frac >= 0.05`), `(0,2)` stays connected and the entrance moves from `2.408 m` to **`0.137 m`** from `Wall_02`.
2. **Duplicate `doorway` + `wardrobe` detection (Gate 2)**: Grounding DINO labeled the same closed entrance door as both `doorway` and `wardrobe`:
   - `frame_000.jpg`: `[0] doorway (0.431)` vs `[3] wardrobe (0.372)`, `IoU = 0.9780`, `diff = +0.059`
   - `frame_001.jpg`: `[0] doorway (0.469)` vs `[2] wardrobe (0.418)`, `IoU = 0.9951`, `diff = +0.051`
   The resulting `Wardrobe_02` has an **observed depth of only `0.072 m` (7.2 cm)** — a flat door panel, not a wardrobe — yet blocked the entrance at `stage=3d_filter, reason=storage_conflict_review`.

### General safeguard (`src/opening_evidence.py`, opt-in `entrance_policy="evidence_aware"`)

- Each prop observation now records `dominant_door_overlap` (same-frame `door` with `IoU >= 0.85` and `door_score >= storage_score + 0.04`).
- `is_flat_door_duplicate_storage` returns `True` **only** when observed horizontal thickness `< 0.14 m` **and** 100% of observations across `>= 2` frames are door-dominated.
- Real deep storage (`room_01` `Cabinet_01` 39.3 cm, `Wardrobe_01` 39.5 cm) and mixed-evidence storage (`room_02` `Cabinet_01`, where `frame_013:16` favors storage) are **never** bypassed.
- Mirrored-wardrobe reflection `frame_013:3` (`diff = +0.002`) stays safely blocked.

## 2. Independent bedroom window trace

All `window` detections across the 16 bedroom keyframes:
- `frame_001:6` (`0.330`): full-frame box on the closed entrance door -> rejected (`full_frame_window`).
- `frame_010:15` (`0.307`): **17 px wide sliver** (`0.099 m` in 3D) on the right edge of the curtained window -> rejected (`window_dimensions`).
- `frame_014:raw10` (`0.286`): reflection in mirrored wardrobe -> rejected (`mirror`).
- `frame_015:raw1` (`0.573`): distant hallway window seen through open entrance -> rejected (`mirror`).

Visual inspection of `frame_009.jpg` and `frame_010.jpg` confirms the real bedroom window is **~95% covered by a beige curtain**. No automatic wall cutout is justified from existing `window` predictions alone.

### Read-only review hint (`curtained_window_hints`)

Collects `curtain`/`blinds` observations strictly read-only (never altering geometry) and flags multi-view clusters near walls with optional nearby sliver `window` IDs:
- `room_01`: `Wall_08`, `wall_distance_m = 0.2786`, frames `[9, 10]`, covering `["frame_009:0", "frame_009:7", "frame_010:1", "frame_010:5"]`, nearby sliver `["frame_010:15"]`, sill `0.939 m`, top `1.929 m`, status **`manual_review_only`**.
- `room_02`: `Wall_05`, `wall_distance_m = 0.3271`, frames `[1, 2, 8, 9]`, nearby `["frame_008:16"]`, status **`manual_review_only`**.

## 3. Before / after comparison

| Case | Policy | Area (m²) | Walls | Doors | Windows | Outside Cams | Reachable (m²) | Entrance Status |
| --- | --- | ---: | ---: | --- | ---: | --- | ---: | --- |
| `room_01` calib variant | `legacy` | 14.5060 | 4 | 1 (`Door_01` east) | 0 | `[0,1,2,3,15]` | 3.668 | lost (`2.408 m` off wall) |
| `room_01` calib variant | **`evidence_aware`** | **23.4183** | 8 | **2** (`Door_01` entrance `0.865×2.15`, `Door_02` east `0.75×1.95`) | 0 | **`[15]`** | **9.545** | **`accepted`** (`0.137 m` off `Wall_02`) |
| `room_01` default (fresh GPU) | `legacy` | 14.9966 | 6 | 0 | 0 | `[15]` | 3.983 | lost (`0.718 m` off wall) |
| `room_01` default (fresh GPU) | **`evidence_aware`** | **17.1400** | 8 | **1** (`Door_01` entrance `0.75×2.048`) | 0 | **`[15]`** | **5.714** | **`accepted`** (`0.137 m` off `Wall_02`) |
| `room_02` kitchen | `legacy` | 19.6225 | 6 | 1 (`Door_01`, `1.506`) | 1 | `[]` | 7.349 | N/A |
| `room_02` kitchen | **`evidence_aware`** | **19.6225** | 6 | 1 (`Door_01`, `1.506`) | 1 | `[]` | 7.349 | **invariant** |

Full experimental exports saved locally under `outputs/evidence_aware_experiment_20261225/`:
- `room_01`: `0` critical, `8` warnings (`scale_unconfirmed`, `support_unverified`×2, `outside_floor`, `possible_duplicate`, `camera_floor_disagreement`, `uncertain_openings`, `clearance`).
- `room_02`: `0` critical, `15` warnings (unchanged vs baseline).

## 4. Remaining issues

- `Wardrobe_02` still appears as a phantom prop next to the recovered entrance in `room_01` (suppressed from *blocking* the door, not yet deduplicated from the furniture list).
- `room_01` `Door_02` (east secondary door) remains blocked by `Bed_01` + `Tv_01` (laptop on bed) + inward swing.
- `room_01` scale (`4.724` -> camera Y median `1.918 m`, room depth `7.48 m`) requires physical measurement or multi-cue refinement.
- Kitchen `Cabinet_01` / `Door_01` sweep overlap remains an accurately flagged clearance warning.

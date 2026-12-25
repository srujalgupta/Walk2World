# Doorway Portal Anchoring Investigation (Engine V2.1)

> Public-safe technical report. Zero private bedroom ground-truth measurements are included.

## 1. Root Cause of the Engine V2 Entrance Regression

Under `boundary_policy="v2_doorway_aware"`, requiring corroborated floor evidence (`occ_mean >= 0.50` or `floor_frac >= 0.22`) for camera-free core cells successfully removed the sparse hallway cell behind `room_01`'s north boundary (`area`: `16.98 m² → 14.85 m²`, `walls`: `8 → 6`). However, the entrance doorway cluster (`frame_000:0` + `frame_001:0`, `233,643` combined points) sits `0.715 m` beyond the retracted north wall (`Wall_03`) — just `6.5 cm` past the legacy `0.65 m` wall-snap cutoff — causing the door count to drop from `2 → 1`.

Forensic inspection of the actual 3D point cloud beyond `Wall_03` revealed:
- **Door cluster**: `2` independent frames agreeing to `3.71 cm` centroid spread, razor-thin plane (`thickness = 0.0588 m`), normal aligned exactly perpendicular to `Wall_03` (`|n_door · n_wall| = 1.0000`), full doorway height (`y_hi = 2.038 m`, `height = 1.448 m`).
- **Supporting wall**: `158,008` coplanar wall points across `2` frames (`lateral_span = 1.053 m`, flanked on both sides of the doorway).
- **Floor support between wall and door**: only `1` frame (`787` low-height points) — confirming there is NO corroborated hallway floor plane justifying expanding the entire room rectangle outward.
- **Viewing rays**: `2/2` inlier cameras sit inside the room with unobstructed rays crossing `Wall_03` cleanly onto the doorway plane.

## 2. Generalized Multi-Hypothesis Solution (`src/portal_anchoring.py`)

Opt-in `boundary_policy="v2_1_portal_anchored"` decouples **opening recovery** from **floor-polygon expansion** by evaluating four explicit hypotheses for any doorway cluster outside `0.65 m`:

1. **`A_retracted_room_wall`**: strong multi-view (`>= 2` frames, spread `<= 0.28 m`), thin planar (`<= 0.18 m`), full-height (`y_hi >= 1.72 m`, `height >= 1.05 m`), normal-aligned (`>= 0.82`), unobstructed interior camera rays, bounded recess distance (`0.65 < d <= 1.25 m`), without corroborated low floor → **anchor doorway onto the parallel wall without expanding the floor polygon**.
2. **`B_recessed_alcove`**: corroborated low floor (`>= 2` frames, `>= 150` points below `0.22 m`) exists between the wall and the door → preserve as recessed alcove candidate for review rather than collapsing depth.
3. **`C_connecting_hallway`**: reliable opening beyond `1.25 m` → preserve for multi-room graph / manual review.
4. **`D_unreliable_candidate`**: single-frame, short/floating, thick/non-planar, misaligned, or occluded detections → reject cleanly.

## 3. Verified Results (Cached Real T4 Predictions, Mode A Automatic)

| Room | Candidate | Distance | Hypothesis Selected | Score | Action |
| --- | --- | ---: | --- | ---: | --- |
| `room_01` | `frame_000:0` + `frame_001:0` | `0.715 m` | **`A_retracted_room_wall`** | **`0.9348`** | Anchored onto `Wall_03` (`Door_01`, `0.75 × 2.038 m`) |
| `room_01` | `frame_003:3` + `004:6` + `005:2` | `0.823 m` | `D_unreliable_candidate` | `0.4400` | Rejected (`height=0.528 m`, `clean_rays=0`) |
| `room_02` | `frame_003:5` | `1.275 m` | `D_unreliable_candidate` | `0.6600` | Rejected (single frame, short `0.616 m`) |
| `room_02` | `frame_015:4` | `1.445 m` | `D_unreliable_candidate` | `0.2200` | Rejected (single frame, `0` wall corroboration) |

Outcome:
- `room_01`: **`2/2` legitimate doors recovered** while preserving compact **`14.85 m²`** V2 floor boundary (`6` walls, zero hallway leakage).
- `room_02`: **100% semantically invariant** (`6` walls, `1` door, `1` window, `17` props, `0` false anchors).

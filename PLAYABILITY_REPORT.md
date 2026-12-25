# Player clearance and interaction report

## 25 December 2026 — Milestone B full-range (`0°..90°`, `1°` step) door-swing collision analysis

`src/validation/door_sweep.py` sweeps actual leaf geometry across the full
opening range:
- **`room_01` `Door_01` (entrance)**: `clear`, `max_achievable_angle = 90.0°`,
  `min_clearance = 1.6675 m`, `0` physical/buffer hits.
- **`room_01` `Door_02` (east)**: `physically_obstructed`, first hit `20.0°`
  (`["Counter_01", "Desk_01"]`, max `19.0°`), improving to `24.0°` (`["Desk_01"]`,
  max `23.0°`) after merging the confirmed duplicate `Counter_01`.
- **`room_02` `Door_01` (kitchen)**: **`buffer_warning_only`**, `max_achievable_angle = 90.0°`,
  **`0` physical leaf collisions**, `min_clearance = 0.011 m` from `Cabinet_01`
  (only the conservative `0.065 m` sweep buffer overlaps).

## 25 December 2026 — Milestone 3 partially-open (45°) door checks & recovered entrance

`src/validation/playability.py` now evaluates `partially_open` (`45°` hinged /
`50%` sliding) alongside `initial`, `closed`, and `open`, reporting
`partial_leaf_intersections` separately from the conservative `90°` sweep buffer.
In the opt-in `evidence_aware` bedroom (`outputs/milestone3_experiment_20261225/`),
the recovered entrance `Door_01` (`0.865 m`) is clear at 45° and 90° with
`0.232 m` open threshold reachability and straight spawn access; `Door_02`
(east) is blocked by `Desk_01`/`Counter_01` at both 45° and 90°. In the kitchen,
`Door_01` clears the 45° leaf (`partial_leaf_intersections: []`) and touches
`Cabinet_01` only in the full 90° sweep buffer. No real furniture was moved.

## 24 December experimental bedroom door

The calibration variant exports a door supported by frames 009/010, and its
Studio interaction completed. This is browser verification, not verified player
traversal or Unity collision. Kitchen Cabinet_01 clearance remains unresolved.
Do not infer playability from zero critical export findings or from door count.

## 23 December 2026 — Fresh inference exported on Colab

The bedroom has no door or window cutouts. Its initial walkable area is split
into three regions. The spawn can reach 3.983 m² with 0.584 m² isolated.
No entrance interaction can be exercised in this version. The kitchen has
7.349 m² reachable at spawn with no isolated initial region. Door_01 has
0.117 m usable threshold interval when open, but Cabinet_01 intersects its
sweep and threshold clearance. Check the actual cabinet footprint and hinge
in source views before moving furniture. These CPU geometry checks accompany
the fresh GPU predictions. Unity collision and movement remain untested.

## Earlier cached review

23 December 2026. These are CPU geometry tests. Confirm in-engine motion,
contacts and interaction rays using the [Unity guide](UNITY_TESTING_GUIDE.md).

The December cached rerun in outputs/colab_baseline_riwljr4z still warrants
inspection of the open east bedroom door and kitchen Cabinet_01 near a sweep.
Check the six kitchen box intersections and five unsupported placements in the
source views before editing. Zero critical validation errors does not establish
collision-free movement or a surveyed entrance position.

## Root cause

The saved bedroom has **one connected initial region**. The prior warning
treated the complete sweep of each door as occupied at all times. Reserving
those sweeps is appropriate when choosing spawn. It leaves two tiny spawn
patches of 0.05001 and 0.00166 m² and misrepresents movement once the player
is in the room.

A separate obstruction remains. With Door_02 open, the inward leaf and the
space required around the bed prevent the player from reaching that threshold.
Opening both leaves separates 0.2342 m² from the spawn region. The north
Door_01 is accessible in the saved scene, though its physical placement is
uncertain. In the automatic reconstruction the east door is called Door_01.
Compare wall and position before comparing IDs between runs.

| Scene | Initial reachable m² | All open reachable m² | All open isolated m² | Threshold and sweep findings |
| --- | --- | --- | --- | --- |
| Saved bedroom | 1.2252 | .4344 | .2342 | North .117 m usable center interval, east zero |
| Rebuilt bedroom | 2.4297 | 1.9576 | .1776 | East zero |
| Kitchen, saved and rebuilt | 7.3508 | 7.2107 | 0 | .117 m usable, sweep buffer intersects Cabinet_01 |

The interval is the segment the capsule center can reach along the threshold.
It excludes jamb, leaf and player clearances. It differs from the physical
door width. No check establishes space outside the captured floor.

## Sensitivity checks on the saved bedroom

Defaults are .28 m radius, 1.75 m height, .025 m lateral margin, .05 m
headroom and .10 m maximum step. The initial doors are closed.

| Temporary change | Effect |
| --- | --- |
| Remove lateral margin | Initial area grows to 1.3643 m². East remains inaccessible when open. |
| Radius .22 m | Initial areas 1.5678 and .01656 m². East still inaccessible. |
| Radius .34 m | Initial area .9126 m². Neither open threshold reachable. |
| Ignore furniture and leaves | One 5.9538 m² structural clearance region. |
| Omit only Bed_01 | One 2.8271 m² all-open region. |
| Omit only Desk_01 | Two all-open regions of .6606 and .4344 m². |
| Change Door_02 hinge to right | One .9618 m² all-open region, .158 m usable east interval. |
| Change Door_02 to outward swing | One 1.0898 m² all-open region, .158 m usable east interval. |

These were in-memory experiments. No furniture, hinges or calibration changed
in either captured source. The floor is valid, the structural clearance is
connected and the exported wall samples are clear. Height and thickness do
not explain the observed split under these dimensions. Survey wall thickness,
door location, hinge, swing, bed and cabinet bounds before correcting geometry.
An outward swing also needs clear space on the far side. Keep any deliberate
gameplay adjustments in a separately named project.

## Model and evidence

- src/validation/playability.py subtracts buffered wall segments, rotated
  prop boxes and door leaves from the X/Z floor. The wall clearance uses
  manifest thickness. A high sill or low lintel closes the passage. Overhead
  props above the capsule and headroom, thin rugs and objects below the
  floor are excluded. Cabinet_05 is excluded in the kitchen.
- Closed, open, initial and individually opened states are tested geometrically.
  Locks and interaction availability are reported separately. Hinges use
  the wall direction and interior side. Sliding doors translate along the
  track. Reserved sweeps include a conservative .065 m buffer. The chosen
  spawn is inside an initial component away from every sweep.
- Straight paths or connected constrained-triangle paths link spawn, interaction
  positions and thresholds. Interaction sampling tests a 2 m reach with
  structural and prop obstructions. A negative sample result can miss a valid
  pose. Narrow gaps, moving leaves, handles, steps, capsule end caps and physics
  tolerances require engine tests. There is no continuous rigid-body simulation.
- src/playable.py derives gameplay from the same analysis. The quality pass
  checks triangle samples on both wall faces, pivots, prop transforms and box
  dimensions. It does not simulate imported mesh cooking or collision response.
  A missing safe spawn stops playable export after writing clearance evidence.

## Reproduce

```powershell
python -m src.pipeline_runner outputs/phase0 --playable --radius 0.28 --height 1.75 --margin 0.025
python -m src.pipeline_runner outputs/room_02 --playable
python -m pytest tests/test_walkability.py tests/test_playable.py -q -p no:cacheprovider
```

Repeat with --reconstruct to test cached geometry or change one player value
at a time. Without --playable, ordinary saved rooms still get diagnostics.
Read playability_report.json for paths and states, collision_diagnostics.json
for affected props and removal trials, and walkability_debug.png for the
all-open plan. Green is reachable, orange isolated, grey blocked and blue
furniture. Purple routes end at thresholds. The red dot is the spawn.

- [Saved bedroom plan](outputs/phase2__ixihfqg/20261222_235406_8326fd3c/walkability_debug.png)
  and [paths](outputs/phase2__ixihfqg/20261222_235406_8326fd3c/playability_report.json)
- [Rebuilt bedroom plan](outputs/verified_phase2_n79u2rt6/20261223_101714_ea5816e2/walkability_debug.png)
- [Saved kitchen plan](outputs/phase2__ixihfqg/20261222_235450_0868e05d/walkability_debug.png)
  and [rebuilt kitchen paths](outputs/verified_phase2_n79u2rt6/20261223_101732_1989d842/playability_report.json)

The linked outputs are local. The commands generate new copies on another workstation.

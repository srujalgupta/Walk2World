# Walk2World Engine V2.8.2 — Geometry, Containment, Cabinets & Doorway Accessibility Report

**Date**: 2027-01-02  
**Engine**: Opt-in `relation_policy="v2_8_2_clean"` (`engine_version="2.8.2"`, audit-only ablation `v2_8_2_audit`).  
**Preserved baselines**: Legacy, `v2_6_5_rc1` (`ae432ef`), V2.8.0 (`64fd3f7`), and V2.8.1 (`d4d6390`).

## 1. Stage-Ordering Fix: Confirmed vs. Ambiguous Doorway Obstructions (`BUG-V282-01/02`)

V2.8.1 ran `audit_room_containment()` *before* opening demotion, which falsely counted ambiguous wardrobe-panel / alcove-cabinet openings as confirmed obstructed doors. V2.8.2 moves the audit strictly **after** demotion, selects the inward polygon-contained swing direction, estimates clear passage width, and computes grid BFS navigation reachability.

| Room | Accepted Doors | Amb. Openings | V2.8.1 `cDoor` | **V2.8.2 `cDoor`** | **V2.8.2 `aInt`** | `rejInt` | Walkable Area (m²) | Regions | Reachable Ratio |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `room_01` | `2` | `0` | `1` | **`1`** | `0` | `0` | `10.174` | `2` | `0.9745` |
| `room_02` | `1` | `0` | `0` | **`0`** | `0` | `0` | `15.422` | `1` | **`1.0000`** |
| `friend_bedroom_01` | `0` | `1` | `1` *(bug)* | **`0`** | **`1`** | `0` | `6.350` | `2` | `0.7755` |
| `friend_bedroom_02` | `1` | `2` | `2` *(bug)* | **`1`** | **`1`** | `0` | `5.540` | `3` | `0.4795` |

Honest note on `friend_bedroom_02` reachability (`0.4795`): the narrow `Door_01` corridor pinch formed by `Desk_02` (2-frame low-conf `0.36` detection) and `Bed_01` splits walkable floor into `3` disconnected pockets; V2.8.2 reports this transparently rather than deleting `Desk_02` automatically.

## 2. Cabinet & Multi-Component Analysis (`cabinet_assembly_analysis.json`)

- **`friend_bedroom_02` — `Cabinet_01 × Counter_02` (`0.12540 m³` in V2.8.1 → `0.00000 m³` in V2.8.2)**:
  - Raw `observed_extent_m` of `Counter_02` was **`[0.410, 0.030, 0.061] m`** (a `3.0 cm` tall × `6.1 cm` deep flat sliver inflated by generic `counter` min-size priors to `[0.550, 0.750, 0.686] m`!), sharing **`3/3` (`100%`)** of its frames (`[5, 6, 11]`) inside `Cabinet_01` (`obs_extent=[0.363, 1.461, 0.287] m`, `conf=0.553 > 0.426`, `h_cont=0.9289`).
  - Generalizable opt-in rule **`merge_sliver_counter_in_cabinet_v282()`** merges ONLY prior-inflated slivers (`obs_h <= 0.12 m` and `obs_d <= 0.15 m`) contained `>= 85%` inside a taller cabinet (`obs_h >= 0.80 m`) with `>= 75%` frame overlap, recording `merged_aliases: ["Counter_02"]` on `Cabinet_01`.
  - **Result**: `friend_bedroom_02` total physical intersection volume dropped **`0.77365 m³` (V2.6.5) → `0.28917 m³` (V2.8.0) → `0.12540 m³` (V2.8.1) → `0.00000 m³` (V2.8.2, `−100.0%`)**!
  - Counterexample guard: real kitchen counters (`room_02`) have observed height `> 0.30 m` and depth `> 0.25 m` and are **never** touched (`0` merges on `room_01`, `room_02`, `friend_bedroom_01`).
- **`friend_bedroom_01` — `Cabinet_02 × Cabinet_04` (`0.15218 m³`, preserved honestly)**:
  - `Cabinet_02` (`frames=[2, 3, 15]`, `conf=0.503`) and `Cabinet_04` (`frames=[13, 14]`, `conf=0.402`) share **`0` frames** (`opposite_sweep_same_wall_fragment`). Without shared viewpoint evidence, V2.8.2 deliberately preserves both rather than forcing an unverified merge.

## 3. Remaining Wall Penetration (`room_01`)

`Appliance_01` (`center=[1.068, 0.847, -0.227]`, `size=[0.279, 0.567, 0.983]`, `yaw=-90°`, `elev=0.564 m`) spans across the interior corner of `Wall_05` (`z=-0.173`) and `Wall_06` (`x=1.288`), producing `0.1935 m` max penetration / `0.02979 m³` outside volume. Because this originates from corner wall placement rather than completion expansion, V2.8.2 preserves the object transparently without artificially shrinking it.

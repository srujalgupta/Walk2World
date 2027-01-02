# Walk2World Engine V2.8.1 — Geometry, Containment & Collision Report

**Date**: 2027-01-02  
**Engine**: Opt-in `relation_policy="v2_8_1_clean"` (`engine_version="2.8.1"`)  
**Scope**: All four authorized cached development datasets (`room_01`, `room_02`, `friend_bedroom_01`, `friend_bedroom_02`). `friend_bedroom_02` is **post-blind development data** (original frozen blind result `v2_6_5_rc1` @ `ae432ef` unchanged). `friend_full_house_01.mp4` remains **strictly locked**.  
**Compute**: CPU-only replay on verified cached predictions (`4/4` inference caches healthy, `0` GPU/Colab runs).

## 1. Root Cause Found & Fixed: Concave Polygon Wall-Face Clamping

In `src/object_completion.py`, `compute_robust_multiview_envelope()` previously clamped expanded prop bounds against the outer axis-aligned bounding box (`poly.bounds`) rather than the true concave floor polygon. On L-shaped rooms containing interior notch walls (for example `Wall_05` / `Wall_06` inside the outer AABB of `friend_bedroom_02`), multi-view completion expanded `Desk_01` across the interior notch boundary by roughly `0.33 m`.

Engine V2.8.1 adds opt-in `clamp_to_concave_polygon=True` (`wall_inset_m=0.07`):

- Checks candidate boxes against `poly.buffer(-wall_inset_m, join_style=2)`.
- Independently bisects (`14` iterations per side) only expanding sides that exit the interior polygon.
- Falls back to the safe current bounds if a corner combination still leaves `safe_poly`.
- Records `concave_wall_clamped` provenance without altering Legacy, V2.6.5, or V2.8.0 policies.

### Measured Impact of Concave Clamping (`v2_8_1_conc` / `v2_8_1_clean`)

| Room | Penetrating Props (V2.8.0 / no-clamp → V2.8.1) | Outside Volume (m³) | Key Geometry Effect |
| --- | --- | --- | --- |
| `room_01` | `1 → 1` | `0.02979` | `Bed_01` expansion tightened cleanly inside floor notch; `mIoU 0.5385 → 0.5402 (+0.172 pp)`. `Appliance_01` still penetrates (`0.1935 m`, `0.0525 m²`, `0.02979 m³`). |
| `room_02` | `0 → 0` | `0.00000` | Fully contained; zero regression. |
| `friend_bedroom_01` | `0 → 0` | `0.00000` | Fully contained; zero regression. |
| `friend_bedroom_02` | `2 → 0` | `0.13450 → 0.00000` | Eliminated `Desk_01` protrusion through `Wall_05` and grazing overlap with `Desk_02`. |

> **Honest Physical-Validity vs. Box-IoU Trade-off**: On `friend_bedroom_02`, `v2_8_1_curt` (without concave clamping) achieved `mIoU = 0.5546` with `2` penetrating props (`0.1345 m³` outside the room). Adding concave clamping in `v2_8_1_clean` traded **`−0.77 pp`** matched IoU (`0.5546 → 0.5469`) to achieve **`0` penetrating props**, **`0.0000 m³` outside volume**, and lower overlap volume (`0.12993 → 0.12540 m³`).

## 2. Relationship-Independent Collision Severity (`src/collision_severity.py`)

V2.8.1 adds an additive, relationship-independent audit reporting occupied percentage of both bodies, horizontal/vertical containment, penetration depth, minimum XZ separation translation, confidence, shared frame ratio, severity grade, and `multi_component_storage_candidate`.

| Room | Pairs | Crit/High | Total Pairwise Vol (m³) | Top Remaining Pairs |
| --- | ---: | ---: | ---: | --- |
| `room_01` | `2` | `0` | `0.01695` | `Appliance_01 × Wardrobe_01` (`moderate`, `0.01531 m³`, `9.85% / 2.26%`, `pen=0.11 m`); `Bed_01 × Cabinet_01` (`low`, `0.00164 m³`, `pen=0.0035 m`). |
| `room_02` | `3` | `3` | `0.00991` | `Sink_01 × Counter_01` (`critical`, `0.00380 m³`, `embedded_sink_in_counter`, `horiz_cont=1.0`); `Counter_01 × Appliance_02` (`high`, `0.00341 m³`); `Counter_02 × Appliance_03` (`critical`, `0.00270 m³`, `resting_on_counter`). |
| `friend_bedroom_01` | `5` | `4` | `0.27197` | `Cabinet_02 × Cabinet_04` (`critical`, `0.15218 m³`, `39.98% / 14.97%`); `Chair_01 × Cabinet_04` (`high`, `0.04420 m³`); `Cabinet_02 × Chair_01` (`high`, `0.03633 m³`); `Cabinet_04 × Cabinet_05` (`high`, `0.02997 m³`); `Bed_01 × Cabinet_01` (`moderate`, `0.00929 m³`). |
| `friend_bedroom_02` | `1` | `1` | `0.12540` | `Cabinet_01 × Counter_02` (`critical`, `0.12540 m³`, `43.6% / 44.31%`, `horiz_cont=0.9289`, `pen=0.4 m`, `multi_component_storage_candidate=true`). |

Note on `friend_bedroom_02`:

- Total overlap volume dropped **`0.77365 m³` (V2.6.5) → `0.28917 m³` (V2.8.0) → `0.12540 m³` (V2.8.1)** — **`−83.8%`** vs V2.6.5 and **`−56.6%`** vs V2.8.0.
- Rejecting `Wardrobe_01` as a curtain/blinds mislabel removed the `0.15924 m³` `Chair_01 × Wardrobe_01` overlap entirely.
- Only `Cabinet_01 × Counter_02` remains, flagged honestly as `multi_component_storage_candidate=true` (base+upper unit / shrine structure) rather than silently suppressed.

Note on `room_02`: `Sink_01 × Counter_01` (`embedded_sink_in_counter`, `0.0038 m³`) and `Counter_02 × Appliance_03` (`resting_on_counter`, `0.0027 m³`) are rated `critical` by pure geometry (horizontal containment + small-object penetration depth) despite being physically legitimate kitchen interactions; this highlights why raw geometric severity and semantic relationship classification must both be reported.

## 3. Room Containment & Doorway Swing Audit (`src/room_containment.py`)

| Room | Penetrating Props | Total Outside Vol (m³) | Obstructed Doors | Doorway Blockers Reported |
| --- | ---: | ---: | ---: | --- |
| `room_01` | `1` | `0.02979` | `1` | `Wall_06 / Door_02` (`0.75 m`): `Desk_01` (`0.1506 m²`). (`Wardrobe_01` has `0.0245 m` edge touch / `0.0122 m²`, status `contained`.) |
| `room_02` | `0` | `0.00000` | `0` | None. |
| `friend_bedroom_01` | `0` | `0.00000` | `1` | `Wall_West / Door_01` (`1.30 m`): `Bed_01` (`0.3741 m²`), `Cabinet_04` (`0.1784 m²`) — note `Door_01` is flagged as an ambiguous sliding-wardrobe candidate. |
| `friend_bedroom_02` | `0` | `0.00000` | `2` | `Wall_02 / Door_01` (`0.794 m`): `Desk_02` (`0.1472 m²`); `Wall_05 / Door_02` (`0.78 m`): `Cabinet_02` (`0.025 m²`), `Desk_01` (`0.0282 m²`). |

Doorway swing obstructions are reported honestly for manual inspection; V2.8.1 does not silently move or delete valid furniture to clear swing zones.

## 4. Temporary Output Lifecycle (`tools/temp_lifecycle.py`)

Added `disposable_scratch_dir()` (deletes scratch directory on clean exit, preserves on error) and read-only `audit_obsolete_temp_dirs()`. Dry-run output (`temporary_output_lifecycle_report.json`): `mode=dry_run_read_only`, `deleted_count=0`, `deleted_bytes=0`, `25` obsolete `webgl_*` directories (`24` empty, `1` non-empty `webgl_4_pgj_3v` with `50` files / `16.88 MB`). Nothing was deleted or moved.

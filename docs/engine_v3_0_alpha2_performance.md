# Walk2World Engine V3.0 Alpha 2 — Performance, Cache Invalidation & Navigation Forensics

## 1. Selective Single-Window Cache Invalidation (`alpha2_perf_and_cache_parity.json`)

- Cold 2-window run: `0` hits / `2` misses.
- Warm rerun: **`2` hits / `0` misses**.
- Modify **only `win_b`** (append `Chair_New`): **`1` hit (`win_a`) / `1` miss (`win_b`)** (`selective_invalidation_verified: true`). Unrelated windows are never recomputed.

## 2. `Desk_02` Navigation Pinch Forensics (`desk_02_and_navigation_audit.json`)

- `Desk_02` on `friend_bedroom_02` has **`confidence = 0.36`**, only **`2` clipped frames** (`frame_000` at `x=0.3..38.7 px`, `frame_015` at `x=0.2..60.9 px`, **`0` unclipped frames**), vertical bands disjoint (`0.48–0.85 m` vs `1.34–1.39 m`), and raw observed extent **`[0.0464, 0.9049, 0.3864] m`** inflated `11.9×` in width (`0.0464 → 0.550 m`) by generic `desk` priors!
- **Crucial diagnostic**: removing `Desk_02` (diagnostic counterfactual only — **NOT deleted in production**) increases walkable floor inside the already-disconnected pocket (`5.540 → 5.897 m²`) while leaving the main component unchanged (`2.657 m²`), so `reachable_ratio` actually moves **`0.4795 → 0.4505`** (`3` regions still!).
- **Policy**: `Desk_02` is preserved honestly (`preserved_honestly_never_auto_deleted`).

## 3. Alignment Observability (`src/multi_room.py`)

`assess_correspondence_observability()` now distinguishes:
- `collinear_underconstrained` (genuinely unobservable → reject)
- `planar_conditionally_observable` (valid walls/floors with 2D spread → allow with gravity/orientation caveat)
- `full_3d_observable` (standard Sim(3))

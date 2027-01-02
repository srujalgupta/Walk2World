# Walk2World Engine V3.0 Alpha 2 — Corrected Window Math & T4 GPU Resource Planning

**Modules**: `src/window_planner.py`, `src/gpu_planning.py`

## 1. Mathematical Correction (V3.0 Alpha 1 Error Resolved)

Alpha 1 estimated `64–96` unique keyframes fitting in `6–8` windows at `W=16, O=5`. Exact formula:

$$\text{max unique}(N, W, O) = W + (N - 1) \cdot (W - O)$$

For `W=16, O=5`: `N=6 → 71`, `N=7 → 82`, `N=8 → 93`, **`N=9 → 104`**. Therefore **`96` unique frames require `>= 9` windows**. Validated across `32, 48, 64, 72, 80, 96, 120, 160` unique frames (`window_coverage_validation.json`).

## 2. Historical Tesla T4 Calibration Receipts (4 Real Runs)

- `room_01`: VGGT `78.61 s` (`9.750 / 13.955 GiB`), DINO `34.78 s`, SAM `10.75 s`
- `room_02`: VGGT `66.23 s` (`9.811 / 14.025 GiB`), DINO `29.54 s`, SAM `11.04 s`
- `friend_bedroom_01`: VGGT `82.37 s` (`9.750 / 13.955 GiB`), DINO `36.66 s`, SAM `16.24 s`
- `friend_bedroom_02`: VGGT `82.75 s` (`9.750 / 13.955 GiB`), DINO `35.45 s`, SAM `14.01 s`

## 3. Three 90-Second Planning Profiles (`gpu_resource_profiles.json`)

| Profile | Unique Frames | `W / O` | Windows | Peak Reserved VRAM | T4 Margin (`14.56 GiB`) | Risk | Est. GPU Time |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **`conservative`** | `52–68` | `12 / 4` | **`6–8`** | `12.16–12.54 GiB` | **`2.02–2.40 GiB`** | **`low`** | see JSON |
| `balanced` | `64–96` | `16 / 5` | **`6–9`** | `13.95–14.35 GiB` | `0.21–0.61 GiB` | `high_oom_risk` | see JSON |
| `high_detail` | `96–128` | `16 / 6` | **`9–13`** | `13.95–14.35 GiB` | `0.21–0.61 GiB` | `high_oom_risk` | see JSON |

**Recommendation for first real run**: use **`conservative` (`W=12, O=4`)** first to preserve `>= 2.0 GiB` T4 headroom and avoid OOM mid-session, with mandatory sequential model unloading.

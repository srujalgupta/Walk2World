# Walk2World Visual Validation Report (Engine V2.6.3)

Date: `2026-12-26`
Harness: `capture_v263_verified_shots.py` (`27/27` identity-verified shots, `0` console errors, `0` failed requests).

## Two-Pass Visual QA Loop

### Pass #1 Findings (Caught by Real WebGL Inspection)
1. **`room_01` bed mattress side UVs**: planar Y-projection on full mattress height caused horizontal stripes on vertical sides.
2. **`friend_bedroom_01` `Tv_01` mirror hidden behind `Cabinet_01`**: mounting thin mirror at `-0.5 * hd` buried reflective glass behind the cabinet carcass.
3. **`friend_bedroom_01` walkthrough camera framing**: narrow `-16.5° .. +11°` vertical rays flew over the bed (`floor_fraction = 0`), leaving sightline at `1.2 m`.

### Pass #2 Fixes (Verified in Real Chromium WebGL Renders)
1. **`room_01_v2_6_3_closeup.png`**: solid white `mattress_core` skirt + crisp top-mapped `bedcover_sheet` (zero side UV stretching), timber headboard, white pillows, 4-legged desk, double-door wardrobe with silver handles, seated laptop.
2. **`friend_bedroom_01_v2_6_3_closeup.png`**: thin framed reflective `Tv_01` mirror (`0.045 m`) mounted flush on the **front (+Z)** face of `Cabinet_01` — real 3D environment reflections visible, **`0.00000 m³` physical interpenetration**.
3. **`friend_bedroom_01_v2_6_3_walk.png`**: widened 20-ray vertical frustum (`-32° .. +10°`, `1.75 m` occluder threshold, `assembly_id` deduplication) lifted walkthrough sightline **`1.2 → 2.52 m` (`2.1×`)**, showing bed corner, chair legs, and full cabinet assembly (`Assembly_01`).
4. **`room_02_v2_6_3_walk.png` & `room_02_v2_6_3_closeup.png`**: **`4.56 m`** unobstructed walkthrough framing sink, overhanging countertop slab, 4 distinct base cabinet doors with silver handles, recessed dark toe-kick, upper cupboards, door, freezer/fridge split, open shelf, and microwave. *(Minor honest polish note: `counter_stone` roughness `0.30` causes slight bright overhead sheen on flat countertop — queued for V2.6.4 `0.30 → 0.50`.)*
5. **`friend_bedroom_01_v2_6_3_diagnostics.png`**: open cutaway ceiling showing purple `adjacent_room` `Sink_01`/`Counter_01` outside `Wall_North` and translucent red rejected ghost boxes (`Appliance_02`, `Stove_01`).

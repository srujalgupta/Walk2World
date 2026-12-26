# Walk2World Visual Validation Report (Engine V2.6.2)

Date: `2026-12-26`
Harness: `capture_v262_verified_shots.py` using `window.__walk2worldDebug.loadExplicitPreset(...)` + `getSceneIdentity()`.

## Hard Identity Guarantee (Fixes V2.6.1 Screenshot Defect)

Every captured screenshot asserts **exact**:
- `activeRoomKey`
- `engine_version`
- `props_count`
- `manifest_url` & `glb_url`
- `total_tri_count > 0`
- real `requestAnimationFrame` render ticks (`>= 4` ticks per view)

Any mismatch raises `RuntimeError` immediately — zero silent fallbacks to default `phase0` are possible. SHA-256 hashes of every manifest, GLB, and PNG are recorded in `outputs/review/engine_v2_6_2_complete_review/screenshot_evidence_manifest.json`.

## Verified Visual Improvements Checked

- **`friend_bedroom_01` V2.6.2**:
  - Default `overview`: clean closed single-room box (`adjacent_room` `Sink_01`/`Counter_01` hidden by default — no floating sink outside the wall!), sleek thin framed reflective `mirror` (`Tv_01`) inside `Cabinet_01`, seamless cosine-blended maroon geometric bedcover, `Cabinet_02` + `Cabinet_04` both preserved without destructive merge.
  - `diagnostics`: toggling Ownership reveals `adjacent_room` `Sink_01` & `Counter_01` cleanly in purple at true world coordinates alongside yellow camera trajectory and rejected ghost boxes (`Appliance_02`, `Stove_01`).
  - `walk`: no longer targets demoted sliding-wardrobe `Door_01` (`doors: 0`, `ambiguous_openings: 1`).
- **`room_01` V2.6.2**: `6W / 2D / 0Win / 6P`, crisp seamless-blended navy floral bedcover, `Laptop` seated cleanly on bed, zero regressions.
- **`room_02` V2.6.2**: `6W / 1D / 1Win / 15P`, unobstructed `4.2 m` walkthrough framing counter, sink, cupboards, door, microwave, fridge, and decomposed `Counter_04` shelf; zero regressions.

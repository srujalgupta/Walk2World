# Walk2World Known Limitations & Honest Remaining Defects

Date: `2026-12-26` (Engine V2.6.3)

1. **`room_01` occluded east window**: raw Grounding DINO detections show curtains/blinds across frames `009–015` with only a single `17 px` sliver `window` detection (`frame_010:15`, `score = 0.307`). Curtains alone never fabricate a window; retained as review evidence.
2. **`room_01` `Appliance_01 × Wardrobe_01` overlap**: `0.01531 m³` stays honestly flagged `physical_collision_unresolved` (`0.00031 m³` above the `0.015` grazing threshold).
3. **`room_02` `counter_stone` overhead specular sheen**: roughness `0.30` causes slight bright highlights under overhead lighting; queued for V2.6.4 (`0.30 → 0.50`).
4. **`friend_bedroom_01` real bathroom doorway & alcove**: `frame_000/001` doorway lies `1.774 m` beyond pruned `Wall_North` (`C_connecting_hallway`). `Sink_01` and `Counter_01` stay preserved at `z ≈ 1.45–1.47 m` (`adjacent_room`, hidden by default, shown via Ownership toggle). Full multi-room connection belongs to **Engine V3.0**.
5. **`friend_bedroom_01` front-mounted mirror IoU trade-off**: mounting thin `Tv_01` mirror on `Cabinet_01`'s visible front (+Z) face eliminated physical interpenetration (`0.24308 → 0.00000 m³`) while shifting 2D reprojection IoU (`0.4855 → 0.4626`) relative to VGGT's wall-plane mirror depth.
6. **`friend_bedroom_01` walkthrough landmark weighting**: sightline doubled (`1.2 → 2.52 m`) with `Bed_01` edge visible, though the western cabinet assembly still fills the right half; stronger bed/mirror landmark bias queued for V2.6.4.
7. **Batch-run RSS growth**: 12 consecutive `run_project` invocations inside one Python process grew RSS `572.8 → 1233.5 MB`; explicit buffer release queued for V2.6.4.
8. **External house ground truth**: zero physical tape measurements exist for `friend_bedroom_01`; internal metrics are consistency evidence only.
9. **231-entry original hash manifest**: `166`-entry `colab_baseline_riwljr4z` SHA-256 manifest verified `166/166` matched (`phase0=63`, `room_02=103`). No standalone 231-entry manifest exists on disk or in Git history.
10. **Unity 6 Editor runtime tests**: static compatibility checks pass (`3/3`); live Editor runtime tests pending (Editor not installed).
11. **Locked datasets**: `friend_bedroom_02.mp4` (`reserved_holdout`) and `friend_full_house_01.mp4` (`multi_room_experimental`) remain strictly locked.

# Walk2World Known Limitations & Honest Remaining Defects

Date: `2026-12-26` (Engine V2.6.2)

1. **`room_01` occluded east window**: raw Grounding DINO detections show curtains/blinds across frames `009–015` with only a single `17 px` sliver `window` detection (`frame_010:15`, `score = 0.307`). Per policy, curtains alone never fabricate a window; retained as review evidence.
2. **`friend_bedroom_01` real bathroom doorway & alcove**: `frame_000/001` doorway lies `1.774 m` beyond pruned `Wall_North` (`C_connecting_hallway`). `Sink_01` and `Counter_01` are preserved accurately at `z ≈ 1.45–1.47 m` (`adjacent_room`, hidden in default single-room Studio view, shown via Ownership toggle). Full multi-room connection belongs to **Engine V3.0**.
3. **`friend_bedroom_01` `Cabinet_02` vs `Cabinet_04` overlap**: preserving both distinct units (fixing the V2.6.1 merge regression) keeps their `0.152 m³` overlap visible honestly as an `assembly_candidate_review` (`prob_overlaps_v261_rules = 1`, `legacy_rules = 5`).
4. **`room_02` `_attach_wall_prop_flush` shift**: shifts `Cabinet_04`, `Cabinet_02`, and `Counter_01` up to `0.678 m` onto kitchen walls; wall-attachment uncertainty gating remains queued for V2.7.
5. **External house ground truth**: zero physical tape measurements exist for `friend_bedroom_01`; internal metrics are consistency evidence only.
6. **231-entry original hash manifest**: only the `166`-entry `colab_baseline_riwljr4z` SHA-256 input manifest (`phase0=63`, `room_02=103`, `166/166` matched) was located on disk or in Git history.
7. **Unity 6 Editor runtime tests**: static compatibility checks pass (`3/3`), while live Editor runtime testing remains pending (Unity Editor not installed).
8. **Locked datasets**: `friend_bedroom_02.mp4` (`reserved_holdout`) and `friend_full_house_01.mp4` (`multi_room_experimental`) remain locked pending explicit authorization.

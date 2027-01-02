# Walk2World Engine V3.0 Alpha 3 — Conservative Profile Rehearsal

**Profile**: `conservative` (`W=12`, `O=4`, `stride=8`, `T4` headroom `2.02–2.40 GiB`)  
**Machine-readable results**: `outputs/engine_v3_0_alpha3_20270102/conservative_rehearsals.json`

Tested end-to-end through `generate_synthetic_multi_window_run()` → `reconstruct_house_from_windows()` (ZERO fixture poses in reconstruction!):

| Unique Frames | Expected Windows | Actual Behavior |
| ---: | ---: | --- |
| `52` | `6` | `direct_fixture_poses_used=False`, `automatic_alignment_complete=True`, `glb_valid=True`, `inferred_rooms=3` |
| `60` | `7` | `direct_fixture_poses_used=False`, `automatic_alignment_complete=True`, `glb_valid=True`, `inferred_rooms=3` |
| `64` | `8` | `direct_fixture_poses_used=False`, `automatic_alignment_complete=True`, `glb_valid=True`, `inferred_rooms=3` |
| `68` | `8` | `direct_fixture_poses_used=False`, `automatic_alignment_complete=True`, `glb_valid=True`, `inferred_rooms=3` |

Missing final window (`missing_final_window=True`) honestly reports `all_required_windows_integrated=False` and `automatic_alignment_complete=False`.

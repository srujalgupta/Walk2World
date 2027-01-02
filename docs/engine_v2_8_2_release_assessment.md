# Walk2World Engine V2.8.2 — Release Assessment & Next Steps

**Date**: 2027-01-02  
**Engine**: Opt-in `relation_policy="v2_8_2_clean"` (`engine_version="2.8.2"`)  
**Recommendation**: **READY as Opt-In Experimental Freeze Candidate** (preserves Legacy, `v2_6_5_rc1` @ `ae432ef`, V2.8.0 @ `64fd3f7`, and V2.8.1 @ `d4d6390` unchanged).

## 1. Key Verified Outcomes

1. **Zero regressions across all 4 authorized rooms** (`room_01`, `room_02`, `friend_bedroom_01`, `friend_bedroom_02`), **`0/0/0/0`** cold/warm manifest diffs (`w2w_tex_cache_v2`), and **`41.81 s`** combined warm runtime (`−41.2%` vs. cold `71.14 s`).
2. **Performance regression resolved scientifically**: controlled fresh-subprocess alternating profiling (`20` trials) proved the V2.8.0 → V2.8.1 gap was transient OS contention (`50.043 s` vs `50.585 s`, **`+1.1%`**; `friend_bedroom_02` actually **`−3.3%` faster**).
3. **Doorway obstruction bug fixed (`BUG-V282-01/02`)**: post-demotion audit strictly separates confirmed doors from ambiguous/rejected openings (`friend_bedroom_01` `cDoor: 1 → 0, aInt=1`; `friend_bedroom_02` `cDoor: 2 → 1, aInt=1`), adds dual swing hypotheses, passage width clearance, and grid BFS reachability (`room_02` `1.0000`).
4. **Prior-inflated sliver merge (`merge_sliver_counter_in_cabinet_v282()`)**: merged `3 cm`-tall `Counter_02` inside `Cabinet_01` (`merged_aliases: ["Counter_02"]`), eliminating the final overlap on `friend_bedroom_02` (**`0.77365 → 0.00000 m³`**, `−100.0%` vs V2.6.5; common `n=60` **`0.4709 → 0.5780`, `+10.71 pp`**; LOCO `without_appliance` **`+2.261 pp`**).
5. **Curtain threshold boundary validated across all 21 pairs in 4 rooms**: cleanly rejects only `friend_bedroom_02` `Wardrobe_01` (`3` frames at `IoU >= 0.974`, `curtain > storage`), zero false rejections on `room_01`, `room_02`, `friend_bedroom_01`, or genuine cabinets.
6. **Hardened lifecycle & synthetic V3.0 readiness**: Windows NTFS junction/reparse-point guards + PID checks in `tools/temp_lifecycle.py`; **`10/10`** synthetic V3.0 multi-room scenarios verified (`docs/engine_v3_0_synthetic_readiness.md`, zero access to `friend_full_house_01.mp4`).
7. **Full regression suite (`outputs/test_suite_x3mbp1o0/receipt.json`, exit `0`)**: **`407 passed, 2 skipped` Python**, **`23/23` Node**, **`6/6` strict GLB exports**.

## 2. Honest Remaining Limitations

- **`friend_bedroom_02` is post-blind development data** (never claimed as blind generalization accuracy).
- **Physical accuracy**: Mode A scale remains statistical (`6.9%–12.0%` `1σ`; `room_01` `low` confidence); zero external tape measurements exist for `room_02`, `friend_bedroom_01`, or `friend_bedroom_02`.
- **Remaining geometry items**: `room_01` `Appliance_01` corner clip (`0.1935 m`, `0.02979 m³`) and `Door_02 × Desk_01`; `friend_bedroom_01` zero-shared-frame `Cabinet_02 × Cabinet_04` (`0.15218 m³`); `friend_bedroom_02` `Desk_02` corridor pinch (`reachable_ratio=0.4795`) and conservative bed length (`1.226 × 1.286 m`).
- **Unity Editor runtime**: not installed on host (`pending`).
- **Missing real-world V3.0 validation**: real continuous multi-room video (`friend_full_house_01.mp4`) stays locked pending explicit user authorization.

## 3. Experimental Freeze & Next Step

Freezing V2.8.2 (`relation_policy="v2_8_2_clean"`) as the recommended single-room baseline candidate is justified. Real Engine V3.0 development is technically ready at the synthetic foundation level, pending explicit user authorization for `friend_full_house_01.mp4` and GPU allocation (plus future pose-graph loop closure & multi-room GLB baking).

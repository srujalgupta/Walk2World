# Walk2World Engine V2.8.1 — Release Readiness Assessment

**Date**: 2027-01-02  
**Engine**: Opt-in `relation_policy="v2_8_1_clean"` (`engine_version="2.8.1"`)  
**Recommendation**: **READY as Opt-In Experimental Release Candidate** (preserves Legacy, `v2_6_5_rc1` @ `ae432ef`, and V2.8.0 @ `64fd3f7` unchanged)

## 1. What Engine V2.8.1 Achieved Across All 4 Authorized Rooms

1. **Concave wall-face clamping fixed a genuine multi-view completion bug** (`src/object_completion.py`): clamping against the true concave `safe_poly` instead of `poly.bounds` eliminated `Desk_01`'s `0.33 m` protrusion through `Wall_05` (`friend_bedroom_02` penetrating props **`2 → 0`**, outside volume **`0.1345 → 0.0000 m³`**), preserved `0` penetrations on `room_02` and `friend_bedroom_01`, and improved `room_01` `bed` IoU (`0.7341 → 0.7422`, lifting overall `room_01` matched IoU **`0.5385 → 0.5402`**, `0` regressions).
2. **Curtain/blinds vs. low-confidence storage rejection** (`src/semantic_classification.py`): eliminated phantom `Wardrobe_01` (dominated at `IoU >= 0.85` on `>= 2` frames by `curtain`/`blinds`), cutting `friend_bedroom_02` overlap volume **`0.28917 → 0.12540 m³`** (**`−83.8%`** vs V2.6.5 `0.77365 m³`, **`−56.6%`** vs V2.8.0).
3. **Post-thinning monitor subtype ordering fixed** (`apply_monitor_subtype_post_thin_v281()`): `friend_bedroom_02` `Tv_01` (`0.38 × 0.258 × 0.044 m`, `y=0.928 m`) is now accurately tagged `semantic_subtype="monitor"`, `display_name="Monitor"`, `stylized_asset_hint="monitor"`.
4. **Honest geometry & containment diagnostics added**: `src/collision_severity.py` (relationship-independent severity grades + `multi_component_storage_candidate`), `src/room_containment.py` (wall penetration + doorway swing obstruction), and `tools/temp_lifecycle.py` (read-only audit + `disposable_scratch_dir`).
5. **Non-trivial generalization check (not just AC!)**: on `friend_bedroom_02`, leave-one-category-out **`without_appliance` (`n=53`) improved `0.4946 → 0.5130 (+1.835 pp)`**, while all other LOCO slices improved `+8.556 pp` to `+12.583 pp`.
6. **Zero cache regression**: `4/4` rooms recorded **`0` cold/warm manifest diffs** under `w2w_tex_cache_v2` (`−25.3%` to `−46.6%` warm wall speedup; texture stage `9.5–14.5×` faster).
7. **Verification**: fresh single-run suite (`outputs/test_suite_18x6a265/receipt.json`, exit `0`) passed **`399 passed, 2 skipped` Python**, **`23/23` Node**, **`6/6` strict GLB exports**, **`4/4` healthy inference caches**, and **`25/25` unique Studio PNGs** (`0` console errors, `0` failed requests, `0` HTTP 400+).

## 2. Known Remaining Limitations (Not Hidden)

- **`friend_bedroom_02` is post-blind development data**: V2.8.1 improvements on it must never be reported as independent blind generalization accuracy.
- **Physical-validity vs. box-IoU trade-off**: concave clamping lowered `friend_bedroom_02` matched IoU slightly vs. unclamped `v2_8_1_curt` (`0.5546 → 0.5469`, `−0.77 pp`) in exchange for `0` wall penetrations and `0.0000 m³` outside volume.
- **Residual overlaps & penetrations**:
  - `room_01`: `Appliance_01` still penetrates right corner alcove (`0.1935 m`, `0.02979 m³`); `Door_02` swing overlaps `Desk_01` (`0.1506 m²`).
  - `friend_bedroom_01`: `Cabinet_02 × Cabinet_04` (`0.15218 m³`) and chair-adjacent cabinet overlaps (`total=0.27197 m³`) remain open.
  - `friend_bedroom_02`: `Cabinet_01 × Counter_02` (`0.12540 m³`, shrine base+upper unit) remains honestly flagged `multi_component_storage_candidate=true`; `Desk_02` / `Counter_02` have low matched IoU (`0.1361` / `0.1474`).
- **Bed-length truncation & monocular scale uncertainty**: Mode A statistical scale remains `±6.9%` to `±12.0%` `1σ` (`room_01` `low` confidence); visible-surface beds stay conservatively bounded (`friend_bedroom_02`: `1.226 × 1.286 m`).
- **Unity Editor runtime verification**: remains pending (not executed in this CPU-only session).
- **CI confirmation**: post-push GitHub Actions CI result for the V2.8.1 commit(s) is captured separately in `github_ci_evidence.json` inside the private review package after push.

## 3. Recommended Next Step

Inspect the V2.8.1 private review packages (`outputs/review/engine_v2_8_1_lightweight_review.zip` and `outputs/review/engine_v2_8_1_complete_review/`). Keep **`friend_full_house_01.mp4` strictly locked** until the user explicitly authorizes an experimental Engine V3.0 multi-room run.

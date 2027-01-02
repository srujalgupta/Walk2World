# Engine V2.8 — Release Assessment & Readiness

## 1. Qualification Decision

- **Engine V2.8.0 (`relation_policy="v2_8_clean"`)**: **QUALIFIED as an opt-in experimental release candidate** for continued development and future unseen single-room / V3.0 multi-room testing.
- **Not yet declared "production-ready"** because:
  1. Single-room `friend_bedroom_02` is now post-blind development data; no new independent single-room blind recording has been run after V2.8 changes.
  2. Minor known gaps remain (split home shrine `Cabinet_01 × Counter_02`, corridor `Desk_02`, `Bed_01` truncation, curtained-window recovery, `monitor` subtype ordering relative to thin-geometry adjustment).
  3. Unity 6 Editor runtime verification has not been executed in this CPU-only environment.

## 2. Should `friend_full_house_01.mp4` Be Unlocked for V3.0?

- **`friend_full_house_01.mp4` remains STRICTLY LOCKED** — do **not** unlock or inspect it automatically.
- **Technical readiness assessment**: the core single-room engine (cache parity `0/0/0/0` diffs, non-circular semantic validation, elevation outlier pruning, contained duplicate merging, hinged/sliding wardrobe & framed-art opening gating, exact+frustum floor visibility accounting, and zero regressions on all 3 prior rooms) is **technically strong enough to justify beginning experimental Engine V3.0 multi-room development** *whenever the user explicitly authorizes* unlocking `friend_full_house_01.mp4` and allocating a single free-tier Colab T4 session.

## 3. Recommended Next Cycle (Before or Alongside V3.0)

1. Move the `monitor` subtype check after `apply_thin_physical_geometry_v263()`.
2. Add multi-component stacked-storage classification for base+upper furniture units (`Cabinet_01 × Counter_02` home shrine).
3. Add narrow-corridor doorway-jamb sliver guard (`Desk_02`).
4. Add curtain-anchored window hypothesis review and depth-completion investigation for truncated beds (`Bed_01`).
5. Preserve frozen `v2_6_5_rc1` (`ae432ef`) and Stage B quarantine untouched until user directs otherwise.

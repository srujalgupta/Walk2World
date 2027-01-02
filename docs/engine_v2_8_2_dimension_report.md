# Walk2World Engine V2.8.2 — Physical Scale, Room Boundary & Bed Dimension Report

**Date**: 2027-01-02  
**Isolation**: Mode A uses statistical priors only. **Zero private tape measurements enter Mode A or appear in this public document.** Local-only `room_01` comparison is saved strictly in gitignored `outputs/engine_v2_8_2_20270102/physical_dimension_comparison.json`. No independent physical measurements exist for `room_02`, `friend_bedroom_01`, or `friend_bedroom_02`, so physical accuracy is **not** claimed for them.

## 1. Mode A Statistical Scale Uncertainty (Not Ground-Truth Error!)

| Room | `scale_meters_per_unit` | Confidence | Cues | Outlier Cues | `uncertainty_rel_1sigma` | 90% CI |
| --- | ---: | --- | ---: | --- | ---: | --- |
| `room_01` | `4.0160` | `low` | `5` | `[]` | `12.02%` | `[3.2220, 4.8101]` |
| `room_02` | `4.3182` | `medium` | `6` | `[]` | `7.52%` | `[3.7840, 4.8525]` |
| `friend_bedroom_01` | `2.8069` | `medium` | `6` | `["door_2"]` | `8.30%` | `[2.4235, 3.1902]` |
| `friend_bedroom_02` | `2.9241` | `medium` | `5` | `[]` | `6.90%` | `[2.5924, 3.2558]` |

All four rooms preserve identical right-handed `+Y`-up transformation semantics (`p_metric = (p_raw @ r_total.T - [0, floor_y_raw, 0]) * scale`) with aspect-preserving `pad` preprocessing into `518×518`. Monocular smartphone footage retains inherent absolute-scale ambiguity unless calibrated via optional Mode B (single reference) or Mode C (multi-reference) inputs.

## 2. Room Boundary Hypothesis Audit (`room_01` 6-Wall vs. 4-Wall)

- `room_01` remains fitted as **`6` walls (`14.8516 m²`, spans `3.279 × 5.534 m`, ceiling `2.496 m`)** under Mode A automatic reconstruction.
- The 4-wall pruning hypothesis remains **abstained** (insufficient score margin `0.1039 < 0.25` and higher aspect-ratio distortion than the bounding spans), preserving genuine L-shaped layouts on `room_02` (`22.9862 m²`) and `friend_bedroom_02` (`9.8539 m²`).
- Walk2World deliberately does **not** force bedrooms into rectangles.

## 3. Stage-by-Stage Bed Dimension Trace (`bed_dimension_trace.json`)

| Room | Observed Extent (W×H×D m) | Provisional W×H×D (m) | Final W×H×D (m) | Supporting Frames | Clipped Frames | Inter-View Rel. Uncert. (XYZ) |
| --- | --- | --- | --- | ---: | ---: | --- |
| `room_01` | `1.292 × 0.547 × 1.313` | `1.292 × 0.613 × 1.313` | **`1.497 × 0.613 × 1.620`** | `7` | `6` | `[0.150, 0.164, 0.332]` |
| `friend_bedroom_01` | `1.904 × 0.583 × 1.161` | — | **`2.001 × 0.583 × 1.618`** | `11` | — | see JSON |
| `friend_bedroom_02` | `1.088 × 0.550 × 1.158` | — | **`1.226 × 0.550 × 1.286`** | `11` | — | see JSON |

Root cause of persistent bed truncation:

- On `room_01`, **`6` of `7` supporting frames were border-clipped** (`clipped_edges: 1..3`), with `z` inter-view uncertainty of **`33.2%`**. Multi-view `p15/p85` envelope completion recovered `+0.205 m` in width and `+0.307 m` in length from partial views.
- On `friend_bedroom_02`, the camera sees a limited mattress span (`1.088 × 1.158 m`), and multi-view completion extends conservatively to `1.226 × 1.286 m`.
- **Policy choice**: Walk2World refuses to hallucinate unseen mattress extent using hardcoded standard bed sizes (`1.90 m` / `2.00 m`). True recovery of unseen bed length requires wider capture coverage or optional human-assisted editing in Studio.

## 4. Mode A / B / C Separation

- Mode A (Automatic): statistical fusion only; zero private measurements.
- Mode B / C (Assisted / Precision): unchanged and strictly separated from Mode A outputs.

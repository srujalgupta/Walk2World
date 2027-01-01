# Spatial Distortion Analysis (Engine V2.6.5)

Source artifact: `outputs/engine_v2_6_5_20261226/spatial_distortion_analysis.json`.

## 1. Plane, Camera Height & Span Measurements

| Metric | `room_01` | `room_02` | `friend_bedroom_01` |
|---|---:|---:|---:|
| Floor plane RMS / P95 (m) | `0.0638` / `0.1038` | `0.0424` / `0.0997` | `0.0544` / `0.0981` |
| Residual floor tilt | `0.683°` | `0.177°` | `0.387°` |
| Ceiling plane RMS / P95 (m) | `0.0641` / `0.1122` | `0.0969` / `0.1638` | `0.0592` / `0.1162` |
| Residual ceiling tilt | `0.531°` | `1.005°` | `1.310°` |
| Camera height min–max (m) | `1.498–1.718` | `1.786–1.890` | `1.514–1.647` |
| Camera height span / std (m) | `0.219` / `0.062` | `0.104` / `0.026` | `0.133` / `0.041` |
| Wall corner angles | 6 × `90.0°` | 6 × `90.0°` | 4 × `90.0°` |
| World-point X / Y / Z span (m) | `3.388 / 2.273 / 6.346` | `5.012 / 2.664 / 3.995` | `3.910 / 2.606 / 5.247` |
| `fx / fy` (non-square warning) | `1.0005` (`false`) | `1.0024` (`false`) | `0.9963` (`false`) |

## 2. Interpretation

- **No plane bending or severe gravity drift**: residual floor tilt is `0.177°–0.683°` and residual ceiling tilt is `0.531°–1.310°`, with floor RMS residuals of `4.2–6.4 cm`.
- **Stable camera height**: std is `2.6–6.2 cm` across handheld walking trajectories, confirming low trajectory vertical drift.
- **No arbitrary anisotropic scaling applied**: because cached `vggt_out.npz` lacks a separate `depth` tensor and multi-view cues do not prove a systematic horizontal-vs-vertical distortion factor independent of scene layout, V2.6.5 intentionally does **not** inject private-measurement-derived X/Y/Z scaling.
- **Primary remaining error source**: global metric-scale prior uncertainty + monocular depth foreshortening / room-shape ambiguity (e.g., `room_01` raw world-point Y span is `2.273 m`, compressed relative to horizontal Z span `6.346 m`). Testing on the reserved blind recording (`friend_bedroom_02.mp4`) is the right next check before considering heavier CPU joint bundle adjustment.

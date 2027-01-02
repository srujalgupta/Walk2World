# Walk2World Engine V3.0 Alpha 2 — Realistic House Texture Baking

**Modules**: `src/house_textures.py`, `src/house_exporter.py` (`mode="video_derived"`)

## 1. Evidence Guards & Dual-Sided Shared Walls

- `score_texture_view_candidate()` scores viewing angle, distance, visible area, sharpness, exposure, occlusion, and depth consistency; hard-rejects mirror contamination (`>=25%`), foreign furniture/door mask bleed (`>=20%`), extreme grazing (`>72°`), and heavy occlusion (`>65%`).
- `load_room_texture_bundle()` loads genuine cached PBR textures strictly from the owning room — **never borrows textures from unrelated rooms**. Missing entries receive explicit `neutral_fallback_no_evidence` provenance.
- `build_dual_sided_wall_faces()` emits two opposite-facing single-sided face quads separated strictly by wall thickness (`dot(n_a, n_b) < -0.99`), eliminating coplanar Z-fighting while displaying distinct Room A / Room B finishes.

## 2. Export Comparison (`synthetic_connected_from_cached_rooms`: `room_01` + `room_02`)

| Mode | GLB Size | Embedded Images | Materials | Video-Derived Refs | Fallback Refs | Dual Faces | Reload Valid |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `greybox` | `11,604 B` | `0` | `8` | `0` | `0` | `0` | `True` |
| `textured` (procedural) | `26,532 B` | `8` | `8` | `0` | `0` | `0` | `True` |
| **`video_derived`** | **`3,951,708 B`** | **`30`** | **`13`** | **`31`** | **`0`** | `0` | **`True`** |
| **`dual_solid_video_derived`** | **`3,949,060 B`** | — | — | — | — | **`2`** | **`True`** |

All exports labeled clearly as `synthetic_connected_from_cached_rooms` (never presented as a genuinely connected real house).

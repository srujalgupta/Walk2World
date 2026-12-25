# Reconstruction Engine V2.2 — Engineering Report

> Public-safe report. Zero private ground-truth measurements are included. All Engine V2.2 algorithms remain **opt-in**; legacy defaults are strictly preserved.

## 1. Confirmed Visual Defects & Root Causes Resolved

1. **Studio showed older archived reconstructions by default**:
   - `Room 1` (`phase0`) loaded the archived `outputs/phase0/` room (`9.94 m²`, `4` walls, `2D/1W/5P`, `scale=3.6588`).
   - `Room 2 (Kitchen)` loaded the archived `outputs/room_02/` room (`19.62 m²`, `6` walls, `1D/1W/17P`, `scale=4.0322`).
   - **Fix**: added a live **Reconstruction Version Selector** (`#engineVersionSelect`) and explicit **Engine Version Badge** (`#versionBadge`) in `viewer/index.html`, keeping archived presets intact while auto-discovering Engine V2.2 exports under `outputs/engine_v2_2_20261225/`. Also fixed stale browser GLB disk-cache mismatch (`fetch(..., {cache: "no-store"})` in commit `09afab0`).
2. **Kitchen overlapping upper cupboards (`Cabinet_03 × Cabinet_06`, `IoU=0.611..0.637`, `cont=0.779..0.802`, `v_ov=0.468..0.500 m`)**:
   - Root cause: elevated wall-mounted storage clusters shifted slightly before wall attachment and missed the strict cross-category `min_iou=0.78` merge threshold.
   - **Fix**: added `analyze_upper_cabinet_duplicates` and `merge_confirmed_duplicates(..., include_upper_cabinets=True)` in `src/object_relations.py`, wired under opt-in `relation_policy="v2_2_clean"` in `src/scene_reconstructor.py`. Preserves merged observations inside `alternative_semantic_labels`.
3. **Fragmented kitchen countertop gap under window (`Counter_02` vs `Counter_03`)**:
   - Root cause: collinear wall-hugging slab runs separated by a small dropout gap (`<= 0.72 m`) with matching height remained split, exposing a hollow rack in the gap.
   - **Fix**: added `_connect_collinear_counters` under `relation_policy="v2_2_clean"`, unifying collinear counter runs while preserving separate islands, opposite walls, and wide walkways.
4. **Bedroom cross-category duplicate (`Desk_01 × Counter_01`, `IoU=0.8995`, `frame_overlap=1.000`)**:
   - **Fix**: automatically merged losslessly under `relation_policy="v2_2_clean"` (`8 → 7` props).
5. **Excessively glossy speckled granite countertop & flat lighting**:
   - Root cause: `src/texture_extractor.py::synthesize_pbr_maps` computed `rough_g = r_center - 0.25 * (gray - mean(gray))` clamped down to `32/255 = 0.125`, turning bright white mineral flecks into mirror-glossy specular fireflies.
   - **Fix**: smoothed luminance (`sigma=2.0`) before roughness modulation, enforced per-surface physical roughness bands (`counter`/`stone`: `0.48..0.77`, `wall`: `0.78..0.96`, `fabric`: `0.84..0.98`, `wood`: `0.54..0.81`), reduced Sobel normal strength on speckled surfaces, and assigned category-specific `surface_kind` tags. Upgraded Studio lighting (`environmentIntensity=0.50`, `2048×2048` `PCFSoftShadowMap`, `radius=2.5`, `exposure=0.96`).
6. **Studio selection dropdown & incompatible save recovery**:
   - Moved `#templates` (`Add Copy from Room`) into its own clearly labeled subsection below the inspector so template selection never sits above the selected object readout.
   - Backed up incompatible `localStorage` project data to `:incompatible_backup`, surfaced the exact reason, and exposed a **Download Incompatible Save** button instead of silently discarding edits.

## 2. Quantitative Before-and-After Results (Cached Real T4 Predictions, Mode A)

| Room | Version | Area (m²) | Walls / Doors / Wins / Props | Total Overlaps | Problematic Overlaps | Reprojection Matches / Mean IoU |
| --- | --- | ---: | --- | ---: | ---: | --- |
| `room_02` Kitchen | Archived (`room_02`) | 19.6225 | 6 / 1 / 1 / 17 | 7 | 2 | unmeasured |
| `room_02` Kitchen | Engine V2.1 | 22.9862 | 6 / 1 / 1 / 17 | 7 | 1 | unmeasured |
| **`room_02` Kitchen** | **Engine V2.2** | **22.9862** | **6 / 1 / 1 / 14** | **4** | **`0`** | **`44` / `0.3968`** (center err `5.72%`) |
| `room_01` Bedroom | Engine V2.1 | 14.8516 | 6 / 2 / 0 / 8 | 4 | 4 | unmeasured |
| **`room_01` Bedroom** | **Engine V2.2** | **14.8516** | **6 / 2 / 0 / 7** | **3** | **3** | **`5` / `0.3746`** (center err `9.13%`) |

All 4 remaining kitchen overlaps are classified as legitimate `supported_appliance` contacts (0 duplicates, 0 physical collisions). Remaining bedroom overlaps are the 3 mirror-adjacent corner items (`Appliance_01`, `Refrigerator_01`, `Wardrobe_01`), kept flagged transparently for human review.

## 3. Multi-View Reprojection & Entrance-Relative Orientation

- **`src/reprojection.py`**: projects reconstructed 3D walls, doors, windows, and props back into source camera frames using exact alignment transforms (`r_total`, `floor_y_raw`, `scale_meters_per_unit`), extrinsics, intrinsics, and preprocess mapping (`crop`/`pad`/`stretch`).
- **`src/object_relations.py::audit_entrance_orientation`**: computes doorway inward normal and right-handed left/right vectors so kitchen layouts can be independently validated from the entry view without hardcoding orientation.

## 4. Visual Review & Verification

- Interactive local review package (`outputs/engine_v2_2_review_package_20261225`, gitignored): `34` checksummed files including `START_REVIEW.bat`, `README.txt`, Greybox/Realistic/Stylized GLBs, overlap/support/orientation/reprojection JSON audits, and `review_lightweight.zip` (`218.0 KB`).
- Real WebGL Studio screenshots visually confirmed: overlapping kitchen upper cupboard removed, continuous granite slab unified, blinding specular speckles eliminated, version badge & selector live, `0` console errors, `0` failed requests.
- Unity 6 Editor remains unavailable locally (static checks only; no runtime claim).
- Metric depth foundation models remain disabled pending authorization; zero weights downloaded.

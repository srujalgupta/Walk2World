# Generalization Audit (Engine V2.6.5)

## 1. Zero Room-Specific Hardcoding Verification

All Engine V2.6.5 changes are general geometric/rendering improvements applicable to any indoor walkthrough video:

| Component | Module | General Mechanism | Hardcoded Room/House Logic? |
|---|---|---|---|
| Boundary deduplication | `src/boundary_hypotheses.py` | `_canonical_poly_key` (topology repair, collinear simplification, CCW winding, `2 cm` rounding, cyclic vertex rotation) | None |
| Boundary abstention | `src/boundary_hypotheses.py` | Retains `current_fitted` when score margin `< min_margin_to_override` (`0.25`) | None (no wall-count or target-area bias) |
| Actual floor visibility | `src/floor_visibility.py` | 2D planar raycasting from camera centers against wall segments and floor-contact (`elevation_m <= 0.15 m`) furniture footprints | None |
| Counter roughness streak fix | `src/asset_library.py`, `src/room_builder.py` | Optional `disable_roughness_map=True` + `roughnessFactor=0.62` on stylized `counter_stone` dielectric PBR material (CC0 files untouched) | None |
| Top-k camera candidates | `viewer/editor.mjs`, `viewer/index.html` | `selectTopCameraCandidates` ranks interior grid points with existing clearance/sightline/diversity scoring and `0.55 m` spatial separation | None |
| Studio preset cache fix | `viewer/index.html` | Reloads manifest when `url !== activeManifestUrl` even if `roomKey === activeRoomKey` | None |

## 2. Three-Room Validation Scope & Honesty

- **Authorized development rooms**: `room_01` (original bedroom), `room_02` (original kitchen), `friend_bedroom_01` (external development bedroom).
- **Strictly untouched held-out recordings**: `friend_bedroom_02.mp4` (reserved for blind V2.7 single-room validation) and `friend_full_house_01.mp4` (reserved for experimental V3.0 multi-room reconstruction).
- **Mode separation**: Automatic Mode A predictions are hashed and frozen before any private local measurement comparison; zero private measurements enter production code or tracked Git docs.
- **Stop-tuning recommendation**: Camera forensics confirm `fx/fy ∈ [0.9963, 1.0024]`, centered principal points `(259.0, 259.0)`, proper rotations (`det(R)=1.0`), and low floor/ceiling tilt (`0.18°–1.31°`). Remaining `room_01` scale/aspect error comes from monocular VGGT `world_points` geometry — not pipeline bugs — so further tuning on these 3 rooms risks overfitting.

# Public Dataset Integration Guide (Phase 8)

> No large datasets are downloaded automatically, and no external agreements
> are accepted automatically. See `docs/public_datasets_evaluation.md` for
> verified official licensing and access requirements.

## Implemented Local-Folder Adapters (`src/evaluation/real_dataset_adapters.py`)

### 1. ARKitScenes (`ARKitScenesAdapter`)
Reads locally downloaded ARKitScenes scene folders:
- `load_rgb_inputs_only()` → ONLY `lowres_wide/*.png|jpg` + optional
  `lowres_wide_intrinsics/*.pincam` for Mode A video-only reconstruction.
- `load_ground_truth()` → isolated `lowres_wide.traj`, `lowres_depth/*.png`,
  and `*_3dod_annotation.json` oriented 3D bounding boxes converted from Z-up to
  Walk2World's meter-scale right-handed +Y-up frame.

### 2. Structured3D (`Structured3DAdapter`)
Reads locally downloaded Structured3D scene folders:
- `load_rgb_inputs_only()` → ONLY `rgb_rawlight.png` perspective/pano images.
- `load_ground_truth()` → parses `annotation_3d.json` (millimeters, Z-up) into
  Walk2World meters (+Y-up): `floor_polygon_xz`, `room` (`length_m`, `width_m`,
  `area_m2`, `ceiling_height_m`), and `openings` (doors & windows).

## Strict Input Isolation Rule

- Never pass `load_ground_truth()` outputs into Mode A reconstruction.
- Keep all downloaded dataset assets outside Git.
- Record dataset name, scene IDs, split (`held_out_unseen`), and
  `evaluation_kind` (`real_end_to_end_video` or `cached_prediction`) in
  `BENCHMARK_REPORT.md`.

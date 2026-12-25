"""Production-path synthetic point-cloud benchmark (Phase 3).

Unlike simulated error perturbation, this module synthesizes actual 3D point
clouds (`vggt_out.npz`), semantic masks (`masks.npz`), and detections
(`detections.json`), then executes the REAL `reconstruct_scene(...)` pipeline
end-to-end and compares outputs against known ground truth.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from src.artifact_io import atomic_json
from src.evaluation.metrics import evaluate_scene
from src.scene_reconstructor import reconstruct_scene


def _grid_points_xz(x0: float, x1: float, z0: float, z1: float, y: float, nx: int = 24, nz: int = 24) -> np.ndarray:
    gx, gz = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(z0, z1, nz))
    return np.column_stack([gx.ravel(), np.full(gx.size, y), gz.ravel()]).astype(np.float32)


def _wall_points(p0: tuple[float, float], p1: tuple[float, float], y0: float, y1: float, nu: int = 24, ny: int = 16) -> np.ndarray:
    ts = np.linspace(0.0, 1.0, nu)
    ys = np.linspace(y0, y1, ny)
    tt, yy = np.meshgrid(ts, ys)
    xs = p0[0] + tt * (p1[0] - p0[0])
    zs = p0[1] + tt * (p1[1] - p0[1])
    return np.column_stack([xs.ravel(), yy.ravel(), zs.ravel()]).astype(np.float32)


def _box_surface_points(cx: float, cy: float, cz: float, w: float, h: float, d: float, n_side: int = 10) -> np.ndarray:
    x0, x1 = cx - w / 2, cx + w / 2
    y0, y1 = cy - h / 2, cy + h / 2
    z0, z1 = cz - d / 2, cz + d / 2
    top = _grid_points_xz(x0, x1, z0, z1, y1, n_side, n_side)
    front = _wall_points((x0, z1), (x1, z1), y0, y1, n_side, n_side)
    back = _wall_points((x0, z0), (x1, z0), y0, y1, n_side, n_side)
    left = _wall_points((x0, z0), (x0, z1), y0, y1, n_side, n_side)
    right = _wall_points((x1, z0), (x1, z1), y0, y1, n_side, n_side)
    return np.vstack([top, front, back, left, right]).astype(np.float32)


def build_synthetic_capture_dir(
    out_dir: Path,
    *,
    width_m: float = 4.0,
    length_m: float = 3.2,
    height_m: float = 2.75,
    raw_scale: float = 0.25,
    depth_noise_m: float = 0.015,
    tilted_ceiling_obs: bool = False,
    dense_closeup_bias_prop: bool = False,
    include_outlier_cam: bool = False,
    seed: int = 42,
) -> tuple[Path, dict[str, Any]]:
    """Create minimal valid `vggt_out.npz`, `masks.npz`, `detections.json` for `reconstruct_scene`."""
    rng = np.random.default_rng(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    h_img, w_img = 128, 128
    # Build 4 frames covering floor, ceiling, 4 walls, door, and bed/table
    world_pts = np.zeros((4, h_img, w_img, 3), dtype=np.float32)
    world_conf = np.full((4, h_img, w_img), 2.0, dtype=np.float32)
    extrinsic = np.zeros((4, 3, 4), dtype=np.float64)
    cam_positions = [
        [0.35 * width_m, 1.45, 0.35 * length_m],
        [0.65 * width_m, 1.45, 0.35 * length_m],
        [0.65 * width_m, 1.45, 0.65 * length_m],
        [0.35 * width_m, 1.45, 0.65 * length_m],
    ]
    if include_outlier_cam:
        cam_positions[3] = [width_m + 3.2, 1.45, length_m + 2.8]
    for fi, cp in enumerate(cam_positions):
        # OpenCV world->cam with R = diag(1, -1, 1) so -Y_cam points to +Y_world
        R = np.diag([1.0, -1.0, 1.0])
        c_raw = np.array(cp, dtype=np.float64) * raw_scale
        extrinsic[fi, :3, :3] = R
        extrinsic[fi, :3, 3] = -R @ c_raw

    floor_p = _grid_points_xz(0.0, width_m, 0.0, length_m, 0.0, 26, 26)
    ceil_p = _grid_points_xz(0.0, width_m, 0.0, length_m, height_m, 26, 26)
    ceil_tilted = ceil_p.copy()
    if tilted_ceiling_obs:
        # Simulate perspective/wall-bleed downward tilt in early frames
        ceil_tilted[:, 1] -= np.linspace(0.0, 0.65, len(ceil_tilted))

    w_n = _wall_points((0.0, length_m), (width_m, length_m), 0.0, height_m, 24, 16)
    w_s = _wall_points((0.0, 0.0), (width_m, 0.0), 0.0, height_m, 24, 16)
    w_e = _wall_points((width_m, 0.0), (width_m, length_m), 0.0, height_m, 24, 16)
    w_w = _wall_points((0.0, 0.0), (0.0, length_m), 0.0, height_m, 24, 16)

    door_p = _wall_points((0.6, length_m - 0.01), (1.45, length_m - 0.01), 0.0, 2.05, 18, 28)

    # Full bed (1.6m x 0.6m x 2.0m) + optional half-bed dense close-up frame bias
    bed_full = _box_surface_points(width_m - 1.1, 0.30, 1.25, 1.60, 0.60, 2.00, 12)
    bed_partial = _box_surface_points(width_m - 1.1, 0.30, 0.65, 1.50, 0.58, 0.72, 22)

    masks_dict: dict[str, np.ndarray] = {}
    dets_dict: dict[str, list[dict[str, Any]]] = {}

    def pack_region(fi: int, mask_arr: np.ndarray, row0: int, row1: int, col0: int, col1: int, pts_m: np.ndarray, label: str, score: float, box: list[float]):
        n_slot = (row1 - row0) * (col1 - col0)
        sel = pts_m[np.linspace(0, len(pts_m) - 1, n_slot, dtype=int)].copy()
        sel += rng.normal(0.0, depth_noise_m, sel.shape).astype(np.float32)
        world_pts[fi, row0:row1, col0:col1] = (sel * raw_scale).reshape(row1 - row0, col1 - col0, 3)
        m = np.zeros((h_img, w_img), dtype=bool)
        m[row0:row1, col0:col1] = True
        mask_arr.append(m)
        return {"label": label, "score": score, "box_xyxy": box}

    wall_sets = [w_n, w_s, w_e, w_w]
    for fi in range(4):
        m_list: list[np.ndarray] = []
        d_list: list[dict[str, Any]] = []
        d_list.append(pack_region(fi, m_list, 0, 24, 0, 64, floor_p, "floor", 0.92, [0, 0, 64, 24]))
        c_pts = ceil_tilted if (tilted_ceiling_obs and fi < 2) else ceil_p
        d_list.append(pack_region(fi, m_list, 0, 24, 64, 128, c_pts, "ceiling", 0.88, [64, 0, 128, 24]))
        d_list.append(pack_region(fi, m_list, 24, 56, 0, 64, wall_sets[fi], "wall", 0.90, [0, 24, 64, 56]))
        if fi in (0, 1):
            d_list.append(pack_region(fi, m_list, 24, 80, 64, 100, door_p, "door", 0.86, [64, 24, 100, 80]))
        if dense_closeup_bias_prop and fi == 3:
            # One dense close-up seeing only the front end of the bed (2x more pixels!)
            d_list.append(pack_region(fi, m_list, 56, 128, 0, 96, bed_partial, "bed", 0.72, [0, 56, 96, 128]))
        elif dense_closeup_bias_prop and fi == 2:
            d_list.append(pack_region(fi, m_list, 56, 110, 0, 64, bed_partial, "bed", 0.70, [0, 56, 64, 110]))
        else:
            d_list.append(pack_region(fi, m_list, 56, 88, 0, 48, bed_full, "bed", 0.82, [0, 56, 48, 88]))
        masks_dict[f"frame_{fi:03d}"] = np.stack(m_list, axis=0)
        dets_dict[f"frame_{fi:03d}.jpg"] = d_list

    np.savez(out_dir / "vggt_out.npz", world_points=world_pts, world_conf=world_conf, extrinsic=extrinsic, preprocess_mode=np.array("stretch"))
    np.savez(out_dir / "masks.npz", **masks_dict)
    atomic_json(out_dir / "detections.json", dets_dict)

    gt = {
        "room": {"length_m": max(width_m, length_m), "width_m": min(width_m, length_m), "ceiling_height_m": height_m},
        "floor_polygon_xz": [[0.0, 0.0], [width_m, 0.0], [width_m, length_m], [0.0, length_m]],
        "openings": [{"id": "Door_01", "type": "door", "center_xz": [1.025, length_m], "width_m": 0.85, "height_m": 2.05}],
        "objects": [{"id": "Bed_01", "category": "bed", "center_xz": [width_m - 1.1, 1.25], "size_whd": [1.60, 0.60, 2.00]}],
    }
    return out_dir, gt


def run_production_path_ablation(work_dir: Path, **reconstruct_kwargs: Any) -> dict[str, Any]:
    """Run controlled production-path synthetic scenarios through `reconstruct_scene`."""
    scenarios = [
        ("clean_room", dict(width_m=4.2, length_m=3.4, height_m=2.75, raw_scale=0.25)),
        ("tilted_ceiling_masks", dict(width_m=4.0, length_m=3.2, height_m=2.85, raw_scale=0.25, tilted_ceiling_obs=True)),
        ("dense_partial_bed_bias", dict(width_m=4.5, length_m=3.6, height_m=2.70, raw_scale=0.25, dense_closeup_bias_prop=True)),
        ("outlier_camera", dict(width_m=4.0, length_m=3.2, height_m=2.70, raw_scale=0.25, include_outlier_cam=True)),
    ]
    results = {}
    for name, kw in scenarios:
        sdir, gt = build_synthetic_capture_dir(work_dir / name, **kw)
        m = reconstruct_scene(
            sdir / "vggt_out.npz", sdir / "masks.npz", sdir / "detections.json",
            room_id=name, **reconstruct_kwargs,
        )
        ev = evaluate_scene(
            m, scene_id=name, ground_truth=gt,
            dataset_split="synthetic", evaluation_kind="synthetic_geometry",
        )
        results[name] = {
            "room_dim_abs_rel": ev["room_dimensions"].get("mean_dim_abs_rel"),
            "ceil_abs_rel": ev["room_dimensions"].get("ceiling_height_abs_rel"),
            "ceiling_m": m["ceiling_height_m"],
            "gt_ceiling_m": gt["room"]["ceiling_height_m"],
            "obj_dim_abs_rel": ev["objects"].get("mean_dim_abs_rel"),
            "doors": sum(len([o for o in w["openings"] if o["type"] == "door"]) for w in m["walls"]),
            "props": len(m["props"]),
            "critical_errors": ev["collisions_and_nav"]["critical_geometry_errors"],
        }
    return results

"""Expanded 24-scenario production-path geometry benchmark suite (Engine V2.1, Phase 3).

Preserves the original 4 scenarios in ``src.evaluation.production_path_bench``
untouched while adding realistic, reproducible synthetic point-cloud captures
(`vggt_out.npz`, `masks.npz`, `detections.json`) across independent
``development``, ``validation``, and ``held_out_synthetic`` splits.

Every scenario executes the REAL ``reconstruct_scene(...)`` pipeline end-to-end.
NOTE: This measures synthetic geometry reconstruction quality — NOT real-world
video inference accuracy.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np

from src.artifact_io import atomic_json
from src.evaluation.metrics import evaluate_scene
from src.scene_reconstructor import reconstruct_scene


def _grid_xz(x0: float, x1: float, z0: float, z1: float, y: float, nx: int = 20, nz: int = 20) -> np.ndarray:
    gx, gz = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(z0, z1, nz))
    return np.column_stack([gx.ravel(), np.full(gx.size, y), gz.ravel()]).astype(np.float32)


def _wall_pts(p0: tuple[float, float], p1: tuple[float, float], y0: float, y1: float, nu: int = 24, ny: int = 16) -> np.ndarray:
    ts = np.linspace(0.0, 1.0, nu)
    ys = np.linspace(y0, y1, ny)
    tt, yy = np.meshgrid(ts, ys)
    xs = p0[0] + tt * (p1[0] - p0[0])
    zs = p0[1] + tt * (p1[1] - p0[1])
    return np.column_stack([xs.ravel(), yy.ravel(), zs.ravel()]).astype(np.float32)


def _box_pts(cx: float, cy: float, cz: float, w: float, h: float, d: float, n: int = 10, yaw_deg: float = 0.0) -> np.ndarray:
    hw, hh, hd = w / 2, h / 2, d / 2
    top = _grid_xz(-hw, hw, -hd, hd, hh, n, n)
    front = _wall_pts((-hw, hd), (hw, hd), -hh, hh, n, n)
    back = _wall_pts((-hw, -hd), (hw, -hd), -hh, hh, n, n)
    left = _wall_pts((-hw, -hd), (-hw, hd), -hh, hh, n, n)
    right = _wall_pts((hw, -hd), (hw, hd), -hh, hh, n, n)
    pts = np.vstack([top, front, back, left, right]).astype(np.float32)
    if abs(yaw_deg) > 1e-4:
        r = math.radians(yaw_deg)
        c, s = math.cos(r), math.sin(r)
        rot = np.array([[c, 0.0, -s], [0.0, 1.0, 0.0], [s, 0.0, c]], dtype=np.float32)
        pts = pts @ rot.T
    pts += np.array([cx, cy, cz], dtype=np.float32)
    return pts


def _rotate_xz(pts: np.ndarray, deg: float) -> np.ndarray:
    if abs(deg) <= 1e-4:
        return pts
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    out = pts.copy()
    x = pts[:, 0] * c - pts[:, 2] * s
    z = pts[:, 0] * s + pts[:, 2] * c
    out[:, 0] = x
    out[:, 2] = z
    return out


def _poly_edges(poly: list[list[float]]) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    n = len(poly)
    return [((poly[i][0], poly[i][1]), (poly[(i + 1) % n][0], poly[(i + 1) % n][1])) for i in range(n)]


def _fill_poly_floor(poly: list[list[float]], y: float, step: float = 0.22) -> np.ndarray:
    from shapely.geometry import Point, Polygon
    pg = Polygon(poly)
    minx, minz, maxx, maxz = pg.bounds
    xs = np.arange(minx, maxx + step * 0.5, step)
    zs = np.arange(minz, maxz + step * 0.5, step)
    pts = [[x, y, z] for x in xs for z in zs if pg.buffer(0.02).covers(Point(x, z))]
    if not pts:
        c = pg.centroid
        pts = [[c.x, y, c.y]]
    return np.asarray(pts, dtype=np.float32)


def _pack_frame(
    world_pts: np.ndarray,
    fi: int,
    h_img: int,
    w_img: int,
    items: list[tuple[str, float, np.ndarray, tuple[int, int, int, int]]],
    raw_scale: float,
    rng: np.random.Generator,
    depth_noise_m: float,
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """Pack semantic regions sequentially into a synthetic frame without collisions."""
    masks = []
    dets = []
    for label, score, pts_m, (r0, r1, c0, c1) in items:
        if len(pts_m) == 0:
            continue
        n_slot = (r1 - r0) * (c1 - c0)
        idx = np.linspace(0, len(pts_m) - 1, n_slot, dtype=int)
        sel = pts_m[idx].copy()
        if depth_noise_m > 0:
            sel += rng.normal(0.0, depth_noise_m, sel.shape).astype(np.float32)
        world_pts[fi, r0:r1, c0:c1] = (sel * raw_scale).reshape(r1 - r0, c1 - c0, 3)
        m = np.zeros((h_img, w_img), dtype=bool)
        m[r0:r1, c0:c1] = True
        masks.append(m)
        dets.append({"label": label, "score": float(score), "box_xyxy": [float(c0), float(r0), float(c1), float(r1)]})
    return np.stack(masks, axis=0), dets


def build_scenario(out_dir: Path, spec: dict[str, Any]) -> tuple[Path, dict[str, Any]]:
    """Build a synthetic capture directory from a general scenario spec."""
    rng = np.random.default_rng(int(spec["seed"]))
    out_dir.mkdir(parents=True, exist_ok=True)
    h_img, w_img = 128, 128
    n_frames = int(spec.get("n_frames", 4))
    raw_scale = float(spec.get("raw_scale", 0.25))
    noise_m = float(spec.get("depth_noise_m", 0.012))
    rot_deg = float(spec.get("rotate_deg", 0.0))
    ceil_h = float(spec["ceiling_h"])
    poly_base = spec["poly"]
    poly_rot = [[float(p[0]), float(p[1])] for p in _rotate_xz(np.column_stack([[x for x, _ in poly_base], np.zeros(len(poly_base)), [z for _, z in poly_base]]), rot_deg)[:, [0, 2]]]

    floor_pts_base = _fill_poly_floor(poly_base, 0.0, step=float(spec.get("floor_step", 0.20)))
    if spec.get("missing_floor_region"):
        x0, x1, z0, z1 = spec["missing_floor_region"]
        keep = ~((floor_pts_base[:, 0] >= x0) & (floor_pts_base[:, 0] <= x1) & (floor_pts_base[:, 2] >= z0) & (floor_pts_base[:, 2] <= z1))
        if keep.sum() >= 20:
            floor_pts_base = floor_pts_base[keep]
    ceil_pts_base = _fill_poly_floor(poly_base, ceil_h, step=0.22)
    if spec.get("sloped_ceiling"):
        xs = ceil_pts_base[:, 0]
        span = max(0.5, float(xs.max() - xs.min()))
        ceil_pts_base[:, 1] = ceil_h - 0.55 * ((xs - xs.min()) / span)
    floor_pts = _rotate_xz(floor_pts_base, rot_deg)
    ceil_pts = _rotate_xz(ceil_pts_base, rot_deg)

    edges = _poly_edges(poly_base)
    wall_clouds = [_rotate_xz(_wall_pts(p0, p1, 0.0, ceil_h, 22, 16), rot_deg) for p0, p1 in edges]

    cam_base = np.asarray(spec["cams"], dtype=np.float64)
    cam_rot = _rotate_xz(cam_base, rot_deg)
    extrinsic = np.zeros((n_frames, 3, 4), dtype=np.float64)
    R_cam = np.diag([1.0, -1.0, 1.0])
    for fi in range(n_frames):
        cp = cam_rot[fi % len(cam_rot)] * raw_scale
        extrinsic[fi, :3, :3] = R_cam
        extrinsic[fi, :3, 3] = -R_cam @ cp

    world_pts = np.zeros((n_frames, h_img, w_img, 3), dtype=np.float32)
    world_conf = np.full((n_frames, h_img, w_img), 2.0, dtype=np.float32)
    masks_dict: dict[str, np.ndarray] = {}
    dets_dict: dict[str, list[dict[str, Any]]] = {}

    doors = spec.get("doors", [])
    fp_doors = spec.get("fp_doors", [])
    windows = spec.get("windows", [])
    furniture = spec.get("furniture", [])
    mirrors = spec.get("mirrors", [])

    # Partition frame rows cleanly so multiple objects/openings never overwrite each other
    for fi in range(n_frames):
        items: list[tuple[str, float, np.ndarray, tuple[int, int, int, int]]] = []
        # Floor & ceiling bands
        items.append(("floor", 0.92, floor_pts, (0, 20, 0, 64)))
        if not (spec.get("partial_ceiling") and fi >= 2):
            c_cloud = ceil_pts.copy()
            if spec.get("tilted_ceiling_bleed") and fi < 2:
                c_cloud[:, 1] -= np.linspace(0.0, 0.70, len(c_cloud))
            items.append(("ceiling", 0.88, c_cloud, (0, 20, 64, 128)))
        # Wall band (cycle through walls across frames; simulate occluded wall by skipping one)
        w_idx = fi % len(wall_clouds)
        if spec.get("occluded_wall_idx") == w_idx:
            w_pts = wall_clouds[w_idx][: max(20, len(wall_clouds[w_idx]) // 3)]
        else:
            w_pts = wall_clouds[w_idx]
        items.append(("wall", 0.90, w_pts, (20, 44, 0, 64)))

        # Pack up to 2 real doors / FP doors per frame (slots in rows 44..72)
        slot_col = 0
        for d in doors:
            if fi in d.get("frames", (0, 1)):
                p0, p1 = d["p0"], d["p1"]
                y0, y1 = float(d.get("y0", 0.0)), float(d.get("y1", 2.05))
                dp = _rotate_xz(_wall_pts(p0, p1, y0, y1, 16, 26), rot_deg)
                if slot_col + 32 <= 128:
                    items.append(("door", float(d.get("score", 0.84)), dp, (44, 72, slot_col, slot_col + 32)))
                    slot_col += 32
        for fd in fp_doors:
            if fi in fd.get("frames", (2,)):
                dp = _rotate_xz(_wall_pts(fd["p0"], fd["p1"], float(fd.get("y0", 0.0)), float(fd.get("y1", 2.05)), 16, 24), rot_deg)
                if slot_col + 32 <= 128:
                    items.append(("door", float(fd.get("score", 0.45)), dp, (44, 72, slot_col, slot_col + 32)))
                    slot_col += 32
        for win in windows:
            if fi in win.get("frames", (0, 1)):
                wp = _rotate_xz(_wall_pts(win["p0"], win["p1"], float(win.get("y0", 0.9)), float(win.get("y1", 2.0)), 18, 18), rot_deg)
                if slot_col + 32 <= 128:
                    items.append(("window", float(win.get("score", 0.82)), wp, (44, 72, slot_col, slot_col + 32)))
                    slot_col += 32
        for mir in mirrors:
            if fi in mir.get("frames", (1,)):
                mp = _rotate_xz(_wall_pts(mir["p0"], mir["p1"], float(mir.get("y0", 0.5)), float(mir.get("y1", 1.8)), 14, 18), rot_deg)
                items.append(("mirror", 0.78, mp, (20, 44, 64, 96)))

        # Pack furniture in rows 72..120
        f_col = 0
        for obj in furniture:
            obs_frames = obj.get("frames", tuple(range(n_frames)))
            if fi not in obs_frames:
                continue
            cx, cz = obj["center_xz"]
            w, h, d = obj["size_whd"]
            yaw = float(obj.get("yaw_deg", 0.0))
            if obj.get("one_side_only") and fi == obs_frames[0]:
                bp = _rotate_xz(_wall_pts((cx - w / 2, cz + d / 2), (cx + w / 2, cz + d / 2), 0.0, h, 14, 12), rot_deg)
            elif obj.get("partial_frame") == fi:
                bp = _rotate_xz(_box_pts(cx, h / 2, cz - d * 0.30, w * 0.95, h * 0.95, d * 0.35, n=18, yaw_deg=yaw), rot_deg)
            else:
                bp = _rotate_xz(_box_pts(cx, h / 2, cz, w, h, d, n=12, yaw_deg=yaw), rot_deg)
            box_w = int(obj.get("slot_w", 40))
            if f_col + box_w <= 128:
                items.append((obj["category"], float(obj.get("score", 0.80)), bp, (72, 118, f_col, f_col + box_w)))
                f_col += box_w

        m_arr, d_list = _pack_frame(world_pts, fi, h_img, w_img, items, raw_scale, rng, noise_m)
        masks_dict[f"frame_{fi:03d}"] = m_arr
        dets_dict[f"frame_{fi:03d}.jpg"] = d_list

    np.savez(out_dir / "vggt_out.npz", world_points=world_pts, world_conf=world_conf, extrinsic=extrinsic, preprocess_mode=np.array("stretch"))
    np.savez(out_dir / "masks.npz", **masks_dict)
    atomic_json(out_dir / "detections.json", dets_dict)

    from shapely.geometry import Polygon
    pg = Polygon(poly_rot)
    minx, minz, maxx, maxz = pg.bounds
    gt_openings = []
    for i, d in enumerate(doors):
        cx = 0.5 * (d["p0"][0] + d["p1"][0])
        cz = 0.5 * (d["p0"][1] + d["p1"][1])
        cr = _rotate_xz(np.array([[cx, 0.0, cz]], dtype=np.float32), rot_deg)[0]
        wlen = math.hypot(d["p1"][0] - d["p0"][0], d["p1"][1] - d["p0"][1])
        gt_openings.append({"id": f"Door_{i+1:02d}", "type": "door", "center_xz": [float(cr[0]), float(cr[2])], "width_m": wlen, "height_m": float(d.get("y1", 2.05) - d.get("y0", 0.0))})
    for i, w in enumerate(windows):
        cx = 0.5 * (w["p0"][0] + w["p1"][0])
        cz = 0.5 * (w["p0"][1] + w["p1"][1])
        cr = _rotate_xz(np.array([[cx, 0.0, cz]], dtype=np.float32), rot_deg)[0]
        wlen = math.hypot(w["p1"][0] - w["p0"][0], w["p1"][1] - w["p0"][1])
        gt_openings.append({"id": f"Window_{i+1:02d}", "type": "window", "center_xz": [float(cr[0]), float(cr[2])], "width_m": wlen, "height_m": float(w.get("y1", 2.0) - w.get("y0", 0.9))})

    gt_objs = []
    for i, o in enumerate(furniture):
        cr = _rotate_xz(np.array([[o["center_xz"][0], 0.0, o["center_xz"][1]]], dtype=np.float32), rot_deg)[0]
        gt_objs.append({"id": f"Obj_{i+1:02d}", "category": o["category"], "center_xz": [float(cr[0]), float(cr[2])], "size_whd": list(o["size_whd"])})

    gt = {
        "room": {"length_m": max(maxx - minx, maxz - minz), "width_m": min(maxx - minx, maxz - minz), "ceiling_height_m": ceil_h, "area_m2": float(pg.area)},
        "floor_polygon_xz": poly_rot,
        "openings": gt_openings,
        "objects": gt_objs,
    }
    return out_dir, gt


def get_scenario_specs(base_seed: int = 2026) -> list[dict[str, Any]]:
    """Return 24 diverse scenarios across development (8), validation (8), held_out_synthetic (8)."""
    rect_4x3 = [[0, 0], [4.0, 0], [4.0, 3.2], [0, 3.2]]
    rect_cams = [[1.2, 1.45, 1.0], [2.8, 1.45, 1.0], [2.8, 1.45, 2.2], [1.2, 1.45, 2.2]]
    l_poly = [[0, 0], [4.8, 0], [4.8, 2.2], [2.6, 2.2], [2.6, 4.2], [0, 4.2]]
    l_cams = [[1.0, 1.45, 1.0], [3.8, 1.45, 1.0], [1.2, 1.45, 3.2], [1.8, 1.45, 2.0]]
    u_poly = [[0, 0], [5.0, 0], [5.0, 3.8], [3.6, 3.8], [3.6, 1.8], [1.4, 1.8], [1.4, 3.8], [0, 3.8]]
    u_cams = [[0.7, 1.45, 2.8], [0.8, 1.45, 0.9], [4.2, 1.45, 0.9], [4.3, 1.45, 2.8]]
    corridor = [[0, 0], [1.9, 0], [1.9, 5.4], [0, 5.4]]
    cor_cams = [[0.95, 1.45, 0.9], [0.95, 1.45, 2.2], [0.95, 1.45, 3.5], [0.95, 1.45, 4.6]]
    non_perp = [[0, 0], [4.2, 0.3], [4.0, 3.5], [0, 3.2]]

    specs = [
        # --- development (8) ---
        dict(name="dev_rectangular", split="development", seed=base_seed + 1, poly=rect_4x3, ceiling_h=2.70, cams=rect_cams,
             doors=[dict(p0=(0.7, 3.19), p1=(1.55, 3.19))], furniture=[dict(category="bed", center_xz=[2.9, 1.2], size_whd=[1.6, 0.6, 2.0])]),
        dict(name="dev_rotated_rect_30deg", split="development", seed=base_seed + 2, poly=rect_4x3, rotate_deg=30.0, ceiling_h=2.75, cams=rect_cams,
             doors=[dict(p0=(0.7, 3.19), p1=(1.55, 3.19))], furniture=[dict(category="table", center_xz=[2.4, 1.4], size_whd=[1.2, 0.75, 0.8])]),
        dict(name="dev_l_shaped", split="development", seed=base_seed + 3, poly=l_poly, ceiling_h=2.65, cams=l_cams,
             doors=[dict(p0=(0.6, 4.19), p1=(1.45, 4.19))], furniture=[dict(category="sofa", center_xz=[3.6, 0.9], size_whd=[1.8, 0.85, 0.9])]),
        dict(name="dev_u_shaped", split="development", seed=base_seed + 4, poly=u_poly, ceiling_h=2.80, cams=u_cams,
             doors=[dict(p0=(2.1, 0.01), p1=(2.95, 0.01))], furniture=[dict(category="cabinet", center_xz=[0.5, 1.2], size_whd=[0.6, 1.4, 1.2])]),
        dict(name="dev_narrow_corridor", split="development", seed=base_seed + 5, poly=corridor, ceiling_h=2.55, cams=cor_cams,
             doors=[dict(p0=(0.5, 5.39), p1=(1.35, 5.39))], furniture=[]),
        dict(name="dev_recessed_entrance_portal", split="development", seed=base_seed + 6, poly=rect_4x3, ceiling_h=2.70, cams=rect_cams,
             doors=[dict(p0=(1.2, 3.92), p1=(2.05, 3.92), frames=(0, 1))], furniture=[dict(category="bed", center_xz=[2.8, 1.1], size_whd=[1.6, 0.6, 2.0])]),
        dict(name="dev_multiple_doors_one_wall", split="development", seed=base_seed + 7, poly=[[0, 0], [5.2, 0], [5.2, 3.4], [0, 3.4]], ceiling_h=2.75,
             cams=[[1.2, 1.45, 1.2], [2.6, 1.45, 1.2], [4.0, 1.45, 1.2], [2.6, 1.45, 2.2]],
             doors=[dict(p0=(0.6, 3.39), p1=(1.45, 3.39), frames=(0, 1)), dict(p0=(3.6, 3.39), p1=(4.45, 3.39), frames=(2, 3))], furniture=[]),
        dict(name="dev_windowless_room", split="development", seed=base_seed + 8, poly=rect_4x3, ceiling_h=2.60, cams=rect_cams,
             doors=[dict(p0=(0.7, 3.19), p1=(1.55, 3.19))], windows=[], furniture=[dict(category="desk", center_xz=[2.8, 0.8], size_whd=[1.2, 0.75, 0.7])]),

        # --- validation (8) ---
        dict(name="val_connecting_hallway", split="validation", seed=base_seed + 101, poly=[[0, 0], [4.2, 0], [4.2, 3.2], [0, 3.2]], ceiling_h=2.70, cams=rect_cams,
             doors=[dict(p0=(1.4, 3.19), p1=(2.25, 3.19), frames=(0, 1))], fp_doors=[dict(p0=(1.5, 4.95), p1=(2.3, 4.95), frames=(2,), score=0.42)], furniture=[]),
        dict(name="val_open_doorway", split="validation", seed=base_seed + 102, poly=rect_4x3, ceiling_h=2.70, cams=rect_cams,
             doors=[dict(p0=(1.0, 3.19), p1=(1.90, 3.19), y0=0.0, y1=2.10)], furniture=[dict(category="chair", center_xz=[2.4, 1.2], size_whd=[0.6, 0.9, 0.6])]),
        dict(name="val_closed_door", split="validation", seed=base_seed + 103, poly=rect_4x3, ceiling_h=2.70, cams=rect_cams,
             doors=[dict(p0=(1.0, 3.19), p1=(1.85, 3.19), y0=0.0, y1=2.05)], furniture=[dict(category="wardrobe", center_xz=[3.4, 0.7], size_whd=[0.6, 1.9, 1.1])]),
        dict(name="val_large_window", split="validation", seed=base_seed + 104, poly=rect_4x3, ceiling_h=2.85, cams=rect_cams,
             doors=[dict(p0=(0.5, 0.01), p1=(1.35, 0.01))], windows=[dict(p0=(1.0, 3.19), p1=(3.2, 3.19), y0=0.80, y1=2.20, frames=(0, 1, 2))], furniture=[]),
        dict(name="val_open_plan", split="validation", seed=base_seed + 105, poly=[[0, 0], [6.4, 0], [6.4, 4.8], [0, 4.8]], ceiling_h=3.10,
             cams=[[1.5, 1.45, 1.4], [4.9, 1.45, 1.4], [4.9, 1.45, 3.4], [1.5, 1.45, 3.4]],
             doors=[dict(p0=(0.8, 4.79), p1=(1.70, 4.79))], furniture=[dict(category="sofa", center_xz=[2.0, 2.2], size_whd=[2.1, 0.85, 0.95]), dict(category="table", center_xz=[4.6, 2.4], size_whd=[1.5, 0.75, 0.9], slot_w=36)]),
        dict(name="val_non_perpendicular_walls", split="validation", seed=base_seed + 106, poly=non_perp, ceiling_h=2.70, cams=rect_cams,
             doors=[dict(p0=(0.8, 3.22), p1=(1.65, 3.25))], furniture=[dict(category="desk", center_xz=[2.8, 1.0], size_whd=[1.2, 0.75, 0.65])]),
        dict(name="val_partial_camera_coverage", split="validation", seed=base_seed + 107, poly=rect_4x3, ceiling_h=2.70,
             cams=[[0.9, 1.45, 0.9], [1.1, 1.45, 1.1], [1.3, 1.45, 1.0], [1.0, 1.45, 1.3]],
             doors=[dict(p0=(0.7, 3.19), p1=(1.55, 3.19))], furniture=[dict(category="bed", center_xz=[2.9, 1.2], size_whd=[1.6, 0.6, 2.0])]),
        dict(name="val_false_positive_door", split="validation", seed=base_seed + 108, poly=rect_4x3, ceiling_h=2.70, cams=rect_cams,
             doors=[], fp_doors=[dict(p0=(1.2, 3.19), p1=(1.6, 3.19), y0=1.2, y1=1.7, frames=(2,), score=0.35)], furniture=[dict(category="refrigerator", center_xz=[3.3, 0.7], size_whd=[0.75, 1.75, 0.7])]),

        # --- held_out_synthetic (8) ---
        dict(name="held_missing_floor", split="held_out_synthetic", seed=base_seed + 201, poly=rect_4x3, ceiling_h=2.75, cams=rect_cams,
             missing_floor_region=(2.5, 4.0, 0.0, 1.5), doors=[dict(p0=(0.7, 3.19), p1=(1.55, 3.19))], furniture=[]),
        dict(name="held_reflections_mirror", split="held_out_synthetic", seed=base_seed + 202, poly=rect_4x3, ceiling_h=2.70, cams=rect_cams,
             doors=[dict(p0=(0.7, 3.19), p1=(1.55, 3.19))], mirrors=[dict(p0=(3.98, 0.8), p1=(3.98, 2.0))],
             fp_doors=[dict(p0=(4.15, 0.9), p1=(4.15, 1.7), y0=0.5, y1=1.8, frames=(1,), score=0.38)], furniture=[]),
        dict(name="held_occluded_wall", split="held_out_synthetic", seed=base_seed + 203, poly=rect_4x3, ceiling_h=2.70, cams=rect_cams,
             occluded_wall_idx=2, doors=[dict(p0=(0.7, 3.19), p1=(1.55, 3.19))], furniture=[dict(category="cabinet", center_xz=[3.2, 2.5], size_whd=[1.1, 1.6, 0.5])]),
        dict(name="held_camera_outlier", split="held_out_synthetic", seed=base_seed + 204, poly=rect_4x3, ceiling_h=2.70,
             cams=[[1.2, 1.45, 1.0], [2.8, 1.45, 1.0], [2.8, 1.45, 2.2], [7.5, 1.45, 6.2]],
             doors=[dict(p0=(0.7, 3.19), p1=(1.55, 3.19))], furniture=[]),
        dict(name="held_partial_ceiling", split="held_out_synthetic", seed=base_seed + 205, poly=rect_4x3, ceiling_h=2.95, cams=rect_cams,
             partial_ceiling=True, doors=[dict(p0=(0.7, 3.19), p1=(1.55, 3.19))], furniture=[]),
        dict(name="held_sloped_ceiling", split="held_out_synthetic", seed=base_seed + 206, poly=rect_4x3, ceiling_h=3.10, cams=rect_cams,
             sloped_ceiling=True, doors=[dict(p0=(0.7, 3.19), p1=(1.55, 3.19))], furniture=[]),
        dict(name="held_rotated_and_corner_furniture", split="held_out_synthetic", seed=base_seed + 207, poly=rect_4x3, ceiling_h=2.70, cams=rect_cams,
             doors=[dict(p0=(0.7, 3.19), p1=(1.55, 3.19))],
             furniture=[dict(category="bed", center_xz=[2.85, 1.15], size_whd=[1.6, 0.6, 2.0], yaw_deg=15.0, slot_w=48), dict(category="cabinet", center_xz=[0.45, 0.45], size_whd=[0.7, 1.4, 0.55], slot_w=40)]),
        dict(name="held_one_side_furniture", split="held_out_synthetic", seed=base_seed + 208, poly=rect_4x3, ceiling_h=2.70, cams=rect_cams,
             doors=[dict(p0=(0.7, 3.19), p1=(1.55, 3.19))],
             furniture=[dict(category="bed", center_xz=[2.9, 1.2], size_whd=[1.6, 0.6, 2.0], one_side_only=True, partial_frame=3)]),
    ]
    return specs


def run_production_path_suite(
    work_dir: Path,
    *,
    splits: tuple[str, ...] = ("development", "validation", "held_out_synthetic"),
    base_seed: int = 2026,
    **reconstruct_kwargs: Any,
) -> dict[str, Any]:
    """Execute the expanded 24-scenario suite through `reconstruct_scene`."""
    specs = [s for s in get_scenario_specs(base_seed=base_seed) if s["split"] in splits]
    by_scenario: dict[str, Any] = {}
    for spec in specs:
        sdir, gt = build_scenario(work_dir / spec["name"], spec)
        m = reconstruct_scene(
            sdir / "vggt_out.npz", sdir / "masks.npz", sdir / "detections.json",
            room_id=spec["name"], **reconstruct_kwargs,
        )
        ev = evaluate_scene(
            m, scene_id=spec["name"], ground_truth=gt,
            dataset_split="synthetic", evaluation_kind="synthetic_geometry",
            metadata={"suite_split": spec["split"]},
        )
        by_scenario[spec["name"]] = {
            "split": spec["split"],
            "room_dim_abs_rel": ev["room_dimensions"].get("mean_dim_abs_rel"),
            "ceil_abs_rel": ev["room_dimensions"].get("ceiling_height_abs_rel"),
            "area_abs_rel": ev["room_dimensions"].get("area_abs_rel"),
            "boundary_iou": ev["boundary"].get("iou"),
            "obj_dim_abs_rel": ev["objects"].get("mean_dim_abs_rel"),
            "opening_precision": (ev["openings"].get("overall") or {}).get("precision"),
            "opening_recall": (ev["openings"].get("overall") or {}).get("recall"),
            "doors": sum(len([o for o in w["openings"] if o["type"] == "door"]) for w in m["walls"]),
            "windows": sum(len([o for o in w["openings"] if o["type"] == "window"]) for w in m["walls"]),
            "walls": len(m["walls"]),
            "critical_errors": ev["collisions_and_nav"]["critical_geometry_errors"],
        }

    # Summarize per split honestly
    summary: dict[str, Any] = {}
    for sp in splits:
        rows = [v for v in by_scenario.values() if v["split"] == sp]
        if not rows:
            continue
        def _mean(k: str) -> float | None:
            vals = [r[k] for r in rows if r.get(k) is not None]
            return round(float(np.mean(vals)), 5) if vals else None
        summary[sp] = {
            "count": len(rows),
            "mean_room_dim_abs_rel": _mean("room_dim_abs_rel"),
            "mean_ceil_abs_rel": _mean("ceil_abs_rel"),
            "mean_area_abs_rel": _mean("area_abs_rel"),
            "mean_boundary_iou": _mean("boundary_iou"),
            "mean_obj_dim_abs_rel": _mean("obj_dim_abs_rel"),
            "mean_opening_precision": _mean("opening_precision"),
            "mean_opening_recall": _mean("opening_recall"),
            "total_critical_errors": sum(r["critical_errors"] for r in rows),
        }
    return {"splits": summary, "scenarios": by_scenario}

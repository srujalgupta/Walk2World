"""Tests for Walk2World Milestone 1 scene_reconstructor."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import trimesh

from src.scene_reconstructor import (
    LiftedDetection,
    _apply_prop_min_dimensions,
    _attach_wall_prop_flush,
    _decompose_hollow_prop_points,
    _extract_props,
    _extract_walls_floor_and_openings,
    _merge_1d_openings,
    _seat_counter_appliances_and_cleanup,
    apply_target_room_dimensions,
    calibrate_metric_scale,
    filter_frame_detections,
    infer_vggt_preprocess_mode,
    map_mask_to_vggt,
    normalize_label,
    reconstruct_from_phase0_dir,
)


def test_normalize_label_compounds_and_aliases() -> None:
    assert normalize_label("wall window") == "wall"
    assert normalize_label("door cabinet") == "cabinet"
    assert normalize_label("desk table") == "desk"
    assert normalize_label("desk cabinet") == "cabinet"
    assert normalize_label("chair sofa") == "chair"
    assert normalize_label("Couch") == "sofa"
    assert normalize_label("almirah") == "wardrobe"
    assert normalize_label("laptop") == "tv"
    assert normalize_label("doorway") == "door"
    assert normalize_label("kitchen counter") == "counter"
    assert normalize_label("fridge") == "refrigerator"
    assert normalize_label("gas stove") == "stove"
    assert normalize_label("door refrigerator") == "refrigerator"
    assert normalize_label("kitchen sink") == "sink"
    assert normalize_label("microwave") == "microwave"
    assert normalize_label("desk counter") == "counter"
    assert normalize_label("desk cabinet counter") == "counter"
    assert normalize_label("bed chair") == "chair"
    assert normalize_label("bed chair sofa") == "chair"


def test_filter_frame_detections_suppresses_wall_windows_and_cabinet_doors() -> None:
    items = [
        {"label": "wall", "score": 0.45, "box_xyxy": [0.0, 0.0, 476.0, 848.0]},
        {"label": "window", "score": 0.28, "box_xyxy": [1.0, 1.0, 475.0, 847.0]},
        {"label": "cabinet", "score": 0.66, "box_xyxy": [300.0, 130.0, 475.0, 440.0]},
        {"label": "door", "score": 0.32, "box_xyxy": [320.0, 135.0, 410.0, 430.0]},
        {"label": "door", "score": 0.60, "box_xyxy": [20.0, 100.0, 180.0, 810.0]},
        {"label": "refrigerator", "score": 0.72, "box_xyxy": [190.0, 150.0, 290.0, 620.0]},
        {"label": "door", "score": 0.41, "box_xyxy": [198.0, 165.0, 282.0, 410.0]},
    ]
    kept = filter_frame_detections(items, image_hw=(850, 478), min_score=0.25)
    kept_labels = [(idx, lbl) for idx, lbl, _ in kept]
    assert kept_labels == [(0, "wall"), (2, "cabinet"), (4, "door"), (5, "refrigerator")]


def test_mask_mapping_crop_and_pad_modes() -> None:
    orig_mask = np.zeros((850, 478), dtype=bool)
    orig_mask[300:550, 100:350] = True
    orig_mask[10:60, 100:350] = True  # Top region outside center crop

    cropped = map_mask_to_vggt(orig_mask, (518, 518), mode="crop")
    assert cropped.shape == (518, 518)
    assert cropped[250, 250]
    assert not cropped[0, 250]  # Top border was cropped out

    padded = map_mask_to_vggt(orig_mask, (518, 518), mode="pad")
    assert padded.shape == (518, 518)
    assert padded[25, 250]  # Preserved in pad mode

    conf_pad = np.ones((2, 518, 518), dtype=np.float32)
    conf_pad[:, :, 130:390] = 1.25
    assert infer_vggt_preprocess_mode(conf_pad, (850, 478)) == "pad"

    conf_crop = np.full((2, 518, 518), 1.15, dtype=np.float32)
    conf_crop[:, :50, :50] = 1.35
    assert infer_vggt_preprocess_mode(conf_crop, (850, 478)) == "crop"


def _make_rot_x(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=np.float64)


def _make_rot_y(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)


def test_synthetic_tilted_room_reconstruction(tmp_path: Path) -> None:
    """Build a synthetic tilted + yawed room in VGGT OpenCV coordinates and verify reconstruction."""
    # True room in metric Y-up space: X in [-2.0, 2.0], Z in [-2.0, 2.0], Y in [0, 2.7]
    # Scale down by 0.5 (so true scale = 2.0 m/unit), rotate yaw +20 deg, tilt pitch +12 deg, flip Y -> OpenCV Y-down
    scale_true = 2.0
    R_scene = _make_rot_x(12.0) @ _make_rot_y(20.0)
    flip_y = np.diag([1.0, -1.0, 1.0])

    def to_raw(pts_m: np.ndarray) -> np.ndarray:
        pts_u = pts_m / scale_true
        pts_cv = pts_u @ flip_y.T
        return (pts_cv @ R_scene.T).astype(np.float32)

    H, W = 128, 128
    # Frame 0: Floor + West wall + Bed (+ fake elevated floor on bed!)
    # Frame 1: North wall + Door (height 2.05m) + Desk
    # Frame 2: East wall + Window + Chair
    # Frame 3: South wall + Floor
    wp = np.zeros((4, H, W, 3), dtype=np.float32)
    wc = np.full((4, H, W), 1.2, dtype=np.float32)

    # Helper to populate a patch on frame s
    def fill_grid(s: int, y0: int, y1: int, x0: int, x1: int, xs: np.ndarray, ys: np.ndarray, zs: np.ndarray) -> np.ndarray:
        gx, gy = np.meshgrid(np.linspace(0, 1, x1 - x0), np.linspace(0, 1, y1 - y0))
        pts = np.stack([
            xs[0] + gx * (xs[1] - xs[0]),
            ys[0] + (1.0 - gy) * (ys[1] - ys[0]),
            zs[0] + gx * (zs[1] - zs[0]) if zs[0] != zs[1] else np.full_like(gx, zs[0]),
        ], axis=-1)
        wp[s, y0:y1, x0:x1] = to_raw(pts.reshape(-1, 3)).reshape(y1 - y0, x1 - x0, 3)
        mask = np.zeros((H, W), dtype=bool)
        mask[y0:y1, x0:x1] = True
        return mask

    # Frame 0: real floor patch, bed, fake floor on bed, west wall
    gx, gz = np.meshgrid(np.linspace(-1.8, 1.8, 60), np.linspace(-1.8, 1.8, 60))
    wp[0, 64:124, 10:70] = to_raw(np.stack([gx, np.zeros_like(gx), gz], axis=-1).reshape(-1, 3)).reshape(60, 60, 3)
    m0_floor = np.zeros((H, W), dtype=bool)
    m0_floor[64:124, 10:70] = True

    # Bed at X in [-1.6, -0.1], Z in [-1.8, 0.2], Y in [0.05, 0.65]
    bx, bz = np.meshgrid(np.linspace(-1.6, -0.1, 40), np.linspace(-1.8, 0.2, 40))
    wp[0, 10:50, 10:50] = to_raw(np.stack([bx, np.full_like(bx, 0.62), bz], axis=-1).reshape(-1, 3)).reshape(40, 40, 3)
    m0_bed = np.zeros((H, W), dtype=bool)
    m0_bed[10:50, 10:50] = True

    # Elevated fake floor on bed (smaller patch)
    m0_fake_floor = np.zeros((H, W), dtype=bool)
    m0_fake_floor[20:36, 20:36] = True

    # West wall X = -2.0, Z in [-1.9, 1.9], Y in [0.2, 2.5]
    wz_g, wy_g = np.meshgrid(np.linspace(-1.9, 1.9, 40), np.linspace(2.5, 0.2, 40))
    wp[0, 10:50, 75:115] = to_raw(np.stack([np.full_like(wz_g, -2.0), wy_g, wz_g], axis=-1).reshape(-1, 3)).reshape(40, 40, 3)
    m0_wall = np.zeros((H, W), dtype=bool)
    m0_wall[10:50, 75:115] = True

    # Frame 1: North wall Z=+2.0, Door (X in [-0.8, 0.1], Y in [0.05, 2.05]), Desk (X in [0.6, 1.8], Z in [0.8, 1.7], Y in [0.05, 0.78])
    m1_wall = fill_grid(1, 5, 55, 5, 120, (-1.9, 1.9), (0.2, 2.6), (2.0, 2.0))
    m1_door = fill_grid(1, 60, 115, 10, 50, (-0.8, 0.1), (0.05, 2.05), (2.0, 2.0))
    dx_g, dz_g = np.meshgrid(np.linspace(0.6, 1.8, 40), np.linspace(0.8, 1.7, 40))
    wp[1, 60:100, 65:105] = to_raw(np.stack([dx_g, np.linspace(0.05, 0.78, 40)[:, None] * np.ones((1, 40)), dz_g], axis=-1).reshape(-1, 3)).reshape(40, 40, 3)
    m1_desk = np.zeros((H, W), dtype=bool)
    m1_desk[60:100, 65:105] = True

    # Frame 2: East wall X=+2.0, Window (Z in [-0.6, 0.7], Y in [0.9, 2.1]), Chair (X in [-0.2, 0.4], Z in [-0.2, 0.4], Y in [0.05, 0.85])
    ew_z, ew_y = np.meshgrid(np.linspace(-1.9, 1.9, 50), np.linspace(2.5, 0.2, 50))
    wp[2, 5:55, 5:55] = to_raw(np.stack([np.full_like(ew_z, 2.0), ew_y, ew_z], axis=-1).reshape(-1, 3)).reshape(50, 50, 3)
    m2_wall = np.zeros((H, W), dtype=bool)
    m2_wall[5:55, 5:55] = True

    ww_z, ww_y = np.meshgrid(np.linspace(-0.6, 0.7, 35), np.linspace(2.1, 0.9, 35))
    wp[2, 60:95, 5:40] = to_raw(np.stack([np.full_like(ww_z, 2.0), ww_y, ww_z], axis=-1).reshape(-1, 3)).reshape(35, 35, 3)
    m2_win = np.zeros((H, W), dtype=bool)
    m2_win[60:95, 5:40] = True

    cx_g, cz_g = np.meshgrid(np.linspace(-0.2, 0.4, 35), np.linspace(-0.2, 0.4, 35))
    wp[2, 60:95, 55:90] = to_raw(np.stack([cx_g, np.linspace(0.05, 0.85, 35)[:, None] * np.ones((1, 35)), cz_g], axis=-1).reshape(-1, 3)).reshape(35, 35, 3)
    m2_chair = np.zeros((H, W), dtype=bool)
    m2_chair[60:95, 55:90] = True

    # Frame 3: South wall Z=-2.0 + extra floor
    m3_wall = fill_grid(3, 5, 55, 5, 120, (-1.9, 1.9), (0.2, 2.6), (-2.0, -2.0))
    fx3, fz3 = np.meshgrid(np.linspace(-1.5, 1.5, 40), np.linspace(-1.5, 1.5, 40))
    wp[3, 65:105, 20:60] = to_raw(np.stack([fx3, np.zeros_like(fx3), fz3], axis=-1).reshape(-1, 3)).reshape(40, 40, 3)
    m3_floor = np.zeros((H, W), dtype=bool)
    m3_floor[65:105, 20:60] = True

    # Camera extrinsics rotated consistently with R_scene and flip_y
    # Camera center at (0, 1.55m, 0) -> raw (0, -0.775, 0) @ R_scene.T
    cam_pos_raw = to_raw(np.array([[0.0, 1.55, 0.0]]))[0]
    ext = np.zeros((4, 3, 4), dtype=np.float32)
    R_cam = R_scene.T  # raw world -> OpenCV cam (+Y down)
    for s in range(4):
        ext[s, :3, :3] = R_cam
        ext[s, :3, 3] = -R_cam @ cam_pos_raw

    np.savez_compressed(
        tmp_path / "vggt_out.npz",
        world_points=wp,
        world_conf=wc,
        extrinsic=ext,
    )
    np.savez_compressed(
        tmp_path / "masks.npz",
        frame_000=np.stack([m0_floor, m0_bed, m0_fake_floor, m0_wall], axis=0),
        frame_001=np.stack([m1_wall, m1_door, m1_desk], axis=0),
        frame_002=np.stack([m2_wall, m2_win, m2_chair], axis=0),
        frame_003=np.stack([m3_wall, m3_floor], axis=0),
    )
    detections = {
        "frame_000.jpg": [
            {"label": "floor", "score": 0.75, "box_xyxy": [10, 64, 70, 124]},
            {"label": "bed", "score": 0.85, "box_xyxy": [10, 10, 50, 50]},
            {"label": "floor", "score": 0.35, "box_xyxy": [20, 20, 36, 36]},
            {"label": "wall", "score": 0.70, "box_xyxy": [75, 10, 115, 50]},
        ],
        "frame_001.jpg": [
            {"label": "wall window", "score": 0.72, "box_xyxy": [5, 5, 120, 55]},
            {"label": "door", "score": 0.80, "box_xyxy": [10, 60, 50, 115]},
            {"label": "desk table", "score": 0.68, "box_xyxy": [65, 60, 105, 100]},
        ],
        "frame_002.jpg": [
            {"label": "wall", "score": 0.74, "box_xyxy": [5, 5, 55, 55]},
            {"label": "window", "score": 0.62, "box_xyxy": [5, 60, 40, 95]},
            {"label": "chair sofa", "score": 0.60, "box_xyxy": [55, 60, 90, 95]},
        ],
        "frame_003.jpg": [
            {"label": "wall", "score": 0.71, "box_xyxy": [5, 5, 120, 55]},
            {"label": "floor", "score": 0.65, "box_xyxy": [20, 65, 60, 105]},
        ],
    }
    with (tmp_path / "detections.json").open("w", encoding="utf-8") as f:
        json.dump(detections, f)

    out_manifest = tmp_path / "scene_manifest.json"
    out_glb = tmp_path / "room_scene.glb"
    manifest, glb_path = reconstruct_from_phase0_dir(tmp_path, out_manifest=out_manifest, out_glb=out_glb)

    assert glb_path is not None and glb_path.is_file()
    assert manifest["calibration_source"] == "door_height_2.05m"
    assert abs(manifest["scale_meters_per_unit"] - 2.0) < 0.15
    assert abs(manifest["reconstruction_meta"]["floor_tilt_corrected_deg"] - 12.0) < 1.5

    # Verify normalized categories and extracted openings
    prop_cats = {p["category"] for p in manifest["props"]}
    assert {"bed", "desk", "chair"}.issubset(prop_cats)
    openings = [op["type"] for w in manifest["walls"] for op in w["openings"]]
    assert "door" in openings
    assert "window" in openings

    loaded = trimesh.load(out_glb, force="scene")
    node_names = set(loaded.graph.nodes_geometry)
    assert {"Floor", "Wall_North", "Wall_East", "Wall_South", "Wall_West", "Door_01", "Bed_01", "Desk_01", "Chair_01"}.issubset(node_names)

    # Experimental prop estimators must preserve structure and accepted openings.
    from src.scene_reconstructor import reconstruct_scene
    balanced = reconstruct_scene(tmp_path / "vggt_out.npz", tmp_path / "masks.npz",
                                 tmp_path / "detections.json", prop_bounds_policy="equal_frame")
    assert balanced["floor"] == manifest["floor"]
    assert balanced["walls"] == manifest["walls"]
    assert balanced["scale_meters_per_unit"] == manifest["scale_meters_per_unit"]
    assert all(p["reconstruction_evidence"]["bounds_policy"] == "equal_frame" for p in balanced["props"])

    # Every floor prop rests strictly on y = 0.0
    for pid in ("Bed_01", "Desk_01", "Chair_01"):
        tf, gname = loaded.graph[pid]
        mesh = loaded.geometry[gname].copy()
        mesh.apply_transform(tf)
        assert abs(float(mesh.bounds[0][1])) < 1e-4


def test_apply_target_room_dimensions_square_and_explicit() -> None:
    manifest = {
        "schema_version": "1.0",
        "room_id": "test_rect",
        "floor": {
            "polygon_xz": [[-1.0, -5.0], [1.5, -5.0], [1.5, 2.0], [-1.0, 2.0]],
            "y": 0.0,
            "thickness_m": 0.08,
        },
        "ceiling_height_m": 2.6,
        "walls": [
            {"id": "Wall_North", "start_xz": [-1.0, 2.0], "end_xz": [1.5, 2.0], "thickness_m": 0.14, "openings": [
                {"type": "door", "id": "Door_01", "offset_m": 0.5, "width_m": 0.8, "sill_m": 0.0, "height_m": 2.0},
            ]},
            {"id": "Wall_East", "start_xz": [1.5, 2.0], "end_xz": [1.5, -5.0], "thickness_m": 0.14, "openings": [
                {"type": "door", "id": "Door_02", "offset_m": 4.5, "width_m": 0.8, "sill_m": 0.0, "height_m": 2.0},
                {"type": "window", "id": "Window_01", "offset_m": 5.8, "width_m": 0.7, "sill_m": 0.9, "height_m": 1.0},
            ]},
            {"id": "Wall_South", "start_xz": [1.5, -5.0], "end_xz": [-1.0, -5.0], "thickness_m": 0.14, "openings": []},
            {"id": "Wall_West", "start_xz": [-1.0, -5.0], "end_xz": [-1.0, 2.0], "thickness_m": 0.14, "openings": []},
        ],
        "props": [
            {"id": "Bed_01", "category": "bed", "center_xyz": [0.0, 0.35, -4.0], "size_whd": [1.4, 0.7, 1.9], "yaw_deg": 0.0},
            {"id": "Chair_01", "category": "chair", "center_xyz": [-0.6, 0.4, -2.5], "size_whd": [0.6, 0.8, 0.6], "yaw_deg": 90.0},
        ],
    }

    sq = apply_target_room_dimensions(manifest, square_fit=True)
    xs = [p[0] for p in sq["floor"]["polygon_xz"]]
    zs = [p[1] for p in sq["floor"]["polygon_xz"]]
    width = max(xs) - min(xs)
    length = max(zs) - min(zs)
    assert 2.6 <= width <= 3.1
    assert 2.8 <= length <= 3.5
    # Bed length should stay preserved (~1.9m) without squashing
    bed = next(p for p in sq["props"] if p["id"] == "Bed_01")
    assert bed["size_whd"][2] >= 1.85
    # Side wall openings anchored to Wall_South stay intact
    east = next(w for w in sq["walls"] if w["id"] == "Wall_East")
    assert {op["type"] for op in east["openings"]} == {"door", "window"}


def test_l_shaped_unequal_walls_reconstruction(tmp_path: Path) -> None:
    """Verify auto rectilinear extraction builds 6 unequal walls for an L-shaped room."""
    # L-shape in meters: X in [-2.0, 2.0], Z in [-2.0, 2.0] MINUS top-right corner X in [0.5, 2.0], Z in [0.5, 2.0]
    H, W = 96, 96
    wp = np.zeros((4, H, W, 3), dtype=np.float32)
    wc = np.full((4, H, W), 1.2, dtype=np.float32)

    def to_cv(x: np.ndarray, y: np.ndarray, z: np.ndarray) -> np.ndarray:
        return np.stack([x, -y, z], axis=-1).astype(np.float32)

    # Frame 0: Main floor (left strip X in [-1.8, 0.4], Z in [-1.8, 1.8]) + West wall (X=-2.0)
    gx, gz = np.meshgrid(np.linspace(-1.8, 0.4, 48), np.linspace(-1.8, 1.8, 48))
    wp[0, 48:96, 0:48] = to_cv(gx, np.zeros_like(gx), gz)
    m0_floor = np.zeros((H, W), dtype=bool)
    m0_floor[48:96, 0:48] = True

    wz, wy = np.meshgrid(np.linspace(-1.9, 1.9, 40), np.linspace(2.4, 0.2, 40))
    wp[0, 4:44, 48:88] = to_cv(np.full_like(wz, -2.0), wy, wz)
    m0_west = np.zeros((H, W), dtype=bool)
    m0_west[4:44, 48:88] = True

    # Frame 1: Lower-right floor (X in [0.4, 1.8], Z in [-1.8, 0.4]) + South wall (Z=-2.0) + Sofa
    gx1, gz1 = np.meshgrid(np.linspace(0.4, 1.8, 40), np.linspace(-1.8, 0.4, 40))
    wp[1, 50:90, 5:45] = to_cv(gx1, np.zeros_like(gx1), gz1)
    m1_floor = np.zeros((H, W), dtype=bool)
    m1_floor[50:90, 5:45] = True

    sx1, sy1 = np.meshgrid(np.linspace(-1.9, 1.9, 48), np.linspace(2.4, 0.2, 40))
    wp[1, 4:44, 4:52] = to_cv(sx1, sy1, np.full_like(sx1, -2.0))
    m1_south = np.zeros((H, W), dtype=bool)
    m1_south[4:44, 4:52] = True

    sox, soz = np.meshgrid(np.linspace(0.6, 1.7, 30), np.linspace(-1.6, -0.7, 30))
    wp[1, 55:85, 55:85] = to_cv(sox, np.linspace(0.05, 0.85, 30)[:, None] * np.ones((1, 30)), soz)
    m1_sofa = np.zeros((H, W), dtype=bool)
    m1_sofa[55:85, 55:85] = True

    # Frame 2: Inner L walls (Z=+0.5 for X in [0.5, 2.0] and X=+0.5 for Z in [0.5, 2.0]) + Door on X=-2.0
    ix2, iy2 = np.meshgrid(np.linspace(0.5, 2.0, 40), np.linspace(2.4, 0.2, 40))
    wp[2, 4:44, 4:44] = to_cv(ix2, iy2, np.full_like(ix2, 0.5))
    m2_inner_z = np.zeros((H, W), dtype=bool)
    m2_inner_z[4:44, 4:44] = True

    iz2, iy2b = np.meshgrid(np.linspace(0.5, 2.0, 40), np.linspace(2.4, 0.2, 40))
    wp[2, 48:88, 4:44] = to_cv(np.full_like(iz2, 0.5), iy2b, iz2)
    m2_inner_x = np.zeros((H, W), dtype=bool)
    m2_inner_x[48:88, 4:44] = True

    dz2, dy2 = np.meshgrid(np.linspace(-1.2, -0.3, 35), np.linspace(2.05, 0.05, 35))
    wp[2, 48:83, 50:85] = to_cv(np.full_like(dz2, -2.0), dy2, dz2)
    m2_door = np.zeros((H, W), dtype=bool)
    m2_door[48:83, 50:85] = True

    # Frame 3: North stub wall (Z=+2.0, X in [-2.0, 0.5]) + East stub wall (X=+2.0, Z in [-2.0, 0.5])
    nx3, ny3 = np.meshgrid(np.linspace(-1.9, 0.45, 40), np.linspace(2.4, 0.2, 40))
    wp[3, 4:44, 4:44] = to_cv(nx3, ny3, np.full_like(nx3, 2.0))
    m3_north = np.zeros((H, W), dtype=bool)
    m3_north[4:44, 4:44] = True

    ez3, ey3 = np.meshgrid(np.linspace(-1.9, 0.45, 40), np.linspace(2.4, 0.2, 40))
    wp[3, 4:44, 50:90] = to_cv(np.full_like(ez3, 2.0), ey3, ez3)
    m3_east = np.zeros((H, W), dtype=bool)
    m3_east[4:44, 50:90] = True

    # Cameras placed strictly inside the L-shaped room
    ext = np.zeros((4, 3, 4), dtype=np.float32)
    cam_locs = [(-0.8, 1.55, 0.0), (0.0, 1.55, -0.8), (-0.5, 1.55, -0.5), (-0.4, 1.55, 0.4)]
    for s, (cx, cy, cz) in enumerate(cam_locs):
        ext[s, :3, :3] = np.eye(3)
        ext[s, :3, 3] = [-cx, cy, -cz]

    np.savez_compressed(tmp_path / "vggt_out.npz", world_points=wp, world_conf=wc, extrinsic=ext)
    np.savez_compressed(
        tmp_path / "masks.npz",
        frame_000=np.stack([m0_floor, m0_west], axis=0),
        frame_001=np.stack([m1_floor, m1_south, m1_sofa], axis=0),
        frame_002=np.stack([m2_inner_z, m2_inner_x, m2_door], axis=0),
        frame_003=np.stack([m3_north, m3_east], axis=0),
    )
    detections = {
        "frame_000.jpg": [
            {"label": "floor", "score": 0.80, "box_xyxy": [0, 48, 48, 96]},
            {"label": "wall", "score": 0.78, "box_xyxy": [48, 4, 88, 44]},
        ],
        "frame_001.jpg": [
            {"label": "floor", "score": 0.78, "box_xyxy": [5, 50, 45, 90]},
            {"label": "wall", "score": 0.76, "box_xyxy": [4, 4, 52, 44]},
            {"label": "sofa", "score": 0.82, "box_xyxy": [55, 55, 85, 85]},
        ],
        "frame_002.jpg": [
            {"label": "wall", "score": 0.75, "box_xyxy": [4, 4, 44, 44]},
            {"label": "wall", "score": 0.74, "box_xyxy": [4, 48, 44, 88]},
            {"label": "door", "score": 0.81, "box_xyxy": [50, 48, 85, 83]},
        ],
        "frame_003.jpg": [
            {"label": "wall", "score": 0.77, "box_xyxy": [4, 4, 44, 44]},
            {"label": "wall", "score": 0.76, "box_xyxy": [50, 4, 90, 44]},
        ],
    }
    with (tmp_path / "detections.json").open("w", encoding="utf-8") as f:
        json.dump(detections, f)

    out_glb = tmp_path / "l_room.glb"
    manifest, glb_path = reconstruct_from_phase0_dir(tmp_path, out_glb=out_glb)
    assert glb_path is not None and glb_path.is_file()
    assert len(manifest["walls"]) == 6
    assert len(manifest["floor"]["polygon_xz"]) == 6

    wall_lengths = sorted(
        math.hypot(w["end_xz"][0] - w["start_xz"][0], w["end_xz"][1] - w["start_xz"][1])
        for w in manifest["walls"]
    )
    expected = [1.5, 1.5, 2.5, 2.5, 4.0, 4.0]
    assert all(abs(a - b) <= 0.20 for a, b in zip(wall_lengths, expected)), f"Unexpected lengths: {wall_lengths}"

    loaded = trimesh.load(out_glb, force="scene")
    assert {"Floor", "Wall_01", "Wall_06", "Door_01", "Sofa_01"}.issubset(set(loaded.graph.nodes_geometry))


def test_hollow_l_shaped_counter_decomposes_into_wall_arms() -> None:
    # Build an L-shaped counter (2.4m along North wall + 1.8m along East wall, 0.5m deep)
    nx, nz = np.meshgrid(np.linspace(-1.2, 1.2, 24), np.linspace(1.5, 2.0, 10))
    ex, ez = np.meshgrid(np.linspace(0.7, 1.2, 10), np.linspace(0.0, 1.5, 18))
    xs = np.concatenate([nx.ravel(), ex.ravel()])
    zs = np.concatenate([nz.ravel(), ez.ravel()])
    pts = np.column_stack([xs, np.full_like(xs, 0.85), zs]).astype(np.float32)

    arms = _decompose_hollow_prop_points(pts, "counter")
    assert len(arms) == 2
    arm_extents = sorted(
        (
            round(float(np.ptp(a[:, 0])), 2),
            round(float(np.ptp(a[:, 2])), 2),
        )
        for a in arms
    )
    # Neither split arm should span the whole 2.4m x 2.0m center floor
    assert all(min(w, d) <= 0.75 for w, d in arm_extents), f"Un-split giant box: {arm_extents}"

    # Solid beds must stay whole
    bx, bz = np.meshgrid(np.linspace(-0.8, 0.8, 20), np.linspace(-1.0, 1.0, 20))
    bed_pts = np.column_stack([bx.ravel(), np.full(bx.size, 0.5), bz.ravel()]).astype(np.float32)
    assert len(_decompose_hollow_prop_points(bed_pts, "bed")) == 1


def test_wall_attachment_and_counter_appliance_seating() -> None:
    walls_cfg = [
        {"id": "Wall_North", "start_xz": [-2.0, 2.0], "end_xz": [2.0, 2.0], "thickness_m": 0.14, "openings": []}
    ]
    # Counter front-shell captured at z=1.55 (0.24m deep, leaving ~0.40m gap to inner face z=1.93)
    cx, cz, w_m, d_m, attached = _attach_wall_prop_flush("counter", 0.0, 1.55, 1.40, 0.24, 180.0, walls_cfg)
    assert attached is True
    assert abs((cz + 0.5 * d_m) - (2.0 - 0.07 - 0.005)) <= 0.01

    counter_prop = {
        "id": "Counter_01",
        "category": "counter",
        "center_xyz": [round(cx, 3), 0.45, round(cz, 3)],
        "size_whd": [round(w_m, 3), 0.90, round(d_m, 3)],
        "yaw_deg": 180.0,
    }
    low_cab = {
        "id": "Cabinet_01",
        "category": "cabinet",
        "center_xyz": [round(cx, 3), 0.38, round(cz - 0.1, 3)],
        "size_whd": [1.20, 0.76, 0.20],
        "yaw_deg": 180.0,
    }
    upper_cab = {
        "id": "Cabinet_02",
        "category": "cabinet",
        "center_xyz": [round(cx, 3), 1.70, 1.80],
        "size_whd": [0.80, 0.55, 0.30],
        "yaw_deg": 180.0,
        "elevation_m": 1.425,
    }
    sink = {
        "id": "Sink_01",
        "category": "sink",
        "center_xyz": [round(cx, 3), 0.76, round(cz, 3)],
        "size_whd": [0.50, 0.16, 0.45],
        "yaw_deg": 180.0,
        "elevation_m": 0.68,
    }
    result = _seat_counter_appliances_and_cleanup([counter_prop, low_cab, upper_cab, sink])
    ids = {p["id"] for p in result}
    assert "Cabinet_01" not in ids  # Redundant under-counter door box absorbed
    assert "Cabinet_02" in ids      # Upper wall cupboard preserved
    seated_sink = next(p for p in result if p["id"] == "Sink_01")
    assert seated_sink["elevation_m"] >= 0.88  # Raised flush onto 0.90m counter top


def test_multiframe_consensus_filters_single_frame_noise() -> None:
    rng = np.random.default_rng(1)
    pts_a = rng.uniform([-0.4, 0.0, 1.0], [0.4, 0.9, 1.6], size=(240, 3))
    pts_b = rng.uniform([0.8, 0.0, 1.0], [1.4, 0.9, 1.6], size=(240, 3))
    lifted = [
        # Single-frame weak hallucination (score 0.45 in frame 1 only -> dropped when total_keyframes=16)
        LiftedDetection("frame_001.jpg", 1, 0, "chair", "chair", 0.45, (0, 0, 10, 10), (480, 640), pts_a, pts_a),
        # Multi-frame corroborated stove (frames 2 & 3, score 0.54 -> kept)
        LiftedDetection("frame_002.jpg", 2, 0, "stove", "stove", 0.54, (0, 0, 10, 10), (480, 640), pts_b, pts_b),
        LiftedDetection("frame_003.jpg", 3, 0, "stove", "stove", 0.52, (0, 0, 10, 10), (480, 640), pts_b, pts_b),
    ]
    cams = np.zeros((16, 3), dtype=np.float64)
    props = _extract_props(lifted, cams, None, None, ceiling_height_m=2.5, total_keyframes=16)
    cats = [p["category"] for p in props]
    assert "stove" in cats
    assert "chair" not in cats


def test_calibration_ignores_short_cabinet_doors_and_cross_opening_overlap() -> None:
    rng = np.random.default_rng(3)
    # Ceiling is at 0.90 raw units, camera at y=0.52 raw units; under-counter cabinet "door" is only y=0.05..0.28
    ceil_pts = rng.uniform([-1.0, 0.88, -1.0], [1.0, 0.92, 1.0], size=(200, 3))
    short_door_pts = rng.uniform([0.2, 0.05, 0.5], [0.5, 0.28, 0.55], size=(500, 3))
    lifted = [
        LiftedDetection("frame_000.jpg", 0, 0, "ceiling", "ceiling", 0.80, (0, 0, 640, 100), (480, 640), ceil_pts, ceil_pts),
        LiftedDetection("frame_001.jpg", 1, 1, "door", "door", 0.42, (200, 260, 280, 420), (480, 640), short_door_pts, short_door_pts),
    ]
    wp = np.ones((2, 64, 64, 3), dtype=np.float32)
    cam = np.array([[0.0, 0.52, 0.0], [0.0, 0.52, 0.1]], dtype=np.float64)
    scale, _, src = calibrate_metric_scale(lifted, wp, None, cam, np.eye(3), 0.0, "crop")
    # Must fall back to ceiling_height instead of dividing 2.05 / 0.28 = 7.3 m/unit!
    assert src.startswith("ceiling_height_")
    assert scale < 3.5

    merged = _merge_1d_openings([
        {"type": "door", "id": "Door_01", "offset_m": 0.5, "width_m": 0.9, "sill_m": 0.0, "height_m": 2.0},
        {"type": "window", "id": "Window_01", "offset_m": 0.6, "width_m": 0.7, "sill_m": 1.0, "height_m": 0.8},
    ])
    assert len(merged) == 1 and merged[0]["id"] == "Door_01"


def test_l_counter_joining_overhang_clamping_and_bed_top_tv() -> None:
    w, h, d = _apply_prop_min_dimensions("chair", 0.65, 0.80, 0.22, 0.0)
    assert d >= 0.48

    c1 = {"id": "Counter_01", "category": "counter", "center_xyz": [-0.50, 0.445, 4.20], "size_whd": [2.00, 0.89, 0.76], "yaw_deg": 180.0}
    c2 = {"id": "Counter_02", "category": "counter", "center_xyz": [0.95, 0.455, 3.05], "size_whd": [1.30, 0.91, 0.70], "yaw_deg": -90.0}
    c3 = {"id": "Counter_03", "category": "counter", "center_xyz": [-1.45, 0.44, 2.55], "size_whd": [0.84, 0.88, 0.62], "yaw_deg": 0.0}
    mw = {"id": "Microwave_01", "category": "microwave", "center_xyz": [-2.02, 0.96, 2.55], "size_whd": [0.42, 0.26, 0.30], "yaw_deg": 0.0, "elevation_m": 0.83}
    bed = {"id": "Bed_01", "category": "bed", "center_xyz": [0.0, 0.365, -4.40], "size_whd": [1.60, 0.73, 1.90], "yaw_deg": 0.0}
    tv = {"id": "Tv_01", "category": "tv", "center_xyz": [0.35, 0.60, -4.20], "size_whd": [0.45, 0.24, 0.18], "yaw_deg": 0.0, "elevation_m": 0.48}

    out = _seat_counter_appliances_and_cleanup([c1, c2, c3, mw, bed, tv])
    by_id = {p["id"]: p for p in out}

    # L-counter corner meets without gap (Counter_01 reaches Counter_02 outer X edge; Counter_02 butts Counter_01 front Z)
    c1_xmax = by_id["Counter_01"]["center_xyz"][0] + 0.5 * by_id["Counter_01"]["size_whd"][0]
    c2_xmax = by_id["Counter_02"]["center_xyz"][0] + 0.5 * by_id["Counter_02"]["size_whd"][2]
    assert abs(c1_xmax - c2_xmax) <= 0.01
    c1_zmin = by_id["Counter_01"]["center_xyz"][2] - 0.5 * by_id["Counter_01"]["size_whd"][2]
    c2_zmax = by_id["Counter_02"]["center_xyz"][2] + 0.5 * by_id["Counter_02"]["size_whd"][0]
    assert abs(c1_zmin - c2_zmax) <= 0.01

    # Overhanging Microwave_01 clamped strictly inside Counter_03 top
    c3_xmin = by_id["Counter_03"]["center_xyz"][0] - 0.5 * by_id["Counter_03"]["size_whd"][0]
    mw_xmin = by_id["Microwave_01"]["center_xyz"][0] - 0.5 * by_id["Microwave_01"]["size_whd"][0]
    assert mw_xmin >= c3_xmin - 1e-3
    assert by_id["Microwave_01"]["elevation_m"] >= 0.875

    # Tv_01 lifted flush onto Bed_01 top surface (0.73m) instead of clipping inside mattress
    assert by_id["Tv_01"]["elevation_m"] >= 0.729


def test_opening_multiframe_consensus_filters_single_frame_artifacts() -> None:
    rng = np.random.default_rng(11)
    hw = (480, 640)
    floor_pts = rng.uniform([-2.0, 0.0, -2.0], [2.0, 0.01, 2.0], size=(600, 3))
    w_n = rng.uniform([-2.0, 0.1, 1.98], [2.0, 2.6, 2.02], size=(800, 3))
    w_s = rng.uniform([-2.0, 0.1, -2.02], [2.0, 2.6, -1.98], size=(800, 3))
    w_e = rng.uniform([1.98, 0.1, -2.0], [2.02, 2.6, 2.0], size=(800, 3))
    w_w = rng.uniform([-2.02, 0.1, -2.0], [-1.98, 2.6, 2.0], size=(800, 3))

    real_door = rng.uniform([-0.5, 0.05, 1.97], [0.4, 2.05, 2.03], size=(500, 3))
    fake_door = rng.uniform([-1.99, 0.25, -0.5], [-1.95, 1.50, 0.15], size=(500, 3))
    fake_win = rng.uniform([-1.5, 1.15, 1.97], [-0.9, 1.85, 2.03], size=(500, 3))
    real_win = rng.uniform([0.8, 1.05, 1.97], [1.6, 1.85, 2.03], size=(500, 3))

    lifted = [
        LiftedDetection("frame_000.jpg", 0, 0, "floor", "floor", 0.90, (0, 240, 640, 480), hw, floor_pts, floor_pts),
        LiftedDetection("frame_000.jpg", 0, 1, "wall", "wall", 0.85, (0, 0, 640, 260), hw, w_n, w_n),
        LiftedDetection("frame_001.jpg", 1, 0, "wall", "wall", 0.85, (0, 0, 640, 260), hw, w_s, w_s),
        LiftedDetection("frame_002.jpg", 2, 0, "wall", "wall", 0.85, (0, 0, 640, 260), hw, w_e, w_e),
        LiftedDetection("frame_003.jpg", 3, 0, "wall", "wall", 0.85, (0, 0, 640, 260), hw, w_w, w_w),
        LiftedDetection("frame_004.jpg", 4, 0, "door", "door", 0.52, (200, 50, 360, 450), hw, real_door, real_door),
        LiftedDetection("frame_005.jpg", 5, 0, "door", "door", 0.31, (200, 150, 310, 410), hw, fake_door, fake_door),
        LiftedDetection("frame_006.jpg", 6, 0, "window", "window", 0.42, (80, 100, 180, 260), hw, fake_win, fake_win),
        LiftedDetection("frame_007.jpg", 7, 0, "window", "window", 0.52, (360, 100, 480, 260), hw, real_win, real_win),
        LiftedDetection("frame_008.jpg", 8, 0, "window", "window", 0.55, (360, 100, 480, 260), hw, real_win, real_win),
    ]
    cams = np.zeros((16, 3), dtype=np.float64)
    _, walls_cfg = _extract_walls_floor_and_openings(lifted, cams, [], 2.75, None, None, room_shape="box", total_keyframes=16)
    ops = [op for w in walls_cfg for op in w["openings"]]
    assert sum(1 for o in ops if o["type"] == "door") == 1
    assert sum(1 for o in ops if o["type"] == "window") == 1


def test_elevated_upper_cupboard_not_suppressed_by_floor_counter() -> None:
    rng = np.random.default_rng(19)
    hw = (480, 640)
    ctr_pts = rng.uniform([-2.0, 0.05, 2.2], [-1.0, 0.88, 2.7], size=(400, 3))
    cab_pts = rng.uniform([-1.9, 1.72, 2.25], [-1.2, 2.32, 2.6], size=(400, 3))
    lifted = [
        LiftedDetection("frame_001.jpg", 1, 0, "counter", "counter", 0.55, (50, 220, 420, 440), hw, ctr_pts, ctr_pts),
        LiftedDetection("frame_002.jpg", 2, 0, "wardrobe", "wardrobe", 0.37, (80, 20, 360, 180), hw, cab_pts, cab_pts),
        LiftedDetection("frame_003.jpg", 3, 0, "cabinet", "cabinet", 0.35, (80, 20, 360, 180), hw, cab_pts, cab_pts),
    ]
    cams = np.zeros((16, 3), dtype=np.float64)
    props = _extract_props(lifted, cams, None, None, ceiling_height_m=2.9, total_keyframes=16)
    elevated = [p for p in props if float(p.get("elevation_m", 0.0)) >= 1.5]
    assert len(elevated) == 1 and elevated[0]["category"] == "cabinet"


def test_mirror_reflection_and_nested_window_filtering() -> None:
    items = [
        {"label": "mirror", "score": 0.45, "box_xyxy": [100.0, 120.0, 260.0, 620.0]},
        {"label": "door", "score": 0.37, "box_xyxy": [110.0, 140.0, 250.0, 600.0]},
        {"label": "window", "score": 0.40, "box_xyxy": [320.0, 80.0, 460.0, 420.0]},
        {"label": "window", "score": 0.31, "box_xyxy": [335.0, 100.0, 445.0, 400.0]},
        {"label": "wall", "score": 0.50, "box_xyxy": [0.0, 0.0, 478.0, 850.0]},
    ]
    kept = filter_frame_detections(items, image_hw=(850, 478), min_score=0.25)
    kept_labels = [(idx, lbl) for idx, lbl, _ in kept]
    assert kept_labels == [(2, "window"), (4, "wall")]
    assert normalize_label("water purifier") == "appliance"
    assert normalize_label("induction stove") == "stove"
    assert normalize_label("mirror") == "mirror"


def test_multi_cue_calibration_rejects_spurious_door_outlier() -> None:
    rng = np.random.default_rng(77)
    hw = (850, 478)
    # True scale = 3.0 m/unit: ceiling=0.883 (2.65m), counter=0.293 (0.88m), camera=0.52 (1.56m)
    # Spurious cropped door reads 0.50 units tall -> single-door scale = 4.10 (passes cam_y<=2.15 guard: 0.52*4.10=2.13)
    # Multi-cue cross-check against counter (~3.00) + ceiling (~3.00) must trigger multi_cue_scale (~3.00)
    ceil_pts = rng.uniform([-1.0, 0.87, -1.0], [1.0, 0.90, 1.0], size=(300, 3))
    cnt_pts = rng.uniform([-1.0, 0.02, 0.5], [1.0, 0.293, 0.9], size=(400, 3))
    bad_door_pts = rng.uniform([0.1, 0.02, 0.8], [0.5, 0.53, 0.85], size=(500, 3))
    lifted = [
        LiftedDetection("frame_000.jpg", 0, 0, "ceiling", "ceiling", 0.75, (0, 0, 478, 120), hw, ceil_pts, ceil_pts),
        LiftedDetection("frame_001.jpg", 1, 0, "counter", "counter", 0.60, (10, 400, 420, 750), hw, cnt_pts, cnt_pts),
        LiftedDetection("frame_002.jpg", 2, 0, "counter", "counter", 0.58, (10, 400, 420, 750), hw, cnt_pts, cnt_pts),
        LiftedDetection("frame_003.jpg", 3, 0, "counter", "counter", 0.62, (10, 400, 420, 750), hw, cnt_pts, cnt_pts),
        LiftedDetection("frame_004.jpg", 4, 0, "door", "door", 0.55, (100, 100, 320, 780), hw, bad_door_pts, bad_door_pts),
    ]
    wp = np.ones((5, 64, 64, 3), dtype=np.float32)
    cam = np.array([[0.0, 0.48, 0.0]] * 5, dtype=np.float64)
    scale, _, src = calibrate_metric_scale(lifted, wp, None, cam, np.eye(3), 0.0, "pad")
    assert src == "multi_cue_scale"
    assert 2.7 <= scale <= 3.3



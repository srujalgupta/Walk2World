"""Synthetic raw multi-window inference fixture generator (GT strictly isolated in evaluator!).

Writes real-format artifacts to disk:
    run_manifest.json, window_plan.json, global_frames.json,
    windows/window_XXX/{vggt_out.npz, vggt_checkpoint.json},
    shared_assets/detections/, shared_assets/masks/

Every window receives an INDEPENDENT random local Sim(3) transform (rotation,
translation, scale), point noise, camera noise, and optional missing/outlier points.
Ground truth is returned ONLY to the caller/evaluator — NEVER written inside run_dir!
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from scipy.spatial.transform import Rotation

from src.artifact_io import atomic_json, file_digest
from src.pose_graph import compose_sim3, invert_sim3
from src.window_planner import build_exact_frame_schedule


def generate_synthetic_multi_window_run(
    run_dir: str | Path,
    *,
    num_frames: int = 96,
    window_size: int = 16,
    overlap: int = 5,
    room_count: int = 4,
    point_noise_m: float = 0.01,
    outlier_frac: float = 0.0,
    scale_drift_range: tuple[float, float] = (0.85, 1.25),
    missing_final_window: bool = False,
    seed: int = 20270102,
) -> tuple[Path, dict[str, Any]]:
    """Create a realistic raw multi-window inference run on disk + isolated GT dict."""
    rng = np.random.default_rng(seed)
    rd = Path(run_dir)
    for sub in ("windows", "shared_assets/detections", "shared_assets/masks", "checkpoints", "diagnostics"):
        (rd / sub).mkdir(parents=True, exist_ok=True)

    # Continuous multi-room camera trajectory spanning `room_count` distinct rooms along +X
    # Each room is ~4.5 m wide with explicit doorway_crossing at room transitions
    room_types = ["living_room", "corridor", "kitchen", "bedroom"]
    room_objs = [["sofa", "tv"], [], ["stove", "refrigerator", "counter"], ["bed", "wardrobe"]]
    frames: list[dict[str, Any]] = []
    cam_world = np.zeros((num_frames, 3), dtype=np.float64)
    total_len = 4.2 * room_count
    for i in range(num_frames):
        frac = i / max(1, num_frames - 1)
        x = 0.8 + frac * total_len
        z = 1.8 + 0.55 * math.sin(i * 0.35)
        y = 1.55
        cam_world[i] = [x, y, z]
        ri = min(room_count - 1, int(frac * room_count))
        prev_ri = min(room_count - 1, int(((i - 1) / max(1, num_frames - 1)) * room_count)) if i > 0 else ri
        fid = f"gf_{i:04d}"
        frames.append({
            "global_frame_id": fid,
            "timestamp_s": round(i * (90.0 / max(1, num_frames)), 3),
            "doorway_crossing": (ri != prev_ri),
            "room_objects": room_objs[ri % len(room_objs)],
            "corridor_width_m": 1.2 if room_types[ri % len(room_types)] == "corridor" else None,
        })
        # Write deduplicated detection & mask metadata (NO ground truth pose/room_id!)
        det_list = [{"category": c, "score": 0.82, "box_xyxy": [10, 20, 120, 180]} for c in room_objs[ri % len(room_objs)]]
        atomic_json(rd / "shared_assets" / "detections" / f"{fid}.json", {"global_frame_id": fid, "detections": det_list})
        atomic_json(rd / "shared_assets" / "masks" / f"{fid}.json", {"global_frame_id": fid, "mask": {"count": len(det_list)}})

    # Generate fixed 3D landmark grid per frame (same scene geometry observed across windows!)
    h, w_px = 6, 6
    landmarks_per_frame: list[np.ndarray] = []
    for i in range(num_frames):
        cx, cy, cz = cam_world[i]
        gx, gy = np.meshgrid(np.linspace(-1.5, 1.5, w_px), np.linspace(-1.0, 1.0, h))
        dz = 1.6 + 0.35 * np.sin(gx * 1.3 + gy * 0.8)
        pts = np.stack([cx + gx, cy + gy, cz + dz], axis=-1)  # [H, W, 3]
        landmarks_per_frame.append(pts)

    frame_ids = [f["global_frame_id"] for f in frames]
    schedule = build_exact_frame_schedule(frame_ids, window_size=window_size, overlap=overlap, min_overlap=3)
    gt_window_local_to_global: dict[str, dict[str, Any]] = {}

    for wi, win in enumerate(schedule["windows"]):
        if missing_final_window and wi == len(schedule["windows"]) - 1:
            continue
        wid = win["window_id"]
        wdir = rd / "windows" / wid
        wdir.mkdir(parents=True, exist_ok=True)

        # Window 000 anchors global frame (identity); every other window gets random Sim(3)!
        if wi == 0:
            s_l2g = 1.0
            R_l2g = np.eye(3, dtype=np.float64)
            t_l2g = np.zeros(3, dtype=np.float64)
        else:
            s_l2g = float(rng.uniform(scale_drift_range[0], scale_drift_range[1]))
            yaw = float(rng.uniform(-35.0, 35.0))
            pitch = float(rng.uniform(-4.0, 4.0))
            R_l2g = Rotation.from_euler("yx", [yaw, pitch], degrees=True).as_matrix()
            t_l2g = rng.uniform(-3.0, 3.0, size=3)

        gt_tf = {"scale": s_l2g, "rotation_3x3": R_l2g.tolist(), "translation_xyz": t_l2g.tolist()}
        gt_window_local_to_global[wid] = gt_tf
        inv_tf = invert_sim3(gt_tf)
        s_g2l = float(inv_tf["scale"])
        R_g2l = np.asarray(inv_tf["rotation_3x3"], dtype=np.float64)
        t_g2l = np.asarray(inv_tf["translation_xyz"], dtype=np.float64)

        n_w = len(win["frame_ids"])
        wp = np.zeros((n_w, h, w_px, 3), dtype=np.float32)
        wc = np.full((n_w, h, w_px), 2.5, dtype=np.float32)
        ext = np.zeros((n_w, 3, 4), dtype=np.float32)
        intr = np.repeat(np.array([[500, 0, 259], [0, 500, 259], [0, 0, 1]], dtype=np.float32)[None, :, :], n_w, axis=0)

        for li, fid in enumerate(win["frame_ids"]):
            gi = int(fid.split("_")[1])
            pts_g = landmarks_per_frame[gi]
            pts_l = s_g2l * (pts_g @ R_g2l.T) + t_g2l
            if point_noise_m > 0:
                pts_l = pts_l + rng.normal(0.0, point_noise_m, size=pts_l.shape)
            if outlier_frac > 0:
                mask_o = rng.random(size=(h, w_px)) < outlier_frac
                pts_l[mask_o] += rng.uniform(1.5, 3.5, size=(int(np.sum(mask_o)), 3))
            wp[li] = pts_l.astype(np.float32)

            c_l = s_g2l * (cam_world[gi] @ R_g2l.T) + t_g2l
            R_w2c = R_g2l.T
            ext[li, :3, :3] = R_w2c.astype(np.float32)
            ext[li, :3, 3] = (-R_w2c @ c_l).astype(np.float32)

        npz_p = wdir / "vggt_out.npz"
        np.savez_compressed(npz_p, world_points=wp, world_conf=wc, extrinsic=ext, intrinsic=intr, preprocess_mode=np.array("pad"))
        atomic_json(wdir / "vggt_checkpoint.json", {
            "status": "complete",
            "window_id": wid,
            "frame_ids": win["frame_ids"],
            "vggt_sha256": file_digest(npz_p),
        })

    atomic_json(rd / "global_frames.json", {"schema_version": "synthetic_raw_v3_alpha3", "frames": frames})
    atomic_json(rd / "window_plan.json", {"schema_version": "synthetic_raw_v3_alpha3", "schedule": schedule})
    atomic_json(rd / "run_manifest.json", {
        "schema_version": "synthetic_raw_v3_alpha3",
        "backend": "synthetic_independent_local_frames",
        "status": "complete",
        "unique_frames": num_frames,
        "window_count": len(schedule["windows"]),
    })

    gt = {
        "num_frames": num_frames,
        "room_count": room_count,
        "window_count": len(schedule["windows"]),
        "window_local_to_global": gt_window_local_to_global,
        "camera_centers_world": cam_world.tolist(),
    }
    return rd, gt

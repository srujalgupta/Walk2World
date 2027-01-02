"""Adapter connecting real Walk2World raw inference caches to Engine V3.0 Alpha 2.

STRICT PROVENANCE LABELS:
- ``cached_single_cache_subset_replay``: overlapping subsets carved from ONE existing
  raw inference cache using original frame IDs. Verifies schema/coordinate/alignment/
  texture/export compatibility — does NOT prove independent VGGT windows align!
- ``synthetic_transform_of_cached_predictions``: applies an explicit synthetic Sim(3)
  transform to cached predictions to test alignment & pose-graph recovery.
- ``synthetic_connected_from_cached_rooms``: places authorized independent room
  reconstructions side by side synthetically for Studio/export testing. NEVER claims
  independent room videos form a genuinely connected real house.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from src.artifact_io import file_digest
from src.multi_room import align_windows_sim3_robust
from src.pose_graph import Sim3PoseGraph, compose_sim3, identity_sim3, invert_sim3


REQUIRED_CACHE_FILES = (
    "vggt_out.npz",
    "masks.npz",
    "detections.json",
    "inference_manifest.json",
    "keyframes/keyframes_meta.json",
)


def _camera_center_from_extrinsic(ext_3x4: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Convert VGGT world-to-camera ``[R | t]`` (3×4) into ``(center_xyz, R_c2w)``."""
    R = np.asarray(ext_3x4[:, :3], dtype=np.float64)
    t = np.asarray(ext_3x4[:, 3], dtype=np.float64)
    R_c2w = R.T
    center = -R_c2w @ t
    return center, R_c2w


def verify_and_load_inference_cache(
    cache_dir: str | Path,
    *,
    verify_digests: bool = True,
    require_pointcloud: bool = False,
) -> dict[str, Any]:
    """Load and strictly validate a real Walk2World inference directory."""
    d = Path(cache_dir)
    if not d.is_dir():
        raise FileNotFoundError(f"Inference cache directory missing: {d}")
    for rel in REQUIRED_CACHE_FILES:
        fp = d / rel
        if not fp.is_file() or fp.stat().st_size == 0:
            raise FileNotFoundError(f"Missing or empty required cache artifact: {rel}")
    if require_pointcloud and not (d / "pointcloud.ply").is_file():
        raise FileNotFoundError("Missing pointcloud.ply")

    inf_manifest = json.loads((d / "inference_manifest.json").read_text(encoding="utf-8"))
    if verify_digests:
        artifacts = inf_manifest.get("artifacts") or {}
        mismatches = []
        for rel, expected_sha in artifacts.items():
            fp = d / rel
            if not fp.is_file():
                mismatches.append({"file": rel, "reason": "missing"})
            elif file_digest(fp) != expected_sha:
                mismatches.append({"file": rel, "reason": "sha256_mismatch"})
        if mismatches:
            raise ValueError(f"Cache integrity verification failed: {mismatches[:5]}")

    kf_meta = json.loads((d / "keyframes" / "keyframes_meta.json").read_text(encoding="utf-8"))
    detections = json.loads((d / "detections.json").read_text(encoding="utf-8"))

    vz = np.load(d / "vggt_out.npz", allow_pickle=False)
    required_npz = {"world_points", "world_conf", "extrinsic", "intrinsic"}
    if not required_npz.issubset(set(vz.files)):
        raise ValueError(f"vggt_out.npz missing required keys: {sorted(required_npz - set(vz.files))}")

    wp = vz["world_points"]  # [S, H, W, 3]
    wc = vz["world_conf"]    # [S, H, W]
    ext = vz["extrinsic"]    # [S, 3, 4]
    intr = vz["intrinsic"]   # [S, 3, 3]
    prep_mode = str(vz["preprocess_mode"]) if "preprocess_mode" in vz.files else "pad"
    n_frames = int(wp.shape[0])
    if ext.shape[0] != n_frames or intr.shape[0] != n_frames or wc.shape[0] != n_frames:
        raise ValueError("Inconsistent frame count across VGGT arrays")

    mz = np.load(d / "masks.npz", allow_pickle=False)
    mask_keys = sorted(mz.files)
    if len(mask_keys) < n_frames:
        raise ValueError(f"Missing segmentation masks: found {len(mask_keys)}, expected {n_frames}")

    kfs = kf_meta.get("keyframes") or []
    cam_poses = []
    for i in range(n_frames):
        center, R_c2w = _camera_center_from_extrinsic(ext[i])
        kf_info = kfs[i] if i < len(kfs) else {"file": f"frame_{i:03d}.jpg"}
        cam_poses.append({
            "local_idx": i,
            "global_frame_id": f"{d.parent.name}:{kf_info.get('file', f'frame_{i:03d}.jpg')}",
            "frame_file": kf_info.get("file", f"frame_{i:03d}.jpg"),
            "timestamp_s": float(kf_info.get("timestamp_s", i)),
            "camera_center_raw": [round(float(v), 6) for v in center],
            "rotation_c2w": [[round(float(v), 6) for v in row] for row in R_c2w],
            "fx": round(float(intr[i, 0, 0]), 4),
            "fy": round(float(intr[i, 1, 1]), 4),
            "cx": round(float(intr[i, 0, 2]), 4),
            "cy": round(float(intr[i, 1, 2]), 4),
            "detection_count": len(detections.get(kf_info.get("file", f"frame_{i:03d}.jpg"), [])),
        })

    return {
        "cache_dir": str(d),
        "dataset_id": d.parent.name,
        "validation_kind": "cached_real_inference_read",
        "preprocess_mode": prep_mode,
        "frame_count": n_frames,
        "world_points_shape": list(wp.shape),
        "world_conf_stats": {
            "min": round(float(np.min(wc)), 4),
            "median": round(float(np.median(wc)), 4),
            "max": round(float(np.max(wc)), 4),
        },
        "depth_note": "VGGT does not export a standalone depth key; depth is derived from world_points transformed by extrinsic.",
        "mask_keys": mask_keys,
        "total_detections": sum(len(v) for v in detections.values()),
        "camera_poses": cam_poses,
        "inference_manifest": inf_manifest,
        "keyframes_meta": kf_meta,
        "detections": detections,
        # Keep memory light: caller reloads arrays only when sampling points
        "has_pointcloud_ply": (d / "pointcloud.ply").is_file(),
    }


def derive_camera_depth_map(world_points_frame: np.ndarray, extrinsic_3x4: np.ndarray) -> np.ndarray:
    """Compute camera-frame Z depth map ``[H, W]`` from VGGT ``world_points`` & ``extrinsic``."""
    R = np.asarray(extrinsic_3x4[:, :3], dtype=np.float32)
    t = np.asarray(extrinsic_3x4[:, 3], dtype=np.float32)
    pts_cam = world_points_frame @ R.T + t
    return pts_cam[:, :, 2]


def replay_cached_cache_as_overlapping_windows(
    cache_dir: str | Path,
    *,
    subset_size: int = 10,
    overlap: int = 4,
    synthetic_transform: dict[str, Any] | None = None,
    sample_points_per_frame: int = 40,
) -> dict[str, Any]:
    """Carve one authorized real cache into overlapping subsets and test real Sim(3) + pose graph.

    Explicitly tagged ``cached_single_cache_subset_replay`` (or
    ``synthetic_transform_of_cached_predictions`` when perturbed). NEVER claims
    independent-window real-world VGGT validation!
    """
    info = verify_and_load_inference_cache(cache_dir, verify_digests=True)
    n = info["frame_count"]
    if n < subset_size or overlap >= subset_size or overlap < 3:
        raise ValueError(f"Invalid subset_size={subset_size}, overlap={overlap} for n={n} frames")

    d = Path(cache_dir)
    vz = np.load(d / "vggt_out.npz", allow_pickle=False)
    wp = vz["world_points"]
    wc = vz["world_conf"]
    ext = vz["extrinsic"]

    w0_idx = list(range(0, subset_size))
    w1_start = subset_size - overlap
    w1_idx = list(range(w1_start, min(n, w1_start + subset_size)))
    shared_idx = [i for i in w0_idx if i in set(w1_idx)]

    # Sample high-confidence 3D correspondences strictly from SHARED frames (original correspondence!)
    src_pts = []
    dst_pts = []
    weights = []
    h, w_px = wp.shape[1], wp.shape[2]
    ys = np.linspace(int(h * 0.15), int(h * 0.85), max(4, int(math.sqrt(sample_points_per_frame)))).astype(int)
    xs = np.linspace(int(w_px * 0.15), int(w_px * 0.85), max(4, int(math.sqrt(sample_points_per_frame)))).astype(int)

    for fi in shared_idx:
        for yy in ys:
            for xx in xs:
                p = wp[fi, yy, xx].astype(np.float64)
                c = float(wc[fi, yy, xx])
                if not np.all(np.isfinite(p)) or c < 0.5:
                    continue
                src_pts.append(p)
                dst_pts.append(p)
                weights.append(min(10.0, c))

    src_arr = np.asarray(src_pts, dtype=np.float64)
    dst_arr = np.asarray(dst_pts, dtype=np.float64)
    w_arr = np.asarray(weights, dtype=np.float64)
    v_kind = "cached_single_cache_subset_replay"

    if synthetic_transform is not None:
        v_kind = "synthetic_transform_of_cached_predictions"
        s_t = float(synthetic_transform["scale"])
        R_t = np.asarray(synthetic_transform["rotation_3x3"], dtype=np.float64)
        t_t = np.asarray(synthetic_transform["translation_xyz"], dtype=np.float64)
        # Apply forward transform to w1 points so aligning w1 -> w0 recovers inverse
        dst_arr = s_t * (src_arr @ R_t.T) + t_t
        if synthetic_transform.get("noise_sigma_m", 0.0) > 0:
            rng = np.random.default_rng(int(synthetic_transform.get("seed", 42)))
            dst_arr = dst_arr + rng.normal(0.0, float(synthetic_transform["noise_sigma_m"]), size=dst_arr.shape)

    align_res = align_windows_sim3_robust(
        src_arr,
        dst_arr,
        weights=w_arr,
        inlier_threshold_m=0.20,
        min_inliers=6,
        min_inlier_ratio=0.50,
    )

    pg = Sim3PoseGraph()
    pg.add_node("window_000", identity_sim3(), is_anchor=True)
    pg.add_node("window_001", identity_sim3())
    pg_report: dict[str, Any] = {"status": "skipped_alignment_rejected"}
    if align_res["accepted"]:
        rel_01 = {
            "scale": align_res["scale"],
            "rotation_3x3": align_res["rotation_3x3"],
            "translation_xyz": align_res["translation_xyz"],
        }
        pg.add_edge("window_000", "window_001", rel_01, edge_type="shared_frame", confidence=align_res["overlap_quality"])
        pg.initialize_from_odometry()
        pg_report = pg.optimize()

    # Check shared-frame depth sanity on first shared frame
    d_map = derive_camera_depth_map(wp[shared_idx[0]], ext[shared_idx[0]])
    finite_d = d_map[np.isfinite(d_map)]

    return {
        "schema_version": "w2w_cached_replay_v3_alpha2",
        "dataset_id": info["dataset_id"],
        "validation_kind": v_kind,
        "independent_vggt_windows": False,
        "disclaimer": (
            "Subset split of ONE existing cached VGGT prediction. Confirms adapter/coordinate/"
            "alignment/pose-graph compatibility, NOT independent-window real-world generalization."
        ),
        "source_frame_count": n,
        "window_000_frames": w0_idx,
        "window_001_frames": w1_idx,
        "shared_frame_indices": shared_idx,
        "shared_global_frame_ids": [info["camera_poses"][i]["global_frame_id"] for i in shared_idx],
        "correspondence_count": int(len(src_arr)),
        "depth_derived_stats": {
            "min_m": round(float(np.min(finite_d)), 4) if len(finite_d) else None,
            "median_m": round(float(np.median(finite_d)), 4) if len(finite_d) else None,
            "max_m": round(float(np.max(finite_d)), 4) if len(finite_d) else None,
        },
        "alignment": align_res,
        "pose_graph": pg_report,
        "detection_total": info["total_detections"],
        "mask_count": len(info["mask_keys"]),
        "has_pointcloud_ply": info["has_pointcloud_ply"],
    }

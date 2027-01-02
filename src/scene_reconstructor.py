"""Convert Phase 0 VGGT + Grounding DINO + SAM 2 outputs into a Walk2World scene_manifest.json."""

from __future__ import annotations

from src.opening_evidence import storage_conflicts

import argparse
import json
import math
import re
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from scipy.spatial import cKDTree

from src.room_builder import export_manifest_to_glb, render_floorplan_diagram
from src.artifact_io import atomic_json
from src.asset_lifecycle import retain_asset_assignments
from src.opening_diagnostics import OpeningTrace

ARCHITECTURE_LABELS = {"floor", "wall", "ceiling"}
OPENING_LABELS = {"door", "window"}
SURFACE_BLOCKER_LABELS = {"mirror", "curtain", "blinds"}
PROP_LABELS = {
    "bed",
    "chair",
    "sofa",
    "desk",
    "table",
    "cabinet",
    "wardrobe",
    "counter",
    "refrigerator",
    "stove",
    "sink",
    "microwave",
    "appliance",
    "tv",
    "lamp",
    "bookshelf",
    "rug",
}
ELEVATED_PROP_LABELS = {"tv", "monitor", "microwave", "sink", "stove", "appliance", "bookshelf"}

COMPOUND_OVERRIDES: dict[str, str] = {
    "wall window": "wall",
    "window wall": "wall",
    "wall ceiling": "wall",
    "ceiling wall": "ceiling",
    "floor wall": "floor",
    "door cabinet": "cabinet",
    "cabinet door": "cabinet",
    "door wardrobe": "wardrobe",
    "wardrobe door": "wardrobe",
    "closet door": "wardrobe",
    "door closet": "wardrobe",
    "door refrigerator": "refrigerator",
    "refrigerator door": "refrigerator",
    "cabinet refrigerator": "refrigerator",
    "refrigerator cabinet": "refrigerator",
    "kitchen counter": "counter",
    "desk counter": "counter",
    "counter desk": "counter",
    "desk cabinet counter": "counter",
    "counter cabinet": "counter",
    "cabinet counter": "counter",
    "counter table": "counter",
    "table counter": "counter",
    "stove counter": "stove",
    "counter stove": "stove",
    "kitchen sink": "sink",
    "desk table": "desk",
    "table desk": "desk",
    "desk cabinet": "cabinet",
    "cabinet desk": "cabinet",
    "chair sofa": "chair",
    "sofa chair": "sofa",
    "couch chair": "chair",
    "chair couch": "chair",
    "bed chair": "chair",
    "chair bed": "chair",
    "bed chair sofa": "chair",
    "coffee table": "table",
    "dining table": "table",
    "side table": "table",
    "bed frame": "bed",
    "tv stand": "cabinet",
    "television stand": "cabinet",
}

LABEL_ALIASES: dict[str, str] = {
    "couch": "sofa",
    "loveseat": "sofa",
    "settee": "sofa",
    "armchair": "chair",
    "stool": "chair",
    "office chair": "chair",
    "nightstand": "cabinet",
    "dresser": "cabinet",
    "chest": "cabinet",
    "drawer": "cabinet",
    "cupboard": "cabinet",
    "shelf": "bookshelf",
    "bookcase": "bookshelf",
    "closet": "wardrobe",
    "almirah": "wardrobe",
    "countertop": "counter",
    "island": "counter",
    "kitchen island": "counter",
    "fridge": "refrigerator",
    "freezer": "refrigerator",
    "oven": "stove",
    "cooktop": "stove",
    "gas stove": "stove",
    "range": "stove",
    "basin": "sink",
    "dishwasher": "appliance",
    "washing machine": "appliance",
    "television": "tv",
    "monitor": "tv",
    "screen": "tv",
    "laptop": "tv",
    "doorway": "door",
    "workdesk": "desk",
    "study table": "desk",
    "carpet": "rug",
    "induction stove": "stove",
    "range hood": "appliance",
    "chimney": "appliance",
    "water purifier": "appliance",
    "water dispenser": "appliance",
    "air conditioner": "appliance",
    "exhaust fan": "appliance",
    "mirror": "mirror",
    "curtain": "curtain",
    "blinds": "blinds",
}

COMPATIBLE_MERGE_GROUPS: dict[str, str] = {
    "bed": "bed",
    "chair": "chair",
    "sofa": "sofa",
    "desk": "desk_table",
    "table": "desk_table",
    "cabinet": "storage",
    "wardrobe": "storage",
    "bookshelf": "storage",
    "counter": "counter",
    "refrigerator": "refrigerator",
    "stove": "stove",
    "sink": "sink",
    "microwave": "microwave",
    "appliance": "appliance",
    "tv": "tv",
    "lamp": "lamp",
    "rug": "rug",
}

DEFAULT_PROP_COLORS: dict[str, list[int]] = {
    "bed": [92, 128, 178, 255],
    "chair": [64, 72, 86, 255],
    "desk": [168, 126, 86, 255],
    "table": [168, 126, 86, 255],
    "sofa": [110, 130, 118, 255],
    "cabinet": [145, 102, 68, 255],
    "wardrobe": [132, 98, 72, 255],
    "counter": [182, 176, 166, 255],
    "refrigerator": [195, 202, 210, 255],
    "stove": [62, 66, 74, 255],
    "sink": [175, 184, 192, 255],
    "microwave": [52, 56, 64, 255],
    "appliance": [180, 185, 192, 255],
    "tv": [38, 42, 52, 255],
    "lamp": [220, 200, 150, 255],
    "bookshelf": [140, 105, 72, 255],
}


@dataclass
class LiftedDetection:
    """Single 2D detection lifted into aligned 3D space."""

    frame_name: str
    frame_idx: int
    det_idx: int
    raw_label: str
    label: str
    score: float
    box_xyxy: tuple[float, float, float, float]
    image_hw: tuple[int, int]
    points_raw: np.ndarray
    points_aligned: np.ndarray = field(default_factory=lambda: np.empty((0, 3), dtype=np.float32))


def normalize_label(raw_label: str) -> str:
    """Normalize compound or noisy Grounding DINO labels into canonical Walk2World classes."""
    cleaned = re.sub(r"[^a-z0-9\s]+", " ", str(raw_label).lower()).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return "unknown"

    if cleaned in COMPOUND_OVERRIDES:
        return COMPOUND_OVERRIDES[cleaned]
    if cleaned in LABEL_ALIASES:
        return LABEL_ALIASES[cleaned]
    if cleaned in ARCHITECTURE_LABELS or cleaned in OPENING_LABELS or cleaned in PROP_LABELS:
        return cleaned

    tokens = [LABEL_ALIASES.get(tok, tok) for tok in cleaned.split()]
    # Disambiguate multi-token labels deterministically
    tok_set = set(tokens)
    if "wall" in tok_set and "window" in tok_set:
        return "wall"
    if ("cabinet" in tok_set or "wardrobe" in tok_set) and "door" in tok_set:
        return "wardrobe" if "wardrobe" in tok_set else "cabinet"
    for appliance in ("stove", "sink", "microwave"):
        if appliance in tok_set:
            return appliance
    if "counter" in tok_set and ({"desk", "table", "cabinet", "wardrobe"} & tok_set):
        return "counter"
    if "chair" in tok_set and "bed" in tok_set:
        return "chair"

    for tok in tokens:
        if tok in SURFACE_BLOCKER_LABELS:
            return tok
    for tok in tokens:
        if tok in PROP_LABELS:
            return tok
    for tok in tokens:
        if tok in OPENING_LABELS:
            return tok
    for tok in tokens:
        if tok in ARCHITECTURE_LABELS:
            return tok
    return tokens[0]


def _box_iou_and_containment(
    box_a: tuple[float, float, float, float],
    box_b: tuple[float, float, float, float],
) -> tuple[float, float]:
    """Return (iou, fraction_of_a_inside_b) for xyxy boxes."""
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    area_a = max(1e-6, (ax2 - ax1) * (ay2 - ay1))
    area_b = max(1e-6, (bx2 - bx1) * (by2 - by1))
    union = max(1e-6, area_a + area_b - inter)
    return inter / union, inter / area_a


def filter_frame_detections(
    items: list[dict[str, Any]],
    image_hw: tuple[int, int],
    min_score: float = 0.25,
    reject=None,
) -> list[tuple[int, str, dict[str, Any]]]:
    """Normalize labels and suppress obvious 2D wall/cabinet false-positive overlaps."""
    h_img, w_img = image_hw
    img_area = float(max(1, h_img * w_img))

    normalized: list[tuple[int, str, float, tuple[float, float, float, float], dict[str, Any]]] = []
    for idx, it in enumerate(items):
        score = float(it.get("score", 0.0))
        if score < min_score:
            if reject:
                reject(idx, "low_detection_score")
            continue
        lbl = normalize_label(it.get("label", ""))
        box = tuple(float(v) for v in it["box_xyxy"])
        normalized.append((idx, lbl, score, box, it))

    kept: list[tuple[int, str, dict[str, Any]]] = []
    for idx, lbl, score, box, it in normalized:
        bx1, by1, bx2, by2 = box
        box_area = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
        area_frac = box_area / img_area

        if lbl in SURFACE_BLOCKER_LABELS:
            continue

        if lbl == "window":
            # Full-frame "window" boxes covering >= 82% of frame or shadowing a higher-scored wall are spurious
            if area_frac >= 0.82:
                if reject:
                    reject(idx, "full_frame_window")
                continue
            dup_wall = any(
                other_lbl == "wall" and other_score >= score - 0.02 and _box_iou_and_containment(box, other_box)[0] >= 0.72
                for other_idx, other_lbl, other_score, other_box, _ in normalized
                if other_idx != idx
            )
            if dup_wall:
                if reject:
                    reject(idx, "wall_duplicate")
                continue
            # Suppress nested lower-scored duplicate window boxes (e.g. curtain folds inside one window)
            nested_win = any(
                other_lbl == "window"
                and (other_score > score or (other_score == score and other_idx < idx))
                and (
                    _box_iou_and_containment(box, other_box)[1] >= 0.65
                    or _box_iou_and_containment(box, other_box)[0] >= 0.55
                )
                for other_idx, other_lbl, other_score, other_box, _ in normalized
                if other_idx != idx
            )
            if nested_win:
                if reject:
                    reject(idx, "nested_window")
                continue
            inside_mirror = any(
                other_lbl == "mirror"
                and _box_iou_and_containment(box, other_box)[1] >= 0.55
                for other_idx, other_lbl, other_score, other_box, _ in normalized
                if other_idx != idx
            )
            if inside_mirror:
                if reject:
                    reject(idx, "mirror")
                continue

        if lbl == "door":
            # Reflected doorways inside a mirror must never punch room walls
            inside_mirror = any(
                other_lbl == "mirror"
                and _box_iou_and_containment(box, other_box)[1] >= 0.55
                for other_idx, other_lbl, other_score, other_box, _ in normalized
                if other_idx != idx
            )
            if inside_mirror:
                if reject:
                    reject(idx, "mirror")
                continue
            # Cabinet/wardrobe/refrigerator door detections inside a higher-scoring appliance/cabinet should not punch room walls
            inside_storage = any(
                other_lbl in {"cabinet", "wardrobe", "refrigerator", "appliance"}
                and other_score >= score + 0.05
                and _box_iou_and_containment(box, other_box)[1] >= 0.65
                for other_idx, other_lbl, other_score, other_box, _ in normalized
                if other_idx != idx
            )
            if inside_storage:
                if reject:
                    reject(idx, "storage_overlap")
                continue

        kept.append((idx, lbl, it))
    return kept


def compute_vggt_crop_params(
    orig_hw: tuple[int, int],
    vggt_hw: tuple[int, int],
    mode: str = "crop",
) -> dict[str, float]:
    """Compute forward/inverse mapping parameters between original mask space and VGGT grid space."""
    h_orig, w_orig = orig_hw
    h_vggt, w_vggt = vggt_hw
    if mode == "stretch" or orig_hw == vggt_hw:
        return {
            "scale_x": w_vggt / float(w_orig),
            "scale_y": h_vggt / float(h_orig),
            "offset_x": 0.0,
            "offset_y": 0.0,
            "resized_w": float(w_vggt),
            "resized_h": float(h_vggt),
            "pad_x": 0.0,
            "pad_y": 0.0,
        }

    if mode == "pad":
        target = max(h_vggt, w_vggt)
        if w_orig >= h_orig:
            new_w = target
            new_h = max(14, int(round(h_orig * (new_w / float(w_orig)) / 14.0)) * 14)
        else:
            new_h = target
            new_w = max(14, int(round(w_orig * (new_h / float(h_orig)) / 14.0)) * 14)
        pad_x = max(0, (w_vggt - new_w) // 2)
        pad_y = max(0, (h_vggt - new_h) // 2)
        return {
            "scale_x": new_w / float(w_orig),
            "scale_y": new_h / float(h_orig),
            "offset_x": float(-pad_x),
            "offset_y": float(-pad_y),
            "resized_w": float(new_w),
            "resized_h": float(new_h),
            "pad_x": float(pad_x),
            "pad_y": float(pad_y),
        }

    # VGGT default mode == "crop"
    new_w = w_vggt
    new_h = max(14, int(round(h_orig * (new_w / float(w_orig)) / 14.0)) * 14)
    start_y = max(0, (new_h - h_vggt) // 2)
    return {
        "scale_x": new_w / float(w_orig),
        "scale_y": new_h / float(h_orig),
        "offset_x": 0.0,
        "offset_y": float(start_y),
        "resized_w": float(new_w),
        "resized_h": float(new_h),
        "pad_x": 0.0,
        "pad_y": 0.0,
    }


def infer_vggt_preprocess_mode(
    world_conf: np.ndarray,
    orig_hw: tuple[int, int],
    explicit_mode: str | None = None,
) -> str:
    """Infer whether VGGT used 'crop', 'pad', or 'stretch' from metadata or confidence borders."""
    if explicit_mode and explicit_mode != "auto":
        return explicit_mode

    _, h_vggt, w_vggt = world_conf.shape
    h_orig, w_orig = orig_hw
    if (h_orig, w_orig) == (h_vggt, w_vggt):
        return "stretch"

    if h_vggt == w_vggt and h_orig != w_orig:
        margin = max(8, w_vggt // 12)
        if h_orig > w_orig:
            left_std = float(np.std(world_conf[0, :, :margin]))
            right_std = float(np.std(world_conf[0, :, -margin:]))
            mid_std = float(np.std(world_conf[0, :, w_vggt // 4 : 3 * w_vggt // 4]))
            if left_std < 1e-4 and right_std < 1e-4 and mid_std > 1e-3:
                return "pad"
        else:
            top_std = float(np.std(world_conf[0, :margin, :]))
            bot_std = float(np.std(world_conf[0, -margin:, :]))
            mid_std = float(np.std(world_conf[0, h_vggt // 4 : 3 * h_vggt // 4, :]))
            if top_std < 1e-4 and bot_std < 1e-4 and mid_std > 1e-3:
                return "pad"
        return "crop"

    return "crop"


def map_mask_to_vggt(mask: np.ndarray, vggt_hw: tuple[int, int], mode: str = "crop") -> np.ndarray:
    """Map an original-resolution boolean mask (H_orig, W_orig) onto VGGT's (H_vggt, W_vggt) grid."""
    h_vggt, w_vggt = vggt_hw
    h_orig, w_orig = mask.shape[:2]
    if (h_orig, w_orig) == (h_vggt, w_vggt):
        return mask.astype(bool)

    params = compute_vggt_crop_params((h_orig, w_orig), (h_vggt, w_vggt), mode=mode)
    rw = int(round(params["resized_w"]))
    rh = int(round(params["resized_h"]))
    resized = cv2.resize(mask.astype(np.uint8), (rw, rh), interpolation=cv2.INTER_NEAREST)

    if mode == "pad":
        canvas = np.zeros((h_vggt, w_vggt), dtype=bool)
        px = int(round(params["pad_x"]))
        py = int(round(params["pad_y"]))
        y_end = min(h_vggt, py + rh)
        x_end = min(w_vggt, px + rw)
        canvas[py:y_end, px:x_end] = resized[: y_end - py, : x_end - px] > 0
        return canvas

    sy = int(round(params["offset_y"]))
    sx = int(round(params["offset_x"]))
    cropped = resized[sy : sy + h_vggt, sx : sx + w_vggt]
    if cropped.shape != (h_vggt, w_vggt):
        out = np.zeros((h_vggt, w_vggt), dtype=bool)
        ch, cw = min(h_vggt, cropped.shape[0]), min(w_vggt, cropped.shape[1])
        out[:ch, :cw] = cropped[:ch, :cw] > 0
        return out
    return cropped > 0


def _parse_frame_index(frame_name: str, fallback_idx: int) -> int:
    match = re.search(r"(\d+)", Path(frame_name).stem)
    return int(match.group(1)) if match else fallback_idx


def _estimate_approx_up(extrinsic: np.ndarray | None) -> np.ndarray:
    """Estimate coarse world UP vector from OpenCV-style camera extrinsics (-Y_cam)."""
    if extrinsic is None or len(extrinsic) == 0:
        return np.array([0.0, -1.0, 0.0], dtype=np.float64)
    cam_ups = -extrinsic[:, 1, :3].astype(np.float64)
    mean_up = cam_ups.mean(axis=0)
    norm = float(np.linalg.norm(mean_up))
    if norm < 1e-6:
        return np.array([0.0, -1.0, 0.0], dtype=np.float64)
    return mean_up / norm


def _fit_single_ransac_plane(
    points: np.ndarray,
    approx_up: np.ndarray,
    dist_thresh: float,
    num_iters: int = 500,
    min_up_dot: float = 0.80,
    seed: int = 42,
) -> tuple[np.ndarray, float, np.ndarray] | None:
    """Fit the dominant nearly-horizontal plane in points via RANSAC + SVD refinement."""
    if len(points) < 20:
        return None
    rng = np.random.default_rng(seed)
    n_pts = len(points)
    sample_pool = points if n_pts <= 20000 else points[rng.choice(n_pts, 20000, replace=False)]

    best_inliers_sample: np.ndarray | None = None
    best_count = 0
    for _ in range(num_iters):
        idx = rng.choice(len(sample_pool), size=3, replace=False)
        p0, p1, p2 = sample_pool[idx]
        normal = np.cross(p1 - p0, p2 - p0)
        n_len = float(np.linalg.norm(normal))
        if n_len < 1e-7:
            continue
        normal /= n_len
        if float(np.dot(normal, approx_up)) < 0.0:
            normal = -normal
        if float(np.dot(normal, approx_up)) < min_up_dot:
            continue
        d_val = -float(np.dot(normal, p0))
        inliers = np.abs(sample_pool @ normal + d_val) <= dist_thresh
        cnt = int(inliers.sum())
        if cnt > best_count:
            best_count = cnt
            best_inliers_sample = inliers

    if best_inliers_sample is None or best_count < 10:
        return None

    # Recompute exact normal via SVD on full-point inliers
    rough_pts = sample_pool[best_inliers_sample]
    centroid = rough_pts.mean(axis=0)
    _, _, vt = np.linalg.svd(rough_pts - centroid, full_matrices=False)
    n_ref = vt[-1]
    if float(np.dot(n_ref, approx_up)) < 0.0:
        n_ref = -n_ref
    d_ref = -float(np.dot(n_ref, centroid))
    full_inliers = np.abs(points @ n_ref + d_ref) <= dist_thresh
    if int(full_inliers.sum()) >= 15:
        pts_in = points[full_inliers]
        centroid = pts_in.mean(axis=0)
        _, _, vt = np.linalg.svd(pts_in - centroid, full_matrices=False)
        n_ref = vt[-1]
        if float(np.dot(n_ref, approx_up)) < 0.0:
            n_ref = -n_ref
        d_ref = -float(np.dot(n_ref, centroid))
        full_inliers = np.abs(points @ n_ref + d_ref) <= dist_thresh
    return n_ref.astype(np.float64), d_ref, full_inliers


def fit_floor_plane_ransac(
    floor_clusters: list[np.ndarray],
    all_points: np.ndarray,
    extrinsic: np.ndarray | None = None,
    dist_thresh: float | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fit the lowest well-supported horizontal floor plane, rejecting elevated bed/table false floors.

    Returns (floor_normal_up, floor_inlier_points, approx_up).
    """
    approx_up = _estimate_approx_up(extrinsic)
    scene_span = float(np.linalg.norm(np.percentile(all_points, 98, axis=0) - np.percentile(all_points, 2, axis=0)))
    thresh = dist_thresh if dist_thresh is not None else max(0.012, 0.012 * scene_span)

    if extrinsic is not None and len(extrinsic) > 0:
        cam_centers = np.array([-e[:3, :3].T @ e[:3, 3] for e in extrinsic], dtype=np.float64)
        cam_center_mean = cam_centers.mean(axis=0)
    else:
        cam_center_mean = np.median(all_points, axis=0) + 0.2 * scene_span * approx_up

    valid_clusters = [c for c in floor_clusters if len(c) >= 120]
    if valid_clusters:
        pool = np.vstack(valid_clusters).astype(np.float64)
        # Run up to 2 RANSAC passes to uncover both real floor and any large elevated false floor (e.g., bed)
        candidates: list[tuple[np.ndarray, float, np.ndarray]] = []
        remaining = pool
        for pass_idx in range(2):
            if len(remaining) < 120:
                break
            res = _fit_single_ransac_plane(remaining, approx_up, dist_thresh=thresh, seed=42 + pass_idx)
            if res is None:
                break
            n_cand, d_cand, inl_mask = res
            inlier_pts = remaining[inl_mask]
            if len(inlier_pts) >= max(200, int(0.03 * len(pool))):
                candidates.append((n_cand, d_cand, inlier_pts))
            remaining = remaining[~inl_mask]

        if candidates:
            # Filter out planes that sit above cameras, then pick the lowest horizontal plane
            below_cam = [c for c in candidates if float(np.dot(cam_center_mean, c[0]) + c[1]) > 0.02 * scene_span]
            chosen_pool = below_cam if below_cam else candidates
            # Lowest plane along approx_up has smallest signed height at centroid
            best = min(chosen_pool, key=lambda c: float(np.median(c[2] @ approx_up)))
            return best[0], best[2], approx_up

    # Fallback: bottom 15% of all points along approx_up
    heights = all_points @ approx_up
    cutoff = float(np.percentile(heights, 15))
    low_pts = all_points[heights <= cutoff].astype(np.float64)
    if len(low_pts) > 30000:
        step = max(1, len(low_pts) // 30000)
        low_pts = low_pts[::step]
    res = _fit_single_ransac_plane(low_pts, approx_up, dist_thresh=thresh, seed=99)
    if res is not None:
        return res[0], low_pts[res[2]], approx_up
    return approx_up, low_pts, approx_up


def compute_leveling_transform(
    floor_normal_up: np.ndarray,
    floor_inliers: np.ndarray,
) -> tuple[np.ndarray, float, float]:
    """Compute right-handed rotation R_level (up -> +Y) and floor Y offset so floor sits at Y=0."""
    up = np.asarray(floor_normal_up, dtype=np.float64)
    up = up / max(1e-8, float(np.linalg.norm(up)))

    fwd = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    if abs(float(np.dot(fwd, up))) > 0.92:
        fwd = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    fwd = fwd - float(np.dot(fwd, up)) * up
    fwd /= max(1e-8, float(np.linalg.norm(fwd)))

    right = np.cross(up, fwd)
    right /= max(1e-8, float(np.linalg.norm(right)))
    R_level = np.stack([right, up, fwd], axis=0)

    floor_y_raw = float(np.median((floor_inliers @ R_level.T)[:, 1]))
    tilt_deg = float(np.degrees(np.arccos(np.clip(abs(up[1]), -1.0, 1.0))))
    return R_level, floor_y_raw, tilt_deg


def _fit_2d_line_thickness(pts_xz: np.ndarray) -> tuple[np.ndarray, float, float]:
    """Return (unit_normal_xz, thickness_std, tangent_span_p10_p90) for a 2D point cloud."""
    med = np.median(pts_xz, axis=0)
    centered = pts_xz - med
    _, _, vt = np.linalg.svd(centered, full_matrices=False)
    tangent = vt[0]
    normal = vt[1]
    thick = float(np.std(centered @ normal))
    proj_t = centered @ tangent
    span = float(np.percentile(proj_t, 90) - np.percentile(proj_t, 10))
    return normal, thick, span


def estimate_manhattan_yaw(
    lifted_detections: list[LiftedDetection],
    y_room_span: float,
    scene_xz_span: float,
) -> float:
    """Estimate dominant Manhattan yaw rotation angle (radians) using a smoothed 1-degree histogram mode."""
    hist = np.zeros(90, dtype=np.float64)
    samples: list[tuple[float, float]] = []

    y_min_trim = 0.06 * max(1e-4, y_room_span)
    max_thick = max(0.03, 0.05 * scene_xz_span)
    min_span = max(0.04, 0.04 * scene_xz_span)

    for det in lifted_detections:
        if det.label not in {"wall", "door"} or det.score < 0.28:
            continue
        pts = det.points_aligned
        pts = pts[pts[:, 1] >= y_min_trim]
        if len(pts) < 250:
            continue
        normal, thick, span = _fit_2d_line_thickness(pts[:, [0, 2]])
        if thick <= max_thick and span >= min_span:
            deg_mod90 = float(np.degrees(math.atan2(normal[1], normal[0]))) % 90.0
            weight = float(len(pts)) * float(det.score) * min(span, 1.0)
            b = int(round(deg_mod90)) % 90
            hist[b] += weight
            samples.append((deg_mod90, weight))

    if not samples or float(hist.sum()) <= 0.0:
        return 0.0

    ext_hist = np.concatenate([hist[-2:], hist, hist[:2]])
    smooth_hist = np.convolve(ext_hist, [1.0, 2.0, 3.0, 2.0, 1.0], mode="valid")
    peak_deg = float(np.argmax(smooth_hist))

    # Circular refinement within +-8 deg around peak mode
    sum_cos = 0.0
    sum_sin = 0.0
    for deg, w in samples:
        diff = ((deg - peak_deg + 45.0) % 90.0) - 45.0
        if abs(diff) <= 8.0:
            ang4 = math.radians(4.0 * deg)
            sum_cos += w * math.cos(ang4)
            sum_sin += w * math.sin(ang4)

    refined_deg = (math.degrees(math.atan2(sum_sin, sum_cos)) / 4.0) % 90.0 if (sum_cos != 0.0 or sum_sin != 0.0) else peak_deg
    if refined_deg > 45.0:
        refined_deg -= 90.0
    return math.radians(refined_deg)


def _rotate_y_matrix(yaw_rad: float) -> np.ndarray:
    c, s = math.cos(yaw_rad), math.sin(yaw_rad)
    return np.array([[c, 0.0, -s], [0.0, 1.0, 0.0], [s, 0.0, c]], dtype=np.float64)


def _estimate_pnp_camera(
    world_points_s: np.ndarray,
    intrinsic_s: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, float] | None:
    """Fit camera pose consistent with world_points[s] via EPnP+RANSAC."""
    h, w = world_points_s.shape[:2]
    step = max(8, min(h, w) // 20)
    ys, xs = np.mgrid[step // 2 : h - step // 2 : step, step // 2 : w - step // 2 : step]
    obj = world_points_s[ys, xs].reshape(-1, 3).astype(np.float64)
    img = np.stack([xs, ys], axis=-1).reshape(-1, 2).astype(np.float64)
    valid = np.isfinite(obj).all(axis=1)
    obj, img = obj[valid], img[valid]
    if len(obj) < 16:
        return None
    K = intrinsic_s.astype(np.float64)
    ok, rvec, tvec, _ = cv2.solvePnPRansac(
        obj,
        img,
        K,
        None,
        reprojectionError=14.0,
        iterationsCount=150,
        flags=cv2.SOLVEPNP_EPNP,
    )
    if not ok:
        return None
    R_cw, _ = cv2.Rodrigues(rvec)
    proj, _ = cv2.projectPoints(obj, rvec, tvec, K, None)
    med_err = float(np.median(np.linalg.norm(proj.reshape(-1, 2) - img, axis=1)))
    return R_cw, tvec.reshape(3), med_err


def _ray_intersect_plane_y(
    x_orig: float,
    y_orig: float,
    orig_hw: tuple[int, int],
    vggt_hw: tuple[int, int],
    preprocess_mode: str,
    K: np.ndarray,
    R_cw: np.ndarray,
    t_cw: np.ndarray,
    R_total: np.ndarray,
    floor_y_raw: float,
    plane_pts_aligned: np.ndarray,
) -> float | None:
    """Intersect an uncropped 2D pixel ray with a fitted 3D plane and return its aligned Y height."""
    params = compute_vggt_crop_params(orig_hw, vggt_hw, mode=preprocess_mode)
    u = x_orig * params["scale_x"] - params["offset_x"]
    v = y_orig * params["scale_y"] - params["offset_y"]
    ray_cam = np.linalg.inv(K) @ np.array([u, v, 1.0], dtype=np.float64)
    cam_w = -R_cw.T @ t_cw
    ray_w = R_cw.T @ ray_cam

    cam_a = cam_w @ R_total.T
    cam_a[1] -= floor_y_raw
    ray_a = ray_w @ R_total.T
    ray_a /= max(1e-8, float(np.linalg.norm(ray_a)))

    cp = plane_pts_aligned.mean(axis=0)
    _, _, vt = np.linalg.svd(plane_pts_aligned - cp, full_matrices=False)
    normal = vt[-1]
    denom = float(np.dot(normal, ray_a))
    if abs(denom) < 1e-5:
        return None
    t_hit = float(np.dot(cp - cam_a, normal)) / denom
    if t_hit <= 0.0:
        return None
    hit = cam_a + t_hit * ray_a
    return float(hit[1])


def calibrate_metric_scale(
    lifted_detections: list[LiftedDetection],
    world_points: np.ndarray,
    intrinsic: np.ndarray | None,
    cam_centers_aligned: np.ndarray,
    R_total: np.ndarray,
    floor_y_raw: float,
    preprocess_mode: str,
    target_door_height_m: float = 2.05,
    target_ceiling_height_m: float = 2.65,
    manual_scale: float | None = None,
    diagnostics: dict | None = None,
    excluded_door_ids: set[str] | None = None,
    scale_policy: str = "legacy",
    ceiling_policy: str = "legacy",
) -> tuple[float, float, str]:
    """Estimate meters-per-unit scale and room ceiling height in meters.

    Returns (scale_m_per_unit, ceiling_height_m, calibration_source).
    """
    cam_y_med = float(np.median(cam_centers_aligned[:, 1])) if len(cam_centers_aligned) > 0 else 0.35

    # Estimate ceiling height in raw aligned units from ceiling/wall/tall-cabinet detections
    ceil_ys: list[float] = []
    wall_top_ys: list[float] = []
    high_storage_tops: list[float] = []
    for det in lifted_detections:
        if len(det.points_aligned) < 80:
            continue
        if det.label == "ceiling":
            ceil_ys.append(float(np.median(det.points_aligned[:, 1])))
        elif det.label == "wall":
            wall_top_ys.append(float(np.percentile(det.points_aligned[:, 1], 97)))
        elif det.label in {"cabinet", "wardrobe", "refrigerator"} and len(det.points_aligned) >= 1200 and det.score >= 0.35:
            high_storage_tops.append(float(np.percentile(det.points_aligned[:, 1], 95)))

    if ceiling_policy == "plane_filtered":
        from src.ceiling_estimation import estimate_robust_ceiling_y
        raw_ceil_y, ceil_diag = estimate_robust_ceiling_y(lifted_detections, cam_y_med)
        if diagnostics is not None:
            diagnostics["ceiling_diagnostics"] = ceil_diag
    elif ceiling_policy == "legacy":
        if ceil_ys:
            raw_ceil_y = float(np.percentile(ceil_ys, 85)) if len(ceil_ys) >= 3 else max(ceil_ys)
        elif wall_top_ys:
            raw_ceil_y = float(np.percentile(wall_top_ys, 85))
        else:
            raw_ceil_y = max(cam_y_med * 1.7, 0.55)
        if wall_top_ys:
            raw_ceil_y = max(raw_ceil_y, float(np.percentile(wall_top_ys, 90)) + 0.02)
        if len(high_storage_tops) >= 2:
            raw_ceil_y = max(raw_ceil_y, float(np.percentile(high_storage_tops, 85)) + 0.015)
    else:
        raise ValueError(f"Unsupported ceiling_policy: {ceiling_policy!r}")

    if manual_scale is not None and manual_scale > 0.0:
        ceil_m = max(0.55, min(4.2, raw_ceil_y * float(manual_scale)))
        return float(manual_scale), round(ceil_m, 3), "manual_scale"

    if diagnostics is not None:
        diagnostics.update(version="1.0", physically_measured=False, door_candidates=[], alternatives=[],
                           uncertainty_m=None, status="requires_review")
    # Secondary physical height anchors for cross-checking single-door scaling
    counter_tops_raw: list[float] = []
    fridge_heights_raw: list[float] = []
    for det in lifted_detections:
        if len(det.points_aligned) < 180 or det.score < 0.35:
            continue
        pts = det.points_aligned
        y05 = float(np.percentile(pts[:, 1], 5))
        y95 = float(np.percentile(pts[:, 1], 95))
        if det.label == "counter" and y95 > 0.12 and y95 < 0.55 * max(raw_ceil_y, 0.5):
            counter_tops_raw.append(y95)
        elif det.label == "refrigerator" and det.score >= 0.55 and y05 <= 0.18 * max(raw_ceil_y, 0.5) and y95 >= 0.45 * max(raw_ceil_y, 0.5):
            fridge_heights_raw.append(y95)

    secondary_scales: list[tuple[float, float, str]] = []
    if len(counter_tops_raw) >= 3:
        s_cnt = 0.88 / float(np.median(counter_tops_raw))
        if 1.00 <= cam_y_med * s_cnt <= 2.15:
            secondary_scales.append((s_cnt, 1.0, "counter_height_0.88m"))
    if fridge_heights_raw:
        s_fr = 1.68 / float(np.median(fridge_heights_raw))
        if 1.00 <= cam_y_med * s_fr <= 2.15:
            secondary_scales.append((s_fr, 0.7, "refrigerator_height_1.68m"))
    if ceil_ys and raw_ceil_y > 1e-4:
        s_cl = target_ceiling_height_m / raw_ceil_y
        if 1.00 <= cam_y_med * s_cl <= 2.15:
            secondary_scales.append((s_cl, 0.8, f"ceiling_height_{target_ceiling_height_m:.2f}m"))

    # Estimate door height in raw aligned units (with optional uncropped ray-plane extension)
    full_door_heights_raw: list[float] = []
    any_door_heights_raw: list[float] = []
    pnp_cache: dict[int, tuple[np.ndarray, np.ndarray, float] | None] = {}
    vggt_hw = world_points.shape[1:3]

    for det in lifted_detections:
        if det.label != "door" or det.score < 0.30 or len(det.points_aligned) < 400:
            continue
        candidate_id = f"{Path(det.frame_name).stem}:{det.det_idx}"
        if candidate_id in (excluded_door_ids or set()):
            if diagnostics is not None:
                diagnostics.setdefault("excluded_door_ids", []).append(candidate_id)
            continue
        pts = det.points_aligned
        y_p05 = float(np.percentile(pts[:, 1], 5))
        y_p95 = float(np.percentile(pts[:, 1], 95))
        top_y = y_p95
        bot_y = y_p05
        h_img, w_img = det.image_hw
        x1, y1, x2, y2 = det.box_xyxy
        box_w_frac = (x2 - x1) / max(1.0, float(w_img))
        box_h_frac = (y2 - y1) / max(1.0, float(h_img))
        if box_h_frac < 0.30 or (box_w_frac < 0.14 and det.score < 0.45):
            continue

        # If VGGT crop clipped the top/bottom of the door, recover true door height via PnP ray-plane intersection
        if intrinsic is not None and det.frame_idx < len(intrinsic):
            if det.frame_idx not in pnp_cache:
                pnp_cache[det.frame_idx] = _estimate_pnp_camera(world_points[det.frame_idx], intrinsic[det.frame_idx])
            pnp = pnp_cache[det.frame_idx]
            if pnp is not None and pnp[2] < 16.0:
                R_cw, t_cw, _ = pnp
                x_mid = 0.5 * (x1 + x2)
                ray_top = _ray_intersect_plane_y(
                    x_mid, y1, det.image_hw, vggt_hw, preprocess_mode,
                    intrinsic[det.frame_idx], R_cw, t_cw, R_total, floor_y_raw, pts,
                )
                ray_bot = _ray_intersect_plane_y(
                    x_mid, y2, det.image_hw, vggt_hw, preprocess_mode,
                    intrinsic[det.frame_idx], R_cw, t_cw, R_total, floor_y_raw, pts,
                )
                if ray_top is not None and y_p95 <= ray_top <= max(raw_ceil_y * 1.25, y_p95 * 1.4):
                    top_y = ray_top
                if ray_bot is not None and -0.20 * raw_ceil_y <= ray_bot <= y_p05:
                    bot_y = ray_bot

        # Door frames rest on the floor: if bottom edge reaches near floor or lower frame, top_y is full height
        near_floor = (y2 >= 0.72 * h_img) or (bot_y <= 0.16 * max(top_y, 0.2))
        h_raw = top_y if near_floor else (top_y - bot_y)
        ceil_ratio_ok = raw_ceil_y <= 0.15 or (top_y / max(raw_ceil_y, 1e-4)) >= 0.48
        if ceil_ratio_ok and h_raw > 0.30 * max(raw_ceil_y, cam_y_med):
            if diagnostics is not None:
                diagnostics["door_candidates"].append(dict(
                    candidate_id=f"{Path(det.frame_name).stem}:{det.det_idx}",
                    score=float(det.score), raw_height=float(h_raw),
                    candidate_scale=float(target_door_height_m/h_raw),
                    full_view=bool(box_h_frac >= .55 and box_w_frac >= .25)))
            any_door_heights_raw.append(h_raw)
            if box_h_frac >= 0.55 and box_w_frac >= 0.25:
                full_door_heights_raw.append(h_raw)

    if diagnostics is not None:
        diagnostics["alternatives"] = [dict(scale=float(s), source=name) for s, _, name in secondary_scales]
        diagnostics["alternatives"].append(dict(scale=float(1.55/max(.08, cam_y_med)), source="camera_eye_height_1.55m"))

    # Collect general statistical-prior cues for uncertainty reporting & opt-in fusion
    door_heights_raw = full_door_heights_raw if full_door_heights_raw else any_door_heights_raw
    from src.calibration import PRIOR_DISTRIBUTIONS, estimate_statistical_scale_fusion, prior_scale_cue
    stat_cues = []
    for idx_d, dh in enumerate(door_heights_raw):
        if dh > 1e-4:
            stat_cues.append(prior_scale_cue(f"door_{idx_d}", "door_height", dh, confidence=0.75))
    if ceil_ys and raw_ceil_y > 1e-4:
        stat_cues.append(prior_scale_cue("ceiling", "ceiling_height", raw_ceil_y, confidence=0.65))
    if len(counter_tops_raw) >= 2:
        stat_cues.append(prior_scale_cue("counter", "counter_height", float(np.median(counter_tops_raw)), confidence=0.80))
    if fridge_heights_raw:
        stat_cues.append(prior_scale_cue("refrigerator", "refrigerator_height", float(np.median(fridge_heights_raw)), confidence=0.70))
    # Additional broad furniture height cues (desk/dining table) when floor-resting
    desk_tops_raw = []
    table_tops_raw = []
    for det in lifted_detections:
        if len(det.points_aligned) < 180 or det.score < 0.40:
            continue
        y05 = float(np.percentile(det.points_aligned[:, 1], 5))
        y95 = float(np.percentile(det.points_aligned[:, 1], 95))
        if y05 > 0.16 * max(raw_ceil_y, 0.5) or not (0.12 < y95 < 0.55 * max(raw_ceil_y, 0.5)):
            continue
        if det.label == "desk":
            desk_tops_raw.append(y95)
        elif det.label == "table":
            table_tops_raw.append(y95)
    if len(desk_tops_raw) >= 2:
        stat_cues.append(prior_scale_cue("desk", "desk_height", float(np.median(desk_tops_raw)), confidence=0.65))
    if len(table_tops_raw) >= 2:
        stat_cues.append(prior_scale_cue("dining_table", "dining_table_height", float(np.median(table_tops_raw)), confidence=0.60))
    if cam_y_med > 0.08:
        # Include camera eye height as a very low-weight fallback prior if no stronger cues exist
        if not stat_cues:
            stat_cues.append(prior_scale_cue("camera_eye", "camera_eye_height", cam_y_med, confidence=0.35))
        else:
            # Record camera-height sanity check separately in fusion metadata
            cam_cue = prior_scale_cue("camera_eye", "camera_eye_height", cam_y_med, confidence=0.25)
            stat_cues.append(cam_cue)
    stat_fusion = estimate_statistical_scale_fusion(stat_cues)
    if diagnostics is not None:
        diagnostics["statistical_fusion"] = stat_fusion

    if scale_policy == "statistical_fusion":
        if stat_fusion["scale_m_per_unit"] is None:
            fallback_scale = PRIOR_DISTRIBUTIONS["camera_eye_height"].mean_m / max(0.08, cam_y_med)
            ceil_m = max(2.20, min(4.20, raw_ceil_y * fallback_scale))
            return float(fallback_scale), round(float(ceil_m), 3), "statistical_fusion_fallback"
        chosen_scale = float(stat_fusion["scale_m_per_unit"])
        ceil_m = max(2.15, min(4.50, raw_ceil_y * chosen_scale))
        if not ceil_ys and ceil_m < 2.35:
            ceil_m = max(ceil_m, PRIOR_DISTRIBUTIONS["ceiling_height"].p10_m)
        return chosen_scale, round(float(ceil_m), 3), f"statistical_fusion:{stat_fusion['status']}"
    elif scale_policy != "legacy":
        raise ValueError(f"Unsupported scale_policy: {scale_policy!r}")

    if door_heights_raw:
        med_door_h = float(np.median(door_heights_raw))
        cand_scale = target_door_height_m / med_door_h
        cam_y_m = cam_y_med * cand_scale
        if 1.00 <= cam_y_m <= 2.15:
            # Cross-check single-door scale against independent anchors (counter/fridge/ceiling)
            chosen_scale = float(cand_scale)
            source = f"door_height_{target_door_height_m:.2f}m"
            if secondary_scales:
                sec_vals = [s for s, _, _ in secondary_scales]
                sec_med = float(np.median(sec_vals))
                if abs(cand_scale - sec_med) / max(sec_med, 1e-4) > 0.15 or cam_y_m > 1.92:
                    weighted = [(cand_scale, 0.5)] + [(s, w) for s, w, _ in secondary_scales]
                    weighted.sort(key=lambda x: x[0])
                    tot_w = sum(w for _, w in weighted)
                    acc = 0.0
                    for sv, wv in weighted:
                        acc += wv
                        if acc >= 0.5 * tot_w:
                            chosen_scale = float(sv)
                            break
                    source = "multi_cue_scale"
            ceil_m = max(2.25, min(3.8, raw_ceil_y * chosen_scale))
            if (not ceil_ys or len(high_storage_tops) >= 2) and ceil_m < 2.45:
                # Wall crop tops / low lintel masks often fall below true ceiling slab
                ceil_m = max(ceil_m, target_door_height_m + 0.55)
            return chosen_scale, round(float(ceil_m), 3), source

    if ceil_ys and raw_ceil_y > 1e-4:
        cand_scale = target_ceiling_height_m / raw_ceil_y
        if 1.00 <= cam_y_med * cand_scale <= 2.15:
            return float(cand_scale), round(target_ceiling_height_m, 3), f"ceiling_height_{target_ceiling_height_m:.2f}m"

    if secondary_scales:
        best_s, _, best_src = secondary_scales[0]
        ceil_m = max(2.40, min(3.50, raw_ceil_y * best_s))
        return float(best_s), round(float(ceil_m), 3), best_src

    fallback_scale = 1.55 / max(0.08, cam_y_med)
    ceil_m = max(2.40, min(3.50, raw_ceil_y * fallback_scale))
    return float(fallback_scale), round(float(ceil_m), 3), "camera_eye_height_1.55m"


def _sample_rgba(
    pts_raw: np.ndarray,
    color_tree: cKDTree | None,
    tree_colors: np.ndarray | None,
    fallback_rgba: list[int],
    min_luma: int = 75,
) -> list[int]:
    """Sample median RGBA color from pointcloud KDTree, blending with fallback if too dark for greybox visibility."""
    if color_tree is None or tree_colors is None or len(pts_raw) == 0:
        return list(fallback_rgba)
    sample = pts_raw if len(pts_raw) <= 600 else pts_raw[np.linspace(0, len(pts_raw) - 1, 600, dtype=int)]
    _, idx = color_tree.query(sample, workers=-1)
    med = np.median(tree_colors[idx], axis=0)[:3].astype(np.float64)
    luma = 0.299 * med[0] + 0.587 * med[1] + 0.114 * med[2]
    if luma < float(min_luma):
        # Blend with semantic fallback so shaded objects remain clearly visible in greybox viewers
        alpha = max(0.25, luma / float(max(1, min_luma)))
        fb = np.array(fallback_rgba[:3], dtype=np.float64)
        med = alpha * med + (1.0 - alpha) * fb
    return [int(np.clip(round(float(v)), 0, 255)) for v in med] + [255]


def _pick_outer_wall_coord(
    coords: list[tuple[float, float, int]],
    side: str,
    prop_bound: float,
    cam_vals: np.ndarray,
    bin_size_m: float = 0.16,
) -> float:
    """Select an outer wall coordinate from corroborated 1D peaks, ignoring isolated single-frame gap outliers."""
    if len(cam_vals) > 0:
        cam_min = float(np.min(cam_vals))
        cam_max = float(np.max(cam_vals))
        # Use robust camera bound if an endpoint camera (e.g., frame 0 close-up) jumps > 0.9m past the rest
        if len(cam_vals) >= 4:
            sorted_c = np.sort(cam_vals)
            if side == "min" and (sorted_c[1] - sorted_c[0]) > 0.90:
                cam_min = float(sorted_c[1])
            if side == "max" and (sorted_c[-1] - sorted_c[-2]) > 0.90:
                cam_max = float(sorted_c[-2])
        cam_bound = cam_min if side == "min" else cam_max
    else:
        cam_bound = -1.5 if side == "min" else 1.5

    if not coords:
        return cam_bound + (0.45 if side == "max" else -0.45)

    vals = np.array([c[0] for c in coords], dtype=np.float64)
    weights = np.array([c[1] for c in coords], dtype=np.float64)
    frames = np.array([c[2] for c in coords], dtype=np.int64)

    lo, hi = float(vals.min()) - bin_size_m, float(vals.max()) + bin_size_m
    bins = np.arange(lo, hi + bin_size_m, bin_size_m)
    if len(bins) < 3:
        peak = float(np.average(vals, weights=weights))
    else:
        hist, edges = np.histogram(vals, bins=bins, weights=weights)
        centers = 0.5 * (edges[:-1] + edges[1:])
        bin_idx = np.clip(np.digitize(vals, bins) - 1, 0, len(hist) - 1)
        bin_frame_sets: list[set[int]] = [set() for _ in range(len(hist))]
        for b_i, f_i in zip(bin_idx, frames):
            bin_frame_sets[int(b_i)].add(int(f_i))

        # Ignore isolated single-frame peaks sitting past a >= 0.90m empty gap beyond camera+prop core
        core_lo = min(cam_bound, prop_bound) if side == "min" else min(cam_bound, prop_bound)
        core_hi = max(cam_bound, prop_bound) if side == "max" else max(cam_bound, prop_bound)
        valid_bins = hist > 0.0
        for i in range(len(hist)):
            if not valid_bins[i]:
                continue
            c_i = centers[i]
            n_frames = len(bin_frame_sets[i])
            if n_frames <= 1:
                if side == "max" and c_i > core_hi + 0.90:
                    # Check if connected without a >= 0.90m empty gap back toward core_hi
                    has_bridge = any(valid_bins[j] and (c_i - 0.90 <= centers[j] < c_i - 0.5 * bin_size_m) for j in range(len(hist)))
                    if not has_bridge:
                        valid_bins[i] = False
                elif side == "min" and c_i < core_lo - 0.90:
                    has_bridge = any(valid_bins[j] and (c_i + 0.5 * bin_size_m < centers[j] <= c_i + 0.90) for j in range(len(hist)))
                    if not has_bridge:
                        valid_bins[i] = False

        # Candidate outer peaks near the requested boundary side enclosing camera trajectory
        if side == "min":
            mask = valid_bins & (centers <= cam_bound + 0.15)
        else:
            mask = valid_bins & (centers >= cam_bound - 0.15)

        if not np.any(mask):
            peak = float(cam_bound + (0.35 if side == "max" else -0.35))
        else:
            cand_c = centers[mask]
            cand_h = hist[mask]
            max_h = float(cand_h.max())
            # Prefer strong outermost wall peak (>= 25% of peak density on that side)
            strong = cand_h >= 0.25 * max_h
            outer_idx = 0 if side == "min" else -1
            chosen = float(cand_c[strong][outer_idx]) if np.any(strong) else float(cand_c[int(np.argmax(cand_h))])
            # Snap slightly toward outer half of wall bin so wall thickness doesn't clip interior
            peak = chosen + (-0.35 * bin_size_m if side == "min" else 0.35 * bin_size_m)

    if side == "min":
        return min(peak, cam_bound - 0.20, prop_bound - 0.05)
    return max(peak, cam_bound + 0.20, prop_bound + 0.05)


def _merge_1d_openings(openings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge overlapping openings of the same type along a wall."""
    if len(openings) <= 1:
        return openings
    def shared_height(a, b):
        lo = max(a.get("sill_m", 0), b.get("sill_m", 0))
        hi = min(o.get("sill_m", 0) + o["height_m"] for o in (a, b))
        return hi - lo > 1e-6

    ordered = sorted(openings, key=lambda op: (op["type"], op["offset_m"]))
    merged: list[dict[str, Any]] = []
    for op in ordered:
        if (
            merged
            and merged[-1]["type"] == op["type"]
            and shared_height(merged[-1], op)
            and op["offset_m"] <= merged[-1]["offset_m"] + merged[-1]["width_m"] + 0.20
        ):
            prev = merged[-1]
            s0 = min(prev["offset_m"], op["offset_m"])
            s1 = max(prev["offset_m"] + prev["width_m"], op["offset_m"] + op["width_m"])
            prev["offset_m"] = round(s0, 3)
            prev["width_m"] = round(s1 - s0, 3)
            prev["sill_m"] = round(min(prev["sill_m"], op["sill_m"]), 3)
            prev["height_m"] = round(max(prev["height_m"], op["height_m"]), 3)
            if "_observations" in op:
                prev.setdefault("_observations", []).extend(op["_observations"])
        else:
            merged.append(dict(op))

    # Drop window cutouts overlapping a doorway opening on the same wall
    doors = [op for op in merged if op.get("type") == "door"]
    if not doors:
        return merged
    cleaned: list[dict[str, Any]] = []
    for op in merged:
        if op.get("type") == "window":
            w0, w1 = float(op["offset_m"]), float(op["offset_m"]) + float(op["width_m"])
            # Match manifest rectangle validation, including transoms and edge contact.
            overlaps_door = any(
                shared_height(op, d) and
                min(w1, d["offset_m"] + d["width_m"]) - max(w0, d["offset_m"]) > 1e-6
                for d in doors
            )
            if overlaps_door:
                continue
        cleaned.append(op)
    return cleaned


def _cluster_wall_lines(
    cands: list[tuple[float, float, int]],
    outer_min: float,
    outer_max: float,
    min_sep: float = 0.65,
) -> list[float]:
    """Cluster weighted wall plane coordinates into sorted unique Manhattan grid lines."""
    lines = [outer_min, outer_max]
    if not cands:
        return sorted(lines)

    max_w = max(w for _, w, _ in cands)
    ordered = sorted(cands, key=lambda c: c[1], reverse=True)
    for coord, w, _ in ordered:
        if w < 0.12 * max_w:
            continue
        if coord <= outer_min + min_sep or coord >= outer_max - min_sep:
            continue
        if all(abs(coord - k) >= min_sep for k in lines):
            lines.append(coord)
    return sorted(lines)


def _extract_rectilinear_polygon_coords(
    lifted_detections: list[LiftedDetection],
    cam_centers_m: np.ndarray,
    props_m: list[dict[str, Any]],
    x_wall_coords: list[tuple[float, float, int]],
    z_wall_coords: list[tuple[float, float, int]],
    x_west: float,
    x_east: float,
    z_south: float,
    z_north: float,
) -> list[list[float]]:
    """Build a clean 90-degree rectilinear polygon (4, 6, 8+ walls) from interior occupancy and wall lines."""
    import shapely.geometry as sg
    from shapely.ops import unary_union
    from scipy.ndimage import binary_closing, binary_fill_holes, label

    x_lines = _cluster_wall_lines(x_wall_coords, x_west, x_east, min_sep=0.70)
    z_lines = _cluster_wall_lines(z_wall_coords, z_south, z_north, min_sep=0.70)
    if len(x_lines) <= 2 and len(z_lines) <= 2:
        return [[x_west, z_south], [x_east, z_south], [x_east, z_north], [x_west, z_north]]

    res = 0.22
    pad = 0.5
    gx_min, gz_min = x_west - pad, z_south - pad
    nx = max(4, int(math.ceil((x_east + pad - gx_min) / res)))
    nz = max(4, int(math.ceil((z_north + pad - gz_min) / res)))
    ray_occ = np.zeros((nz, nx), dtype=np.uint8)
    direct_occ = np.zeros((nz, nx), dtype=np.uint8)

    # Mark camera->surface rays per frame + direct floor/prop footprints
    frame_masks: dict[int, np.ndarray] = {}
    for det in lifted_detections:
        pts = det.points_aligned
        if len(pts) < 40:
            continue
        if det.label == "floor":
            step = max(1, len(pts) // 400)
            for p in pts[::step]:
                px = int(round((p[0] - gx_min) / res))
                pz = int(round((p[2] - gz_min) / res))
                if 0 <= px < nx and 0 <= pz < nz:
                    direct_occ[pz, px] = 1
        elif det.label in {"wall", "door", "window"} and det.frame_idx < len(cam_centers_m):
            cam = cam_centers_m[det.frame_idx]
            if det.frame_idx not in frame_masks:
                frame_masks[det.frame_idx] = np.zeros((nz, nx), dtype=np.uint8)
            fm = frame_masks[det.frame_idx]
            cgx = int(round((cam[0] - gx_min) / res))
            cgz = int(round((cam[2] - gz_min) / res))
            step = max(1, len(pts) // 120)
            for p in pts[::step]:
                pgx = int(round((p[0] - gx_min) / res))
                pgz = int(round((p[2] - gz_min) / res))
                ex = int(round(cgx + 0.90 * (pgx - cgx)))
                ez = int(round(cgz + 0.90 * (pgz - cgz)))
                cv2.line(fm, (cgx, cgz), (ex, ez), 1, thickness=1)

    for fm in frame_masks.values():
        ray_occ += fm

    for p in props_m:
        px, _, pz = [float(v) for v in p["center_xyz"]]
        hx, hz = _prop_half_extents_xz(p)
        ix0 = max(0, int(math.floor((px - hx - gx_min) / res)))
        ix1 = min(nx, int(math.ceil((px + hx - gx_min) / res)))
        iz0 = max(0, int(math.floor((pz - hz - gz_min) / res)))
        iz1 = min(nz, int(math.ceil((pz + hz - gz_min) / res)))
        direct_occ[iz0:iz1, ix0:ix1] = 1

    for cam in cam_centers_m:
        cx_i = int(round((cam[0] - gx_min) / res))
        cz_i = int(round((cam[2] - gz_min) / res))
        if 0 <= cx_i < nx and 0 <= cz_i < nz:
            direct_occ[cz_i, cx_i] = 1

    min_rays = 2 if len(frame_masks) >= 3 and float(direct_occ.sum()) > 0 else 1
    fine = (ray_occ >= min_rays) | (direct_occ > 0)
    fine = binary_fill_holes(binary_closing(fine, structure=np.ones((3, 3))))
    lbls, n_comp = label(fine)
    if n_comp > 0:
        counts = np.bincount(lbls.ravel())[1:]
        fine = lbls == (int(np.argmax(counts)) + 1)

    cell_boxes: list[sg.Polygon] = []
    for i in range(len(x_lines) - 1):
        xa, xb = x_lines[i], x_lines[i + 1]
        if xb - xa < 0.25:
            continue
        gx0 = max(0, int(math.floor((xa - gx_min) / res)))
        gx1 = min(nx, int(math.ceil((xb - gx_min) / res)))
        for j in range(len(z_lines) - 1):
            za, zb = z_lines[j], z_lines[j + 1]
            if zb - za < 0.25:
                continue
            gz0 = max(0, int(math.floor((za - gz_min) / res)))
            gz1 = min(nz, int(math.ceil((zb - gz_min) / res)))
            patch = fine[gz0:gz1, gx0:gx1]
            frac = float(patch.mean()) if patch.size else 0.0
            if frac >= 0.35:
                cell_boxes.append(sg.box(xa, za, xb, zb))

    if not cell_boxes:
        return [[x_west, z_south], [x_east, z_south], [x_east, z_north], [x_west, z_north]]

    merged = unary_union(cell_boxes)
    if isinstance(merged, sg.MultiPolygon):
        merged = max(merged.geoms, key=lambda g: g.area)
    merged = merged.simplify(0.01, preserve_topology=True)
    if not isinstance(merged, sg.Polygon) or merged.is_empty:
        return [[x_west, z_south], [x_east, z_south], [x_east, z_north], [x_west, z_north]]

    # Drop tiny interior holes and return CCW exterior coordinates
    coords = list(merged.exterior.coords)[:-1]
    signed_area = sum(
        coords[i][0] * coords[(i + 1) % len(coords)][1] - coords[(i + 1) % len(coords)][0] * coords[i][1]
        for i in range(len(coords))
    )
    if signed_area < 0:
        coords = list(reversed(coords))
    if len(coords) < 4:
        return [[x_west, z_south], [x_east, z_south], [x_east, z_north], [x_west, z_north]]
    return [[round(float(x), 3), round(float(z), 3)] for x, z in coords]


def _extract_walls_floor_and_openings(
    lifted_detections: list[LiftedDetection],
    cam_centers_m: np.ndarray,
    props_m: list[dict[str, Any]],
    ceiling_height_m: float,
    color_tree: cKDTree | None,
    tree_colors: np.ndarray | None,
    room_shape: str = "auto",
    total_keyframes: int = 0,
    trace: OpeningTrace | None = None,
    boundary_policy: str = "legacy",
    entrance_policy: str = "legacy",
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Extract clean Manhattan room floor polygon (4+ walls), perimeter walls, and door/window cutouts."""
    x_wall_coords: list[tuple[float, float, int]] = []
    z_wall_coords: list[tuple[float, float, int]] = []
    wall_raw_pts: list[np.ndarray] = []
    floor_raw_pts: list[np.ndarray] = []

    floor_frame_x_lo: list[float] = []
    floor_frame_x_hi: list[float] = []
    floor_frame_z_lo: list[float] = []
    floor_frame_z_hi: list[float] = []
    for det in lifted_detections:
        pts_m = det.points_aligned
        if det.label == "floor" and len(pts_m) >= 100:
            floor_raw_pts.append(det.points_raw)
            floor_frame_x_lo.append(float(np.percentile(pts_m[:, 0], 5)))
            floor_frame_x_hi.append(float(np.percentile(pts_m[:, 0], 95)))
            floor_frame_z_lo.append(float(np.percentile(pts_m[:, 2], 5)))
            floor_frame_z_hi.append(float(np.percentile(pts_m[:, 2], 95)))
        if det.label in {"wall", "door", "window"} and det.score >= 0.28 and len(pts_m) >= 300:
            if det.label == "door":
                d_bot = float(np.percentile(pts_m[:, 1], 10))
                d_top = float(np.percentile(pts_m[:, 1], 90))
                if d_bot > 1.10 or d_top < 1.15 or (d_top - d_bot) < 0.55:
                    continue
            if det.label == "wall":
                wall_raw_pts.append(det.points_raw)
            trimmed = pts_m[pts_m[:, 1] >= 0.12]
            if len(trimmed) < 150:
                trimmed = pts_m
            normal, thick, span = _fit_2d_line_thickness(trimmed[:, [0, 2]])
            if thick > 0.25 or span < 0.20:
                continue
            weight = float(len(trimmed)) * float(det.score)
            if abs(normal[0]) >= abs(normal[1]):
                x_wall_coords.append((float(np.median(trimmed[:, 0])), weight, det.frame_idx))
            else:
                z_wall_coords.append((float(np.median(trimmed[:, 2])), weight, det.frame_idx))

    cam_xs = cam_centers_m[:, 0] if len(cam_centers_m) else np.array([-1.5, 1.5])
    cam_zs = cam_centers_m[:, 2] if len(cam_centers_m) else np.array([-1.5, 1.5])

    # Preserve real entry alcoves/L-shapes spanned by camera path, while clipping far exterior views
    # looking past the doorway (e.g. > 0.8m beyond camera start)
    cam_x_lo, cam_x_hi = float(np.min(cam_xs)), float(np.max(cam_xs))
    cam_z_lo, cam_z_hi = float(np.min(cam_zs)), float(np.max(cam_zs))
    ext_margin = 0.85
    if floor_frame_x_lo:
        floor_xs = [
            max(min(floor_frame_x_lo), cam_x_lo - ext_margin) if len(floor_frame_x_lo) >= 5 else min(floor_frame_x_lo),
            max(floor_frame_x_hi),
        ]
        floor_zs = [
            max(min(floor_frame_z_lo), cam_z_lo - ext_margin) if len(floor_frame_z_lo) >= 5 else min(floor_frame_z_lo),
            max(floor_frame_z_hi),
        ]
    else:
        floor_xs = []
        floor_zs = []
    # Filter only extreme isolated doorway/wall detections far outside camera-start envelope (e.g. adjacent living room)
    if len(cam_zs) >= 5:
        filtered_z_walls = [c for c in z_wall_coords if c[0] >= cam_z_lo - 0.90]
        if filtered_z_walls:
            z_wall_coords = filtered_z_walls

    bound_props = [p for p in props_m if float(p.get("confidence", 0.0)) >= 0.40] or props_m
    prop_xs = [p["center_xyz"][0] - 0.5 * p["size_whd"][0] for p in bound_props] + [p["center_xyz"][0] + 0.5 * p["size_whd"][0] for p in bound_props] + floor_xs
    prop_zs = [p["center_xyz"][2] - 0.5 * p["size_whd"][2] for p in bound_props] + [p["center_xyz"][2] + 0.5 * p["size_whd"][2] for p in bound_props] + floor_zs
    prop_x_min = min(prop_xs) if prop_xs else float(np.min(cam_xs))
    prop_x_max = max(prop_xs) if prop_xs else float(np.max(cam_xs))
    prop_z_min = min(prop_zs) if prop_zs else float(np.min(cam_zs))
    prop_z_max = max(prop_zs) if prop_zs else float(np.max(cam_zs))

    x_west = _pick_outer_wall_coord(x_wall_coords, "min", prop_x_min, cam_xs)
    x_east = _pick_outer_wall_coord(x_wall_coords, "max", prop_x_max, cam_xs)
    z_south = _pick_outer_wall_coord(z_wall_coords, "min", prop_z_min, cam_zs)
    z_north = _pick_outer_wall_coord(z_wall_coords, "max", prop_z_max, cam_zs)

    # Guarantee sensible minimum room size
    if x_east - x_west < 1.8:
        cx = 0.5 * (x_west + x_east)
        x_west, x_east = cx - 1.1, cx + 1.1
    if z_north - z_south < 1.8:
        cz = 0.5 * (z_south + z_north)
        z_south, z_north = cz - 1.1, cz + 1.1

    x_west = round(x_west, 3)
    x_east = round(x_east, 3)
    z_south = round(z_south, 3)
    z_north = round(z_north, 3)

    floor_color = _sample_rgba(
        np.vstack(floor_raw_pts) if floor_raw_pts else np.empty((0, 3)),
        color_tree,
        tree_colors,
        [196, 164, 132, 255],
        min_luma=140,
    )
    wall_color = _sample_rgba(
        np.vstack(wall_raw_pts) if wall_raw_pts else np.empty((0, 3)),
        color_tree,
        tree_colors,
        [232, 229, 222, 255],
        min_luma=175,
    )

    boundary_diagnostics: dict[str, Any] | None = None
    if room_shape == "box":
        poly_ccw = [[x_west, z_south], [x_east, z_south], [x_east, z_north], [x_west, z_north]]
    elif boundary_policy in {"evidence_aware", "v2_doorway_aware", "v2_1_portal_anchored"}:
        from src.boundary_estimation import select_rectilinear_polygon_evidence_aware
        x_lines = _cluster_wall_lines(x_wall_coords, x_west, x_east, min_sep=0.70)
        z_lines = _cluster_wall_lines(z_wall_coords, z_south, z_north, min_sep=0.70)
        is_v2 = boundary_policy in {"v2_doorway_aware", "v2_1_portal_anchored"}
        poly_ccw, boundary_diagnostics = select_rectilinear_polygon_evidence_aware(
            lifted_detections,
            cam_centers_m,
            props_m,
            x_lines,
            z_lines,
            _prop_half_extents_xz,
            promote_opening_ray_cells=not is_v2,
            require_floor_for_empty_cells=is_v2,
            policy_name=boundary_policy,
        )
    else:
        poly_ccw = _extract_rectilinear_polygon_coords(
            lifted_detections,
            cam_centers_m,
            props_m,
            x_wall_coords,
            z_wall_coords,
            x_west,
            x_east,
            z_south,
            z_north,
        )

    floor_cfg = {
        "polygon_xz": poly_ccw,
        "y": 0.0,
        "thickness_m": 0.08,
        "material_hint": "captured_floor",
        "color_rgba": floor_color,
    }

    if len(poly_ccw) == 4:
        pxs = [p[0] for p in poly_ccw]
        pzs = [p[1] for p in poly_ccw]
        xw, xe, zs, zn = min(pxs), max(pxs), min(pzs), max(pzs)
        wall_defs = [
            {"id": "Wall_North", "start_xz": [xw, zn], "end_xz": [xe, zn], "thickness_m": 0.14, "color_rgba": wall_color, "openings": []},
            {"id": "Wall_East", "start_xz": [xe, zn], "end_xz": [xe, zs], "thickness_m": 0.14, "color_rgba": wall_color, "openings": []},
            {"id": "Wall_South", "start_xz": [xe, zs], "end_xz": [xw, zs], "thickness_m": 0.14, "color_rgba": wall_color, "openings": []},
            {"id": "Wall_West", "start_xz": [xw, zs], "end_xz": [xw, zn], "thickness_m": 0.14, "color_rgba": wall_color, "openings": []},
        ]
    else:
        # Walk clockwise around polygon exterior so outward normals point outside the room
        poly_cw = list(reversed(poly_ccw))
        wall_defs = []
        n_verts = len(poly_cw)
        for i in range(n_verts):
            p0 = poly_cw[i]
            p1 = poly_cw[(i + 1) % n_verts]
            if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) < 0.15:
                continue
            wall_defs.append({
                "id": f"Wall_{len(wall_defs) + 1:02d}",
                "start_xz": [p0[0], p0[1]],
                "end_xz": [p1[0], p1[1]],
                "thickness_m": 0.14,
                "color_rgba": wall_color,
                "openings": [],
            })

    if trace:
        trace.meta.update(outer_bounds=[x_west, z_south, x_east, z_north],
                          fitted_polygon=deepcopy(poly_ccw), camera_centers_m=cam_centers_m.tolist(),
                          shape_method=room_shape, boundary_policy=boundary_policy)
        if boundary_diagnostics is not None:
            trace.meta["boundary_diagnostics"] = boundary_diagnostics

    # Cluster opening candidates across frames and assign to nearest perimeter wall
    opening_clusters: list[dict[str, Any]] = []
    for det in lifted_detections:
        if trace and det.label in OPENING_LABELS:
            trace.observe(det, stage="3d_support", reason="low_opening_score" if det.score < .28 else "too_few_points")
        if det.label not in {"door", "window"} or det.score < 0.28 or len(det.points_aligned) < 350:
            continue
        pts = det.points_aligned
        p10 = np.percentile(pts, 10, axis=0)
        p90 = np.percentile(pts, 90, axis=0)
        med = np.median(pts, axis=0)
        if trace:
            trace.observe(det, median_xyz=med.tolist(), height_m=float(p90[1]-p10[1]),
                          width_m=float(max((p90-p10)[[0,2]])), supporting_frames=1)

        # Reject narrow border slivers, doors inside storage props, and cabinet-glass false windows
        if det.label == "door":
            box_w_frac = (float(det.box_xyxy[2]) - float(det.box_xyxy[0])) / max(1.0, float(det.image_hw[1]))
            if box_w_frac < 0.14 and det.score < 0.45:
                if trace:
                    trace.observe(det, stage="3d_filter", reason="narrow_image_sliver")
                continue
            allow_dup = entrance_policy == "evidence_aware"
            conflicts = storage_conflicts(pts, det.score, props_m, use_observed_bounds=True,
                                          allow_flat_door_duplicate=allow_dup)
            blocking = [c for c in conflicts if c["decision"] != "door_dominant_duplicate"]
            if blocking:
                reliable = any(c["decision"] == "reject" for c in blocking)
                if trace:
                    trace.observe(det, stage="3d_filter", storage_conflicts=conflicts,
                                  status="rejected" if reliable else "uncertain",
                                  reason="inside_storage" if reliable else "storage_conflict_review")
                if reliable:
                    continue
            elif conflicts and trace:
                trace.observe(det, storage_conflicts=conflicts)
        elif det.label == "window":
            in_cabinet_glass = any(
                p["category"] in {"cabinet", "wardrobe", "bookshelf", "refrigerator", "appliance"}
                and abs(med[0] - p["center_xyz"][0]) <= 0.5 * p["size_whd"][0] + 0.18
                and abs(med[2] - p["center_xyz"][2]) <= 0.5 * p["size_whd"][2] + 0.18
                and float(p10[1]) >= float(p.get("elevation_m", 0.0)) - 0.15
                and float(p90[1]) <= float(p.get("elevation_m", 0.0)) + float(p["size_whd"][1]) + 0.22
                and (det.score < 0.58 or float(p10[1]) >= 1.45)
                for p in props_m
            )
            if in_cabinet_glass:
                if trace:
                    trace.observe(det, stage="3d_filter", reason="cabinet_glass")
                continue

        merged = False
        for cl in opening_clusters:
            if cl["type"] == det.label and math.hypot(med[0] - cl["med"][0], med[2] - cl["med"][2]) <= 0.70:
                cl["pts"].append(pts)
                cl["raw_pts"].append(det.points_raw)
                cl["frames"].add(det.frame_idx)
                cl["members"].append(det)
                all_p = np.vstack(cl["pts"])
                cl["med"] = np.median(all_p, axis=0)
                cl["score"] = max(cl["score"], det.score)
                merged = True
                break
        if not merged:
            opening_clusters.append({
                "type": det.label,
                "pts": [pts],
                "raw_pts": [det.points_raw],
                "frames": {det.frame_idx},
                "members": [det],
                "med": med,
                "score": det.score,
                "p10": p10,
                "p90": p90,
            })

    door_count = 0
    window_count = 0
    portal_decisions: list[dict[str, Any]] = []
    use_portal_anchor = boundary_policy == "v2_1_portal_anchored"
    inlier_cam_mask_for_portal = None
    if use_portal_anchor:
        from src.boundary_estimation import filter_camera_pose_outliers
        inlier_cam_mask_for_portal, _ = filter_camera_pose_outliers(cam_centers_m)
    for cl in opening_clusters:
        pts = np.vstack(cl["pts"])
        p10 = np.percentile(pts, 10, axis=0)
        p90 = np.percentile(pts, 90, axis=0)
        med = cl["med"]

        # Find nearest wall segment
        best_wall = None
        best_dist = float("inf")
        best_proj = (0.0, 0.0)
        for w in wall_defs:
            wx0, wz0 = w["start_xz"]
            wx1, wz1 = w["end_xz"]
            dx, dz = wx1 - wx0, wz1 - wz0
            wlen = math.hypot(dx, dz)
            ux, uz = dx / wlen, dz / wlen
            nx, nz = -uz, ux
            perp_dist = abs((med[0] - wx0) * nx + (med[2] - wz0) * nz)
            s_along = (med[0] - wx0) * ux + (med[2] - wz0) * uz
            if perp_dist < best_dist and -0.35 <= s_along <= wlen + 0.35:
                best_dist = perp_dist
                best_wall = w
                best_proj = (ux, uz)

        def annotate(**fields):
            if trace:
                for observation in cl["members"]:
                    trace.observe(observation, **fields)

        annotate(supporting_frames=len(cl["frames"]), support_indices=sorted(cl["frames"]),
                 cluster_height_m=float(p90[1]-p10[1]), wall_id=best_wall["id"] if best_wall else None,
                 wall_distance_m=float(best_dist) if best_wall else None,
                 stage="wall_association", status="uncertain",
                 reason="outside_wall_distance" if best_wall else "outside_wall_segments")
        if best_wall:
            projected = pts[:, 0]*best_proj[0] + pts[:, 2]*best_proj[1]
            annotate(cluster_width_m=float(np.ptp(np.percentile(projected, [8,92]))))
        anchored_via_portal = False
        if best_wall is None or best_dist > 0.65:
            if use_portal_anchor and cl["type"] == "door":
                from src.portal_anchoring import evaluate_doorway_portal_hypotheses
                p_res = evaluate_doorway_portal_hypotheses(
                    cl, best_wall, wall_defs, lifted_detections, cam_centers_m,
                    inlier_cam_mask=inlier_cam_mask_for_portal,
                )
                portal_decisions.append(p_res)
                if p_res["anchor_to_wall"] and best_wall is not None:
                    anchored_via_portal = True
                    annotate(stage="portal_anchoring", status="uncertain",
                             reason=p_res["selected_hypothesis"], portal_scores=p_res["scores"])
                else:
                    annotate(stage="portal_anchoring", status="uncertain",
                             reason=p_res["selected_hypothesis"], portal_scores=p_res["scores"])
                    continue
            else:
                continue
        # A geometric wall association cannot resolve a competing storage label.
        allow_dup = entrance_policy == "evidence_aware"
        conflicts = [c for member in cl["members"]
                     for c in storage_conflicts(member.points_aligned, member.score, props_m,
                                                use_observed_bounds=True,
                                                allow_flat_door_duplicate=allow_dup)
                     if c["decision"] != "door_dominant_duplicate"] if cl["type"] == "door" else []
        if conflicts:
            annotate(stage="3d_filter", reason="storage_conflict_review", status="uncertain")
            continue

        wx0, wz0 = best_wall["start_xz"]
        wx1, wz1 = best_wall["end_xz"]
        wlen = math.hypot(wx1 - wx0, wz1 - wz0)
        ux, uz = best_proj
        proj_s = (pts[:, 0] - wx0) * ux + (pts[:, 2] - wz0) * uz
        s0 = float(np.percentile(proj_s, 8))
        s1 = float(np.percentile(proj_s, 92))
        raw_w = s1 - s0

        n_op_frames = len(cl.get("frames", ()))
        if cl["type"] == "door":
            # A door clipped at the left/right image edge in every view has a systematically truncated span.
            border_clipped = bool(cl["members"]) and all(
                float(m.box_xyxy[0]) <= 4.0 or float(m.box_xyxy[2]) >= float(m.image_hw[1]) - 4.0
                for m in cl["members"]
            )
            min_door_w = 0.45
            if (entrance_policy == "evidence_aware" and border_clipped
                    and n_op_frames >= 2 and float(cl["score"]) >= 0.40
                    and best_dist <= 0.15 and (p90[1] - p10[1]) >= 1.30):
                min_door_w = 0.36
            invalid = [reason for failed, reason in (
                (wlen < .85, "short_wall"), (raw_w < min_door_w, "narrow_projected_span"),
                (p90[1]-p10[1] < .55, "short_projected_span"),
                (p10[1] > 1.10, "high_bottom"), (p90[1] < 1.15, "low_top")) if failed]
            if invalid:
                annotate(stage="dimensions", reason=",".join(invalid))
                continue
            if total_keyframes >= 12 and float(cl["score"]) < 0.40 and not (
                n_op_frames >= 2 and float(cl["score"]) >= 0.36 and float(p90[1]) >= 1.70
            ):
                annotate(stage="consensus", reason="door_consensus")
                continue
            width_m = min(max(raw_w, 0.75), min(1.30, wlen - 0.24))
            center_s = 0.5 * (s0 + s1)
            offset_m = max(0.12, min(wlen - width_m - 0.12, center_s - 0.5 * width_m))
            door_h = min(max(float(p90[1]), 1.95), min(2.15, ceiling_height_m - 0.15))
            door_count += 1
            door_color = _sample_rgba(np.vstack(cl["raw_pts"]), color_tree, tree_colors, [138, 92, 58, 255])
            best_wall["openings"].append({
                "type": "door",
                "id": f"Door_{door_count:02d}",
                "offset_m": round(offset_m, 3),
                "width_m": round(width_m, 3),
                "sill_m": 0.0,
                "height_m": round(door_h, 3),
                "color_rgba": door_color,
            })
        else:
            if wlen < 0.65 or raw_w < 0.35 or float(p10[1]) >= 1.50:
                annotate(stage="dimensions", reason="window_dimensions")
                continue
            if total_keyframes >= 12 and n_op_frames < 2 and float(cl["score"]) < 0.60:
                annotate(stage="consensus", reason="window_consensus")
                continue
            width_m = min(max(raw_w, 0.55), wlen - 0.24)
            center_s = 0.5 * (s0 + s1)
            offset_m = max(0.12, min(wlen - width_m - 0.12, center_s - 0.5 * width_m))
            sill_m = max(0.45, min(1.30, float(p10[1])))
            top_m = min(ceiling_height_m - 0.15, max(sill_m + 0.50, float(p90[1])))
            win_h = top_m - sill_m
            if win_h < 0.35:
                annotate(stage="dimensions", reason="window_height")
                continue
            window_count += 1
            best_wall["openings"].append({
                "type": "window",
                "id": f"Window_{window_count:02d}",
                "offset_m": round(offset_m, 3),
                "width_m": round(width_m, 3),
                "sill_m": round(sill_m, 3),
                "height_m": round(win_h, 3),
            })
        if trace:
            ids = [trace.rows[d.frame_name, d.det_idx]["candidate_id"] for d in cl["members"]]
            best_wall["openings"][-1]["_observations"] = ids
            annotate(stage="overlap", reason="overlaps_door", status="rejected")

    d_seq, w_seq = 0, 0
    for w in wall_defs:
        w["openings"] = _merge_1d_openings(w["openings"])
        for op in w["openings"]:
            if op.get("type") == "door":
                d_seq += 1
                op["id"] = f"Door_{d_seq:02d}"
            else:
                w_seq += 1
                op["id"] = f"Window_{w_seq:02d}"

    if trace:
        retained = {cid for w in wall_defs for op in w["openings"] for cid in op["_observations"]}
        for row in trace.rows.values():
            if row["candidate_id"] in retained:
                row.update(stage="resize", status="uncertain", reason=None)
        if portal_decisions:
            trace.meta["portal_anchoring_decisions"] = portal_decisions
    return floor_cfg, wall_defs


def _trim_prop_outliers(pts: np.ndarray) -> np.ndarray:
    """Trim silhouette edge bleed using axis-wise [5%, 95%] + MAD core filtering."""
    if len(pts) < 40:
        return pts
    lo = np.percentile(pts, 4, axis=0)
    hi = np.percentile(pts, 96, axis=0)
    in_box = np.all((pts >= lo) & (pts <= hi), axis=1)
    core = pts[in_box] if int(in_box.sum()) >= 20 else pts
    med = np.median(core, axis=0)
    mad = np.median(np.abs(core - med), axis=0)
    mad = np.maximum(mad, 0.04)
    in_mad = np.all(np.abs(core - med) <= 3.2 * mad, axis=1)
    return core[in_mad] if int(in_mad.sum()) >= 20 else core


def _xz_box_iou_and_contain(a_min: np.ndarray, a_max: np.ndarray, b_min: np.ndarray, b_max: np.ndarray) -> tuple[float, float]:
    ix = max(0.0, min(float(a_max[0]), float(b_max[0])) - max(float(a_min[0]), float(b_min[0])))
    iz = max(0.0, min(float(a_max[1]), float(b_max[1])) - max(float(a_min[1]), float(b_min[1])))
    inter = ix * iz
    area_a = max(1e-6, float(a_max[0] - a_min[0]) * float(a_max[1] - a_min[1]))
    area_b = max(1e-6, float(b_max[0] - b_min[0]) * float(b_max[1] - b_min[1]))
    return inter / max(1e-6, area_a + area_b - inter), inter / area_a


def _orient_prop_to_room_or_camera(
    center_xz: np.ndarray,
    dx_m: float,
    dz_m: float,
    cam_xz: np.ndarray,
    walls_cfg: list[dict[str, Any]],
    max_wall_dist: float = 0.65,
) -> tuple[float, float, float]:
    """Apply 2-rule orientation heuristic: back to nearest wall segment within max_wall_dist, else face camera.

    Returns (width_m, depth_m, yaw_deg) matching room_builder's +Z forward convention.
    """
    min_dist = float("inf")
    wall_yaw = 0.0
    for w in walls_cfg:
        wx0, wz0 = w["start_xz"]
        wx1, wz1 = w["end_xz"]
        dx, dz = wx1 - wx0, wz1 - wz0
        wlen = math.hypot(dx, dz)
        if wlen < 1e-4:
            continue
        ux, uz = dx / wlen, dz / wlen
        s = max(0.0, min(wlen, (center_xz[0] - wx0) * ux + (center_xz[1] - wz0) * uz))
        closest_x, closest_z = wx0 + s * ux, wz0 + s * uz
        dist = math.hypot(center_xz[0] - closest_x, center_xz[1] - closest_z)
        if dist < min_dist:
            min_dist = dist
            # Inward normal from wall toward room interior: clockwise wall -> inward is (uz, -ux)
            in_x, in_z = uz, -ux
            if abs(in_x) >= abs(in_z):
                wall_yaw = 90.0 if in_x >= 0.0 else -90.0
            else:
                wall_yaw = 0.0 if in_z >= 0.0 else 180.0

    if min_dist <= max_wall_dist:
        yaw_deg = wall_yaw
    else:
        to_cam = cam_xz - center_xz
        if abs(to_cam[0]) >= abs(to_cam[1]):
            yaw_deg = 90.0 if to_cam[0] >= 0.0 else -90.0
        else:
            yaw_deg = 0.0 if to_cam[1] >= 0.0 else 180.0

    # Local +Z aligns with world +/-X when |yaw_deg| == 90, so swap (w, d) accordingly
    if abs(abs(yaw_deg) - 90.0) < 1e-3:
        return dz_m, dx_m, yaw_deg
    return dx_m, dz_m, yaw_deg


def _xz_boxes_should_merge(a_min: np.ndarray, a_max: np.ndarray, b_min: np.ndarray, b_max: np.ndarray) -> bool:
    """Return True if two same-group XZ footprints overlap, contain one another, or touch closely along an edge."""
    ix = max(0.0, min(float(a_max[0]), float(b_max[0])) - max(float(a_min[0]), float(b_min[0])))
    iz = max(0.0, min(float(a_max[1]), float(b_max[1])) - max(float(a_min[1]), float(b_min[1])))
    inter = ix * iz
    area_a = max(1e-6, float(a_max[0] - a_min[0]) * float(a_max[1] - a_min[1]))
    area_b = max(1e-6, float(b_max[0] - b_min[0]) * float(b_max[1] - b_min[1]))
    iou = inter / max(1e-6, area_a + area_b - inter)
    min_cont = inter / min(area_a, area_b)
    if iou >= 0.15 or min_cont >= 0.35:
        return True

    # Check close edge-touching (e.g. headboard or footboard touching mattress)
    gap_x = max(0.0, max(float(a_min[0]) - float(b_max[0]), float(b_min[0]) - float(a_max[0])))
    gap_z = max(0.0, max(float(a_min[1]) - float(b_max[1]), float(b_min[1]) - float(a_max[1])))
    min_w_x = max(1e-6, min(float(a_max[0] - a_min[0]), float(b_max[0] - b_min[0])))
    min_w_z = max(1e-6, min(float(a_max[1] - a_min[1]), float(b_max[1] - b_min[1])))
    if (gap_z <= 0.25 and ix / min_w_x >= 0.40) or (gap_x <= 0.25 and iz / min_w_z >= 0.40):
        return True

    c_a = 0.5 * (a_min + a_max)
    c_b = 0.5 * (b_min + b_max)
    return float(np.linalg.norm(c_a - c_b)) <= 0.40


def _merge_cluster_into(target: dict[str, Any], src: dict[str, Any]) -> None:
    target["pts_list"].extend(src["pts_list"])
    target["raw_list"].extend(src["raw_list"])
    target["frames"].update(src["frames"])
    target.setdefault("observations", []).extend(src.get("observations", []))
    target["score"] = max(target["score"], src["score"])
    all_p = np.vstack(target["pts_list"])
    target["min"] = np.percentile(all_p, 5, axis=0)
    target["max"] = np.percentile(all_p, 95, axis=0)


def _max_true_rect(grid: np.ndarray) -> tuple[int, int, int, int, int]:
    """Return (area, z0, x0, z1, x1) of the largest True rectangle inside a 2D bool grid."""
    nz_g, nx_g = grid.shape
    heights = np.zeros(nx_g, dtype=int)
    best = (0, 0, 0, 0, 0)
    for r in range(nz_g):
        heights = np.where(grid[r], heights + 1, 0)
        stack: list[tuple[int, int]] = []
        for c in range(nx_g + 1):
            h = int(heights[c]) if c < nx_g else 0
            start = c
            while stack and stack[-1][1] > h:
                idx_s, hs = stack.pop()
                area = hs * (c - idx_s)
                if area > best[0]:
                    best = (area, r - hs + 1, idx_s, r + 1, c)
                start = idx_s
            stack.append((start, h))
    return best


def _decompose_hollow_prop_points(all_p: np.ndarray, cat: str) -> list[np.ndarray]:
    """Split concave L/U-shaped counters/cabinets into wall-hugging rectangular runs."""
    if cat not in {"counter", "cabinet", "wardrobe", "bookshelf", "desk", "sofa"} or len(all_p) < 120:
        return [all_p]
    p5 = np.percentile(all_p[:, [0, 2]], 5, axis=0)
    p95 = np.percentile(all_p[:, [0, 2]], 95, axis=0)
    span_x = float(p95[0] - p5[0])
    span_z = float(p95[1] - p5[1])
    if span_x < 1.15 or span_z < 1.15:
        return [all_p]

    res = 0.22
    nx = max(2, int(math.ceil(span_x / res)))
    nz = max(2, int(math.ceil(span_z / res)))
    occ = np.zeros((nz, nx), dtype=bool)
    ixs = np.clip(((all_p[:, 0] - p5[0]) / res).astype(int), 0, nx - 1)
    izs = np.clip(((all_p[:, 2] - p5[1]) / res).astype(int), 0, nz - 1)
    occ[izs, ixs] = True
    if float(occ.mean()) >= 0.64:
        return [all_p]

    arms: list[np.ndarray] = []
    work = occ.copy()
    for _ in range(4):
        area, z0, x0, z1, x1 = _max_true_rect(work)
        if area < 4:
            break
        work[z0:z1, x0:x1] = False
        rx0, rx1 = p5[0] + x0 * res, p5[0] + x1 * res
        rz0, rz1 = p5[1] + z0 * res, p5[1] + z1 * res
        if max(rx1 - rx0, rz1 - rz0) < 0.65:
            continue
        sel = (
            (all_p[:, 0] >= rx0 - 0.06) & (all_p[:, 0] <= rx1 + 0.06)
            & (all_p[:, 2] >= rz0 - 0.06) & (all_p[:, 2] <= rz1 + 0.06)
        )
        if int(sel.sum()) >= 60:
            arms.append(all_p[sel])
    return arms if len(arms) >= 2 else [all_p]


def _extract_props(
    lifted_detections: list[LiftedDetection],
    cam_centers_m: np.ndarray,
    color_tree: cKDTree | None,
    tree_colors: np.ndarray | None,
    ceiling_height_m: float = 2.65,
    total_keyframes: int = 0,
    bounds_policy: str = "pooled",
) -> list[dict[str, Any]]:
    """Cluster, deduplicate, and package prop bounding volumes from lifted prop masks."""
    if bounds_policy not in {"pooled", "equal_frame", "visibility_aware"}:
        raise ValueError("Unknown prop bounds policy")
    obs: list[dict[str, Any]] = []
    # Index same-frame door detections so storage observations can record exact overlap dominance.
    doors_by_frame: dict[int, list[tuple[float, tuple[float, float, float, float]]]] = {}
    for det in lifted_detections:
        if det.label == "door" and det.score >= 0.28 and len(det.points_aligned) >= 350:
            doors_by_frame.setdefault(det.frame_idx, []).append((float(det.score), tuple(float(v) for v in det.box_xyxy)))
    for det in lifted_detections:
        if det.label not in PROP_LABELS or det.score < 0.27 or len(det.points_aligned) < 180:
            continue
        trimmed = _trim_prop_outliers(det.points_aligned)
        p_min = np.percentile(trimmed, 5, axis=0)
        p_max = np.percentile(trimmed, 95, axis=0)
        cam_xz = cam_centers_m[det.frame_idx, [0, 2]] if det.frame_idx < len(cam_centers_m) else np.zeros(2)
        det_box = tuple(float(v) for v in det.box_xyxy)
        dominant_door = any(
            d_score >= float(det.score) + 0.04 and _box_iou_and_containment(det_box, d_box)[0] >= 0.85
            for d_score, d_box in doors_by_frame.get(det.frame_idx, ())
        )
        obs.append({
            "category": det.label,
            "group": COMPATIBLE_MERGE_GROUPS.get(det.label, det.label),
            "score": det.score,
            "frame_idx": det.frame_idx,
            "pts": trimmed,
            "raw_pts": det.points_raw,
            "min": p_min,
            "max": p_max,
            "cam_xz": cam_xz,
            "observation": {
                "id": f"{Path(det.frame_name).stem}:{det.det_idx}",
                "frame": Path(det.frame_name).name, "frame_index": int(det.frame_idx),
                "detection_index": int(det.det_idx), "raw_label": det.raw_label,
                "category": det.label, "score": float(det.score),
                "point_count": int(len(trimmed)),
                "box_xyxy": [float(v) for v in det.box_xyxy],
                "image_hw": [int(det.image_hw[0]), int(det.image_hw[1])],
                "bounds_p05_p95_m": [p_min.tolist(), p_max.tolist()],
                "dominant_door_overlap": bool(dominant_door),
            },
        })

    # Seed one cluster per observation, then merge transitively until convergence
    obs.sort(key=lambda o: o["score"], reverse=True)
    clusters: list[dict[str, Any]] = [
        {
            "category": item["category"],
            "group": item["group"],
            "score": item["score"],
            "frames": {item["frame_idx"]},
            "observations": [item["observation"]],
            "pts_list": [item["pts"]],
            "raw_list": [item["raw_pts"]],
            "min": item["min"].copy(),
            "max": item["max"].copy(),
            "best_cam_xz": item["cam_xz"],
        }
        for item in obs
    ]

    changed = True
    while changed:
        changed = False
        next_clusters: list[dict[str, Any]] = []
        for cl in clusters:
            merged = False
            for target in next_clusters:
                if target["group"] == cl["group"] and _xz_boxes_should_merge(
                    cl["min"][[0, 2]], cl["max"][[0, 2]], target["min"][[0, 2]], target["max"][[0, 2]]
                ):
                    # Keep upper wall-mounted cupboards separate from lower/floor cupboards
                    if target["group"] == "storage":
                        y_overlap = min(float(target["max"][1]), float(cl["max"][1])) - max(float(target["min"][1]), float(cl["min"][1]))
                        tiers_disjoint = min(float(target["min"][1]), float(cl["min"][1])) < 0.95 and max(float(target["min"][1]), float(cl["min"][1])) >= 1.35
                        if (y_overlap < -0.10 and (float(target["min"][1]) >= 1.05 or float(cl["min"][1]) >= 1.05)) or tiers_disjoint:
                            continue
                    _merge_cluster_into(target, cl)
                    merged = True
                    changed = True
                    break
            if not merged:
                next_clusters.append(cl)
        clusters = next_clusters

    # Suppress false low-scoring props (e.g. cabinet on top of a bed) contained inside a larger primary prop
    clusters.sort(key=lambda c: c["score"], reverse=True)
    filtered_clusters: list[dict[str, Any]] = []
    for cl in clusters:
        if cl["category"] not in ELEVATED_PROP_LABELS:
            contained = False
            for kept in filtered_clusters:
                if kept["score"] >= cl["score"] + 0.08:
                    iou, cont = _xz_box_iou_and_contain(cl["min"][[0, 2]], cl["max"][[0, 2]], kept["min"][[0, 2]], kept["max"][[0, 2]])
                    y_overlap = min(float(cl["max"][1]), float(kept["max"][1])) - max(float(cl["min"][1]), float(kept["min"][1]))
                    # Never suppress upper wall cupboards suspended clearly above floor counters
                    if cont >= 0.55 and cl["score"] < 0.42 and y_overlap > -0.15:
                        contained = True
                        break
                    # Special case: desk + cabinet overlapping at identical position -> keep higher-scored category and absorb points
                    if iou >= 0.45 and y_overlap > -0.15 and {cl["category"], kept["category"]} <= {"desk", "table", "cabinet", "wardrobe"}:
                        kept["pts_list"].extend(cl["pts_list"])
                        kept["raw_list"].extend(cl["raw_list"])
                        kept["frames"].update(cl["frames"])
                        kept["observations"].extend(cl["observations"])
                        all_p = np.vstack(kept["pts_list"])
                        kept["min"] = np.percentile(all_p, 5, axis=0)
                        kept["max"] = np.percentile(all_p, 95, axis=0)
                        contained = True
                        break
            if contained:
                continue
        filtered_clusters.append(cl)

    # Drop weak low-confidence secondary fixture outliers when a high-confidence detection of that fixture exists
    best_fixture_score: dict[str, float] = {}
    for cl in filtered_clusters:
        cat = cl["category"]
        if cat in {"sink", "stove", "refrigerator", "bed"}:
            best_fixture_score[cat] = max(best_fixture_score.get(cat, 0.0), float(cl["score"]))
    filtered_clusters = [
        cl
        for cl in filtered_clusters
        if not (
            cl["category"] in best_fixture_score
            and float(cl["score"]) < 0.40
            and best_fixture_score[cl["category"]] >= float(cl["score"]) + 0.35
        )
    ]

    # Multi-frame consensus & room-coherence filter for dense multi-keyframe walkthroughs
    if total_keyframes >= 12:
        has_strong_kitchen = any(
            cl["category"] in {"stove", "sink", "refrigerator"} and float(cl["score"]) >= 0.58
            for cl in filtered_clusters
        )
        consensus: list[dict[str, Any]] = []
        for cl in filtered_clusters:
            n_frames = len(cl["frames"])
            sc = float(cl["score"])
            cat = cl["category"]
            if n_frames < 2 and sc < 0.62:
                continue
            if cat in {"chair", "lamp", "tv", "rug"} and sc < 0.42:
                continue
            if cat in {"appliance", "bookshelf"} and sc < 0.50:
                continue
            if has_strong_kitchen and cat in {"bed", "sofa"} and sc < 0.55:
                continue
            consensus.append(cl)
        filtered_clusters = consensus

    # Convert to provisional manifest prop dicts (orientation finalized once room walls are known)
    counts: dict[str, int] = {}
    props: list[dict[str, Any]] = []
    max_prop_y = max(0.30, float(ceiling_height_m) - 0.04)
    for cl in filtered_clusters:
        cat = cl["category"]
        cluster_pts = np.vstack(cl["pts_list"])
        below_ceil = cluster_pts[cluster_pts[:, 1] <= max_prop_y]
        if len(below_ceil) >= 20:
            cluster_pts = below_ceil
        sample_luma = 24 if cat in {"refrigerator", "stove", "microwave", "tv"} else (38 if cat in {"cabinet", "wardrobe", "chair"} else 65)
        rgba = _sample_rgba(np.vstack(cl["raw_list"]), color_tree, tree_colors, DEFAULT_PROP_COLORS.get(cat, [150, 150, 160, 255]), min_luma=sample_luma)

        parts = _decompose_hollow_prop_points(cluster_pts, cat)
        for arm_pts in parts:
            lo_q = 2 if cat == "counter" else 5
            hi_q = 98 if cat == "counter" else 95
            p_min = np.percentile(arm_pts, lo_q, axis=0)
            p_max = np.percentile(arm_pts, hi_q, axis=0)
            applied_policy = "pooled"
            vis_diag: dict[str, Any] | None = None
            if bounds_policy == "equal_frame" and len(parts) == 1:
                from src.observation_bounds import equal_frame_bounds
                frame_points = {}
                for observation, points in zip(cl["observations"], cl["pts_list"]):
                    selected = points[points[:, 1] <= max_prop_y]
                    if len(selected):
                        frame_points.setdefault(observation["frame_index"], []).append(selected)
                if frame_points:
                    p_min, p_max = equal_frame_bounds(
                        {frame: np.vstack(groups) for frame, groups in frame_points.items()}, (lo_q, hi_q))
                    applied_policy = "equal_frame"
            elif bounds_policy == "visibility_aware" and len(parts) == 1:
                from src.observation_bounds import visibility_aware_bounds
                frame_recs = []
                for observation, points in zip(cl["observations"], cl["pts_list"]):
                    selected = points[points[:, 1] <= max_prop_y]
                    if len(selected):
                        frame_recs.append({
                            "frame_index": observation["frame_index"],
                            "points": selected,
                            "score": observation["score"],
                            "box_xyxy": observation.get("box_xyxy"),
                            "image_hw": observation.get("image_hw"),
                        })
                if frame_recs:
                    (p_min, p_max), vis_diag = visibility_aware_bounds(frame_recs, percentiles=(lo_q, hi_q))
                    applied_policy = "visibility_aware"
            if cat == "counter":
                p_min[1] = float(np.percentile(arm_pts[:, 1], 5))
                p_max[1] = float(np.percentile(arm_pts[:, 1], 95))
            min_xz = {"refrigerator": 0.48, "bed": 0.65}.get(cat, 0.18)
            dx = max(min_xz, float(p_max[0] - p_min[0]))
            dz = max(min_xz, float(p_max[2] - p_min[2]))
            y_bot = min(max(0.0, float(p_min[1])), max(0.0, max_prop_y - 0.12))
            y_top = min(max_prop_y, max(y_bot + 0.12, float(p_max[1])))

            arm_cat = "cabinet" if (cat == "wardrobe" and y_bot >= 1.05) else cat
            if (arm_cat in ELEVATED_PROP_LABELS and y_bot > 0.25) or (arm_cat == "cabinet" and y_bot >= 1.05):
                elevation_m = y_bot
                h_m = max(0.18 if arm_cat == "cabinet" else 0.12, y_top - y_bot)
            else:
                elevation_m = 0.0
                h_m = min(max_prop_y, max(0.22, y_top))

            # Reject physically impossible floating sinks (e.g. upper cabinet/jar mislabels)
            if arm_cat == "sink" and elevation_m >= 1.35:
                continue

            counts[arm_cat] = counts.get(arm_cat, 0) + 1
            pid = f"{arm_cat.capitalize()}_{counts[arm_cat]:02d}"
            cx = 0.5 * float(p_min[0] + p_max[0])
            cz = 0.5 * float(p_min[2] + p_max[2])

            props.append({
                "id": pid,
                "category": arm_cat,
                "center_xyz": [round(cx, 3), round(elevation_m + 0.5 * h_m, 3), round(cz, 3)],
                "size_whd": [round(dx, 3), round(h_m, 3), round(dz, 3)],
                "yaw_deg": 0.0,
                "elevation_m": round(elevation_m, 3),
                "confidence": round(float(cl["score"]), 3),
                "color_rgba": rgba,
                "reconstruction_evidence": {
                    "version": "1.0", "scope": "source_cluster_before_final_fit",
                    "bounds_policy": applied_policy,
                    "height_bounds_policy": "pooled" if cat == "counter" else applied_policy,
                    "coordinate_space": "aligned_metric_before_room_resize",
                    "observations": sorted(deepcopy(cl["observations"]), key=lambda row: (row["frame_index"], row["detection_index"])),
                    "supporting_frames": sorted(cl["frames"]),
                    "category_scores": {label: max(o["score"] for o in cl["observations"] if o["category"] == label)
                                        for label in sorted({o["category"] for o in cl["observations"]})},
                    "part_bounds_m": [p_min.tolist(), p_max.tolist()],
                    "observed_extent_m": (p_max-p_min).tolist(),
                    "provisional_size_whd_m": [dx, h_m, dz],
                    "visibility_diagnostics": vis_diag,
                    "review_status": "unreviewed", "physically_measured": False,
                },
                "_supporting_frames": len(cl["frames"]),
                "_best_cam_xz": cl["best_cam_xz"],
                "_dx": dx,
                "_dz": dz,
            })
    return props


def _attach_wall_prop_flush(
    cat: str,
    cx: float,
    cz: float,
    w_m: float,
    d_m: float,
    yaw_deg: float,
    walls_cfg: list[dict[str, Any]],
) -> tuple[float, float, float, float, bool]:
    """Attach kitchen slabs and wall-facing storage units flush against their backing wall."""
    wall_attached_cats = {"counter", "cabinet", "wardrobe", "bookshelf", "refrigerator", "desk"}
    if cat not in wall_attached_cats:
        return cx, cz, w_m, d_m, False

    yaw_rad = math.radians(yaw_deg)
    # Local +Z inward direction for room_builder yaw convention
    in_x, in_z = math.sin(yaw_rad), math.cos(yaw_rad)
    best_wall = None
    best_gap = float("inf")
    best_norm = (0.0, 0.0)

    for w in walls_cfg:
        wx0, wz0 = w["start_xz"]
        wx1, wz1 = w["end_xz"]
        dx, dz = wx1 - wx0, wz1 - wz0
        wlen = math.hypot(dx, dz)
        if wlen < 0.25:
            continue
        ux, uz = dx / wlen, dz / wlen
        w_in_x, w_in_z = uz, -ux
        if w_in_x * in_x + w_in_z * in_z < 0.75:
            continue
        s = (cx - wx0) * ux + (cz - wz0) * uz
        if s < -0.15 or s > wlen + 0.15:
            continue
        # Do not attach across a doorway opening
        blocked_by_door = any(
            op.get("type") == "door"
            and (float(op["offset_m"]) - 0.15) <= s <= (float(op["offset_m"]) + float(op["width_m"]) + 0.15)
            for op in w.get("openings", [])
        )
        if blocked_by_door:
            continue
        dist_center = (cx - wx0) * w_in_x + (cz - wz0) * w_in_z
        gap = dist_center - 0.5 * float(w.get("thickness_m", 0.14)) - 0.5 * d_m
        if -0.08 <= gap <= 0.75 and gap < best_gap:
            best_gap = gap
            best_wall = w
            best_norm = (w_in_x, w_in_z)

    if best_wall is None:
        return cx, cz, w_m, d_m, False

    target_gap = 0.005
    if best_gap <= target_gap:
        # Push slightly inward if intersecting wall face
        push = target_gap - best_gap
        return cx + push * best_norm[0], cz + push * best_norm[1], w_m, d_m, True

    delta = best_gap - target_gap
    max_ext_d = {"counter": 0.85, "desk": 0.75, "refrigerator": 0.70, "wardrobe": 0.60, "cabinet": 0.40, "bookshelf": 0.48}.get(cat, 0.62)
    ext = min(delta, max(0.0, max_ext_d - d_m))
    if ext > 0.0:
        d_m += ext
        cx -= 0.5 * ext * best_norm[0]
        cz -= 0.5 * ext * best_norm[1]
    slide = delta - ext
    if slide > 0.0:
        cx -= slide * best_norm[0]
        cz -= slide * best_norm[1]
    return cx, cz, w_m, d_m, True


def _attach_wall_prop_flush_v263(
    prop_id: str,
    cat: str,
    cx: float,
    cz: float,
    w_m: float,
    d_m: float,
    yaw_deg: float,
    walls_cfg: list[dict[str, Any]],
    *,
    max_slide_m: float = 0.28,
) -> tuple[float, float, float, float, bool, dict[str, Any]]:
    """Evidence-gated wall attachment (Engine V2.6.3) with full pre/post audit trail.

    Prevents aggressive half-metre wall sliding and excessive counter depth
    inflation when depth noise leaves a large gap between an object and wall.
    """
    orig_cx, orig_cz, orig_d = cx, cz, d_m
    wall_attached_cats = {"counter", "cabinet", "wardrobe", "bookshelf", "refrigerator", "desk"}
    if cat not in wall_attached_cats:
        return cx, cz, w_m, d_m, False, {
            "prop_id": prop_id, "category": cat, "attached": False, "reason": "non_wall_attached_category",
            "raw_gap_m": None, "ext_d_m": 0.0, "slide_m": 0.0, "total_shift_m": 0.0,
        }

    yaw_rad = math.radians(yaw_deg)
    in_x, in_z = math.sin(yaw_rad), math.cos(yaw_rad)
    best_wall = None
    best_gap = float("inf")
    best_norm = (0.0, 0.0)
    for w in walls_cfg:
        wx0, wz0 = w["start_xz"]
        wx1, wz1 = w["end_xz"]
        dx, dz = wx1 - wx0, wz1 - wz0
        wlen = math.hypot(dx, dz)
        if wlen < 0.25:
            continue
        ux, uz = dx / wlen, dz / wlen
        w_in_x, w_in_z = uz, -ux
        if w_in_x * in_x + w_in_z * in_z < 0.75:
            continue
        s = (cx - wx0) * ux + (cz - wz0) * uz
        if s < -0.15 or s > wlen + 0.15:
            continue
        blocked_by_door = any(
            op.get("type") == "door"
            and (float(op["offset_m"]) - 0.15) <= s <= (float(op["offset_m"]) + float(op["width_m"]) + 0.15)
            for op in w.get("openings", [])
        )
        if blocked_by_door:
            continue
        dist_center = (cx - wx0) * w_in_x + (cz - wz0) * w_in_z
        gap = dist_center - 0.5 * float(w.get("thickness_m", 0.14)) - 0.5 * d_m
        if -0.08 <= gap <= 0.75 and gap < best_gap:
            best_gap = gap
            best_wall = w
            best_norm = (w_in_x, w_in_z)

    if best_wall is None:
        return cx, cz, w_m, d_m, False, {
            "prop_id": prop_id, "category": cat, "attached": False, "reason": "no_aligned_wall_within_range",
            "raw_gap_m": None, "ext_d_m": 0.0, "slide_m": 0.0, "total_shift_m": 0.0,
        }

    target_gap = 0.005
    if best_gap <= target_gap:
        push = target_gap - best_gap
        cx += push * best_norm[0]
        cz += push * best_norm[1]
        return cx, cz, w_m, d_m, True, {
            "prop_id": prop_id, "category": cat, "wall_id": best_wall.get("id"), "attached": True,
            "reason": "pushed_out_of_wall_face", "raw_gap_m": round(best_gap, 4),
            "ext_d_m": 0.0, "slide_m": round(push, 4), "total_shift_m": round(push, 4),
            "orig_xz": [round(orig_cx, 3), round(orig_cz, 3)], "final_xz": [round(cx, 3), round(cz, 3)],
            "orig_depth_m": round(orig_d, 3), "final_depth_m": round(d_m, 3),
        }

    delta = best_gap - target_gap
    max_ext_d = {"counter": 0.72, "desk": 0.68, "refrigerator": 0.68, "wardrobe": 0.60, "cabinet": 0.40, "bookshelf": 0.44}.get(cat, 0.58)
    ext = min(delta, max(0.0, max_ext_d - d_m))
    raw_slide = delta - ext
    applied_slide = min(raw_slide, max_slide_m)
    capped = raw_slide > max_slide_m
    if ext > 0.0:
        d_m += ext
        cx -= 0.5 * ext * best_norm[0]
        cz -= 0.5 * ext * best_norm[1]
    if applied_slide > 0.0:
        cx -= applied_slide * best_norm[0]
        cz -= applied_slide * best_norm[1]
    shift = math.hypot(cx - orig_cx, cz - orig_cz)
    return cx, cz, w_m, d_m, (not capped), {
        "prop_id": prop_id, "category": cat, "wall_id": best_wall.get("id"), "attached": not capped,
        "reason": "capped_excessive_wall_slide_review" if capped else "evidence_gated_wall_attach",
        "raw_gap_m": round(best_gap, 4), "ext_d_m": round(ext, 4),
        "raw_slide_m": round(raw_slide, 4), "slide_m": round(applied_slide, 4),
        "total_shift_m": round(shift, 4),
        "orig_xz": [round(orig_cx, 3), round(orig_cz, 3)], "final_xz": [round(cx, 3), round(cz, 3)],
        "orig_depth_m": round(orig_d, 3), "final_depth_m": round(d_m, 3),
    }


def _apply_prop_min_dimensions(
    cat: str,
    w_m: float,
    h_m: float,
    d_m: float,
    elev: float,
) -> tuple[float, float, float]:
    """Ensure squashed side-view depth/width detections stay physically plausible."""
    mins: dict[str, tuple[float, float, float]] = {
        "chair": (0.48, 0.72, 0.48),
        "desk": (0.55, 0.48, 0.48),
        "counter": (0.55, 0.75, 0.48),
        "wardrobe": (0.50, 1.50, 0.46),
        "refrigerator": (0.50, 1.40, 0.52),
        "cabinet": (0.45, 0.42 if elev >= 1.0 else 0.65, 0.34 if elev >= 1.0 else 0.38),
        "microwave": (0.42, 0.26, 0.30),
        "sink": (0.48, 0.16, 0.40),
        "stove": (0.55, 0.10, 0.45),
        "tv": (0.38, 0.22, 0.18),
    }
    mw, mh, md = mins.get(cat, (0.0, 0.0, 0.0))
    return max(w_m, mw), max(h_m, mh), max(d_m, md)


def _connect_l_counters(props: list[dict[str, Any]]) -> None:
    """Close empty corner gaps where two perpendicular counter arms meet near a shared corner."""
    counters = [p for p in props if p["category"] == "counter" and float(p.get("elevation_m", 0.0)) == 0.0]
    for i in range(len(counters)):
        for j in range(i + 1, len(counters)):
            ca, cb = counters[i], counters[j]
            ya, yb = float(ca["yaw_deg"]), float(cb["yaw_deg"])
            da = abs((ya - yb + 180.0) % 360.0 - 180.0)
            if abs(da - 90.0) > 15.0:
                continue
            # Identify counter running along X (yaw ~ 0/180) vs along Z (yaw ~ +/-90)
            if abs(abs(ya) - 90.0) >= 15.0 and abs(abs(yb) - 90.0) < 15.0:
                cx_p, cz_p = ca, cb
            elif abs(abs(yb) - 90.0) >= 15.0 and abs(abs(ya) - 90.0) < 15.0:
                cx_p, cz_p = cb, ca
            else:
                continue

            hx_x, hz_x = _prop_half_extents_xz(cx_p)
            hx_z, hz_z = _prop_half_extents_xz(cz_p)
            x_min_1, x_max_1 = float(cx_p["center_xyz"][0]) - hx_x, float(cx_p["center_xyz"][0]) + hx_x
            z_min_1, z_max_1 = float(cx_p["center_xyz"][2]) - hz_x, float(cx_p["center_xyz"][2]) + hz_x
            x_min_2, x_max_2 = float(cz_p["center_xyz"][0]) - hx_z, float(cz_p["center_xyz"][0]) + hx_z
            z_min_2, z_max_2 = float(cz_p["center_xyz"][2]) - hz_z, float(cz_p["center_xyz"][2]) + hz_z

            gap_x = max(0.0, max(x_min_1, x_min_2) - min(x_max_1, x_max_2))
            gap_z = max(0.0, max(z_min_1, z_min_2) - min(z_max_1, z_max_2))
            if gap_x > 1.05 or gap_z > 1.05:
                continue

            # Extend the X-running counter to the outer X edge of the Z-running counter,
            # and butt the Z-running counter flush against the front Z face of the X-running counter.
            if float(cx_p["center_xyz"][0]) <= float(cz_p["center_xyz"][0]):
                new_x1_min, new_x1_max = x_min_1, max(x_max_1, x_max_2)
            else:
                new_x1_min, new_x1_max = min(x_min_1, x_min_2), x_max_1
            if float(cz_p["center_xyz"][2]) <= float(cx_p["center_xyz"][2]):
                new_z2_min, new_z2_max = z_min_2, z_min_1
            else:
                new_z2_min, new_z2_max = z_max_1, z_max_2

            if (new_x1_max - new_x1_min) >= 0.4 and (new_z2_max - new_z2_min) >= 0.4:
                h_avg = round(0.5 * (float(cx_p["size_whd"][1]) + float(cz_p["size_whd"][1])), 3)
                if abs(float(cx_p["size_whd"][1]) - float(cz_p["size_whd"][1])) <= 0.08:
                    cx_p["size_whd"][1] = h_avg
                    cx_p["center_xyz"][1] = round(0.5 * h_avg, 3)
                    cz_p["size_whd"][1] = h_avg
                    cz_p["center_xyz"][1] = round(0.5 * h_avg, 3)
                cx_p["center_xyz"][0] = round(0.5 * (new_x1_min + new_x1_max), 3)
                cx_p["size_whd"][0] = round(new_x1_max - new_x1_min, 3)
                cz_p["center_xyz"][2] = round(0.5 * (new_z2_min + new_z2_max), 3)
                cz_p["size_whd"][0] = round(new_z2_max - new_z2_min, 3)


def _connect_collinear_counters_v23(
    props: list[dict[str, Any]],
    walls: list[dict[str, Any]] | None = None,
    *,
    max_gap_m: float = 0.72,
    max_height_diff_m: float = 0.12,
    max_depth_diff_m: float = 0.25,
    max_wall_offset_diff_m: float = 0.22,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Generalizable collinear kitchen countertop continuity with explicit contradiction checks (V2.3).

    Merges adjacent collinear floor-standing countertop runs ONLY when:
    - Orientation agrees within 15 deg and wall-normal offset within `max_wall_offset_diff_m`
    - Countertop heights agree within `max_height_diff_m` and depths within `max_depth_diff_m`
    - No freestanding/incompatible appliance (refrigerator, stove, dishwasher, washing machine,
      wardrobe, cabinet, desk) occupies the gap between the two runs
    - No door opening overlaps the gap span on the supporting wall

    Preserves full reversible provenance (`merged_counter_segments`) and merge confidence.
    """
    from shapely.geometry import box as shapely_box
    from src.validation.playability import footprint

    counters = [p for p in props if p.get("category") == "counter" and float(p.get("elevation_m", 0.0)) <= 0.05]
    blocking_cats = {"refrigerator", "wardrobe", "cabinet", "desk", "table", "chair", "sofa", "bed", "appliance"}
    merged_ids: set[str] = set()
    audit: list[dict[str, Any]] = []

    def _gap_blocked_by_prop(gap_box, ignore_ids: set[str], max_counter_h: float) -> str | None:
        gap_area = max(1e-6, float(gap_box.area))
        for q in props:
            if q["id"] in ignore_ids or q["id"] in merged_ids:
                continue
            qcat = str(q.get("category", "")).lower()
            qelev = float(q.get("elevation_m", 0.0))
            qh = float(q["size_whd"][1])
            if qelev > 0.65:
                continue
            # An under-counter base cabinet shorter than the countertop SUPPORTS slab continuity;
            # only tall cabinets/pantries break it.
            if qcat == "cabinet" and qelev <= 0.05 and qh <= max_counter_h + 0.05:
                continue
            # Floor-standing appliances/storage/furniture inside a gap contradict slab continuity
            if qcat in blocking_cats or (qcat in {"stove", "sink", "microwave"} and qelev <= 0.35):
                qp = footprint(q)
                inter = float(gap_box.intersection(qp).area)
                if inter / gap_area >= 0.15 or inter / max(1e-6, float(qp.area)) >= 0.25:
                    return q["id"]
        return None

    def _gap_blocked_by_door(gap_box) -> str | None:
        if not walls:
            return None
        for w in walls:
            ax, az = float(w["start_xz"][0]), float(w["start_xz"][1])
            bx, bz = float(w["end_xz"][0]), float(w["end_xz"][1])
            wl = math.hypot(bx - ax, bz - az)
            if wl < 1e-4:
                continue
            ux, uz = (bx - ax) / wl, (bz - az) / wl
            nx, nz = uz, -ux
            for o in w.get("openings", []):
                if o.get("type") != "door":
                    continue
                s0 = float(o["offset_m"])
                s1 = s0 + float(o["width_m"])
                xs = [ax + ux * s0, ax + ux * s1, ax + ux * s0 + nx * 0.55, ax + ux * s1 + nx * 0.55]
                zs = [az + uz * s0, az + uz * s1, az + uz * s0 + nz * 0.55, az + uz * s1 + nz * 0.55]
                dbox = shapely_box(min(xs), min(zs), max(xs), max(zs))
                if float(gap_box.intersection(dbox).area) >= 0.04:
                    return o["id"]
        return None

    for i in range(len(counters)):
        ca = counters[i]
        if ca["id"] in merged_ids:
            continue
        ya = float(ca.get("yaw_deg", 0.0))
        a_along_x = abs(abs(ya) - 90.0) >= 15.0
        for j in range(i + 1, len(counters)):
            cb = counters[j]
            if cb["id"] in merged_ids:
                continue
            yb = float(cb.get("yaw_deg", 0.0))
            b_along_x = abs(abs(yb) - 90.0) >= 15.0
            if a_along_x != b_along_x:
                continue
            if abs((ya - yb + 180.0) % 360.0 - 180.0) > 15.0:
                continue
            ha, hb = float(ca["size_whd"][1]), float(cb["size_whd"][1])
            da_d, db_d = float(ca["size_whd"][2]), float(cb["size_whd"][2])
            if abs(ha - hb) > max_height_diff_m or abs(da_d - db_d) > max_depth_diff_m:
                continue
            hxa, hza = _prop_half_extents_xz(ca)
            hxb, hzb = _prop_half_extents_xz(cb)
            if a_along_x:
                offset_diff = abs(float(ca["center_xyz"][2]) - float(cb["center_xyz"][2]))
                if offset_diff > max_wall_offset_diff_m:
                    continue
                x0_a, x1_a = float(ca["center_xyz"][0]) - hxa, float(ca["center_xyz"][0]) + hxa
                x0_b, x1_b = float(cb["center_xyz"][0]) - hxb, float(cb["center_xyz"][0]) + hxb
                gap = max(0.0, max(x0_a, x0_b) - min(x1_a, x1_b))
                if gap > max_gap_m:
                    continue
                if gap > 0.02:
                    gx0, gx1 = min(x1_a, x1_b), max(x0_a, x0_b)
                    cz_m = 0.5 * (float(ca["center_xyz"][2]) + float(cb["center_xyz"][2]))
                    hz_m = 0.5 * max(hza, hzb)
                    gap_box = shapely_box(gx0, cz_m - hz_m, gx1, cz_m + hz_m)
                    blocker = _gap_blocked_by_prop(gap_box, {ca["id"], cb["id"]}, max(ha, hb)) or _gap_blocked_by_door(gap_box)
                    if blocker is not None:
                        audit.append({"a": ca["id"], "b": cb["id"], "status": "rejected_gap_occupied", "blocker_id": blocker, "gap_m": round(gap, 3)})
                        continue
                snap_b = {"id": cb["id"], "center_xyz": list(cb["center_xyz"]), "size_whd": list(cb["size_whd"]), "yaw_deg": cb.get("yaw_deg", 0.0)}
                nx0, nx1 = min(x0_a, x0_b), max(x1_a, x1_b)
                nd = max(da_d, db_d)
                nh = round(0.5 * (ha + hb), 3)
                ca["center_xyz"] = [round(0.5 * (nx0 + nx1), 3), round(0.5 * nh, 3), round(0.5 * (float(ca["center_xyz"][2]) + float(cb["center_xyz"][2])), 3)]
                ca["size_whd"] = [round(nx1 - nx0, 3), nh, round(nd, 3)]
            else:
                offset_diff = abs(float(ca["center_xyz"][0]) - float(cb["center_xyz"][0]))
                if offset_diff > max_wall_offset_diff_m:
                    continue
                z0_a, z1_a = float(ca["center_xyz"][2]) - hza, float(ca["center_xyz"][2]) + hza
                z0_b, z1_b = float(cb["center_xyz"][2]) - hzb, float(cb["center_xyz"][2]) + hzb
                gap = max(0.0, max(z0_a, z0_b) - min(z1_a, z1_b))
                if gap > max_gap_m:
                    continue
                if gap > 0.02:
                    gz0, gz1 = min(z1_a, z1_b), max(z0_a, z0_b)
                    cx_m = 0.5 * (float(ca["center_xyz"][0]) + float(cb["center_xyz"][0]))
                    hx_m = 0.5 * max(hxa, hxb)
                    gap_box = shapely_box(cx_m - hx_m, gz0, cx_m + hx_m, gz1)
                    blocker = _gap_blocked_by_prop(gap_box, {ca["id"], cb["id"]}, max(ha, hb)) or _gap_blocked_by_door(gap_box)
                    if blocker is not None:
                        audit.append({"a": ca["id"], "b": cb["id"], "status": "rejected_gap_occupied", "blocker_id": blocker, "gap_m": round(gap, 3)})
                        continue
                snap_b = {"id": cb["id"], "center_xyz": list(cb["center_xyz"]), "size_whd": list(cb["size_whd"]), "yaw_deg": cb.get("yaw_deg", 0.0)}
                nz0, nz1 = min(z0_a, z0_b), max(z1_a, z1_b)
                nd = max(da_d, db_d)
                nh = round(0.5 * (ha + hb), 3)
                ca["center_xyz"] = [round(0.5 * (float(ca["center_xyz"][0]) + float(cb["center_xyz"][0])), 3), round(0.5 * nh, 3), round(0.5 * (nz0 + nz1), 3)]
                ca["size_whd"] = [round(nz1 - nz0, 3), nh, round(nd, 3)]

            # Reversible provenance & merge confidence
            conf_gap = max(0.0, 1.0 - gap / max(1e-4, max_gap_m * 1.4))
            conf_h = max(0.0, 1.0 - abs(ha - hb) / max(1e-4, max_height_diff_m * 1.4))
            conf_d = max(0.0, 1.0 - abs(da_d - db_d) / max(1e-4, max_depth_diff_m * 1.4))
            merge_conf = round(0.45 * conf_gap + 0.30 * conf_h + 0.25 * conf_d, 3)
            ca.setdefault("merged_counter_segments", []).append(snap_b)
            # Union supporting frames
            ea = ca.setdefault("reconstruction_evidence", {})
            eb = cb.get("reconstruction_evidence") or {}
            fa = set(ea.get("supporting_frames") or [])
            fb = set(eb.get("supporting_frames") or [])
            if fa or fb:
                ea["supporting_frames"] = sorted(fa | fb)
            merged_ids.add(cb["id"])
            audit.append({
                "keep_id": ca["id"],
                "merged_id": cb["id"],
                "status": "merged",
                "gap_m": round(gap, 3),
                "height_diff_m": round(abs(ha - hb), 3),
                "depth_diff_m": round(abs(da_d - db_d), 3),
                "wall_offset_diff_m": round(offset_diff, 3),
                "merge_confidence": merge_conf,
            })
    return [p for p in props if p["id"] not in merged_ids], audit


def _connect_collinear_counters(props: list[dict[str, Any]], max_gap_m: float = 0.72, max_height_diff_m: float = 0.12) -> list[dict[str, Any]]:
    """Unify adjacent collinear wall-hugging kitchen countertop segments separated by a small gap.

    Closes fragmented slab gaps (such as beneath a sink/window or detection dropout)
    while preserving genuine separate islands, opposing walls, or wide walkway gaps.
    """
    counters = [p for p in props if p["category"] == "counter" and float(p.get("elevation_m", 0.0)) == 0.0]
    merged_ids: set[str] = set()
    for i in range(len(counters)):
        ca = counters[i]
        if ca["id"] in merged_ids:
            continue
        ya = float(ca.get("yaw_deg", 0.0))
        a_along_x = abs(abs(ya) - 90.0) >= 15.0
        for j in range(i + 1, len(counters)):
            cb = counters[j]
            if cb["id"] in merged_ids:
                continue
            yb = float(cb.get("yaw_deg", 0.0))
            b_along_x = abs(abs(yb) - 90.0) >= 15.0
            if a_along_x != b_along_x:
                continue
            da = abs((ya - yb + 180.0) % 360.0 - 180.0)
            if da > 15.0:
                continue
            ha, hb = float(ca["size_whd"][1]), float(cb["size_whd"][1])
            if abs(ha - hb) > max_height_diff_m:
                continue
            hxa, hza = _prop_half_extents_xz(ca)
            hxb, hzb = _prop_half_extents_xz(cb)
            if a_along_x:
                # Same wall Z alignment, small gap along X
                z_diff = abs(float(ca["center_xyz"][2]) - float(cb["center_xyz"][2]))
                if z_diff > 0.22:
                    continue
                x0_a, x1_a = float(ca["center_xyz"][0]) - hxa, float(ca["center_xyz"][0]) + hxa
                x0_b, x1_b = float(cb["center_xyz"][0]) - hxb, float(cb["center_xyz"][0]) + hxb
                gap = max(0.0, max(x0_a, x0_b) - min(x1_a, x1_b))
                if gap > max_gap_m:
                    continue
                nx0, nx1 = min(x0_a, x0_b), max(x1_a, x1_b)
                nd = max(float(ca["size_whd"][2]), float(cb["size_whd"][2]))
                nh = round(0.5 * (ha + hb), 3)
                ca["center_xyz"] = [round(0.5 * (nx0 + nx1), 3), round(0.5 * nh, 3), round(0.5 * (float(ca["center_xyz"][2]) + float(cb["center_xyz"][2])), 3)]
                ca["size_whd"] = [round(nx1 - nx0, 3), nh, round(nd, 3)]
                merged_ids.add(cb["id"])
            else:
                # Same wall X alignment, small gap along Z
                x_diff = abs(float(ca["center_xyz"][0]) - float(cb["center_xyz"][0]))
                if x_diff > 0.22:
                    continue
                z0_a, z1_a = float(ca["center_xyz"][2]) - hza, float(ca["center_xyz"][2]) + hza
                z0_b, z1_b = float(cb["center_xyz"][2]) - hzb, float(cb["center_xyz"][2]) + hzb
                gap = max(0.0, max(z0_a, z0_b) - min(z1_a, z1_b))
                if gap > max_gap_m:
                    continue
                nz0, nz1 = min(z0_a, z0_b), max(z1_a, z1_b)
                nd = max(float(ca["size_whd"][2]), float(cb["size_whd"][2]))
                nh = round(0.5 * (ha + hb), 3)
                ca["center_xyz"] = [round(0.5 * (float(ca["center_xyz"][0]) + float(cb["center_xyz"][0])), 3), round(0.5 * nh, 3), round(0.5 * (nz0 + nz1), 3)]
                ca["size_whd"] = [round(nz1 - nz0, 3), nh, round(nd, 3)]
                merged_ids.add(cb["id"])
    return [p for p in props if p["id"] not in merged_ids]


def _seat_counter_appliances_and_cleanup(props: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop redundant under-counter shells, connect L-counters, and seat fixtures/screens flush on supports."""
    counters = [p for p in props if p["category"] == "counter"]
    cleaned: list[dict[str, Any]] = []
    for p in props:
        if p["category"] == "cabinet" and float(p.get("elevation_m", 0.0)) == 0.0 and float(p["size_whd"][1]) <= 1.00:
            hx, hz = _prop_half_extents_xz(p)
            p_min = np.array([p["center_xyz"][0] - hx, p["center_xyz"][2] - hz])
            p_max = np.array([p["center_xyz"][0] + hx, p["center_xyz"][2] + hz])
            cab_top = float(p["center_xyz"][1]) + 0.5 * float(p["size_whd"][1])
            covered = False
            for c in counters:
                chx, chz = _prop_half_extents_xz(c)
                c_min = np.array([c["center_xyz"][0] - chx, c["center_xyz"][2] - chz])
                c_max = np.array([c["center_xyz"][0] + chx, c["center_xyz"][2] + chz])
                _, cont = _xz_box_iou_and_contain(p_min, p_max, c_min, c_max)
                c_top = float(c["center_xyz"][1]) + 0.5 * float(c["size_whd"][1])
                if cont >= 0.55 and cab_top <= c_top + 0.20:
                    covered = True
                    break
            if covered:
                continue
        cleaned.append(p)

    _connect_l_counters(cleaned)
    counters = [p for p in cleaned if p["category"] == "counter"]

    # Seat countertop fixtures cleanly inside & onto the top of overlapping/adjacent counters
    for p in cleaned:
        if p["category"] not in {"sink", "stove", "microwave"} or not counters:
            continue
        px, _, pz = [float(v) for v in p["center_xyz"]]
        best_c = None
        best_dist = float("inf")
        for c in counters:
            chx, chz = _prop_half_extents_xz(c)
            dx = max(0.0, abs(px - float(c["center_xyz"][0])) - chx)
            dz = max(0.0, abs(pz - float(c["center_xyz"][2])) - chz)
            dist = math.hypot(dx, dz)
            if dist <= 0.35 and dist < best_dist:
                best_dist = dist
                best_c = c
        if best_c is not None:
            p["yaw_deg"] = best_c["yaw_deg"]
            chx, chz = _prop_half_extents_xz(best_c)
            phx, phz = _prop_half_extents_xz(p)
            # Ensure appliance never overhangs outside the supporting counter top
            c_x_min, c_x_max = float(best_c["center_xyz"][0]) - chx, float(best_c["center_xyz"][0]) + chx
            c_z_min, c_z_max = float(best_c["center_xyz"][2]) - chz, float(best_c["center_xyz"][2]) + chz
            if 2.0 * phx > (c_x_max - c_x_min - 0.03):
                shrink_x = max(0.24, c_x_max - c_x_min - 0.04)
                if abs(abs(float(p["yaw_deg"])) - 90.0) < 1e-3:
                    p["size_whd"][2] = round(shrink_x, 3)
                else:
                    p["size_whd"][0] = round(shrink_x, 3)
                phx = 0.5 * shrink_x
            if 2.0 * phz > (c_z_max - c_z_min - 0.03):
                shrink_z = max(0.24, c_z_max - c_z_min - 0.04)
                if abs(abs(float(p["yaw_deg"])) - 90.0) < 1e-3:
                    p["size_whd"][0] = round(shrink_z, 3)
                else:
                    p["size_whd"][2] = round(shrink_z, 3)
                phz = 0.5 * shrink_z

            edge_x = min(0.025, max(0.0, 0.5 * (c_x_max - c_x_min - 2.0 * phx)))
            edge_z = min(0.02, max(0.0, 0.5 * (c_z_max - c_z_min - 2.0 * phz)))
            if c_x_max - phx - edge_x >= c_x_min + phx + edge_x:
                px = min(max(px, c_x_min + phx + edge_x), c_x_max - phx - edge_x)
            else:
                px = float(best_c["center_xyz"][0])
            if c_z_max - phz - edge_z >= c_z_min + phz + edge_z:
                pz = min(max(pz, c_z_min + phz + edge_z), c_z_max - phz - edge_z)
            else:
                pz = float(best_c["center_xyz"][2])

            c_top = float(best_c["center_xyz"][1]) + 0.5 * float(best_c["size_whd"][1])
            cur_elev = float(p.get("elevation_m", 0.0))
            if p["category"] == "sink" and c_top > 1.20:
                continue
            # Never float stoves/microwaves far up onto a tall combined counter+shelf cabinet
            if c_top > 1.25 and abs(c_top - cur_elev) > 0.25:
                continue
            h = float(p["size_whd"][1])
            new_elev = round(max(0.15, c_top - (0.015 if p["category"] == "sink" else 0.002)), 3)
            p["elevation_m"] = new_elev
            p["center_xyz"] = [round(px, 3), round(new_elev + 0.5 * h, 3), round(pz, 3)]

    # Drop impossible high-elevated duplicate sinks (> 1.15m) when a valid counter-height sink exists
    sinks = [p for p in cleaned if p["category"] == "sink"]
    if len(sinks) >= 2:
        has_good_sink = any(float(s.get("elevation_m", 0.0)) <= 1.10 for s in sinks)
        if has_good_sink:
            cleaned = [
                p for p in cleaned
                if not (p["category"] == "sink" and float(p.get("elevation_m", 0.0)) > 1.15)
            ]

    # Seat elevated TVs/monitors/laptops resting on beds, desks, or tables cleanly ON TOP (never clipping inside)
    surfaces = [p for p in cleaned if p["category"] in {"bed", "desk", "table", "counter"}]
    for p in cleaned:
        if p["category"] not in {"tv", "monitor"} or float(p.get("elevation_m", 0.0)) <= 0.15:
            continue
        px, _, pz = [float(v) for v in p["center_xyz"]]
        for s in surfaces:
            shx, shz = _prop_half_extents_xz(s)
            dx = max(0.0, abs(px - float(s["center_xyz"][0])) - shx)
            dz = max(0.0, abs(pz - float(s["center_xyz"][2])) - shz)
            if math.hypot(dx, dz) <= 0.12:
                s_top = float(s["center_xyz"][1]) + 0.5 * float(s["size_whd"][1])
                if float(p.get("elevation_m", 0.0)) < s_top - 0.005:
                    new_elev = round(s_top, 3)
                    p["elevation_m"] = new_elev
                    p["center_xyz"][1] = round(new_elev + 0.5 * float(p["size_whd"][1]), 3)
                break
    return cleaned


def _finalize_prop_orientations_and_bounds(
    props: list[dict[str, Any]],
    floor_cfg: dict[str, Any],
    walls_cfg: list[dict[str, Any]],
    *,
    preserve_adjacent_room: bool = False,
    camera_centers_m: np.ndarray | list[Any] | None = None,
    clamp_trace_out: list[dict[str, Any]] | None = None,
    wall_attach_v263: bool = False,
    wall_attach_audit_out: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Apply wall attachment + orientation and clamp prop footprints cleanly inside perimeter polygon."""
    import shapely.geometry as sg
    from shapely.ops import nearest_points

    poly = sg.Polygon(floor_cfg["polygon_xz"])
    if not poly.is_valid:
        poly = poly.buffer(0)
    margin = 0.08
    xs = [pt[0] for pt in floor_cfg["polygon_xz"]]
    zs = [pt[1] for pt in floor_cfg["polygon_xz"]]
    x_west, x_east, z_south, z_north = min(xs), max(xs), min(zs), max(zs)

    final_props: list[dict[str, Any]] = []
    for prop in props:
        best_cam_xz = prop.pop("_best_cam_xz")
        dx = prop.pop("_dx")
        dz = prop.pop("_dz")
        cx, cy, cz = prop["center_xyz"]
        raw_cx, raw_cy, raw_cz = float(cx), float(cy), float(cz)
        cat = prop["category"]
        elev = float(prop.get("elevation_m", 0.0))
        h_m = float(prop["size_whd"][1])
        max_wdist = 0.95 if cat in {"counter", "cabinet", "wardrobe", "bookshelf", "refrigerator", "desk"} else 0.65

        w_m, d_m, yaw_deg = _orient_prop_to_room_or_camera(
            np.array([cx, cz]), dx, dz, best_cam_xz, walls_cfg, max_wall_dist=max_wdist
        )
        w_m, h_m, d_m = _apply_prop_min_dimensions(cat, w_m, h_m, d_m, elev)
        if elev == 0.0:
            cy = round(0.5 * h_m, 3)
        else:
            cy = round(elev + 0.5 * h_m, 3)

        # Engine V2.6.1: evaluate room ownership *before* wall clamping so clearly exterior
        # fixtures (e.g. attached bathroom vanity) are preserved at real coordinates rather
        # than silently dragged across a room wall!
        ownership_info = None
        if preserve_adjacent_room:
            from src.room_ownership import OWNERSHIP_ADJACENT, classify_prop_room_ownership
            probe_prop = {
                **prop,
                "pre_clamp_center_xyz": [raw_cx, cy, raw_cz],
                "size_whd": [round(w_m, 3), round(h_m, 3), round(d_m, 3)],
                "yaw_deg": round(yaw_deg, 1),
            }
            ownership_info = classify_prop_room_ownership(
                probe_prop,
                floor_cfg["polygon_xz"],
                walls_cfg,
                camera_centers_m=camera_centers_m.tolist() if isinstance(camera_centers_m, np.ndarray) else camera_centers_m,
            )
            prop["pre_clamp_center_xyz"] = [round(raw_cx, 3), round(cy, 3), round(raw_cz, 3)]
            prop["room_ownership"] = ownership_info["state"]
            prop["room_ownership_evidence"] = ownership_info

            if ownership_info["state"] == OWNERSHIP_ADJACENT:
                prop["center_xyz"] = [round(raw_cx, 3), cy, round(raw_cz, 3)]
                prop["size_whd"] = [round(w_m, 3), round(h_m, 3), round(d_m, 3)]
                prop["yaw_deg"] = round(yaw_deg, 1)
                if prop.get("elevation_m", 0.0) == 0.0:
                    prop.pop("elevation_m", None)
                if clamp_trace_out is not None:
                    clamp_trace_out.append({
                        "prop_id": prop["id"],
                        "category": cat,
                        "ownership_state": OWNERSHIP_ADJACENT,
                        "pre_clamp_xz": [round(raw_cx, 3), round(raw_cz, 3)],
                        "post_clamp_xz": [round(raw_cx, 3), round(raw_cz, 3)],
                        "clamp_shift_m": 0.0,
                        "signed_distance_m": ownership_info["signed_distance_m"],
                        "preserved_outside": True,
                        "reason": ownership_info["reason"],
                    })
                final_props.append(prop)
                continue

        if wall_attach_v263:
            cx, cz, w_m, d_m, attached, wa_row = _attach_wall_prop_flush_v263(prop["id"], cat, cx, cz, w_m, d_m, yaw_deg, walls_cfg)
            if wall_attach_audit_out is not None:
                wall_attach_audit_out.append(wa_row)
        else:
            cx, cz, w_m, d_m, attached = _attach_wall_prop_flush(cat, cx, cz, w_m, d_m, yaw_deg, walls_cfg)
        if abs(abs(yaw_deg) - 90.0) < 1e-3:
            dx, dz = d_m, w_m
        else:
            dx, dz = w_m, d_m

        prop_margin = 0.072 if attached else margin
        half_x = 0.5 * dx
        half_z = 0.5 * dz
        if x_east - x_west > 2.0 * (half_x + prop_margin):
            cx = min(max(cx, x_west + prop_margin + half_x), x_east - prop_margin - half_x)
        if z_north - z_south > 2.0 * (half_z + prop_margin):
            cz = min(max(cz, z_south + prop_margin + half_z), z_north - prop_margin - half_z)

        # For non-rectangular polygons (e.g., L-shape), nudge prop center inside the polygon clearance zone
        inner = poly.buffer(-prop_margin - 0.5 * min(dx, dz))
        if inner.is_empty:
            inner = poly.buffer(-prop_margin)
        if not inner.is_empty:
            pt = sg.Point(cx, cz)
            if not inner.contains(pt):
                snapped = nearest_points(inner, pt)[0]
                cx, cz = float(snapped.x), float(snapped.y)

        if clamp_trace_out is not None:
            shift_m = math.hypot(cx - raw_cx, cz - raw_cz)
            clamp_trace_out.append({
                "prop_id": prop["id"],
                "category": cat,
                "ownership_state": (ownership_info or {}).get("state", "current_room"),
                "pre_clamp_xz": [round(raw_cx, 3), round(raw_cz, 3)],
                "post_clamp_xz": [round(cx, 3), round(cz, 3)],
                "clamp_shift_m": round(shift_m, 4),
                "signed_distance_m": (ownership_info or {}).get("signed_distance_m"),
                "preserved_outside": False,
                "reason": (ownership_info or {}).get("reason", "clamped_inside_room"),
            })

        prop["center_xyz"] = [round(cx, 3), cy, round(cz, 3)]
        prop["size_whd"] = [round(w_m, 3), round(h_m, 3), round(d_m, 3)]
        prop["yaw_deg"] = round(yaw_deg, 1)
        if prop.get("elevation_m", 0.0) == 0.0:
            prop.pop("elevation_m", None)

        # Keep cupboards/cabinets/wardrobes from blocking doors or covering windows
        if cat in {"cabinet", "wardrobe", "bookshelf"}:
            skip_prop = False
            prop_bot = float(prop.get("elevation_m", 0.0))
            prop_top = prop_bot + float(h_m)
            for wall in walls_cfg:
                if not wall.get("openings"):
                    continue
                wx0, wz0 = [float(v) for v in wall["start_xz"]]
                wx1, wz1 = [float(v) for v in wall["end_xz"]]
                wlen = math.hypot(wx1 - wx0, wz1 - wz0)
                if wlen < 0.25:
                    continue
                ux, uz = (wx1 - wx0) / wlen, (wz1 - wz0) / wlen
                nx, nz = -uz, ux
                perp = abs((cx - wx0) * nx + (cz - wz0) * nz)
                along = (cx - wx0) * ux + (cz - wz0) * uz
                p_half = 0.5 * (dx if abs(ux) >= abs(uz) else dz)
                for op in wall["openings"]:
                    otype = op.get("type")
                    o_s0 = float(op["offset_m"])
                    o_s1 = o_s0 + float(op["width_m"])
                    o_y0 = float(op.get("sill_m", 0.0))
                    o_y1 = o_y0 + float(op.get("height_m", 2.0))
                    max_perp = 0.90 if otype == "door" else 0.55
                    if perp > max_perp:
                        continue
                    # For windows, only check elevated wall-mounted storage overlapping window sill..head
                    if otype == "window" and prop_bot < 0.25:
                        continue
                    if prop_top <= o_y0 + 0.04 or prop_bot >= o_y1 - 0.04:
                        continue
                    p_s0 = along - p_half
                    p_s1 = along + p_half
                    ov = min(p_s1, o_s1 + 0.04) - max(p_s0, o_s0 - 0.04)
                    if ov <= 0.06:
                        continue
                    # Shift to nearest clear side along the wall if room permits
                    left_s = o_s0 - 0.08 - p_half
                    right_s = o_s1 + 0.08 + p_half
                    cands: list[float] = []
                    if left_s - p_half >= 0.08:
                        cands.append(left_s)
                    if right_s + p_half <= wlen - 0.08:
                        cands.append(right_s)
                    if cands:
                        best_s = min(cands, key=lambda s_val: abs(s_val - along))
                        delta_s = best_s - along
                        cx = min(max(cx + delta_s * ux, x_west + prop_margin + half_x), x_east - prop_margin - half_x)
                        cz = min(max(cz + delta_s * uz, z_south + prop_margin + half_z), z_north - prop_margin - half_z)
                        along = (cx - wx0) * ux + (cz - wz0) * uz
                        prop["center_xyz"] = [round(cx, 3), cy, round(cz, 3)]
                    else:
                        skip_prop = True
                        break
                if skip_prop:
                    break
            if skip_prop:
                continue

        final_props.append(prop)
    return _seat_counter_appliances_and_cleanup(final_props)


def _load_color_tree(pointcloud_ply: str | Path | None) -> tuple[cKDTree | None, np.ndarray | None]:
    if not pointcloud_ply or not Path(pointcloud_ply).is_file():
        return None, None
    import trimesh

    cloud = trimesh.load(str(pointcloud_ply))
    verts = getattr(cloud, "vertices", None)
    colors = getattr(cloud, "colors", None)
    if verts is None or colors is None or len(verts) == 0 or len(colors) != len(verts):
        return None, None
    return cKDTree(np.asarray(verts, dtype=np.float32)), np.asarray(colors, dtype=np.uint8)


def _prop_half_extents_xz(prop: dict[str, Any]) -> tuple[float, float]:
    w, _, d = [float(v) for v in prop["size_whd"]]
    yaw = abs(float(prop.get("yaw_deg", 0.0))) % 180.0
    if abs(yaw - 90.0) < 45.0:
        return 0.5 * d, 0.5 * w
    return 0.5 * w, 0.5 * d


def apply_target_room_dimensions(
    manifest: dict[str, Any],
    target_width_m: float | None = None,
    target_length_m: float | None = None,
    square_fit: bool = False,
) -> dict[str, Any]:
    """Adjust room perimeter width/length while preserving furniture sizes and anchored wall openings."""
    poly = manifest["floor"]["polygon_xz"]
    xs = [float(p[0]) for p in poly]
    zs = [float(p[1]) for p in poly]
    x_west, x_east = min(xs), max(xs)
    z_south, z_north = min(zs), max(zs)
    cur_w = max(0.5, x_east - x_west)
    cur_l = max(0.5, z_north - z_south)

    props = manifest.get("props", [])
    anchor_south = True
    if props:
        mean_z = float(np.mean([float(p["center_xyz"][2]) for p in props]))
        anchor_south = (mean_z - z_south) <= (z_north - mean_z)

    if square_fit:
        if target_length_m is None:
            if props:
                if anchor_south:
                    max_p_z = max(float(p["center_xyz"][2]) + _prop_half_extents_xz(p)[1] for p in props)
                    fur_span = (max_p_z - z_south) + 0.35
                else:
                    min_p_z = min(float(p["center_xyz"][2]) - _prop_half_extents_xz(p)[1] for p in props)
                    fur_span = (z_north - min_p_z) + 0.35
            else:
                fur_span = cur_w
            target_length_m = round(max(cur_w * 1.05, min(cur_l, fur_span)), 3)
        if target_width_m is None and cur_w < target_length_m * 0.90:
            target_width_m = round(min(target_length_m, cur_w * 1.15), 3)

    if target_width_m is not None and (not math.isfinite(float(target_width_m)) or float(target_width_m) <= 0.5):
        raise ValueError(f"target_width_m must be finite and > 0.5 m, got {target_width_m}")
    if target_length_m is not None and (not math.isfinite(float(target_length_m)) or float(target_length_m) <= 0.5):
        raise ValueError(f"target_length_m must be finite and > 0.5 m, got {target_length_m}")
    new_w = float(target_width_m) if target_width_m is not None else cur_w
    new_l = float(target_length_m) if target_length_m is not None else cur_l
    if abs(new_w - cur_w) < 1e-3 and abs(new_l - cur_l) < 1e-3:
        return manifest

    meta = manifest.setdefault("reconstruction_meta", {})
    meta.setdefault("texture_projection_geometry", {key: deepcopy(manifest[key]) for key in ("floor", "walls", "props")})
    meta.setdefault("shape_adjustments", []).append({
        "method": "perimeter_resize_preserve_prop_sizes",
        "source_polygon_xz": deepcopy(poly), "target_width_m": new_w,
        "target_length_m": new_l, "anchor_south": anchor_south,
        "requires_texture_review": True,
    })

    # 1. Adjust X around room center
    cx_room = 0.5 * (x_west + x_east)
    sx = new_w / cur_w
    new_x_west = round(cx_room - 0.5 * new_w, 3)
    new_x_east = round(cx_room + 0.5 * new_w, 3)

    # 2. Adjust Z from the furniture-anchored wall
    if anchor_south:
        new_z_south = round(z_south, 3)
        new_z_north = round(z_south + new_l, 3)
    else:
        new_z_north = round(z_north, 3)
        new_z_south = round(z_north - new_l, 3)

    # Update floor polygon (works for 4-vertex rectangles and N-vertex polygons alike)
    manifest["floor"]["polygon_xz"] = [
        [
            round(cx_room + (float(vx) - cx_room) * sx, 3),
            round(
                (new_z_south + (float(vz) - z_south) * (new_l / cur_l))
                if anchor_south
                else (new_z_north - (z_north - float(vz)) * (new_l / cur_l)),
                3,
            ),
        ]
        for vx, vz in poly
    ]

    # Update props cleanly without shrinking bed/furniture below real dimensions
    margin = 0.08
    for p in props:
        px, py, pz = [float(v) for v in p["center_xyz"]]
        hx, hz = _prop_half_extents_xz(p)
        px_new = cx_room + (px - cx_room) * sx
        if sx > 1.0:
            # Gently allow width expansion only for X-aligned extent when room was widened
            yaw = abs(float(p.get("yaw_deg", 0.0))) % 180.0
            if abs(yaw - 90.0) < 45.0:
                p["size_whd"][2] = round(float(p["size_whd"][2]) * min(sx, 1.15), 3)
            else:
                p["size_whd"][0] = round(float(p["size_whd"][0]) * min(sx, 1.15), 3)
            hx, hz = _prop_half_extents_xz(p)

        if new_w > 2.0 * (hx + margin):
            px_new = min(max(px_new, new_x_west + margin + hx), new_x_east - margin - hx)
        else:
            px_new = 0.5 * (new_x_west + new_x_east)

        if anchor_south:
            # Keep Z fixed when already inside [new_z_south, new_z_north]; map excess proportionally if clipped
            if pz + hz > new_z_north - margin and cur_l > 0.5:
                rel = (pz - z_south) / cur_l
                pz_new = new_z_south + rel * new_l
            else:
                pz_new = pz
        else:
            if pz - hz < new_z_south + margin and cur_l > 0.5:
                rel = (z_north - pz) / cur_l
                pz_new = new_z_north - rel * new_l
            else:
                pz_new = pz

        if new_l > 2.0 * (hz + margin):
            pz_new = min(max(pz_new, new_z_south + margin + hz), new_z_north - margin - hz)
        else:
            pz_new = 0.5 * (new_z_south + new_z_north)

        p["center_xyz"] = [round(px_new, 3), round(py, 3), round(pz_new, 3)]

    # Update walls & preserve openings anchored cleanly
    walls = manifest.get("walls", [])
    walls_by_id = {w["id"]: w for w in walls}
    is_canonical_box = len(walls) == 4 and {"Wall_North", "Wall_East", "Wall_South", "Wall_West"}.issubset(walls_by_id)
    if not is_canonical_box:
        sz = new_l / cur_l
        for wall in walls:
            sx0, sz0 = [float(v) for v in wall["start_xz"]]
            sx1, sz1 = [float(v) for v in wall["end_xz"]]
            old_len = max(1e-4, math.hypot(sx1 - sx0, sz1 - sz0))
            nx0 = cx_room + (sx0 - cx_room) * sx
            nx1 = cx_room + (sx1 - cx_room) * sx
            nz0 = (new_z_south + (sz0 - z_south) * sz) if anchor_south else (new_z_north - (z_north - sz0) * sz)
            nz1 = (new_z_south + (sz1 - z_south) * sz) if anchor_south else (new_z_north - (z_north - sz1) * sz)
            wall["start_xz"] = [round(nx0, 3), round(nz0, 3)]
            wall["end_xz"] = [round(nx1, 3), round(nz1, 3)]
            new_len = max(0.3, math.hypot(nx1 - nx0, nz1 - nz0))
            ratio = new_len / old_len
            for op in wall.get("openings", []):
                op["offset_m"] = round(max(0.08, min(new_len - 0.35, float(op["offset_m"]) * ratio)), 3)
                op["width_m"] = round(min(new_len - op["offset_m"] - 0.08, max(0.35, float(op["width_m"]) * ratio)), 3)
        meta = manifest.setdefault("reconstruction_meta", {})
        meta["target_room_width_m"] = round(new_w, 3)
        meta["target_room_length_m"] = round(new_l, 3)
        return manifest

    trimmed = []

    if "Wall_North" in walls_by_id:
        wn = walls_by_id["Wall_North"]
        wn["start_xz"] = [new_x_west, new_z_north]
        wn["end_xz"] = [new_x_east, new_z_north]
        for op in wn.get("openings", []):
            op["offset_m"] = round(max(0.10, min(new_w - 0.50, float(op["offset_m"]) * sx)), 3)
            op["width_m"] = round(min(new_w - op["offset_m"] - 0.10, max(0.35, float(op["width_m"]) * min(sx, 1.15))), 3)

    if "Wall_South" in walls_by_id:
        ws = walls_by_id["Wall_South"]
        ws["start_xz"] = [new_x_east, new_z_south]
        ws["end_xz"] = [new_x_west, new_z_south]
        for op in ws.get("openings", []):
            op["offset_m"] = round(max(0.10, min(new_w - 0.50, float(op["offset_m"]) * sx)), 3)
            op["width_m"] = round(min(new_w - op["offset_m"] - 0.10, max(0.35, float(op["width_m"]) * min(sx, 1.15))), 3)

    for wid, runs_north_to_south in (("Wall_East", True), ("Wall_West", False)):
        if wid not in walls_by_id:
            continue
        wall = walls_by_id[wid]
        x_pos = new_x_east if wid == "Wall_East" else new_x_west
        wall["start_xz"] = [x_pos, new_z_north if runs_north_to_south else new_z_south]
        wall["end_xz"] = [x_pos, new_z_south if runs_north_to_south else new_z_north]

        kept_ops: list[dict[str, Any]] = []
        for op in wall.get("openings", []):
            off = float(op["offset_m"])
            ow = float(op["width_m"])
            if runs_north_to_south:
                # start = z_north, end = z_south (anchored directly to z_north when anchor_south is False)
                oz_hi = z_north - off
                oz_lo = oz_hi - ow
            else:
                # start = z_south, end = z_north
                oz_lo = z_south + off
                oz_hi = oz_lo + ow

            if oz_lo >= new_z_south + 0.08 and oz_hi <= new_z_north - 0.08:
                new_off = (new_z_north - oz_hi) if runs_north_to_south else (oz_lo - new_z_south)
                op_copy = dict(op)
                op_copy["offset_m"] = round(max(0.10, min(new_l - ow - 0.10, new_off)), 3)
                kept_ops.append(op_copy)
            else:
                trimmed.append({"wall_id": wid, "opening_id": op["id"], "type": op["type"],
                                "reason": "outside_resized_wall", "requires_review": True})
        wall["openings"] = kept_ops

    # Trimming a wall supplies no evidence for a new cutout on a perpendicular wall.
    if trimmed:
        manifest.setdefault("reconstruction_meta", {}).setdefault("trimmed_openings", []).extend(trimmed)

    # Preserve persistent opening IDs while cleaning overlaps.
    for wall in manifest.get("walls", []):
        wall["openings"] = _merge_1d_openings(wall.get("openings", []))

    meta = manifest.setdefault("reconstruction_meta", {})
    meta["target_room_width_m"] = round(new_w, 3)
    meta["target_room_length_m"] = round(new_l, 3)
    return manifest


def reconstruct_scene(
    vggt_npz: str | Path,
    masks_npz: str | Path,
    detections_json: str | Path,
    *,
    room_id: str = "reconstructed_room_01",
    pointcloud_ply: str | Path | None = None,
    preprocess_mode: str = "auto",
    room_shape: str = "auto",
    manhattan_snap: bool = True,
    manual_scale: float | None = None,
    target_door_height_m: float = 2.05,
    target_ceiling_height_m: float = 2.65,
    target_width_m: float | None = None,
    target_length_m: float | None = None,
    square_fit: bool = False,
    min_score: float = 0.25,
    opening_trace: OpeningTrace | None = None,
    calibration_excluded_ids: list[str] | None = None,
    prop_bounds_policy: str = "pooled",
    boundary_policy: str = "legacy",
    entrance_policy: str = "legacy",
    scale_policy: str = "legacy",
    ceiling_policy: str = "legacy",
    relation_policy: str = "legacy",
    repair_camera_poses: bool = False,
) -> dict[str, Any]:
    """Reconstruct a Walk2World scene_manifest dict from VGGT + Grounding DINO + SAM 2 outputs."""
    vggt_data = np.load(str(vggt_npz), allow_pickle=False)
    masks_data = np.load(str(masks_npz), allow_pickle=False)
    with Path(detections_json).open("r", encoding="utf-8") as f:
        detections = json.load(f)

    world_points = vggt_data["world_points"].astype(np.float32)
    world_conf = vggt_data["world_conf"].astype(np.float32)
    extrinsic = vggt_data["extrinsic"].astype(np.float64) if "extrinsic" in vggt_data else None
    intrinsic = vggt_data["intrinsic"].astype(np.float64) if "intrinsic" in vggt_data else None
    explicit_mode = str(vggt_data["preprocess_mode"].item()) if "preprocess_mode" in vggt_data else None

    _, h_vggt, w_vggt, _ = world_points.shape
    sample_mask_key = next(iter(masks_data.files), None)
    if sample_mask_key is None:
        raise ValueError("masks.npz contains no masks.")
    sample_mask_hw = masks_data[sample_mask_key].shape[-2:]
    resolved_mode = infer_vggt_preprocess_mode(world_conf, sample_mask_hw, explicit_mode or preprocess_mode)

    conf_min = 0.99 if float(world_conf.max()) >= 1.0 else 0.0
    valid_grid = np.isfinite(world_points).all(axis=-1) & (world_conf >= conf_min)
    all_valid_points = world_points[valid_grid]
    if len(all_valid_points) == 0:
        raise ValueError("No valid finite 3D points found in vggt_out.npz.")

    # Step 1 & 2: Filter 2D detections & lift masks to raw VGGT 3D points
    lifted: list[LiftedDetection] = []
    window_coverings_raw: list[LiftedDetection] = []
    floor_clusters_raw: list[np.ndarray] = []

    trace = opening_trace
    if trace:
        trace.meta.update(preprocess_mode=resolved_mode, min_score=min_score,
                          vggt_confidence_min=conf_min, vggt_frames=len(world_points),
                          detection_frames=list(detections), mask_frames=masks_data.files)
    for frame_order, (frame_name, items) in enumerate(detections.items()):
        stem = Path(frame_name).stem
        if trace:
            trace.register(frame_name, items, normalize_label)
        if stem not in masks_data:
            continue
        frame_masks = masks_data[stem]
        if len(frame_masks) == 0:
            continue
        s_idx = _parse_frame_index(frame_name, frame_order)
        if s_idx >= len(world_points):
            if trace:
                for i in range(len(items)):
                    trace.update(frame_name, i, stage="projection", reason="missing_vggt_frame")
            continue
        h_img, w_img = frame_masks.shape[-2:]
        def rejected(index, reason):
            if trace:
                trace.update(frame_name, index, stage="2d_filter", reason=reason)

        filtered_items = filter_frame_detections(items, (h_img, w_img), min_score=min_score, reject=rejected)

        if trace:
            for det_idx, it in enumerate(items):
                c_lbl = normalize_label(it.get("label", ""))
                c_score = float(it.get("score", 0.0))
                if c_lbl in {"curtain", "blinds"} and c_score >= 0.35 and det_idx < len(frame_masks):
                    c_mask = map_mask_to_vggt(np.asarray(frame_masks[det_idx], dtype=bool), (h_vggt, w_vggt), mode=resolved_mode)
                    c_px = c_mask & valid_grid[s_idx]
                    if int(c_px.sum()) >= 200:
                        window_coverings_raw.append(LiftedDetection(
                            frame_name=frame_name, frame_idx=s_idx, det_idx=det_idx,
                            raw_label=str(it.get("label", "")), label=c_lbl, score=c_score,
                            box_xyxy=tuple(float(v) for v in it["box_xyxy"]),
                            image_hw=(h_img, w_img), points_raw=world_points[s_idx][c_px],
                        ))

        for det_idx, canon_label, it in filtered_items:
            if det_idx >= len(frame_masks):
                if trace:
                    trace.update(frame_name, det_idx, reason="missing_mask_index")
                continue
            raw_mask = np.asarray(frame_masks[det_idx], dtype=bool)
            if trace:
                trace.update(frame_name, det_idx, frame_index=s_idx, mask_pixels=int(raw_mask.sum()))
            # Strip silhouette edge bleed on prop, wall, and opening masks before lifting to 3D
            if h_img >= 200 and int(raw_mask.sum()) >= 500:
                if canon_label in PROP_LABELS:
                    iters = 2 if int(raw_mask.sum()) >= 2500 else 1
                elif canon_label in {"wall", "door", "window"}:
                    iters = 1
                else:
                    iters = 0
                if iters > 0:
                    eroded = cv2.erode(
                        raw_mask.astype(np.uint8),
                        np.ones((3, 3), dtype=np.uint8),
                        iterations=iters,
                    ) > 0
                    if int(eroded.sum()) >= 200:
                        raw_mask = eroded

            vggt_mask = map_mask_to_vggt(raw_mask, (h_vggt, w_vggt), mode=resolved_mode)
            px_mask = vggt_mask & valid_grid[s_idx]
            if trace:
                trace.update(frame_name, det_idx, eroded_pixels=int(raw_mask.sum()),
                             projected_pixels=int(vggt_mask.sum()), finite_confident_points=int(px_mask.sum()))
            if int(px_mask.sum()) >= 240 and (canon_label in PROP_LABELS or canon_label in {"wall", "door", "window"}):
                local_conf = world_conf[s_idx][px_mask]
                if float(local_conf.max()) > float(local_conf.min()) + 0.05:
                    q_trim = 25 if canon_label in PROP_LABELS else 15
                    thr = float(np.percentile(local_conf, q_trim))
                    conf_mask = px_mask & (world_conf[s_idx] >= thr)
                    if int(conf_mask.sum()) >= 160:
                        px_mask = conf_mask
            if trace:
                trace.update(frame_name, det_idx, valid_points=int(px_mask.sum()), stage="projection",
                             reason="no_valid_points" if vggt_mask.any() else "empty_projected_mask")
            if int(px_mask.sum()) == 0:
                continue
            pts_raw = world_points[s_idx][px_mask]
            det_obj = LiftedDetection(
                frame_name=frame_name,
                frame_idx=s_idx,
                det_idx=det_idx,
                raw_label=str(it.get("label", "")),
                label=canon_label,
                score=float(it.get("score", 0.0)),
                box_xyxy=tuple(float(v) for v in it["box_xyxy"]),
                image_hw=(h_img, w_img),
                points_raw=pts_raw,
            )
            lifted.append(det_obj)
            if canon_label == "floor":
                floor_clusters_raw.append(pts_raw)

    # Optional camera pose self-consistency repair (V2.3): fixes divergent VGGT pose_head frames
    camera_pose_repair: list[dict[str, Any]] = []
    if repair_camera_poses and extrinsic is not None and intrinsic is not None and len(extrinsic) > 0 and len(intrinsic) > 0:
        from src.reprojection import audit_and_repair_camera_poses
        extrinsic, camera_pose_repair = audit_and_repair_camera_poses(world_points, extrinsic, intrinsic)

    # Step 3: RANSAC floor plane fitting & leveling to Y=0
    floor_normal_up, floor_inliers, _ = fit_floor_plane_ransac(floor_clusters_raw, all_valid_points, extrinsic=extrinsic)
    R_level, floor_y_raw, floor_tilt_deg = compute_leveling_transform(floor_normal_up, floor_inliers)

    for det in lifted:
        pts_a = det.points_raw.astype(np.float64) @ R_level.T
        pts_a[:, 1] -= floor_y_raw
        det.points_aligned = pts_a

    # Optional Manhattan 90-degree yaw alignment
    all_aligned = all_valid_points.astype(np.float64) @ R_level.T
    all_aligned[:, 1] -= floor_y_raw
    y_span_raw = float(np.percentile(all_aligned[:, 1], 97) - np.percentile(all_aligned[:, 1], 3))
    xz_span_raw = float(max(
        np.percentile(all_aligned[:, 0], 97) - np.percentile(all_aligned[:, 0], 3),
        np.percentile(all_aligned[:, 2], 97) - np.percentile(all_aligned[:, 2], 3),
    ))
    yaw_rad = estimate_manhattan_yaw(lifted, y_span_raw, xz_span_raw) if manhattan_snap else 0.0
    R_yaw = _rotate_y_matrix(-yaw_rad)
    R_total = R_yaw @ R_level

    for det in lifted:
        pts_m = det.points_raw.astype(np.float64) @ R_total.T
        pts_m[:, 1] -= floor_y_raw
        det.points_aligned = pts_m

    if extrinsic is not None and len(extrinsic) > 0:
        cam_raw = np.array([-e[:3, :3].T @ e[:3, 3] for e in extrinsic], dtype=np.float64)
        cam_aligned = cam_raw @ R_total.T
        cam_aligned[:, 1] -= floor_y_raw
    else:
        cam_aligned = np.array([[0.0, max(0.35, 0.55 * y_span_raw), 0.0]], dtype=np.float64)

    # Step 4: Metric scale auto-calibration
    calibration_diagnostics = {}
    scale, ceiling_height_m, cal_source = calibrate_metric_scale(
        lifted,
        world_points,
        intrinsic,
        cam_aligned,
        R_total,
        floor_y_raw,
        resolved_mode,
        target_door_height_m=target_door_height_m,
        target_ceiling_height_m=target_ceiling_height_m,
        manual_scale=manual_scale,
        diagnostics=calibration_diagnostics,
        excluded_door_ids=set(calibration_excluded_ids or []),
        scale_policy=scale_policy,
        ceiling_policy=ceiling_policy,
    )

    for det in lifted:
        det.points_aligned = det.points_aligned * scale
    cam_centers_m = cam_aligned * scale

    for det in window_coverings_raw:
        pts_m = det.points_raw.astype(np.float64) @ R_total.T
        pts_m[:, 1] -= floor_y_raw
        det.points_aligned = pts_m * scale

    color_tree, tree_colors = _load_color_tree(pointcloud_ply)

    # Step 5: Extract props, walls, floor polygon, and openings
    props_m = _extract_props(
        lifted,
        cam_centers_m,
        color_tree,
        tree_colors,
        ceiling_height_m=ceiling_height_m,
        total_keyframes=len(detections),
        bounds_policy="pooled",
    )
    effective_shape = "box" if square_fit and room_shape == "auto" else room_shape
    floor_cfg, walls_cfg = _extract_walls_floor_and_openings(
        lifted,
        cam_centers_m,
        props_m,
        ceiling_height_m,
        color_tree,
        tree_colors,
        room_shape=effective_shape,
        total_keyframes=len(detections),
        trace=trace,
        boundary_policy=boundary_policy,
        entrance_policy=entrance_policy,
    )
    # Furniture extent experiments must not change structural wall evidence.
    if prop_bounds_policy != "pooled":
        props_m = _extract_props(
            lifted, cam_centers_m, color_tree, tree_colors,
            ceiling_height_m=ceiling_height_m, total_keyframes=len(detections),
            bounds_policy=prop_bounds_policy,
        )
    suppressed_door_duplicates: list[dict[str, Any]] = []
    if entrance_policy == "evidence_aware":
        from src.opening_evidence import is_flat_door_duplicate_storage
        kept_props: list[dict[str, Any]] = []
        for p in props_m:
            if p.get("category") in {"cabinet", "wardrobe", "bookshelf", "refrigerator", "appliance"} and is_flat_door_duplicate_storage(p):
                suppressed_door_duplicates.append({
                    "id": p["id"],
                    "category": p["category"],
                    "confidence": p.get("confidence"),
                    "observed_extent_m": (p.get("reconstruction_evidence") or {}).get("observed_extent_m"),
                    "reason": "unanimous_flat_door_duplicate",
                })
                continue
            kept_props.append(p)
        props_m = kept_props
    clamp_trace_rows: list[dict[str, Any]] = []
    wall_attach_audit_rows: list[dict[str, Any]] = []
    _v282_policies = ("v2_8_2_audit", "v2_8_2_clean")
    _v281_policies = ("v2_8_1_conc", "v2_8_1_curt", "v2_8_1_mon", "v2_8_1_clean", *_v282_policies)
    _v28_policies = ("v2_8_0", "v2_8_1", "v2_8_2", "v2_8_3", "v2_8_4", "v2_8_clean", *_v281_policies)
    _v261_plus = ("v2_6_1_clean", "v2_6_2_clean", "v2_6_3_clean", "v2_6_4_clean", "v2_6_5_clean", *_v28_policies)
    _v262_plus = ("v2_6_2_clean", "v2_6_3_clean", "v2_6_4_clean", "v2_6_5_clean", *_v28_policies)
    _v263_plus = ("v2_6_3_clean", "v2_6_4_clean", "v2_6_5_clean", *_v28_policies)
    _v264_plus = ("v2_6_4_clean", "v2_6_5_clean", *_v28_policies)
    _v265_plus = ("v2_6_5_clean", *_v28_policies)
    _v28_sem = relation_policy in ("v2_8_1", "v2_8_2", "v2_8_3", "v2_8_4", "v2_8_clean", *_v281_policies)
    _v28_dup = relation_policy in ("v2_8_2", "v2_8_3", "v2_8_4", "v2_8_clean", *_v281_policies)
    _v28_open = relation_policy in ("v2_8_3", "v2_8_4", "v2_8_clean", *_v281_policies)
    _v28_vis = relation_policy in ("v2_8_4", "v2_8_clean", *_v281_policies)
    _v281_conc = relation_policy in ("v2_8_1_conc", "v2_8_1_clean", *_v282_policies)
    _v281_curt = relation_policy in ("v2_8_1_curt", "v2_8_1_clean", *_v282_policies)
    _v281_mon = relation_policy in ("v2_8_1_mon", "v2_8_1_clean", *_v282_policies)
    _v281_audits = relation_policy in _v281_policies
    _v282_sliver = relation_policy == "v2_8_2_clean"
    _v282_post_demote_audit = relation_policy in _v282_policies
    monitor_subtype_audit_v281: list[dict[str, Any]] = []
    elevation_split_audit: list[dict[str, Any]] = []
    props_final = _finalize_prop_orientations_and_bounds(
        props_m,
        floor_cfg,
        walls_cfg,
        preserve_adjacent_room=(relation_policy in _v261_plus),
        camera_centers_m=cam_centers_m,
        clamp_trace_out=clamp_trace_rows if relation_policy in _v261_plus else None,
        wall_attach_v263=(relation_policy in _v263_plus),
        wall_attach_audit_out=wall_attach_audit_rows if relation_policy in _v263_plus else None,
    )
    merged_dup_audit: list[dict[str, Any]] = []
    assembly_candidate_reviews: list[dict[str, Any]] = []
    ambiguous_opening_candidates: list[dict[str, Any]] = []
    thin_geometry_audit: list[dict[str, Any]] = []
    assembly_summary: dict[str, Any] | None = None
    physical_relationships_audit: dict[str, Any] | None = None
    counter_merges_audit: list[dict[str, Any]] = []
    semantic_audit: list[dict[str, Any]] = []
    rejected_semantic_candidates: list[dict[str, Any]] = []
    decomposition_audit: list[dict[str, Any]] = []
    completion_audit: list[dict[str, Any]] = []
    overlap_audit: dict[str, Any] | None = None
    opening_classification_audit: dict[str, Any] | None = None
    if relation_policy == "v2_2_clean":
        from src.object_relations import classify_scene_overlaps, merge_confirmed_duplicates
        props_final, merged_dup_audit = merge_confirmed_duplicates(
            props_final, min_frame_overlap=0.5, include_upper_cabinets=True,
        )
        props_final = _connect_collinear_counters(props_final)
        # Re-seat countertop fixtures onto any unified slab cleanly
        props_final = _seat_counter_appliances_and_cleanup(props_final)
        overlap_audit = classify_scene_overlaps(props_final)
    elif relation_policy in ("v2_3_clean", "v2_5_clean", "v2_6_clean", *_v261_plus):
        from src.object_relations import (
            classify_scene_overlaps,
            classify_scene_overlaps_v261,
            infer_support_relationships,
            merge_confirmed_duplicates,
            merge_overlapping_same_wall_storage_v261,
            merge_overlapping_same_wall_storage_v262,
        )
        from src.semantic_classification import apply_context_aware_semantics, apply_semantic_validation_v261
        props_final, merged_dup_audit = merge_confirmed_duplicates(
            props_final,
            min_frame_overlap=0.5,
            include_upper_cabinets=True,
            include_split_storage=True,
            allow_contained_high_frame_overlap=_v28_dup,
        )
        if _v282_sliver:
            from src.object_relations import merge_sliver_counter_in_cabinet_v282
            props_final, _sliver_merges = merge_sliver_counter_in_cabinet_v282(props_final)
            if _sliver_merges:
                merged_dup_audit.extend(_sliver_merges)
        props_final, counter_merges_audit = _connect_collinear_counters_v23(props_final, walls=walls_cfg)
        if relation_policy in ("v2_5_clean", "v2_6_clean", *_v261_plus):
            from src.object_completion import apply_occlusion_aware_completion
            from src.structural_decomposition import decompose_compound_counters
            # Collect aligned 3D point clouds & per-frame bounds from existing `lifted` observations
            pts_by_pid: dict[str, np.ndarray] = {}
            frame_bounds_by_pid: dict[str, list[dict[str, Any]]] = {}
            for p in props_final:
                pid = p["id"]
                pcat = str(p.get("category", "")).lower()
                ev = p.get("reconstruction_evidence") or {}
                fset = set(ev.get("supporting_frames") or [])
                if not fset:
                    fset = {int(o["frame_index"]) for o in (ev.get("observations") or []) if o.get("frame_index") is not None}
                if not fset:
                    continue
                pc_chunks: list[np.ndarray] = []
                fb_list: list[dict[str, Any]] = []
                phx, phz = _prop_half_extents_xz(p)
                pcx, _, pcz = [float(v) for v in p["center_xyz"]]
                for det in lifted:
                    if det.frame_idx not in fset or det.label != pcat:
                        continue
                    pa = det.points_aligned
                    if len(pa) < 60:
                        continue
                    # Spatial proximity gate so opposite-wall counters never contaminate each other
                    med = np.median(pa, axis=0)
                    if abs(float(med[0]) - pcx) > max(phx + 0.65, 1.0) or abs(float(med[2]) - pcz) > max(phz + 0.65, 1.0):
                        continue
                    pc_chunks.append(pa)
                    h_i, w_i = det.image_hw
                    bx0, by0, bx1, by1 = det.box_xyxy
                    clipped = bool(bx0 < 8 or by0 < 8 or bx1 > w_i - 8 or by1 > h_i - 8)
                    q_x0, q_x1 = np.percentile(pa[:, 0], [5, 95])
                    q_z0, q_z1 = np.percentile(pa[:, 2], [5, 95])
                    fb_list.append({
                        "frame_idx": det.frame_idx,
                        "n_points": int(len(pa)),
                        "x_min": float(q_x0), "x_max": float(q_x1),
                        "z_min": float(q_z0), "z_max": float(q_z1),
                        "border_clipped": clipped,
                    })
                if pc_chunks:
                    pts_by_pid[pid] = np.concatenate(pc_chunks, axis=0)
                if fb_list:
                    frame_bounds_by_pid[pid] = fb_list

            # 1) Decompose compound bimodal counters (e.g. lower counter + air gap + upper shelf)
            props_final, decomposition_audit = decompose_compound_counters(props_final, pts_by_pid)

            # 2) Occlusion-aware furniture completion & wall-contact evidence (zero forced snapping)
            cam_pts_xz = [(float(c[0]), float(c[2])) for c in cam_aligned]
            if relation_policy in _v261_plus:
                # Do not run room-wall completion on preserved adjacent-room props!
                in_room_props = [p for p in props_final if p.get("room_ownership", "current_room") != "adjacent_room"]
                adj_props = [p for p in props_final if p.get("room_ownership", "current_room") == "adjacent_room"]
                in_room_props, completion_audit = apply_occlusion_aware_completion(
                    in_room_props,
                    floor_cfg.get("polygon_xz", []),
                    walls_cfg,
                    frame_bounds_by_pid,
                    camera_positions_xz=cam_pts_xz,
                    clamp_to_concave_polygon=_v281_conc,
                )
                props_final = in_room_props + adj_props
            else:
                props_final, completion_audit = apply_occlusion_aware_completion(
                    props_final,
                    floor_cfg.get("polygon_xz", []),
                    walls_cfg,
                    frame_bounds_by_pid,
                    camera_positions_xz=cam_pts_xz,
                )

        if relation_policy == "v2_6_1_clean":
            # Merge clearly overlapping same-wall wardrobe/cabinet clusters sharing raw storage intent
            props_final, sw_merges = merge_overlapping_same_wall_storage_v261(props_final)
            if sw_merges:
                merged_dup_audit.extend(sw_merges)
        elif relation_policy in _v262_plus:
            # Engine V2.6.2+: evidence-gated merge prevents disjoint Cabinet_02 -> Cabinet_04 regression!
            props_final, sw_merges, rej_merges = merge_overlapping_same_wall_storage_v262(props_final, walls_cfg=walls_cfg)
            if sw_merges:
                merged_dup_audit.extend(sw_merges)
            if rej_merges:
                assembly_candidate_reviews.extend(rej_merges)

        props_final = _seat_counter_appliances_and_cleanup(props_final)
        # In V2.5+, gently seat any `appliance` resting near a decomposed counter top (±0.18 m)
        if relation_policy in ("v2_5_clean", "v2_6_clean", *_v261_plus):
            dec_counters = [c for c in props_final if c.get("category") == "counter" and c.get("decomposed_from")]
            for p in props_final:
                if p.get("category") not in {"appliance", "microwave", "stove"}:
                    continue
                px, _, pz = [float(v) for v in p["center_xyz"]]
                pe = float(p.get("elevation_m", 0.0))
                ph = float(p["size_whd"][1])
                for c in dec_counters:
                    chx, chz = _prop_half_extents_xz(c)
                    cx, _, cz = [float(v) for v in c["center_xyz"]]
                    if abs(px - cx) <= chx + 0.18 and abs(pz - cz) <= chz + 0.18:
                        c_top = float(c["size_whd"][1]) + float(c.get("elevation_m", 0.0))
                        if -0.18 <= pe - c_top <= 0.18:
                            p["elevation_m"] = round(c_top, 3)
                            p["center_xyz"][1] = round(c_top + 0.5 * ph, 3)
                            p["supported_by"] = c["id"]
                            break
        sup_rels = infer_support_relationships(props_final, walls_cfg)
        if relation_policy in _v261_plus:
            # Collect per-observation median elevations from aligned lifted detections so
            # cross-height fragmented clusters (e.g. blanket + ceiling fan) are detected honestly.
            # Index aligned detections by (frame_idx, raw_label) in O(D) once instead of O(P*O*D),
            # and pick the closest match by (score diff, 3D centroid distance) so multi-instance frames
            # never attach the wrong detection's box_xyxy or elevation!
            obs_elevs: dict[str, list[float]] = {}
            det_by_frame_raw: dict[tuple[int, str], list[tuple[LiftedDetection, np.ndarray]]] = {}
            for det in lifted:
                if len(det.points_aligned) >= 40:
                    key = (det.frame_idx, det.raw_label.strip().lower())
                    det_by_frame_raw.setdefault(key, []).append((det, np.median(det.points_aligned, axis=0)))
            for p in props_final:
                pid = p["id"]
                p_ctr = np.array(p["center_xyz"], dtype=np.float64)
                ev = p.get("reconstruction_evidence") or {}
                elevs_p: list[float] = []
                used_det_ids: set[int] = set()
                for o in (ev.get("observations") or []):
                    if not isinstance(o, dict) or o.get("frame_index") is None:
                        continue
                    fi = int(o["frame_index"])
                    raw_l = str(o.get("raw_label", "")).strip().lower()
                    cands = det_by_frame_raw.get((fi, raw_l))
                    if not cands:
                        continue
                    o_score = float(o.get("score", 0.0))
                    available = [(d, med) for (d, med) in cands if id(d) not in used_det_ids] or cands
                    best_det, best_med = min(
                        available,
                        key=lambda pair: (
                            round(abs(float(pair[0].score) - o_score), 3),
                            float(np.linalg.norm(pair[1] - p_ctr)),
                        ),
                    )
                    used_det_ids.add(id(best_det))
                    if not o.get("box_xyxy"):
                        o["box_xyxy"] = [round(float(v), 1) for v in best_det.box_xyxy]
                    elevs_p.append(float(best_med[1]))
                if elevs_p:
                    obs_elevs[pid] = elevs_p
            if _v28_sem:
                from src.semantic_classification import apply_monitor_subtype_post_thin_v281, apply_semantic_validation_v28
                props_final, rejected_semantic_candidates, semantic_audit, elevation_split_audit = apply_semantic_validation_v28(
                    props_final,
                    sup_rels,
                    raw_detections_by_frame=detections,
                    obs_elevations_by_prop=obs_elevs,
                    apply_safe_refinements=True,
                    enable_elevation_prune=True,
                    enable_curtain_vs_storage_reject=_v281_curt,
                )
            else:
                props_final, rejected_semantic_candidates, semantic_audit = apply_semantic_validation_v261(
                    props_final,
                    sup_rels,
                    raw_detections_by_frame=detections,
                    obs_elevations_by_prop=obs_elevs,
                    apply_safe_refinements=True,
                )
            overlap_audit = classify_scene_overlaps_v261(props_final)
            if relation_policy in _v263_plus:
                from src.furniture_assemblies import apply_thin_physical_geometry_v263, build_furniture_assemblies
                from src.physical_relationships import audit_physical_relationships_v263
                thin_geometry_audit = apply_thin_physical_geometry_v263(
                    props_final, walls_cfg, record_raw_stage=(relation_policy in _v264_plus),
                )
                if _v281_mon:
                    monitor_subtype_audit_v281 = apply_monitor_subtype_post_thin_v281(props_final, sup_rels)
                props_final, assembly_summary = build_furniture_assemblies(props_final, walls_cfg)
                physical_relationships_audit = audit_physical_relationships_v263(props_final)
        else:
            props_final, semantic_audit = apply_context_aware_semantics(
                props_final, sup_rels, apply_safe_refinements=True,
            )
            overlap_audit = classify_scene_overlaps(props_final)
    elif relation_policy != "legacy":
        raise ValueError(f"Unsupported relation_policy: {relation_policy!r}")

    for p in props_final:
        p.pop("_supporting_frames", None)

    if relation_policy == "v2_8_2_clean":
        engine_version = "2.8.2"
    elif relation_policy in _v282_policies:
        engine_version = f"2.8.2-{relation_policy}"
    elif relation_policy == "v2_8_1_clean":
        engine_version = "2.8.1"
    elif relation_policy in _v281_policies:
        engine_version = f"2.8.1-{relation_policy}"
    elif relation_policy == "v2_8_clean":
        engine_version = "2.8.0"
    elif relation_policy in _v28_policies:
        engine_version = f"2.8.0-{relation_policy}"
    elif relation_policy == "v2_6_5_clean":
        engine_version = "2.6.5"
    elif relation_policy == "v2_6_4_clean":
        engine_version = "2.6.4"
    elif relation_policy == "v2_6_3_clean":
        engine_version = "2.6.3"
    elif relation_policy == "v2_6_2_clean":
        engine_version = "2.6.2"
    elif relation_policy == "v2_6_1_clean":
        engine_version = "2.6.1"
    elif relation_policy == "v2_6_clean":
        engine_version = "2.6"
    elif relation_policy == "v2_5_clean":
        engine_version = "2.5"
    elif relation_policy == "v2_3_clean":
        engine_version = "2.3"
    elif relation_policy == "v2_2_clean":
        engine_version = "2.2"
    elif boundary_policy == "v2_1_portal_anchored" or prop_bounds_policy == "visibility_aware":
        engine_version = "2.1"
    elif boundary_policy == "v2_doorway_aware" or ceiling_policy == "plane_filtered":
        engine_version = "2.0"
    elif boundary_policy == "evidence_aware" or entrance_policy == "evidence_aware":
        engine_version = "1.5-evidence-aware"
    else:
        engine_version = "1.0-legacy"

    manifest = {
        "schema_version": "1.0",
        "room_id": room_id,
        "scale_meters_per_unit": round(float(scale), 4),
        "calibration_source": cal_source,
        "reconstruction_meta": {
            "engine_version": engine_version,
            "policies": {
                "boundary_policy": boundary_policy,
                "entrance_policy": entrance_policy,
                "scale_policy": scale_policy,
                "ceiling_policy": ceiling_policy,
                "prop_bounds_policy": prop_bounds_policy,
                "relation_policy": relation_policy,
            },
            "alignment": {
                "version": "1.0",
                "r_total": R_total.tolist(),
                "floor_y_raw": float(floor_y_raw),
                "scale_meters_per_unit": float(scale),
                "convention": "row_points: (p @ r_total.T - [0,floor_y_raw,0]) * scale",
                "up": "+Y", "units": "meters", "handedness": "right",
            },
            "vggt_preprocess_mode": resolved_mode,
            "floor_tilt_corrected_deg": round(floor_tilt_deg, 2),
            "manhattan_yaw_deg": round(math.degrees(yaw_rad), 2),
            "keyframes_with_masks": sum(Path(name).stem in masks_data.files for name in detections),
        },
        "floor": floor_cfg,
        "ceiling_height_m": ceiling_height_m,
        "walls": walls_cfg,
        "props": props_final,
    }
    if target_width_m is not None or target_length_m is not None or square_fit:
        apply_target_room_dimensions(
            manifest,
            target_width_m=target_width_m,
            target_length_m=target_length_m,
            square_fit=square_fit,
        )
    if trace:
        trace.finish(manifest)
        calibration_diagnostics.update(selected_scale=float(scale), selected_source=cal_source,
                                       accepted_doors=sum(o["type"] == "door" for w in walls_cfg for o in w["openings"]))
        by_id = {row["candidate_id"]: row for row in trace.rows.values()}
        for anchor in calibration_diagnostics.get("door_candidates", []):
            row = by_id.get(anchor["candidate_id"], {})
            anchor.update(opening_status=row.get("status"), opening_reason=row.get("reason"))
        trace.meta["calibration_diagnostics"] = calibration_diagnostics
        from src.opening_evidence import curtained_window_hints, diagnose_window_evidence
        trace.meta["curtained_window_hints"] = curtained_window_hints(window_coverings_raw + lifted, walls_cfg)
        trace.meta["window_diagnostics"] = diagnose_window_evidence(window_coverings_raw + lifted, walls_cfg)
        trace.meta["entrance_policy"] = entrance_policy
        trace.meta["scale_policy"] = scale_policy
        if suppressed_door_duplicates:
            trace.meta["suppressed_door_duplicate_props"] = suppressed_door_duplicates
    # Always attach additive Mode A/B metadata and scale uncertainty summary
    from src.reconstruction_modes import MODE_A_AUTOMATIC, MODE_B_ASSISTED, attach_mode_metadata
    stat_fusion_meta = calibration_diagnostics.get("statistical_fusion") or {}
    if stat_fusion_meta:
        manifest["reconstruction_meta"]["scale_uncertainty"] = {
            "scale_policy": scale_policy,
            "status": stat_fusion_meta.get("status"),
            "confidence_level": stat_fusion_meta.get("confidence_level"),
            "independent_cue_count": stat_fusion_meta.get("independent_cue_count"),
            "conflict_detected": stat_fusion_meta.get("conflict_detected"),
            "uncertainty_rel_1sigma": stat_fusion_meta.get("uncertainty_rel_1sigma"),
            "scale_ci90_low": stat_fusion_meta.get("scale_ci90_low"),
            "scale_ci90_high": stat_fusion_meta.get("scale_ci90_high"),
            "outlier_cue_ids": stat_fusion_meta.get("outlier_cue_ids", []),
            "limitations": stat_fusion_meta.get("limitations", []),
        }
    if calibration_diagnostics.get("ceiling_diagnostics"):
        manifest["reconstruction_meta"]["ceiling_diagnostics"] = calibration_diagnostics["ceiling_diagnostics"]
    if merged_dup_audit:
        manifest["reconstruction_meta"]["merged_duplicates_audit"] = merged_dup_audit
    if counter_merges_audit:
        manifest["reconstruction_meta"]["counter_merges_audit"] = counter_merges_audit
    if decomposition_audit:
        manifest["reconstruction_meta"]["structural_decomposition_audit"] = decomposition_audit
    if completion_audit:
        manifest["reconstruction_meta"]["completion_audit"] = completion_audit
    if semantic_audit:
        manifest["reconstruction_meta"]["semantic_audit"] = semantic_audit
    if relation_policy in _v261_plus:
        from src.opening_classification import (
            build_opening_classification_audit,
            evaluate_hinged_wardrobe_door_v28,
            evaluate_window_vs_wall_art_v28,
        )
        from src.room_ownership import summarize_boundary_clamp_trace
        manifest["reconstruction_meta"]["rejected_semantic_candidates"] = rejected_semantic_candidates
        if elevation_split_audit:
            manifest["reconstruction_meta"]["elevation_split_audit_v28"] = elevation_split_audit
        if assembly_candidate_reviews:
            manifest["reconstruction_meta"]["assembly_candidate_reviews"] = assembly_candidate_reviews
        if relation_policy in _v263_plus:
            from src.boundary_estimation import build_floor_coverage_heatmap
            manifest["reconstruction_meta"]["wall_attachment_audit"] = wall_attach_audit_rows
            manifest["reconstruction_meta"]["thin_geometry_audit"] = thin_geometry_audit
            if assembly_summary is not None:
                manifest["reconstruction_meta"]["furniture_assemblies"] = assembly_summary
            if physical_relationships_audit is not None:
                manifest["reconstruction_meta"]["physical_relationships_audit"] = physical_relationships_audit
            if _v281_audits:
                from src.collision_severity import audit_collision_severity
                from src.room_containment import audit_room_containment
                manifest["reconstruction_meta"]["collision_severity_report"] = audit_collision_severity(
                    props_final,
                    relationship_pairs=(physical_relationships_audit or {}).get("physical_pairs"),
                )
                if not _v282_post_demote_audit:
                    manifest["reconstruction_meta"]["room_containment_report"] = audit_room_containment(
                        floor_cfg.get("polygon_xz", []), walls_cfg, props_final,
                    )
                if monitor_subtype_audit_v281:
                    manifest["reconstruction_meta"]["monitor_subtype_audit_v281"] = monitor_subtype_audit_v281
            if relation_policy in _v264_plus:
                from src.boundary_hypotheses import evaluate_boundary_hypotheses
                from src.floor_coverage import compute_exact_floor_coverage
                bd_meta = trace.meta.get("boundary_diagnostics") if trace else None
                cam_list = [[round(float(v), 3) for v in c] for c in cam_centers_m]
                exact_cov = compute_exact_floor_coverage(
                    floor_cfg.get("polygon_xz", []), props_final,
                    boundary_diagnostics=bd_meta, camera_centers_m=cam_list,
                )
                manifest["reconstruction_meta"]["floor_coverage_exact"] = exact_cov
                manifest["reconstruction_meta"]["boundary_hypotheses"] = evaluate_boundary_hypotheses(
                    floor_cfg.get("polygon_xz", []), bd_meta, cam_list,
                    deduplicate=(relation_policy in _v265_plus),
                )
                if relation_policy in _v265_plus:
                    from src.floor_visibility import compute_frustum_floor_visibility
                    cam_fwds = None
                    if _v28_vis and extrinsic is not None and len(extrinsic) == len(cam_list):
                        fwds_tmp: list[tuple[float, float]] = []
                        for ext_f in extrinsic:
                            fwd_raw = ext_f[:3, :3].T @ np.array([0.0, 0.0, 1.0], dtype=np.float64)
                            fwd_al = R_total @ fwd_raw
                            fwds_tmp.append((float(fwd_al[0]), float(fwd_al[2])))
                        cam_fwds = fwds_tmp
                    fv = compute_frustum_floor_visibility(
                        floor_cfg.get("polygon_xz", []), props_final, walls_cfg, cam_list,
                        camera_forwards_xz=cam_fwds,
                    )
                    fv_meta = {k: v for k, v in fv.items() if k != "cells"}
                    manifest["reconstruction_meta"]["floor_visibility_actual"] = fv_meta
                    if _v28_vis:
                        grid_free = float(fv_meta.get("grid_free_area_m2", 0.0))
                        exact_nav = float(exact_cov.get("navigable_free_area_m2", 0.0))
                        manifest["reconstruction_meta"]["floor_visibility_reconciliation"] = {
                            "exact_floor_contact_union_m2": exact_cov.get("floor_contact_footprint_union_m2"),
                            "exact_blocking_union_m2": exact_cov.get("blocking_footprint_union_m2"),
                            "exact_navigable_free_area_m2": exact_nav,
                            "grid_occupied_floor_m2": fv_meta.get("occupied_floor_m2"),
                            "grid_free_area_m2": grid_free,
                            "grid_direct_plus_occluded_plus_unknown_m2": round(
                                float(fv_meta.get("directly_observed_floor_m2", 0.0))
                                + float(fv_meta.get("occluded_floor_m2", 0.0))
                                + float(fv_meta.get("unknown_unseen_floor_m2", 0.0)),
                                4,
                            ),
                            "delta_grid_free_minus_exact_navigable_m2": round(grid_free - exact_nav, 4),
                            "visibility_mode": fv_meta.get("visibility_mode"),
                        }
            else:
                manifest["reconstruction_meta"]["floor_coverage_heatmap"] = build_floor_coverage_heatmap(
                    (trace.meta.get("boundary_diagnostics") if trace else None),
                    props_final,
                    walls_cfg,
                )
        state_counts: dict[str, int] = {}
        for sa in semantic_audit:
            st = sa.get("decision_state", "unknown")
            state_counts[st] = state_counts.get(st, 0) + 1
        manifest["reconstruction_meta"]["semantic_decision_summary"] = state_counts
        manifest["reconstruction_meta"]["boundary_clamp_trace"] = summarize_boundary_clamp_trace(clamp_trace_rows)
        opening_classification_audit = build_opening_classification_audit(
            walls_cfg,
            props_final,
            candidate_rows=list(trace.rows.values()) if trace else None,
            portal_decisions=(trace.meta.get("portal_anchoring_decisions") if trace else None),
            window_diagnostics=(trace.meta.get("window_diagnostics") if trace else None),
            raw_detections_by_frame=detections,
            suppressed_door_duplicates=suppressed_door_duplicates,
        )
        if _v28_open:
            wall_by_id = {w["id"]: w for w in walls_cfg}
            cand_rows = list(trace.rows.values()) if trace else None
            opening_classification_audit["accepted_doors"] = [
                evaluate_hinged_wardrobe_door_v28(da, wall_by_id[da["wall_id"]], props_final, cand_rows, detections)
                if da.get("wall_id") in wall_by_id else da
                for da in opening_classification_audit.get("accepted_doors", [])
            ]
            room_curt_hint = bool(trace and (trace.meta.get("curtained_window_hints") or []))
            win_audits = []
            for w in walls_cfg:
                for op in w.get("openings", []) or []:
                    if op.get("type") == "window":
                        win_audits.append(
                            evaluate_window_vs_wall_art_v28(
                                op, w, raw_detections_by_frame=detections,
                                candidate_rows=cand_rows, room_has_curtain_wall_hint=room_curt_hint,
                            )
                        )
            opening_classification_audit["accepted_windows"] = win_audits
        if relation_policy in _v262_plus:
            suspected_ids = {
                (d["wall_id"], d["opening_id"]): d
                for d in opening_classification_audit.get("accepted_doors", [])
                if d.get("decision_state") in (
                    {"ambiguous_sliding_wardrobe_suspected", "ambiguous_hinged_wardrobe_suspected"}
                    if _v28_open
                    else {"ambiguous_sliding_wardrobe_suspected"}
                )
            }
            if _v28_open:
                for wa in opening_classification_audit.get("accepted_windows", []):
                    if wa.get("decision_state") == "framed_wall_art_suspected":
                        suspected_ids[(wa["wall_id"], wa["opening_id"])] = wa
            if suspected_ids:
                for w in walls_cfg:
                    kept_ops = []
                    for op in w.get("openings", []) or []:
                        key = (w.get("id"), op.get("id"))
                        if key in suspected_ids:
                            aud_item = suspected_ids[key]
                            ambiguous_opening_candidates.append({
                                "wall_id": w.get("id"),
                                "opening": op,
                                "audit": aud_item,
                                "reason": aud_item.get("reason") or "demoted_ambiguous_opening",
                            })
                        else:
                            kept_ops.append(op)
                    w["openings"] = kept_ops
            manifest["reconstruction_meta"]["ambiguous_opening_candidates"] = ambiguous_opening_candidates
        manifest["reconstruction_meta"]["opening_classification_audit"] = opening_classification_audit
        if _v282_post_demote_audit:
            from src.room_containment import audit_room_containment
            manifest["reconstruction_meta"]["room_containment_report"] = audit_room_containment(
                floor_cfg.get("polygon_xz", []),
                walls_cfg,
                props_final,
                ambiguous_openings=ambiguous_opening_candidates,
                rejected_openings=opening_classification_audit.get("rejected_door_candidates") or [],
                compute_reachability=True,
            )
        # Tag camera positions inside manifest metadata so Studio camera trajectory toggle works offline!
        manifest["reconstruction_meta"]["camera_centers_m"] = [
            [round(float(v), 3) for v in c] for c in cam_centers_m
        ]
    if camera_pose_repair:
        manifest["reconstruction_meta"]["camera_pose_repair"] = {
            "repaired_frames": sum(1 for d in camera_pose_repair if d.get("was_repaired")),
            "total_frames": len(camera_pose_repair),
            "frames": camera_pose_repair,
        }
    if overlap_audit is not None:
        manifest["reconstruction_meta"]["overlap_audit"] = overlap_audit
    is_manual = manual_scale is not None and manual_scale > 0.0
    attach_mode_metadata(
        manifest,
        mode=MODE_B_ASSISTED if is_manual else MODE_A_AUTOMATIC,
        scale_estimate=stat_fusion_meta if not is_manual else {"physically_measured": True, "confidence_level": "medium", "status": "manual_scale"},
        reference_count=1 if is_manual else 0,
    )
    masks_data.close()
    vggt_data.close()
    return manifest


def reconstruct_from_phase0_dir(
    phase0_dir: str | Path,
    out_manifest: str | Path | None = None,
    out_glb: str | Path | None = None,
    **kwargs: Any,
) -> tuple[dict[str, Any], Path | None]:
    """Convenience wrapper taking a directory containing vggt_out.npz, masks.npz, and detections.json."""
    folder = Path(phase0_dir)
    vggt_npz = folder / "vggt_out.npz"
    masks_npz = folder / "masks.npz"
    detections_json = folder / "detections.json"
    ply_path = folder / "pointcloud.ply"

    manifest = reconstruct_scene(
        vggt_npz=vggt_npz,
        masks_npz=masks_npz,
        detections_json=detections_json,
        pointcloud_ply=ply_path if ply_path.is_file() else None,
        **kwargs,
    )

    manifest_path = Path(out_manifest) if out_manifest else (folder / "scene_manifest.json")
    if manifest_path.is_file():
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        messages = retain_asset_assignments(previous, manifest, asset_root=manifest_path.parent)
        manifest["reconstruction_meta"]["asset_reconciliation_warnings"] = messages
    from src.manifest_validation import validate_manifest
    validate_manifest(manifest, base_dir=manifest_path.parent)
    atomic_json(manifest_path, manifest)

    glb_out: Path | None = None
    if out_glb is not None:
        glb_out = export_manifest_to_glb(manifest_path, out_glb)
    render_floorplan_diagram(manifest, manifest_path.parent / "floorplan_diagram.png")
    return manifest, glb_out


def main() -> None:
    parser = argparse.ArgumentParser(description="Walk2World Milestone 1: Phase 0 outputs -> scene_manifest.json + .glb")
    parser.add_argument("phase0_dir", help="Directory with vggt_out.npz, masks.npz, detections.json")
    parser.add_argument("--room-id", default="reconstructed_room_01", help="Room ID for manifest")
    parser.add_argument("--out-manifest", default=None, help="Output scene_manifest.json path")
    parser.add_argument("--out-glb", default=None, help="Optional output .glb path")
    parser.add_argument("--preprocess-mode", default="auto", choices=["auto", "crop", "pad", "stretch"])
    parser.add_argument("--room-shape", default="auto", choices=["auto", "rectilinear", "box"], help="auto/rectilinear supports L-shapes & unequal walls; box enforces 4-wall rectangle")
    parser.add_argument("--no-manhattan-snap", action="store_true", help="Disable Manhattan 90-degree yaw snap")
    parser.add_argument("--scale", type=float, default=None, help="Optional manual meters-per-unit override")
    parser.add_argument("--width-m", type=float, default=None, help="Optional target room width (X) in meters")
    parser.add_argument("--length-m", type=float, default=None, help="Optional target room length (Z) in meters")
    parser.add_argument("--square", action="store_true", help="Fit excess empty depth to match furnished room proportions")
    args = parser.parse_args()

    phase0_dir = Path(args.phase0_dir)
    out_manifest = Path(args.out_manifest) if args.out_manifest else (phase0_dir / "scene_manifest.json")
    out_glb = Path(args.out_glb) if args.out_glb else (phase0_dir / "room_scene.glb")

    manifest, glb_path = reconstruct_from_phase0_dir(
        phase0_dir,
        out_manifest=out_manifest,
        out_glb=out_glb,
        room_id=args.room_id,
        preprocess_mode=args.preprocess_mode,
        room_shape=args.room_shape,
        manhattan_snap=not args.no_manhattan_snap,
        manual_scale=args.scale,
        target_width_m=args.width_m,
        target_length_m=args.length_m,
        square_fit=args.square,
    )
    print(f"Wrote manifest to: {out_manifest}")
    if glb_path:
        print(f"Wrote separated GLB to: {glb_path}")
    print(json.dumps({
        "scale_meters_per_unit": manifest["scale_meters_per_unit"],
        "calibration_source": manifest["calibration_source"],
        "ceiling_height_m": manifest["ceiling_height_m"],
        "walls": len(manifest["walls"]),
        "openings": sum(len(w["openings"]) for w in manifest["walls"]),
        "props": [f"{p['id']} ({p['category']})" for p in manifest["props"]],
    }, indent=2))


if __name__ == "__main__":
    main()

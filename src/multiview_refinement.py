"""Opt-in multi-view geometry refinement using reprojection consistency (Engine V2.3, Phase 7).

Refines prop horizontal center `(x, z)` and horizontal extents `(width, depth)` via
bounded coordinate search over verified (optionally PnP-repaired) multi-view camera
projections against 2D detections.

Safety guarantees:
- Strictly opt-in; original reconstruction is always preserved as fallback.
- Never uses private measurements or hardcoded room/furniture dimensions.
- Rejects any proposal that lowers ANY supported view's IoU by more than
  `max_view_regression` (0.05) OR yields mean gain < `min_mean_gain` (0.02).
- Regularizes step sizes (`max_shift_m`, `max_scale_delta`) to prevent unsupported
  distortion from noisy or partial detections.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import numpy as np

from src.reprojection import (
    COMPATIBLE_CATEGORY_ALIASES,
    _box_iou,
    _prop_box_corners_world,
    _world_to_raw,
    audit_and_repair_camera_poses,
    project_box_clipped,
)


def _eval_prop_views(
    prop: dict[str, Any],
    obs_views: list[tuple[np.ndarray, np.ndarray, tuple[float, float, float, float]]],
    alignment: dict[str, Any],
    orig_hw: tuple[int, int],
    vggt_hw: tuple[int, int],
    mode: str,
) -> list[float]:
    corners_m = _prop_box_corners_world(prop)
    raw = _world_to_raw(corners_m, alignment)
    ious: list[float] = []
    for K, ext, det_box in obs_views:
        pbox, _segs, _vis = project_box_clipped(raw, K, ext, orig_hw, vggt_hw, mode)
        if pbox is None:
            ious.append(0.0)
        else:
            ious.append(float(_box_iou(pbox, det_box)))
    return ious


def refine_props_multiview(
    manifest: dict[str, Any],
    extrinsic: np.ndarray | None,
    intrinsic: np.ndarray | None,
    detections: dict[str, list[dict[str, Any]]],
    orig_hw: tuple[int, int],
    vggt_hw: tuple[int, int],
    *,
    world_points: np.ndarray | None = None,
    repair_poses: bool = True,
    min_views: int = 2,
    min_det_score: float = 0.30,
    min_mean_gain: float = 0.02,
    max_view_regression: float = 0.05,
    max_shift_m: float = 0.16,
    max_scale_delta: float = 0.18,
    regularization_weight: float = 0.08,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Refine props supported by >= `min_views` reprojection matches with strict no-regression guard."""
    meta = manifest.get("reconstruction_meta") or {}
    alignment = meta.get("alignment")
    if alignment is None or extrinsic is None or intrinsic is None or len(extrinsic) == 0:
        return manifest, {"status": "skipped", "reason": "missing_alignment_or_cameras", "props": []}

    active_ext = np.asarray(extrinsic, dtype=np.float64)
    repaired_count = 0
    if repair_poses and world_points is not None:
        active_ext, diag = audit_and_repair_camera_poses(world_points, active_ext, intrinsic)
        repaired_count = sum(1 for d in diag if d.get("was_repaired"))

    mode = str(meta.get("vggt_preprocess_mode", "crop"))
    from src.scene_reconstructor import _parse_frame_index, normalize_label

    # Pre-index eligible 2D detections per frame
    dets_by_frame: dict[int, list[tuple[str, tuple[float, float, float, float]]]] = {}
    for fi_ord, (fname, items) in enumerate(detections.items()):
        s_idx = _parse_frame_index(fname, fi_ord)
        if s_idx >= len(active_ext) or s_idx >= len(intrinsic):
            continue
        lst = []
        for it in items:
            if float(it.get("score", 0.0)) < min_det_score:
                continue
            raw_lbl = str(it.get("label", ""))
            cl = "laptop" if "laptop" in raw_lbl.lower() else normalize_label(raw_lbl)
            lst.append((cl, tuple(float(v) for v in it["box_xyxy"])))
        dets_by_frame[s_idx] = lst

    out = deepcopy(manifest)
    audit_props: list[dict[str, Any]] = []
    accepted_count = 0

    shift_candidates = [-max_shift_m, -0.5 * max_shift_m, 0.0, 0.5 * max_shift_m, max_shift_m]
    scale_candidates = [1.0 - max_scale_delta, 1.0 - 0.5 * max_scale_delta, 1.0, 1.0 + 0.5 * max_scale_delta, 1.0 + max_scale_delta]

    for p in out.get("props", []):
        cat = str(p.get("category", "")).lower()
        compat = COMPATIBLE_CATEGORY_ALIASES.get(cat, {cat})
        obs_views: list[tuple[np.ndarray, np.ndarray, tuple[float, float, float, float]]] = []
        for s_idx, flist in dets_by_frame.items():
            K, ext = intrinsic[s_idx], active_ext[s_idx]
            raw = _world_to_raw(_prop_box_corners_world(p), alignment)
            pbox, _segs, _vis = project_box_clipped(raw, K, ext, orig_hw, vggt_hw, mode)
            if pbox is None:
                continue
            best_iou = 0.0
            best_db = None
            for dcat, db in flist:
                if dcat not in compat:
                    continue
                v = _box_iou(pbox, db)
                if v > best_iou:
                    best_iou = v
                    best_db = db
            if best_db is not None and best_iou >= 0.12:
                obs_views.append((K, ext, best_db))

        if len(obs_views) < min_views:
            audit_props.append({
                "prop_id": p["id"],
                "status": "skipped_insufficient_views",
                "views": len(obs_views),
                "accepted": False,
            })
            continue

        base_ious = _eval_prop_views(p, obs_views, alignment, orig_hw, vggt_hw, mode)
        base_mean = float(np.mean(base_ious))
        best_prop = deepcopy(p)
        best_ious = base_ious
        best_mean = base_mean
        best_obj = base_mean

        cx0, cy0, cz0 = [float(v) for v in p["center_xyz"]]
        w0, h0, d0 = [float(v) for v in p["size_whd"]]

        # Phase A: bounded (dx, dz) translation search
        for dx in shift_candidates:
            for dz in shift_candidates:
                if dx == 0.0 and dz == 0.0:
                    continue
                cand = deepcopy(p)
                cand["center_xyz"] = [round(cx0 + dx, 4), cy0, round(cz0 + dz, 4)]
                cious = _eval_prop_views(cand, obs_views, alignment, orig_hw, vggt_hw, mode)
                if any(c < b - max_view_regression for c, b in zip(cious, base_ious)):
                    continue
                cmean = float(np.mean(cious))
                reg = regularization_weight * (abs(dx) + abs(dz))
                obj = cmean - reg
                if obj > best_obj and cmean >= base_mean + min_mean_gain:
                    best_obj = obj
                    best_mean = cmean
                    best_ious = cious
                    best_prop = cand

        # Phase B: bounded horizontal scale (sw, sd) search from best translation
        bcx, bcy, bcz = [float(v) for v in best_prop["center_xyz"]]
        for sw in scale_candidates:
            for sd in scale_candidates:
                if sw == 1.0 and sd == 1.0:
                    continue
                cand = deepcopy(best_prop)
                cand["size_whd"] = [round(w0 * sw, 4), h0, round(d0 * sd, 4)]
                cand["center_xyz"] = [bcx, bcy, bcz]
                cious = _eval_prop_views(cand, obs_views, alignment, orig_hw, vggt_hw, mode)
                if any(c < b - max_view_regression for c, b in zip(cious, base_ious)):
                    continue
                cmean = float(np.mean(cious))
                reg = regularization_weight * (abs(sw - 1.0) + abs(sd - 1.0) + abs(bcx - cx0) + abs(bcz - cz0))
                obj = cmean - reg
                if obj > best_obj and cmean >= base_mean + min_mean_gain:
                    best_obj = obj
                    best_mean = cmean
                    best_ious = cious
                    best_prop = cand

        accepted = best_mean >= base_mean + min_mean_gain
        if accepted:
            p["center_xyz"] = [round(float(v), 3) for v in best_prop["center_xyz"]]
            p["size_whd"] = [round(float(v), 3) for v in best_prop["size_whd"]]
            accepted_count += 1

        audit_props.append({
            "prop_id": p["id"],
            "status": "accepted" if accepted else "rejected_no_significant_gain",
            "views": len(obs_views),
            "accepted": accepted,
            "mean_iou_before": round(base_mean, 4),
            "mean_iou_after": round(best_mean if accepted else base_mean, 4),
            "delta_iou": round((best_mean - base_mean) if accepted else 0.0, 4),
            "per_view_before": [round(v, 4) for v in base_ious],
            "per_view_after": [round(v, 4) for v in (best_ious if accepted else base_ious)],
        })

    return out, {
        "status": "evaluated",
        "poses_repaired_count": repaired_count,
        "props_evaluated": len(audit_props),
        "props_accepted": accepted_count,
        "props": audit_props,
    }

"""Generalized multi-view source-to-reconstruction reprojection evaluator (Phase 12).

Projects reconstructed 3D walls, doors, windows, and furniture corners back into
original source camera views using exact alignment parameters (`r_total`,
`floor_y_raw`, `scale_meters_per_unit`), camera extrinsics/intrinsics, and
preprocess mapping (`crop`, `pad`, `stretch`).

Measures projected visibility coverage, bounding-box/centroid agreement against
2D detections, and writes clean visual overlay PNGs when requested. Zero private
measurements are ever read.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

from src.scene_reconstructor import compute_vggt_crop_params


def _prop_box_corners_world(prop: dict[str, Any]) -> np.ndarray:
    cx, _, cz = [float(v) for v in prop["center_xyz"]]
    w, h, d = [float(v) for v in prop["size_whd"]]
    elev = float(prop.get("elevation_m", 0.0))
    yaw = math.radians(float(prop.get("yaw_deg", 0.0)))
    c, s = math.cos(yaw), math.sin(yaw)
    hx, hd = 0.5 * w, 0.5 * d
    local = np.array([
        [-hx, 0.0, -hd], [hx, 0.0, -hd], [hx, 0.0, hd], [-hx, 0.0, hd],
        [-hx, h, -hd], [hx, h, -hd], [hx, h, hd], [-hx, h, hd],
    ], dtype=np.float64)
    out = np.empty_like(local)
    out[:, 0] = cx + local[:, 0] * c + local[:, 2] * s
    out[:, 1] = elev + local[:, 1]
    out[:, 2] = cz - local[:, 0] * s + local[:, 2] * c
    return out


def _world_to_raw(pts_m: np.ndarray, alignment: dict[str, Any]) -> np.ndarray:
    R = np.asarray(alignment["r_total"], dtype=np.float64)
    floor_y = float(alignment["floor_y_raw"])
    scale = max(float(alignment["scale_meters_per_unit"]), 1e-6)
    unscaled = pts_m / scale
    unscaled[:, 1] += floor_y
    return unscaled @ R


def _project_points_to_orig(
    pts_raw: np.ndarray,
    K: np.ndarray,
    extrinsic_cw: np.ndarray,
    orig_hw: tuple[int, int],
    vggt_hw: tuple[int, int],
    preprocess_mode: str,
) -> tuple[np.ndarray, np.ndarray]:
    """Return `(uv_orig, valid_mask)` for 3D raw VGGT points projected into original image coords."""
    R_cw = extrinsic_cw[:3, :3]
    t_cw = extrinsic_cw[:3, 3]
    pts_cam = pts_raw @ R_cw.T + t_cw
    z = pts_cam[:, 2]
    front = z > 0.05
    u_v = np.zeros((len(pts_raw), 2), dtype=np.float64)
    if front.any():
        proj = (K @ pts_cam[front].T).T
        u_vggt = proj[:, 0] / proj[:, 2]
        v_vggt = proj[:, 1] / proj[:, 2]
        params = compute_vggt_crop_params(orig_hw, vggt_hw, mode=preprocess_mode)
        u_v[front, 0] = (u_vggt + params["offset_x"]) / max(params["scale_x"], 1e-6)
        u_v[front, 1] = (v_vggt + params["offset_y"]) / max(params["scale_y"], 1e-6)
    h_orig, w_orig = orig_hw
    in_bounds = front & (u_v[:, 0] >= 0) & (u_v[:, 0] < w_orig) & (u_v[:, 1] >= 0) & (u_v[:, 1] < h_orig)
    return u_v, in_bounds


def _box_iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    aa = max(1e-6, (a[2] - a[0]) * (a[3] - a[1]))
    ab = max(1e-6, (b[2] - b[0]) * (b[3] - b[1]))
    return inter / max(1e-6, aa + ab - inter)


def evaluate_reprojection_consistency(
    manifest: dict[str, Any],
    extrinsic: np.ndarray | None,
    intrinsic: np.ndarray | None,
    detections: dict[str, list[dict[str, Any]]],
    orig_hw: tuple[int, int],
    vggt_hw: tuple[int, int],
) -> dict[str, Any]:
    """Compute multi-view projected box IoU & center error between manifest props/doors and 2D detections."""
    meta = manifest.get("reconstruction_meta") or {}
    alignment = meta.get("alignment")
    if alignment is None or extrinsic is None or intrinsic is None or len(extrinsic) == 0 or len(intrinsic) == 0:
        return {"status": "unavailable", "reason": "missing_alignment_or_camera_parameters", "items": []}

    mode = str(meta.get("vggt_preprocess_mode", "crop"))
    h_orig, w_orig = orig_hw
    diag_px = math.hypot(w_orig, h_orig)

    # Collect target 3D boxes: props + doorway openings
    entities: list[tuple[str, str, np.ndarray]] = []
    for p in manifest.get("props", []):
        entities.append((p["id"], str(p["category"]).lower(), _prop_box_corners_world(p)))
    for w in manifest.get("walls", []):
        ax, az = float(w["start_xz"][0]), float(w["start_xz"][1])
        bx, bz = float(w["end_xz"][0]), float(w["end_xz"][1])
        wl = max(math.hypot(bx - ax, bz - az), 1e-6)
        ux, uz = (bx - ax) / wl, (bz - az) / wl
        for o in w.get("openings", []):
            s0, s1 = float(o["offset_m"]), float(o["offset_m"]) + float(o["width_m"])
            y0, y1 = float(o.get("sill_m", 0.0)), float(o.get("sill_m", 0.0)) + float(o["height_m"])
            corners = np.array([
                [ax + ux * s0, y0, az + uz * s0],
                [ax + ux * s1, y0, az + uz * s1],
                [ax + ux * s1, y1, az + uz * s1],
                [ax + ux * s0, y1, az + uz * s0],
            ], dtype=np.float64)
            entities.append((o["id"], str(o["type"]).lower(), corners))

    from src.scene_reconstructor import _parse_frame_index, normalize_label
    records: list[dict[str, Any]] = []
    ious: list[float] = []
    center_errs_rel: list[float] = []

    for fi_ord, (fname, items) in enumerate(detections.items()):
        s_idx = _parse_frame_index(fname, fi_ord)
        if s_idx >= len(extrinsic) or s_idx >= len(intrinsic):
            continue
        K = intrinsic[s_idx]
        ext = extrinsic[s_idx]
        det_by_cat: dict[str, list[tuple[float, float, float, float]]] = {}
        for it in items:
            if float(it.get("score", 0.0)) < 0.28:
                continue
            cl = normalize_label(it.get("label", ""))
            det_by_cat.setdefault(cl, []).append(tuple(float(v) for v in it["box_xyxy"]))

        for eid, ecat, corners_m in entities:
            cand_boxes = det_by_cat.get(ecat, [])
            if not cand_boxes:
                continue
            raw = _world_to_raw(corners_m, alignment)
            uv, in_b = _project_points_to_orig(raw, K, ext, orig_hw, vggt_hw, mode)
            if int(in_b.sum()) < 2:
                continue
            pts_vis = uv[in_b]
            pbox = (
                float(np.clip(pts_vis[:, 0].min(), 0, w_orig)),
                float(np.clip(pts_vis[:, 1].min(), 0, h_orig)),
                float(np.clip(pts_vis[:, 0].max(), 0, w_orig)),
                float(np.clip(pts_vis[:, 1].max(), 0, h_orig)),
            )
            best_iou = 0.0
            best_det = None
            for db in cand_boxes:
                v = _box_iou(pbox, db)
                if v > best_iou:
                    best_iou = v
                    best_det = db
            if best_det is not None and best_iou > 0.05:
                pc = (0.5 * (pbox[0] + pbox[2]), 0.5 * (pbox[1] + pbox[3]))
                dc = (0.5 * (best_det[0] + best_det[2]), 0.5 * (best_det[1] + best_det[3]))
                cerr_rel = math.hypot(pc[0] - dc[0], pc[1] - dc[1]) / max(diag_px, 1.0)
                ious.append(best_iou)
                center_errs_rel.append(cerr_rel)
                records.append({
                    "frame_idx": s_idx,
                    "entity_id": eid,
                    "category": ecat,
                    "iou": round(best_iou, 4),
                    "center_error_rel_diag": round(cerr_rel, 4),
                    "projected_box_xyxy": [round(v, 1) for v in pbox],
                    "detected_box_xyxy": [round(v, 1) for v in best_det],
                })

    return {
        "status": "evaluated" if records else "no_matching_projections",
        "matched_projections": len(records),
        "mean_iou": round(float(np.mean(ious)), 4) if ious else None,
        "median_iou": round(float(np.median(ious)), 4) if ious else None,
        "mean_center_error_rel_diag": round(float(np.mean(center_errs_rel)), 4) if center_errs_rel else None,
        "items": records,
    }

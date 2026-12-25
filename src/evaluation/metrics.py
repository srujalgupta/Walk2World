"""Evaluation metrics and strict per-mode/per-split aggregation for Walk2World.

Every metric handles missing optional ground-truth inputs honestly (`None` /
`unverified`) and never reports measurement-corrected outputs (Mode B / Mode C)
inside Mode A (Automatic AI) summary buckets.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from shapely.geometry import LineString, Point, Polygon

from src.manifest_validation import inspect_manifest
from src.object_relations import analyze_cross_category_duplicates
from src.reconstruction_modes import (
    MODE_A_AUTOMATIC,
    MODE_B_ASSISTED,
    MODE_C_PRECISION,
    VALID_MODES,
    VALID_SPLITS,
    classify_reconstruction_mode,
)
from src.validation.door_sweep import analyse_door_sweep_full_range

VALID_EVALUATION_KINDS = (
    "cached_prediction",
    "synthetic_geometry",
    "rendered_synthetic_video",
    "real_end_to_end_video",
    "unspecified",
)

# Initial aspirational engineering targets (NOT guaranteed claims).
ENGINEERING_TARGETS: dict[str, dict[str, Any]] = {
    "room_dim_abs_rel_max": {"threshold": 0.10, "direction": "le", "label": "Room length/width AbsRel < 10%"},
    "ceiling_height_abs_rel_max": {"threshold": 0.10, "direction": "le", "label": "Ceiling height AbsRel < 10%"},
    "furniture_dim_abs_rel_max": {"threshold": 0.15, "direction": "le", "label": "Furniture dimension AbsRel < 15%"},
    "opening_precision_min": {"threshold": 0.90, "direction": "ge", "label": "Opening detection precision > 90%"},
    "opening_recall_min": {"threshold": 0.90, "direction": "ge", "label": "Opening detection recall > 90%"},
    "critical_geometry_errors_max": {"threshold": 0, "direction": "le", "label": "Zero critical invalid geometry"},
}

# Compatible semantic category groups for relaxed classification reporting
_COMPAT_CATEGORY_GROUPS: dict[str, str] = {
    "desk": "work_surface",
    "table": "work_surface",
    "counter": "counter_storage",
    "cabinet": "storage",
    "wardrobe": "storage",
    "bookshelf": "storage",
    "shelf": "storage",
    "tv": "screen",
    "monitor": "screen",
    "laptop": "screen",
    "sofa": "seating",
    "chair": "seating",
    "couch": "seating",
    "bed": "bed",
    "refrigerator": "fridge",
    "fridge": "fridge",
    "stove": "stove",
    "sink": "sink",
    "microwave": "microwave",
    "appliance": "appliance",
    "lamp": "lamp",
    "rug": "rug",
}


def abs_rel_error(pred: float | None, gt: float | None) -> float | None:
    if pred is None or gt is None:
        return None
    p, g = float(pred), float(gt)
    if not (math.isfinite(p) and math.isfinite(g)) or g <= 0.0:
        return None
    return abs(p - g) / g


def _extract_room_dims(manifest: dict[str, Any]) -> dict[str, float]:
    poly = Polygon(manifest["floor"]["polygon_xz"])
    minx, minz, maxx, maxz = poly.bounds
    span_x = float(maxx - minx)
    span_z = float(maxz - minz)
    length_m = max(span_x, span_z)
    width_m = min(span_x, span_z)
    return {
        "length_m": length_m,
        "width_m": width_m,
        "span_x_m": span_x,
        "span_z_m": span_z,
        "ceiling_height_m": float(manifest.get("ceiling_height_m") or 0.0) or None,
        "area_m2": float(poly.area),
    }


def audit_room_dimension_definitions(manifest: dict[str, Any]) -> dict[str, Any]:
    """Compare alternative room-dimension definitions for irregular & rotated rooms (Phase 6).

    Computes side-by-side:
    - Axis-aligned bounding-box (AABB) spans & area
    - Oriented bounding-box / minimum-area rotated rectangle spans & area
    - Dominant wall-to-wall interior span (weighted by wall length along main axes)
    - Exact polygon area & rectangularity ratio (`polygon_area / aabb_area`)
    - Max interior clear diagonal / bounding polygon span
    """
    poly_coords = [(float(p[0]), float(p[1])) for p in manifest["floor"]["polygon_xz"]]
    poly = Polygon(poly_coords)
    if not poly.is_valid:
        poly = poly.buffer(0)
    minx, minz, maxx, maxz = poly.bounds
    aabb_x, aabb_z = float(maxx - minx), float(maxz - minz)
    aabb_l, aabb_w = max(aabb_x, aabb_z), min(aabb_x, aabb_z)
    aabb_area = aabb_x * aabb_z
    poly_area = float(poly.area)

    # Minimum-area rotated rectangle (OBB)
    mrr = poly.minimum_rotated_rectangle
    mrr_coords = list(mrr.exterior.coords)[:-1]
    edges = [
        math.hypot(mrr_coords[(i + 1) % 4][0] - mrr_coords[i][0], mrr_coords[(i + 1) % 4][1] - mrr_coords[i][1])
        for i in range(4)
    ]
    obb_l, obb_w = (max(edges), min(edges)) if edges else (aabb_l, aabb_w)
    obb_area = float(mrr.area)

    # Dominant wall-to-wall distances (longest parallel wall pairs on X and Z axes)
    walls = manifest.get("walls", [])
    x_walls = []  # walls running along Z at fixed X
    z_walls = []  # walls running along X at fixed Z
    for w in walls:
        ax, az = float(w["start_xz"][0]), float(w["start_xz"][1])
        bx, bz = float(w["end_xz"][0]), float(w["end_xz"][1])
        dx, dz = bx - ax, bz - az
        wlen = math.hypot(dx, dz)
        if wlen < 0.15:
            continue
        if abs(dx) <= 0.15 * wlen:
            x_walls.append((0.5 * (ax + bx), wlen))
        elif abs(dz) <= 0.15 * wlen:
            z_walls.append((0.5 * (az + bz), wlen))

    def _dominant_span(items: list[tuple[float, float]], fallback_lo: float, fallback_hi: float) -> float:
        if len(items) < 2:
            return fallback_hi - fallback_lo
        # Take longest-wall-weighted cluster on the low side vs high side
        mid = 0.5 * (min(v for v, _ in items) + max(v for v, _ in items))
        lo_side = [(v, l) for v, l in items if v <= mid]
        hi_side = [(v, l) for v, l in items if v > mid]
        if not lo_side or not hi_side:
            return fallback_hi - fallback_lo
        lo_dom = max(lo_side, key=lambda t: t[1])[0]
        hi_dom = max(hi_side, key=lambda t: t[1])[0]
        return max(0.0, hi_dom - lo_dom)

    dom_x = _dominant_span(x_walls, minx, maxx)
    dom_z = _dominant_span(z_walls, minz, maxz)
    dom_l, dom_w = max(dom_x, dom_z), min(dom_x, dom_z)

    # Interior clear dimensions (subtract half wall thickness on each side)
    mean_thick = float(np.mean([float(w.get("thickness_m", 0.14)) for w in walls])) if walls else 0.14
    clear_l = max(0.0, dom_l - mean_thick)
    clear_w = max(0.0, dom_w - mean_thick)

    # Max vertex-to-vertex span
    pts = np.asarray(poly_coords, dtype=np.float64)
    dmat = np.hypot(pts[:, None, 0] - pts[None, :, 0], pts[:, None, 1] - pts[None, :, 1])
    max_diag = float(np.max(dmat)) if len(pts) >= 2 else 0.0

    # Local recess / alcove area relative to AABB
    rectangularity = (poly_area / aabb_area) if aabb_area > 1e-6 else 1.0
    is_irregular = len(poly_coords) > 4 or rectangularity < 0.94

    return {
        "vertex_count": len(poly_coords),
        "is_irregular": is_irregular,
        "polygon_area_m2": round(poly_area, 4),
        "aabb": {"length_m": round(aabb_l, 4), "width_m": round(aabb_w, 4), "area_m2": round(aabb_area, 4)},
        "obb_min_area_rect": {"length_m": round(obb_l, 4), "width_m": round(obb_w, 4), "area_m2": round(obb_area, 4)},
        "dominant_wall_to_wall": {"length_m": round(dom_l, 4), "width_m": round(dom_w, 4), "area_m2": round(dom_l * dom_w, 4)},
        "interior_clear": {"length_m": round(clear_l, 4), "width_m": round(clear_w, 4)},
        "max_polygon_span_m": round(max_diag, 4),
        "rectangularity_ratio": round(rectangularity, 4),
        "missing_bbox_area_m2": round(max(0.0, aabb_area - poly_area), 4),
        "equivalent_rect_length_at_width_m": round(poly_area / max(dom_w, 1e-4), 4),
        "wall_segments_measured": {"x_facing_count": len(x_walls), "z_facing_count": len(z_walls), "mean_wall_thickness_m": round(mean_thick, 4)},
    }


def room_dimension_errors(
    pred_manifest: dict[str, Any],
    gt_room: dict[str, Any] | None,
    *,
    gt_polygon_xz: list[list[float]] | None = None,
) -> dict[str, Any]:
    """Compare predicted room bounding length/width, ceiling height, and floor area."""
    pred = _extract_room_dims(pred_manifest)
    if not gt_room and not gt_polygon_xz:
        return {"status": "unverified", "predicted": pred}

    gt_room = gt_room or {}
    out: dict[str, Any] = {"status": "evaluated", "predicted": pred, "ground_truth": dict(gt_room)}

    # Orientation-invariant matching: compare sorted (width, length) when explicit X/Z not given
    gt_l = gt_room.get("length_m")
    gt_w = gt_room.get("width_m")
    if gt_l is not None and gt_w is not None:
        g_hi, g_lo = max(float(gt_l), float(gt_w)), min(float(gt_l), float(gt_w))
        p_hi, p_lo = pred["length_m"], pred["width_m"]
        out["length_abs_err_m"] = round(abs(p_hi - g_hi), 4)
        out["length_abs_rel"] = round(abs_rel_error(p_hi, g_hi), 5)
        out["width_abs_err_m"] = round(abs(p_lo - g_lo), 4)
        out["width_abs_rel"] = round(abs_rel_error(p_lo, g_lo), 5)
        out["mean_dim_abs_rel"] = round(0.5 * (out["length_abs_rel"] + out["width_abs_rel"]), 5)
    else:
        out["length_abs_rel"] = abs_rel_error(pred["length_m"], gt_l) if gt_l else None
        out["width_abs_rel"] = abs_rel_error(pred["width_m"], gt_w) if gt_w else None
        vals = [v for v in (out["length_abs_rel"], out["width_abs_rel"]) if v is not None]
        out["mean_dim_abs_rel"] = round(float(np.mean(vals)), 5) if vals else None

    gt_h = gt_room.get("ceiling_height_m")
    if gt_h is not None and pred["ceiling_height_m"] is not None:
        out["ceiling_height_abs_err_m"] = round(abs(pred["ceiling_height_m"] - float(gt_h)), 4)
        out["ceiling_height_abs_rel"] = round(abs_rel_error(pred["ceiling_height_m"], float(gt_h)), 5)
    else:
        out["ceiling_height_abs_rel"] = None

    gt_area = gt_room.get("area_m2")
    if gt_area is None and gt_polygon_xz:
        gt_poly = Polygon(gt_polygon_xz)
        if gt_poly.is_valid and gt_poly.area > 0:
            gt_area = float(gt_poly.area)
    if gt_area is None and gt_l is not None and gt_w is not None:
        gt_area = float(gt_l) * float(gt_w)
    if gt_area is not None:
        out["area_abs_err_m2"] = round(abs(pred["area_m2"] - float(gt_area)), 4)
        out["area_abs_rel"] = round(abs_rel_error(pred["area_m2"], float(gt_area)), 5)
    else:
        out["area_abs_rel"] = None

    return out


def _sample_polygon_boundary(poly: Polygon, step_m: float = 0.05) -> np.ndarray:
    ring = LineString(poly.exterior.coords)
    n = max(16, int(math.ceil(ring.length / max(step_m, 0.01))))
    pts = [ring.interpolate(t * ring.length / n) for t in range(n)]
    return np.array([[p.x, p.y] for p in pts], dtype=np.float64)


def boundary_accuracy(
    pred_polygon_xz: list[list[float]],
    gt_polygon_xz: list[list[float]] | None,
) -> dict[str, Any]:
    """Compute floor-plan polygon IoU, precision, recall, chamfer & Hausdorff distances."""
    if not gt_polygon_xz:
        return {"status": "unverified"}
    pred_poly = Polygon(pred_polygon_xz)
    gt_poly = Polygon(gt_polygon_xz)
    if not (pred_poly.is_valid and gt_poly.is_valid and pred_poly.area > 0 and gt_poly.area > 0):
        return {"status": "invalid_polygon", "iou": 0.0}

    inter = float(pred_poly.intersection(gt_poly).area)
    union = float(pred_poly.union(gt_poly).area)
    iou = inter / max(union, 1e-9)
    prec = inter / max(float(pred_poly.area), 1e-9)
    rec = inter / max(float(gt_poly.area), 1e-9)

    p_pts = _sample_polygon_boundary(pred_poly)
    g_pts = _sample_polygon_boundary(gt_poly)
    d_mat = np.hypot(p_pts[:, None, 0] - g_pts[None, :, 0], p_pts[:, None, 1] - g_pts[None, :, 1])
    p_to_g = np.min(d_mat, axis=1)
    g_to_p = np.min(d_mat, axis=0)
    chamfer = float(0.5 * (np.mean(p_to_g) + np.mean(g_to_p)))
    hausdorff = float(max(np.max(p_to_g), np.max(g_to_p)))

    return {
        "status": "evaluated",
        "iou": round(iou, 5),
        "precision": round(prec, 5),
        "recall": round(rec, 5),
        "chamfer_distance_m": round(chamfer, 4),
        "hausdorff_distance_m": round(hausdorff, 4),
    }


def _extract_world_openings(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    ops: list[dict[str, Any]] = []
    for w in manifest.get("walls", []):
        ax, az = [float(v) for v in w["start_xz"]]
        bx, bz = [float(v) for v in w["end_xz"]]
        wlen = math.hypot(bx - ax, bz - az)
        if wlen < 1e-6:
            continue
        ux, uz = (bx - ax) / wlen, (bz - az) / wlen
        for o in w.get("openings", []):
            off = float(o["offset_m"])
            ow = float(o["width_m"])
            oh = float(o["height_m"])
            sill = float(o.get("sill_m", 0.0))
            mid = off + 0.5 * ow
            ops.append({
                "id": o["id"],
                "type": o["type"],
                "center_xz": [ax + ux * mid, az + uz * mid],
                "width_m": ow,
                "height_m": oh,
                "sill_m": sill,
            })
    return ops


def _match_by_distance(
    preds: list[dict[str, Any]],
    gts: list[dict[str, Any]],
    max_dist_m: float,
    key_fn=None,
) -> tuple[list[tuple[dict[str, Any], dict[str, Any], float]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Greedy minimum-distance one-to-one matching."""
    pairs: list[tuple[float, int, int]] = []
    for i, p in enumerate(preds):
        for j, g in enumerate(gts):
            if key_fn is not None and not key_fn(p, g):
                continue
            d = math.hypot(p["center_xz"][0] - g["center_xz"][0], p["center_xz"][1] - g["center_xz"][1])
            if d <= max_dist_m:
                pairs.append((d, i, j))
    pairs.sort(key=lambda t: t[0])
    used_p: set[int] = set()
    used_g: set[int] = set()
    matches: list[tuple[dict[str, Any], dict[str, Any], float]] = []
    for d, i, j in pairs:
        if i not in used_p and j not in used_g:
            used_p.add(i)
            used_g.add(j)
            matches.append((preds[i], gts[j], d))
    unmatched_p = [p for i, p in enumerate(preds) if i not in used_p]
    unmatched_g = [g for j, g in enumerate(gts) if j not in used_g]
    return matches, unmatched_p, unmatched_g


def _prf1(tp: int, fp: int, fn: int) -> dict[str, Any]:
    prec = tp / (tp + fp) if (tp + fp) > 0 else (1.0 if fn == 0 else 0.0)
    rec = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(prec, 5), "recall": round(rec, 5), "f1": round(f1, 5)}


def opening_detection_metrics(
    pred_manifest: dict[str, Any],
    gt_openings: list[dict[str, Any]] | None,
    *,
    match_dist_m: float = 0.65,
) -> dict[str, Any]:
    """Compute door/window/overall precision, recall, F1 and dimensional/position errors."""
    pred_ops = _extract_world_openings(pred_manifest)
    if gt_openings is None:
        return {"status": "unverified", "predicted_count": len(pred_ops)}

    # Support either center_xz or count-only evaluation entries
    has_coords = all("center_xz" in g for g in gt_openings)
    if not has_coords:
        by_type = {}
        for otype in ("door", "window"):
            p_cnt = sum(1 for o in pred_ops if o["type"] == otype)
            g_cnt = sum(1 for o in gt_openings if o["type"] == otype)
            tp = min(p_cnt, g_cnt)
            by_type[otype] = _prf1(tp, max(0, p_cnt - g_cnt), max(0, g_cnt - p_cnt))
        tp_all = by_type["door"]["tp"] + by_type["window"]["tp"]
        fp_all = by_type["door"]["fp"] + by_type["window"]["fp"]
        fn_all = by_type["door"]["fn"] + by_type["window"]["fn"]
        return {"status": "evaluated_count_only", "overall": _prf1(tp_all, fp_all, fn_all), "by_type": by_type}

    matches, un_p, un_g = _match_by_distance(
        pred_ops, gt_openings, max_dist_m=match_dist_m,
        key_fn=lambda p, g: p["type"] == g["type"],
    )
    dim_errs: list[float] = []
    pos_errs: list[float] = []
    for p, g, d in matches:
        pos_errs.append(d)
        if g.get("width_m"):
            dim_errs.append(abs_rel_error(p["width_m"], g["width_m"]))
        if g.get("height_m"):
            dim_errs.append(abs_rel_error(p["height_m"], g["height_m"]))

    by_type = {}
    for otype in ("door", "window"):
        tp = sum(1 for p, g, _ in matches if p["type"] == otype)
        fp = sum(1 for p in un_p if p["type"] == otype)
        fn = sum(1 for g in un_g if g["type"] == otype)
        by_type[otype] = _prf1(tp, fp, fn)

    return {
        "status": "evaluated",
        "overall": _prf1(len(matches), len(un_p), len(un_g)),
        "by_type": by_type,
        "mean_position_err_m": round(float(np.mean(pos_errs)), 4) if pos_errs else None,
        "mean_dim_abs_rel": round(float(np.mean([e for e in dim_errs if e is not None])), 5) if dim_errs else None,
        "matching_tolerance_m": match_dist_m,
    }


def _match_objects_category_aware(
    preds: list[dict[str, Any]],
    gts: list[dict[str, Any]],
    max_dist_m: float,
) -> tuple[list[tuple[dict[str, Any], dict[str, Any], float]], list[dict[str, Any]], list[dict[str, Any]]]:
    """One-to-one matching prioritizing spatial proximity with category-consistency tie-break."""
    pairs: list[tuple[float, float, int, int]] = []
    for i, p in enumerate(preds):
        for j, g in enumerate(gts):
            d = math.hypot(p["center_xz"][0] - g["center_xz"][0], p["center_xz"][1] - g["center_xz"][1])
            if d <= max_dist_m:
                pc, gc = p["category"], g["category"]
                if pc == gc:
                    penalty = 0.0
                elif _COMPAT_CATEGORY_GROUPS.get(pc) and _COMPAT_CATEGORY_GROUPS.get(pc) == _COMPAT_CATEGORY_GROUPS.get(gc):
                    penalty = 0.12
                else:
                    penalty = 0.35
                pairs.append((d + penalty, d, i, j))
    pairs.sort(key=lambda t: (t[0], t[1]))
    used_p: set[int] = set()
    used_g: set[int] = set()
    matches: list[tuple[dict[str, Any], dict[str, Any], float]] = []
    for _, d, i, j in pairs:
        if i not in used_p and j not in used_g:
            used_p.add(i)
            used_g.add(j)
            matches.append((preds[i], gts[j], d))
    return matches, [p for i, p in enumerate(preds) if i not in used_p], [g for j, g in enumerate(gts) if j not in used_g]


def object_metrics(
    pred_manifest: dict[str, Any],
    gt_objects: list[dict[str, Any]] | None,
    *,
    match_dist_m: float = 0.85,
) -> dict[str, Any]:
    """Compute furniture detection, classification accuracy, dimension & placement errors."""
    pred_props = [
        {
            "id": p["id"],
            "category": str(p["category"]).lower(),
            "center_xz": [float(p["center_xyz"][0]), float(p["center_xyz"][2])],
            "size_whd": [float(v) for v in p["size_whd"]],
        }
        for p in pred_manifest.get("props", [])
    ]
    if gt_objects is None:
        return {"status": "unverified", "predicted_count": len(pred_props)}

    has_coords = all("center_xz" in g or "center_xyz" in g for g in gt_objects)
    if not has_coords:
        dim_errs_only: list[float] = []
        used_p_only: set[int] = set()
        for g in gt_objects:
            gcat = str(g["category"]).lower()
            if not g.get("size_whd"):
                continue
            cands = [(i, p) for i, p in enumerate(pred_props) if i not in used_p_only and p["category"] == gcat]
            if not cands:
                continue
            idx_p, best_p = cands[0]
            used_p_only.add(idx_p)
            p_h = sorted([best_p["size_whd"][0], best_p["size_whd"][2]])
            gw, gh, gd = g["size_whd"]
            if gw is not None and gd is not None:
                g_h = sorted([float(gw), float(gd)])
                for pv, gv in ((p_h[0], g_h[0]), (p_h[1], g_h[1])):
                    err = abs_rel_error(pv, gv)
                    if err is not None:
                        dim_errs_only.append(err)
            if gh is not None:
                err = abs_rel_error(best_p["size_whd"][1], float(gh))
                if err is not None:
                    dim_errs_only.append(err)
        return {
            "status": "evaluated_dimensions_only",
            "predicted_count": len(pred_props),
            "matched_count": len(used_p_only),
            "mean_dim_abs_rel": round(float(np.mean(dim_errs_only)), 5) if dim_errs_only else None,
            "median_dim_abs_rel": round(float(np.median(dim_errs_only)), 5) if dim_errs_only else None,
        }

    gt_norm = [
        {
            "id": g.get("id", f"gt_{i}"),
            "category": str(g["category"]).lower(),
            "center_xz": [float(g["center_xz"][0]), float(g["center_xz"][1])] if "center_xz" in g else [float(g["center_xyz"][0]), float(g["center_xyz"][2])],
            "size_whd": [float(v) for v in g["size_whd"]] if g.get("size_whd") else None,
        }
        for i, g in enumerate(gt_objects)
    ]

    matches, un_p, un_g = _match_objects_category_aware(pred_props, gt_norm, max_dist_m=match_dist_m)
    dim_errs: list[float] = []
    pos_errs: list[float] = []
    exact_cls = 0
    compat_cls = 0
    for p, g, d in matches:
        pos_errs.append(d)
        pc, gc = p["category"], g["category"]
        if pc == gc:
            exact_cls += 1
            compat_cls += 1
        elif _COMPAT_CATEGORY_GROUPS.get(pc) and _COMPAT_CATEGORY_GROUPS.get(pc) == _COMPAT_CATEGORY_GROUPS.get(gc):
            compat_cls += 1
        if g["size_whd"]:
            # Sort horizontal (W, D) to be yaw-invariant; compare H directly
            pw, ph, pd = p["size_whd"]
            gw, gh, gd = g["size_whd"]
            p_horiz = sorted([pw, pd])
            g_horiz = sorted([gw, gd])
            for pv, gv in ((p_horiz[0], g_horiz[0]), (p_horiz[1], g_horiz[1]), (ph, gh)):
                err = abs_rel_error(pv, gv)
                if err is not None:
                    dim_errs.append(err)

    n_m = len(matches)
    return {
        "status": "evaluated",
        "detection": _prf1(n_m, len(un_p), len(un_g)),
        "exact_classification_accuracy": round(exact_cls / n_m, 5) if n_m else None,
        "compatible_classification_accuracy": round(compat_cls / n_m, 5) if n_m else None,
        "mean_dim_abs_rel": round(float(np.mean(dim_errs)), 5) if dim_errs else None,
        "median_dim_abs_rel": round(float(np.median(dim_errs)), 5) if dim_errs else None,
        "mean_placement_err_m": round(float(np.mean(pos_errs)), 4) if pos_errs else None,
        "median_placement_err_m": round(float(np.median(pos_errs)), 4) if pos_errs else None,
    }


def collision_and_navigation_metrics(manifest: dict[str, Any]) -> dict[str, Any]:
    """Summarize door-sweep obstructions, duplicate props, geometry errors & nav metrics."""
    val = inspect_manifest(manifest)
    sweeps = analyse_door_sweep_full_range(manifest)
    phys_blocked = [k for k, v in sweeps.items() if v["classification"] == "physically_obstructed"]
    buf_only = [k for k, v in sweeps.items() if v["classification"] == "buffer_warning_only"]
    dups = analyze_cross_category_duplicates(manifest.get("props", []))
    poly_area = float(Polygon(manifest["floor"]["polygon_xz"]).area)
    nav: dict[str, Any] = {"status": "not_run"}
    try:
        from src.validation.playability import analyse
        rep = analyse(manifest)
        reach = rep.get("reachable_area_m2") or rep.get("initial_reachable_area_m2")
        nav = {
            "status": "evaluated",
            "spawn_found": bool(rep.get("spawn_xz")),
            "reachable_area_m2": round(float(reach), 4) if reach is not None else None,
            "reachable_ratio": round(float(reach) / max(poly_area, 1e-6), 5) if reach is not None else None,
            "warning_count": len(rep.get("warnings") or []),
        }
    except Exception as exc:
        nav = {"status": "error", "error": f"{type(exc).__name__}: {exc}"}

    return {
        "critical_geometry_errors": len(val.errors),
        "geometry_warnings": len(val.warnings),
        "door_count": len(sweeps),
        "physically_obstructed_doors": phys_blocked,
        "buffer_warning_doors": buf_only,
        "suspected_duplicate_pairs": len(dups),
        "navigation": nav,
    }


def _evaluate_targets(report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    checks: dict[str, dict[str, Any]] = {}

    def _check(key: str, actual: float | int | None) -> None:
        spec = ENGINEERING_TARGETS[key]
        if actual is None:
            checks[key] = {"status": "unverified", "actual": None, "target": spec["threshold"], "label": spec["label"]}
            return
        ok = (actual <= spec["threshold"]) if spec["direction"] == "le" else (actual >= spec["threshold"])
        checks[key] = {"status": "met" if ok else "missed", "actual": actual, "target": spec["threshold"], "label": spec["label"]}

    rdim = report["room_dimensions"].get("mean_dim_abs_rel")
    ceil_err = report["room_dimensions"].get("ceiling_height_abs_rel")
    fdim = report["objects"].get("mean_dim_abs_rel")
    op_ov = report["openings"].get("overall") or {}
    crit = report["collisions_and_nav"]["critical_geometry_errors"]

    _check("room_dim_abs_rel_max", rdim)
    _check("ceiling_height_abs_rel_max", ceil_err)
    _check("furniture_dim_abs_rel_max", fdim)
    _check("opening_precision_min", op_ov.get("precision"))
    _check("opening_recall_min", op_ov.get("recall"))
    _check("critical_geometry_errors_max", crit)
    return checks


def evaluate_scene(
    manifest: dict[str, Any],
    *,
    scene_id: str | None = None,
    ground_truth: dict[str, Any] | None = None,
    dataset_split: str = "unspecified",
    evaluation_kind: str = "unspecified",
    expected_mode: str | None = None,
    runtime_seconds: float | None = None,
    peak_memory_bytes: int | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate a single reconstructed manifest against optional independent ground truth."""
    if dataset_split not in VALID_SPLITS:
        raise ValueError(f"Unsupported dataset_split: {dataset_split!r}")
    if evaluation_kind not in VALID_EVALUATION_KINDS:
        raise ValueError(f"Unsupported evaluation_kind: {evaluation_kind!r}")

    detected_mode = classify_reconstruction_mode(manifest)
    if expected_mode is not None:
        if expected_mode not in VALID_MODES:
            raise ValueError(f"Unsupported expected_mode: {expected_mode!r}")
        if expected_mode == MODE_A_AUTOMATIC and detected_mode != MODE_A_AUTOMATIC:
            raise ValueError(
                f"Refusing to evaluate {detected_mode!r} manifest as Mode A (Automatic). "
                "Measurement-corrected results must never be reported as automatic AI accuracy."
            )

    gt = ground_truth or {}
    report: dict[str, Any] = {
        "scene_id": scene_id or manifest.get("room_id", "unknown"),
        "reconstruction_mode": detected_mode,
        "dataset_split": dataset_split,
        "evaluation_kind": evaluation_kind,
        "calibration_source": manifest.get("calibration_source"),
        "scale_meters_per_unit": manifest.get("scale_meters_per_unit"),
        "room_dimensions": room_dimension_errors(manifest, gt.get("room"), gt_polygon_xz=gt.get("floor_polygon_xz")),
        "boundary": boundary_accuracy(manifest["floor"]["polygon_xz"], gt.get("floor_polygon_xz")),
        "openings": opening_detection_metrics(manifest, gt.get("openings")),
        "objects": object_metrics(manifest, gt.get("objects")),
        "collisions_and_nav": collision_and_navigation_metrics(manifest),
        "performance": {
            "runtime_seconds": round(float(runtime_seconds), 4) if runtime_seconds is not None else None,
            "peak_memory_bytes": int(peak_memory_bytes) if peak_memory_bytes is not None else None,
        },
        "scale_uncertainty": (manifest.get("reconstruction_meta") or {}).get("scale_uncertainty"),
        "metadata": dict(metadata or {}),
    }
    report["targets"] = _evaluate_targets(report)
    return report


def _stats_or_none(vals: list[float | None]) -> dict[str, float] | None:
    clean = [float(v) for v in vals if v is not None and math.isfinite(float(v))]
    if not clean:
        return None
    arr = np.array(clean, dtype=np.float64)
    return {
        "mean": round(float(np.mean(arr)), 5),
        "median": round(float(np.median(arr)), 5),
        "p90": round(float(np.percentile(arr, 90)), 5),
        "max": round(float(np.max(arr)), 5),
    }


def _mean_or_none(vals: list[float | None]) -> float | None:
    clean = [float(v) for v in vals if v is not None and math.isfinite(float(v))]
    return round(float(np.mean(clean)), 5) if clean else None


def _group_breakdown(items: list[dict[str, Any]], meta_key: str) -> dict[str, dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for x in items:
        k = str((x.get("metadata") or {}).get(meta_key) or "unspecified")
        groups.setdefault(k, []).append(x)
    if len(groups) == 1 and "unspecified" in groups:
        return {}
    return {
        k: {
            "count": len(v),
            "room_dim_abs_rel": _stats_or_none([i["room_dimensions"].get("mean_dim_abs_rel") for i in v]),
            "boundary_iou": _stats_or_none([i["boundary"].get("iou") for i in v]),
            "opening_f1": _stats_or_none([(i["openings"].get("overall") or {}).get("f1") for i in v]),
            "object_dim_abs_rel": _stats_or_none([i["objects"].get("mean_dim_abs_rel") for i in v]),
        }
        for k, v in sorted(groups.items())
    }


def aggregate_reports(reports: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate evaluation reports strictly segregated by `(mode, dataset_split)`.

    If multiple `evaluation_kind` values exist inside the same `(mode, split)`,
    they are kept in separate keys so cached, synthetic, and real video results
    are never blended into one score.
    """
    buckets: dict[str, list[dict[str, Any]]] = {}
    kinds_all = {r.get("evaluation_kind", "unspecified") for r in reports}
    include_kind = len(kinds_all) > 1
    for r in reports:
        mode = r["reconstruction_mode"]
        split = r["dataset_split"]
        kind = r.get("evaluation_kind", "unspecified")
        if mode not in VALID_MODES:
            raise ValueError(f"Unknown mode in report: {mode!r}")
        key = f"{mode}__{split}__{kind}" if include_kind else f"{mode}__{split}"
        buckets.setdefault(key, []).append(r)

    summary: dict[str, Any] = {}
    for key, items in sorted(buckets.items()):
        mode = items[0]["reconstruction_mode"]
        split = items[0]["dataset_split"]
        kind = items[0].get("evaluation_kind", "unspecified")
        room_dims = [x["room_dimensions"].get("mean_dim_abs_rel") for x in items]
        failures = sum(
            1 for x in items
            if x["collisions_and_nav"]["critical_geometry_errors"] > 0
            or ((x["room_dimensions"].get("mean_dim_abs_rel") or 0.0) > 0.15)
            or ((x["boundary"].get("iou") if x["boundary"].get("iou") is not None else 1.0) < 0.70)
        )
        summary[key] = {
            "reconstruction_mode": mode,
            "dataset_split": split,
            "evaluation_kind": kind,
            "scene_count": len(items),
            "failure_count": failures,
            "failure_rate": round(failures / max(1, len(items)), 4),
            "room_dim_abs_rel_stats": _stats_or_none(room_dims),
            "area_abs_rel_stats": _stats_or_none([x["room_dimensions"].get("area_abs_rel") for x in items]),
            "object_dim_abs_rel_stats": _stats_or_none([x["objects"].get("mean_dim_abs_rel") for x in items]),
            "boundary_iou_stats": _stats_or_none([x["boundary"].get("iou") for x in items]),
            "mean_room_dim_abs_rel": _mean_or_none(room_dims),
            "mean_ceiling_height_abs_rel": _mean_or_none([x["room_dimensions"].get("ceiling_height_abs_rel") for x in items]),
            "mean_area_abs_rel": _mean_or_none([x["room_dimensions"].get("area_abs_rel") for x in items]),
            "mean_boundary_iou": _mean_or_none([x["boundary"].get("iou") for x in items]),
            "mean_boundary_chamfer_m": _mean_or_none([x["boundary"].get("chamfer_distance_m") for x in items]),
            "mean_opening_precision": _mean_or_none([(x["openings"].get("overall") or {}).get("precision") for x in items]),
            "mean_opening_recall": _mean_or_none([(x["openings"].get("overall") or {}).get("recall") for x in items]),
            "mean_object_dim_abs_rel": _mean_or_none([x["objects"].get("mean_dim_abs_rel") for x in items]),
            "mean_object_placement_err_m": _mean_or_none([x["objects"].get("mean_placement_err_m") for x in items]),
            "mean_object_exact_cls_acc": _mean_or_none([x["objects"].get("exact_classification_accuracy") for x in items]),
            "mean_object_compat_cls_acc": _mean_or_none([x["objects"].get("compatible_classification_accuracy") for x in items]),
            "total_critical_geometry_errors": sum(x["collisions_and_nav"]["critical_geometry_errors"] for x in items),
            "total_physically_obstructed_doors": sum(len(x["collisions_and_nav"]["physically_obstructed_doors"]) for x in items),
            "total_duplicate_pairs": sum(x["collisions_and_nav"]["suspected_duplicate_pairs"] for x in items),
            "mean_runtime_seconds": _mean_or_none([x["performance"].get("runtime_seconds") for x in items]),
            "by_archetype": _group_breakdown(items, "archetype"),
            "by_room_size": _group_breakdown(items, "room_size_bucket"),
            "by_capture_quality": _group_breakdown(items, "capture_quality"),
        }

    return {
        "bucket_count": len(summary),
        "strict_mode_separation": True,
        "buckets": summary,
        "modes_present": sorted({r["reconstruction_mode"] for r in reports}),
        "evaluation_kinds_present": sorted(kinds_all),
    }

"""Independent boundary hypothesis generation & scoring (Engine V2.6.4).

Avoids circular reasoning: NEVER uses wall-snapped furniture positions to score
or validate whether a wall exists! Evaluates candidate floor polygons solely
against raw boundary diagnostics (occupancy, floor fraction, ray support),
camera trajectory free-space contradictions, wall complexity, and area.
"""
from __future__ import annotations

import math
from typing import Any

import shapely.geometry as sg
from shapely.ops import unary_union


def _poly_ccw_list(poly: sg.Polygon) -> list[list[float]]:
    coords = list(poly.exterior.coords)[:-1]
    signed = sum(coords[i][0] * coords[(i + 1) % len(coords)][1] - coords[(i + 1) % len(coords)][0] * coords[i][1] for i in range(len(coords)))
    if signed < 0:
        coords = list(reversed(coords))
    return [[round(float(x), 3), round(float(z), 3)] for x, z in coords]


def _score_hypothesis(
    name: str,
    poly: sg.Polygon,
    cells: list[dict[str, Any]],
    cam_centers_xz: list[tuple[float, float]],
    *,
    raw_description: str,
) -> dict[str, Any]:
    if poly.is_empty or poly.area < 1.0:
        return {"hypothesis": name, "valid": False, "total_score": -999.0, "reason": "empty_or_tiny"}
    if not poly.is_valid:
        poly = poly.buffer(0)
    area = float(poly.area)
    n_verts = max(0, len(list(poly.exterior.coords)) - 1)

    # 1. Camera free-space containment (inlier cameras must sit inside polygon!)
    cams_inside = sum(1 for (cx, cz) in cam_centers_xz if poly.buffer(0.05).contains(sg.Point(cx, cz)))
    cams_outside = len(cam_centers_xz) - cams_inside
    cam_frac = cams_inside / max(1, len(cam_centers_xz))

    # 2. Independent cell-occupancy support vs unsupported extrapolated area
    occ_weighted_area = 0.0
    unsupported_area = 0.0
    missed_high_support_area = 0.0
    for c in cells:
        xa, za, xb, zb = [float(v) for v in c["bounds_xz"]]
        cp = sg.box(xa, za, xb, zb)
        c_area = float(cp.area)
        occ = float(c.get("occ_mean", 0.0))
        flr = float(c.get("floor_frac", 0.0))
        in_area = float(cp.intersection(poly).area)
        out_area = max(0.0, c_area - in_area)
        occ_weighted_area += in_area * occ
        if occ < 0.25 and flr < 0.12:
            unsupported_area += in_area
        if occ >= 0.55 and flr >= 0.25:
            missed_high_support_area += out_area

    mean_occ = occ_weighted_area / max(1e-6, area)
    unsupported_frac = unsupported_area / max(1e-6, area)
    missed_frac = missed_high_support_area / max(1e-6, area)

    # 3. Complexity penalty (prefer simpler 4-wall rectangle ONLY when evidence is equal)
    complexity_penalty = max(0, n_verts - 4) * 0.04

    total = (
        1.40 * mean_occ
        + 1.00 * cam_frac
        - 1.25 * unsupported_frac
        - 0.90 * missed_frac
        - 0.12 * cams_outside
        - complexity_penalty
    )
    return {
        "hypothesis": name,
        "valid": True,
        "description": raw_description,
        "wall_count": n_verts,
        "area_m2": round(area, 4),
        "cameras_inside": cams_inside,
        "cameras_outside": cams_outside,
        "mean_cell_occupancy": round(mean_occ, 4),
        "unsupported_area_m2": round(unsupported_area, 4),
        "unsupported_area_frac": round(unsupported_frac, 4),
        "missed_high_support_m2": round(missed_high_support_area, 4),
        "complexity_penalty": round(complexity_penalty, 4),
        "total_score": round(total, 4),
        "polygon_xz": _poly_ccw_list(poly),
    }


def evaluate_boundary_hypotheses(
    current_poly_xz: list[list[float]],
    boundary_diagnostics: dict[str, Any] | None,
    camera_centers_m: list[list[float]] | None,
) -> dict[str, Any]:
    """Generate and score alternative floor-plan hypotheses without circular furniture bias."""
    if len(current_poly_xz) < 3 or not isinstance(boundary_diagnostics, dict):
        return {"available": False, "hypotheses": [], "selected": "current_fitted"}
    cells = boundary_diagnostics.get("cells") or []
    outliers = set(boundary_diagnostics.get("camera_outliers") or [])
    inlier_cams = [
        (float(c[0]), float(c[2]))
        for i, c in enumerate(camera_centers_m or [])
        if i not in outliers and len(c) >= 3
    ]
    cur_poly = sg.Polygon(current_poly_xz)
    if not cur_poly.is_valid:
        cur_poly = cur_poly.buffer(0)

    candidates: list[tuple[str, sg.Polygon, str]] = [
        ("current_fitted", cur_poly, "Existing rectilinear polygon selected by V2.1+ occupancy consensus"),
    ]

    # Hypothesis 2: Bounding rectangle of current polygon
    bx0, bz0, bx1, bz1 = cur_poly.bounds
    candidates.append(("bounding_rect_4wall", sg.box(bx0, bz0, bx1, bz1), "Full axis-aligned 4-wall bounding envelope of current polygon"))

    # Hypothesis 3: Prune small zero-camera cells (<= 1.6 m2, occ < 0.50) to test recess/spur vs real alcove
    core_boxes = []
    cam_boxes = []
    for c in cells:
        if not str(c.get("status", "")).endswith("accepted"):
            continue
        xa, za, xb, zb = [float(v) for v in c["bounds_xz"]]
        box = sg.box(xa, za, xb, zb)
        n_cams = len(c.get("inlier_camera_indices") or [])
        area = float(c.get("area_m2", box.area))
        occ = float(c.get("occ_mean", 0.0))
        if n_cams > 0:
            cam_boxes.append(box)
        if not (n_cams == 0 and area <= 1.60 and occ < 0.50):
            core_boxes.append(box)
    if core_boxes:
        pruned = unary_union(core_boxes)
        if isinstance(pruned, sg.MultiPolygon):
            pruned = max(pruned.geoms, key=lambda g: g.area)
        pruned = pruned.simplify(0.01, preserve_topology=True)
        if isinstance(pruned, sg.Polygon) and abs(pruned.area - cur_poly.area) > 0.05:
            candidates.append(("pruned_small_zero_cam_recess", pruned, "Drops small camera-free edge cell(s) (<=1.6 m², occ<0.50)"))
    if cam_boxes:
        cb_union = unary_union(cam_boxes)
        if isinstance(cb_union, sg.Polygon) and abs(cb_union.area - cur_poly.area) > 0.05:
            candidates.append(("camera_cells_only", cb_union.simplify(0.01, preserve_topology=True), "Only cells physically entered by at least one inlier camera"))

    # Hypothesis 4: Include borderline adjacent-opening cells (tests hallway/alcove expansion)
    ext_boxes = [
        sg.box(*[float(v) for v in c["bounds_xz"]])
        for c in cells
        if str(c.get("status", "")).endswith("accepted") or (c.get("status") == "rejected_borderline_insufficient_evidence" and len(c.get("opening_inlier_frames") or []) >= 1)
    ]
    if ext_boxes:
        ext_u = unary_union(ext_boxes)
        if isinstance(ext_u, sg.MultiPolygon):
            ext_u = max(ext_u.geoms, key=lambda g: g.area)
        if isinstance(ext_u, sg.Polygon) and abs(ext_u.area - cur_poly.area) > 0.05:
            candidates.append(("expanded_opening_cells", ext_u.simplify(0.01, preserve_topology=True), "Adds rejected borderline cells containing architectural opening views"))

    scored = [
        _score_hypothesis(name, poly, cells, inlier_cams, raw_description=desc)
        for name, poly, desc in candidates
    ]
    scored.sort(key=lambda h: h.get("total_score", -999.0), reverse=True)
    best = scored[0] if scored else None
    cur_row = next((h for h in scored if h["hypothesis"] == "current_fitted"), None)
    return {
        "available": True,
        "circular_furniture_bias_excluded": True,
        "best_hypothesis": best["hypothesis"] if best else "current_fitted",
        "current_rank": (scored.index(cur_row) + 1) if cur_row in scored else None,
        "score_margin_vs_current": round((best["total_score"] - cur_row["total_score"]), 4) if (best and cur_row) else 0.0,
        "hypotheses": scored,
    }

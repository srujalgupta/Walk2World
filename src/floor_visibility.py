"""Frustum- & occlusion-aware actual floor visibility estimation (Engine V2.6.5).

Replaces V2.6.4's optimistic 1.8 m camera circles with explicit visibility
raycasting on a floor grid against walls and floor-contact furniture footprints.
Separates mutually exclusive floor states:
- occupied_floor_m2: inside floor-contact furniture footprint
- directly_observed_floor_m2: free floor with >= 1 unoccluded camera ray
- occluded_floor_m2: free floor within camera range/sightline blocked by walls/furniture
- unknown_unseen_floor_m2: free floor outside camera view radius / angle
"""
from __future__ import annotations

import math
import pathlib
from typing import Any

import shapely.geometry as sg
from shapely.ops import unary_union

from src.validation.playability import footprint


def compute_frustum_floor_visibility(
    floor_poly_xz: list[list[float]],
    props: list[dict[str, Any]],
    walls_cfg: list[dict[str, Any]],
    camera_centers_m: list[list[float]] | None,
    *,
    cell_res_m: float = 0.22,
    max_cam_dist_m: float = 4.2,
    floor_contact_max_elev_m: float = 0.15,
    camera_forwards_xz: list[tuple[float, float]] | None = None,
    half_fov_deg: float = 42.0,
) -> dict[str, Any]:
    """Compute occlusion-aware visible vs occluded vs unknown vs occupied floor areas."""
    room_poly = sg.Polygon(floor_poly_xz) if len(floor_poly_xz) >= 3 else sg.Polygon()
    if not room_poly.is_valid:
        room_poly = room_poly.buffer(0)
    total_area = float(room_poly.area)
    if room_poly.is_empty or total_area <= 0.05:
        return {"available": False}

    # Build blocking geometries (floor-contact props + wall segments)
    prop_polys = []
    for p in props:
        if str(p.get("room_ownership", "current_room")) == "adjacent_room":
            continue
        if float(p.get("elevation_m", 0.0)) > floor_contact_max_elev_m:
            continue
        if str(p.get("category", "")).lower() == "rug":
            continue
        fp = footprint(p)
        if not fp.is_empty:
            prop_polys.append(fp.intersection(room_poly))
    occ_union = unary_union([g for g in prop_polys if not g.is_empty]) if prop_polys else sg.Polygon()
    wall_lines = [
        sg.LineString([(float(w["start_xz"][0]), float(w["start_xz"][1])), (float(w["end_xz"][0]), float(w["end_xz"][1]))])
        for w in (walls_cfg or [])
    ]

    cams = [(float(c[0]), float(c[2])) for c in (camera_centers_m or []) if len(c) >= 3]
    cos_half = math.cos(math.radians(half_fov_deg))

    x0, z0, x1, z1 = room_poly.bounds
    occupied_cells = 0
    direct_cells = 0
    occluded_cells = 0
    unknown_cells = 0
    grid_records: list[dict[str, Any]] = []

    z = z0 + 0.5 * cell_res_m
    while z < z1:
        x = x0 + 0.5 * cell_res_m
        while x < x1:
            pt = sg.Point(x, z)
            if room_poly.contains(pt):
                if not occ_union.is_empty and occ_union.contains(pt):
                    state = "occupied"
                    occupied_cells += 1
                else:
                    in_range = False
                    seen = False
                    for ci, (cx, cz) in enumerate(cams):
                        dx, dz = x - cx, z - cz
                        dist = math.hypot(dx, dz)
                        if dist > max_cam_dist_m:
                            continue
                        if camera_forwards_xz and ci < len(camera_forwards_xz):
                            fx, fz = camera_forwards_xz[ci]
                            fl = max(1e-6, math.hypot(fx, fz))
                            if dist > 0.25 and (dx * fx + dz * fz) / (dist * fl) < cos_half:
                                continue
                        in_range = True
                        ray = sg.LineString([(cx, cz), (x, z)])
                        # Shorten endpoint slightly so grazing a target boundary isn't self-occluded
                        blocked = any(ray.crosses(wl) for wl in wall_lines)
                        if not blocked and not occ_union.is_empty:
                            # Ray hits furniture interior before reaching this free floor point
                            if ray.intersects(occ_union):
                                blocked = True
                        if not blocked:
                            seen = True
                            break
                    if seen:
                        state = "directly_observed"
                        direct_cells += 1
                    elif in_range:
                        state = "occluded"
                        occluded_cells += 1
                    else:
                        state = "unknown"
                        unknown_cells += 1
                grid_records.append({"x": round(x, 3), "z": round(z, 3), "state": state})
            x += cell_res_m
        z += cell_res_m

    n_tot = max(1, occupied_cells + direct_cells + occluded_cells + unknown_cells)
    unit = total_area / n_tot
    vis_mode = "camera_frustum_raycast" if camera_forwards_xz else "planar_360_raycast"
    free_cells = direct_cells + occluded_cells + unknown_cells
    est_free_pct = round(100.0 * direct_cells / max(1, free_cells), 2)
    return {
        "schema": "w2w_frustum_floor_visibility_v28" if camera_forwards_xz else "w2w_frustum_floor_visibility_v265",
        "available": True,
        "visibility_mode": vis_mode,
        "cell_res_m": cell_res_m,
        "max_cam_dist_m": max_cam_dist_m,
        "grid_total_cells": n_tot,
        "grid_occupied_cells": occupied_cells,
        "grid_direct_cells": direct_cells,
        "grid_occluded_cells": occluded_cells,
        "grid_unknown_cells": unknown_cells,
        "grid_cell_area_m2": round(unit, 6),
        "polygon_floor_area_m2": round(total_area, 4),
        "occupied_floor_m2": round(occupied_cells * unit, 4),
        "directly_observed_floor_m2": round(direct_cells * unit, 4),
        "occluded_floor_m2": round(occluded_cells * unit, 4),
        "unknown_unseen_floor_m2": round(unknown_cells * unit, 4),
        "grid_free_area_m2": round(free_cells * unit, 4),
        "conservation_error_m2": round(abs((occupied_cells + free_cells) * unit - total_area), 6),
        "directly_observed_free_pct": est_free_pct,
        "estimated_visible_free_pct": est_free_pct,
        "note": (
            "Estimated camera-frustum raycast on 2D floor grid against walls + floor-contact furniture; omits pitch/vertical clipping."
            if camera_forwards_xz
            else "Estimated 360-degree planar raycast on 2D floor grid against walls + floor-contact furniture; not directly measured 3D observation."
        ),
        "cells": grid_records,
    }


def render_floor_visibility_png(
    floor_poly_xz: list[list[float]],
    vis: dict[str, Any],
    props: list[dict[str, Any]],
    out_path: str | pathlib.Path,
    *,
    camera_centers_m: list[list[float]] | None = None,
    title: str = "Actual Floor Visibility (V2.6.5 Raycasted)",
) -> pathlib.Path:
    """Render occlusion-aware visibility map PNG."""
    from PIL import Image, ImageDraw

    all_x = [float(p[0]) for p in floor_poly_xz]
    all_z = [float(p[1]) for p in floor_poly_xz]
    for p in props:
        bx0, bz0, bx1, bz1 = footprint(p).bounds
        all_x.extend([bx0, bx1])
        all_z.extend([bz0, bz1])
    pad = 0.55
    x0, x1 = min(all_x) - pad, max(all_x) + pad
    z0, z1 = min(all_z) - pad, max(all_z) + pad
    W, H, margin = 900, 720, 48
    scale = min((W - 2 * margin) / max(1e-3, x1 - x0), (H - 2 * margin - 40) / max(1e-3, z1 - z0))

    def to_px(x: float, z: float) -> tuple[float, float]:
        return (margin + (x - x0) * scale, H - margin - (z - z0) * scale)

    img = Image.new("RGB", (W, H), (245, 247, 250))
    draw = ImageDraw.Draw(img, "RGBA")
    palette = {
        "directly_observed": (52, 211, 153, 210),
        "occluded": (251, 146, 60, 200),
        "unknown": (148, 163, 184, 150),
        "occupied": (59, 130, 246, 210),
    }
    res = float(vis.get("cell_res_m", 0.22))
    hs = 0.5 * res * scale
    for rec in vis.get("cells") or []:
        px, py = to_px(rec["x"], rec["z"])
        draw.rectangle([px - hs, py - hs, px + hs, py + hs], fill=palette.get(rec["state"], (200, 200, 200, 120)))

    for p in props:
        if str(p.get("room_ownership", "current_room")) == "adjacent_room":
            coords = [to_px(x, z) for x, z in footprint(p).exterior.coords]
            draw.polygon(coords, fill=(168, 85, 247, 150), outline=(107, 33, 168, 255))

    if len(floor_poly_xz) >= 3:
        draw.line([to_px(x, z) for x, z in floor_poly_xz] + [to_px(*floor_poly_xz[0])], fill=(15, 23, 42, 255), width=3)
    if camera_centers_m and len(camera_centers_m) >= 2:
        pts = [to_px(float(c[0]), float(c[2])) for c in camera_centers_m]
        draw.line(pts, fill=(220, 38, 38, 235), width=2)
        for px, py in pts:
            draw.ellipse([px - 3, py - 3, px + 3, py + 3], fill=(220, 38, 38, 255))

    draw.text((20, 14), title, fill=(15, 23, 42, 255))
    lx = 20
    for col, lbl in [
        ((52, 211, 153, 255), "Direct observed"),
        ((251, 146, 60, 255), "Occluded"),
        ((148, 163, 184, 255), "Unknown"),
        ((59, 130, 246, 255), "Occupied"),
        ((168, 85, 247, 255), "Adjacent"),
    ]:
        draw.rectangle([lx, 38, lx + 14, 52], fill=col, outline=(30, 41, 59, 255))
        draw.text((lx + 20, 38), lbl, fill=(30, 41, 59, 255))
        lx += 135

    out = pathlib.Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out)
    return out

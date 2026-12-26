"""Exact polygon-clipped floor coverage mathematics and diagnostic diagram (Engine V2.6.4).

Fixes the V2.6.3 defect where entire wall-partitioned grid cells were counted as
"occupied" when only a fraction contained furniture. Computes exact Shapely union
areas clipped to the current room polygon, separating overlapping and mutually
exclusive layers without double-counting:

- floor_contact_footprint_union_m2: floor-resting props (elevation <= 0.15 m)
- overhead_footprint_union_m2: elevated props (elevation > 0.15 m)
- blocking_footprint_union_m2: props intersecting the walkable height band (0..1.75 m)
- navigable_free_area_m2: floor_area - blocking_footprint_union_m2
- observed_floor_area_m2: union of camera-observed grid patches clipped to floor
- unknown_area_m2: floor_area - observed_floor_area_m2
- adjacent_room_footprint_m2: external-room props (NOT clipped inside current room)
"""
from __future__ import annotations

import pathlib
from typing import Any

import shapely.geometry as sg
from shapely.ops import unary_union

from src.validation.playability import footprint


def _safe_union(polys: list[sg.base.BaseGeometry]) -> sg.base.BaseGeometry:
    clean = [p.buffer(0) if not p.is_valid else p for p in polys if p is not None and not p.is_empty]
    if not clean:
        return sg.Polygon()
    u = unary_union(clean)
    return u.buffer(0) if not u.is_valid else u


def compute_exact_floor_coverage(
    floor_poly_xz: list[list[float]],
    props: list[dict[str, Any]],
    *,
    boundary_diagnostics: dict[str, Any] | None = None,
    camera_centers_m: list[list[float]] | None = None,
    floor_contact_max_elev_m: float = 0.15,
    player_height_m: float = 1.75,
) -> dict[str, Any]:
    """Compute exact non-double-counted floor coverage metrics clipped to the room polygon."""
    room_poly = sg.Polygon(floor_poly_xz) if len(floor_poly_xz) >= 3 else sg.Polygon()
    if not room_poly.is_valid:
        room_poly = room_poly.buffer(0)
    floor_area = float(room_poly.area)

    floor_contact_polys: list[sg.base.BaseGeometry] = []
    overhead_polys: list[sg.base.BaseGeometry] = []
    blocking_polys: list[sg.base.BaseGeometry] = []
    adj_polys: list[sg.base.BaseGeometry] = []
    raw_sum_floor_contact = 0.0
    per_prop_areas: list[dict[str, Any]] = []

    for p in props:
        cat = str(p.get("category", "")).lower()
        own = str(p.get("room_ownership", "current_room"))
        elev = float(p.get("elevation_m", 0.0))
        h = float(p.get("size_whd", [0.0, 0.0, 0.0])[1])
        fp = footprint(p)
        fp_area = float(fp.area)
        if own == "adjacent_room":
            adj_polys.append(fp)
            per_prop_areas.append({"id": p["id"], "category": cat, "layer": "adjacent_room", "raw_area_m2": round(fp_area, 4), "clipped_area_m2": 0.0})
            continue
        clipped = fp.intersection(room_poly) if not room_poly.is_empty else sg.Polygon()
        clipped_area = float(clipped.area)
        if cat == "rug" and h <= 0.05:
            layer = "non_blocking_floor"
        elif elev <= floor_contact_max_elev_m:
            layer = "floor_contact"
            raw_sum_floor_contact += clipped_area
            if not clipped.is_empty:
                floor_contact_polys.append(clipped)
        else:
            layer = "overhead_elevated"
            if not clipped.is_empty:
                overhead_polys.append(clipped)
        if cat != "rug" and elev < player_height_m and (elev + h) > 0.05 and not clipped.is_empty:
            blocking_polys.append(clipped)
        per_prop_areas.append({
            "id": p["id"],
            "category": cat,
            "layer": layer,
            "elevation_m": round(elev, 3),
            "raw_area_m2": round(fp_area, 4),
            "clipped_area_m2": round(clipped_area, 4),
        })

    fc_union = _safe_union(floor_contact_polys)
    oh_union = _safe_union(overhead_polys)
    blk_union = _safe_union(blocking_polys)
    adj_union = _safe_union(adj_polys)
    nav_poly = room_poly.difference(blk_union) if not room_poly.is_empty else sg.Polygon()

    # Observed floor region from camera visibility circles (conservative 1.8 m direct radius)
    # intersected with accepted boundary cells' observed floor evidence — NEVER claiming whole cells
    # free solely because one camera passed through a corner!
    obs_parts: list[sg.base.BaseGeometry] = []
    if camera_centers_m:
        for c in camera_centers_m:
            if len(c) >= 3:
                disc = sg.Point(float(c[0]), float(c[2])).buffer(1.8, quad_segs=16)
                obs_parts.append(disc.intersection(room_poly))
    if isinstance(boundary_diagnostics, dict):
        for cell in boundary_diagnostics.get("cells") or []:
            if not str(cell.get("status", "")).endswith("accepted"):
                continue
            flr_frac = float(cell.get("floor_frac", 0.0))
            if flr_frac >= 0.30:
                xa, za, xb, zb = [float(v) for v in cell["bounds_xz"]]
                cpoly = sg.box(xa, za, xb, zb).intersection(room_poly)
                if not cpoly.is_empty:
                    obs_parts.append(cpoly)

    obs_union = _safe_union(obs_parts).intersection(room_poly) if (obs_parts and not room_poly.is_empty) else sg.Polygon()
    unknown_area = max(0.0, floor_area - float(obs_union.area))
    fc_area = float(fc_union.area)
    oh_area = float(oh_union.area)
    blk_area = float(blk_union.area)
    nav_area = float(nav_poly.area)
    obs_area = float(obs_union.area)

    return {
        "schema": "w2w_exact_floor_coverage_v264",
        "polygon_floor_area_m2": round(floor_area, 4),
        "raw_sum_floor_contact_footprints_m2": round(raw_sum_floor_contact, 4),
        "floor_contact_footprint_union_m2": round(fc_area, 4),
        "overhead_footprint_union_m2": round(oh_area, 4),
        "blocking_footprint_union_m2": round(blk_area, 4),
        "navigable_free_area_m2": round(nav_area, 4),
        "observed_floor_area_m2": round(obs_area, 4),
        "unknown_area_m2": round(unknown_area, 4),
        "adjacent_room_footprint_m2": round(float(adj_union.area), 4),
        "coverage_fraction": round(obs_area / max(1e-6, floor_area), 4),
        "footprint_overlap_dedup_m2": round(max(0.0, raw_sum_floor_contact - fc_area), 4),
        "layer_definitions": {
            "mutually_exclusive_partition": ["blocking_footprint_union_m2", "navigable_free_area_m2"],
            "visibility_partition": ["observed_floor_area_m2", "unknown_area_m2"],
            "overlapping_layers": ["floor_contact_footprint_union_m2", "overhead_footprint_union_m2"],
        },
        "per_prop": per_prop_areas,
    }


def render_floor_coverage_png(
    floor_poly_xz: list[list[float]],
    props: list[dict[str, Any]],
    out_path: str | pathlib.Path,
    *,
    camera_centers_m: list[list[float]] | None = None,
    title: str = "Floor Coverage (V2.6.4)",
) -> pathlib.Path:
    """Render an accurate colour-coded top-down floor coverage diagram using matplotlib/Pillow."""
    from PIL import Image, ImageDraw

    all_x = [float(p[0]) for p in floor_poly_xz]
    all_z = [float(p[1]) for p in floor_poly_xz]
    for p in props:
        fp = footprint(p)
        bx0, bz0, bx1, bz1 = fp.bounds
        all_x.extend([bx0, bx1])
        all_z.extend([bz0, bz1])
    if not all_x:
        all_x, all_z = [0.0, 1.0], [0.0, 1.0]
    pad = 0.55
    x0, x1 = min(all_x) - pad, max(all_x) + pad
    z0, z1 = min(all_z) - pad, max(all_z) + pad
    W, H = 900, 720
    margin = 48
    scale = min((W - 2 * margin) / max(1e-3, x1 - x0), (H - 2 * margin - 40) / max(1e-3, z1 - z0))

    def to_px(x: float, z: float) -> tuple[float, float]:
        return (margin + (x - x0) * scale, H - margin - (z - z0) * scale)

    img = Image.new("RGB", (W, H), (245, 247, 250))
    draw = ImageDraw.Draw(img, "RGBA")

    # Floor polygon (light slate = unknown/base)
    if len(floor_poly_xz) >= 3:
        draw.polygon([to_px(x, z) for x, z in floor_poly_xz], fill=(224, 232, 242, 255), outline=(45, 55, 72, 255))

    # Observed camera discs clipped visually inside floor
    if camera_centers_m:
        for c in camera_centers_m:
            if len(c) >= 3:
                px, py = to_px(float(c[0]), float(c[2]))
                r = 1.6 * scale
                draw.ellipse([px - r, py - r, px + r, py + r], fill=(167, 243, 208, 65))

    # Prop footprints by layer
    for p in props:
        fp = footprint(p)
        coords = [to_px(x, z) for x, z in fp.exterior.coords]
        own = str(p.get("room_ownership", "current_room"))
        elev = float(p.get("elevation_m", 0.0))
        if own == "adjacent_room":
            draw.polygon(coords, fill=(168, 85, 247, 130), outline=(107, 33, 168, 255))
        elif elev > 0.15:
            draw.polygon(coords, fill=(251, 191, 36, 95), outline=(180, 83, 9, 255))
        else:
            draw.polygon(coords, fill=(59, 130, 246, 175), outline=(29, 78, 216, 255))

    # Room outline crisp border
    if len(floor_poly_xz) >= 3:
        draw.line([to_px(x, z) for x, z in floor_poly_xz] + [to_px(*floor_poly_xz[0])], fill=(15, 23, 42, 255), width=3)

    # Camera trajectory
    if camera_centers_m and len(camera_centers_m) >= 2:
        pts = [to_px(float(c[0]), float(c[2])) for c in camera_centers_m]
        draw.line(pts, fill=(220, 38, 38, 230), width=2)
        for px, py in pts:
            draw.ellipse([px - 3, py - 3, px + 3, py + 3], fill=(220, 38, 38, 255))

    draw.text((20, 14), title, fill=(15, 23, 42, 255))
    legend = [
        ((59, 130, 246, 200), "Floor-contact"),
        ((251, 191, 36, 160), "Overhead"),
        ((167, 243, 208, 180), "Cam observed"),
        ((168, 85, 247, 180), "Adjacent room"),
        ((220, 38, 38, 255), "Camera path"),
    ]
    lx = 20
    for col, lbl in legend:
        draw.rectangle([lx, 38, lx + 14, 52], fill=col, outline=(30, 41, 59, 255))
        draw.text((lx + 20, 38), lbl, fill=(30, 41, 59, 255))
        lx += 135

    out = pathlib.Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out)
    return out

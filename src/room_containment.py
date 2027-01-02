"""Room containment, wall penetration & doorway obstruction audit (Engine V2.8.1).

Strictly distinguishes:
- Current-room props protruding outside the concave room polygon / through solid walls.
- Legitimate ``adjacent_room`` props (preserved outside their parent wall, zero penalty!).
- Thin wall-mounted items (e.g. split AC, mirror, flatscreen monitor).
- Doorway-sweep / threshold obstructions.
"""
from __future__ import annotations

import math
from typing import Any

from shapely.geometry import LineString, Point, Polygon

from src.validation.playability import footprint


def audit_room_containment(
    floor_poly_xz: list[list[float]],
    walls_cfg: list[dict[str, Any]],
    props: list[dict[str, Any]],
    *,
    wall_thickness_default_m: float = 0.14,
    penetration_tol_m: float = 0.025,
) -> dict[str, Any]:
    """Compute exact outside-room area/volume, wall penetration depth & door obstructions."""
    poly = Polygon(floor_poly_xz) if len(floor_poly_xz) >= 3 else Polygon()
    if not poly.is_valid:
        poly = poly.buffer(0)
    if poly.is_empty:
        return {"available": False}

    # Build inner habitable polygon inset by half-wall thickness where applicable
    inset_poly = poly.buffer(-0.5 * wall_thickness_default_m, join_style=2)
    if inset_poly.is_empty or not inset_poly.is_valid:
        inset_poly = poly

    prop_rows: list[dict[str, Any]] = []
    penetrating: list[dict[str, Any]] = []
    door_obs: list[dict[str, Any]] = []
    total_outside_area = 0.0
    total_outside_vol = 0.0

    for p in props:
        pid = p["id"]
        own = str(p.get("room_ownership", "current_room"))
        cat = str(p.get("category", "")).lower()
        sub = str(p.get("semantic_subtype") or "")
        h = float(p["size_whd"][1])
        elev = float(p.get("elevation_m", 0.0))
        if own == "adjacent_room":
            prop_rows.append({
                "id": pid,
                "category": cat,
                "room_ownership": own,
                "status": "adjacent_room_excluded",
                "outside_area_m2": 0.0,
                "outside_volume_m3": 0.0,
                "max_wall_penetration_m": 0.0,
            })
            continue

        fp = footprint(p)
        outside = fp.difference(poly)
        out_area = float(outside.area)
        out_vol = out_area * h

        # Max penetration beyond inner face of ANY wall segment (using exterior polygon boundary)
        max_pen = 0.0
        if out_area > 1e-4:
            for c in outside.geoms if hasattr(outside, "geoms") else [outside]:
                if c.is_empty:
                    continue
                for vx, vz in c.exterior.coords:
                    d = float(poly.boundary.distance(Point(vx, vz)))
                    if d > max_pen:
                        max_pen = d
        # Also check penetration inside the half-wall band
        inset_out = fp.difference(inset_poly)
        if not inset_out.is_empty and max_pen == 0.0:
            for c in inset_out.geoms if hasattr(inset_out, "geoms") else [inset_out]:
                if c.is_empty:
                    continue
                for vx, vz in c.exterior.coords:
                    d = float(inset_poly.boundary.distance(Point(vx, vz)))
                    if d > max_pen:
                        max_pen = d

        is_thin_wall_mount = (sub in {"air_conditioner", "monitor"} or cat == "mirror") or elev >= 1.50
        status = "wall_penetration" if (max_pen > penetration_tol_m and out_area > 0.005 and not is_thin_wall_mount) else (
            "wall_flush_or_mounted" if (max_pen > 0.005 and is_thin_wall_mount) else "contained"
        )
        if status == "wall_penetration":
            total_outside_area += out_area
            total_outside_vol += out_vol
            penetrating.append({
                "id": pid,
                "category": cat,
                "outside_area_m2": round(out_area, 4),
                "outside_volume_m3": round(out_vol, 5),
                "max_wall_penetration_m": round(max_pen, 4),
            })

        prop_rows.append({
            "id": pid,
            "category": cat,
            "room_ownership": own,
            "status": status,
            "outside_area_m2": round(out_area, 4),
            "outside_volume_m3": round(out_vol, 5),
            "max_wall_penetration_m": round(max_pen, 4),
        })

    # Doorway threshold & sweep obstruction check
    for w in walls_cfg:
        ax, az = float(w["start_xz"][0]), float(w["start_xz"][1])
        bx, bz = float(w["end_xz"][0]), float(w["end_xz"][1])
        wlen = max(1e-4, math.hypot(bx - ax, bz - az))
        ux, uz = (bx - ax) / wlen, (bz - az) / wlen
        in_x, in_z = uz, -ux
        for op in w.get("openings", []) or []:
            if op.get("type") != "door":
                continue
            s0 = float(op["offset_m"])
            dw = float(op["width_m"])
            p0 = (ax + ux * s0, az + uz * s0)
            p1 = (ax + ux * (s0 + dw), az + uz * (s0 + dw))
            sweep = Polygon([
                p0,
                p1,
                (p1[0] + in_x * dw, p1[1] + in_z * dw),
                (p0[0] + in_x * dw, p0[1] + in_z * dw),
            ])
            blockers = []
            for p in props:
                if str(p.get("room_ownership", "current_room")) == "adjacent_room":
                    continue
                if float(p.get("elevation_m", 0.0)) >= 1.95:
                    continue
                ia = float(footprint(p).intersection(sweep).area)
                if ia > 0.01:
                    blockers.append({"prop_id": p["id"], "category": p.get("category"), "overlap_m2": round(ia, 4)})
            if blockers:
                door_obs.append({
                    "wall_id": w["id"],
                    "opening_id": op.get("id"),
                    "width_m": round(dw, 3),
                    "blockers": blockers,
                })

    return {
        "schema": "w2w_room_containment_v281",
        "available": True,
        "penetrating_prop_count": len(penetrating),
        "total_outside_area_m2": round(total_outside_area, 4),
        "total_outside_volume_m3": round(total_outside_vol, 5),
        "obstructed_door_count": len(door_obs),
        "penetrating_props": penetrating,
        "obstructed_doors": door_obs,
        "per_prop": prop_rows,
    }

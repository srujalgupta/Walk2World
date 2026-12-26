"""Pre-clamp room ownership reasoning & boundary-clamp tracing (Engine V2.6.1).

Evaluates every object's raw *pre-clamp* world footprint against the fitted room
polygon, camera positions, nearby doorways, and source-frame evidence so exterior /
adjacent-room objects are never silently dragged through walls into the main room.

Ownership states:
- ``current_room``: footprint center clearly inside the room polygon.
- ``shared_boundary``: footprint straddles a wall or sits right at a wall/portal edge.
- ``adjacent_room``: raw observed center lies clearly outside the fitted room polygon
  beyond wall tolerance (preserved at true world coordinates for multi-room V3.0).
- ``uncertain_ownership``: borderline distance or conflicting multi-view evidence.

Pure, deterministic, zero hardcoded room IDs or dimensions.
"""
from __future__ import annotations

import math
from typing import Any

from shapely.geometry import Point, Polygon

OWNERSHIP_CURRENT = "current_room"
OWNERSHIP_SHARED = "shared_boundary"
OWNERSHIP_ADJACENT = "adjacent_room"
OWNERSHIP_UNCERTAIN = "uncertain_ownership"

VALID_OWNERSHIP_STATES = (
    OWNERSHIP_CURRENT,
    OWNERSHIP_SHARED,
    OWNERSHIP_ADJACENT,
    OWNERSHIP_UNCERTAIN,
)


def _signed_distance_to_polygon(poly: Polygon, x: float, z: float) -> float:
    """Return signed distance (m): negative inside polygon, positive outside."""
    pt = Point(float(x), float(z))
    dist = float(poly.exterior.distance(pt))
    return -dist if poly.contains(pt) else dist


def _nearest_portal_distance(walls_cfg: list[dict[str, Any]], x: float, z: float) -> tuple[float | None, str | None]:
    best_d: float | None = None
    best_id: str | None = None
    for w in walls_cfg:
        wx0, wz0 = float(w["start_xz"][0]), float(w["start_xz"][1])
        wx1, wz1 = float(w["end_xz"][0]), float(w["end_xz"][1])
        wl = math.hypot(wx1 - wx0, wz1 - wz0)
        if wl < 1e-4:
            continue
        ux, uz = (wx1 - wx0) / wl, (wz1 - wz0) / wl
        for op in w.get("openings", []) or []:
            if op.get("type") != "door":
                continue
            s_mid = float(op["offset_m"]) + 0.5 * float(op["width_m"])
            ox, oz = wx0 + ux * s_mid, wz0 + uz * s_mid
            d = math.hypot(x - ox, z - oz)
            if best_d is None or d < best_d:
                best_d = d
                best_id = str(op.get("id", "door"))
    return best_d, best_id


def _nearest_wall_distance(walls_cfg: list[dict[str, Any]], x: float, z: float) -> tuple[float | None, str | None]:
    best_d: float | None = None
    best_id: str | None = None
    for w in walls_cfg:
        ax, az = float(w["start_xz"][0]), float(w["start_xz"][1])
        bx, bz = float(w["end_xz"][0]), float(w["end_xz"][1])
        abx, abz = bx - ax, bz - az
        denom = abx * abx + abz * abz
        if denom < 1e-8:
            continue
        t = max(0.0, min(1.0, ((x - ax) * abx + (z - az) * abz) / denom))
        px, pz = ax + t * abx, az + t * abz
        d = math.hypot(x - px, z - pz)
        if best_d is None or d < best_d:
            best_d = d
            best_id = str(w.get("id", "wall"))
    return best_d, best_id


def classify_prop_room_ownership(
    prop: dict[str, Any],
    floor_poly_xz: list[list[float]],
    walls_cfg: list[dict[str, Any]],
    camera_centers_m: list[list[float]] | list[tuple[float, ...]] | None = None,
    *,
    outside_adjacent_threshold_m: float = 0.40,
    boundary_band_m: float = 0.25,
) -> dict[str, Any]:
    """Classify a single prop's room ownership using its *pre-clamp* world center."""
    if len(floor_poly_xz) < 3:
        return {
            "state": OWNERSHIP_UNCERTAIN,
            "reason": "invalid_room_polygon",
            "signed_distance_m": None,
            "raw_center_xyz": list(prop.get("center_xyz", [0.0, 0.0, 0.0])),
        }

    poly = Polygon(floor_poly_xz)
    if not poly.is_valid:
        poly = poly.buffer(0)

    # Prefer raw pre-clamp center when recorded
    cx, cy, cz = [float(v) for v in (prop.get("pre_clamp_center_xyz") or prop["center_xyz"])]
    signed_dist = _signed_distance_to_polygon(poly, cx, cz)

    # Check source camera positions: were the frames observing this prop inside or outside the room?
    ev = prop.get("reconstruction_evidence") or {}
    frames = [int(f) for f in (ev.get("supporting_frames") or []) if isinstance(f, (int, float))]
    if not frames:
        frames = sorted({
            int(o["frame_index"])
            for o in (ev.get("observations") or [])
            if isinstance(o, dict) and o.get("frame_index") is not None
        })

    cams_inside = 0
    cams_outside = 0
    if camera_centers_m is not None and frames:
        for fi in frames:
            if 0 <= fi < len(camera_centers_m):
                cc = camera_centers_m[fi]
                cd = _signed_distance_to_polygon(poly, float(cc[0]), float(cc[2]))
                if cd <= 0.05:
                    cams_inside += 1
                else:
                    cams_outside += 1

    near_wall_d, near_wall_id = _nearest_wall_distance(walls_cfg, cx, cz)
    near_door_d, near_door_id = _nearest_portal_distance(walls_cfg, cx, cz)

    # Compute footprint overlap fraction with polygon using raw center
    w, _, d = [float(v) for v in prop["size_whd"]]
    yaw = math.radians(float(prop.get("yaw_deg", 0.0)))
    hx, hz = 0.5 * w, 0.5 * d
    cos_y, sin_y = math.cos(yaw), math.sin(yaw)
    corners = [
        (cx + sx * cos_y + sz * sin_y, cz - sx * sin_y + sz * cos_y)
        for sx, sz in ((-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz))
    ]
    fp = Polygon(corners)
    inside_frac = float(poly.intersection(fp).area / max(1e-6, fp.area))

    if signed_dist > outside_adjacent_threshold_m:
        state = OWNERSHIP_ADJACENT
        reason = f"raw_center_{signed_dist:.2f}m_outside_polygon"
        if cams_outside > 0:
            reason += f"_with_{cams_outside}_outside_obs_cams"
    elif signed_dist >= -boundary_band_m and 0.10 <= inside_frac <= 0.90:
        state = OWNERSHIP_SHARED
        reason = f"footprint_straddles_{near_wall_id or 'wall'}_inside_frac={inside_frac:.2f}"
    elif signed_dist > 0.0:
        if cams_outside > cams_inside:
            state = OWNERSHIP_ADJACENT
            reason = f"just_outside_polygon_{signed_dist:.2f}m_mostly_outside_cams"
        else:
            state = OWNERSHIP_UNCERTAIN
            reason = f"borderline_outside_polygon_{signed_dist:.2f}m"
    else:
        state = OWNERSHIP_CURRENT
        reason = "raw_center_inside_polygon"

    return {
        "state": state,
        "reason": reason,
        "signed_distance_m": round(signed_dist, 4),
        "raw_footprint_inside_frac": round(inside_frac, 4),
        "raw_center_xyz": [round(cx, 3), round(cy, 3), round(cz, 3)],
        "nearest_wall_id": near_wall_id,
        "nearest_wall_distance_m": round(near_wall_d, 3) if near_wall_d is not None else None,
        "nearest_door_id": near_door_id,
        "nearest_door_distance_m": round(near_door_d, 3) if near_door_d is not None else None,
        "supporting_frames": frames,
        "obs_cameras_inside": cams_inside,
        "obs_cameras_outside": cams_outside,
    }


def summarize_boundary_clamp_trace(trace_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize pre-clamp vs post-clamp displacements and room-ownership counts."""
    counts: dict[str, int] = {k: 0 for k in VALID_OWNERSHIP_STATES}
    large_shifts: list[dict[str, Any]] = []
    for row in trace_rows:
        st = row.get("ownership_state", OWNERSHIP_UNCERTAIN)
        counts[st] = counts.get(st, 0) + 1
        if float(row.get("clamp_shift_m", 0.0)) >= 0.25:
            large_shifts.append(row)
    return {
        "total_props": len(trace_rows),
        "ownership_counts": counts,
        "large_shifts_count": len(large_shifts),
        "max_clamp_shift_m": round(max((float(r.get("clamp_shift_m", 0.0)) for r in trace_rows), default=0.0), 4),
        "rows": trace_rows,
    }

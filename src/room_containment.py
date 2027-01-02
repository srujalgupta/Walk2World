"""Room containment, wall penetration, doorway accessibility & navigation audit (Engine V2.8.1 / V2.8.2).

Strictly separates:
- Current-room props protruding outside the concave room polygon / through solid walls.
- Legitimate ``adjacent_room`` props (preserved outside their parent wall, zero penalty!).
- Thin wall-mounted items (e.g. split AC, mirror, flatscreen monitor).
- **Confirmed** accepted door obstructions vs. **ambiguous** opening interferences vs.
  **rejected** opening interferences (Engine V2.8.2 fixes the V2.8.1 pre-demotion ordering bug!).
- Dual swing hypotheses (inward vs. opposite winding), passage width clearance,
  and room-polygon grid reachability (connected components & reachable free-space ratio).
"""
from __future__ import annotations

from collections import deque
import math
from typing import Any

from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from src.validation.playability import footprint


def _eval_opening_blockers(
    wall: dict[str, Any],
    op: dict[str, Any],
    floor_poly: Polygon,
    floor_prep: Any,
    prop_fps: list[tuple[dict[str, Any], Any, tuple[float, float, float, float]]],
    *,
    clearance_m: float = 0.01,
) -> dict[str, Any]:
    ax, az = float(wall["start_xz"][0]), float(wall["start_xz"][1])
    bx, bz = float(wall["end_xz"][0]), float(wall["end_xz"][1])
    wlen = max(1e-4, math.hypot(bx - ax, bz - az))
    ux, uz = (bx - ax) / wlen, (bz - az) / wlen
    n1 = (uz, -ux)
    n2 = (-uz, ux)
    s0 = float(op.get("offset_m", 0.0))
    dw = float(op.get("width_m", 0.0))
    p0 = (ax + ux * s0, az + uz * s0)
    p1 = (ax + ux * (s0 + dw), az + uz * (s0 + dw))
    mid = (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]))

    # Choose swing direction pointing into the room polygon as primary hypothesis
    probe_d = min(0.35, max(0.15, 0.4 * dw))
    in1 = floor_prep.contains(Point(mid[0] + n1[0] * probe_d, mid[1] + n1[1] * probe_d))
    in2 = floor_prep.contains(Point(mid[0] + n2[0] * probe_d, mid[1] + n2[1] * probe_d))
    if in1 and not in2:
        prim_n, alt_n, swing_status = n1, n2, "inward_confirmed"
    elif in2 and not in1:
        prim_n, alt_n, swing_status = n2, n1, "inward_confirmed"
    else:
        prim_n, alt_n, swing_status = n1, n2, "hinge_direction_uncertain"

    def _sweep_blockers(normal: tuple[float, float]) -> list[dict[str, Any]]:
        nx, nz = normal
        sweep = Polygon([
            p0,
            p1,
            (p1[0] + nx * dw, p1[1] + nz * dw),
            (p0[0] + nx * dw, p0[1] + nz * dw),
        ])
        sb = sweep.bounds
        out: list[dict[str, Any]] = []
        for p, fp, fb in prop_fps:
            # Fast AABB rejection before exact Shapely intersection
            if fb[2] <= sb[0] or fb[0] >= sb[2] or fb[3] <= sb[1] or fb[1] >= sb[3]:
                continue
            ia = float(fp.intersection(sweep).area)
            if ia > clearance_m:
                # Estimate lateral blockage along doorway width axis u
                proj = [((vx - p0[0]) * ux + (vz - p0[1]) * uz) for vx, vz in fp.exterior.coords]
                span_lo = max(0.0, min(proj))
                span_hi = min(dw, max(proj))
                blocked_w = max(0.0, span_hi - span_lo)
                out.append({
                    "prop_id": p["id"],
                    "category": p.get("category"),
                    "overlap_m2": round(ia, 4),
                    "blocked_width_est_m": round(blocked_w, 3),
                })
        return out

    prim_blockers = _sweep_blockers(prim_n)
    alt_blockers = _sweep_blockers(alt_n)
    blocked_span = min(dw, sum(b["blocked_width_est_m"] for b in prim_blockers))
    clear_w = max(0.0, dw - blocked_span)
    return {
        "wall_id": wall.get("id"),
        "opening_id": op.get("id"),
        "opening_type": op.get("type", "door"),
        "width_m": round(dw, 3),
        "swing_hypothesis_status": swing_status,
        "blockers": prim_blockers,
        "alternate_swing_blocker_count": len(alt_blockers),
        "clear_passage_width_est_m": round(clear_w, 3),
        "passage_passable_70cm": bool(clear_w >= 0.70),
    }


def _grid_reachability(
    floor_poly: Polygon,
    prop_fps: list[tuple[dict[str, Any], Any, tuple[float, float, float, float]]],
    *,
    cell_m: float = 0.18,
    min_agent_margin_m: float = 0.12,
) -> dict[str, Any]:
    """Compute walkable connected components & reachable free-space ratio."""
    x0, z0, x1, z1 = floor_poly.bounds
    nx = max(1, int(math.ceil((x1 - x0) / cell_m)))
    nz = max(1, int(math.ceil((z1 - z0) / cell_m)))
    if nx * nz > 12000:
        cell_m = math.sqrt((x1 - x0) * (z1 - z0) / 10000.0)
        nx = max(1, int(math.ceil((x1 - x0) / cell_m)))
        nz = max(1, int(math.ceil((z1 - z0) / cell_m)))

    floor_prep = prep(floor_poly.buffer(-0.04))
    obs_polys = [fp.buffer(min_agent_margin_m) for _, fp, _ in prop_fps]
    obs_bounds = [op.bounds for op in obs_polys]

    free = [[False] * nz for _ in range(nx)]
    total_free = 0
    for ix in range(nx):
        cx = x0 + (ix + 0.5) * cell_m
        for iz in range(nz):
            cz = z0 + (iz + 0.5) * cell_m
            pt = Point(cx, cz)
            if not floor_prep.contains(pt):
                continue
            blocked = False
            for op, ob in zip(obs_polys, obs_bounds):
                if ob[0] <= cx <= ob[2] and ob[1] <= cz <= ob[3] and op.contains(pt):
                    blocked = True
                    break
            if not blocked:
                free[ix][iz] = True
                total_free += 1

    if total_free == 0:
        return {
            "grid_cell_m": round(cell_m, 3),
            "walkable_area_est_m2": 0.0,
            "connected_regions": 0,
            "largest_region_area_m2": 0.0,
            "reachable_ratio": 0.0,
            "disconnected_area_m2": 0.0,
        }

    visited = [[False] * nz for _ in range(nx)]
    sizes: list[int] = []
    for ix in range(nx):
        for iz in range(nz):
            if not free[ix][iz] or visited[ix][iz]:
                continue
            q: deque[tuple[int, int]] = deque([(ix, iz)])
            visited[ix][iz] = True
            cnt = 0
            while q:
                ax, az = q.popleft()
                cnt += 1
                for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    bx, bz = ax + dx, az + dz
                    if 0 <= bx < nx and 0 <= bz < nz and free[bx][bz] and not visited[bx][bz]:
                        visited[bx][bz] = True
                        q.append((bx, bz))
            sizes.append(cnt)

    sizes.sort(reverse=True)
    cell_area = cell_m * cell_m
    largest = sizes[0] * cell_area
    total_area = total_free * cell_area
    return {
        "grid_cell_m": round(cell_m, 3),
        "walkable_area_est_m2": round(total_area, 3),
        "connected_regions": len(sizes),
        "largest_region_area_m2": round(largest, 3),
        "reachable_ratio": round(sizes[0] / total_free, 4),
        "disconnected_area_m2": round(total_area - largest, 3),
    }


def audit_room_containment(
    floor_poly_xz: list[list[float]],
    walls_cfg: list[dict[str, Any]],
    props: list[dict[str, Any]],
    *,
    wall_thickness_default_m: float = 0.14,
    penetration_tol_m: float = 0.025,
    ambiguous_openings: list[dict[str, Any]] | None = None,
    rejected_openings: list[dict[str, Any]] | None = None,
    compute_reachability: bool = False,
) -> dict[str, Any]:
    """Compute exact outside-room area/volume, wall penetration depth & separated doorway audits."""
    poly = Polygon(floor_poly_xz) if len(floor_poly_xz) >= 3 else Polygon()
    if not poly.is_valid:
        poly = poly.buffer(0)
    if poly.is_empty:
        return {"available": False}

    floor_prep = prep(poly)
    inset_poly = poly.buffer(-0.5 * wall_thickness_default_m, join_style=2)
    if inset_poly.is_empty or not inset_poly.is_valid:
        inset_poly = poly
    inset_prep = prep(inset_poly)

    prop_rows: list[dict[str, Any]] = []
    penetrating: list[dict[str, Any]] = []
    total_outside_area = 0.0
    total_outside_vol = 0.0
    active_fps: list[tuple[dict[str, Any], Polygon, tuple[float, float, float, float]]] = []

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
        if elev < 1.95:
            active_fps.append((p, fp, fp.bounds))

        # Fast-path: completely inside inset_poly -> zero penetration!
        if inset_prep.contains(fp):
            prop_rows.append({
                "id": pid,
                "category": cat,
                "room_ownership": own,
                "status": "contained",
                "outside_area_m2": 0.0,
                "outside_volume_m3": 0.0,
                "max_wall_penetration_m": 0.0,
            })
            continue

        if floor_prep.contains(fp):
            out_area = 0.0
            out_vol = 0.0
            max_pen = 0.0
        else:
            outside = fp.difference(poly)
            out_area = float(outside.area)
            out_vol = out_area * h
            max_pen = 0.0
            if out_area > 1e-4:
                for c in outside.geoms if hasattr(outside, "geoms") else [outside]:
                    if c.is_empty:
                        continue
                    for vx, vz in c.exterior.coords:
                        d = float(poly.boundary.distance(Point(vx, vz)))
                        if d > max_pen:
                            max_pen = d

        if max_pen == 0.0:
            inset_out = fp.difference(inset_poly)
            if not inset_out.is_empty:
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

    wall_by_id = {w["id"]: w for w in walls_cfg}

    # 1. CONFIRMED accepted doors ONLY (from post-demotion walls_cfg!)
    confirmed_obs: list[dict[str, Any]] = []
    confirmed_doors_evaluated: list[dict[str, Any]] = []
    for w in walls_cfg:
        for op in w.get("openings", []) or []:
            if op.get("type") != "door":
                continue
            ev = _eval_opening_blockers(w, op, poly, floor_prep, active_fps)
            confirmed_doors_evaluated.append(ev)
            if ev["blockers"]:
                confirmed_obs.append(ev)

    # 2. AMBIGUOUS opening interferences (strictly separated from confirmed doors!)
    ambiguous_interferences: list[dict[str, Any]] = []
    for item in ambiguous_openings or []:
        wid = item.get("wall_id")
        op = item.get("opening") or {}
        if wid in wall_by_id and op.get("type") == "door":
            ev = _eval_opening_blockers(wall_by_id[wid], op, poly, floor_prep, active_fps)
            ev["reason"] = item.get("reason")
            if ev["blockers"]:
                ambiguous_interferences.append(ev)

    # 3. REJECTED opening interferences (tracked separately, zero inflation of confirmed count!)
    rejected_interferences: list[dict[str, Any]] = []
    for item in rejected_openings or []:
        wid = item.get("wall_id")
        op = item.get("opening") or item
        if wid in wall_by_id and op.get("type") == "door" and "offset_m" in op and "width_m" in op:
            ev = _eval_opening_blockers(wall_by_id[wid], op, poly, floor_prep, active_fps)
            ev["reason"] = item.get("reason")
            if ev["blockers"]:
                rejected_interferences.append(ev)

    out = {
        "schema": "w2w_room_containment_v282" if (ambiguous_openings is not None or compute_reachability) else "w2w_room_containment_v281",
        "available": True,
        "penetrating_prop_count": len(penetrating),
        "total_outside_area_m2": round(total_outside_area, 4),
        "total_outside_volume_m3": round(total_outside_vol, 5),
        # Backward-compatible field now strictly reflects CONFIRMED accepted doors only!
        "obstructed_door_count": len(confirmed_obs),
        "confirmed_obstructed_door_count": len(confirmed_obs),
        "ambiguous_opening_interference_count": len(ambiguous_interferences),
        "rejected_opening_interference_count": len(rejected_interferences),
        "penetrating_props": penetrating,
        "obstructed_doors": confirmed_obs,
        "confirmed_doors_evaluated": confirmed_doors_evaluated,
        "ambiguous_opening_interferences": ambiguous_interferences,
        "rejected_opening_interferences": rejected_interferences,
        "per_prop": prop_rows,
    }
    if compute_reachability:
        out["navigation_reachability"] = _grid_reachability(poly, active_fps)
    return out

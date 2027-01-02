"""Connected multi-room house navigation builder & path validator (Engine V3.0 Alpha).

Builds a unified walkable grid/region graph across connected rooms and confirmed
traversable portals. Never deletes furniture merely to boost reachable area.

Guarantees:
- Blocks solid walls, large furniture colliders, outside reconstructed floors,
  closed doors (unless explicitly allowed), ambiguous openings, and disconnected
  rooms.
- Explicitly distinguishes:
  - largest connected walkable component
  - reachability from entrance
  - reachability from camera positions
  - reachability between confirmed portals
  - physically inaccessible pockets
"""
from __future__ import annotations

from collections import deque
import math
from typing import Any

from shapely import affinity
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep


def _prop_footprint(obj: dict[str, Any]) -> Polygon:
    cx, _, cz = obj["center_xyz"]
    w, _, d = obj["size_whd"]
    yaw = float(obj.get("yaw_deg", 0.0))
    p = Polygon([(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)])
    if abs(yaw) > 1e-4:
        p = affinity.rotate(p, -yaw, origin=(0, 0))
    return affinity.translate(p, float(cx), float(cz))


def _is_blocking_furniture(obj: dict[str, Any], *, head_clearance_m: float = 1.75) -> bool:
    elev = float(obj.get("elevation_m", max(0.0, float(obj["center_xyz"][1]) - 0.5 * float(obj["size_whd"][1]))))
    cat = str(obj.get("category", "")).lower()
    if cat in {"rug", "carpet", "mat", "mirror"}:
        return False
    if elev >= head_clearance_m:
        return False
    return True


def build_house_navigation(
    house_manifest: dict[str, Any],
    *,
    agent_radius_m: float = 0.24,
    head_clearance_m: float = 1.75,
    cell_m: float = 0.16,
    allow_closed_doors: bool = False,
    entrance_xyz: list[float] | None = None,
    wall_thickness_m: float = 0.14,
) -> dict[str, Any]:
    """Generate a validated multi-room navigation structure from a V3.0 Alpha house manifest."""
    rooms = house_manifest.get("rooms") or []
    if not rooms:
        return {
            "schema_version": "w2w_house_navigation_v3_alpha",
            "status": "disconnected",
            "is_fully_connected": False,
            "rooms": {},
            "portals": [],
            "components": [],
            "summary": {"walkable_area_m2": 0.0, "reachable_ratio_largest": 0.0},
        }

    room_polys: dict[str, Polygon] = {}
    room_ceil: dict[str, float] = {}
    for r in rooms:
        p = Polygon(r["floor_polygon_world_xz"])
        if not p.is_valid:
            p = p.buffer(0)
        room_polys[r["room_id"]] = p
        room_ceil[r["room_id"]] = float(r.get("ceiling_height_m", 2.65))

    # Build furniture obstacles from canonical global_objects (zero duplicate colliders!)
    obstacles: list[Polygon] = []
    for obj in house_manifest.get("global_objects") or []:
        if not _is_blocking_furniture(obj, head_clearance_m=head_clearance_m):
            continue
        fp = _prop_footprint(obj).buffer(agent_radius_m, join_style=2)
        if fp.is_valid and not fp.is_empty:
            obstacles.append(fp)

    # Confirm traversable doorway connectors (bridge through shared walls ONLY where confirmed!)
    open_portals: list[dict[str, Any]] = []
    portal_bridges: list[Polygon] = []
    for op in house_manifest.get("shared_openings") or []:
        kind = op.get("opening_kind", "hinged_door")
        status = op.get("status", "")
        is_confirmed = (status == "confirmed_shared") and bool(op.get("room_b"))
        can_pass = is_confirmed and (bool(op.get("traversable")) or (allow_closed_doors and kind == "closed_door"))
        w = float(op.get("width_m", 0.85))
        h = float(op.get("height_m", 2.05))
        clearance_ok = (w >= 2.0 * agent_radius_m + 0.08) and (h >= head_clearance_m)
        rec = {
            "portal_id": op["portal_id"],
            "room_a": op["room_a"],
            "room_b": op.get("room_b"),
            "center_xz": list(op["center_xz"]),
            "normal_xz": list(op["normal_xz"]),
            "width_m": w,
            "height_m": h,
            "opening_kind": kind,
            "status": status,
            "passable": bool(can_pass and clearance_ok),
            "blocked_reason": None if (can_pass and clearance_ok) else (
                "not_confirmed_portal" if not is_confirmed else (
                    "closed_door" if (kind == "closed_door" and not allow_closed_doors) else (
                        "insufficient_clearance" if not clearance_ok else "non_traversable"
                    )
                )
            ),
        }
        open_portals.append(rec)
        if rec["passable"]:
            cx, cz = float(op["center_xz"][0]), float(op["center_xz"][1])
            nx, nz = float(op["normal_xz"][0]), float(op["normal_xz"][1])
            nlen = math.hypot(nx, nz) or 1.0
            nx, nz = nx / nlen, nz / nlen
            tx, tz = -nz, nx
            # Corridor punch bridge spanning wall thickness + agent margin into both rooms
            half_len = 0.5 * wall_thickness_m + agent_radius_m + 0.25
            half_w = max(0.06, 0.5 * w - agent_radius_m * 0.55)
            bridge = Polygon([
                (cx - nx * half_len - tx * half_w, cz - nz * half_len - tz * half_w),
                (cx + nx * half_len - tx * half_w, cz + nz * half_len - tz * half_w),
                (cx + nx * half_len + tx * half_w, cz + nz * half_len + tz * half_w),
                (cx - nx * half_len + tx * half_w, cz - nz * half_len + tz * half_w),
            ])
            portal_bridges.append(bridge)

    # Walkable domain = union of inset room floors (solid walls respected!) + confirmed portal bridges
    inset_rooms = []
    for rid, p in room_polys.items():
        if room_ceil[rid] < head_clearance_m:
            continue
        ip = p.buffer(-max(0.04, agent_radius_m * 0.55), join_style=2)
        if not ip.is_empty and ip.is_valid:
            inset_rooms.append(ip)
    if not inset_rooms:
        return {
            "schema_version": "w2w_house_navigation_v3_alpha",
            "status": "disconnected",
            "is_fully_connected": False,
            "rooms": {},
            "portals": open_portals,
            "components": [],
            "summary": {"walkable_area_m2": 0.0, "reachable_ratio_largest": 0.0},
        }

    walk_domain = unary_union([*inset_rooms, *portal_bridges])
    if not walk_domain.is_valid:
        walk_domain = walk_domain.buffer(0)

    # Rasterize connected walkable cells across the full house domain
    minx, minz, maxx, maxz = walk_domain.bounds
    nx = max(1, int(math.ceil((maxx - minx) / cell_m)))
    nz = max(1, int(math.ceil((maxz - minz) / cell_m)))
    if nx * nz > 18000:
        cell_m = math.sqrt((maxx - minx) * (maxz - minz) / 15000.0)
        nx = max(1, int(math.ceil((maxx - minx) / cell_m)))
        nz = max(1, int(math.ceil((maxz - minz) / cell_m)))

    dom_prep = prep(walk_domain)
    obs_union = unary_union(obstacles) if obstacles else None
    obs_prep = prep(obs_union) if obs_union is not None and not obs_union.is_empty else None
    # Note: wall-crossing check uses segments between neighbor cells that aren't inside portal bridges
    bridge_union = unary_union(portal_bridges) if portal_bridges else None
    bridge_prep = prep(bridge_union) if bridge_union is not None and not bridge_union.is_empty else None

    free = [[False] * nz for _ in range(nx)]
    cell_room: list[list[str | None]] = [[None] * nz for _ in range(nx)]
    r_preps = {rid: prep(p) for rid, p in room_polys.items()}
    total_free = 0

    for ix in range(nx):
        cx = minx + (ix + 0.5) * cell_m
        for iz in range(nz):
            cz = minz + (iz + 0.5) * cell_m
            pt = Point(cx, cz)
            if not dom_prep.contains(pt):
                continue
            if obs_prep is not None and obs_prep.contains(pt):
                continue
            free[ix][iz] = True
            total_free += 1
            for rid, rp in r_preps.items():
                if rp.contains(pt):
                    cell_room[ix][iz] = rid
                    break

    def _can_step(ax: int, az: int, bx: int, bz: int) -> bool:
        ra, rb = cell_room[ax][az], cell_room[bx][bz]
        if ra is not None and rb is not None and ra != rb:
            # Crossing between two rooms MUST pass through a confirmed passable portal bridge!
            if bridge_prep is None:
                return False
            mx = minx + (0.5 * (ax + bx) + 0.5) * cell_m
            mz = minz + (0.5 * (az + bz) + 0.5) * cell_m
            return bool(bridge_prep.contains(Point(mx, mz)))
        return True

    comp_id_grid = [[-1] * nz for _ in range(nx)]
    comp_sizes: list[int] = []
    comp_rooms: list[set[str]] = []

    for ix in range(nx):
        for iz in range(nz):
            if not free[ix][iz] or comp_id_grid[ix][iz] >= 0:
                continue
            cid = len(comp_sizes)
            q: deque[tuple[int, int]] = deque([(ix, iz)])
            comp_id_grid[ix][iz] = cid
            cnt = 0
            rset: set[str] = set()
            while q:
                ax, az = q.popleft()
                cnt += 1
                if cell_room[ax][az]:
                    rset.add(cell_room[ax][az])
                for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    bx, bz = ax + dx, az + dz
                    if 0 <= bx < nx and 0 <= bz < nz and free[bx][bz] and comp_id_grid[bx][bz] < 0 and _can_step(ax, az, bx, bz):
                        comp_id_grid[bx][bz] = cid
                        q.append((bx, bz))
            comp_sizes.append(cnt)
            comp_rooms.append(rset)

    cell_area = cell_m * cell_m
    order = sorted(range(len(comp_sizes)), key=lambda i: (-comp_sizes[i], i))
    remap = {old: new for new, old in enumerate(order)}
    components = [
        {
            "component_id": f"nav_comp_{new_i}",
            "area_m2": round(comp_sizes[old_i] * cell_area, 3),
            "cell_count": comp_sizes[old_i],
            "rooms": sorted(comp_rooms[old_i]),
        }
        for new_i, old_i in enumerate(order)
    ]

    def _cell_of(x: float, z: float) -> tuple[int, int] | None:
        ix = int(math.floor((x - minx) / cell_m))
        iz = int(math.floor((z - minz) / cell_m))
        if 0 <= ix < nx and 0 <= iz < nz and free[ix][iz]:
            return (ix, iz)
        # Search 1-cell ring around target point
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                bx, bz = ix + dx, iz + dz
                if 0 <= bx < nx and 0 <= bz < nz and free[bx][bz]:
                    return (bx, bz)
        return None

    # Reachability from entrance
    entrance_comp: int | None = None
    if entrance_xyz is not None:
        ec = _cell_of(float(entrance_xyz[0]), float(entrance_xyz[2]))
        if ec is not None:
            entrance_comp = remap[comp_id_grid[ec[0]][ec[1]]]

    # Reachability from camera positions
    cam_comps: set[int] = set()
    for cam in house_manifest.get("global_camera_poses") or []:
        cc = _cell_of(float(cam["position_xyz"][0]), float(cam["position_xyz"][2]))
        if cc is not None:
            cam_comps.add(remap[comp_id_grid[cc[0]][cc[1]]])

    # Portal-to-portal reachability
    portal_comps: dict[str, int | None] = {}
    for op in open_portals:
        pc = _cell_of(float(op["center_xz"][0]), float(op["center_xz"][1]))
        portal_comps[op["portal_id"]] = remap[comp_id_grid[pc[0]][pc[1]]] if pc is not None else None
        op["nav_component_id"] = f"nav_comp_{portal_comps[op['portal_id']]}" if portal_comps[op["portal_id"]] is not None else None

    # Per-room summary
    per_room: dict[str, dict[str, Any]] = {}
    for rid in sorted(room_polys):
        rcells = 0
        rc_counts: dict[int, int] = {}
        for ix in range(nx):
            for iz in range(nz):
                if cell_room[ix][iz] == rid and free[ix][iz]:
                    rcells += 1
                    ncid = remap[comp_id_grid[ix][iz]]
                    rc_counts[ncid] = rc_counts.get(ncid, 0) + 1
        largest_in_room = max(rc_counts.values()) if rc_counts else 0
        per_room[rid] = {
            "walkable_area_m2": round(rcells * cell_area, 3),
            "connected_regions": len(rc_counts),
            "reachable_ratio": round(largest_in_room / max(1, rcells), 4) if rcells else 0.0,
            "component_ids": sorted(f"nav_comp_{k}" for k in rc_counts),
        }

    largest_cells = comp_sizes[order[0]] if order else 0
    largest_ratio = round(largest_cells / max(1, total_free), 4) if total_free else 0.0
    entrance_ratio = (
        round(components[entrance_comp]["cell_count"] / max(1, total_free), 4)
        if entrance_comp is not None and total_free
        else None
    )
    all_rooms_in_main = set(room_polys).issubset(set(components[0]["rooms"])) if components else False
    status = (
        "navigable" if (all_rooms_in_main and largest_ratio >= 0.90)
        else ("partially_navigable" if largest_cells > 0 else "disconnected")
    )

    return {
        "schema_version": "w2w_house_navigation_v3_alpha",
        "status": status,
        "is_fully_connected": bool(all_rooms_in_main and len(components) == 1),
        "agent_radius_m": agent_radius_m,
        "head_clearance_m": head_clearance_m,
        "cell_m": round(cell_m, 4),
        "bounds_xz": [round(minx, 4), round(minz, 4), round(maxx, 4), round(maxz, 4)],
        "grid_shape": [nx, nz],
        "components": components,
        "rooms": per_room,
        "portals": open_portals,
        "summary": {
            "walkable_area_m2": round(total_free * cell_area, 3),
            "largest_component_area_m2": round(largest_cells * cell_area, 3),
            "reachable_ratio_largest": largest_ratio,
            "reachable_ratio_from_entrance": entrance_ratio,
            "camera_reachable_component_count": len(cam_comps),
            "disconnected_area_m2": round((total_free - largest_cells) * cell_area, 3),
            "component_count": len(components),
            "passable_portal_count": sum(1 for p in open_portals if p["passable"]),
            "room_count_in_largest_component": len(components[0]["rooms"]) if components else 0,
        },
        # Compact walkability mask (row-major x then z, '.' blocked, '0'..'9' component) for fast path queries
        "grid_mask": [
            "".join("." if comp_id_grid[ix][iz] < 0 else str(min(9, remap[comp_id_grid[ix][iz]])) for iz in range(nz))
            for ix in range(nx)
        ],
    }


def query_navigation_path(
    nav_data: dict[str, Any],
    start_xz: tuple[float, float],
    goal_xz: tuple[float, float],
) -> dict[str, Any]:
    """Check whether a collision-free path exists between two XZ points inside the nav grid."""
    grid = nav_data.get("grid_mask") or []
    if not grid:
        return {"reachable": False, "reason": "empty_nav_grid", "path_xz": []}
    nx, nz = nav_data["grid_shape"]
    minx, minz, _, _ = nav_data["bounds_xz"]
    cell = float(nav_data["cell_m"])

    def _to_cell(x: float, z: float) -> tuple[int, int] | None:
        ix = int(math.floor((x - minx) / cell))
        iz = int(math.floor((z - minz) / cell))
        if 0 <= ix < nx and 0 <= iz < nz and grid[ix][iz] != ".":
            return (ix, iz)
        return None

    s = _to_cell(start_xz[0], start_xz[1])
    g = _to_cell(goal_xz[0], goal_xz[1])
    if s is None:
        return {"reachable": False, "reason": "start_blocked_or_outside", "path_xz": []}
    if g is None:
        return {"reachable": False, "reason": "goal_blocked_or_outside", "path_xz": []}
    if grid[s[0]][s[1]] != grid[g[0]][g[1]]:
        return {"reachable": False, "reason": "disconnected_components", "path_xz": []}

    q: deque[tuple[int, int]] = deque([s])
    prev: dict[tuple[int, int], tuple[int, int] | None] = {s: None}
    while q:
        cur = q.popleft()
        if cur == g:
            break
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (cur[0] + dx, cur[1] + dz)
            if 0 <= nxt[0] < nx and 0 <= nxt[1] < nz and grid[nxt[0]][nxt[1]] == grid[s[0]][s[1]] and nxt not in prev:
                prev[nxt] = cur
                q.append(nxt)
    if g not in prev:
        return {"reachable": False, "reason": "no_path_found", "path_xz": []}
    cells = []
    cur: tuple[int, int] | None = g
    while cur is not None:
        cells.append(cur)
        cur = prev[cur]
    cells.reverse()
    path_xz = [[round(minx + (ix + 0.5) * cell, 4), round(minz + (iz + 0.5) * cell, 4)] for ix, iz in cells]
    return {
        "reachable": True,
        "reason": "ok",
        "step_count": len(path_xz),
        "length_m": round((len(path_xz) - 1) * cell, 3),
        "path_xz": path_xz,
    }

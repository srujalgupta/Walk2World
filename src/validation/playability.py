"""Planar capsule-clearance analysis. All distances are metres in scene X/Z."""
from collections import deque
from math import atan2, ceil, cos, isfinite, pi, radians, sin

import cv2
import numpy as np
from shapely import affinity, constrained_delaunay_triangles
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points, polylabel, unary_union

from src.artifact_io import atomic_bytes, atomic_json

FILES = ("playability_report.json", "collision_diagnostics.json", "walkability_debug.png")


def footprint(prop):
    w, _, d = prop["size_whd"]
    x, _, z = prop["center_xyz"]
    centered = box(-w / 2, -d / 2, w / 2, d / 2)
    return affinity.translate(affinity.rotate(centered, -prop.get("yaw_deg", 0)), x, z)


def regions(shape):
    if shape.is_empty:
        return []
    if shape.geom_type == "Polygon":
        return [shape]
    return sorted([p for g in getattr(shape, "geoms", []) for p in regions(g)], key=lambda p: -p.area)


def route(region, start, end):
    """Join midpoints of shared triangle edges, keeping every step inside the region."""
    if region.covers(LineString([start, end])):
        return [list(start.coords[0]), list(end.coords[0])]
    triangles = list(constrained_delaunay_triangles(region).geoms)
    edges, links = {}, [[] for _ in triangles]
    queue = deque()
    back = {}
    for i, tri in enumerate(triangles):
        if tri.covers(start):
            queue.append(i)
            back[i] = (None, start.coords[0])
        pts = list(tri.exterior.coords)
        for a, b in zip(pts, pts[1:]):
            key = tuple(sorted((a, b)))
            if key in edges:
                j = edges[key]
                midpoint = ((a[0]+b[0])/2, (a[1]+b[1])/2)
                links[i].append((j, midpoint))
                links[j].append((i, midpoint))
            edges[key] = i
    while queue:
        i = queue.popleft()
        if triangles[i].covers(end):
            path = [list(end.coords[0])]
            while i is not None:
                i, pt = back[i]
                path.append(list(pt))
            return path[::-1]
        for j, pt in links[i]:
            if j not in back:
                back[j] = (i, pt)
                queue.append(j)
    return []


def door_pose_at_fraction(line, opening, boundary, fraction):
    """Return buffered door leaf polygon at fraction in [0, 1] (0=closed, 0.5=45 deg/half slide, 1=open)."""
    f = max(0.0, min(1.0, float(fraction)))
    a, b = line.coords
    dx, dz = (b[0]-a[0])/line.length, (b[1]-a[1])/line.length
    width = opening["width_m"]
    right = opening.get("hinge_side") == "right"
    pivot = line.interpolate(opening["offset_m"] + (width if right else 0))
    mid = line.interpolate(opening["offset_m"] + width/2)
    inside_left = boundary.contains(Point(mid.x-dz*.02, mid.y+dx*.02))
    sign = -1 if inside_left else 1
    if right:
        sign *= -1
    if opening.get("swing_direction") == "outward":
        sign *= -1
    angle = sign*opening.get("opening_angle_deg", 90)
    theta = atan2(dz, dx) + (pi if right else 0)
    def tip(t):
        return (pivot.x + width*cos(t), pivot.y + width*sin(t))
    if opening.get("mechanism") == "sliding":
        start = tip(theta)
        end = tip(theta + pi)
        # Slide pivot and tip along track by fraction * width
        shift_x = (end[0] - pivot.x) * f
        shift_y = (end[1] - pivot.y) * f
        leaf_line = LineString([(pivot.x + shift_x, pivot.y + shift_y), (start[0] + shift_x, start[1] + shift_y)])
        return leaf_line.buffer(.023, cap_style=2)
    cur_t = theta - radians(angle) * f
    return LineString([pivot, tip(cur_t)]).buffer(.023, cap_style=2)


def leaf(line, opening, boundary):
    a, b = line.coords
    dx, dz = (b[0]-a[0])/line.length, (b[1]-a[1])/line.length
    width = opening["width_m"]
    right = opening.get("hinge_side") == "right"
    pivot = line.interpolate(opening["offset_m"] + (width if right else 0))
    mid = line.interpolate(opening["offset_m"] + width/2)
    inside_left = boundary.contains(Point(mid.x-dz*.02, mid.y+dx*.02))
    sign = -1 if inside_left else 1
    if right:
        sign *= -1
    if opening.get("swing_direction") == "outward":
        sign *= -1
    angle = sign*opening.get("opening_angle_deg", 90)
    theta = atan2(dz, dx) + (pi if right else 0)
    def tip(t):
        return (pivot.x + width*cos(t), pivot.y + width*sin(t))
    closed = LineString([pivot, tip(theta)])
    if opening.get("mechanism") == "sliding":
        # glTFast reflects local X. Unity slides along positive local X.
        other = tip(theta+pi)
        opened = LineString([pivot, other])
        sweep = LineString([tip(theta), other])
    else:
        steps = ceil(abs(angle)/5)
        arc = [tip(theta-radians(angle)*i/steps) for i in range(steps+1)]
        opened = LineString([pivot, arc[-1]])
        sweep = Polygon([pivot.coords[0], *arc])
    return angle, closed.buffer(.023, cap_style=2), opened.buffer(.023, cap_style=2), sweep.buffer(.065)


def analyse(m, *, radius=.28, height=1.75, margin=.025, headroom=.05, step=.1, out=None):
    if not all(isfinite(v) for v in (radius,height,margin,headroom,step)) or not (
            0 < radius < height/2 and min(margin,headroom,step) >= 0):
        raise ValueError("Invalid player dimensions or margins")
    floor = Polygon(m["floor"]["polygon_xz"])
    if not floor.is_valid or floor.is_empty:
        raise ValueError("Invalid floor polygon")
    ceiling_ok = height+headroom <= m.get("ceiling_height_m",2.65)
    props, excluded, walls, doors = {}, [], [], {}
    for p in m.get("props", []):
        bottom = p.get("elevation_m",0)
        h = p["size_whd"][1]
        if bottom >= height+headroom or bottom+h <= 0 or (p["category"] == "rug" and h <= .05):
            excluded.append(p["id"])
        else:
            props[p["id"]] = footprint(p)
    for w in m["walls"]:
        line = LineString([w["start_xz"], w["end_xz"]])
        half = w.get("thickness_m", .14)/2
        start = 0.
        for o in sorted(w.get("openings", []), key=lambda x:x["offset_m"]):
            if o["type"] == "window":
                continue
            lo, hi = o["offset_m"], o["offset_m"]+o["width_m"]
            gap = LineString([line.interpolate(lo),line.interpolate(hi)])
            clear = o.get("sill_m",0) <= step and o["height_m"] >= height+headroom
            if clear:
                if lo > start:
                    walls.append(LineString([line.interpolate(start),line.interpolate(lo)]).buffer(half,cap_style=2))
                start = hi
            poses = leaf(line,o,floor) if o["type"]=="door" else (0,Polygon(),Polygon(),Polygon())
            doors[o["id"]] = (o,gap,clear,*poses)
        if start < line.length:
            walls.append(LineString([line.interpolate(start),line.interpolate(line.length)]).buffer(half,cap_style=2))
    structure = unary_union(walls)
    blocked = unary_union([structure,*props.values()])
    def available(obstacles, pad=margin):
        # Buffer obstacles individually of the floor boundary so a person can reach an open threshold.
        if not ceiling_ok:
            return Polygon()
        return floor.difference(obstacles.buffer(radius+pad,quad_segs=24))
    sweeps = [v[6] for v in doors.values()]
    reserved = available(unary_union([blocked,*sweeps])).intersection(floor.buffer(-radius-margin))
    def occupied(mode, base=blocked, toggle=None):
        leaves = []
        for oid,(o,_,_,_,shut,opened,_) in doors.items():
            state = o.get("initial_state","closed") if mode=="initial" else mode
            if oid == toggle:
                state = "open"
            if state == "partially_open":
                # Evaluate mid-swing (45 deg for standard hinged door, 50% translation for slider)
                wline = next(LineString([w["start_xz"], w["end_xz"]]) for w in m["walls"]
                             if any(op.get("id") == oid for op in w.get("openings", [])))
                leaves.append(door_pose_at_fraction(wline, o, floor, 0.5))
            else:
                leaves.append(opened if state=="open" else shut)
        return unary_union([base,*leaves])
    free = {s:regions(available(occupied(s))) for s in ("initial","closed","partially_open","open")}
    safe = regions(reserved)
    spawn = None
    for component in free["initial"]:
        choices = regions(component.intersection(reserved))
        if choices:
            spawn = polylabel(choices[0], tolerance=.01)
            break
    report = {"room_id":m["room_id"], "capsule":{"radius_m":radius,"height_m":height,
              "margin_m":margin,"headroom_m":headroom,"max_step_m":step},
              "floor_m2":floor.area,"ceiling_ok":ceiling_ok,
              "spawn_xz":list(spawn.coords[0]) if spawn else None,
              "safe_spawn_components_m2":[p.area for p in safe],"states":{},"doors":{},
              "warnings":[], "suggestions":[]}
    warnings = report["warnings"]
    if not spawn:
        warnings.append("No safe player spawn")
    reachable = {}
    for state, parts in free.items():
        region = next((p for p in parts if spawn and p.covers(spawn)), Polygon())
        reachable[state] = region
        report["states"][state] = {"areas_m2":[p.area for p in parts],
                "reachable_m2":region.area, "isolated_m2":sum(p.area for p in parts if p != region)}
    if len(free["initial"])>1:
        warnings.append("Initial collision geometry splits player clearance")
    for oid,(o,gap,clear,angle,closed,opened,sweep) in doors.items():
        wline = next((LineString([w["start_xz"], w["end_xz"]]) for w in m["walls"]
                      if any(op.get("id") == oid for op in w.get("openings", []))), None)
        half_leaf = door_pose_at_fraction(wline, o, floor, 0.5) if (wline and o["type"] == "door") else Polygon()
        access = {"wall_clear_height":clear, "width_m":o["width_m"], "signed_angle_deg":angle,
                  "sweep_intersections":[k for k,v in props.items() if sweep.intersects(v)],
                  "partial_leaf_intersections":[k for k,v in props.items() if not half_leaf.is_empty and half_leaf.intersects(v)],
                  "threshold_obstacles":[k for k,v in props.items() if v.distance(gap)<radius+margin],
                  "locked":o.get("locked",False), "interactable":o.get("interactable",True)}
        single = regions(available(occupied("initial",toggle=oid)))
        only = next((p for p in single if spawn and p.covers(spawn)),Polygon())
        for state, region in {**reachable,"opened_individually":only}.items():
            threshold = region.intersection(gap)
            path = []
            if threshold.length > 1e-6:
                end = threshold.interpolate(.5, normalized=True)
                path = route(region,spawn,end)
            access[state] = {"reachable_threshold_m":threshold.length,"path_xz":path}
        start_zone = reachable["initial"].difference(sweep.buffer(radius+margin))
        access["interaction_xz"] = None
        if not start_zone.is_empty and o["type"]=="door" and access["interactable"] and not access["locked"]:
            face = opened if o.get("initial_state")=="open" else closed
            passage = [p for p in single if p.intersection(gap).length > 1e-6]
            access["operate_then_pass"] = False
            through = start_zone.intersection(unary_union(passage))
            for part in regions(through) + regions(start_zone):
                positions = [nearest_points(part,face)[0],part.representative_point()]
                positions.extend(part.exterior.interpolate(i/32,normalized=True) for i in range(32))
                for pos in positions:
                    target = nearest_points(pos,face)[1]
                    sight = LineString([pos,target])
                    if sight.length <= 2 and not sight.intersects(blocked):
                        access["interaction_xz"] = list(pos.coords[0])
                        access["approach_xz"] = route(reachable["initial"],spawn,pos)
                        for exit_region in passage:
                            if exit_region.covers(pos):
                                target = exit_region.intersection(gap).interpolate(.5, normalized=True)
                                access["after_toggle_xz"] = route(exit_region,pos,target)
                                access["operate_then_pass"] = bool(access["approach_xz"] and access["after_toggle_xz"])
                                break
                        break
                if access["interaction_xz"]:
                    break
        if not clear or o["width_m"] < 2*(radius+margin):
            warnings.append(f"{oid} has tight or obstructed player clearance")
        if not access["opened_individually"]["path_xz"] and not access.get("operate_then_pass"):
            warnings.append(f"{oid} has no route from spawn when opened individually")
        elif not access["open"]["path_xz"]:
            warnings.append(f"{oid} threshold isolated when all leaves open")
        if access["sweep_intersections"]:
            warnings.append(f"{oid} sweep overlaps furniture clearance")
        if o["type"]=="door" and (access["locked"] or not access["interactable"] or not access["interaction_xz"]):
            reason = "locked" if access["locked"] else "disabled" if not access["interactable"] else "no clear interaction point found"
            warnings.append(f"{oid} {reason}")
        report["doors"][oid] = access
    if warnings:
        report["suggestions"].append("Check measured widths, furniture bounds and hinge direction before considering gameplay-only changes.")
    if out:
        diagnostics = {"blocking_props":{k:list(p.exterior.coords) for k,p in props.items()},
                       "excluded_props":excluded, "structural_segments":len(walls),
                       "structural_only_m2":[p.area for p in regions(available(structure))],
                       "initial_without_margin_m2":[p.area for p in regions(available(occupied("initial"),0))],
                       "initial_without_prop":{}, "open_without_prop":{}}
        for k in props:
            base = unary_union([structure,*[g for name,g in props.items() if name!=k]])
            diagnostics["initial_without_prop"][k] = [p.area for p in regions(available(occupied("initial",base)))]
            diagnostics["open_without_prop"][k] = [p.area for p in regions(available(occupied("open",base)))]
        atomic_json(out/FILES[0],report)
        atomic_json(out/FILES[1],diagnostics)
        draw(out/FILES[2],floor,props,doors,free["open"],reachable["open"],report)
    return report


def draw(path,floor,props,doors,parts,main,report):
    x,z,u,v = floor.bounds
    k = 670/max(u-x,v-z)
    img = np.full((805,790,3),245,np.uint8)
    def pixel(pt):
        return round(60+k*(pt[0]-x)), round(50+k*(v-pt[1]))
    def paint(poly,color):
        if poly.is_empty:
            return
        for ring,fill in [(poly.exterior,color),*((r,(130,130,135)) for r in poly.interiors)]:
            cv2.fillPoly(img,[np.array([pixel(pt) for pt in ring.coords],np.int32)],fill)
    def label(s,p):
        cv2.putText(img,s,p,0,.44,(25,25,25),1,cv2.LINE_AA)
    paint(floor,(130,130,135))
    for part in parts:
        paint(part,(171,220,153) if part==main else (95,170,245))
    for key,poly in props.items():
        paint(poly,(215,177,151))
        label(key,pixel(poly.centroid.coords[0]))
    for key,(_,gap,_,_,_,opened,_) in doors.items():
        cv2.line(img,*map(pixel,gap.coords),(255,60,30),4)
        paint(opened,(75,40,40))
        label(key,pixel(gap.centroid.coords[0]))
        pts = report["doors"][key]["open"]["path_xz"]
        if pts:
            cv2.polylines(img,[np.array(list(map(pixel,pts)),np.int32)],False,(100,30,175),3)
    if report["spawn_xz"]:
        cv2.circle(img,pixel(report["spawn_xz"]),7,(20,15,180),-1)
    label("All leaves open   |   green reachable    orange isolated    grey blocked    blue furniture",(30,756))
    label("Red spawn    purple route to threshold    blue line opening    dark leaf",(30,780))
    atomic_bytes(path,cv2.imencode(".png",img)[1].tobytes())

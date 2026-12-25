"""Internal consistency and usability evidence. No inferred accuracy percentage."""
from itertools import combinations
from math import radians, cos, sin
from pathlib import Path
import json

import numpy as np
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union
import trimesh

from src.artifact_io import atomic_json
from src.manifest_validation import inspect_manifest
from src.geometry_tolerances import footprint_outside_floor, WALL_GAP_NOISE_LENGTH_M
from src.validation.playability import footprint


def check_export(m, path):
    scene = trimesh.load(path, force="scene", process=False)
    nodes = set(scene.graph.nodes)
    expected = {"Floor", *(w["id"] for w in m["walls"]), *(p["id"] for p in m.get("props", []))}
    expected.update(o["id"] for w in m["walls"] for o in w.get("openings",[]) if o["type"]=="door")
    specs = {c["entity_id"]:c for c in m.get("gameplay",{}).get("colliders",[])}
    expected.update(specs)
    invalid, mismatched, obstructed = [], [], []
    for node in scene.graph.nodes_geometry:
        transform,name = scene.graph[node]
        mesh = scene.geometry[name]
        if not (len(mesh.faces) and np.isfinite(mesh.vertices).all() and np.isfinite(transform).all()):
            invalid.append(node)
    for oid, spec in specs.items():
        if spec["kind"]=="mesh" and oid not in scene.graph.nodes_geometry:
            mismatched.append(oid)
    floor_y = m["floor"].get("y",0)
    for p in m.get("props",[]):
        oid = p["id"]
        if oid not in nodes or oid not in specs:
            continue
        tf = scene.graph[oid][0]
        yaw = radians(p.get("yaw_deg",0))
        x,_,z = p["center_xyz"]
        if not (np.allclose(tf[:3,3],[x,floor_y+p.get("elevation_m",0),z],atol=1e-5)
                and np.allclose(tf[:3,0],[cos(yaw),0,-sin(yaw)],atol=1e-5)
                and np.allclose(specs[oid]["size"],p["size_whd"])
                and np.allclose(specs[oid]["center"],[0,p["size_whd"][1]/2,0])):
            mismatched.append(oid)
    for wall in m["walls"]:
        if wall["id"] not in scene.graph.nodes_geometry:
            continue
        tf,name = scene.graph[wall["id"]]
        mesh = scene.geometry[name].copy().apply_transform(tf)
        start = np.array(wall["start_xz"])
        u = np.array(wall["end_xz"])-start
        u = u / np.linalg.norm(u)
        for o in wall.get("openings",[]):
            oid = o["id"]
            if o["type"]=="door" and oid in nodes:
                leaf = scene.graph[oid][0]
                spec = specs.get(oid)
                if spec and not (np.allclose(spec["center"],[o["width_m"]/2,o["height_m"]/2,0])
                                 and np.allclose(spec["size"],[o["width_m"],o["height_m"],.046])):
                    mismatched.append(oid)
                right = o.get("hinge_side")=="right"
                x,z = start + u*(o["offset_m"]+(o["width_m"] if right else 0))
                if not (np.allclose(leaf[:3,3],[x,floor_y+o.get("sill_m",0),z],atol=1e-5)
                        and np.allclose(leaf[[0,2],0],u*(-1 if right else 1),atol=1e-5)):
                    mismatched.append(oid)
            # Test actual exported triangle faces at three clear points on each side.
            points = []
            for fraction in (.15,.5,.85):
                for sign in (-1,1):
                    x,z = (start + u*(o["offset_m"]+fraction*o["width_m"])
                           + sign*wall.get("thickness_m",.14)/2*np.array([-u[1],u[0]]))
                    points.append([x,floor_y+o.get("sill_m",0)+o["height_m"]/2,z])
            if min(trimesh.proximity.closest_point_naive(mesh,points)[1]) < 1e-5:
                obstructed.append(oid)
    return {"missing":sorted(expected-nodes),"invalid_meshes":invalid,"collider_or_pivot_mismatch":mismatched,
            "obstructed_wall_samples":obstructed, "mesh_nodes":len(scene.graph.nodes_geometry),
            "collider_count":len(specs), "bytes":path.stat().st_size}


def assess(m, root=None):
    root = Path(root) if root else None
    validation = inspect_manifest(m,base_dir=root)
    result = {"diagnostic_version":"2.3", "room_id":m.get("room_id"), "physical_ground_truth":None,
              "internal_validation":validation.to_dict(), "warnings":[], "critical_errors":[],
              "exports":{}, "opening_evidence":None, "accessibility":None}
    def issue(code, ids, action, critical=False, **measurements):
        result["critical_errors" if critical else "warnings"].append(
            dict(code=code,affected_ids=ids,action=action,measurements=measurements))
    if not validation.valid:
        issue("invalid_manifest",[],"Resolve schema and geometry errors before export.",True)
        return result
    poly = Polygon(m["floor"]["polygon_xz"])
    segments = [LineString([w["start_xz"],w["end_xz"]]) for w in m["walls"]]
    uncovered = poly.boundary.difference(unary_union(segments).buffer(.02)).length
    endpoints = [pt for s in segments for pt in s.coords]
    loose = [pt for pt in endpoints if sum(np.linalg.norm(np.subtract(pt,q))<=.02 for q in endpoints)<2]
    meta = m.get("reconstruction_meta",{})
    result["structure"] = {"valid_polygon":poly.is_valid,"area_m2":poly.area,
        "boundary_gap_m":uncovered, "unpaired_endpoints":loose, "walls":len(segments),
        "floor_tilt_correction_deg":meta.get("floor_tilt_corrected_deg"),
        "alignment_recorded":bool(meta.get("alignment")), "calibration":m.get("calibration_source"),
        "scale":m["scale_meters_per_unit"], "calibration_error_m":None, "camera_floor_coverage":None,
        "openings":[{"wall":w["id"],"id":o["id"],"type":o["type"],"source":o.get("source","unverified")}
                    for w in m["walls"] for o in w.get("openings",[])]}
    if uncovered > WALL_GAP_NOISE_LENGTH_M or loose:
        issue("wall_gaps",[w["id"] for w in m["walls"]],"Check wall endpoints against the floor boundary.")
    if not m.get("studio",{}).get("measurement"):
        issue("scale_unconfirmed",[],"Compare a measured length against the room.")
        if (str(m.get("calibration_source","")).startswith("door_height_")
                and not any(o["type"]=="door" for o in result["structure"]["openings"])):
            issue("door_scale_without_door",[],
                  "Door detections supplied the scale but no door survived the fit. Verify a known length before using it.")
    props = m.get("props",[])
    shapes = {p["id"]:footprint(p) for p in props}
    for p in props:
        key = p["id"]
        outside = shapes[key].difference(poly).area
        if footprint_outside_floor(poly, shapes[key]):
            issue("outside_floor",[key],"Inspect footprint and wall placement.",area_m2=outside)
        y = p.get("elevation_m",0)
        supports = [q["id"] for q in props if q!=p and
                    abs(q.get("elevation_m",0)+q["size_whd"][1]-y)<.035 and
                    shapes[key].intersection(shapes[q["id"]]).area > 0]
        if y>.035 and not supports and not p.get("attached_to"):
            issue("support_unverified",[key],"Check wall mounting or supporting surface.",base_m=y)
        if p.get("requires_review"):
            issue("asset_review",[key],"Inspect mesh and material provenance.")
    for p,q in combinations(props,2):
        ids = [p["id"],q["id"]]
        a,b = (shapes[i] for i in ids)
        area = a.intersection(b).area
        y0,y1 = p.get("elevation_m",0),q.get("elevation_m",0)
        depth = min(y0+p["size_whd"][1],y1+q["size_whd"][1])-max(y0,y1)
        if area>.0001 and depth>.01:
            iou = area/(a.area+b.area-area)
            compatible = p["category"] == q["category"] or frozenset((p["category"], q["category"])) in {
                frozenset(pair) for pair in [("desk", "counter"), ("refrigerator", "wardrobe"),
                                             ("cabinet", "bookshelf"), ("tv", "monitor")]}
            related = any(p.get(key) == q["id"] or q.get(key) == p["id"]
                          for key in ("supported_by", "attached_to", "parent_id"))
            vertical_fraction = depth / min(p["size_whd"][1], q["size_whd"][1])
            volume_ratio = min(a.area*p["size_whd"][1], b.area*q["size_whd"][1]) / max(a.area*p["size_whd"][1], b.area*q["size_whd"][1])
            duplicate = (iou>.8 and compatible and not related and abs(y0-y1)<.05
                         and vertical_fraction>.8 and volume_ratio>.5)
            issue("possible_duplicate" if duplicate else "box_intersection",ids,
                  "Review the source views and actual mesh clearance.",overlap_m3=area*depth, footprint_iou=iou,
                  vertical_overlap_fraction=vertical_fraction, volume_ratio=volume_ratio,
                  duplicate_status="suspected" if duplicate else "not_established")
    result["object_evidence"] = {p["id"]: {
        "source_cluster": p.get("reconstruction_evidence"),
        "current_category": p["category"], "current_size_whd_m": p["size_whd"],
        "current_center_xyz_m": p["center_xyz"], "yaw_deg": p.get("yaw_deg", 0),
        "geometry_source": p.get("geometry_source", "unknown"),
        "selected_asset": p.get("stylized_asset_id"),
        "relationships": {key:p[key] for key in ("supported_by", "attached_to", "parent_id") if key in p},
    } for p in props}
    result["detector_scores"] = {p["id"]:p.get("confidence") for p in props}
    tex = m.get("realistic_textures",{})
    bundles = {"Floor":tex.get("floor",{})}
    for group in ("props","doors","walls"):
        bundles.update(tex.get(group,{}))
    result["textures"] = {"declared_source":tex.get("source"),"surface_count":1+len(segments)+len(props)+
        sum(o["type"]=="door" for o in result["structure"]["openings"]),
        "albedo_references":[i for i,b in bundles.items() if b.get("albedo")],"observed_pixel_coverage":None}
    if root:
        diagnostics = root/"opening_diagnostics.json"
        if diagnostics.is_file():
            from src.validation.reconstruction_support import camera_floor_coverage
            try:
                source = json.loads(diagnostics.read_text(encoding="utf-8"))
            except (ValueError, UnicodeError):
                source = None
            coverage = camera_floor_coverage(source)
            result["structure"]["camera_floor_coverage"] = coverage
            if coverage['status'] != 'available':
                issue("camera_coverage_unavailable", [], "Regenerate missing or malformed source-space camera diagnostics.",
                      reason=coverage['reason'])
            elif coverage['outside_frame_indices'] or coverage['interpolated_path_outside_m'] > WALL_GAP_NOISE_LENGTH_M:
                issue("camera_floor_disagreement", ["Floor"],
                      "Review source poses, perimeter clipping and capture outside the room before changing the floor.",
                      outside_frame_indices=coverage['outside_frame_indices'],
                      interpolated_path_outside_m=coverage['interpolated_path_outside_m'])
        candidates = root/"opening_candidates.json"
        if candidates.is_file():
            rows = json.loads(candidates.read_text(encoding="utf-8"))
            result["opening_evidence"] = rows
            uncertain = [r["candidate_id"] for r in rows if r["status"]=="uncertain"]
            if uncertain:
                issue("uncertain_openings",uncertain,"Review opening_debug_overlay.png and measure wall offsets.")
        report = root/"playability_report.json"
        if report.exists():
            game = json.loads(report.read_text(encoding="utf-8"))
            result["accessibility"] = {"capsule":game["capsule"],"states":game["states"],
                                       "warnings":game["warnings"],"spawn":game["spawn_xz"]}
            if game["warnings"]:
                issue("clearance",list(game["doors"]),"Inspect playability_report.json and the debug plan.",
                      critical=game["spawn_xz"] is None)
        for mode,name in m.get("modes",{}).items():
            data = check_export(m,root/name)
            result["exports"][mode] = data
            for key in ("missing","invalid_meshes","collider_or_pivot_mismatch","obstructed_wall_samples"):
                if data[key]:
                    issue(key,data[key],f"Inspect {mode} GLB and rebuild colliders.",True)
    return result

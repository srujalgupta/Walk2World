"""Derive an engine-neutral, meter-scale playable scene from a validated manifest."""
from copy import deepcopy

from src.manifest_validation import inspect_manifest
from src.validation.playability import analyse, footprint


def prepare_playable(source, *, radius=0.28, height=1.75, margin=.025, report_dir=None):
    """Return a copy. GLB geometry stays in closed pose for engine hinge animation."""
    inspect_manifest(source).raise_for_errors()
    m = deepcopy(source)
    floor = m["floor"]
    y = floor.get("y", 0)
    analysis = analyse(source, radius=radius, height=height, margin=margin, out=report_dir)
    if not analysis["spawn_xz"]:
        raise ValueError("No safe player spawn. Review capsule, furniture and door clearances.")
    x, z = analysis["spawn_xz"]
    floor.update(id="Floor", structural=True, belongs_to_room=m["room_id"])
    ceiling = m.setdefault("ceiling", {})
    ceiling.setdefault("enabled", True)
    ceiling.setdefault("collision", True)
    ceiling.update(id="Ceiling", structural=True, belongs_to_room=m["room_id"])
    colliders = [{"entity_id": "Floor", "kind": "mesh"}]
    if ceiling["enabled"] and ceiling["collision"]:
        colliders.append({"entity_id": "Ceiling", "kind": "mesh"})
    warnings = analysis["warnings"]
    for w in m["walls"]:
        w.update(structural=True, belongs_to_room=m["room_id"])
        # Static triangle meshes preserve the builder's actual cutouts and corner spans.
        colliders.append({"entity_id": w["id"], "kind": "mesh"})
        for o in w.get("openings", []):
            o.update(parent_id=w["id"], belongs_to_room=m["room_id"])
            width = o["width_m"]
            if o["type"] == "window":
                colliders.append({"entity_id": o["id"] + "_glass", "kind": "mesh"})
                continue
            if o["type"] == "archway":
                continue
            for key, default in dict(hinge_side="left", swing_direction="inward", opening_angle_deg=90,
                    initial_state="closed", locked=False, interactable=True, mechanism="hinged",
                    hinge_source="estimated").items():
                o.setdefault(key, default)
            o["signed_angle_deg"] = analysis["doors"][o["id"]]["signed_angle_deg"]
            colliders.append({"entity_id": o["id"], "kind": "box", "center": [width/2, o["height_m"]/2, 0],
                              "size": [width, o["height_m"], .046]})

    props = m.get("props", [])
    shapes = {p["id"]: footprint(p) for p in props}
    for p in props:
        p["belongs_to_room"] = m["room_id"]
        p.setdefault("movable", True)
        w, h, d = p["size_whd"]
        bottom = p.get("elevation_m", 0)
        if not any(p.get(k) for k in ("supported_by", "attached_to", "parent_id")):
            if abs(bottom) < .025:
                p["supported_by"] = "Floor"
            else:
                candidates = [q for q in props if q != p and q.get("elevation_m", 0) < bottom
                    and abs(q.get("elevation_m", 0) + q["size_whd"][1] - bottom) < .035
                    and shapes[q["id"]].covers(shapes[p["id"]].centroid)]
                if len(candidates) == 1:
                    p["supported_by"] = candidates[0]["id"]
                    p["support_source"] = "estimated"
        if p["category"] == "rug" and h <= .05:
            continue
        colliders.append({"entity_id": p["id"], "kind": "box", "center": [0, h/2, 0], "size": [w,h,d]})
    m["gameplay"] = {"version": "1.0", "colliders": colliders, "warnings": warnings,
                     "spawn_xyz": [x, y+.025, z], "radius_m": radius, "height_m": height,
                     "margin_m": margin}
    inspect_manifest(m).raise_for_errors()
    return m

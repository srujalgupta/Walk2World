"""Cross-room object identity reconciliation (Engine V3.0 Alpha).

Reconciles objects observed from two or more rooms without duplicate rendering
or duplicate colliders. Distinguishes:
- Same physical object visible from multiple rooms (e.g. through a doorway)
- Two separate but similar objects (NEVER merges solely because labels match!)
- Adjacent-room furniture seen from outside
- Shared-boundary furniture
- Wall-mounted fixtures & built-in cabinets
- Mirror-reflection ghost candidates
"""
from __future__ import annotations

import math
from typing import Any

from shapely.geometry import Point, Polygon
from shapely import affinity

from src.house_manifest import make_stable_id

_COMPATIBLE_GROUPS = (
    {"tv", "monitor"},
    {"sofa", "couch"},
    {"desk", "table"},
    {"cabinet", "cupboard", "wardrobe", "bookshelf"},
    {"chair", "stool"},
    {"stove", "oven"},
)

_WALL_MOUNTED_CATS = {"mirror", "tv", "monitor", "air_conditioner", "clock", "shelf", "painting"}
_BUILT_IN_CATS = {"counter", "sink", "cabinet", "wardrobe", "closet"}


def _categories_compatible(a: str, b: str) -> bool:
    la, lb = a.strip().lower(), b.strip().lower()
    if la == lb:
        return True
    return any(la in g and lb in g for g in _COMPATIBLE_GROUPS)


def _obb_poly(center_xyz: list[float], size_whd: list[float], yaw_deg: float) -> Polygon:
    w, _, d = float(size_whd[0]), float(size_whd[1]), float(size_whd[2])
    p = Polygon([(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)])
    if abs(yaw_deg) > 1e-4:
        p = affinity.rotate(p, -yaw_deg, origin=(0, 0))
    return affinity.translate(p, float(center_xyz[0]), float(center_xyz[2]))


def _dim_similarity(sa: list[float], sb: list[float]) -> float:
    ratios = [
        min(float(sa[k]), float(sb[k])) / max(1e-4, max(float(sa[k]), float(sb[k])))
        for k in range(3)
    ]
    return sum(ratios) / 3.0


def _appearance_similarity(a: dict[str, Any], b: dict[str, Any]) -> float | None:
    va = a.get("appearance_vec")
    vb = b.get("appearance_vec")
    if not va or not vb or len(va) != len(vb):
        return None
    dot = sum(float(x) * float(y) for x, y in zip(va, vb))
    na = math.sqrt(sum(float(x) ** 2 for x in va))
    nb = math.sqrt(sum(float(y) ** 2 for y in vb))
    if na < 1e-9 or nb < 1e-9:
        return None
    return max(0.0, min(1.0, (dot / (na * nb) + 1.0) * 0.5))


def _classify_ownership_kind(obj: dict[str, Any], room_poly: Polygon | None, shared_from_multiple: bool) -> str:
    if obj.get("is_mirror_reflection_suspected"):
        return "mirror_reflection_suspected"
    if shared_from_multiple:
        return "cross_room_shared"
    cat = str(obj.get("category", "")).lower()
    sub = str(obj.get("semantic_subtype", "")).lower()
    elev = float(obj.get("elevation_m", 0.0))
    if room_poly is not None:
        pt = Point(float(obj["center_xyz"][0]), float(obj["center_xyz"][2]))
        if room_poly.boundary.distance(pt) <= 0.14:
            if cat in _BUILT_IN_CATS:
                return "built_in"
            if cat in _WALL_MOUNTED_CATS or sub in _WALL_MOUNTED_CATS or elev >= 1.1:
                return "wall_mounted"
            return "boundary_shared"
    if cat in _BUILT_IN_CATS:
        return "built_in"
    if cat in _WALL_MOUNTED_CATS or sub in _WALL_MOUNTED_CATS:
        return "wall_mounted"
    return "single_room"


def reconcile_cross_room_objects(
    rooms: list[dict[str, Any]],
    *,
    max_center_dist_m: float = 0.55,
    min_3d_iou: float = 0.20,
    min_dim_similarity: float = 0.55,
    min_appearance_sim: float = 0.60,
    merge_confidence_threshold: float = 0.62,
    shared_portal_rooms: set[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Reconcile object instances across multiple rooms into canonical global entities."""
    room_polys: dict[str, Polygon] = {}
    items: list[dict[str, Any]] = []

    for r in sorted(rooms, key=lambda x: str(x["room_id"])):
        rid = str(r["room_id"])
        ox, oz = (float(r["offset_xz"][0]), float(r["offset_xz"][1])) if r.get("offset_xz") else (0.0, 0.0)
        poly_pts = r.get("floor_polygon_world_xz")
        if poly_pts and len(poly_pts) >= 3:
            room_polys[rid] = Polygon(poly_pts)
        for p in r.get("props") or []:
            c = [float(p["center_xyz"][0]) + ox, float(p["center_xyz"][1]), float(p["center_xyz"][2]) + oz]
            s = [max(0.01, float(v)) for v in p["size_whd"]]
            yaw = float(p.get("yaw_deg", 0.0))
            items.append({
                "room_id": rid,
                "local_entity_id": str(p["id"]),
                "category": str(p["category"]),
                "semantic_subtype": p.get("semantic_subtype"),
                "center_xyz": c,
                "size_whd": s,
                "yaw_deg": yaw,
                "elevation_m": float(p.get("elevation_m", max(0.0, c[1] - 0.5 * s[1]))),
                "confidence": float(p.get("confidence", 0.7)),
                "appearance_vec": p.get("appearance_vec"),
                "is_mirror_reflection_suspected": bool(p.get("is_mirror_reflection_suspected", False)),
                "poly": _obb_poly(c, s, yaw),
                "room_ownership_local": str(p.get("room_ownership", "current_room")),
                "visible_through_portal": bool(p.get("visible_through_portal", False)),
            })

    # Union-Find grouping of cross-room matching objects
    parent = list(range(len(items)))

    def _find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    merge_events: list[dict[str, Any]] = []
    rejected_pairs: list[dict[str, Any]] = []

    for i in range(len(items)):
        a = items[i]
        if a["is_mirror_reflection_suspected"]:
            continue
        for j in range(i + 1, len(items)):
            b = items[j]
            if b["is_mirror_reflection_suspected"]:
                continue
            if a["room_id"] == b["room_id"]:
                continue
            if not _categories_compatible(a["category"], b["category"]):
                continue

            dist = math.sqrt(sum((a["center_xyz"][k] - b["center_xyz"][k]) ** 2 for k in range(3)))
            if dist > max_center_dist_m:
                # Two similar objects in different rooms MUST NOT merge!
                continue

            inter_xz = float(a["poly"].intersection(b["poly"]).area)
            union_xz = float(a["poly"].union(b["poly"]).area)
            ay0, ay1 = a["center_xyz"][1] - 0.5 * a["size_whd"][1], a["center_xyz"][1] + 0.5 * a["size_whd"][1]
            by0, by1 = b["center_xyz"][1] - 0.5 * b["size_whd"][1], b["center_xyz"][1] + 0.5 * b["size_whd"][1]
            y_ov = max(0.0, min(ay1, by1) - max(ay0, by0))
            vol_inter = inter_xz * y_ov
            vol_a = max(1e-6, a["size_whd"][0] * a["size_whd"][1] * a["size_whd"][2])
            vol_b = max(1e-6, b["size_whd"][0] * b["size_whd"][1] * b["size_whd"][2])
            iou_3d = vol_inter / max(1e-6, vol_a + vol_b - vol_inter)
            dim_sim = _dim_similarity(a["size_whd"], b["size_whd"])
            app_sim = _appearance_similarity(a, b)
            portal_pair = (a["room_id"], b["room_id"])
            portal_ok = True if shared_portal_rooms is None else (
                portal_pair in shared_portal_rooms or (b["room_id"], a["room_id"]) in shared_portal_rooms
            )

            # Check rejection conditions
            if app_sim is not None and app_sim < min_appearance_sim:
                rejected_pairs.append({
                    "a": f"{a['room_id']}:{a['local_entity_id']}",
                    "b": f"{b['room_id']}:{b['local_entity_id']}",
                    "reason": "appearance_mismatch",
                    "appearance_sim": round(app_sim, 4),
                })
                continue
            if dim_sim < min_dim_similarity:
                rejected_pairs.append({
                    "a": f"{a['room_id']}:{a['local_entity_id']}",
                    "b": f"{b['room_id']}:{b['local_entity_id']}",
                    "reason": "dimension_mismatch",
                    "dim_sim": round(dim_sim, 4),
                })
                continue
            if iou_3d < min_3d_iou and (inter_xz / max(1e-6, union_xz)) < min_3d_iou:
                rejected_pairs.append({
                    "a": f"{a['room_id']}:{a['local_entity_id']}",
                    "b": f"{b['room_id']}:{b['local_entity_id']}",
                    "reason": "insufficient_spatial_overlap",
                    "iou_3d": round(iou_3d, 4),
                })
                continue

            base_conf = (
                0.35 * max(0.0, 1.0 - dist / max_center_dist_m)
                + 0.30 * min(1.0, iou_3d / 0.6)
                + 0.20 * dim_sim
                + 0.15 * (app_sim if app_sim is not None else (0.75 if portal_ok else 0.50))
            )
            if portal_ok and (a["visible_through_portal"] or b["visible_through_portal"]):
                base_conf = min(1.0, base_conf + 0.08)

            if base_conf >= merge_confidence_threshold:
                pa, pb = _find(i), _find(j)
                if pa != pb:
                    parent[pb] = pa
                merge_events.append({
                    "a": f"{a['room_id']}:{a['local_entity_id']}",
                    "b": f"{b['room_id']}:{b['local_entity_id']}",
                    "confidence": round(base_conf, 4),
                    "iou_3d": round(iou_3d, 4),
                    "dim_sim": round(dim_sim, 4),
                    "appearance_sim": round(app_sim, 4) if app_sim is not None else None,
                    "center_dist_m": round(dist, 4),
                })
            else:
                rejected_pairs.append({
                    "a": f"{a['room_id']}:{a['local_entity_id']}",
                    "b": f"{b['room_id']}:{b['local_entity_id']}",
                    "reason": "below_merge_confidence",
                    "confidence": round(base_conf, 4),
                })

    groups: dict[int, list[dict[str, Any]]] = {}
    for idx, it in enumerate(items):
        groups.setdefault(_find(idx), []).append(it)

    global_objects: list[dict[str, Any]] = []
    cross_refs: list[dict[str, Any]] = []

    for g_items in sorted(groups.values(), key=lambda g: (g[0]["room_id"], g[0]["local_entity_id"])):
        # Pick owner: prefer current_room ownership, then highest confidence
        g_items_sorted = sorted(
            g_items,
            key=lambda x: (x["room_ownership_local"] != "current_room", -x["confidence"], x["room_id"], x["local_entity_id"]),
        )
        owner = g_items_sorted[0]
        shared = len({x["room_id"] for x in g_items}) > 1
        gid = make_stable_id("obj", owner["room_id"], owner["local_entity_id"])
        # Confidence-weighted average position for shared objects
        wsum = sum(max(0.1, x["confidence"]) for x in g_items)
        cx = sum(x["center_xyz"][0] * max(0.1, x["confidence"]) for x in g_items) / wsum
        cy = sum(x["center_xyz"][1] * max(0.1, x["confidence"]) for x in g_items) / wsum
        cz = sum(x["center_xyz"][2] * max(0.1, x["confidence"]) for x in g_items) / wsum
        alt_labels = sorted({x["category"] for x in g_items if x["category"].lower() != owner["category"].lower()})
        vis_rooms = sorted({x["room_id"] for x in g_items})
        kind = _classify_ownership_kind(owner, room_polys.get(owner["room_id"]), shared)
        m_history = [f"merged:{x['room_id']}:{x['local_entity_id']}" for x in g_items_sorted[1:]]

        g_obj = {
            "global_id": gid,
            "category": owner["category"],
            "owner_room_id": owner["room_id"],
            "visible_from_rooms": vis_rooms,
            "center_xyz": [round(cx, 4), round(cy, 4), round(cz, 4)],
            "size_whd": [round(v, 4) for v in owner["size_whd"]],
            "yaw_deg": round(owner["yaw_deg"], 3),
            "elevation_m": round(owner["elevation_m"], 4),
            "ownership_kind": kind,
            "alternative_labels": alt_labels,
            "source_observations": [
                {"room_id": x["room_id"], "local_entity_id": x["local_entity_id"], "confidence": round(x["confidence"], 4)}
                for x in g_items_sorted
            ],
            "merge_confidence": round(min(x["confidence"] for x in g_items), 4) if shared else 1.0,
            "merge_history": m_history,
        }
        global_objects.append(g_obj)

        for idx, x in enumerate(g_items_sorted):
            role = (
                "mirror_reflection_suspected" if x["is_mirror_reflection_suspected"]
                else ("owner" if idx == 0 else ("boundary_shared" if kind == "boundary_shared" else "secondary_view"))
            )
            cross_refs.append({
                "global_object_id": gid,
                "local_entity_id": x["local_entity_id"],
                "room_id": x["room_id"],
                "role": role,
            })

    return {
        "global_objects": global_objects,
        "cross_room_object_refs": cross_refs,
        "input_object_count": len(items),
        "global_object_count": len(global_objects),
        "merged_duplicate_count": len(items) - len(global_objects),
        "merge_events": merge_events,
        "rejected_pairs": rejected_pairs,
    }

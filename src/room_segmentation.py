"""Continuous trajectory room segmentation & semantic classification (Engine V3.0 Alpha).

Segments a continuous walkthrough trajectory into distinct spatial rooms using:
- Confirmed doorway crossings
- Geometric overlap with existing room footprints (revisits merge instead of duplicating)
- Free-space width / aspect ratio (keeps narrow corridors separate from bedrooms!)
- Floor continuity & wall boundaries
- Pure rotation suppression (spinning in place never creates a new room!)
- Conservative room-type labeling (keeps ``unclassified`` when evidence is weak,
  preserves alternative room-type hypotheses).
"""
from __future__ import annotations

import math
from typing import Any

from shapely.geometry import Point, Polygon

from src.house_manifest import make_stable_id


def infer_room_type_conservative(
    *,
    area_m2: float,
    aspect_ratio: float,
    min_span_m: float,
    object_categories: list[str] | None = None,
    has_open_boundary: bool = False,
) -> dict[str, Any]:
    """Classify room type conservatively from geometry + observed object cues.

    Never forces a semantic label when evidence is ambiguous — returns
    ``unclassified`` with explicit alternative hypotheses.
    """
    cats = {str(c).lower() for c in (object_categories or [])}
    scores: dict[str, float] = {}

    if min_span_m <= 1.65 and aspect_ratio >= 2.1:
        scores["corridor"] = 0.86
    elif min_span_m <= 1.85 and aspect_ratio >= 2.6:
        scores["corridor"] = 0.80

    if cats.intersection({"bed"}):
        scores["bedroom"] = 0.78 + (0.08 if "wardrobe" in cats or "nightstand" in cats else 0.0)
    if cats.intersection({"toilet", "bathtub", "shower"}) or ("sink" in cats and area_m2 <= 8.5 and "stove" not in cats and "refrigerator" not in cats):
        scores["bathroom"] = 0.82 if cats.intersection({"toilet", "bathtub", "shower"}) else 0.62
    if cats.intersection({"stove", "refrigerator", "microwave", "oven"}) or ("sink" in cats and "counter" in cats):
        scores["kitchen"] = 0.82 if cats.intersection({"stove", "refrigerator"}) else 0.68
    if cats.intersection({"sofa", "couch"}) or ("tv" in cats and area_m2 >= 14.0 and "bed" not in cats):
        scores["living_room"] = 0.76 if cats.intersection({"sofa", "couch"}) else 0.58

    if has_open_boundary and ("kitchen" in scores and "living_room" in scores):
        scores["open_plan"] = max(scores["kitchen"], scores["living_room"]) + 0.05
    if area_m2 <= 3.6 and not scores:
        scores["alcove"] = 0.52

    if not scores:
        return {
            "room_type": "unclassified",
            "confidence": 0.0,
            "alternatives": ["alcove", "corridor"] if area_m2 < 6.0 else ["living_room", "bedroom"],
            "reason": "insufficient_semantic_and_geometric_evidence",
        }

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    top_type, top_conf = ranked[0]
    if top_conf < 0.58:
        return {
            "room_type": "unclassified",
            "confidence": round(top_conf, 3),
            "alternatives": [k for k, _ in ranked],
            "reason": "below_confidence_threshold",
        }
    return {
        "room_type": top_type,
        "confidence": round(min(0.95, top_conf), 3),
        "alternatives": [k for k, _ in ranked[1:] if _ >= 0.45],
        "reason": "geometry_and_object_evidence",
    }


def _polygon_metrics(poly: Polygon) -> tuple[float, float, float]:
    mrr = poly.minimum_rotated_rectangle
    coords = list(mrr.exterior.coords)
    if len(coords) < 4:
        return float(poly.area), 1.0, 0.0
    lens = [math.hypot(coords[i + 1][0] - coords[i][0], coords[i + 1][1] - coords[i][1]) for i in range(4)]
    lens = [l for l in lens if l > 1e-6]
    if len(lens) < 2:
        return float(poly.area), 1.0, 0.0
    s_min, s_max = min(lens), max(lens)
    return float(poly.area), s_max / max(1e-4, s_min), s_min


def segment_trajectory_into_rooms(
    observations: list[dict[str, Any]],
    *,
    existing_rooms: list[dict[str, Any]] | None = None,
    min_translation_for_new_room_m: float = 0.85,
    min_frames_per_room: int = 2,
    revisit_overlap_buffer_m: float = 0.10,
) -> dict[str, Any]:
    """Segment continuous frame observations into distinct rooms with revisit merging.

    Each item in ``observations`` should contain:
    - ``frame_idx`` (int)
    - ``position_xyz`` ([x, y, z])
    - optional ``doorway_crossing`` (bool)
    - optional ``room_objects`` (list[str])
    - optional ``corridor_width_m`` (float)
    - optional ``wall_boundary_crossed`` (bool)
    - optional ``open_plan_transition`` (bool)
    - optional ``floor_polygon_xz`` (list[[x, z]])
    """
    if not observations:
        return {"rooms": [], "assignments": [], "revisits": [], "alternative_hypotheses": []}

    known_polys: list[tuple[str, Polygon]] = []
    rooms_out: list[dict[str, Any]] = []
    for er in existing_rooms or []:
        poly = Polygon(er["floor_polygon_world_xz"])
        if poly.is_valid and poly.area > 0.1:
            known_polys.append((er["room_id"], poly))
            rooms_out.append(dict(er))

    segments: list[list[dict[str, Any]]] = []
    current_seg: list[dict[str, Any]] = [observations[0]]
    alt_hypotheses: list[dict[str, Any]] = []

    def _seg_displacement(seg: list[dict[str, Any]]) -> float:
        xs = [float(o["position_xyz"][0]) for o in seg]
        zs = [float(o["position_xyz"][2]) for o in seg]
        return math.hypot(max(xs) - min(xs), max(zs) - min(zs))

    for obs in observations[1:]:
        prev = current_seg[-1]
        p0, p1 = prev["position_xyz"], obs["position_xyz"]
        step_m = math.hypot(float(p1[0]) - float(p0[0]), float(p1[2]) - float(p0[2]))
        door_cross = bool(obs.get("doorway_crossing", False))
        wall_cross = bool(obs.get("wall_boundary_crossed", False))
        open_plan = bool(obs.get("open_plan_transition", False))
        # Rotation alone (tiny translation) NEVER creates a new room!
        pure_rotation = step_m < 0.20 and _seg_displacement(current_seg) < min_translation_for_new_room_m

        should_split = False
        split_reason = ""
        if not pure_rotation and (door_cross or wall_cross):
            should_split = True
            split_reason = "doorway_crossing" if door_cross else "wall_boundary_crossed"
        elif open_plan and step_m >= 0.45:
            # Record alternative merged open-plan hypothesis while allowing optional split
            alt_hypotheses.append({
                "frame_idx": int(obs.get("frame_idx", 0)),
                "hypothesis": "keep_merged_open_plan",
                "reason": "gradual_open_plan_transition_without_doorway",
            })
            should_split = True
            split_reason = "open_plan_transition"

        if should_split and len(current_seg) >= min_frames_per_room:
            segments.append(current_seg)
            current_seg = [obs]
            current_seg[0] = {**obs, "_split_reason": split_reason}
        else:
            current_seg.append(obs)

    segments.append(current_seg)

    assignments: list[dict[str, Any]] = []
    revisits: list[dict[str, Any]] = []
    seen_room_ids: set[str] = {rid for rid, _ in known_polys}

    for seg_idx, seg in enumerate(segments):
        pts = [(float(o["position_xyz"][0]), float(o["position_xyz"][2])) for o in seg]
        cx = sum(p[0] for p in pts) / len(pts)
        cz = sum(p[1] for p in pts) / len(pts)
        centroid = Point(cx, cz)

        # Build bounding polygon or use provided room polygon hint
        hint_poly = next((Polygon(o["floor_polygon_xz"]) for o in seg if o.get("floor_polygon_xz")), None)
        if hint_poly is not None and hint_poly.is_valid and hint_poly.area > 0.2:
            seg_poly = hint_poly
        else:
            xs = [p[0] for p in pts]
            zs = [p[1] for p in pts]
            pad_x = 0.65 if len(pts) > 1 else 1.0
            pad_z = 0.65 if len(pts) > 1 else 1.0
            corr_w = [float(o["corridor_width_m"]) for o in seg if o.get("corridor_width_m") is not None]
            if corr_w:
                hw = max(0.45, 0.5 * min(corr_w))
                if (max(xs) - min(xs)) >= (max(zs) - min(zs)):
                    pad_z = hw
                else:
                    pad_x = hw
            seg_poly = Polygon([
                [min(xs) - pad_x, min(zs) - pad_z],
                [max(xs) + pad_x, min(zs) - pad_z],
                [max(xs) + pad_x, max(zs) + pad_z],
                [min(xs) - pad_x, max(zs) + pad_z],
            ])

        # Check overlap with already-discovered rooms (revisit detection!)
        matched_rid: str | None = None
        best_ov = 0.0
        for rid, kpoly in known_polys:
            inter = float(seg_poly.intersection(kpoly.buffer(revisit_overlap_buffer_m)).area)
            iou = inter / max(1e-6, float(seg_poly.union(kpoly).area))
            inside_frac = sum(1 for px, pz in pts if kpoly.buffer(revisit_overlap_buffer_m).covers(Point(px, pz))) / len(pts)
            # Strict guard: only merge if centroid is inside OR substantial IoU
            if (kpoly.buffer(revisit_overlap_buffer_m).covers(centroid) and inside_frac >= 0.60) or iou >= 0.45:
                if max(iou, inside_frac) > best_ov:
                    best_ov = max(iou, inside_frac)
                    matched_rid = rid

        cats: list[str] = []
        for o in seg:
            cats.extend(o.get("room_objects") or [])

        if matched_rid is not None:
            revisits.append({
                "segment_idx": seg_idx,
                "room_id": matched_rid,
                "start_frame": int(seg[0].get("frame_idx", 0)),
                "end_frame": int(seg[-1].get("frame_idx", 0)),
                "overlap_score": round(best_ov, 4),
            })
            for rm in rooms_out:
                if rm["room_id"] == matched_rid:
                    rm["revisit_count"] = int(rm.get("revisit_count", 1)) + 1
                    rm["frame_indices"] = sorted(set([*(rm.get("frame_indices") or []), *(int(o.get("frame_idx", 0)) for o in seg)]))
            assignments.append({
                "segment_idx": seg_idx,
                "room_id": matched_rid,
                "is_revisit": True,
                "frame_count": len(seg),
            })
            continue

        area_m2, aspect, min_span = _polygon_metrics(seg_poly)
        label_info = infer_room_type_conservative(
            area_m2=area_m2,
            aspect_ratio=aspect,
            min_span_m=min_span,
            object_categories=cats,
            has_open_boundary=any(bool(o.get("open_plan_transition")) for o in seg),
        )
        rid = make_stable_id("room", label_info["room_type"], seg_idx, int(seg[0].get("frame_idx", 0)))
        while rid in seen_room_ids:
            rid = rid + "_b"
        seen_room_ids.add(rid)
        known_polys.append((rid, seg_poly))
        poly_coords = [[round(float(x), 4), round(float(z), 4)] for x, z in list(seg_poly.exterior.coords)[:-1]]
        room_rec = {
            "room_id": rid,
            "room_type": label_info["room_type"],
            "room_type_confidence": label_info["confidence"],
            "alternative_room_types": label_info["alternatives"],
            "floor_polygon_world_xz": poly_coords,
            "area_m2": round(area_m2, 4),
            "aspect_ratio": round(aspect, 3),
            "min_span_m": round(min_span, 3),
            "frame_indices": [int(o.get("frame_idx", 0)) for o in seg],
            "revisit_count": 1,
            "object_categories": sorted(set(c.lower() for c in cats)),
            "ownership_confidence": 0.88 if len(seg) >= 3 else 0.55,
        }
        rooms_out.append(room_rec)
        assignments.append({
            "segment_idx": seg_idx,
            "room_id": rid,
            "is_revisit": False,
            "frame_count": len(seg),
        })

    return {
        "rooms": rooms_out,
        "room_count": len(rooms_out),
        "assignments": assignments,
        "revisits": revisits,
        "alternative_hypotheses": alt_hypotheses,
    }

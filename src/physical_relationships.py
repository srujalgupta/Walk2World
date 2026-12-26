"""Hierarchical physical relationship & OBB collision audit engine (Engine V2.6.3).

Strictly separates:
1. Raw observed bounding-box overlap (using `observed_extent_whd_m` when present).
2. Physical collider / OBB overlap (using thin-surface `size_whd` & oriented footprints).
3. Intentional attachments & assembly membership (never claimed as "resolved"
   if real unmodeled solid interpenetration remains).
4. Unresolved physical collisions kept visible for review.
"""
from __future__ import annotations

from itertools import combinations
from typing import Any

from shapely.geometry import Polygon

from src.validation.playability import footprint


def _box_footprint_with_size(prop: dict[str, Any], size_whd: list[float]) -> Polygon:
    tmp = dict(prop)
    tmp["size_whd"] = size_whd
    return footprint(tmp)


def _overlap_metrics(
    a: dict[str, Any],
    b: dict[str, Any],
    size_a: list[float],
    size_b: list[float],
) -> dict[str, float] | None:
    pa = _box_footprint_with_size(a, size_a)
    pb = _box_footprint_with_size(b, size_b)
    inter_area = float(pa.intersection(pb).area)
    if inter_area <= 1e-4:
        return None
    ya0, yb0 = float(a.get("elevation_m", 0.0)), float(b.get("elevation_m", 0.0))
    ha, hb = float(size_a[1]), float(size_b[1])
    v_ov = min(ya0 + ha, yb0 + hb) - max(ya0, yb0)
    if v_ov <= 0.005:
        return None
    vol = inter_area * v_ov
    union_area = max(1e-6, float(pa.area + pb.area - inter_area))
    min_area = max(1e-6, min(float(pa.area), float(pb.area)))
    return {
        "intersection_area_m2": round(inter_area, 5),
        "vertical_overlap_m": round(v_ov, 4),
        "intersection_volume_m3": round(vol, 5),
        "footprint_iou": round(inter_area / union_area, 4),
        "containment_min": round(inter_area / min_area, 4),
        "vertical_overlap_frac": round(v_ov / max(1e-6, min(ha, hb)), 4),
    }


def _raw_stage_prop_and_size(prop: dict[str, Any]) -> tuple[dict[str, Any], list[float]]:
    """Return atomic pre-thin-surface observation geometry (NEVER mixing moved center + raw size)."""
    raw = prop.get("raw_observation_geometry")
    if isinstance(raw, dict) and raw.get("center_xyz") and raw.get("size_whd"):
        snap = dict(prop)
        snap["center_xyz"] = list(raw["center_xyz"])
        snap["size_whd"] = list(raw["size_whd"])
        snap["yaw_deg"] = raw.get("yaw_deg", prop.get("yaw_deg", 0.0))
        snap["elevation_m"] = raw.get("elevation_m", prop.get("elevation_m", 0.0))
        return snap, list(raw["size_whd"])
    return prop, list(prop.get("observed_extent_whd_m") or prop["size_whd"])


def audit_physical_relationships_v263(
    props: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compare stage-pure raw observed-extent overlaps against oriented physical-collider overlaps."""
    raw_pairs: list[dict[str, Any]] = []
    phys_pairs: list[dict[str, Any]] = []
    counts_by_class: dict[str, int] = {}

    raw_total_vol = 0.0
    phys_total_vol = 0.0
    intentional_count = 0
    assembly_member_count = 0
    grazing_count = 0
    unresolved_collision_count = 0
    review_count = 0

    for a, b in combinations(props, 2):
        raw_a, raw_sa = _raw_stage_prop_and_size(a)
        raw_b, raw_sb = _raw_stage_prop_and_size(b)
        phys_sa = list(a.get("collider_size_whd") or a["size_whd"])
        phys_sb = list(b.get("collider_size_whd") or b["size_whd"])

        raw_m = _overlap_metrics(raw_a, raw_b, raw_sa, raw_sb)
        phys_m = _overlap_metrics(a, b, phys_sa, phys_sb)
        if raw_m:
            raw_total_vol += raw_m["intersection_volume_m3"]
            raw_pairs.append({
                "a": a["id"],
                "b": b["id"],
                "volume_m3": raw_m["intersection_volume_m3"],
                "vertical_overlap_m": raw_m["vertical_overlap_m"],
            })
        if not phys_m:
            continue

        phys_total_vol += phys_m["intersection_volume_m3"]
        ca, cb = str(a.get("category", "")).lower(), str(b.get("category", "")).lower()
        cats = {ca, cb}
        vol = phys_m["intersection_volume_m3"]
        v_ov = phys_m["vertical_overlap_m"]
        v_frac = phys_m["vertical_overlap_frac"]
        cont = phys_m["containment_min"]

        same_assembly = bool(a.get("assembly_id") and a.get("assembly_id") == b.get("assembly_id"))
        attached_pair = (a.get("attached_to") == b["id"]) or (b.get("attached_to") == a["id"])
        thin_involved = (a.get("physical_geometry_kind") == "thin_surface") or (b.get("physical_geometry_kind") == "thin_surface")

        if attached_pair and thin_involved:
            rel_class = "attached_thin_component"
            intentional_count += 1
        elif "counter" in cats and "sink" in cats and v_ov <= 0.18 and cont >= 0.65:
            rel_class = "embedded_sink_in_counter"
            intentional_count += 1
        elif "counter" in cats and (cats & {"stove", "microwave", "appliance"}):
            if v_ov <= 0.04:
                rel_class = "resting_on_counter"
                intentional_count += 1
            elif v_frac >= 0.50 and v_ov > 0.08:
                rel_class = "physical_collision_unresolved"
                unresolved_collision_count += 1
            else:
                rel_class = "partially_embedded_appliance_review"
                review_count += 1
        elif same_assembly and cats.issubset({"cabinet", "wardrobe", "bookshelf"}):
            rel_class = "assembly_member_panel_review"
            assembly_member_count += 1
            review_count += 1
        elif vol <= 0.015 or (v_ov <= 0.05 and cont < 0.35):
            rel_class = "grazing_contact_review"
            grazing_count += 1
        elif "chair" in cats and (cats & {"cabinet", "wardrobe", "desk"}):
            rel_class = "chair_adjacent_review"
            review_count += 1
        else:
            rel_class = "physical_collision_unresolved"
            unresolved_collision_count += 1

        counts_by_class[rel_class] = counts_by_class.get(rel_class, 0) + 1
        phys_pairs.append({
            "a": a["id"],
            "b": b["id"],
            "category_a": ca,
            "category_b": cb,
            "relationship": rel_class,
            "same_assembly": same_assembly,
            "assembly_id": a.get("assembly_id") if same_assembly else None,
            "raw_volume_m3": raw_m["intersection_volume_m3"] if raw_m else 0.0,
            "physical_volume_m3": vol,
            "vertical_overlap_m": v_ov,
            "footprint_iou": phys_m["footprint_iou"],
            "containment_min": cont,
        })

    phys_pairs.sort(key=lambda r: r["physical_volume_m3"], reverse=True)
    raw_pairs.sort(key=lambda r: r["volume_m3"], reverse=True)

    return {
        "schema": "w2w_physical_relationships_v263",
        "raw_observed_overlap_count": len(raw_pairs),
        "raw_observed_overlap_vol_m3": round(raw_total_vol, 5),
        "physical_overlap_count": len(phys_pairs),
        "physical_overlap_vol_m3": round(phys_total_vol, 5),
        "intentional_attachments": intentional_count,
        "assembly_member_overlaps": assembly_member_count,
        "grazing_contacts": grazing_count,
        "review_overlaps": review_count,
        "unresolved_collisions": unresolved_collision_count,
        "counts_by_class": counts_by_class,
        "raw_pairs": raw_pairs,
        "physical_pairs": phys_pairs,
    }

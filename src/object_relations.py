"""Structured semantic duplicate analysis & physical support relationships for props.

Pure read-only analysis over manifest props (with optional opt-in deduplication
helper that preserves all merged source observations). Never silently deletes
legitimate adjacent or repeated-class furniture.
"""
from __future__ import annotations

from copy import deepcopy
from itertools import combinations
from typing import Any

import numpy as np

from src.validation.playability import footprint

COMPATIBLE_CROSS_CATEGORY_PAIRS = {
    frozenset(("desk", "counter")),
    frozenset(("desk", "table")),
    frozenset(("refrigerator", "wardrobe")),
    frozenset(("cabinet", "bookshelf")),
    frozenset(("tv", "monitor")),
}

SURFACE_SUPPORT_CATEGORIES = {
    "bed", "desk", "table", "counter", "cabinet", "sofa", "shelf", "bookshelf", "chair",
}


def _observation_frame_set(prop: dict[str, Any]) -> set[int]:
    ev = prop.get("reconstruction_evidence")
    if not isinstance(ev, dict):
        return set()
    frames = ev.get("supporting_frames")
    if isinstance(frames, list):
        return {int(f) for f in frames if isinstance(f, (int, float))}
    obs = ev.get("observations")
    if isinstance(obs, list):
        return {int(o["frame_index"]) for o in obs if isinstance(o, dict) and o.get("frame_index") is not None}
    return set()


def analyze_cross_category_duplicates(
    props: list[dict[str, Any]],
    *,
    min_iou: float = 0.78,
    min_vertical_overlap_frac: float = 0.78,
    max_elevation_diff_m: float = 0.08,
    min_volume_ratio: float = 0.45,
    allow_contained_high_frame_overlap: bool = False,
) -> list[dict[str, Any]]:
    """Detect high-evidence duplicate detections of a single physical object across compatible labels.

    Evaluates 3D footprint IoU, containment, vertical overlap, elevation alignment,
    volume ratio, and multi-view frame correspondence. Returns explainable review
    records without mutating the input list.
    """
    shapes = {p["id"]: footprint(p) for p in props}
    findings: list[dict[str, Any]] = []

    for a, b in combinations(props, 2):
        cat_a, cat_b = a.get("category", ""), b.get("category", "")
        if cat_a != cat_b and frozenset((cat_a, cat_b)) not in COMPATIBLE_CROSS_CATEGORY_PAIRS:
            continue
        pa, pb = shapes[a["id"]], shapes[b["id"]]
        inter_area = pa.intersection(pb).area
        if inter_area <= 1e-4:
            continue
        union_area = max(1e-6, pa.area + pb.area - inter_area)
        min_area = max(1e-6, min(float(pa.area), float(pb.area)))
        iou = float(inter_area / union_area)
        containment_min = float(inter_area / min_area)
        eff_min_iou = min(min_iou, 0.72) if allow_contained_high_frame_overlap else min_iou
        if iou < eff_min_iou:
            continue

        ya0 = float(a.get("elevation_m", 0.0))
        yb0 = float(b.get("elevation_m", 0.0))
        ha = float(a["size_whd"][1])
        hb = float(b["size_whd"][1])
        ya1, yb1 = ya0 + ha, yb0 + hb
        v_ov = min(ya1, yb1) - max(ya0, yb0)
        if v_ov <= 0.01:
            continue
        v_frac = float(v_ov / max(1e-6, min(ha, hb)))
        vol_a = pa.area * ha
        vol_b = pb.area * hb
        vol_ratio = float(min(vol_a, vol_b) / max(1e-6, max(vol_a, vol_b)))
        elev_diff = abs(ya0 - yb0)

        if v_frac < min_vertical_overlap_frac or elev_diff > max_elevation_diff_m or vol_ratio < min_volume_ratio:
            continue

        frames_a = _observation_frame_set(a)
        frames_b = _observation_frame_set(b)
        shared_frames = sorted(frames_a & frames_b)
        min_frames = min(len(frames_a), len(frames_b))
        frame_overlap = (len(shared_frames) / min_frames) if min_frames > 0 else None

        # Prefer higher confidence, then larger observed volume
        conf_a, conf_b = float(a.get("confidence", 0.0)), float(b.get("confidence", 0.0))
        if (conf_a, vol_a) >= (conf_b, vol_b):
            keep, drop = a, b
        else:
            keep, drop = b, a

        classic_same = bool(frame_overlap is not None and frame_overlap >= 0.5 and iou >= 0.80)
        contained_same = bool(
            allow_contained_high_frame_overlap
            and frame_overlap is not None
            and frame_overlap >= 0.75
            and iou >= 0.72
            and containment_min >= 0.90
            and v_frac >= 0.85
            and elev_diff <= max_elevation_diff_m
        )
        high_conf_same_obj = classic_same or contained_same
        findings.append({
            "keep_id": keep["id"],
            "keep_category": keep.get("category"),
            "keep_confidence": round(float(keep.get("confidence", 0.0)), 3),
            "duplicate_id": drop["id"],
            "duplicate_category": drop.get("category"),
            "duplicate_confidence": round(float(drop.get("confidence", 0.0)), 3),
            "footprint_iou": round(iou, 4),
            "containment_min": round(containment_min, 4),
            "vertical_overlap_frac": round(v_frac, 4),
            "elevation_diff_m": round(elev_diff, 4),
            "volume_ratio": round(vol_ratio, 4),
            "shared_frames": shared_frames,
            "frame_overlap_ratio": round(frame_overlap, 4) if frame_overlap is not None else None,
            "match_rule": "classic_iou_080" if classic_same else ("contained_high_frame_overlap_v28" if contained_same else "below_merge_threshold"),
            "classification": "same_object_multi_label" if high_conf_same_obj else "suspected_duplicate_review",
        })
    return findings


def analyze_upper_cabinet_duplicates(
    props: list[dict[str, Any]],
    *,
    min_elev_m: float = 0.90,
    min_iou: float = 0.48,
    min_containment: float = 0.65,
    min_vertical_overlap_frac: float = 0.55,
) -> list[dict[str, Any]]:
    """Detect overlapping same-tier elevated storage duplicates (e.g. double wall cupboards).

    Preserves vertically stacked disjoint tiers and adjacent side-by-side cabinets.
    """
    storage_cats = {"cabinet", "wardrobe", "bookshelf"}
    shapes = {p["id"]: footprint(p) for p in props}
    findings: list[dict[str, Any]] = []
    for a, b in combinations(props, 2):
        if a.get("category") not in storage_cats or b.get("category") not in storage_cats:
            continue
        ya0 = float(a.get("elevation_m", 0.0))
        yb0 = float(b.get("elevation_m", 0.0))
        if min(ya0, yb0) < min_elev_m:
            continue
        pa, pb = shapes[a["id"]], shapes[b["id"]]
        inter = float(pa.intersection(pb).area)
        if inter <= 1e-4:
            continue
        min_a = max(1e-6, min(float(pa.area), float(pb.area)))
        iou = inter / max(1e-6, float(pa.area) + float(pb.area) - inter)
        cont = inter / min_a
        if iou < min_iou and cont < min_containment:
            continue
        ha, hb = float(a["size_whd"][1]), float(b["size_whd"][1])
        v_ov = min(ya0 + ha, yb0 + hb) - max(ya0, yb0)
        v_frac = v_ov / max(1e-6, min(ha, hb))
        if v_frac < min_vertical_overlap_frac:
            continue
        conf_a, conf_b = float(a.get("confidence", 0.0)), float(b.get("confidence", 0.0))
        keep, drop = (a, b) if (conf_a, pa.area) >= (conf_b, pb.area) else (b, a)
        findings.append({
            "keep_id": keep["id"],
            "keep_category": keep.get("category"),
            "keep_confidence": round(float(keep.get("confidence", 0.0)), 3),
            "duplicate_id": drop["id"],
            "duplicate_category": drop.get("category"),
            "duplicate_confidence": round(float(drop.get("confidence", 0.0)), 3),
            "footprint_iou": round(iou, 4),
            "containment_min": round(cont, 4),
            "vertical_overlap_frac": round(v_frac, 4),
            "classification": "upper_cabinet_duplicate",
        })
    return findings


def analyze_split_storage_duplicates(
    props: list[dict[str, Any]],
    *,
    min_containment: float = 0.50,
    min_intersection_vol_m3: float = 0.12,
    min_height_ratio: float = 0.80,
    min_vertical_overlap_frac: float = 0.80,
    max_elevation_diff_m: float = 0.08,
) -> list[dict[str, Any]]:
    """Detect tall compatible storage/appliance split duplicates (e.g. mirrored wardrobe/fridge).

    Catches objects split across adjacent panels or viewing angles where 2D IoU is
    moderate (e.g. 0.30..0.77) but containment, height match, floor elevation,
    intersection volume, and shared frame evidence strongly point to one entity.
    """
    compat_pairs = {
        frozenset(("refrigerator", "wardrobe")),
        frozenset(("refrigerator", "cabinet")),
        frozenset(("cabinet", "wardrobe")),
    }
    shapes = {p["id"]: footprint(p) for p in props}
    findings: list[dict[str, Any]] = []
    for a, b in combinations(props, 2):
        ca, cb = str(a.get("category", "")), str(b.get("category", ""))
        if ca != cb and frozenset((ca, cb)) not in compat_pairs:
            continue
        ya0, yb0 = float(a.get("elevation_m", 0.0)), float(b.get("elevation_m", 0.0))
        if abs(ya0 - yb0) > max_elevation_diff_m:
            continue
        ha, hb = float(a["size_whd"][1]), float(b["size_whd"][1])
        h_ratio = min(ha, hb) / max(1e-6, max(ha, hb))
        if min(ha, hb) < 1.10 or h_ratio < min_height_ratio:
            continue
        v_ov = min(ya0 + ha, yb0 + hb) - max(ya0, yb0)
        v_frac = v_ov / max(1e-6, min(ha, hb))
        if v_frac < min_vertical_overlap_frac:
            continue
        pa, pb = shapes[a["id"]], shapes[b["id"]]
        inter = float(pa.intersection(pb).area)
        if inter <= 1e-4:
            continue
        union = max(1e-6, float(pa.area + pb.area - inter))
        min_a = max(1e-6, min(float(pa.area), float(pb.area)))
        iou = inter / union
        cont = inter / min_a
        ivol = inter * v_ov
        frames_a, frames_b = _observation_frame_set(a), _observation_frame_set(b)
        shared = sorted(frames_a & frames_b)
        if not shared:
            continue
        if cont < min_containment or ivol < min_intersection_vol_m3:
            continue
        conf_a, conf_b = float(a.get("confidence", 0.0)), float(b.get("confidence", 0.0))
        # Prefer wardrobe/cabinet when a mirror-bearing unit triggered a refrigerator label alongside more frames
        score_a = (1 if ca in {"wardrobe", "cabinet"} else 0, len(frames_a), conf_a, float(pa.area))
        score_b = (1 if cb in {"wardrobe", "cabinet"} else 0, len(frames_b), conf_b, float(pb.area))
        keep, drop = (a, b) if score_a >= score_b else (b, a)
        findings.append({
            "keep_id": keep["id"],
            "keep_category": keep.get("category"),
            "keep_confidence": round(float(keep.get("confidence", 0.0)), 3),
            "duplicate_id": drop["id"],
            "duplicate_category": drop.get("category"),
            "duplicate_confidence": round(float(drop.get("confidence", 0.0)), 3),
            "footprint_iou": round(iou, 4),
            "containment_min": round(cont, 4),
            "height_ratio": round(h_ratio, 4),
            "vertical_overlap_frac": round(v_frac, 4),
            "intersection_volume_m3": round(ivol, 5),
            "shared_frames": shared,
            "classification": "split_storage_duplicate",
        })
    return findings


def merge_confirmed_duplicates(
    props: list[dict[str, Any]],
    *,
    min_frame_overlap: float = 0.5,
    include_upper_cabinets: bool = False,
    include_split_storage: bool = False,
    allow_contained_high_frame_overlap: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Merge only high-evidence same-object multi-label duplicates, preserving provenance."""
    findings = analyze_cross_category_duplicates(
        props, allow_contained_high_frame_overlap=allow_contained_high_frame_overlap,
    )
    upper_findings = analyze_upper_cabinet_duplicates(props) if include_upper_cabinets else []
    split_findings = analyze_split_storage_duplicates(props) if include_split_storage else []
    dropped: dict[str, dict[str, Any]] = {}
    merge_targets: dict[str, list[dict[str, Any]]] = {}
    for f in findings:
        if f["classification"] != "same_object_multi_label":
            continue
        if (f["frame_overlap_ratio"] or 0.0) < min_frame_overlap:
            continue
        dup_id = f["duplicate_id"]
        keep_id = f["keep_id"]
        if dup_id in dropped or keep_id in dropped:
            continue
        dropped[dup_id] = f
        merge_targets.setdefault(keep_id, []).append(f)
    for f in upper_findings + split_findings:
        dup_id = f["duplicate_id"]
        keep_id = f["keep_id"]
        if dup_id in dropped or keep_id in dropped:
            continue
        dropped[dup_id] = f
        merge_targets.setdefault(keep_id, []).append(f)

    by_id = {p["id"]: p for p in props}
    merged_props: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []
    for p in props:
        if p["id"] in dropped:
            continue
        item = deepcopy(p)
        if p["id"] in merge_targets:
            alts = item.setdefault("alternative_semantic_labels", [])
            for f in merge_targets[p["id"]]:
                dup_prop = by_id[f["duplicate_id"]]
                alts.append({
                    "merged_from_id": f["duplicate_id"],
                    "category": f["duplicate_category"],
                    "confidence": f["duplicate_confidence"],
                    "footprint_iou": f["footprint_iou"],
                    "shared_frames": f.get("shared_frames", []),
                    "classification": f["classification"],
                    "observations": (dup_prop.get("reconstruction_evidence") or {}).get("observations", []),
                })
                audit.append(f)
        merged_props.append(item)
    return merged_props, audit


def classify_scene_overlaps(props: list[dict[str, Any]]) -> dict[str, Any]:
    """Produce a structured pairwise 3D overlap classification report for any room."""
    shapes = {p["id"]: footprint(p) for p in props}
    pairs: list[dict[str, Any]] = []
    counts: dict[str, int] = {}
    for a, b in combinations(props, 2):
        inter = float(shapes[a["id"]].intersection(shapes[b["id"]]).area)
        if inter <= 1e-4:
            continue
        ya0, yb0 = float(a.get("elevation_m", 0.0)), float(b.get("elevation_m", 0.0))
        ha, hb = float(a["size_whd"][1]), float(b["size_whd"][1])
        v_ov = min(ya0 + ha, yb0 + hb) - max(ya0, yb0)
        if v_ov <= 0.005:
            continue
        union = max(1e-6, float(shapes[a["id"]].area + shapes[b["id"]].area - inter))
        min_a = max(1e-6, min(float(shapes[a["id"]].area), float(shapes[b["id"]].area)))
        iou = inter / union
        cont = inter / min_a
        cats = {str(a.get("category", "")), str(b.get("category", ""))}
        v_frac = v_ov / max(1e-6, min(ha, hb))
        if a.get("category") == b.get("category") and min(ya0, yb0) >= 0.90 and a.get("category") in {"cabinet", "wardrobe", "bookshelf"} and (iou >= 0.48 or cont >= 0.65):
            cls = "upper_cabinet_duplicate"
        elif a.get("category") == b.get("category") and iou >= 0.45:
            cls = "duplicate_detection"
        elif "counter" in cats and "sink" in cats and v_ov <= 0.18 and cont >= 0.65:
            cls = "embedded_sink_in_counter"
        elif "counter" in cats and (cats & {"sink", "stove", "microwave", "appliance"}):
            # Never pass an appliance blindly because of its category name: inspect actual vertical penetration!
            if v_ov <= 0.04:
                cls = "resting_on_counter"
            elif v_frac >= 0.50 and v_ov > 0.08:
                cls = "invalid_appliance_interpenetration"
            else:
                cls = "partially_embedded_appliance_review"
        elif "counter" in cats and "cabinet" in cats and max(ya0, yb0) <= 0.15:
            cls = "built_in_base_cabinet"
        elif "counter" in cats and "cabinet" in cats and max(ya0, yb0) >= 1.0:
            cls = "wall_mounted_object"
        elif "bed" in cats and ("tv" in cats or "laptop" in cats):
            cls = "valid_stacking"
        elif cats in ({"desk", "counter"}, {"desk", "table"}, {"refrigerator", "wardrobe"}) and iou >= 0.78:
            cls = "duplicate_detection"
        elif cats in ({"refrigerator", "wardrobe"}, {"refrigerator", "cabinet"}, {"cabinet", "wardrobe"}) and cont >= 0.50 and (inter * v_ov) >= 0.12:
            cls = "split_storage_duplicate"
        elif (inter * v_ov) < 0.02 and cont < 0.12:
            cls = "grazing_contact_review"
        else:
            cls = "physical_collision_or_uncertain"
        counts[cls] = counts.get(cls, 0) + 1
        pairs.append({
            "a": a["id"],
            "b": b["id"],
            "categories": sorted(cats),
            "iou_2d": round(iou, 4),
            "containment_min": round(cont, 4),
            "horizontal_area_m2": round(inter, 4),
            "vertical_overlap_m": round(v_ov, 4),
            "vertical_overlap_frac_min_height": round(v_frac, 4),
            "intersection_volume_m3": round(inter * v_ov, 5),
            "classification": cls,
        })
    problem_count = sum(counts.get(k, 0) for k in (
        "duplicate_detection",
        "upper_cabinet_duplicate",
        "split_storage_duplicate",
        "invalid_appliance_interpenetration",
        "physical_collision_or_uncertain",
    ))
    review_count = sum(counts.get(k, 0) for k in ("partially_embedded_appliance_review", "grazing_contact_review"))
    return {
        "total_overlaps": len(pairs),
        "problematic_overlaps": problem_count,
        "review_overlaps": review_count,
        "grazing_contacts": counts.get("grazing_contact_review", 0),
        "counts_by_class": counts,
        "pairs": pairs,
    }


def audit_entrance_orientation(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """Compute entrance-relative left/right/forward layout for every doorway (Phase 9)."""
    import math
    results: list[dict[str, Any]] = []
    props = manifest.get("props", [])
    for w in manifest.get("walls", []):
        ax, az = float(w["start_xz"][0]), float(w["start_xz"][1])
        bx, bz = float(w["end_xz"][0]), float(w["end_xz"][1])
        wl = math.hypot(bx - ax, bz - az)
        if wl < 1e-4:
            continue
        ux, uz = (bx - ax) / wl, (bz - az) / wl
        # CW exterior -> inward normal pointing into room is (uz, -ux)
        in_x, in_z = uz, -ux
        # Right-handed +Y up: left = up x forward = (in_z, -in_x) in XZ plane
        left_x, left_z = in_z, -in_x
        for o in w.get("openings", []):
            if o.get("type") != "door":
                continue
            mid = float(o["offset_m"]) + 0.5 * float(o["width_m"])
            dx, dz = ax + ux * mid, az + uz * mid
            items = []
            for p in props:
                px, pz = float(p["center_xyz"][0]), float(p["center_xyz"][2])
                rx, rz = px - dx, pz - dz
                fwd = rx * in_x + rz * in_z
                lft = rx * left_x + rz * left_z
                side = "left" if lft > 0.15 else ("right" if lft < -0.15 else "center")
                items.append({
                    "id": p["id"],
                    "category": p["category"],
                    "forward_m": round(fwd, 3),
                    "left_m": round(lft, 3),
                    "side": side,
                })
            results.append({
                "wall_id": w["id"],
                "door_id": o["id"],
                "door_center_xz": [round(dx, 3), round(dz, 3)],
                "inward_normal_xz": [round(in_x, 4), round(in_z, 4)],
                "left_vector_xz": [round(left_x, 4), round(left_z, 4)],
                "props_relative": items,
            })
    return results


# --- Engine V2.6.1 Relationship & Overlap Extensions ---


def merge_overlapping_same_wall_storage_v261(
    props: list[dict[str, Any]],
    *,
    min_intersection_vol_m3: float = 0.10,
    min_vertical_overlap_m: float = 0.90,
    min_containment: float = 0.35,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Merge clearly overlapping same-wall wardrobe/cabinet clusters sharing raw storage intent.

    Distinct from side-by-side cabinets: requires large 3D intersection volume, tall
    vertical overlap, floor alignment, compatible wardrobe/cabinet raw labels, and at
    least one shared or immediately adjacent observation frame. Preserves merged
    observations and full provenance.
    """
    storage_cats = {"cabinet", "wardrobe"}
    shapes = {p["id"]: footprint(p) for p in props}
    candidates: list[dict[str, Any]] = []
    for a, b in combinations(props, 2):
        ca, cb = str(a.get("category", "")).lower(), str(b.get("category", "")).lower()
        if ca not in storage_cats or cb not in storage_cats:
            continue
        ya0, yb0 = float(a.get("elevation_m", 0.0)), float(b.get("elevation_m", 0.0))
        if abs(ya0 - yb0) > 0.10:
            continue
        ha, hb = float(a["size_whd"][1]), float(b["size_whd"][1])
        v_ov = min(ya0 + ha, yb0 + hb) - max(ya0, yb0)
        if v_ov < min_vertical_overlap_m:
            continue
        pa, pb = shapes[a["id"]], shapes[b["id"]]
        inter = float(pa.intersection(pb).area)
        if inter <= 1e-4:
            continue
        ivol = inter * v_ov
        cont = inter / max(1e-6, min(float(pa.area), float(pb.area)))
        if ivol < min_intersection_vol_m3 or cont < min_containment:
            continue
        fa, fb = _observation_frame_set(a), _observation_frame_set(b)
        shared = sorted(fa & fb)
        adj = any(abs(i - j) <= 1 for i in fa for j in fb) if (fa and fb) else False
        if not shared and not adj:
            continue
        # Ensure both carry compatible wardrobe/cabinet labels
        def _raws(p: dict[str, Any]) -> str:
            return " ".join(str(o.get("raw_label", "")).lower() for o in ((p.get("reconstruction_evidence") or {}).get("observations") or []))
        if not (("wardrobe" in _raws(a) and "wardrobe" in _raws(b)) or ca == cb):
            continue
        # Prefer the larger, higher-confidence observed cluster (never discard coverage!)
        score_a = (float(a.get("confidence", 0.0)) * 0.5 + min(1.0, float(pa.area)) * 0.5, float(pa.area) * ha)
        score_b = (float(b.get("confidence", 0.0)) * 0.5 + min(1.0, float(pb.area)) * 0.5, float(pb.area) * hb)
        keep, drop = (a, b) if score_a >= score_b else (b, a)
        candidates.append({
            "keep_id": keep["id"],
            "keep_category": keep.get("category"),
            "duplicate_id": drop["id"],
            "duplicate_category": drop.get("category"),
            "intersection_volume_m3": round(ivol, 5),
            "containment_min": round(cont, 4),
            "vertical_overlap_m": round(v_ov, 4),
            "shared_frames": shared,
            "adjacent_frames": adj,
            "classification": "same_wall_overlapping_storage",
        })

    if not candidates:
        return [deepcopy(p) for p in props], []

    dropped: dict[str, dict[str, Any]] = {}
    targets: dict[str, list[dict[str, Any]]] = {}
    for f in sorted(candidates, key=lambda r: r["intersection_volume_m3"], reverse=True):
        kid, did = f["keep_id"], f["duplicate_id"]
        if kid in dropped or did in dropped:
            continue
        dropped[did] = f
        targets.setdefault(kid, []).append(f)

    by_id = {p["id"]: p for p in props}
    merged: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []
    for p in props:
        if p["id"] in dropped:
            continue
        item = deepcopy(p)
        if p["id"] in targets:
            alts = item.setdefault("alternative_semantic_labels", [])
            ev = item.setdefault("reconstruction_evidence", {})
            fset = set(ev.get("supporting_frames") or [])
            for f in targets[p["id"]]:
                dp = by_id[f["duplicate_id"]]
                fset.update(_observation_frame_set(dp))
                alts.append({
                    "merged_from_id": f["duplicate_id"],
                    "category": f["duplicate_category"],
                    "confidence": round(float(dp.get("confidence", 0.0)), 3),
                    "intersection_volume_m3": f["intersection_volume_m3"],
                    "shared_frames": f["shared_frames"],
                    "classification": f["classification"],
                    "observations": (dp.get("reconstruction_evidence") or {}).get("observations", []),
                })
                audit.append(f)
            if fset:
                ev["supporting_frames"] = sorted(fset)
        merged.append(item)
    return merged, audit


def merge_overlapping_same_wall_storage_v262(
    props: list[dict[str, Any]],
    walls_cfg: list[dict[str, Any]] | None = None,
    *,
    min_intersection_vol_m3: float = 0.12,
    min_vertical_overlap_m: float = 0.90,
    min_iou_disjoint_frames: float = 0.55,
    max_wall_dist_diff_m: float = 0.20,
    min_depth_ratio: float = 0.65,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Evidence-gated reversible storage merging (Engine V2.6.2).

    Fixes the V2.6.1 Cabinet_02 -> Cabinet_04 regression where two distinct units
    with disjoint observation frames, different depths, and different wall offsets
    were merged purely on box overlap volume + adjacent frame indices.

    Returns ``(props, merged_audit, rejected_merge_reviews)``.
    Requires:
    - Shared observation frame(s) OR high 2D footprint IoU (>= 0.55)
    - Compatible horizontal depth profile (min/max >= 0.65)
    - Compatible backing-wall offset (|d_a - d_b| <= 0.20 m when walls provided)
    Otherwise preserves both objects intact and records an ``assembly_candidate_review``.
    """
    import math as _m

    def _min_wall_dist(p: dict[str, Any]) -> float | None:
        if not walls_cfg:
            return None
        cx, _, cz = (float(v) for v in p["center_xyz"])
        best = float("inf")
        for w in walls_cfg:
            ax, az = float(w["start_xz"][0]), float(w["start_xz"][1])
            bx, bz = float(w["end_xz"][0]), float(w["end_xz"][1])
            abx, abz = bx - ax, bz - az
            den = abx * abx + abz * abz
            if den < 1e-8:
                continue
            t = max(0.0, min(1.0, ((cx - ax) * abx + (cz - az) * abz) / den))
            d = _m.hypot(cx - (ax + t * abx), cz - (az + t * abz))
            if d < best:
                best = d
        return best if best < float("inf") else None

    storage_cats = {"cabinet", "wardrobe"}
    shapes = {p["id"]: footprint(p) for p in props}
    accepted_cands: list[dict[str, Any]] = []
    rejected_reviews: list[dict[str, Any]] = []

    for a, b in combinations(props, 2):
        ca, cb = str(a.get("category", "")).lower(), str(b.get("category", "")).lower()
        if ca not in storage_cats or cb not in storage_cats:
            continue
        ya0, yb0 = float(a.get("elevation_m", 0.0)), float(b.get("elevation_m", 0.0))
        if abs(ya0 - yb0) > 0.12:
            continue
        ha, hb = float(a["size_whd"][1]), float(b["size_whd"][1])
        v_ov = min(ya0 + ha, yb0 + hb) - max(ya0, yb0)
        if v_ov < min_vertical_overlap_m:
            continue
        pa, pb = shapes[a["id"]], shapes[b["id"]]
        inter = float(pa.intersection(pb).area)
        if inter <= 1e-4:
            continue
        union = max(1e-6, float(pa.area + pb.area - inter))
        iou = inter / union
        ivol = inter * v_ov
        if ivol < min_intersection_vol_m3:
            continue

        fa, fb = _observation_frame_set(a), _observation_frame_set(b)
        shared = sorted(fa & fb)
        da = min(float(a["size_whd"][0]), float(a["size_whd"][2]))
        db = min(float(b["size_whd"][0]), float(b["size_whd"][2]))
        depth_ratio = min(da, db) / max(1e-6, max(da, db))
        wa, wb = _min_wall_dist(a), _min_wall_dist(b)
        wall_diff = abs(wa - wb) if (wa is not None and wb is not None) else 0.0

        reasons_blocked: list[str] = []
        if not shared and iou < min_iou_disjoint_frames:
            reasons_blocked.append(f"disjoint_frames_low_iou={iou:.3f}<{min_iou_disjoint_frames}")
        if depth_ratio < min_depth_ratio:
            reasons_blocked.append(f"depth_mismatch_ratio={depth_ratio:.3f}<{min_depth_ratio}")
        if wall_diff > max_wall_dist_diff_m:
            reasons_blocked.append(f"wall_offset_diff={wall_diff:.3f}m>{max_wall_dist_diff_m}")

        def _raws(p: dict[str, Any]) -> str:
            return " ".join(str(o.get("raw_label", "")).lower() for o in ((p.get("reconstruction_evidence") or {}).get("observations") or []))

        label_compat = ("wardrobe" in _raws(a) and "wardrobe" in _raws(b)) or (ca == cb)
        if not label_compat:
            reasons_blocked.append("incompatible_raw_labels")

        if reasons_blocked:
            rejected_reviews.append({
                "a_id": a["id"],
                "b_id": b["id"],
                "intersection_volume_m3": round(ivol, 5),
                "iou_2d": round(iou, 4),
                "shared_frames": shared,
                "depth_ratio": round(depth_ratio, 3),
                "wall_offset_diff_m": round(wall_diff, 3),
                "decision": "preserved_both_assembly_review",
                "reasons_blocked": reasons_blocked,
            })
            continue

        # Accept merge only when evidence passes ALL gates — prefer higher confidence + more observations
        score_a = (len(fa), float(a.get("confidence", 0.0)), float(pa.area) * ha)
        score_b = (len(fb), float(b.get("confidence", 0.0)), float(pb.area) * hb)
        keep, drop = (a, b) if score_a >= score_b else (b, a)
        accepted_cands.append({
            "keep_id": keep["id"],
            "keep_category": keep.get("category"),
            "duplicate_id": drop["id"],
            "duplicate_category": drop.get("category"),
            "intersection_volume_m3": round(ivol, 5),
            "iou_2d": round(iou, 4),
            "vertical_overlap_m": round(v_ov, 4),
            "shared_frames": shared,
            "depth_ratio": round(depth_ratio, 3),
            "wall_offset_diff_m": round(wall_diff, 3),
            "classification": "evidence_verified_storage_duplicate",
        })

    if not accepted_cands:
        return [deepcopy(p) for p in props], [], rejected_reviews

    dropped: dict[str, dict[str, Any]] = {}
    targets: dict[str, list[dict[str, Any]]] = {}
    for f in sorted(accepted_cands, key=lambda r: (len(r["shared_frames"]), r["iou_2d"]), reverse=True):
        kid, did = f["keep_id"], f["duplicate_id"]
        if kid in dropped or did in dropped:
            continue
        dropped[did] = f
        targets.setdefault(kid, []).append(f)

    by_id = {p["id"]: p for p in props}
    merged: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []
    for p in props:
        if p["id"] in dropped:
            continue
        item = deepcopy(p)
        if p["id"] in targets:
            alts = item.setdefault("alternative_semantic_labels", [])
            ev = item.setdefault("reconstruction_evidence", {})
            fset = set(ev.get("supporting_frames") or [])
            for f in targets[p["id"]]:
                dp = by_id[f["duplicate_id"]]
                fset.update(_observation_frame_set(dp))
                alts.append({
                    "merged_from_id": f["duplicate_id"],
                    "category": f["duplicate_category"],
                    "confidence": round(float(dp.get("confidence", 0.0)), 3),
                    "intersection_volume_m3": f["intersection_volume_m3"],
                    "shared_frames": f["shared_frames"],
                    "classification": f["classification"],
                    "observations": (dp.get("reconstruction_evidence") or {}).get("observations", []),
                })
                audit.append(f)
            if fset:
                ev["supporting_frames"] = sorted(fset)
        merged.append(item)
    return merged, audit, rejected_reviews


def classify_scene_overlaps_v261(props: list[dict[str, Any]]) -> dict[str, Any]:
    """Engine V2.6.1 overlap classification distinguishing attached/stacked/adjacent pairs.

    Strictly backward-compatible output structure with ``classify_scene_overlaps``.
    """
    base = classify_scene_overlaps(props)
    by_id = {p["id"]: p for p in props}
    counts: dict[str, int] = {}
    updated_pairs: list[dict[str, Any]] = []

    for pair in base["pairs"]:
        a = by_id.get(pair["a"], {})
        b = by_id.get(pair["b"], {})
        ca, cb = str(a.get("category", "")).lower(), str(b.get("category", "")).lower()
        cats = {ca, cb}
        cls = pair["classification"]
        own_a = str(a.get("room_ownership", "current_room"))
        own_b = str(b.get("room_ownership", "current_room"))

        # 1) Mirror attached/mounted onto dressing table, cabinet, or wardrobe
        if "mirror" in cats and (cats & {"cabinet", "wardrobe", "desk", "counter"}):
            mirror_p = a if ca == "mirror" else b
            host_p = b if ca == "mirror" else a
            if mirror_p.get("attached_to") == host_p.get("id") or pair["containment_min"] >= 0.55:
                cls = "mirror_on_furniture"
        # 2) Upper shelf/cabinet vertically stacked on lower storage with modest overlap
        elif ca in {"cabinet", "bookshelf"} and cb in {"cabinet", "bookshelf"} and pair["vertical_overlap_m"] <= 0.14 and pair["containment_min"] >= 0.45:
            ya, yb = float(a.get("elevation_m", 0.0)), float(b.get("elevation_m", 0.0))
            if abs(ya - yb) >= 0.85:
                cls = "vertical_stack_supported"
        # 3) Attached component declared explicitly via attached_to
        elif a.get("attached_to") == b.get("id") or b.get("attached_to") == a.get("id"):
            cls = "attached_component"
        # 4) Adjacent-room valid relationship (e.g. bathroom washbasin outside bedroom wall)
        if own_a == "adjacent_room" and own_b == "adjacent_room" and cls == "embedded_sink_in_counter":
            pair = {**pair, "room_ownership_pair": "adjacent_room"}

        # 5) Check chair vs curtain-ambiguous review flag
        if cls == "physical_collision_or_uncertain":
            if (a.get("semantic_decision_state") == "ambiguous" or b.get("semantic_decision_state") == "ambiguous") and pair["intersection_volume_m3"] <= 0.08:
                cls = "uncertain_relationship_review"

        counts[cls] = counts.get(cls, 0) + 1
        updated_pairs.append({**pair, "classification": cls, "room_ownership_a": own_a, "room_ownership_b": own_b})

    problem_count = sum(counts.get(k, 0) for k in (
        "duplicate_detection",
        "upper_cabinet_duplicate",
        "split_storage_duplicate",
        "invalid_appliance_interpenetration",
        "physical_collision_or_uncertain",
    ))
    review_count = sum(counts.get(k, 0) for k in (
        "partially_embedded_appliance_review",
        "grazing_contact_review",
        "uncertain_relationship_review",
    ))
    return {
        "total_overlaps": len(updated_pairs),
        "problematic_overlaps": problem_count,
        "review_overlaps": review_count,
        "grazing_contacts": counts.get("grazing_contact_review", 0),
        "counts_by_class": counts,
        "pairs": updated_pairs,
    }



def infer_support_relationships(
    props: list[dict[str, Any]],
    walls: list[dict[str, Any]] | None = None,
    *,
    vertical_tol_m: float = 0.055,
    horiz_snap_tol_m: float = 0.16,
    wall_mount_dist_m: float = 0.30,
) -> list[dict[str, Any]]:
    """Infer structured physical support relationships for every prop.

    Distinguishes:
    - resting_on_floor
    - resting_on_prop (laptop on bed, appliance/sink/stove/microwave on counter)
    - wall_mounted (upper cabinets/shelves/TVs near a wall)
    - unverified (floating without clear support)
    """
    shapes = {p["id"]: footprint(p) for p in props}
    relations: list[dict[str, Any]] = []

    for p in props:
        pid = p["id"]
        elev = float(p.get("elevation_m", 0.0))
        if elev <= 0.035:
            relations.append({
                "entity_id": pid,
                "relation": "resting_on_floor",
                "supported_by": "Floor",
                "vertical_gap_m": round(elev, 4),
                "horizontal_distance_m": 0.0,
            })
            continue

        # Explicit existing link takes priority
        if p.get("supported_by") or p.get("attached_to"):
            target = p.get("supported_by") or p.get("attached_to")
            relations.append({
                "entity_id": pid,
                "relation": "explicit_link",
                "supported_by": target,
                "vertical_gap_m": None,
                "horizontal_distance_m": None,
            })
            continue

        # Find best supporting prop whose top sits within vertical_tol_m of p's base
        shape_p = shapes[pid]
        best_support = None
        best_score = (float("inf"), float("inf"))  # (horiz_dist, abs_vgap)
        best_meta = None
        for q in props:
            if q["id"] == pid:
                continue
            q_top = float(q.get("elevation_m", 0.0)) + float(q["size_whd"][1])
            v_gap = elev - q_top
            if abs(v_gap) > vertical_tol_m:
                continue
            shape_q = shapes[q["id"]]
            h_dist = float(shape_p.distance(shape_q))
            if h_dist > horiz_snap_tol_m:
                continue
            # Prefer overlapping support first, then closest category-appropriate host
            cat_bonus = 0.0 if q.get("category") in SURFACE_SUPPORT_CATEGORIES else 0.08
            score = (h_dist + cat_bonus, abs(v_gap))
            if score < best_score:
                best_score = score
                best_support = q["id"]
                best_meta = (round(v_gap, 4), round(h_dist, 4), h_dist == 0.0)

        if best_support is not None:
            v_gap, h_dist, exact_overlap = best_meta
            relations.append({
                "entity_id": pid,
                "relation": "resting_on_prop" if exact_overlap else "resting_on_prop_near_edge",
                "supported_by": best_support,
                "vertical_gap_m": v_gap,
                "horizontal_distance_m": h_dist,
            })
            continue

        # Check wall mounting proximity
        best_wall = None
        best_wdist = float("inf")
        if walls:
            cx, _, cz = p["center_xyz"]
            for w in walls:
                wx0, wz0 = w["start_xz"]
                wx1, wz1 = w["end_xz"]
                dx, dz = wx1 - wx0, wz1 - wz0
                wlen = float(np.hypot(dx, dz))
                if wlen < 1e-4:
                    continue
                ux, uz = dx / wlen, dz / wlen
                t = max(0.0, min(wlen, (cx - wx0) * ux + (cz - wz0) * uz))
                dist = float(np.hypot(cx - (wx0 + ux * t), cz - (wz0 + uz * t)))
                if dist < best_wdist:
                    best_wdist = dist
                    best_wall = w["id"]
        if best_wall is not None and best_wdist <= wall_mount_dist_m:
            relations.append({
                "entity_id": pid,
                "relation": "wall_mounted_candidate",
                "supported_by": best_wall,
                "vertical_gap_m": round(elev, 4),
                "horizontal_distance_m": round(best_wdist, 4),
            })
        else:
            relations.append({
                "entity_id": pid,
                "relation": "unverified",
                "supported_by": None,
                "vertical_gap_m": round(elev, 4),
                "horizontal_distance_m": round(best_wdist, 4) if best_wall is not None else None,
            })

    return relations


def merge_sliver_counter_in_cabinet_v282(
    props: list[dict[str, Any]],
    *,
    max_obs_height_m: float = 0.12,
    max_obs_depth_m: float = 0.15,
    min_host_obs_height_m: float = 0.80,
    min_containment: float = 0.85,
    min_frame_overlap: float = 0.75,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Engine V2.8.2: merge prior-inflated thin sliver counter/desk/shelf artifacts inside a tall host cabinet.

    Only triggers when the smaller-observation prop has raw observed height <= 0.12 m
    AND raw observed depth <= 0.15 m (never merges real kitchen counters or desks!),
    is >=85% horizontally contained in a taller cabinet/wardrobe (obs height >= 0.80 m)
    sharing >=75% of its supporting frames, and has strictly lower confidence.
    Preserves full observation provenance & merged alias lineage on the host.
    """
    host_cats = {"cabinet", "wardrobe", "bookshelf"}
    sliver_cats = {"counter", "desk", "shelf"}
    shapes = {p["id"]: footprint(p) for p in props}
    drop_ids: set[str] = set()
    merges: list[dict[str, Any]] = []

    for cand in props:
        if cand["id"] in drop_ids or str(cand.get("category", "")).lower() not in sliver_cats:
            continue
        ev_c = cand.get("reconstruction_evidence") or {}
        obs_c = ev_c.get("observed_extent_m")
        if not (isinstance(obs_c, (list, tuple)) and len(obs_c) == 3):
            continue
        oh_c = float(obs_c[1])
        od_c = min(float(obs_c[0]), float(obs_c[2]))
        if oh_c > max_obs_height_m or od_c > max_obs_depth_m:
            continue
        frames_c = _observation_frame_set(cand)
        if not frames_c:
            continue
        pc = shapes[cand["id"]]
        pc_area = max(1e-6, float(pc.area))
        conf_c = float(cand.get("confidence", 0.0))

        best_host: tuple[float, float, dict[str, Any], list[int]] | None = None
        for host in props:
            if host["id"] == cand["id"] or host["id"] in drop_ids:
                continue
            if str(host.get("category", "")).lower() not in host_cats:
                continue
            if float(host.get("confidence", 0.0)) <= conf_c:
                continue
            ev_h = host.get("reconstruction_evidence") or {}
            obs_h = ev_h.get("observed_extent_m")
            if not (isinstance(obs_h, (list, tuple)) and len(obs_h) == 3) or float(obs_h[1]) < min_host_obs_height_m:
                continue
            ph = shapes[host["id"]]
            inter = float(pc.intersection(ph).area)
            cont = inter / max(1e-6, min(pc_area, float(ph.area)))
            if cont < min_containment:
                continue
            frames_h = _observation_frame_set(host)
            shared = sorted(frames_c & frames_h)
            f_ov = len(shared) / max(1, len(frames_c))
            if f_ov < min_frame_overlap:
                continue
            score = (cont, f_ov)
            if best_host is None or score > (best_host[0], best_host[1]):
                best_host = (cont, f_ov, host, shared)

        if best_host is not None:
            cont, f_ov, host, shared = best_host
            drop_ids.add(cand["id"])
            host.setdefault("merged_aliases", []).append(cand["id"])
            merges.append({
                "keep_id": host["id"],
                "keep_category": host.get("category"),
                "duplicate_id": cand["id"],
                "duplicate_category": cand.get("category"),
                "duplicate_observed_extent_m": [round(float(v), 4) for v in obs_c],
                "containment_min": round(cont, 4),
                "frame_overlap_ratio": round(f_ov, 3),
                "shared_frames": shared,
                "reason": "sliver_counter_inside_cabinet",
            })

    if not drop_ids:
        return props, []
    return [p for p in props if p["id"] not in drop_ids], merges

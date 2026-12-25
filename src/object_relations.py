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
from shapely.geometry import Polygon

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
) -> list[dict[str, Any]]:
    """Detect high-evidence duplicate detections of a single physical object across compatible labels.

    Evaluates 3D footprint IoU, vertical overlap, elevation alignment, volume ratio,
    and multi-view frame correspondence. Returns explainable review records without
    mutating the input list.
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
        iou = float(inter_area / union_area)
        if iou < min_iou:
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

        high_conf_same_obj = bool(frame_overlap is not None and frame_overlap >= 0.5 and iou >= 0.80)
        findings.append({
            "keep_id": keep["id"],
            "keep_category": keep.get("category"),
            "keep_confidence": round(float(keep.get("confidence", 0.0)), 3),
            "duplicate_id": drop["id"],
            "duplicate_category": drop.get("category"),
            "duplicate_confidence": round(float(drop.get("confidence", 0.0)), 3),
            "footprint_iou": round(iou, 4),
            "vertical_overlap_frac": round(v_frac, 4),
            "elevation_diff_m": round(elev_diff, 4),
            "volume_ratio": round(vol_ratio, 4),
            "shared_frames": shared_frames,
            "frame_overlap_ratio": round(frame_overlap, 4) if frame_overlap is not None else None,
            "classification": "same_object_multi_label" if high_conf_same_obj else "suspected_duplicate_review",
        })
    return findings


def merge_confirmed_duplicates(
    props: list[dict[str, Any]],
    *,
    min_frame_overlap: float = 0.5,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Merge only high-evidence same-object multi-label duplicates, preserving provenance."""
    findings = analyze_cross_category_duplicates(props)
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
                    "shared_frames": f["shared_frames"],
                    "observations": (dup_prop.get("reconstruction_evidence") or {}).get("observations", []),
                })
                audit.append(f)
        merged_props.append(item)
    return merged_props, audit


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

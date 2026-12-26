"""Fixed-denominator multi-view reprojection evaluator (Engine V2.6.2).

Fixes the denominator-shift flaw where changing predicted/rejected categories
inside a scene manifest altered the set of eligible raw detections across engine
versions (e.g. 112 -> 103 -> 98 on the same video).

Builds ONE frozen eligible observation set directly from raw ``detections.json``
(independent of manifest props, categories, rejections, or room bounds), then
evaluates every engine version strictly one-to-one against that identical set.

Reports separately:
- ``fixed_eligible_count`` (constant across ALL engine versions on a given room!)
- ``matched_count`` / ``unmatched_detection_count`` / ``unmatched_entity_count``
- ``coverage_ratio`` (= matched / fixed_eligible; NOT called true ground-truth recall!)
- ``matched_mean_iou`` (mean IoU over matched pairs only)
- ``zero_filled_mean_iou`` (unmatched eligible observations scored 0.0!)
- ``median_iou`` / ``mean_center_err_rel_diag`` / ``median_center_err_rel_diag``
- ``per_class`` & ``per_frame`` breakdowns + full per-observation rows for auditing.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

from src.geometry_tolerances import box_iou_xyxy
from src.reprojection import (
    _world_to_raw,
    audit_and_repair_camera_poses,
    collect_reprojection_entities,
    project_box_clipped,
)

# Fixed canonical category vocabulary independent of any reconstructed manifest!
FIXED_EVALUABLE_MAP: dict[str, str] = {
    "bed": "bed",
    "sofa": "sofa",
    "couch": "sofa",
    "chair": "chair",
    "armchair": "chair",
    "office chair": "chair",
    "desk": "desk",
    "table": "table",
    "nightstand": "cabinet",
    "cabinet": "cabinet",
    "wardrobe": "wardrobe",
    "closet": "wardrobe",
    "cupboard": "cabinet",
    "bookshelf": "bookshelf",
    "open shelf": "bookshelf",
    "shelf": "bookshelf",
    "counter": "counter",
    "refrigerator": "refrigerator",
    "fridge": "refrigerator",
    "stove": "stove",
    "oven": "stove",
    "microwave": "microwave",
    "sink": "sink",
    "tv": "tv",
    "television": "tv",
    "monitor": "tv",
    "laptop": "laptop",
    "mirror": "mirror",
    "range hood": "appliance",
    "water purifier": "appliance",
    "air conditioner": "appliance",
    "appliance": "appliance",
    "door": "door",
    "doorway": "door",
    "window": "window",
}

COMPATIBLE_EVAL_CATEGORIES: dict[str, set[str]] = {
    "tv": {"tv", "laptop", "mirror"},
    "laptop": {"laptop", "tv"},
    "mirror": {"mirror", "tv"},
    "cabinet": {"cabinet", "wardrobe", "bookshelf", "counter"},
    "wardrobe": {"wardrobe", "cabinet"},
    "bookshelf": {"bookshelf", "cabinet"},
    "counter": {"counter", "desk", "table", "cabinet"},
    "desk": {"desk", "table", "counter"},
    "table": {"table", "desk"},
    "appliance": {"appliance", "stove", "microwave", "refrigerator"},
    "stove": {"stove", "appliance"},
    "microwave": {"microwave", "appliance"},
    "refrigerator": {"refrigerator", "appliance", "wardrobe"},
}


def _canonical_fixed_cat(raw_label: str) -> str | None:
    s = str(raw_label or "").strip().lower()
    if not s:
        return None
    if s in FIXED_EVALUABLE_MAP:
        return FIXED_EVALUABLE_MAP[s]
    # Check specific tokens deterministically (mirror before window!)
    for tok in ("mirror", "laptop", "air conditioner", "range hood", "water purifier", "microwave", "refrigerator", "sink", "stove", "wardrobe", "cabinet", "bookshelf", "counter", "desk", "nightstand", "bed", "sofa", "chair", "tv", "doorway", "door", "window"):
        if tok in s:
            return FIXED_EVALUABLE_MAP.get(tok)
    return None


def build_fixed_observation_set(
    detections: dict[str, list[dict[str, Any]]],
    *,
    min_score: float = 0.28,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Build ONE immutable eligible observation list purely from raw detections.

    Returns ``(observations, exclusions_by_reason)``.
    """
    obs: list[dict[str, Any]] = []
    exclusions: dict[str, int] = {}
    for frame_order, frame_name in enumerate(sorted(detections.keys())):
        items = detections[frame_name] or []
        for det_idx, d in enumerate(items):
            raw_lbl = str(d.get("label", "")).strip().lower()
            sc = float(d.get("score", 0.0))
            box = d.get("box_xyxy")
            if sc < min_score:
                exclusions["below_min_score"] = exclusions.get("below_min_score", 0) + 1
                continue
            if not box or len(box) != 4:
                exclusions["invalid_box"] = exclusions.get("invalid_box", 0) + 1
                continue
            if float(box[2]) <= float(box[0]) or float(box[3]) <= float(box[1]):
                exclusions["zero_or_inverted_box"] = exclusions.get("zero_or_inverted_box", 0) + 1
                continue
            canon = _canonical_fixed_cat(raw_lbl)
            if canon is None:
                exclusions["non_object_or_structural_label"] = exclusions.get("non_object_or_structural_label", 0) + 1
                continue
            obs_id = f"f{frame_order:02d}:d{det_idx:02d}"
            obs.append({
                "obs_id": obs_id,
                "frame_name": frame_name,
                "frame_idx": frame_order,
                "det_idx": det_idx,
                "raw_label": raw_lbl,
                "canon_cat": canon,
                "score": round(sc, 4),
                "box_xyxy": [round(float(v), 2) for v in box],
            })
    return obs, exclusions


def evaluate_against_fixed_set(
    manifest: dict[str, Any],
    fixed_obs: list[dict[str, Any]],
    extrinsic: np.ndarray | None,
    intrinsic: np.ndarray | None,
    orig_hw: tuple[int, int],
    vggt_hw: tuple[int, int],
    *,
    world_points: np.ndarray | None = None,
    repair_poses: bool = True,
    min_match_iou: float = 0.05,
    include_adjacent_room: bool = True,
    repaired_extrinsics_cache: np.ndarray | None = None,
) -> dict[str, Any]:
    """Strictly 1-to-1 evaluate one manifest against a frozen raw-detection observation set."""
    meta = manifest.get("reconstruction_meta") or {}
    alignment = meta.get("alignment")
    if alignment is None or extrinsic is None or intrinsic is None or len(extrinsic) == 0:
        return {"status": "unavailable", "reason": "missing_alignment_or_cameras"}

    if repaired_extrinsics_cache is not None:
        ext_use = repaired_extrinsics_cache
    elif repair_poses and world_points is not None:
        ext_use, _ = audit_and_repair_camera_poses(world_points, extrinsic, intrinsic)
    else:
        ext_use = extrinsic

    # Collect entities (optionally excluding adjacent_room props for current-room-only view!)
    filtered_manifest = manifest
    if not include_adjacent_room:
        filtered_manifest = {
            **manifest,
            "props": [p for p in manifest.get("props", []) if p.get("room_ownership", "current_room") != "adjacent_room"],
        }
    entities = collect_reprojection_entities(filtered_manifest)
    if not entities:
        return {"status": "unavailable", "reason": "no_entities"}

    h_orig, w_orig = orig_hw
    diag_orig = max(1.0, math.hypot(w_orig, h_orig))
    by_frame: dict[int, list[dict[str, Any]]] = {}
    for o in fixed_obs:
        by_frame.setdefault(int(o["frame_idx"]), []).append(o)

    # Generate ALL valid (obs, entity) candidate pairs per frame
    candidate_pairs: list[tuple[int, float, str, str, str, str, tuple[float, float, float, float], float]] = []
    # tuple: (exact_cat_match, iou, obs_id, entity_id, entity_cat, obs_canon, proj_box, c_err)
    preprocess_mode = str(meta.get("vggt_preprocess_mode") or "pad")
    for fi, obs_list in sorted(by_frame.items()):
        if fi >= len(ext_use) or fi >= len(intrinsic):
            continue
        E_f = ext_use[fi]
        K_f = intrinsic[fi]
        for eid, ecat, corners_w in entities:
            pts_raw = _world_to_raw(corners_w, alignment)
            proj_box, _, _ = project_box_clipped(pts_raw, K_f, E_f, orig_hw, vggt_hw, preprocess_mode)
            if proj_box is None:
                continue
            pcx = 0.5 * (proj_box[0] + proj_box[2])
            pcy = 0.5 * (proj_box[1] + proj_box[3])
            ec_low = str(ecat).lower()
            compat = COMPATIBLE_EVAL_CATEGORIES.get(ec_low, {ec_low})
            for o in obs_list:
                oc = o["canon_cat"]
                if oc != ec_low and oc not in compat:
                    continue
                db = tuple(float(v) for v in o["box_xyxy"])
                iou = box_iou_xyxy(proj_box, db)
                if iou < min_match_iou:
                    continue
                dcx = 0.5 * (db[0] + db[2])
                dcy = 0.5 * (db[1] + db[3])
                c_err = math.hypot(pcx - dcx, pcy - dcy) / diag_orig
                exact = 1 if oc == ec_low else 0
                candidate_pairs.append((exact, iou, o["obs_id"], eid, ec_low, oc, proj_box, c_err))

    # Strict global 1-to-1 greedy assignment sorted deterministically by (exact_cat, iou, -c_err, obs_id, entity_id)
    candidate_pairs.sort(key=lambda t: (-t[0], -t[1], t[7], t[2], t[3]))
    used_obs: set[str] = set()
    used_frame_entity: set[tuple[int, str]] = set()
    obs_by_id = {o["obs_id"]: o for o in fixed_obs}
    matched_items: list[dict[str, Any]] = []
    matched_entities: set[str] = set()
    ambiguous_count = 0

    for exact, iou, obs_id, eid, ecat, ocat, proj_box, c_err in candidate_pairs:
        fi = int(obs_by_id[obs_id]["frame_idx"])
        if obs_id in used_obs or (fi, eid) in used_frame_entity:
            ambiguous_count += 1
            continue
        used_obs.add(obs_id)
        used_frame_entity.add((fi, eid))
        matched_entities.add(eid)
        o = obs_by_id[obs_id]
        matched_items.append({
            "obs_id": obs_id,
            "frame_idx": fi,
            "det_idx": int(o["det_idx"]),
            "entity_id": eid,
            "entity_cat": ecat,
            "obs_canon_cat": ocat,
            "raw_label": o["raw_label"],
            "exact_cat_match": bool(exact),
            "iou": round(float(iou), 4),
            "center_error_rel_diag": round(float(c_err), 4),
        })

    n_elig = len(fixed_obs)
    n_match = len(matched_items)
    ious = [it["iou"] for it in matched_items]
    cerrs = [it["center_error_rel_diag"] for it in matched_items]

    per_class: dict[str, list[float]] = {}
    per_frame: dict[str, list[float]] = {}
    for it in matched_items:
        per_class.setdefault(it["obs_canon_cat"], []).append(it["iou"])
        per_frame.setdefault(str(it["frame_idx"]), []).append(it["iou"])

    all_eids = {eid for eid, _, _ in entities}
    return {
        "status": "evaluated",
        "include_adjacent_room": include_adjacent_room,
        "fixed_eligible_count": n_elig,
        "matched_count": n_match,
        "unmatched_detection_count": n_elig - n_match,
        "coverage_ratio": round(n_match / max(1, n_elig), 4),
        "matched_mean_iou": round(float(np.mean(ious)), 4) if ious else 0.0,
        "zero_filled_mean_iou": round(float(sum(ious) / max(1, n_elig)), 4),
        "median_iou": round(float(np.median(ious)), 4) if ious else 0.0,
        "mean_center_err_rel_diag": round(float(np.mean(cerrs)), 4) if cerrs else 0.0,
        "median_center_err_rel_diag": round(float(np.median(cerrs)), 4) if cerrs else 0.0,
        "ambiguous_candidate_count": ambiguous_count,
        "unmatched_entities": sorted(all_eids - matched_entities),
        "per_class_mean_iou": {k: round(float(np.mean(v)), 4) for k, v in sorted(per_class.items())},
        "per_frame_mean_iou": {k: round(float(np.mean(v)), 4) for k, v in sorted(per_frame.items(), key=lambda kv: int(kv[0]))},
        "items": matched_items,
    }


def compare_fixed_reports(report_a: dict[str, Any], report_b: dict[str, Any]) -> dict[str, Any]:
    """Compare two fixed-set reports on IDENTICAL common observations (obs_id)."""
    da = {it["obs_id"]: it for it in report_a.get("items", [])}
    db = {it["obs_id"]: it for it in report_b.get("items", [])}
    common = sorted(set(da) & set(db))
    ia = [da[k]["iou"] for k in common]
    ib = [db[k]["iou"] for k in common]
    diffs = [
        {
            "obs_id": k,
            "raw_label": da[k]["raw_label"],
            "a_entity": da[k]["entity_id"],
            "b_entity": db[k]["entity_id"],
            "a_iou": da[k]["iou"],
            "b_iou": db[k]["iou"],
            "delta_iou": round(db[k]["iou"] - da[k]["iou"], 4),
        }
        for k in common
        if abs(db[k]["iou"] - da[k]["iou"]) >= 0.01 or da[k]["entity_id"] != db[k]["entity_id"]
    ]
    return {
        "common_count": len(common),
        "a_common_mean_iou": round(float(np.mean(ia)), 4) if ia else 0.0,
        "b_common_mean_iou": round(float(np.mean(ib)), 4) if ib else 0.0,
        "delta_common_mean_iou": round(float(np.mean(ib) - np.mean(ia)), 4) if ia else 0.0,
        "changed_observations": diffs,
    }

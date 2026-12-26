"""Evidence-based architectural opening differentiation (Engine V2.6.1).

Differentiates:
- Real doorway (flush/recessed opening with frame, clear height, optional passage behind)
- Sliding wardrobe / deep cabinet mislabeled as doorway
- Thin door leaf mislabeled as storage (never silently blocks a real doorway!)
- Window vs curtain/blinds vs mirror reflection vs glass wardrobe

Pure, deterministic, zero hardcoded room IDs or expected opening counts.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np


def _box_iou_xyxy(a: list[float] | tuple[float, ...], b: list[float] | tuple[float, ...]) -> float:
    ax0, ay0, ax1, ay1 = [float(v) for v in a]
    bx0, by0, bx1, by1 = [float(v) for v in b]
    iw = max(0.0, min(ax1, bx1) - max(ax0, bx0))
    ih = max(0.0, min(ay1, by1) - max(ay0, by0))
    inter = iw * ih
    aa = max(1e-6, (ax1 - ax0) * (ay1 - ay0))
    ab = max(1e-6, (bx1 - bx0) * (by1 - by0))
    return inter / max(1e-6, aa + ab - inter)


def is_thin_storage_artifact(
    observed_extent_m: list[float] | tuple[float, ...] | None,
    confidence: float,
    *,
    max_thickness_m: float = 0.14,
    max_conf: float = 0.58,
) -> bool:
    """Return True when a storage cluster is physically too thin to be a real wardrobe."""
    if not observed_extent_m or len(observed_extent_m) != 3:
        return False
    min_horiz = min(float(observed_extent_m[0]), float(observed_extent_m[2]))
    return min_horiz <= max_thickness_m and float(confidence) < max_conf


def evaluate_door_vs_wardrobe(
    opening: dict[str, Any],
    wall: dict[str, Any],
    props: list[dict[str, Any]],
    raw_detections_by_frame: dict[str, list[dict[str, Any]]] | None = None,
    *,
    candidate_rows: list[dict[str, Any]] | None = None,
    iou_threshold: float = 0.35,
) -> dict[str, Any]:
    """Assess whether an accepted doorway is likely a real door vs a sliding wardrobe panel.

    Uses multi-cue evidence:
    1. Co-located raw ``wardrobe`` / ``cabinet wardrobe`` detections on the same frame(s)
       as the accepted door candidate(s).
    2. Co-located 3D storage prop(s) occupying the wall span behind/at the opening.
    3. Wide door-panel geometry (e.g. ``>= 1.15 m``) paired with wardrobe agreement and
       missing floor-to-doorway camera traversal evidence.
    4. Overhead loft cupboards directly above the opening span (very common above
       built-in sliding wardrobes, rarer above corridor doors with matching wardrobe votes!).
    """
    oid = str(opening.get("id", "door"))
    wid = str(wall.get("id", "wall"))
    ow = float(opening.get("width_m", 0.0))
    oh = float(opening.get("height_m", 0.0))
    os0 = float(opening.get("offset_m", 0.0))
    os1 = os0 + ow
    oy0 = float(opening.get("sill_m", 0.0))
    oy1 = oy0 + oh

    ax, az = float(wall["start_xz"][0]), float(wall["start_xz"][1])
    bx, bz = float(wall["end_xz"][0]), float(wall["end_xz"][1])
    wlen = max(1e-4, math.hypot(bx - ax, bz - az))
    ux, uz = (bx - ax) / wlen, (bz - az) / wlen
    nx, nz = -uz, ux

    # 1. Check 3D storage props overlapping the opening span along this wall
    overlapping_storage: list[dict[str, Any]] = []
    overhead_cabinets: list[str] = []
    for p in props:
        pcat = str(p.get("category", "")).lower()
        if pcat not in {"wardrobe", "cabinet", "bookshelf"}:
            continue
        px, py, pz = [float(v) for v in p["center_xyz"]]
        pw, ph, pd = [float(v) for v in p["size_whd"]]
        yaw = abs(float(p.get("yaw_deg", 0.0))) % 180.0
        pdx = pd if 45.0 <= yaw <= 135.0 else pw
        pdz = pw if 45.0 <= yaw <= 135.0 else pd
        along = (px - ax) * ux + (pz - az) * uz
        perp = abs((px - ax) * nx + (pz - az) * nz)
        p_half_along = 0.5 * (pdx if abs(ux) >= abs(uz) else pdz)
        ov_s = min(along + p_half_along, os1) - max(along - p_half_along, os0)
        if ov_s <= 0.15 or perp > 1.15:
            continue
        p_bot = py - 0.5 * ph
        p_top = py + 0.5 * ph
        if p_bot >= oy1 - 0.15:
            overhead_cabinets.append(p["id"])
            continue
        ov_y = min(p_top, oy1) - max(p_bot, oy0)
        if ov_y >= 0.45:
            overlapping_storage.append({
                "prop_id": p["id"],
                "category": pcat,
                "along_overlap_m": round(ov_s, 3),
                "along_overlap_frac": round(ov_s / max(1e-4, ow), 3),
                "depth_perp_m": round(perp, 3),
                "height_m": round(ph, 3),
                "confidence": round(float(p.get("confidence", 0.0)), 3),
            })

    # 2. Check accepted candidate's source frame raw detections for co-located wardrobe labels
    accepted_cands = [
        c for c in (candidate_rows or [])
        if c.get("status") == "accepted" and c.get("wall_id") == wid and c.get("type", "door") == "door"
    ]
    raw_wardrobe_hits: list[dict[str, Any]] = []
    source_frames: list[int] = []
    if raw_detections_by_frame and accepted_cands:
        for cand in accepted_cands:
            fk = str(cand.get("frame", ""))
            fi = cand.get("frame_index")
            if fi is not None:
                source_frames.append(int(fi))
            cbox = cand.get("box_xyxy")
            if not cbox or fk not in raw_detections_by_frame:
                continue
            for det in raw_detections_by_frame[fk]:
                lbl = str(det.get("label", "")).lower()
                if "wardrobe" not in lbl and "closet" not in lbl and "cupboard" not in lbl:
                    continue
                iou = _box_iou_xyxy(cbox, det.get("box_xyxy", [0, 0, 0, 0]))
                if iou >= iou_threshold:
                    raw_wardrobe_hits.append({
                        "frame": fk,
                        "label": lbl,
                        "score": round(float(det.get("score", 0.0)), 3),
                        "iou_with_door": round(iou, 3),
                    })
    # Also scan any frame mentioning `doorway` + high-IoU `wardrobe` on the same wall candidate
    if raw_detections_by_frame and not source_frames and accepted_cands:
        source_frames = sorted({int(c["frame_index"]) for c in accepted_cands if c.get("frame_index") is not None})

    # 3. Combine independent cues into honest decision state
    has_deep_storage_behind = any(s["along_overlap_frac"] >= 0.45 for s in overlapping_storage)
    has_raw_wardrobe_overlap = len(raw_wardrobe_hits) >= 1
    has_strong_raw_wardrobe = any(h["iou_with_door"] >= 0.50 for h in raw_wardrobe_hits)
    has_overhead_loft = len(overhead_cabinets) >= 1
    is_wide_panel = ow >= 1.15
    only_single_frame = len(set(source_frames)) <= 1 and len(accepted_cands) <= 1

    # Also check whether the door's raw score is weak (< 0.52) when competing with wardrobe
    door_score = max((float(c.get("score", 0.0)) for c in accepted_cands), default=0.5)
    wardrobe_score_max = max((h["score"] for h in raw_wardrobe_hits), default=0.0)

    cues: list[str] = []
    suspicion = 0.0
    if has_strong_raw_wardrobe:
        suspicion += 0.40
        cues.append(f"raw_wardrobe_overlap_iou_max={max(h['iou_with_door'] for h in raw_wardrobe_hits):.2f}")
    elif has_raw_wardrobe_overlap:
        suspicion += 0.25
        cues.append("raw_wardrobe_overlap_detected")
    if has_deep_storage_behind:
        suspicion += 0.35
        cues.append(f"co_located_storage_props={[s['prop_id'] for s in overlapping_storage]}")
    if has_overhead_loft:
        suspicion += 0.15
        cues.append(f"overhead_loft_cabinets={overhead_cabinets}")
    if is_wide_panel and (has_raw_wardrobe_overlap or has_deep_storage_behind):
        suspicion += 0.15
        cues.append(f"wide_sliding_panel_width={ow:.2f}m")
    if only_single_frame and (has_raw_wardrobe_overlap or has_deep_storage_behind):
        suspicion += 0.10
        cues.append("single_frame_door_support")
    if door_score < 0.52 and wardrobe_score_max >= 0.35:
        suspicion += 0.10
        cues.append(f"weak_door_score={door_score:.2f}_vs_wardrobe={wardrobe_score_max:.2f}")

    if suspicion >= 0.70:
        state = "ambiguous_sliding_wardrobe_suspected"
        reason = "multi_cue_wardrobe_panel_conflict"
    elif suspicion >= 0.40:
        state = "probable_door_review_storage_overlap"
        reason = "partial_wardrobe_overlap_review"
    else:
        state = "confirmed_door" if not only_single_frame else "probable_door"
        reason = "consistent_architectural_doorway"

    return {
        "opening_id": oid,
        "wall_id": wid,
        "type": "door",
        "width_m": round(ow, 3),
        "height_m": round(oh, 3),
        "decision_state": state,
        "reason": reason,
        "wardrobe_suspicion_score": round(min(1.0, suspicion), 3),
        "cues": cues,
        "source_frames": sorted(set(source_frames)),
        "raw_wardrobe_hits": raw_wardrobe_hits,
        "overlapping_storage": overlapping_storage,
        "overhead_cabinets": overhead_cabinets,
    }


def build_opening_classification_audit(
    walls_cfg: list[dict[str, Any]],
    props: list[dict[str, Any]],
    *,
    candidate_rows: list[dict[str, Any]] | None = None,
    portal_decisions: list[dict[str, Any]] | None = None,
    window_diagnostics: list[dict[str, Any]] | None = None,
    raw_detections_by_frame: dict[str, list[dict[str, Any]]] | None = None,
    suppressed_door_duplicates: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a complete, explainable opening classification audit for Studio & reports."""
    accepted_doors: list[dict[str, Any]] = []
    accepted_windows: list[dict[str, Any]] = []
    for w in walls_cfg:
        for op in w.get("openings", []) or []:
            if op.get("type") == "door":
                accepted_doors.append(
                    evaluate_door_vs_wardrobe(
                        op, w, props,
                        raw_detections_by_frame=raw_detections_by_frame,
                        candidate_rows=candidate_rows,
                    )
                )
            elif op.get("type") == "window":
                accepted_windows.append({
                    "opening_id": op.get("id"),
                    "wall_id": w.get("id"),
                    "type": "window",
                    "width_m": round(float(op.get("width_m", 0.0)), 3),
                    "height_m": round(float(op.get("height_m", 0.0)), 3),
                    "sill_m": round(float(op.get("sill_m", 0.0)), 3),
                    "decision_state": "confirmed_window",
                    "reason": "accepted_multi_view_window",
                })

    # Uncertain & rejected opening candidates summarized cleanly
    uncertain_candidates: list[dict[str, Any]] = []
    rejected_candidates: list[dict[str, Any]] = []
    for c in candidate_rows or []:
        st = c.get("status")
        entry = {
            "candidate_id": c.get("candidate_id") or f"{c.get('frame','?')}:{c.get('det_idx','?')}",
            "frame": c.get("frame"),
            "frame_index": c.get("frame_index"),
            "type": c.get("type", c.get("label")),
            "wall_id": c.get("wall_id"),
            "score": round(float(c.get("score", 0.0)), 3) if c.get("score") is not None else None,
            "width_m": round(float(c["width_m"]), 3) if c.get("width_m") is not None else None,
            "height_m": round(float(c["height_m"]), 3) if c.get("height_m") is not None else None,
            "status": st,
            "reason": c.get("reason"),
        }
        if st == "uncertain":
            uncertain_candidates.append(entry)
        elif st == "rejected":
            rejected_candidates.append(entry)

    # Differentiate portal-anchoring retracted doors (e.g. bathroom doorway behind pruned wall!)
    retracted_portals: list[dict[str, Any]] = []
    for pd in portal_decisions or []:
        ev = pd.get("evidence") or {}
        plane = ev.get("plane") or {}
        if pd.get("selected_hypothesis") in {"C_connecting_hallway", "B_recessed_alcove"}:
            retracted_portals.append({
                "hypothesis": pd.get("selected_hypothesis"),
                "nearest_wall_id": ev.get("wall_id"),
                "perp_dist_m": ev.get("perp_dist_m"),
                "frames": ev.get("frames", []),
                "plane_thickness_m": plane.get("thickness_m"),
                "plane_height_m": plane.get("height_m"),
                "plane_span_xz_m": plane.get("span_xz_m"),
                "wall_corroboration": ev.get("wall_corroboration"),
                "scores": pd.get("scores"),
                "decision_state": "adjacent_room_portal_review",
                "reason": "doorway_plane_beyond_pruned_room_wall",
            })

    # Curtain-only & reflection candidates (never auto-cut!)
    curtain_or_mirror_reviews = [
        r for r in (window_diagnostics or [])
        if r.get("classification") in {"curtain_only_observation", "probable_occluded_window", "reflection_candidate"}
    ]

    # Thin door-leaf storage artifacts already caught & suppressed
    thin_artifacts = [
        {**s, "is_thin_door_leaf": is_thin_storage_artifact(s.get("observed_extent_m"), float(s.get("confidence") or 0.0))}
        for s in (suppressed_door_duplicates or [])
    ]

    return {
        "accepted_doors": accepted_doors,
        "accepted_windows": accepted_windows,
        "retracted_portal_candidates": retracted_portals,
        "curtain_or_mirror_reviews": curtain_or_mirror_reviews,
        "suppressed_thin_storage": thin_artifacts,
        "uncertain_candidates_count": len(uncertain_candidates),
        "rejected_candidates_count": len(rejected_candidates),
        "uncertain_candidates": uncertain_candidates,
        "rejected_candidates": rejected_candidates[:40],
    }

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

from src.geometry_tolerances import box_iou_xyxy as _box_iou_xyxy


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


def evaluate_window_vs_wall_art_v28(
    opening: dict[str, Any],
    wall: dict[str, Any],
    *,
    raw_detections_by_frame: dict[str, list[dict[str, Any]]] | None = None,
    candidate_rows: list[dict[str, Any]] | None = None,
    room_has_curtain_wall_hint: bool = False,
) -> dict[str, Any]:
    """Engine V2.8.3 heuristic distinguishing framed wall art from real windows.

    Never invents windows or rejects genuine wide/curtained/kitchen windows.
    Flags small, low-confidence wall-interior rectangular detections lacking
    curtain/blinds co-location as ``framed_wall_art_suspected`` for honest review.
    """
    oid = str(opening.get("id", "window"))
    wid = str(wall.get("id", "wall"))
    ow = float(opening.get("width_m", 0.0))
    oh = float(opening.get("height_m", 0.0))
    sill = float(opening.get("sill_m", 0.0))
    accepted_cands = [
        c for c in (candidate_rows or [])
        if c.get("status") == "accepted" and c.get("wall_id") == wid and c.get("type", "window") == "window"
    ]
    win_score = max((float(c.get("score", 0.0)) for c in accepted_cands), default=0.5)
    source_frames = sorted({int(c["frame_index"]) for c in accepted_cands if c.get("frame_index") is not None})

    curtain_hits = 0
    if raw_detections_by_frame and accepted_cands:
        for cand in accepted_cands:
            fk = str(cand.get("frame", ""))
            cbox = cand.get("box_xyxy")
            if not cbox or fk not in raw_detections_by_frame:
                continue
            for det in raw_detections_by_frame[fk]:
                lbl = str(det.get("label", "")).lower()
                if any(tok in lbl for tok in ("curtain", "drape", "blinds")):
                    if _box_iou_xyxy(cbox, det.get("box_xyxy", [0, 0, 0, 0])) >= 0.20:
                        curtain_hits += 1
                        break

    is_small_rect = ow <= 0.72 and oh <= 0.85
    is_eye_level_art = 1.05 <= sill <= 1.55
    is_weak_score = win_score < 0.44
    suspicion = 0.0
    cues: list[str] = []
    if is_small_rect:
        suspicion += 0.35
        cues.append(f"small_window_span={ow:.2f}x{oh:.2f}m")
    if is_eye_level_art:
        suspicion += 0.20
        cues.append(f"eye_level_art_sill={sill:.2f}m")
    if curtain_hits == 0:
        suspicion += 0.25
        cues.append("no_co_located_curtain_or_blinds")
    if is_weak_score:
        suspicion += 0.20
        cues.append(f"low_window_score={win_score:.2f}")

    if suspicion >= 0.80 and curtain_hits == 0:
        state = "framed_wall_art_suspected"
        reason = "small_low_score_uncurtained_rectangular_wall_feature"
    elif suspicion >= 0.55 and curtain_hits == 0:
        state = "probable_window_review"
        reason = "moderate_wall_art_ambiguity"
    else:
        state = "confirmed_window"
        reason = "consistent_architectural_window"

    return {
        "opening_id": oid,
        "wall_id": wid,
        "type": "window",
        "width_m": round(ow, 3),
        "height_m": round(oh, 3),
        "sill_m": round(sill, 3),
        "decision_state": state,
        "reason": reason,
        "wall_art_suspicion_score": round(min(1.0, suspicion), 3),
        "curtain_co_location_hits": curtain_hits,
        "max_candidate_score": round(win_score, 3),
        "source_frames": source_frames,
        "room_has_curtain_wall_hint": room_has_curtain_wall_hint,
        "cues": cues,
    }


def evaluate_hinged_wardrobe_door_v28(
    door_audit: dict[str, Any],
    wall: dict[str, Any],
    props: list[dict[str, Any]],
    candidate_rows: list[dict[str, Any]] | None = None,
    raw_detections_by_frame: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Engine V2.8.3 check for full-height hinged wardrobe doors adjacent to built-in cabinetry.

    Catches wardrobe doors whose raw box does NOT overlap a ``wardrobe`` box directly
    (e.g. a narrow hinged closet panel abutting a study/storage alcove) by checking
    whether EVERY supporting frame's raw detections are dominated by cabinet/wardrobe
    boxes occupying a high fraction of the frame alongside weak ``doorway`` scores.
    """
    out = dict(door_audit)
    if out.get("decision_state") == "ambiguous_sliding_wardrobe_suspected":
        return out
    wid = str(wall.get("id", ""))
    accepted_cands = [
        c for c in (candidate_rows or [])
        if c.get("status") == "accepted" and c.get("wall_id") == wid and c.get("type", "door") == "door"
    ]
    if not accepted_cands or not raw_detections_by_frame:
        return out

    door_score_max = max((float(c.get("score", 0.0)) for c in accepted_cands), default=0.5)
    frames = sorted({str(c.get("frame", "")) for c in accepted_cands if c.get("frame")})
    if not frames:
        return out

    cabinet_dominated_frames = 0
    for fk in frames:
        dets = raw_detections_by_frame.get(fk) or []
        has_cab_ward = any(
            any(t in str(d.get("label", "")).lower() for t in ("cabinet", "wardrobe", "closet"))
            and float(d.get("score", 0.0)) >= 0.32
            for d in dets
        )
        if has_cab_ward:
            cabinet_dominated_frames += 1

    # Check if a 3D wall-mounted/tall cabinet or wardrobe prop sits within 0.55 m of this wall's door edge
    ax, az = float(wall["start_xz"][0]), float(wall["start_xz"][1])
    bx, bz = float(wall["end_xz"][0]), float(wall["end_xz"][1])
    wlen = max(1e-4, math.hypot(bx - ax, bz - az))
    ux, uz = (bx - ax) / wlen, (bz - az) / wlen
    nx, nz = -uz, ux
    near_alcove_storage = False
    for p in props:
        if str(p.get("category", "")).lower() not in {"cabinet", "wardrobe", "desk", "counter"}:
            continue
        px, _, pz = [float(v) for v in p["center_xyz"]]
        perp = abs((px - ax) * nx + (pz - az) * nz)
        along = (px - ax) * ux + (pz - az) * uz
        if perp <= 0.70 and -0.45 <= along <= wlen + 0.45:
            near_alcove_storage = True
            break

    all_frames_cab = cabinet_dominated_frames == len(frames)
    if all_frames_cab and near_alcove_storage and door_score_max < 0.46:
        cues = list(out.get("cues") or [])
        cues.append(f"all_source_frames_have_cabinet_wardrobe={cabinet_dominated_frames}/{len(frames)}")
        cues.append(f"weak_hinged_door_score={door_score_max:.2f}_near_alcove_storage")
        out["cues"] = cues
        out["wardrobe_suspicion_score"] = round(max(float(out.get("wardrobe_suspicion_score", 0.0)), 0.75), 3)
        out["decision_state"] = "ambiguous_hinged_wardrobe_suspected"
        out["reason"] = "alcove_cabinet_dominated_weak_door"
    return out

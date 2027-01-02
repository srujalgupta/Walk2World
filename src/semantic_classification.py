"""Generalized context-aware semantic classification & refinement (Engine V2.3, Phase 4).

Refines prop categories using multi-view independent evidence:
- Raw detector labels & confidence scores across observations
- Physical 3D dimensions, footprint aspect ratio, and elevation above floor
- Supporting surface category (e.g. resting on bed/desk/table vs wall-mounted)
- Compatibility between predicted class and physical mounting height

Never hardcodes room IDs, prop IDs, or ground-truth measurements.
Preserves original AI classification, alternative candidate labels, supporting
evidence, and explicit `manual_review_required` flags whenever evidence conflicts.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import numpy as np


def _obs_raw_summary(prop: dict[str, Any]) -> tuple[dict[str, float], dict[str, int], list[str]]:
    """Aggregate weighted score and counts per normalized raw label token."""
    ev = prop.get("reconstruction_evidence") or {}
    obs = ev.get("observations") or []
    score_by_raw: dict[str, float] = {}
    count_by_raw: dict[str, int] = {}
    for o in obs:
        if not isinstance(o, dict):
            continue
        raw = str(o.get("raw_label", "")).strip().lower()
        if not raw:
            continue
        sc = float(o.get("score", 0.0))
        score_by_raw[raw] = score_by_raw.get(raw, 0.0) + sc
        count_by_raw[raw] = count_by_raw.get(raw, 0) + 1
    for alt in prop.get("alternative_semantic_labels", []) or []:
        if not isinstance(alt, dict):
            continue
        cat = str(alt.get("category", "")).strip().lower()
        if cat:
            score_by_raw[cat] = score_by_raw.get(cat, 0.0) + float(alt.get("confidence", 0.0))
            count_by_raw[cat] = count_by_raw.get(cat, 0) + 1
    return score_by_raw, count_by_raw, sorted(score_by_raw)


def _token_hits(raw_labels: list[str], tokens: set[str]) -> bool:
    for r in raw_labels:
        words = set(r.replace("-", " ").split())
        if words & tokens:
            return True
    return False


def classify_prop_semantics(
    prop: dict[str, Any],
    *,
    supported_by_category: str | None = None,
) -> dict[str, Any]:
    """Evaluate context-aware semantic classification for one prop without mutating it."""
    orig_cat = str(prop.get("category", "unknown")).strip().lower()
    conf = float(prop.get("confidence", 0.0))
    w, h, d = [float(v) for v in prop.get("size_whd", [0.0, 0.0, 0.0])]
    elev = float(prop.get("elevation_m", 0.0))
    horiz_max = max(w, d)
    horiz_min = max(1e-4, min(w, d))
    aspect_hd = h / max(1e-4, horiz_max)
    fp_ratio = horiz_max / horiz_min

    score_by_raw, count_by_raw, raw_labels = _obs_raw_summary(prop)
    total_obs = sum(count_by_raw.values())
    laptop_obs = sum(v for k, v in count_by_raw.items() if "laptop" in k)
    tv_obs = sum(v for k, v in count_by_raw.items() if k in {"tv", "television", "monitor"})
    range_hood_obs = sum(v for k, v in count_by_raw.items() if "range hood" in k or "chimney" in k)
    purifier_obs = sum(v for k, v in count_by_raw.items() if "purifier" in k)
    alt_cats = sorted({
        str(a.get("category", "")).lower()
        for a in (prop.get("alternative_semantic_labels") or [])
        if isinstance(a, dict) and a.get("category")
    })

    refined_cat = orig_cat
    refined_conf = conf
    evidence: list[str] = []
    candidates: list[dict[str, Any]] = []
    review_required = False

    # Rule 1: Laptop vs TV (multi-view raw 'laptop' evidence + physical compact scale + support surface)
    if orig_cat in {"tv", "monitor"} and laptop_obs > 0:
        is_compact = horiz_max <= 0.72 and h <= 0.48
        on_furniture = supported_by_category in {"bed", "desk", "table", "counter", "sofa"} or elev >= 0.35
        if laptop_obs > tv_obs and is_compact:
            refined_cat = "laptop"
            bonus = 0.08 if on_furniture else 0.02
            refined_conf = min(0.98, max(conf, 0.55) + bonus)
            evidence.append(f"raw_label_laptop_votes={laptop_obs}_vs_tv={tv_obs}")
            evidence.append(f"compact_laptop_scale_max={horiz_max:.2f}m_h={h:.2f}m")
            if supported_by_category:
                evidence.append(f"supported_by={supported_by_category}")
            candidates.append({"category": "laptop", "score": round(refined_conf, 3), "reason": "multi_view_raw_label_and_scale"})
            candidates.append({"category": orig_cat, "score": round(max(0.15, conf * 0.45), 3), "reason": "original_canonical_alias"})
        elif laptop_obs > 0 and tv_obs > 0:
            review_required = True
            evidence.append("conflicting_laptop_vs_tv_votes")
            candidates.append({"category": orig_cat, "score": round(conf, 3), "reason": "original_label"})
            candidates.append({"category": "laptop", "score": round(min(0.8, conf * 0.85), 3), "reason": "partial_raw_laptop_votes"})

    # Rule 2: Low-elevation 'range hood' / conflicting generic appliance clutter
    elif orig_cat == "appliance" and range_hood_obs > 0 and elev < 0.75:
        review_required = True
        refined_conf = min(conf, 0.42)
        evidence.append(f"physically_unlikely_low_range_hood_elev={elev:.2f}m")
        if purifier_obs > 0:
            evidence.append("mixed_range_hood_and_purifier_labels")
        candidates.append({"category": "appliance", "score": round(refined_conf, 3), "reason": "low_elevation_conflict"})
        candidates.append({"category": "storage_or_luggage_review", "score": 0.35, "reason": "low_elevation_non_overhead_cluster"})

    # Rule 3: Compact low floor 'desk' / 'counter' candidate check (never force-relabel without visual confirmation)
    elif orig_cat in {"desk", "counter"} and elev <= 0.08:
        is_compact_box = 0.42 <= h <= 0.98 and 0.38 <= horiz_max <= 0.78 and fp_ratio <= 1.45
        has_mixed_storage = ("counter" in alt_cats or "cabinet" in alt_cats or "desk" in alt_cats) or _token_hits(raw_labels, {"cabinet", "counter", "refrigerator"})
        if is_compact_box and (has_mixed_storage or conf < 0.62):
            review_required = True
            evidence.append(f"compact_near_square_floor_unit_whd=({w:.2f},{h:.2f},{d:.2f})")
            if alt_cats:
                evidence.append(f"merged_alternative_labels={','.join(alt_cats)}")
            candidates.append({"category": orig_cat, "score": round(conf, 3), "reason": "original_ai_label"})
            candidates.append({"category": "mini_refrigerator_or_side_cabinet", "score": round(max(0.32, conf * 0.72), 3), "reason": "compact_floor_box_geometry"})
            candidates.append({"category": "desk", "score": round(max(0.28, conf * 0.68), 3), "reason": "low_height_flat_top"})

    # Rule 4: Multi-label storage/appliance merge review (e.g. refrigerator x wardrobe)
    elif orig_cat in {"refrigerator", "wardrobe", "cabinet"} and alt_cats:
        cross_conflict = (orig_cat == "refrigerator" and ("wardrobe" in alt_cats or "cabinet" in alt_cats)) or (
            orig_cat in {"wardrobe", "cabinet"} and "refrigerator" in alt_cats
        )
        if cross_conflict:
            review_required = True
            evidence.append(f"cross_category_storage_appliance_merge={orig_cat}+{'/'.join(alt_cats)}")
            candidates.append({"category": orig_cat, "score": round(conf, 3), "reason": "primary_merged_label"})
            for ac in alt_cats:
                candidates.append({"category": ac, "score": round(max(0.25, conf * 0.85), 3), "reason": "merged_alternative_label"})

    # Rule 5: Door-height vertical object flagged as wardrobe with moderate confidence
    elif orig_cat == "wardrobe" and conf < 0.55 and 1.75 <= h <= 2.30 and total_obs >= 1:
        if any("wardrobe" in r for r in raw_labels):
            evidence.append(f"tall_storage_profile_h={h:.2f}m_moderate_conf")
            candidates.append({"category": "wardrobe", "score": round(conf, 3), "reason": "observed_raw_wardrobe"})
            candidates.append({"category": "cabinet", "score": round(max(0.22, conf * 0.78), 3), "reason": "tall_enclosed_storage"})

    if not candidates:
        candidates.append({"category": refined_cat, "score": round(refined_conf, 3), "reason": "original_ai_prediction"})

    return {
        "prop_id": prop.get("id"),
        "original_category": orig_cat,
        "refined_category": refined_cat,
        "category_changed": refined_cat != orig_cat,
        "original_confidence": round(conf, 3),
        "refined_confidence": round(refined_conf, 3),
        "raw_labels": raw_labels,
        "supporting_evidence": evidence,
        "candidate_labels": candidates,
        "manual_review_required": review_required,
    }


def apply_context_aware_semantics(
    props: list[dict[str, Any]],
    support_relations: list[dict[str, Any]] | None = None,
    *,
    apply_safe_refinements: bool = True,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Run context-aware semantic classification over all props, preserving provenance.

    Only mutates `prop["category"]` for high-evidence safe refinements (e.g. multi-view
    raw `'laptop'` evidence on compact supported objects). Ambiguous cases remain at
    their original category with `manual_review_required=True` and candidate labels.
    """
    by_id = {p["id"]: p for p in props}
    sup_cat: dict[str, str] = {}
    for rel in support_relations or []:
        eid = rel.get("entity_id")
        host_id = rel.get("supported_by")
        if eid and host_id in by_id:
            sup_cat[eid] = str(by_id[host_id].get("category", "")).lower()

    updated: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []
    for p in props:
        item = deepcopy(p)
        res = classify_prop_semantics(item, supported_by_category=sup_cat.get(item["id"]))
        item["semantic_audit"] = res
        if res["manual_review_required"]:
            item["manual_review_required"] = True
        if apply_safe_refinements and res["category_changed"]:
            item["original_category"] = res["original_category"]
            item["category"] = res["refined_category"]
            item["confidence"] = res["refined_confidence"]
            # Rename generic display hint while keeping persistent entity ID stable!
            if item.get("display_name") in (None, "", res["original_category"].title()):
                item["display_name"] = res["refined_category"].title()
        elif res["refined_confidence"] < res["original_confidence"]:
            item["original_confidence"] = res["original_confidence"]
            item["confidence"] = res["refined_confidence"]
        audit.append(res)
        updated.append(item)
    return updated, audit


# --- Engine V2.6.1 Generalizable Semantic Validation Layer ---

SEMANTIC_DECISION_STATES = (
    "confirmed",
    "probable",
    "ambiguous",
    "unsupported",
    "duplicate_candidate",
    "adjacent_room_candidate",
    "rejected_with_evidence",
)

_COMPOUND_KITCHEN_TOKENS = {"range hood", "water purifier", "chimney", "stove", "induction", "oven", "microwave"}


from src.geometry_tolerances import box_iou_xyxy as _box_iou_2d


def _is_compound_conflicting_kitchen_label(raw_labels: list[str]) -> bool:
    for r in raw_labels:
        hits = sum(1 for tok in _COMPOUND_KITCHEN_TOKENS if tok in r)
        if hits >= 2:
            return True
    return False


def _obs_vertical_dispersion(obs_elevations: list[float] | None) -> tuple[float, float]:
    """Return (total_span_m, max_gap_m) across per-observation median heights."""
    if not obs_elevations or len(obs_elevations) < 2:
        return 0.0, 0.0
    vals = sorted(float(v) for v in obs_elevations)
    span = vals[-1] - vals[0]
    max_gap = max(vals[i + 1] - vals[i] for i in range(len(vals) - 1))
    return float(span), float(max_gap)


def _has_kitchen_context(props: list[dict[str, Any]]) -> bool:
    """Infer whether current_room props jointly provide kitchen context (no room IDs!)."""
    in_room = [p for p in props if p.get("room_ownership", "current_room") == "current_room"]
    cats = {str(p.get("category", "")).lower() for p in in_room}
    kitchen_hits = sum(1 for c in ("counter", "sink", "stove", "microwave", "refrigerator") if c in cats)
    return kitchen_hits >= 2 and ("counter" in cats or "sink" in cats)


def _mirror_colocation_hits(
    prop: dict[str, Any],
    raw_detections_by_frame: dict[str, list[dict[str, Any]]] | None,
    *,
    iou_threshold: float = 0.45,
) -> list[dict[str, Any]]:
    if not raw_detections_by_frame:
        return []
    ev = prop.get("reconstruction_evidence") or {}
    obs = ev.get("observations") or []
    hits: list[dict[str, Any]] = []
    seen_frames: set[int] = set()
    for o in obs:
        if not isinstance(o, dict):
            continue
        fi = o.get("frame_index")
        box = o.get("box_xyxy")
        if fi is None or not box:
            continue
        fk = f"frame_{int(fi):03d}.jpg"
        dets = raw_detections_by_frame.get(fk)
        if not dets:
            continue
        best_iou = 0.0
        best_det: dict[str, Any] | None = None
        for d in dets:
            lbl = str(d.get("label", "")).lower()
            if "mirror" not in lbl:
                continue
            iou = _box_iou_2d(box, d.get("box_xyxy", [0, 0, 0, 0]))
            if iou > best_iou:
                best_iou = iou
                best_det = d
        if best_det is not None and best_iou >= iou_threshold and int(fi) not in seen_frames:
            seen_frames.add(int(fi))
            hits.append({
                "frame_index": int(fi),
                "mirror_label": str(best_det.get("label", "")).lower(),
                "mirror_score": round(float(best_det.get("score", 0.0)), 3),
                "iou_with_prop": round(best_iou, 3),
            })
    return hits


def _curtain_colocation_hits(
    prop: dict[str, Any],
    raw_detections_by_frame: dict[str, list[dict[str, Any]]] | None,
    *,
    iou_threshold: float = 0.65,
) -> list[dict[str, Any]]:
    if not raw_detections_by_frame:
        return []
    ev = prop.get("reconstruction_evidence") or {}
    obs = ev.get("observations") or []
    hits: list[dict[str, Any]] = []
    for o in obs:
        if not isinstance(o, dict):
            continue
        fi = o.get("frame_index")
        box = o.get("box_xyxy")
        if fi is None or not box:
            continue
        fk = f"frame_{int(fi):03d}.jpg"
        dets = raw_detections_by_frame.get(fk)
        if not dets:
            continue
        o_score = float(o.get("score", 0.0))
        for d in dets:
            lbl = str(d.get("label", "")).lower()
            if not any(tok in lbl for tok in ("curtain", "drape", "blinds")):
                continue
            d_score = float(d.get("score", 0.0))
            iou = _box_iou_2d(box, d.get("box_xyxy", [0, 0, 0, 0]))
            if iou >= iou_threshold and d_score >= o_score - 0.02:
                hits.append({
                    "frame_index": int(fi),
                    "curtain_label": lbl,
                    "curtain_score": round(d_score, 3),
                    "prop_score": round(o_score, 3),
                    "iou_with_prop": round(iou, 3),
                })
                break
    return hits


def apply_semantic_validation_v261(
    props: list[dict[str, Any]],
    support_relations: list[dict[str, Any]] | None = None,
    *,
    raw_detections_by_frame: dict[str, list[dict[str, Any]]] | None = None,
    obs_elevations_by_prop: dict[str, list[float]] | None = None,
    apply_safe_refinements: bool = True,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Engine V2.6.1 generalizable semantic validation & rejection layer.

    Returns ``(active_props, rejected_candidates, full_audit)``.
    Never mutates inputs, never hardcodes room IDs, colours, or object counts, and
    preserves every rejected candidate with full evidence for Studio review/restore.
    """
    from src.validation.playability import footprint as _fp

    base_props, base_audit = apply_context_aware_semantics(
        props, support_relations, apply_safe_refinements=apply_safe_refinements,
    )
    kitchen_ctx = _has_kitchen_context(base_props)
    by_id = {p["id"]: p for p in base_props}
    sup_map: dict[str, str] = {}
    for rel in support_relations or []:
        if rel.get("entity_id") and rel.get("supported_by"):
            sup_map[rel["entity_id"]] = str(rel["supported_by"])

    fp_map = {p["id"]: _fp(p) for p in base_props}

    active: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    full_audit: list[dict[str, Any]] = []

    for item, b_aud in zip(base_props, base_audit):
        pid = item["id"]
        cat = str(item.get("category", "unknown")).lower()
        orig_cat = str(b_aud.get("original_category", cat)).lower()
        conf = float(item.get("confidence", 0.0))
        w, h, d = [float(v) for v in item["size_whd"]]
        elev = float(item.get("elevation_m", 0.0))
        raw_labels = list(b_aud.get("raw_labels", []))
        evidence = list(b_aud.get("supporting_evidence", []))
        candidates = list(b_aud.get("candidate_labels", []))
        ownership = str(item.get("room_ownership", "current_room"))
        obs_count = len((item.get("reconstruction_evidence") or {}).get("observations") or [])
        n_frames = len((item.get("reconstruction_evidence") or {}).get("supporting_frames") or [])

        decision_state = "confirmed" if conf >= 0.72 and n_frames >= 2 else ("probable" if conf >= 0.48 else "ambiguous")
        review_req = bool(b_aud.get("manual_review_required", False))
        refined_cat = cat
        refined_conf = conf
        attached_to: str | None = None
        rejection_reason: str | None = None

        # Preserve honest room ownership state for adjacent-room fixtures (e.g. bathroom washbasin)
        if ownership == "adjacent_room":
            decision_state = "adjacent_room_candidate"
            evidence.append(f"room_ownership=adjacent_room")

        # Rule A: Cross-elevation fragmented cluster guard (catches impossible merges like
        # a bed-height blanket merged with a ceiling fan under one 'range hood' label!)
        elev_span, elev_gap = _obs_vertical_dispersion((obs_elevations_by_prop or {}).get(pid))
        is_elev_sensitive = cat in {"appliance", "stove", "microwave", "tv", "laptop"}
        is_explicit_ac = any("air conditioner" in r for r in raw_labels)
        if (
            is_elev_sensitive
            and not is_explicit_ac
            and conf < 0.58
            and ((elev_span >= 1.25 and elev_gap >= 0.55) or (h >= 1.65 and elev >= 0.30 and any("range hood" in r for r in raw_labels)))
        ):
            decision_state = "rejected_with_evidence"
            rejection_reason = "inconsistent_multiview_height_cluster"
            review_req = True
            evidence.append(f"vertical_dispersion_span={elev_span:.2f}m_gap={elev_gap:.2f}m_box_h={h:.2f}m_elev={elev:.2f}m")
            candidates.append({"category": "soft_furnishing_or_ceiling_fixture_mix", "score": 0.45, "reason": "non_contiguous_multi_height_merge"})

        # Rule B: Compound conflicting kitchen-only hallucination (e.g. 'range hood water purifier')
        # Never rejects a genuine kitchen fixture (kitchen_ctx=True) or genuine air conditioner!
        elif (
            cat in {"stove", "appliance"}
            and not is_explicit_ac
            and _is_compound_conflicting_kitchen_label(raw_labels)
            and not kitchen_ctx
            and conf < 0.52
        ):
            has_counter_below = (sup_map.get(pid) in by_id and str(by_id[sup_map[pid]].get("category", "")).lower() == "counter")
            if not has_counter_below and (elev >= 0.35 or conf < 0.45):
                decision_state = "rejected_with_evidence" if (conf < 0.45 and elev >= 1.0) else "unsupported"
                rejection_reason = "unsupported_conflicting_kitchen_label_in_non_kitchen_context"
                review_req = True
                evidence.append(f"compound_conflicting_raw={raw_labels}")
                evidence.append(f"non_kitchen_context_elev={elev:.2f}m_no_counter_support")
                candidates.append({"category": "decor_or_unclassified_object_review", "score": 0.40, "reason": "conflicting_kitchen_label_without_context"})

        # Rule C: Mirror vs TV co-location disambiguation
        elif cat in {"tv", "monitor"}:
            mirror_hits = _mirror_colocation_hits(item, raw_detections_by_frame)
            if len(mirror_hits) >= 2:
                # Check if nested inside / flush with a tall cabinet/wardrobe/desk host
                best_host: str | None = None
                best_cont = 0.0
                for other in base_props:
                    if other["id"] == pid:
                        continue
                    ocat = str(other.get("category", "")).lower()
                    if ocat not in {"cabinet", "wardrobe", "desk", "counter"}:
                        continue
                    inter = float(fp_map[pid].intersection(fp_map[other["id"]]).area)
                    cont = inter / max(1e-6, float(fp_map[pid].area))
                    if cont > best_cont:
                        best_cont = cont
                        best_host = other["id"]
                is_portrait = h >= w * 1.10
                if best_cont >= 0.55 or (is_portrait and len(mirror_hits) >= 3):
                    refined_cat = "mirror"
                    decision_state = "probable"
                    attached_to = best_host if best_cont >= 0.55 else None
                    refined_conf = round(min(0.85, max(0.55, float(np.mean([mh["mirror_score"] for mh in mirror_hits])) + 0.18)), 3)
                    review_req = True
                    evidence.append(f"co_located_mirror_hits={len(mirror_hits)}_host={attached_to}_cont={best_cont:.2f}")
                    candidates.insert(0, {"category": "mirror", "score": refined_conf, "reason": "multi_view_mirror_co_location"})
                else:
                    review_req = True
                    decision_state = "ambiguous"
                    evidence.append(f"partial_mirror_overlap_hits={len(mirror_hits)}")

        # Rule D: Curtain vs low-confidence chair/furniture overlap guard (flags, never deletes blindly!)
        elif cat in {"chair", "sofa", "appliance"} and conf < 0.52 and n_frames <= 2:
            curt_hits = _curtain_colocation_hits(item, raw_detections_by_frame)
            if curt_hits:
                decision_state = "ambiguous"
                review_req = True
                evidence.append(f"curtain_box_overlap_hits={len(curt_hits)}_max_iou={max(ch['iou_with_prop'] for ch in curt_hits):.2f}")
                candidates.append({"category": "curtain_or_drape_review", "score": max(ch["curtain_score"] for ch in curt_hits), "reason": "co_located_higher_scoring_curtain"})

        # Rule E: Laptop honesty — never overclaim 'confirmed' on low/moderate-conf flat laptop detections
        elif cat == "laptop" and orig_cat in {"tv", "monitor"}:
            if conf < 0.55:
                decision_state = "ambiguous"
                review_req = True
            else:
                decision_state = "probable"
            if h <= 0.25 and max(w, d) <= 0.45:
                evidence.append("compact_flat_device_could_be_laptop_or_closed_notebook")
                candidates.append({"category": "notebook_or_book_review", "score": 0.35, "reason": "flat_compact_bedside_profile"})

        # Rule F: Elevated explicit AC unit check (preserve genuine wall-mounted appliances!)
        elif cat == "appliance" and is_explicit_ac and elev >= 1.5 and conf >= 0.65:
            decision_state = "probable" if n_frames == 1 else "confirmed"
            evidence.append(f"explicit_wall_mounted_ac_elev={elev:.2f}m_conf={conf:.2f}")

        audit_entry = {
            "prop_id": pid,
            "original_category": orig_cat,
            "refined_category": refined_cat,
            "category_changed": refined_cat != orig_cat,
            "decision_state": decision_state,
            "rejection_reason": rejection_reason,
            "original_confidence": round(conf, 3),
            "refined_confidence": round(refined_conf, 3),
            "room_ownership": ownership,
            "attached_to": attached_to,
            "raw_labels": raw_labels,
            "supporting_frames": n_frames,
            "observation_count": obs_count,
            "vertical_dispersion_m": round(elev_span, 3),
            "vertical_gap_m": round(elev_gap, 3),
            "supporting_evidence": evidence,
            "candidate_labels": candidates,
            "manual_review_required": review_req,
        }
        full_audit.append(audit_entry)

        item["semantic_audit"] = audit_entry
        item["semantic_decision_state"] = decision_state
        if review_req:
            item["manual_review_required"] = True
            item["requires_review"] = True
        if attached_to:
            item["attached_to"] = attached_to
        if apply_safe_refinements and refined_cat != cat:
            if not item.get("original_category"):
                item["original_category"] = cat
            item["category"] = refined_cat
            item["confidence"] = refined_conf
            item["display_name"] = refined_cat.title()
        if decision_state == "rejected_with_evidence":
            rejected.append(item)
        else:
            active.append(item)

    return active, rejected, full_audit


# --- Engine V2.8.1 Generalizable Multi-View Semantic Fusion & AC/Curtain Split ---

_V28_KITCHEN_ALIAS_TOKENS = ("range hood", "range hooder", "chimney", "stove", "induction", "oven", "water purifier")
_V28_ELEVATION_SPLIT_CATS = frozenset({"appliance", "stove", "microwave", "tv", "monitor"})


def _infer_room_context_v28(
    props: list[dict[str, Any]],
    *,
    exclude_prop_id: str | None = None,
) -> dict[str, Any]:
    """Non-circular room context inference excluding the candidate prop itself.

    Prevents a hallucinated elevated stove or desk-labeled counter from serving
    as evidence for its own kitchen context!
    """
    in_room = [
        p for p in props
        if p.get("room_ownership", "current_room") == "current_room"
        and p.get("id") != exclude_prop_id
    ]
    has_bed = any(
        str(p.get("category", "")).lower() == "bed" and float(p.get("confidence", 0.0)) >= 0.45
        for p in in_room
    )
    has_sink = any(
        str(p.get("category", "")).lower() == "sink" and float(p.get("confidence", 0.0)) >= 0.35
        for p in in_room
    )
    has_fridge = any(
        str(p.get("category", "")).lower() == "refrigerator" and float(p.get("confidence", 0.0)) >= 0.40
        for p in in_room
    )
    has_counter = any(
        str(p.get("category", "")).lower() == "counter" and float(p.get("confidence", 0.0)) >= 0.40
        for p in in_room
    )
    cooking_anchors = sum(
        1 for p in in_room
        if str(p.get("category", "")).lower() in {"stove", "microwave"}
        and float(p.get("elevation_m", 0.0)) < 1.50
        and float(p.get("confidence", 0.0)) >= 0.40
    )

    if (has_sink or has_fridge) and (has_counter or cooking_anchors >= 1 or not has_bed):
        label = "kitchen_dominant"
    elif has_bed and not has_sink and not has_fridge:
        label = "bedroom_dominant"
    elif has_counter and cooking_anchors >= 1:
        label = "kitchen_dominant"
    else:
        label = "mixed_or_unknown"
    return {
        "context": label,
        "has_bed": has_bed,
        "has_sink": has_sink,
        "has_fridge": has_fridge,
        "has_counter": has_counter,
        "cooking_anchors": cooking_anchors,
    }


def _weighted_label_support_v28(obs: list[dict[str, Any]]) -> tuple[dict[str, float], dict[str, int]]:
    """Aggregate independent per-frame max(score)^2 support per raw label.

    Prevents neighboring repeated frames or many weak 0.30 false alarms from
    overriding strong multi-view consensus.
    """
    best_per_frame_lbl: dict[tuple[int, str], float] = {}
    counts: dict[str, int] = {}
    for o in obs:
        if not isinstance(o, dict):
            continue
        raw = str(o.get("raw_label", "")).strip().lower()
        if not raw:
            continue
        sc = max(0.0, min(1.0, float(o.get("score", 0.0))))
        counts[raw] = counts.get(raw, 0) + 1
        fi = int(o.get("frame_index", -1))
        key = (fi, raw)
        if sc > best_per_frame_lbl.get(key, 0.0):
            best_per_frame_lbl[key] = sc
    weights: dict[str, float] = {}
    for (_, raw), sc in best_per_frame_lbl.items():
        weights[raw] = weights.get(raw, 0.0) + sc * sc
    return weights, counts


def prune_elevation_outlier_observations_v28(
    props: list[dict[str, Any]],
    *,
    min_primary_obs: int = 3,
    min_primary_score: float = 0.58,
    min_score_gap: float = 0.22,
    min_vertical_sep_m: float = 0.55,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split/prune low-confidence observations far vertically from a strong elevation band.

    Fixes upstream cross-height merges such as weak ``range hood`` curtain boxes
    (score ~0.31, y ~0.75 m) merged into a strong wall-mounted ``air conditioner``
    band (score ~0.80, y ~2.20 m), without hardcoding any room or appliance!
    """
    out_props: list[dict[str, Any]] = []
    split_audit: list[dict[str, Any]] = []
    for p in props:
        item = deepcopy(p)
        cat = str(item.get("category", "")).lower()
        ev = item.get("reconstruction_evidence") or {}
        obs = [o for o in (ev.get("observations") or []) if isinstance(o, dict)]
        if cat not in _V28_ELEVATION_SPLIT_CATS or len(obs) < (min_primary_obs + 1):
            out_props.append(item)
            continue

        # Collect observations with valid 3D p05/p95 bounds
        valid = []
        for o in obs:
            b = o.get("bounds_p05_p95_m")
            if isinstance(b, list) and len(b) == 2 and len(b[0]) == 3 and len(b[1]) == 3:
                yc = 0.5 * (float(b[0][1]) + float(b[1][1]))
                valid.append((o, b, yc, float(o.get("score", 0.0))))
        if len(valid) < (min_primary_obs + 1):
            out_props.append(item)
            continue

        # Anchor primary elevation band on high-confidence observations
        strong = [v for v in valid if v[3] >= min_primary_score]
        if len(strong) < min_primary_obs:
            out_props.append(item)
            continue
        ys_strong = [v[2] for v in strong]
        band_med = float(np.median(ys_strong))
        band_max_score = max(v[3] for v in strong)
        # Ensure strong anchor observations themselves are vertically compact (<= 0.60 m span)
        if (max(ys_strong) - min(ys_strong)) > 0.60:
            out_props.append(item)
            continue

        kept: list[tuple[dict[str, Any], list[list[float]], float, float]] = []
        pruned: list[dict[str, Any]] = []
        for rec in valid:
            o, b, yc, sc = rec
            v_sep = abs(yc - band_med)
            if v_sep >= min_vertical_sep_m and sc <= (band_max_score - min_score_gap):
                pruned.append({
                    "frame_index": o.get("frame_index"),
                    "raw_label": o.get("raw_label"),
                    "score": round(sc, 3),
                    "y_center_m": round(yc, 3),
                    "vertical_sep_from_band_m": round(v_sep, 3),
                    "reason": "low_score_elevation_outlier_pruned",
                })
            else:
                kept.append(rec)

        if not pruned or len(kept) < min_primary_obs:
            out_props.append(item)
            continue

        # Recompute tight robust 3D bounds strictly from the kept primary-band observations
        x0s = [float(b[0][0]) for _, b, _, _ in kept]
        x1s = [float(b[1][0]) for _, b, _, _ in kept]
        y0s = [float(b[0][1]) for _, b, _, _ in kept]
        y1s = [float(b[1][1]) for _, b, _, _ in kept]
        z0s = [float(b[0][2]) for _, b, _, _ in kept]
        z1s = [float(b[1][2]) for _, b, _, _ in kept]
        nx0, nx1 = float(np.percentile(x0s, 15)), float(np.percentile(x1s, 85))
        ny0, ny1 = float(np.percentile(y0s, 15)), float(np.percentile(y1s, 85))
        nz0, nz1 = float(np.percentile(z0s, 15)), float(np.percentile(z1s, 85))
        nw = max(0.18, nx1 - nx0)
        nh = max(0.12, ny1 - ny0)
        nd = max(0.12, nz1 - nz0)
        old_size = [float(v) for v in item["size_whd"]]
        old_elev = float(item.get("elevation_m", 0.0))

        item["size_whd"] = [round(nw, 3), round(nh, 3), round(nd, 3)]
        item["elevation_m"] = round(max(0.0, ny0), 3)
        item["center_xyz"] = [
            round(0.5 * (nx0 + nx1), 3),
            round(max(0.0, ny0) + 0.5 * nh, 3),
            round(0.5 * (nz0 + nz1), 3),
        ]
        ev["observations"] = [o for o, _, _, _ in kept]
        ev["supporting_frames"] = sorted({int(o["frame_index"]) for o, _, _, _ in kept if o.get("frame_index") is not None})
        ev["pruned_outlier_observations"] = pruned
        item["reconstruction_evidence"] = ev
        item["bounds_refinement_v28"] = {
            "action": "elevation_outlier_pruned",
            "old_size_whd": old_size,
            "new_size_whd": item["size_whd"],
            "old_elevation_m": round(old_elev, 3),
            "new_elevation_m": item["elevation_m"],
            "kept_obs": len(kept),
            "pruned_obs": len(pruned),
            "band_median_y_m": round(band_med, 3),
        }
        split_audit.append({
            "prop_id": item["id"],
            "category": cat,
            **item["bounds_refinement_v28"],
            "pruned_labels": sorted({str(x.get("raw_label")) for x in pruned}),
        })
        out_props.append(item)
    return out_props, split_audit


def apply_semantic_validation_v28(
    props: list[dict[str, Any]],
    support_relations: list[dict[str, Any]] | None = None,
    *,
    raw_detections_by_frame: dict[str, list[dict[str, Any]]] | None = None,
    obs_elevations_by_prop: dict[str, list[float]] | None = None,
    apply_safe_refinements: bool = True,
    enable_elevation_prune: bool = True,
    enable_curtain_vs_storage_reject: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Engine V2.8.1 evidence-weighted semantic validation & AC/curtain split layer.

    Returns ``(active_props, rejected_candidates, full_audit, elevation_split_audit)``.
    Preserves viewer-compatible ``category`` values while recording richer
    ``semantic_subtype`` labels (e.g. ``air_conditioner``, ``monitor``).
    """
    from src.validation.playability import footprint as _fp

    elevation_split_audit: list[dict[str, Any]] = []
    working_props = props
    if enable_elevation_prune:
        working_props, elevation_split_audit = prune_elevation_outlier_observations_v28(props)

    active, rejected, base_audit = apply_semantic_validation_v261(
        working_props,
        support_relations,
        raw_detections_by_frame=raw_detections_by_frame,
        obs_elevations_by_prop=obs_elevations_by_prop,
        apply_safe_refinements=apply_safe_refinements,
    )

    # Identify strong explicit wall-mounted air-conditioner clusters for co-location check
    all_props = active + rejected
    ac_clusters: list[dict[str, Any]] = []
    for p in active:
        ev_obs = (p.get("reconstruction_evidence") or {}).get("observations") or []
        weights, counts = _weighted_label_support_v28(ev_obs)
        ac_w = sum(v for k, v in weights.items() if "air conditioner" in k)
        tot_w = max(1e-6, sum(weights.values()))
        if ac_w / tot_w >= 0.60 and float(p.get("elevation_m", 0.0)) >= 1.50:
            p["semantic_subtype"] = "air_conditioner"
            ac_clusters.append(p)
            if p.get("semantic_audit"):
                p["semantic_audit"]["semantic_subtype"] = "air_conditioner"
                p["semantic_audit"]["label_weights_score2"] = {k: round(v, 3) for k, v in sorted(weights.items())}

    new_active: list[dict[str, Any]] = []
    new_rejected: list[dict[str, Any]] = list(rejected)
    by_id = {p["id"]: p for p in all_props}
    sup_map = {str(r["entity_id"]): str(r["supported_by"]) for r in (support_relations or []) if r.get("entity_id") and r.get("supported_by")}
    fp_ac = {p["id"]: _fp(p) for p in ac_clusters}

    audit_by_id = {a["prop_id"]: a for a in base_audit}
    for item in active:
        pid = item["id"]
        cat = str(item.get("category", "")).lower()
        conf = float(item.get("confidence", 0.0))
        w, h, d = [float(v) for v in item["size_whd"]]
        elev = float(item.get("elevation_m", 0.0))
        ev_obs = (item.get("reconstruction_evidence") or {}).get("observations") or []
        weights, _ = _weighted_label_support_v28(ev_obs)
        raw_labels = sorted(weights.keys())
        ctx = _infer_room_context_v28(active, exclude_prop_id=pid)
        aud = audit_by_id.get(pid, item.get("semantic_audit") or {})
        aud["room_context_v28"] = ctx["context"]
        aud["label_weights_score2"] = {k: round(v, 3) for k, v in sorted(weights.items())}

        # Rule V2.8-A: Ceiling-height kitchen-label hallucination (e.g. split AC labeled 'range hooder'/'stove')
        has_kitchen_alias = any(tok in rl for rl in raw_labels for tok in _V28_KITCHEN_ALIAS_TOKENS)
        if cat in {"stove", "appliance"} and item.get("semantic_subtype") != "air_conditioner" and has_kitchen_alias:
            # Check direct 3D overlap with an explicit strong AC cluster at similar height
            item_fp = _fp(item)
            overlapping_ac = None
            for ac in ac_clusters:
                if ac["id"] == pid:
                    continue
                inter = float(item_fp.intersection(fp_ac[ac["id"]]).area)
                if inter <= 1e-4:
                    continue
                ac_e = float(ac.get("elevation_m", 0.0))
                ac_h = float(ac["size_whd"][1])
                v_ov = min(elev + h, ac_e + ac_h) - max(elev, ac_e)
                if v_ov >= 0.08:
                    overlapping_ac = ac["id"]
                    break
            if overlapping_ac is not None:
                aud["decision_state"] = "rejected_with_evidence"
                aud["rejection_reason"] = "duplicate_of_air_conditioner_cluster"
                aud["duplicate_of"] = overlapping_ac
                aud["manual_review_required"] = True
                aud.setdefault("supporting_evidence", []).append(f"overlaps_explicit_ac={overlapping_ac}_elev={elev:.2f}m")
                item["semantic_audit"] = aud
                item["semantic_decision_state"] = "rejected_with_evidence"
                item["manual_review_required"] = True
                item["requires_review"] = True
                new_rejected.append(item)
                continue
            if ctx["context"] == "bedroom_dominant" and (elev >= 1.65 or (cat == "stove" and elev >= 1.25)):
                aud["decision_state"] = "rejected_with_evidence"
                aud["rejection_reason"] = "unsupported_ceiling_kitchen_label_in_bedroom_context"
                aud["manual_review_required"] = True
                aud.setdefault("supporting_evidence", []).append(f"room_context=bedroom_dominant_elev={elev:.2f}m_raw={raw_labels}")
                item["semantic_audit"] = aud
                item["semantic_decision_state"] = "rejected_with_evidence"
                item["manual_review_required"] = True
                item["requires_review"] = True
                new_rejected.append(item)
                continue

        # Rule V2.8.1-C (opt-in): Low-confidence storage cluster dominated by co-located curtain/blinds
        # Requires >=2 distinct frames where a higher-or-equal scoring curtain/blinds box overlaps at IoU >= 0.85!
        if (
            enable_curtain_vs_storage_reject
            and cat in {"wardrobe", "cabinet", "bookshelf"}
            and conf < 0.45
            and raw_detections_by_frame
        ):
            curt_dom_hits = _curtain_colocation_hits(item, raw_detections_by_frame, iou_threshold=0.85)
            dom_frames = sorted({h["frame_index"] for h in curt_dom_hits if h["curtain_score"] >= h["prop_score"]})
            if len(dom_frames) >= 2:
                aud["decision_state"] = "rejected_with_evidence"
                aud["rejection_reason"] = "mislabeled_curtain_or_blinds"
                aud["semantic_subtype"] = "curtain_hypothesis"
                aud["manual_review_required"] = True
                aud.setdefault("supporting_evidence", []).append(
                    f"curtain_dominates_frames={dom_frames}_max_iou={max(h['iou_with_prop'] for h in curt_dom_hits):.3f}"
                )
                aud["curtain_co_location_hits"] = curt_dom_hits
                item["semantic_audit"] = aud
                item["semantic_decision_state"] = "rejected_with_evidence"
                item["manual_review_required"] = True
                item["requires_review"] = True
                new_rejected.append(item)
                continue

        # Rule V2.8-B: Desktop monitor vs TV/laptop refinement (viewer-safe category='tv', subtype='monitor')
        if cat == "tv" and elev >= 0.65 and max(w, d) <= 0.65 and min(w, d) <= 0.14:
            host_id = sup_map.get(pid)
            host_cat = str(by_id[host_id].get("category", "")).lower() if host_id in by_id else None
            if host_cat in {"desk", "counter", "table"} or elev <= 1.25:
                item["semantic_subtype"] = "monitor"
                item["display_name"] = "Monitor"
                item["stylized_asset_hint"] = "monitor"
                aud["semantic_subtype"] = "monitor"
                aud.setdefault("supporting_evidence", []).append(f"compact_desk_level_display_elev={elev:.2f}m_host={host_cat}")

        item["semantic_audit"] = aud
        new_active.append(item)

    return new_active, new_rejected, list(audit_by_id.values()), elevation_split_audit


def apply_monitor_subtype_post_thin_v281(
    props: list[dict[str, Any]],
    support_relations: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Engine V2.8.1 post-thinning desktop monitor subtype tagger.

    Runs AFTER ``apply_thin_physical_geometry_v263()`` so thin flatscreen
    displays (e.g. ``depth=0.044 m``) seated on a desk/counter/table at eye/desk
    elevation receive ``semantic_subtype="monitor"`` and avoid laptop confusion.
    """
    by_id = {p["id"]: p for p in props}
    sup_map = {
        str(r["entity_id"]): str(r["supported_by"])
        for r in (support_relations or [])
        if r.get("entity_id") and r.get("supported_by")
    }
    tagged: list[dict[str, Any]] = []
    for item in props:
        cat = str(item.get("category", "")).lower()
        if cat != "tv" or item.get("semantic_subtype") == "monitor":
            continue
        w, h, d = [float(v) for v in item["size_whd"]]
        elev = float(item.get("elevation_m", 0.0))
        if elev >= 0.65 and max(w, d) <= 0.70 and min(w, d) <= 0.14:
            host_id = sup_map.get(item["id"])
            host_cat = str(by_id[host_id].get("category", "")).lower() if host_id in by_id else None
            if host_cat in {"desk", "counter", "table"} or elev <= 1.25:
                item["semantic_subtype"] = "monitor"
                item["display_name"] = "Monitor"
                item["stylized_asset_hint"] = "monitor"
                aud = item.setdefault("semantic_audit", {})
                aud["semantic_subtype"] = "monitor"
                aud.setdefault("supporting_evidence", []).append(
                    f"post_thin_desk_monitor_depth={min(w, d):.3f}m_elev={elev:.2f}m_host={host_cat}"
                )
                tagged.append({
                    "prop_id": item["id"],
                    "depth_m": round(min(w, d), 3),
                    "elevation_m": round(elev, 3),
                    "host_category": host_cat,
                    "subtype": "monitor",
                })
    return tagged


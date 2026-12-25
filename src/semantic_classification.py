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

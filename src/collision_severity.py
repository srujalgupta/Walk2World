"""Physical collision severity & multi-component storage audit (Engine V2.8.1).

Separates relationship labels (e.g. ``chair_adjacent_review``) from actual
physical severity (``pct_a_occupied``, ``pct_b_occupied``, penetration depth,
minimum separation vector) so a review tag never hides a severe collision.
"""
from __future__ import annotations

from itertools import combinations
from typing import Any

from src.validation.playability import footprint


def _obs_frames(prop: dict[str, Any]) -> set[int]:
    ev = prop.get("reconstruction_evidence")
    if not isinstance(ev, dict):
        return set()
    sf = ev.get("supporting_frames")
    if isinstance(sf, list):
        return {int(f) for f in sf if isinstance(f, (int, float))}
    return set()


def _severity_grade(vol_m3: float, max_pct: float, pen_m: float) -> str:
    if vol_m3 >= 0.10 or max_pct >= 35.0 or pen_m >= 0.25:
        return "critical"
    if vol_m3 >= 0.03 or max_pct >= 15.0 or pen_m >= 0.12:
        return "high"
    if vol_m3 >= 0.008 or max_pct >= 5.0 or pen_m >= 0.05:
        return "moderate"
    return "low"


def audit_collision_severity(
    props: list[dict[str, Any]],
    *,
    relationship_pairs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute severity-graded physical intersections independent of label names."""
    rel_lookup: dict[tuple[str, str], str] = {}
    for rp in relationship_pairs or []:
        a, b = str(rp.get("a", "")), str(rp.get("b", ""))
        if a and b:
            rel_lookup[(min(a, b), max(a, b))] = str(rp.get("relationship") or rp.get("classification") or "unknown")

    active = [p for p in props if str(p.get("room_ownership", "current_room")) != "adjacent_room"]
    fps = {p["id"]: footprint(p) for p in active}
    bounds = {pid: fp.bounds for pid, fp in fps.items()}
    rows: list[dict[str, Any]] = []

    for a, b in combinations(active, 2):
        ba, bb = bounds[a["id"]], bounds[b["id"]]
        if ba[2] <= bb[0] or ba[0] >= bb[2] or ba[3] <= bb[1] or ba[1] >= bb[3]:
            continue
        pa, pb = fps[a["id"]], fps[b["id"]]
        inter = pa.intersection(pb)
        ia = float(inter.area)
        if ia <= 1e-4:
            continue
        ya0, yb0 = float(a.get("elevation_m", 0.0)), float(b.get("elevation_m", 0.0))
        ha, hb = float(a["size_whd"][1]), float(b["size_whd"][1])
        v_ov = min(ya0 + ha, yb0 + hb) - max(ya0, yb0)
        if v_ov <= 0.005:
            continue

        vol_a = max(1e-6, float(pa.area) * ha)
        vol_b = max(1e-6, float(pb.area) * hb)
        ivol = ia * v_ov
        pct_a = min(100.0, 100.0 * ivol / vol_a)
        pct_b = min(100.0, 100.0 * ivol / vol_b)
        min_area = max(1e-6, min(float(pa.area), float(pb.area)))
        h_cont = float(ia / min_area)
        v_cont = float(v_ov / max(1e-6, min(ha, hb)))

        # Axis-aligned minimum separation translation estimate (for reporting only; never auto-moves!)
        ax0, az0, ax1, az1 = pa.bounds
        bx0, bz0, bx1, bz1 = pb.bounds
        ox = min(ax1, bx1) - max(ax0, bx0)
        oz = min(az1, bz1) - max(az0, bz0)
        pen_depth = max(0.0, min(ox, oz))
        if ox <= oz:
            sign = 1.0 if (ax0 + ax1) >= (bx0 + bx1) else -1.0
            sep_vec = [round(sign * ox, 4), 0.0]
        else:
            sign = 1.0 if (az0 + az1) >= (bz0 + bz1) else -1.0
            sep_vec = [0.0, round(sign * oz, 4)]

        fa, fb = _obs_frames(a), _obs_frames(b)
        shared = sorted(fa & fb)
        min_f = min(len(fa), len(fb))
        f_ratio = round(len(shared) / min_f, 3) if min_f > 0 else 0.0

        cats = {str(a.get("category", "")).lower(), str(b.get("category", "")).lower()}
        multi_comp_candidate = bool(
            cats == {"cabinet", "counter"}
            and h_cont >= 0.80
            and abs(ha - hb) >= 0.50
            and f_ratio >= 0.75
        )
        key = (min(a["id"], b["id"]), max(a["id"], b["id"]))
        rel_label = rel_lookup.get(key, "multi_component_unit_review" if multi_comp_candidate else "physical_overlap")
        grade = _severity_grade(ivol, max(pct_a, pct_b), pen_depth)
        rows.append({
            "a": a["id"],
            "b": b["id"],
            "category_a": a.get("category"),
            "category_b": b.get("category"),
            "relationship": rel_label,
            "severity_grade": grade,
            "intersection_volume_m3": round(ivol, 5),
            "pct_a_occupied": round(pct_a, 2),
            "pct_b_occupied": round(pct_b, 2),
            "horizontal_containment_min": round(h_cont, 4),
            "vertical_containment_min": round(v_cont, 4),
            "vertical_overlap_m": round(v_ov, 4),
            "max_penetration_depth_m": round(pen_depth, 4),
            "min_separation_translation_xz_m": sep_vec,
            "confidence_a": round(float(a.get("confidence", 0.0)), 3),
            "confidence_b": round(float(b.get("confidence", 0.0)), 3),
            "shared_frames": shared,
            "frame_overlap_ratio": f_ratio,
            "multi_component_storage_candidate": multi_comp_candidate,
        })

    rows.sort(key=lambda r: -r["intersection_volume_m3"])
    by_grade: dict[str, int] = {}
    for r in rows:
        g = r["severity_grade"]
        by_grade[g] = by_grade.get(g, 0) + 1
    return {
        "schema": "w2w_collision_severity_v281",
        "total_pairs": len(rows),
        "total_pairwise_volume_m3": round(sum(r["intersection_volume_m3"] for r in rows), 5),
        "counts_by_severity": by_grade,
        "critical_or_high_count": by_grade.get("critical", 0) + by_grade.get("high", 0),
        "pairs": rows,
    }

"""Shared wall & reciprocal doorway reconciliation across adjacent rooms (Engine V3.0 Alpha).

Prevents duplicate walls occupying the same space, preserves dual-side room-facing
appearances, validates geometric compatibility (center, width, height, elevation,
wall normal orientation, room adjacency), and enforces reciprocal one-to-one
doorway association. Never creates a traversable opening through a confirmed solid wall.
"""
from __future__ import annotations

import math
from typing import Any

from src.house_manifest import make_stable_id


def _wall_frame(wall: dict[str, Any], offset_xz: tuple[float, float] = (0.0, 0.0)) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float], tuple[float, float], float]:
    ox, oz = float(offset_xz[0]), float(offset_xz[1])
    a = (float(wall["start_xz"][0]) + ox, float(wall["start_xz"][1]) + oz)
    b = (float(wall["end_xz"][0]) + ox, float(wall["end_xz"][1]) + oz)
    dx, dz = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dz)
    if length < 1e-6:
        return a, b, (1.0, 0.0), (0.0, 1.0), 0.0
    u = (dx / length, dz / length)
    n = (-u[1], u[0])
    return a, b, u, n, length


def reconcile_shared_walls(
    rooms: list[dict[str, Any]],
    *,
    max_separation_m: float = 0.25,
    min_overlap_m: float = 0.35,
    min_parallel_dot: float = 0.96,
    max_elevation_diff_m: float = 0.20,
) -> dict[str, Any]:
    """Reconcile overlapping collinear walls between adjacent rooms without duplicates.

    Each item in ``rooms`` has:
    - ``room_id`` (str)
    - ``walls`` (list of wall dicts with ``id``, ``start_xz``, ``end_xz``, optional ``thickness_m``, ``material``/``color_rgba``)
    - optional ``offset_xz`` ([ox, oz])
    - optional ``floor_elevation_m`` (float)
    """
    entries: list[tuple[str, float, dict[str, Any], tuple[float, float], tuple[float, float], tuple[float, float], tuple[float, float], float]] = []
    for r in sorted(rooms, key=lambda x: str(x["room_id"])):
        rid = str(r["room_id"])
        ox, oz = (float(r["offset_xz"][0]), float(r["offset_xz"][1])) if r.get("offset_xz") else (0.0, 0.0)
        elev = float(r.get("floor_elevation_m", 0.0))
        for w in r.get("walls") or []:
            a, b, u, n, length = _wall_frame(w, (ox, oz))
            if length >= 0.2:
                entries.append((rid, elev, w, a, b, u, n, length))

    shared_walls: list[dict[str, Any]] = []
    suppressed_keys: set[tuple[str, str]] = set()
    disagreements: list[dict[str, Any]] = []

    for i in range(len(entries)):
        ra, ea, wa, a0, a1, ua, na, la = entries[i]
        for j in range(i + 1, len(entries)):
            rb, eb, wb, b0, b1, ub, nb, lb = entries[j]
            if ra == rb:
                continue
            dot = ua[0] * ub[0] + ua[1] * ub[1]
            if abs(dot) < min_parallel_dot:
                continue
            d_perp = abs((b0[0] - a0[0]) * na[0] + (b0[1] - a0[1]) * na[1])
            if d_perp > max_separation_m:
                continue
            t0 = (b0[0] - a0[0]) * ua[0] + (b0[1] - a0[1]) * ua[1]
            t1 = (b1[0] - a0[0]) * ua[0] + (b1[1] - a0[1]) * ua[1]
            ov_lo = max(0.0, min(t0, t1))
            ov_hi = min(la, max(t0, t1))
            ov = ov_hi - ov_lo
            if ov < min_overlap_m:
                continue

            elev_diff = abs(ea - eb)
            # Midline between wall A and wall B along na
            signed_off = ((b0[0] - a0[0]) * na[0] + (b0[1] - a0[1]) * na[1]) * 0.5
            s_xz = [round(a0[0] + ua[0] * ov_lo + na[0] * signed_off, 4), round(a0[1] + ua[1] * ov_lo + na[1] * signed_off, 4)]
            e_xz = [round(a0[0] + ua[0] * ov_hi + na[0] * signed_off, 4), round(a0[1] + ua[1] * ov_hi + na[1] * signed_off, 4)]
            thick = max(float(wa.get("thickness_m", 0.14)), float(wb.get("thickness_m", 0.14)), round(d_perp, 4))
            thick = min(0.40, max(0.08, thick))

            status = "reconciled" if (d_perp <= 0.18 and elev_diff <= max_elevation_diff_m) else "uncertain"
            if d_perp > 0.18 or elev_diff > max_elevation_diff_m:
                disagreements.append({
                    "room_a": ra,
                    "wall_a": wa["id"],
                    "room_b": rb,
                    "wall_b": wb["id"],
                    "separation_m": round(d_perp, 4),
                    "elevation_diff_m": round(elev_diff, 4),
                })

            sw_id = make_stable_id("sw", ra, wa["id"], rb, wb["id"])
            shared_walls.append({
                "shared_wall_id": sw_id,
                "room_a": ra,
                "wall_a_id": wa["id"],
                "room_b": rb,
                "wall_b_id": wb["id"],
                "start_xz": s_xz,
                "end_xz": e_xz,
                "thickness_m": round(thick, 4),
                "overlap_length_m": round(ov, 4),
                "separation_m": round(d_perp, 4),
                "elevation_diff_m": round(elev_diff, 4),
                "opposite_normals": bool(dot < 0.0),
                "side_a_appearance": wa.get("material") or ({"color_rgba": wa["color_rgba"]} if wa.get("color_rgba") else None),
                "side_b_appearance": wb.get("material") or ({"color_rgba": wb["color_rgba"]} if wb.get("color_rgba") else None),
                "owner_room_id": ra,
                "status": status,
            })
            if status == "reconciled":
                suppressed_keys.add((rb, wb["id"]))

    return {
        "shared_walls": shared_walls,
        "suppressed_duplicate_walls": sorted([{"room_id": r, "wall_id": w} for r, w in suppressed_keys], key=lambda x: (x["room_id"], x["wall_id"])),
        "disagreements": disagreements,
        "duplicate_count_removed": len(suppressed_keys),
    }


def _classify_opening_kind(op: dict[str, Any]) -> str:
    t = str(op.get("type", "door")).lower()
    mech = str(op.get("mechanism", "")).lower()
    state = str(op.get("initial_state", "")).lower()
    if t == "archway" or op.get("is_open_passage"):
        return "open_passage"
    if op.get("ambiguous") or op.get("status") == "ambiguous":
        return "ambiguous_opening"
    if mech == "sliding":
        return "sliding_door"
    if state == "closed":
        return "closed_door"
    return "hinged_door"


def associate_shared_doorways_reciprocal(
    doors_a: list[dict[str, Any]],
    doors_b: list[dict[str, Any]],
    *,
    room_a: str = "room_a",
    room_b: str = "room_b",
    shared_wall_id: str | None = None,
    max_center_dist_m: float = 0.55,
    max_width_diff_m: float = 0.25,
    max_height_diff_m: float = 0.30,
    max_elev_diff_m: float = 0.20,
    min_normal_alignment: float = 0.85,
    solid_wall_blocks: bool = False,
) -> dict[str, Any]:
    """Reciprocal one-to-one doorway association with full geometric & adjacency validation.

    Rejects:
    - Non-reciprocal pairings (when A prefers B1 while B1 strongly prefers A2)
    - Center-proximity-only pairs with incompatible width, height, elevation, or normals
    - Any pair crossing a confirmed solid wall (``solid_wall_blocks=True``)
    """
    if solid_wall_blocks:
        return {
            "confirmed": [],
            "ambiguous": [],
            "rejected": [
                {"door_a_id": da["door_id"], "door_b_id": db["door_id"], "reason": "blocked_by_confirmed_solid_wall"}
                for da in doors_a for db in doors_b
            ],
            "unmatched_a": [da["door_id"] for da in doors_a],
            "unmatched_b": [db["door_id"] for db in doors_b],
        }

    def _pair_score(da: dict[str, Any], db: dict[str, Any]) -> tuple[bool, float, str | None, dict[str, float]]:
        pa, pb = da["center_xz"], db["center_xz"]
        na, nb = da["normal_xz"], db["normal_xz"]
        wa, wb = float(da.get("width_m", 0.85)), float(db.get("width_m", 0.85))
        ha, hb = float(da.get("height_m", 2.05)), float(db.get("height_m", 2.05))
        ea, eb = float(da.get("floor_elevation_m", 0.0)), float(db.get("floor_elevation_m", 0.0))

        dist = math.hypot(float(pa[0]) - float(pb[0]), float(pa[1]) - float(pb[1]))
        wdiff = abs(wa - wb)
        hdiff = abs(ha - hb)
        ediff = abs(ea - eb)
        dot_abs = abs(float(na[0]) * float(nb[0]) + float(na[1]) * float(nb[1]))
        dot_signed = float(na[0]) * float(nb[0]) + float(na[1]) * float(nb[1])
        metrics = {
            "center_dist_m": round(dist, 4),
            "width_diff_m": round(wdiff, 4),
            "height_diff_m": round(hdiff, 4),
            "elevation_diff_m": round(ediff, 4),
            "normal_dot_abs": round(dot_abs, 4),
            "opposite_normals": 1.0 if dot_signed < -0.5 else 0.0,
        }
        if dist > max_center_dist_m:
            return False, 0.0, "center_too_far", metrics
        if wdiff > max_width_diff_m:
            return False, 0.0, "incompatible_width", metrics
        if hdiff > max_height_diff_m:
            return False, 0.0, "incompatible_height", metrics
        if ediff > max_elev_diff_m:
            return False, 0.0, "incompatible_floor_elevation", metrics
        if dot_abs < min_normal_alignment:
            return False, 0.0, "incompatible_wall_normal", metrics

        # Note: require strong evidence for confirmed matches; partial observations lower confidence
        partial = bool(da.get("partial") or db.get("partial"))
        score = (
            0.35 * (1.0 - dist / max_center_dist_m)
            + 0.25 * (1.0 - wdiff / max_width_diff_m)
            + 0.15 * (1.0 - hdiff / max_height_diff_m)
            + 0.10 * (1.0 - ediff / max_elev_diff_m)
            + 0.15 * dot_abs
        )
        if partial:
            score *= 0.80
        return True, max(0.0, min(1.0, score)), None, metrics

    # Score matrix
    scores: dict[tuple[int, int], tuple[float, dict[str, float]]] = {}
    rejected: list[dict[str, Any]] = []
    for ai, da in enumerate(doors_a):
        for bi, db in enumerate(doors_b):
            ok, sc, reason, metrics = _pair_score(da, db)
            if ok:
                scores[(ai, bi)] = (sc, metrics)
            elif metrics["center_dist_m"] <= max_center_dist_m * 1.5:
                rejected.append({
                    "door_a_id": da["door_id"],
                    "door_b_id": db["door_id"],
                    "reason": reason,
                    **metrics,
                })

    # Reciprocal best matches (strict one-to-one)
    best_for_a: dict[int, int] = {}
    for ai in range(len(doors_a)):
        cands = [(sc, bi) for (a_i, bi), (sc, _) in scores.items() if a_i == ai]
        if cands:
            cands.sort(reverse=True)
            best_for_a[ai] = cands[0][1]

    best_for_b: dict[int, int] = {}
    for bi in range(len(doors_b)):
        cands = [(sc, ai) for (ai, b_i), (sc, _) in scores.items() if b_i == bi]
        if cands:
            cands.sort(reverse=True)
            best_for_b[bi] = cands[0][1]

    confirmed: list[dict[str, Any]] = []
    ambiguous: list[dict[str, Any]] = []
    matched_a: set[int] = set()
    matched_b: set[int] = set()

    for ai, bi in sorted(best_for_a.items()):
        if best_for_b.get(bi) != ai:
            continue
        sc, metrics = scores[(ai, bi)]
        da, db = doors_a[ai], doors_b[bi]
        matched_a.add(ai)
        matched_b.add(bi)

        kind_a = _classify_opening_kind(da)
        kind_b = _classify_opening_kind(db)
        kind = kind_a if kind_a == kind_b else ("ambiguous_opening" if "ambiguous_opening" in (kind_a, kind_b) else kind_a)
        is_amb = (kind == "ambiguous_opening") or (sc < 0.55) or bool(da.get("ambiguous") or db.get("ambiguous"))
        status = "ambiguous_shared" if is_amb else "confirmed_shared"
        # Closed doors are NOT freely traversable until opened, ambiguous openings are NEVER traversable
        traversable = (not is_amb) and (kind not in {"closed_door", "ambiguous_opening"})

        cx = 0.5 * (float(da["center_xz"][0]) + float(db["center_xz"][0]))
        cz = 0.5 * (float(da["center_xz"][1]) + float(db["center_xz"][1]))
        portal = {
            "portal_id": make_stable_id("portal", room_a, room_b, da["door_id"], db["door_id"]),
            "shared_wall_id": shared_wall_id,
            "opening_kind": kind,
            "room_a": room_a,
            "door_a_id": da["door_id"],
            "room_b": room_b,
            "door_b_id": db["door_id"],
            "destination": None,
            "center_xz": [round(cx, 4), round(cz, 4)],
            "normal_xz": [round(float(da["normal_xz"][0]), 4), round(float(da["normal_xz"][1]), 4)],
            "width_m": round(0.5 * (float(da.get("width_m", 0.85)) + float(db.get("width_m", 0.85))), 4),
            "height_m": round(0.5 * (float(da.get("height_m", 2.05)) + float(db.get("height_m", 2.05))), 4),
            "sill_m": round(0.5 * (float(da.get("sill_m", 0.0)) + float(db.get("sill_m", 0.0))), 4),
            "floor_elevation_m": round(0.5 * (float(da.get("floor_elevation_m", 0.0)) + float(db.get("floor_elevation_m", 0.0))), 4),
            "status": status,
            "traversable": traversable,
            "confidence": round(sc, 4),
            "center_disagreement_m": metrics["center_dist_m"],
            "width_disagreement_m": metrics["width_diff_m"],
        }
        (ambiguous if is_amb else confirmed).append(portal)

    return {
        "confirmed": confirmed,
        "ambiguous": ambiguous,
        "rejected": rejected,
        "unmatched_a": [doors_a[i]["door_id"] for i in range(len(doors_a)) if i not in matched_a],
        "unmatched_b": [doors_b[i]["door_id"] for i in range(len(doors_b)) if i not in matched_b],
    }

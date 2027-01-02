"""Occlusion-aware furniture completion & wall-contact estimation (Engine V2.5, Phases 5–6).

Separates three representations explicitly:
1. `observed_bounds_xz`: directly observed surface bounds from visible point clouds.
2. `completed_bounds_xz`: robust multi-view lower-bound union envelope across confident
   non-outlier frames (partial/clipped views strictly provide lower bounds on extent
   of solid rigid furniture!), clamped to the room floor polygon and respecting negative
   free-space evidence.
3. `wall_contact_evidence`: classifies `corner_two_wall_contact`, `single_wall_contact`,
   or `freestanding` using wall distance + absence of intervening camera positions/rays.

Zero hardcoded furniture sizes or forced corner snapping.
"""
from __future__ import annotations

import math
from copy import deepcopy
from typing import Any

import numpy as np
from shapely.geometry import Point, Polygon

COMPLETION_ELIGIBLE_CATEGORIES = {"bed", "sofa", "table", "desk", "cabinet", "wardrobe", "refrigerator"}


def compute_robust_multiview_envelope(
    per_frame_bounds: list[dict[str, Any]],
    floor_poly_xz: list[list[float]],
    *,
    camera_positions_xz: list[tuple[float, float]] | None = None,
    max_expansion_per_side_m: float = 0.55,
    current_bounds_xz: tuple[float, float, float, float] | None = None,
    clamp_to_concave_polygon: bool = False,
    wall_inset_m: float = 0.07,
) -> dict[str, Any]:
    """Compute robust union envelope from per-frame `p05..p95` XZ bounds clamped to floor."""
    if not per_frame_bounds:
        return {"status": "unavailable", "reason": "no_frame_bounds"}

    # Filter out extreme single-frame outliers: keep frames with >= 500 points and valid span
    valid = [b for b in per_frame_bounds if int(b.get("n_points", 0)) >= 500]
    if not valid:
        valid = per_frame_bounds

    x_mins = [float(b["x_min"]) for b in valid]
    x_maxs = [float(b["x_max"]) for b in valid]
    z_mins = [float(b["z_min"]) for b in valid]
    z_maxs = [float(b["z_max"]) for b in valid]

    # Use 15th/85th percentile across multi-view extrema (robust against 1 noisy frame while
    # recovering extent truncated in any single partial view!).
    if len(valid) >= 3:
        ux0 = float(np.percentile(x_mins, 15))
        ux1 = float(np.percentile(x_maxs, 85))
        uz0 = float(np.percentile(z_mins, 15))
        uz1 = float(np.percentile(z_maxs, 85))
    else:
        ux0, ux1 = min(x_mins), max(x_maxs)
        uz0, uz1 = min(z_mins), max(z_maxs)

    poly = Polygon(floor_poly_xz) if len(floor_poly_xz) >= 3 else None
    if poly is not None and poly.is_valid:
        fx0, fz0, fx1, fz1 = poly.bounds
        ux0 = max(ux0, fx0 + 0.01)
        ux1 = min(ux1, fx1 - 0.01)
        uz0 = max(uz0, fz0 + 0.01)
        uz1 = min(uz1, fz1 - 0.01)

    if current_bounds_xz is not None:
        cx0, cz0, cx1, cz1 = current_bounds_xz
        ux0 = max(ux0, cx0 - max_expansion_per_side_m)
        ux1 = min(ux1, cx1 + max_expansion_per_side_m)
        uz0 = max(uz0, cz0 - max_expansion_per_side_m)
        uz1 = min(uz1, cz1 + max_expansion_per_side_m)
        # Never shrink below current observed bounds
        ux0 = min(ux0, cx0)
        ux1 = max(ux1, cx1)
        uz0 = min(uz0, cz0)
        uz1 = max(uz1, cz1)

    # Free-space veto: never expand across an interior camera position!
    if camera_positions_xz and current_bounds_xz is not None:
        cx0, cz0, cx1, cz1 = current_bounds_xz
        for cam_x, cam_z in camera_positions_xz:
            if uz0 <= cam_z <= uz1:
                if ux0 < cam_x < cx0:
                    ux0 = max(ux0, cam_x + 0.12)
                if cx1 < cam_x < ux1:
                    ux1 = min(ux1, cam_x - 0.12)
            if ux0 <= cam_x <= ux1:
                if uz0 < cam_z < cz0:
                    uz0 = max(uz0, cam_z + 0.12)
                if cz1 < cam_z < uz1:
                    uz1 = min(uz1, cam_z - 0.12)

    # Engine V2.8.1: Concave polygon wall-face clamp so expansion NEVER pokes through
    # an L-shaped notch or alcove wall (e.g. Wall_05 / Wall_06 inside poly.bounds)!
    concave_clamped = False
    if clamp_to_concave_polygon and poly is not None and poly.is_valid and current_bounds_xz is not None:
        from shapely.geometry import box as _sbox
        safe_poly = poly.buffer(-wall_inset_m, join_style=2)
        if safe_poly.is_empty or not safe_poly.is_valid:
            safe_poly = poly
        cx0, cz0, cx1, cz1 = current_bounds_xz
        if not safe_poly.contains(_sbox(ux0, uz0, ux1, uz1)):
            def _max_safe(side: str, start: float, target: float) -> float:
                if abs(target - start) < 1e-4:
                    return start
                lo, hi = 0.0, 1.0
                for _ in range(14):
                    mid = 0.5 * (lo + hi)
                    val = start + mid * (target - start)
                    b = [cx0, cz0, cx1, cz1]
                    idx = {"x0": 0, "z0": 1, "x1": 2, "z1": 3}[side]
                    b[idx] = val
                    if safe_poly.contains(_sbox(*b)):
                        lo = mid
                    else:
                        hi = mid
                return start + lo * (target - start)

            # Test each expanding side independently against safe_poly
            n_ux0 = _max_safe("x0", cx0, ux0) if ux0 < cx0 else cx0
            n_ux1 = _max_safe("x1", cx1, ux1) if ux1 > cx1 else cx1
            n_uz0 = _max_safe("z0", cz0, uz0) if uz0 < cz0 else cz0
            n_uz1 = _max_safe("z1", cz1, uz1) if uz1 > cz1 else cz1
            if (n_ux0, n_uz0, n_ux1, n_uz1) != (ux0, uz0, ux1, uz1):
                concave_clamped = True
                ux0, uz0, ux1, uz1 = n_ux0, n_uz0, n_ux1, n_uz1
            if not safe_poly.contains(_sbox(ux0, uz0, ux1, uz1)):
                # Combination of corners pokes out -> keep safe current bounds
                ux0, uz0, ux1, uz1 = cx0, cz0, cx1, cz1

    if ux1 - ux0 < 0.2 or uz1 - uz0 < 0.2:
        return {"status": "rejected_degenerate"}

    return {
        "status": "completed",
        "bounds_xz": [round(ux0, 4), round(uz0, 4), round(ux1, 4), round(uz1, 4)],
        "width_m": round(ux1 - ux0, 3),
        "depth_m": round(uz1 - uz0, 3),
        "center_xz": [round(0.5 * (ux0 + ux1), 3), round(0.5 * (uz0 + uz1), 3)],
        "frame_count_used": len(valid),
        "clipped_frame_count": sum(1 for b in valid if b.get("border_clipped")),
        "concave_wall_clamped": concave_clamped,
    }


def evaluate_wall_contact(
    prop: dict[str, Any],
    walls: list[dict[str, Any]],
    *,
    contact_threshold_m: float = 0.14,
    camera_positions_xz: list[tuple[float, float]] | None = None,
) -> dict[str, Any]:
    """Classify evidence-supported wall contact without forcing arbitrary snapping."""
    from src.validation.playability import footprint

    fp = footprint(prop)
    contacts: list[dict[str, Any]] = []
    for w in walls:
        ax, az = float(w["start_xz"][0]), float(w["start_xz"][1])
        bx, bz = float(w["end_xz"][0]), float(w["end_xz"][1])
        wl = math.hypot(bx - ax, bz - az)
        if wl < 1e-4:
            continue
        from shapely.geometry import LineString
        wline = LineString([(ax, az), (bx, bz)])
        dist = float(fp.distance(wline))
        if dist <= contact_threshold_m:
            # Verify no camera stood directly between prop and wall
            blocked_by_cam = False
            if camera_positions_xz:
                for cam_x, cam_z in camera_positions_xz:
                    cp = Point(cam_x, cam_z)
                    if cp.distance(wline) < dist and cp.distance(fp) < dist:
                        blocked_by_cam = True
                        break
            if not blocked_by_cam:
                contacts.append({"wall_id": w["id"], "gap_m": round(dist, 3)})

    if len(contacts) >= 2:
        state = "corner_two_wall_contact"
    elif len(contacts) == 1:
        state = "single_wall_contact"
    else:
        state = "freestanding_or_unconfirmed"

    return {
        "state": state,
        "contact_walls": contacts,
        "contact_count": len(contacts),
    }


def apply_occlusion_aware_completion(
    props: list[dict[str, Any]],
    floor_poly_xz: list[list[float]],
    walls: list[dict[str, Any]],
    per_frame_bounds_by_prop: dict[str, list[dict[str, Any]]],
    *,
    camera_positions_xz: list[tuple[float, float]] | None = None,
    clamp_to_concave_polygon: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Apply conservative multi-view envelope completion & wall-contact diagnostics."""
    out: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []
    for p in props:
        item = deepcopy(p)
        pid = item["id"]
        cat = str(item.get("category", "")).lower()
        p_frames = per_frame_bounds_by_prop.get(pid) or []
        if cat in COMPLETION_ELIGIBLE_CATEGORIES and len(p_frames) >= 2:
            # Compute current bounds assuming near-axis orientation
            yaw = abs(float(item.get("yaw_deg", 0.0))) % 180.0
            sw, sh, sd = [float(v) for v in item["size_whd"]]
            hx = 0.5 * (sd if 60.0 <= yaw <= 120.0 else sw)
            hz = 0.5 * (sw if 60.0 <= yaw <= 120.0 else sd)
            cx, cy, cz = [float(v) for v in item["center_xyz"]]
            cur_bounds = (cx - hx, cz - hz, cx + hx, cz + hz)

            comp = compute_robust_multiview_envelope(
                p_frames, floor_poly_xz, camera_positions_xz=camera_positions_xz,
                current_bounds_xz=cur_bounds, clamp_to_concave_polygon=clamp_to_concave_polygon,
            )
            if comp.get("status") == "completed":
                # Solid-neighbor clamping: trim only the colliding expansion axis flush against
                # any adjacent solid floor-standing prop instead of discarding valid non-colliding sides!
                from shapely.geometry import box as shapely_box
                from src.validation.playability import footprint as _fp
                ux0, uz0, ux1, uz1 = [float(v) for v in comp["bounds_xz"]]
                cx0, cz0, cx1, cz1 = [float(v) for v in cur_bounds]
                old_box = shapely_box(*cur_bounds)
                blocks_neighbor = False
                for q in props:
                    if q["id"] == pid:
                        continue
                    q_elev = float(q.get("elevation_m", 0.0))
                    q_h = float(q["size_whd"][1])
                    p_elev = float(item.get("elevation_m", 0.0))
                    v_ov = min(p_elev + sh, q_elev + q_h) - max(p_elev, q_elev)
                    if v_ov <= 0.05:
                        continue
                    qp = _fp(q)
                    if float(shapely_box(ux0, uz0, ux1, uz1).intersection(qp).area) <= float(old_box.intersection(qp).area) + 0.02:
                        continue
                    qx0, qz0, qx1, qz1 = qp.bounds
                    # Clamp only the offending expanded side back toward current bounds
                    cand_ux0, cand_uz0, cand_ux1, cand_uz1 = ux0, uz0, ux1, uz1
                    if ux0 < cx0 and qx1 > ux0 and qx1 <= cx0 + 0.05:
                        cand_ux0 = max(ux0, qx1 + 0.01)
                    if ux1 > cx1 and qx0 < ux1 and qx0 >= cx1 - 0.05:
                        cand_ux1 = min(ux1, qx0 - 0.01)
                    if uz0 < cz0 and qz1 > uz0 and qz1 <= cz0 + 0.05:
                        cand_uz0 = max(uz0, qz1 + 0.01)
                    if uz1 > cz1 and qz0 < uz1 and qz0 >= cz1 - 0.05:
                        cand_uz1 = min(uz1, qz0 - 0.01)
                    if float(shapely_box(cand_ux0, cand_uz0, cand_ux1, cand_uz1).intersection(qp).area) <= float(old_box.intersection(qp).area) + 0.02:
                        ux0, uz0, ux1, uz1 = cand_ux0, cand_uz0, cand_ux1, cand_uz1
                    else:
                        blocks_neighbor = True
                        break
                comp["bounds_xz"] = [round(ux0, 4), round(uz0, 4), round(ux1, 4), round(uz1, 4)]
                comp["width_m"] = round(ux1 - ux0, 3)
                comp["depth_m"] = round(uz1 - uz0, 3)
                comp["center_xz"] = [round(0.5 * (ux0 + ux1), 3), round(0.5 * (uz0 + uz1), 3)]
                old_area = (2 * hx) * (2 * hz)
                new_area = float(comp["width_m"]) * float(comp["depth_m"])
                # Apply only meaningful monotonic completion (never bloat degenerate boxes or hit neighbors)
                if not blocks_neighbor and new_area > old_area * 1.03 and new_area <= old_area * 2.2:
                    item["observed_bounds_whd"] = [round(sw, 3), round(sh, 3), round(sd, 3)]
                    item["observed_center_xyz"] = [round(cx, 3), round(cy, 3), round(cz, 3)]
                    if 60.0 <= yaw <= 120.0:
                        item["size_whd"] = [round(float(comp["depth_m"]), 3), round(sh, 3), round(float(comp["width_m"]), 3)]
                    else:
                        item["size_whd"] = [round(float(comp["width_m"]), 3), round(sh, 3), round(float(comp["depth_m"]), 3)]
                    item["center_xyz"] = [round(float(comp["center_xz"][0]), 3), round(cy, 3), round(float(comp["center_xz"][1]), 3)]
                    item["completion_audit"] = comp
                    audit.append({
                        "prop_id": pid,
                        "category": cat,
                        "status": "completed_from_multiview_envelope",
                        "before_whd": item["observed_bounds_whd"],
                        "after_whd": item["size_whd"],
                        "frame_count_used": comp["frame_count_used"],
                        "clipped_frames": comp["clipped_frame_count"],
                    })
                elif blocks_neighbor:
                    audit.append({
                        "prop_id": pid,
                        "category": cat,
                        "status": "rejected_neighbor_collision",
                        "candidate_whd": [comp["width_m"], round(sh, 3), comp["depth_m"]],
                    })

        wc = evaluate_wall_contact(item, walls, camera_positions_xz=camera_positions_xz)
        item["wall_contact_evidence"] = wc
        out.append(item)
    return out, audit

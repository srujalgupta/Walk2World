"""Generalized multi-hypothesis doorway portal anchoring (Engine V2.1).

Separates doorway opening recovery from floor-polygon expansion so a genuine
door observed beyond a retracted boundary wall (for example, viewed from
inside a room down a short entrance recess or across sparse floor coverage)
can be anchored cleanly WITHOUT pulling the room's outer floor polygon out into
a hallway or fabricating uncorroborated floor area.

Evaluates four explicit hypotheses per out-of-threshold doorway cluster:
- ``A_retracted_room_wall``: strong multi-view, planar, full-height, normal-aligned
  doorway viewed cleanly from inside the room with corroborating parallel wall
  evidence -> anchor portal onto the parallel room wall (keeping floor intact).
- ``B_recessed_alcove``: corroborated side-wall / floor alcove evidence behind
  the retracted boundary -> preserve for manual review or explicit alcove mode.
- ``C_connecting_hallway``: far-away opening beyond typical portal recess depth
  or across an empty gap without side-wall enclosure -> preserve as connecting
  portal candidate for multi-room graph / review (never expand room polygon).
- ``D_unreliable_candidate``: single-view, thick/non-planar, low-height, tilted,
  or occluded/misaligned detection -> reject or hold for manual review.

Zero room IDs, frame numbers, or room-specific constants are hardcoded.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np


def _door_plane_stats(pts: np.ndarray) -> dict[str, Any]:
    """Compute thickness, tangent span, normal vector in XZ, and vertical span."""
    if len(pts) < 40:
        return {
            "valid": False,
            "thickness_m": float("inf"),
            "span_xz_m": 0.0,
            "normal_xz": (0.0, 0.0),
            "height_m": 0.0,
            "y_lo": 0.0,
            "y_hi": 0.0,
            "med_xyz": [0.0, 0.0, 0.0],
        }
    p10 = np.percentile(pts, 10, axis=0)
    p90 = np.percentile(pts, 90, axis=0)
    med = np.median(pts, axis=0)
    centered_xz = pts[:, [0, 2]] - med[[0, 2]]
    _, _, vt = np.linalg.svd(centered_xz, full_matrices=False)
    tangent = vt[0]
    normal = vt[1]
    t_proj = centered_xz @ tangent
    n_proj = centered_xz @ normal
    span_t = float(np.percentile(t_proj, 92) - np.percentile(t_proj, 8))
    thickness = float(np.percentile(n_proj, 90) - np.percentile(n_proj, 10))
    n_norm = math.hypot(float(normal[0]), float(normal[1]))
    nx, nz = (float(normal[0]) / n_norm, float(normal[1]) / n_norm) if n_norm > 1e-6 else (0.0, 0.0)
    return {
        "valid": True,
        "thickness_m": round(thickness, 4),
        "span_xz_m": round(span_t, 4),
        "normal_xz": (nx, nz),
        "height_m": round(float(p90[1] - p10[1]), 4),
        "y_lo": round(float(p10[1]), 4),
        "y_hi": round(float(p90[1]), 4),
        "med_xyz": [float(med[0]), float(med[1]), float(med[2])],
    }


def _wall_frame_and_distance(wall: dict[str, Any], med_xz: tuple[float, float]) -> dict[str, float]:
    wx0, wz0 = float(wall["start_xz"][0]), float(wall["start_xz"][1])
    wx1, wz1 = float(wall["end_xz"][0]), float(wall["end_xz"][1])
    dx, dz = wx1 - wx0, wz1 - wz0
    wlen = math.hypot(dx, dz)
    if wlen < 1e-5:
        return {"wlen": 0.0, "perp_dist": float("inf"), "signed_out": 0.0, "s_along": -1.0, "ux": 0.0, "uz": 0.0, "nx": 0.0, "nz": 0.0}
    ux, uz = dx / wlen, dz / wlen
    # Clockwise polygon exterior -> outward normal is (-uz, ux)
    nx, nz = -uz, ux
    rel_x, rel_z = med_xz[0] - wx0, med_xz[1] - wz0
    s_along = rel_x * ux + rel_z * uz
    signed_out = rel_x * nx + rel_z * nz
    return {
        "wlen": wlen,
        "perp_dist": abs(signed_out),
        "signed_out": signed_out,
        "s_along": s_along,
        "ux": ux,
        "uz": uz,
        "nx": nx,
        "nz": nz,
    }


def _ray_hits_wall_cleanly(
    cam_xz: np.ndarray,
    door_xz: tuple[float, float],
    wall: dict[str, Any],
) -> tuple[bool, float]:
    """Return `(crosses_segment_cleanly, intersection_s_along)` for ray cam -> door against wall."""
    wx0, wz0 = float(wall["start_xz"][0]), float(wall["start_xz"][1])
    wx1, wz1 = float(wall["end_xz"][0]), float(wall["end_xz"][1])
    rx, rz = door_xz[0] - float(cam_xz[0]), door_xz[1] - float(cam_xz[1])
    sx, sz = wx1 - wx0, wz1 - wz0
    denom = rx * sz - rz * sx
    if abs(denom) < 1e-6:
        return False, -1.0
    qx, qz = wx0 - float(cam_xz[0]), wz0 - float(cam_xz[1])
    t = (qx * sz - qz * sx) / denom
    u = (qx * rz - qz * rx) / denom
    if 0.05 <= t <= 1.05 and -0.05 <= u <= 1.05:
        wlen = math.hypot(sx, sz)
        return True, u * wlen
    return False, -1.0


def _supporting_wall_corroboration(
    lifted_detections: list[Any],
    door_med_xz: tuple[float, float],
    door_normal_xz: tuple[float, float],
    *,
    inlier_frames: set[int] | None = None,
    slab_tol_m: float = 0.22,
    lateral_span_m: float = 1.60,
) -> dict[str, Any]:
    """Check whether wall detections lie coplanar with & flanking the candidate doorway."""
    nx, nz = door_normal_xz
    tx, tz = -nz, nx
    frames_hit: set[int] = set()
    point_count = 0
    lateral_min = float("inf")
    lateral_max = float("-inf")
    for det in lifted_detections:
        if getattr(det, "label", None) != "wall":
            continue
        fi = int(getattr(det, "frame_idx", -1))
        if inlier_frames is not None and fi not in inlier_frames:
            continue
        pts = np.asarray(det.points_aligned, dtype=np.float64)
        if len(pts) < 40:
            continue
        dx = pts[:, 0] - door_med_xz[0]
        dz = pts[:, 2] - door_med_xz[1]
        perp = np.abs(dx * nx + dz * nz)
        lat = dx * tx + dz * tz
        sel = (perp <= slab_tol_m) & (np.abs(lat) <= lateral_span_m) & (pts[:, 1] >= 0.15)
        cnt = int(sel.sum())
        if cnt >= 60:
            frames_hit.add(fi)
            point_count += cnt
            sel_lat = lat[sel]
            lateral_min = min(lateral_min, float(np.percentile(sel_lat, 5)))
            lateral_max = max(lateral_max, float(np.percentile(sel_lat, 95)))
    span_m = max(0.0, lateral_max - lateral_min) if point_count > 0 else 0.0
    return {
        "wall_frames": len(frames_hit),
        "wall_point_count": point_count,
        "wall_lateral_span_m": round(span_m, 3),
        "flanked_both_sides": bool(point_count > 0 and lateral_min <= -0.25 and lateral_max >= 0.25),
    }


def _floor_support_between(
    lifted_detections: list[Any],
    wall: dict[str, Any],
    door_med_xz: tuple[float, float],
    perp_dist_m: float,
) -> dict[str, Any]:
    """Measure genuine low-height floor points (y < 0.20 m) between wall and doorway."""
    wf = _wall_frame_and_distance(wall, door_med_xz)
    if wf["wlen"] <= 1e-4 or perp_dist_m <= 0.10:
        return {"low_floor_points": 0, "low_floor_frames": 0}
    nx, nz = wf["nx"], wf["nz"]
    ux, uz = wf["ux"], wf["uz"]
    sign = 1.0 if wf["signed_out"] >= 0 else -1.0
    wx0, wz0 = float(wall["start_xz"][0]), float(wall["start_xz"][1])
    frames: set[int] = set()
    pts_n = 0
    for det in lifted_detections:
        if getattr(det, "label", None) != "floor":
            continue
        pts = np.asarray(det.points_aligned, dtype=np.float64)
        if len(pts) < 20:
            continue
        rx = pts[:, 0] - wx0
        rz = pts[:, 2] - wz0
        out_d = sign * (rx * nx + rz * nz)
        s = rx * ux + rz * uz
        sel = (pts[:, 1] >= -0.15) & (pts[:, 1] <= 0.22) & (out_d >= 0.05) & (out_d <= perp_dist_m + 0.10) & (s >= wf["s_along"] - 0.9) & (s <= wf["s_along"] + 0.9)
        cnt = int(sel.sum())
        if cnt >= 25:
            pts_n += cnt
            frames.add(int(getattr(det, "frame_idx", -1)))
    return {"low_floor_points": pts_n, "low_floor_frames": len(frames)}


def evaluate_doorway_portal_hypotheses(
    cluster: dict[str, Any],
    best_wall: dict[str, Any] | None,
    wall_defs: list[dict[str, Any]],
    lifted_detections: list[Any],
    cam_centers_m: np.ndarray,
    *,
    inlier_cam_mask: np.ndarray | None = None,
    base_snap_m: float = 0.65,
    max_portal_anchor_m: float = 1.25,
    min_normal_align: float = 0.82,
    min_anchor_frames: int = 2,
    max_plane_thickness_m: float = 0.18,
    min_door_top_m: float = 1.72,
    min_door_height_m: float = 1.05,
    max_centroid_spread_m: float = 0.28,
) -> dict[str, Any]:
    """Evaluate hypotheses A/B/C/D for an opening cluster beyond `base_snap_m`.

    Returns a structured diagnostic dict containing:
    - ``selected_hypothesis``: one of ``A_retracted_room_wall``,
      ``B_recessed_alcove``, ``C_connecting_hallway``, ``D_unreliable_candidate``
    - ``anchor_to_wall``: True only when hypothesis A passes all geometric gates
    - ``target_wall_id``: wall ID to attach to (or None)
    - ``scores``: per-hypothesis evidence scores in [0, 1]
    - ``evidence``: quantitative geometric metrics explaining the decision
    """
    pts = np.vstack(cluster["pts"])
    pstats = _door_plane_stats(pts)
    frames = sorted(int(f) for f in cluster.get("frames", ()))
    med_xz = (pstats["med_xyz"][0], pstats["med_xyz"][2])

    # Inter-frame centroid consistency (multi-view stability)
    member_meds = [
        np.median(np.asarray(m.points_aligned, dtype=np.float64)[:, [0, 2]], axis=0)
        for m in cluster.get("members", ())
        if len(getattr(m, "points_aligned", ())) >= 20
    ]
    if len(member_meds) >= 2:
        dists = [float(np.linalg.norm(a - b)) for i, a in enumerate(member_meds) for b in member_meds[i + 1 :]]
        centroid_spread = float(max(dists))
    else:
        centroid_spread = float("inf")

    if best_wall is None:
        return {
            "selected_hypothesis": "D_unreliable_candidate",
            "anchor_to_wall": False,
            "target_wall_id": None,
            "scores": {"A_retracted_room_wall": 0.0, "B_recessed_alcove": 0.0, "C_connecting_hallway": 0.0, "D_unreliable_candidate": 1.0},
            "evidence": {"reason": "no_parallel_wall_segment", "plane": pstats, "frames": frames},
        }

    wf = _wall_frame_and_distance(best_wall, med_xz)
    perp_dist = wf["perp_dist"]
    n_align = abs(pstats["normal_xz"][0] * wf["nx"] + pstats["normal_xz"][1] * wf["nz"])

    # Camera viewing-ray clearance from observing inlier cameras
    valid_cams = 0
    clean_rays = 0
    ray_s_hits: list[float] = []
    cam_inside_room = 0
    for fi in frames:
        if fi < 0 or fi >= len(cam_centers_m):
            continue
        if inlier_cam_mask is not None and (fi >= len(inlier_cam_mask) or not bool(inlier_cam_mask[fi])):
            continue
        valid_cams += 1
        cam_xz = cam_centers_m[fi, [0, 2]]
        # Check camera sits on the opposite (room interior) side of the wall from the door
        c_signed = (float(cam_xz[0]) - float(best_wall["start_xz"][0])) * wf["nx"] + (float(cam_xz[1]) - float(best_wall["start_xz"][1])) * wf["nz"]
        if c_signed * wf["signed_out"] <= 0.0:
            cam_inside_room += 1
        ok_ray, s_hit = _ray_hits_wall_cleanly(cam_xz, med_xz, best_wall)
        if ok_ray:
            clean_rays += 1
            ray_s_hits.append(s_hit)

    inlier_set = (
        {i for i in range(len(cam_centers_m)) if bool(inlier_cam_mask[i])}
        if inlier_cam_mask is not None
        else None
    )
    wall_corrob = _supporting_wall_corroboration(
        lifted_detections, med_xz, pstats["normal_xz"], inlier_frames=inlier_set,
    )
    floor_corrob = _floor_support_between(lifted_detections, best_wall, med_xz, perp_dist)

    # Check if door sits directly within a reasonable distance and aligns with the wall
    multi_view_ok = len(frames) >= min_anchor_frames and centroid_spread <= max_centroid_spread_m
    planar_ok = pstats["valid"] and pstats["thickness_m"] <= max_plane_thickness_m
    height_ok = pstats["y_hi"] >= min_door_top_m and pstats["height_m"] >= min_door_height_m
    align_ok = n_align >= min_normal_align
    ray_ok = clean_rays >= min(min_anchor_frames, max(1, valid_cams)) and cam_inside_room >= 1
    in_segment_ok = -0.10 <= wf["s_along"] <= wf["wlen"] + 0.10
    within_portal_dist = base_snap_m < perp_dist <= max_portal_anchor_m
    wall_backed = wall_corrob["wall_frames"] >= 2 and wall_corrob["wall_point_count"] >= 400
    has_real_floor = floor_corrob["low_floor_frames"] >= 2 and floor_corrob["low_floor_points"] >= 150

    # Score each hypothesis transparently (no black-box magic!)
    score_a = 0.0
    if within_portal_dist and in_segment_ok and planar_ok and height_ok and align_ok and multi_view_ok and ray_ok:
        score_a = (
            0.25
            + 0.20 * min(1.0, n_align)
            + 0.15 * (1.0 - min(1.0, pstats["thickness_m"] / max_plane_thickness_m))
            + 0.15 * (1.0 - min(1.0, (perp_dist - base_snap_m) / max(0.05, max_portal_anchor_m - base_snap_m)))
            + 0.15 * (1.0 if wall_backed else 0.35)
            + 0.10 * (1.0 if not has_real_floor else 0.4)
        )
    elif within_portal_dist and in_segment_ok and multi_view_ok and align_ok:
        score_a = 0.25 * (1.0 if planar_ok else 0.0) + 0.15 * (1.0 if height_ok else 0.0)

    score_b = 0.0
    if within_portal_dist and multi_view_ok and planar_ok and height_ok and align_ok and has_real_floor:
        score_b = 0.55 + 0.25 * min(1.0, floor_corrob["low_floor_points"] / 800.0) + 0.20 * (1.0 if wall_backed else 0.0)

    score_c = 0.0
    if perp_dist > max_portal_anchor_m and multi_view_ok and planar_ok and height_ok:
        score_c = 0.65 + 0.20 * (1.0 if wall_backed else 0.0) + 0.15 * (1.0 if has_real_floor else 0.0)
    elif perp_dist > max_portal_anchor_m and valid_cams >= 1 and wall_backed:
        score_c = 0.42

    reliability_fails = sum([not multi_view_ok, not planar_ok, not height_ok, not align_ok, not ray_ok])
    score_d = min(1.0, 0.22 * reliability_fails + (0.25 if not in_segment_ok else 0.0))

    scores = {
        "A_retracted_room_wall": round(float(score_a), 4),
        "B_recessed_alcove": round(float(score_b), 4),
        "C_connecting_hallway": round(float(score_c), 4),
        "D_unreliable_candidate": round(float(score_d), 4),
    }

    # Explicit decision policy: prefer B only when corroborated real low floor exists;
    # anchor onto A only when all geometric reliability gates strictly pass.
    if score_b >= 0.70:
        selected = "B_recessed_alcove"
        anchor = False
    elif score_a >= 0.70 and score_a >= score_d:
        selected = "A_retracted_room_wall"
        anchor = True
    elif score_c >= 0.55:
        selected = "C_connecting_hallway"
        anchor = False
    else:
        selected = "D_unreliable_candidate"
        anchor = False

    # Compute wall-projected center along wall when anchored (using ray intersection if available)
    anchor_s = float(np.median(ray_s_hits)) if (anchor and ray_s_hits) else float(wf["s_along"])
    return {
        "selected_hypothesis": selected,
        "anchor_to_wall": anchor,
        "target_wall_id": best_wall["id"] if anchor else None,
        "anchor_s_m": round(anchor_s, 4),
        "scores": scores,
        "evidence": {
            "wall_id": best_wall["id"],
            "perp_dist_m": round(perp_dist, 4),
            "s_along_m": round(wf["s_along"], 4),
            "wall_length_m": round(wf["wlen"], 4),
            "normal_alignment": round(n_align, 4),
            "frames": frames,
            "centroid_spread_m": round(centroid_spread, 4) if math.isfinite(centroid_spread) else None,
            "valid_inlier_cams": valid_cams,
            "clean_rays": clean_rays,
            "cam_inside_room_count": cam_inside_room,
            "plane": pstats,
            "wall_corroboration": wall_corrob,
            "floor_between": floor_corrob,
            "gates": {
                "multi_view_ok": multi_view_ok,
                "planar_ok": planar_ok,
                "height_ok": height_ok,
                "align_ok": align_ok,
                "ray_ok": ray_ok,
                "in_segment_ok": in_segment_ok,
                "within_portal_dist": within_portal_dist,
                "wall_backed": wall_backed,
                "has_real_floor": has_real_floor,
            },
        },
    }

"""Full-range continuous/adaptive door-swing collision analysis.

Sweeps every door through its entire motion range (default 1-degree / 1% steps)
using actual leaf dimensions, hinge pivot, thickness, and sliding mechanics.
Distinguishes genuine physical leaf collisions from conservative sweep-buffer
proximity warnings without moving real furniture.
"""
from __future__ import annotations

from typing import Any

from shapely.geometry import LineString, Polygon

from src.validation.playability import door_pose_at_fraction, footprint, leaf


def analyse_door_sweep_full_range(
    manifest: dict[str, Any],
    *,
    angle_step_deg: float = 1.0,
    sweep_buffer_m: float = 0.065,
    player_height_m: float = 1.75,
    headroom_m: float = 0.05,
) -> dict[str, dict[str, Any]]:
    """Analyse every door across its full opening range [0, max_angle_deg] or [0%, 100%].

    Returns a mapping `{door_id: metrics}` containing:
    - `first_collision_fraction` / `first_collision_deg` (physical leaf contact)
    - `max_achievable_fraction` / `max_achievable_angle_deg`
    - `min_clearance_m` (smallest positive distance from leaf to any prop; 0 on hit)
    - `max_penetration_depth_m` (approximate overlap penetration via buffered erosion)
    - `physical_blocking_entities`: props physically hit by the door leaf itself
    - `buffer_only_entities`: props touching only the conservative sweep buffer
    - `classification`: `clear | buffer_warning_only | physically_obstructed`
    """
    floor = Polygon(manifest["floor"]["polygon_xz"])
    props = {}
    for p in manifest.get("props", []):
        bottom = float(p.get("elevation_m", 0.0))
        h = float(p["size_whd"][1])
        if bottom >= player_height_m + headroom_m or bottom + h <= 0.0:
            continue
        if p.get("category") == "rug" and h <= 0.05:
            continue
        props[p["id"]] = (p, footprint(p))

    results: dict[str, dict[str, Any]] = {}
    for w in manifest.get("walls", []):
        wline = LineString([w["start_xz"], w["end_xz"]])
        for op in w.get("openings", []):
            if op.get("type") != "door":
                continue
            oid = op["id"]
            mech = op.get("mechanism", "hinged")
            target_deg = float(op.get("opening_angle_deg", 90.0))
            steps = max(10, int(round(target_deg / max(angle_step_deg, 0.25)))) if mech != "sliding" else 100
            door_bot = float(op.get("sill_m", 0.0))
            door_top = door_bot + float(op.get("height_m", 2.0))

            # Filter props overlapping vertically with the door leaf
            relevant = {
                pid: shape for pid, (p, shape) in props.items()
                if float(p.get("elevation_m", 0.0)) < door_top
                and float(p.get("elevation_m", 0.0)) + float(p["size_whd"][1]) > door_bot
            }

            first_hit_frac = None
            physical_hits: set[str] = set()
            min_clearance = float("inf")
            max_pen = 0.0
            last_clear_frac = 0.0

            for k in range(steps + 1):
                frac = k / float(steps)
                pose = door_pose_at_fraction(wline, op, floor, frac)
                hit_this_step = False
                for pid, pshape in relevant.items():
                    if pose.intersects(pshape):
                        hit_this_step = True
                        physical_hits.add(pid)
                        inter = pose.intersection(pshape)
                        # Approximate penetration depth via maximum distance from boundary to interior
                        if not inter.is_empty and inter.area > 0:
                            pen = float(inter.area / max(inter.length / 2.0, 1e-4))
                            max_pen = max(max_pen, pen)
                        min_clearance = 0.0
                    else:
                        d = float(pose.distance(pshape))
                        if d < min_clearance:
                            min_clearance = d
                if hit_this_step and first_hit_frac is None:
                    first_hit_frac = frac
                if not hit_this_step and first_hit_frac is None:
                    last_clear_frac = frac

            # Compare against conservative sweep buffer
            _, _, _, sweep_poly = leaf(wline, op, floor)
            buffer_hits = {pid for pid, pshape in relevant.items() if sweep_poly.intersects(pshape)}
            buffer_only = sorted(buffer_hits - physical_hits)

            if physical_hits:
                classification = "physically_obstructed"
            elif buffer_only:
                classification = "buffer_warning_only"
            else:
                classification = "clear"

            results[oid] = {
                "wall_id": w["id"],
                "mechanism": mech,
                "target_angle_deg": target_deg if mech != "sliding" else None,
                "samples_evaluated": steps + 1,
                "first_collision_fraction": round(first_hit_frac, 4) if first_hit_frac is not None else None,
                "first_collision_deg": round(first_hit_frac * target_deg, 2) if (first_hit_frac is not None and mech != "sliding") else None,
                "max_achievable_fraction": round(1.0 if first_hit_frac is None else last_clear_frac, 4),
                "max_achievable_angle_deg": round((1.0 if first_hit_frac is None else last_clear_frac) * target_deg, 2) if mech != "sliding" else None,
                "min_clearance_m": round(min_clearance, 4) if min_clearance < float("inf") else None,
                "max_penetration_depth_m": round(max_pen, 4),
                "physical_blocking_entities": sorted(physical_hits),
                "buffer_only_entities": buffer_only,
                "classification": classification,
                "sweep_buffer_m": sweep_buffer_m,
            }
    return results

"""Non-destructive hierarchical furniture assembly & thin-surface physical geometry (Engine V2.6.3).

Preserves every individual prop ID, observation provenance, and raw extent so
observation-level reprojection IoU never regresses from destructive merging.
Separates observed depth extent from physical collider thickness for thin
mounted surfaces (mirrors, TV panels, paintings, curtains) so manifest,
rendered mesh, Studio selection box, and collision audits all agree.
"""
from __future__ import annotations

import math
from typing import Any

from src.validation.playability import footprint

STORAGE_CATEGORIES = {"cabinet", "wardrobe", "bookshelf"}
THIN_SURFACE_SPECS: dict[str, tuple[float, float]] = {
    # (min_thickness_m, max_thickness_m)
    "mirror": (0.022, 0.045),
    "tv": (0.035, 0.085),
    "monitor": (0.030, 0.075),
    "painting": (0.018, 0.040),
    "poster": (0.010, 0.025),
}


def _obs_frames(prop: dict[str, Any]) -> set[int]:
    ev = prop.get("reconstruction_evidence")
    if not isinstance(ev, dict):
        return set()
    sf = ev.get("supporting_frames")
    if isinstance(sf, list):
        return {int(f) for f in sf if isinstance(f, (int, float))}
    return {
        int(o["frame_index"])
        for o in (ev.get("observations") or [])
        if isinstance(o, dict) and o.get("frame_index") is not None
    }


def _wall_back_alignment(prop: dict[str, Any], walls_cfg: list[dict[str, Any]]) -> tuple[str | None, float]:
    """Return nearest aligned `(wall_id, perp_dist_m)` for a prop's center."""
    cx, _, cz = [float(v) for v in prop["center_xyz"]]
    yaw = math.radians(float(prop.get("yaw_deg", 0.0)))
    in_x, in_z = math.sin(yaw), math.cos(yaw)
    best_id: str | None = None
    best_dist = float("inf")
    for w in walls_cfg:
        wx0, wz0 = [float(v) for v in w["start_xz"]]
        wx1, wz1 = [float(v) for v in w["end_xz"]]
        dx, dz = wx1 - wx0, wz1 - wz0
        wlen = math.hypot(dx, dz)
        if wlen < 0.25:
            continue
        ux, uz = dx / wlen, dz / wlen
        wnx, wnz = uz, -ux
        if wnx * in_x + wnz * in_z < 0.70:
            continue
        s = (cx - wx0) * ux + (cz - wz0) * uz
        if s < -0.25 or s > wlen + 0.25:
            continue
        dist = abs((cx - wx0) * wnx + (cz - wz0) * wnz)
        if dist < best_dist:
            best_dist = dist
            best_id = str(w.get("id"))
    return best_id, best_dist


def apply_thin_physical_geometry_v263(
    props: list[dict[str, Any]],
    walls_cfg: list[dict[str, Any]] | None = None,
    *,
    record_raw_stage: bool = False,
) -> list[dict[str, Any]]:
    """Separate observed detection depth from physical collider thickness for thin mounted surfaces.

    Never deletes or hides detections: saves original `size_whd` under
    `observed_extent_whd_m`, sets physical `size_whd[2]` to realistic thin-surface
    thickness, and anchors mirrors flush against the front face of their backing
    furniture (`attached_to`) when available. When `record_raw_stage=True` (V2.6.4),
    snapshots the complete atomic `raw_observation_geometry` (center + size + yaw +
    elevation) BEFORE any mutation so collision audits never mix geometry stages.
    """
    by_id = {p["id"]: p for p in props}
    audit: list[dict[str, Any]] = []

    for p in props:
        cat = str(p.get("category", "")).lower()
        if cat not in THIN_SURFACE_SPECS:
            continue
        # Only thin-profile vertically mounted items (keep tabletop laptops/deep CRT boxes untouched)
        w, h, d = [float(v) for v in p["size_whd"]]
        elev = float(p.get("elevation_m", 0.0))
        if cat in {"tv", "monitor"} and elev < 0.35 and not p.get("attached_to"):
            continue
        min_t, max_t = THIN_SURFACE_SPECS[cat]
        if d <= max_t * 1.05:
            p["physical_geometry_kind"] = "thin_surface"
            p["collider_size_whd"] = [round(w, 3), round(h, 3), round(d, 3)]
            continue

        orig_whd = [round(w, 3), round(h, 3), round(d, 3)]
        if record_raw_stage and "raw_observation_geometry" not in p:
            p["raw_observation_geometry"] = {
                "stage": "pre_thin_surface_adjustment",
                "center_xyz": [round(float(v), 3) for v in p["center_xyz"]],
                "size_whd": list(orig_whd),
                "yaw_deg": round(float(p.get("yaw_deg", 0.0)), 1),
                "elevation_m": round(elev, 3),
            }
        new_d = round(min(max_t, max(min_t, d * 0.16)), 3)
        p.setdefault("observed_extent_whd_m", orig_whd)
        p["size_whd"] = [round(w, 3), round(h, 3), new_d]
        p["physical_geometry_kind"] = "thin_surface"
        p["collider_size_whd"] = [round(w, 3), round(h, 3), new_d]

        seat_note = "thinned_in_place"
        host_id = p.get("attached_to")
        if host_id and host_id in by_id:
            host = by_id[host_id]
            hx, _, hz = [float(v) for v in host["center_xyz"]]
            hw, hh, hd = [float(v) for v in host["size_whd"]]
            hyaw = math.radians(float(host.get("yaw_deg", 0.0)))
            pyaw = math.radians(float(p.get("yaw_deg", 0.0)))
            if math.cos(hyaw - pyaw) >= 0.75:
                in_x, in_z = math.sin(hyaw), math.cos(hyaw)
                # Mount thin surface flush on the room-facing (+Z) front face of the backing cabinet
                # when it overlaps the host's vertical body so it is visible from inside the room
                # and has zero solid interpenetration.
                p_elev = float(p.get("elevation_m", 0.0))
                h_top = float(host.get("elevation_m", 0.0)) + hh
                if p_elev < h_top - 0.15:
                    target_offset = 0.5 * hd + 0.5 * new_d + 0.008
                    seat_note = f"mounted_flush_on_{host_id}_front"
                else:
                    target_offset = -0.5 * hd + 0.5 * new_d + 0.015
                    seat_note = f"seated_flush_on_{host_id}_back"
                cur_proj = (float(p["center_xyz"][0]) - hx) * in_x + (float(p["center_xyz"][2]) - hz) * in_z
                if abs(cur_proj) < 0.5 * hd + 0.20:
                    shift = target_offset - cur_proj
                    p["center_xyz"][0] = round(float(p["center_xyz"][0]) + shift * in_x, 3)
                    p["center_xyz"][2] = round(float(p["center_xyz"][2]) + shift * in_z, 3)

        audit.append({
            "prop_id": p["id"],
            "category": cat,
            "observed_extent_whd_m": orig_whd,
            "physical_size_whd_m": list(p["size_whd"]),
            "thickness_reduction_m": round(d - new_d, 3),
            "attached_to": host_id,
            "action": seat_note,
        })
    return audit


def build_furniture_assemblies(
    props: list[dict[str, Any]],
    walls_cfg: list[dict[str, Any]],
    *,
    max_wall_dist_m: float = 0.95,
    max_stack_gap_m: float = 0.28,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Group co-walled stacked/companion storage & attached components into editable assemblies.

    Strictly non-destructive: every prop keeps its own ID, geometry, and observation list.
    """
    current_props = [p for p in props if p.get("room_ownership", "current_room") != "adjacent_room"]
    wall_map: dict[str, tuple[str | None, float]] = {
        p["id"]: _wall_back_alignment(p, walls_cfg) for p in current_props
    }
    shapes = {p["id"]: footprint(p) for p in current_props}
    by_id = {p["id"]: p for p in current_props}

    # Union-Find over storage units sharing a wall + overlapping/stacked XZ footprint
    storage_ids = [p["id"] for p in current_props if str(p.get("category", "")).lower() in STORAGE_CATEGORIES]
    parent_uf = {pid: pid for pid in storage_ids}

    def find(x: str) -> str:
        while parent_uf[x] != x:
            parent_uf[x] = parent_uf[parent_uf[x]]
            x = parent_uf[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent_uf[rb] = ra

    pair_reasons: dict[tuple[str, str], str] = {}
    for i, aid in enumerate(storage_ids):
        pa = by_id[aid]
        wa, da = wall_map[aid]
        if wa is None or da > max_wall_dist_m:
            continue
        ya0, ya1 = float(pa.get("elevation_m", 0.0)), float(pa.get("elevation_m", 0.0)) + float(pa["size_whd"][1])
        for bid in storage_ids[i + 1:]:
            pb = by_id[bid]
            wb, db = wall_map[bid]
            if wb != wa or db > max_wall_dist_m:
                continue
            yb0, yb1 = float(pb.get("elevation_m", 0.0)), float(pb.get("elevation_m", 0.0)) + float(pb["size_whd"][1])
            inter = float(shapes[aid].intersection(shapes[bid]).area)
            if inter <= 1e-3:
                continue
            min_area = max(1e-6, min(float(shapes[aid].area), float(shapes[bid].area)))
            cont = inter / min_area
            v_gap = max(ya0 - yb1, yb0 - ya1, 0.0)
            v_ov = min(ya1, yb1) - max(ya0, yb0)
            if cont >= 0.35 and (v_ov > 0.02 or v_gap <= max_stack_gap_m):
                union(aid, bid)
                reason = "vertical_stack_module" if v_gap <= max_stack_gap_m and v_ov <= 0.02 else "co_walled_overlapping_panel"
                pair_reasons[(aid, bid)] = reason

    groups: dict[str, list[str]] = {}
    for pid in storage_ids:
        groups.setdefault(find(pid), []).append(pid)

    assemblies: list[dict[str, Any]] = []
    asm_idx = 0
    for _, members in sorted(groups.items(), key=lambda kv: kv[0]):
        if len(members) < 2:
            continue
        asm_idx += 1
        asm_id = f"Assembly_{asm_idx:02d}"
        # Primary body: floor-standing unit with largest observed volume & most supporting frames
        def primary_key(pid: str) -> tuple[int, float, int]:
            mp = by_id[pid]
            is_floor = 1 if float(mp.get("elevation_m", 0.0)) <= 0.05 else 0
            vol = float(mp["size_whd"][0]) * float(mp["size_whd"][1]) * float(mp["size_whd"][2])
            return (is_floor, vol, len(_obs_frames(mp)))

        primary_id = max(members, key=primary_key)
        primary = by_id[primary_id]
        wall_id = wall_map[primary_id][0]
        comp_records: list[dict[str, Any]] = []
        for mid in sorted(members):
            mp = by_id[mid]
            elev = float(mp.get("elevation_m", 0.0))
            if mid == primary_id:
                role = "primary_body"
            elif elev >= 1.15 or elev >= float(primary.get("elevation_m", 0.0)) + float(primary["size_whd"][1]) - 0.10:
                role = "upper_module"
            else:
                role = "companion_panel"
            mp["assembly_id"] = asm_id
            mp["assembly_role"] = role
            if mid != primary_id:
                mp.setdefault("parent_id", primary_id)
            comp_records.append({
                "prop_id": mid,
                "category": mp.get("category"),
                "role": role,
                "elevation_m": round(elev, 3),
                "size_whd": list(mp["size_whd"]),
                "supporting_frames": sorted(_obs_frames(mp)),
            })

        assemblies.append({
            "assembly_id": asm_id,
            "primary_id": primary_id,
            "wall_id": wall_id,
            "member_ids": sorted(members),
            "components": comp_records,
            "editable": True,
            "preserved_individual_observations": True,
        })

    # Attach standalone thin mounted components (e.g. Mirror -> Cabinet_01) as assemblies too
    for p in current_props:
        host_id = p.get("attached_to")
        if not host_id or host_id not in by_id:
            continue
        if p.get("assembly_id"):
            continue
        host = by_id[host_id]
        asm_id = host.get("assembly_id")
        if not asm_id:
            asm_idx += 1
            asm_id = f"Assembly_{asm_idx:02d}"
            host["assembly_id"] = asm_id
            host["assembly_role"] = "primary_body"
            assemblies.append({
                "assembly_id": asm_id,
                "primary_id": host_id,
                "wall_id": wall_map.get(host_id, (None, 0.0))[0],
                "member_ids": [host_id, p["id"]],
                "components": [
                    {
                        "prop_id": host_id,
                        "category": host.get("category"),
                        "role": "primary_body",
                        "elevation_m": round(float(host.get("elevation_m", 0.0)), 3),
                        "size_whd": list(host["size_whd"]),
                        "supporting_frames": sorted(_obs_frames(host)),
                    },
                    {
                        "prop_id": p["id"],
                        "category": p.get("category"),
                        "role": "attached_component",
                        "elevation_m": round(float(p.get("elevation_m", 0.0)), 3),
                        "size_whd": list(p["size_whd"]),
                        "supporting_frames": sorted(_obs_frames(p)),
                    },
                ],
                "editable": True,
                "preserved_individual_observations": True,
            })
        else:
            for a in assemblies:
                if a["assembly_id"] == asm_id and p["id"] not in a["member_ids"]:
                    a["member_ids"].append(p["id"])
                    a["components"].append({
                        "prop_id": p["id"],
                        "category": p.get("category"),
                        "role": "attached_component",
                        "elevation_m": round(float(p.get("elevation_m", 0.0)), 3),
                        "size_whd": list(p["size_whd"]),
                        "supporting_frames": sorted(_obs_frames(p)),
                    })
                    break
        p["assembly_id"] = asm_id
        p["assembly_role"] = "attached_component"
        p.setdefault("parent_id", host_id)

    summary = {
        "assembly_count": len(assemblies),
        "total_members": sum(len(a["member_ids"]) for a in assemblies),
        "assemblies": assemblies,
    }
    return props, summary

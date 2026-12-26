"""Evidence-aware rectilinear room boundary estimation and uncertainty diagnostics.

This module provides a general, non-room-specific alternative to single-grid
hard-threshold occupancy selection. It combines:

- Multi-offset occupancy consensus (2x2 half-cell shifts) to measure and reduce
  discretization sensitivity near decision thresholds.
- Robust statistical camera pose outlier filtering so drifted/corrupted views
  cannot pull room boundaries outward.
- Multi-signal per-cell evidence (ray density, direct floor/prop hits, inlier
  camera support, and 4-neighbor bridge connectivity).
- Controlled promotion of borderline cells only when supported by camera or
  bridging evidence, preventing empty-cell leakage into adjacent rooms.

The legacy single-grid 35% threshold remains available as the default baseline.
"""
from __future__ import annotations

import math
from typing import Any

import cv2
import numpy as np
import shapely.geometry as sg
from scipy.ndimage import binary_closing, binary_fill_holes, label
from shapely.ops import unary_union


def filter_camera_pose_outliers(
    cam_centers_m: np.ndarray,
    *,
    min_cameras: int = 5,
    min_nearest_dist_m: float = 1.6,
    mad_multiplier: float = 4.0,
    min_step_jump_m: float = 2.2,
) -> tuple[np.ndarray, list[int]]:
    """Identify isolated camera pose outliers in X/Z without hardcoding frame indices.

    Returns (inlier_mask_bool, outlier_indices).
    A camera is flagged only when BOTH its nearest-neighbor distance exceeds an
    adaptive robust threshold AND its adjacent-frame jump is unusually large.
    """
    n = len(cam_centers_m)
    if n == 0:
        return np.zeros(0, dtype=bool), []

    xz = np.asarray(cam_centers_m, dtype=np.float64)[:, [0, 2]]
    finite_mask = np.isfinite(xz).all(axis=1)
    if not finite_mask.all():
        return finite_mask, [int(i) for i in np.where(~finite_mask)[0]]
    inlier_mask = np.ones(n, dtype=bool)
    if n < min_cameras:
        return inlier_mask, []

    # Pairwise nearest-neighbor distances
    diff = xz[:, None, :] - xz[None, :, :]
    dist_mat = np.hypot(diff[:, :, 0], diff[:, :, 1])
    np.fill_diagonal(dist_mat, np.inf)
    nearest = np.min(dist_mat, axis=1)

    med_near = float(np.median(nearest))
    mad_near = float(np.median(np.abs(nearest - med_near)))
    # Ensure a sensible floor when cameras are tightly clustered in a small room
    robust_thr = max(min_nearest_dist_m, med_near + mad_multiplier * max(mad_near, 0.15), 3.0 * med_near)

    outliers: list[int] = []
    for i in range(n):
        if nearest[i] <= robust_thr:
            continue
        # Require corroborating step jump from adjacent frame(s)
        adj_steps = []
        if i > 0:
            adj_steps.append(float(np.hypot(xz[i, 0] - xz[i - 1, 0], xz[i, 1] - xz[i - 1, 1])))
        if i + 1 < n:
            adj_steps.append(float(np.hypot(xz[i + 1, 0] - xz[i, 0], xz[i + 1, 1] - xz[i, 1])))
        if adj_steps and max(adj_steps) >= min_step_jump_m:
            inlier_mask[i] = False
            outliers.append(i)
    return inlier_mask, outliers


def _build_occupancy_grid(
    lifted_detections: list[Any],
    cam_centers_m: np.ndarray,
    props_m: list[dict[str, Any]],
    prop_half_extents_fn,
    x_west: float,
    x_east: float,
    z_south: float,
    z_north: float,
    *,
    res: float = 0.22,
    pad: float = 0.5,
    offset_xz: tuple[float, float] = (0.0, 0.0),
) -> dict[str, Any]:
    gx_min = x_west - pad + offset_xz[0]
    gz_min = z_south - pad + offset_xz[1]
    nx = max(4, int(math.ceil((x_east + pad - gx_min) / res)))
    nz = max(4, int(math.ceil((z_north + pad - gz_min) / res)))
    ray_occ = np.zeros((nz, nx), dtype=np.uint8)
    direct_occ = np.zeros((nz, nx), dtype=np.uint8)
    floor_occ = np.zeros((nz, nx), dtype=np.uint8)
    frame_masks: dict[int, np.ndarray] = {}

    for det in lifted_detections:
        pts = det.points_aligned
        if len(pts) < 40:
            continue
        if det.label == "floor":
            step = max(1, len(pts) // 400)
            for p in pts[::step]:
                px = int(round((p[0] - gx_min) / res))
                pz = int(round((p[2] - gz_min) / res))
                if 0 <= px < nx and 0 <= pz < nz:
                    direct_occ[pz, px] = 1
                    floor_occ[pz, px] = 1
        elif det.label in {"wall", "door", "window"} and det.frame_idx < len(cam_centers_m):
            cam = cam_centers_m[det.frame_idx]
            if det.frame_idx not in frame_masks:
                frame_masks[det.frame_idx] = np.zeros((nz, nx), dtype=np.uint8)
            fm = frame_masks[det.frame_idx]
            cgx = int(round((cam[0] - gx_min) / res))
            cgz = int(round((cam[2] - gz_min) / res))
            step = max(1, len(pts) // 120)
            for p in pts[::step]:
                pgx = int(round((p[0] - gx_min) / res))
                pgz = int(round((p[2] - gz_min) / res))
                ex = int(round(cgx + 0.90 * (pgx - cgx)))
                ez = int(round(cgz + 0.90 * (pgz - cgz)))
                cv2.line(fm, (cgx, cgz), (ex, ez), 1, thickness=1)

    for fm in frame_masks.values():
        ray_occ += fm

    for p in props_m:
        px, _, pz = [float(v) for v in p["center_xyz"]]
        hx, hz = prop_half_extents_fn(p)
        ix0 = max(0, int(math.floor((px - hx - gx_min) / res)))
        ix1 = min(nx, int(math.ceil((px + hx - gx_min) / res)))
        iz0 = max(0, int(math.floor((pz - hz - gz_min) / res)))
        iz1 = min(nz, int(math.ceil((pz + hz - gz_min) / res)))
        direct_occ[iz0:iz1, ix0:ix1] = 1

    for cam in cam_centers_m:
        cx_i = int(round((cam[0] - gx_min) / res))
        cz_i = int(round((cam[2] - gz_min) / res))
        if 0 <= cx_i < nx and 0 <= cz_i < nz:
            direct_occ[cz_i, cx_i] = 1

    min_rays = 2 if len(frame_masks) >= 3 and float(direct_occ.sum()) > 0 else 1
    fine = (ray_occ >= min_rays) | (direct_occ > 0)
    fine = binary_fill_holes(binary_closing(fine, structure=np.ones((3, 3))))
    lbls, n_comp = label(fine)
    if n_comp > 0:
        counts = np.bincount(lbls.ravel())[1:]
        fine = lbls == (int(np.argmax(counts)) + 1)

    return {
        "gx_min": gx_min,
        "gz_min": gz_min,
        "nx": nx,
        "nz": nz,
        "res": res,
        "fine": fine,
        "ray_occ": ray_occ,
        "direct_occ": direct_occ,
        "floor_occ": floor_occ,
        "n_comp": int(n_comp),
        "min_rays": min_rays,
    }


def _four_connected_components(selected_indices: set[tuple[int, int]]) -> list[set[tuple[int, int]]]:
    """Return 4-connected components over integer grid cell coordinates (i, j)."""
    remaining = set(selected_indices)
    comps: list[set[tuple[int, int]]] = []
    while remaining:
        seed = next(iter(remaining))
        stack = [seed]
        comp: set[tuple[int, int]] = set()
        remaining.remove(seed)
        while stack:
            ci, cj = stack.pop()
            comp.add((ci, cj))
            for ni, nj in ((ci - 1, cj), (ci + 1, cj), (ci, cj - 1), (ci, cj + 1)):
                if (ni, nj) in remaining:
                    remaining.remove((ni, nj))
                    stack.append((ni, nj))
        comps.append(comp)
    return comps


def select_rectilinear_polygon_evidence_aware(
    lifted_detections: list[Any],
    cam_centers_m: np.ndarray,
    props_m: list[dict[str, Any]],
    x_lines: list[float],
    z_lines: list[float],
    prop_half_extents_fn,
    *,
    res: float = 0.22,
    accept_threshold: float = 0.35,
    borderline_threshold: float = 0.28,
    min_borderline_cameras: int = 2,
    min_borderline_ray2_frac: float = 0.15,
    min_borderline_direct_frac: float = 0.10,
    promote_opening_ray_cells: bool = True,
    require_floor_for_empty_cells: bool = False,
    empty_cell_min_occ: float = 0.50,
    empty_cell_min_floor_frac: float = 0.22,
    policy_name: str = "evidence_aware",
) -> tuple[list[list[float]], dict[str, Any]]:
    """Select rectilinear floor polygon using multi-offset consensus & camera evidence.

    Returns (ccw_polygon_coords, diagnostics_dict).
    """
    x_west, x_east = x_lines[0], x_lines[-1]
    z_south, z_north = z_lines[0], z_lines[-1]
    fallback = [[x_west, z_south], [x_east, z_south], [x_east, z_north], [x_west, z_north]]

    if len(x_lines) <= 2 and len(z_lines) <= 2:
        return fallback, {
            "policy": "evidence_aware",
            "fallback": True,
            "reason": "no_interior_wall_lines",
            "cells": [],
            "camera_outliers": [],
        }

    # Filter statistical camera pose outliers before assigning camera support
    inlier_mask, outlier_indices = filter_camera_pose_outliers(cam_centers_m)
    inlier_cams = cam_centers_m[inlier_mask] if len(cam_centers_m) else np.empty((0, 3))

    # Build 2x2 half-cell shifted occupancy ensemble to reduce grid-origin sensitivity
    half = 0.5 * res
    offsets = [(0.0, 0.0), (half, 0.0), (0.0, half), (half, half)]
    grids = [
        _build_occupancy_grid(
            lifted_detections, inlier_cams, props_m, prop_half_extents_fn,
            x_west, x_east, z_south, z_north, res=res, offset_xz=off,
        )
        for off in offsets
    ]

    cells_by_ij: dict[tuple[int, int], dict[str, Any]] = {}
    for i in range(len(x_lines) - 1):
        xa, xb = x_lines[i], x_lines[i + 1]
        if xb - xa < 0.25:
            continue
        for j in range(len(z_lines) - 1):
            za, zb = z_lines[j], z_lines[j + 1]
            if zb - za < 0.25:
                continue
            occs = []
            floor_fracs = []
            direct_fracs = []
            ray2_fracs = []
            for g in grids:
                gx0 = max(0, int(math.floor((xa - g["gx_min"]) / res)))
                gx1 = min(g["nx"], int(math.ceil((xb - g["gx_min"]) / res)))
                gz0 = max(0, int(math.floor((za - g["gz_min"]) / res)))
                gz1 = min(g["nz"], int(math.ceil((zb - g["gz_min"]) / res)))
                patch = g["fine"][gz0:gz1, gx0:gx1]
                if patch.size == 0:
                    occs.append(0.0)
                    floor_fracs.append(0.0)
                    direct_fracs.append(0.0)
                    ray2_fracs.append(0.0)
                else:
                    occs.append(float(patch.mean()))
                    floor_fracs.append(float(g["floor_occ"][gz0:gz1, gx0:gx1].mean()))
                    direct_fracs.append(float((g["direct_occ"][gz0:gz1, gx0:gx1] > 0).mean()))
                    ray2_fracs.append(float((g["ray_occ"][gz0:gz1, gx0:gx1] >= 2).mean()))

            cams_in = [
                k for k, c in enumerate(cam_centers_m)
                if bool(inlier_mask[k]) and xa <= c[0] <= xb and za <= c[2] <= zb
            ]
            outliers_in = [
                k for k, c in enumerate(cam_centers_m)
                if not bool(inlier_mask[k]) and xa <= c[0] <= xb and za <= c[2] <= zb
            ]
            occ_mean = float(np.mean(occs))
            occ_std = float(np.std(occs))
            cells_by_ij[(i, j)] = {
                "i": i,
                "j": j,
                "bounds_xz": [round(float(xa), 4), round(float(za), 4), round(float(xb), 4), round(float(zb), 4)],
                "area_m2": round(float((xb - xa) * (zb - za)), 4),
                "occ_base": round(occs[0], 6),
                "occ_mean": round(occ_mean, 6),
                "occ_min": round(float(np.min(occs)), 6),
                "occ_max": round(float(np.max(occs)), 6),
                "occ_std": round(occ_std, 6),
                "floor_frac": round(float(np.mean(floor_fracs)), 6),
                "direct_frac": round(float(np.mean(direct_fracs)), 6),
                "ray2_frac": round(float(np.mean(ray2_fracs)), 6),
                "inlier_camera_indices": cams_in,
                "outlier_camera_indices": outliers_in,
                "margin_to_threshold": round(occ_mean - accept_threshold, 6),
                "status": "pending",
            }

    if not cells_by_ij:
        return fallback, {
            "policy": "evidence_aware",
            "fallback": True,
            "reason": "no_valid_cells",
            "cells": [],
            "camera_outliers": outlier_indices,
        }

    # Phase 1: Core acceptance based on multi-offset mean occupancy
    core_accepted: set[tuple[int, int]] = set()
    for ij, c in cells_by_ij.items():
        if c["occ_mean"] >= accept_threshold:
            if require_floor_for_empty_cells and len(c["inlier_camera_indices"]) == 0:
                if c["occ_mean"] < empty_cell_min_occ and c["floor_frac"] < empty_cell_min_floor_frac:
                    c["status"] = "rejected_empty_cell_low_floor_support"
                    continue
            core_accepted.add(ij)
            c["status"] = "core_accepted"

    # Count distinct inlier frames with architectural opening (door/window) evidence in each cell
    opening_frames_by_ij: dict[tuple[int, int], set[int]] = {ij: set() for ij in cells_by_ij}
    for det in lifted_detections:
        if det.label not in {"door", "window"} or len(det.points_aligned) < 200:
            continue
        if det.frame_idx >= len(inlier_mask) or not bool(inlier_mask[det.frame_idx]):
            continue
        med_xz = np.median(det.points_aligned[:, [0, 2]], axis=0)
        mx, mz = float(med_xz[0]), float(med_xz[1])
        for ij, c in cells_by_ij.items():
            xa, za, xb, zb = c["bounds_xz"]
            if xa <= mx <= xb and za <= mz <= zb:
                opening_frames_by_ij[ij].add(int(det.frame_idx))
    for ij, c in cells_by_ij.items():
        c["opening_inlier_frames"] = sorted(opening_frames_by_ij[ij])

    # Phase 2: Controlled promotion of borderline cells with camera or bridge evidence
    borderline_accepted: set[tuple[int, int]] = set()
    for ij, c in cells_by_ij.items():
        if ij in core_accepted:
            continue
        if c["occ_mean"] < borderline_threshold:
            c["status"] = "rejected_low_occupancy"
            continue
        has_support = (
            c["ray2_frac"] >= min_borderline_ray2_frac
            or c["direct_frac"] >= min_borderline_direct_frac
        )
        if not has_support:
            c["status"] = "rejected_no_geometric_support"
            continue
        n_cams = len(c["inlier_camera_indices"])
        if n_cams >= min_borderline_cameras:
            borderline_accepted.add(ij)
            c["status"] = "borderline_camera_accepted"
            continue
        # Bridge check: connects >= 2 distinct core-accepted 4-neighbors
        ci, cj = ij
        adj_core = [nb for nb in ((ci - 1, cj), (ci + 1, cj), (ci, cj - 1), (ci, cj + 1)) if nb in core_accepted]
        if len(adj_core) >= 2 and n_cams >= 1:
            borderline_accepted.add(ij)
            c["status"] = "borderline_bridge_accepted"
        else:
            c["status"] = "rejected_borderline_insufficient_evidence"

    # Phase 2b: Multi-view architectural opening-ray support for cells adjacent to a camera-occupied cell
    # (e.g. a closed entrance door viewed from immediately outside/inside without camera centers past the wall)
    accepted_with_cams = {
        ij for ij in (core_accepted | borderline_accepted)
        if len(cells_by_ij[ij]["inlier_camera_indices"]) >= 1
    }
    if promote_opening_ray_cells:
        for ij, c in cells_by_ij.items():
            if ij in core_accepted or ij in borderline_accepted:
                continue
            if c["occ_mean"] < max(borderline_threshold, 0.30) or c["occ_max"] < accept_threshold:
                continue
            if len(c["opening_inlier_frames"]) < 2 or c["ray2_frac"] < 0.20 or c["floor_frac"] < 0.05:
                continue
            ci, cj = ij
            if any(nb in accepted_with_cams for nb in ((ci - 1, cj), (ci + 1, cj), (ci, cj - 1), (ci, cj + 1))):
                borderline_accepted.add(ij)
                c["status"] = "borderline_opening_ray_accepted"

    # Phase 3: Retain the single 4-connected component maximizing camera + area support
    candidates = core_accepted | borderline_accepted
    if not candidates:
        return fallback, {
            "policy": "evidence_aware",
            "fallback": True,
            "reason": "no_accepted_cells",
            "cells": list(cells_by_ij.values()),
            "camera_outliers": outlier_indices,
        }

    comps = _four_connected_components(candidates)
    def comp_score(comp: set[tuple[int, int]]) -> tuple[int, float]:
        n_cams = sum(len(cells_by_ij[ij]["inlier_camera_indices"]) for ij in comp)
        area = sum(cells_by_ij[ij]["area_m2"] for ij in comp)
        return (n_cams, area)

    best_comp = max(comps, key=comp_score)
    for ij in candidates - best_comp:
        cells_by_ij[ij]["status"] = "rejected_disconnected"

    boxes = []
    for ij in sorted(best_comp):
        xa, za, xb, zb = cells_by_ij[ij]["bounds_xz"]
        boxes.append(sg.box(xa, za, xb, zb))

    merged = unary_union(boxes)
    if isinstance(merged, sg.MultiPolygon):
        merged = max(merged.geoms, key=lambda g: g.area)
    merged = merged.simplify(0.01, preserve_topology=True)
    if not isinstance(merged, sg.Polygon) or merged.is_empty:
        return fallback, {
            "policy": "evidence_aware",
            "fallback": True,
            "reason": "polygon_merge_failed",
            "cells": list(cells_by_ij.values()),
            "camera_outliers": outlier_indices,
        }

    coords = list(merged.exterior.coords)[:-1]
    signed_area = sum(
        coords[i][0] * coords[(i + 1) % len(coords)][1] - coords[(i + 1) % len(coords)][0] * coords[i][1]
        for i in range(len(coords))
    )
    if signed_area < 0:
        coords = list(reversed(coords))
    if len(coords) < 4:
        return fallback, {
            "policy": "evidence_aware",
            "fallback": True,
            "reason": "degenerate_polygon",
            "cells": list(cells_by_ij.values()),
            "camera_outliers": outlier_indices,
        }

    poly_ccw = [[round(float(x), 3), round(float(z), 3)] for x, z in coords]
    diag = {
        "policy": policy_name,
        "fallback": False,
        "res_m": res,
        "offsets_xz": [list(o) for o in offsets],
        "accept_threshold": accept_threshold,
        "borderline_threshold": borderline_threshold,
        "min_borderline_cameras": min_borderline_cameras,
        "x_lines": [round(float(x), 4) for x in x_lines],
        "z_lines": [round(float(z), 4) for z in z_lines],
        "camera_outliers": outlier_indices,
        "inlier_camera_count": int(inlier_mask.sum()),
        "total_camera_count": int(len(cam_centers_m)),
        "selected_cell_count": len(best_comp),
        "total_cell_count": len(cells_by_ij),
        "cells": list(cells_by_ij.values()),
    }
    return poly_ccw, diag


def build_floor_coverage_heatmap(
    boundary_diagnostics: dict[str, Any] | None,
    props: list[dict[str, Any]],
    walls_cfg: list[dict[str, Any]],
) -> dict[str, Any]:
    """Classify reconstructed floor cells & walls by observation coverage without modifying geometry.

    Distinguishes camera-traversed free space (e.g., an observed kitchen entry
    corridor) from furniture-occupied cells, camera-free corroborated alcoves,
    and small weak zero-camera edge spurs.
    """
    if not isinstance(boundary_diagnostics, dict) or not boundary_diagnostics.get("cells"):
        return {"available": False, "cells": [], "summary": {}}

    cell_rows: list[dict[str, Any]] = []
    area_by_class: dict[str, float] = {
        "observed_free_space": 0.0,
        "confirmed_occupied": 0.0,
        "corroborated_cam_free": 0.0,
        "weak_zero_cam_spur_review": 0.0,
        "rejected_unobserved": 0.0,
    }

    for c in boundary_diagnostics["cells"]:
        xa, za, xb, zb = [float(v) for v in c["bounds_xz"]]
        area = float(c.get("area_m2", (xb - xa) * (zb - za)))
        status = str(c.get("status", ""))
        cams = c.get("inlier_camera_indices") or []
        occ = float(c.get("occ_mean", 0.0))
        r2 = float(c.get("ray2_frac", 0.0))
        op_views = len(c.get("opening_inlier_frames") or [])
        accepted = status.endswith("accepted")
        props_in = [
            p["id"] for p in props
            if p.get("room_ownership", "current_room") != "adjacent_room"
            and xa <= float(p["center_xyz"][0]) <= xb
            and za <= float(p["center_xyz"][2]) <= zb
        ]

        if not accepted:
            cls = "rejected_unobserved"
        elif props_in:
            cls = "confirmed_occupied"
        elif len(cams) > 0:
            cls = "observed_free_space"
        elif area <= 1.60 and min(xb - xa, zb - za) <= 1.00 and occ < 0.55 and r2 < 0.25 and op_views <= 1:
            cls = "weak_zero_cam_spur_review"
        else:
            cls = "corroborated_cam_free"

        area_by_class[cls] = area_by_class.get(cls, 0.0) + area
        cell_rows.append({
            "i": int(c["i"]),
            "j": int(c["j"]),
            "bounds_xz": [round(xa, 3), round(za, 3), round(xb, 3), round(zb, 3)],
            "area_m2": round(area, 3),
            "coverage_class": cls,
            "inlier_cam_count": len(cams),
            "props_inside": props_in,
            "occ_mean": round(occ, 3),
            "floor_frac": round(float(c.get("floor_frac", 0.0)), 3),
            "ray2_frac": round(r2, 3),
            "opening_views": op_views,
            "selection_status": status,
        })

    # Flag short walls bordering weak zero-camera spurs as reviewable (never force-deleted)
    weak_cells = [r for r in cell_rows if r["coverage_class"] == "weak_zero_cam_spur_review"]
    wall_evidence: list[dict[str, Any]] = []
    for w in walls_cfg:
        sx, sz = [float(v) for v in w["start_xz"]]
        ex, ez = [float(v) for v in w["end_xz"]]
        wlen = math.hypot(ex - sx, ez - sz)
        mx, mz = 0.5 * (sx + ex), 0.5 * (sz + ez)
        borders_weak = any(
            (wc["bounds_xz"][0] - 0.12 <= mx <= wc["bounds_xz"][2] + 0.12)
            and (wc["bounds_xz"][1] - 0.12 <= mz <= wc["bounds_xz"][3] + 0.12)
            for wc in weak_cells
        )
        borders_cam = any(
            r["inlier_cam_count"] > 0
            and (r["bounds_xz"][0] - 0.12 <= mx <= r["bounds_xz"][2] + 0.12)
            and (r["bounds_xz"][1] - 0.12 <= mz <= r["bounds_xz"][3] + 0.12)
            for r in cell_rows
        )
        wall_evidence.append({
            "wall_id": w["id"],
            "length_m": round(wlen, 3),
            "borders_camera_cell": borders_cam,
            "borders_weak_spur": borders_weak,
            "evidence_status": "recess_or_spur_review" if borders_weak and not borders_cam else "supported",
        })

    return {
        "available": True,
        "summary": {k: round(v, 3) for k, v in area_by_class.items()},
        "supported_wall_count": sum(1 for we in wall_evidence if we["evidence_status"] == "supported"),
        "total_wall_count": len(wall_evidence),
        "cells": cell_rows,
        "wall_evidence": wall_evidence,
    }

"""Deterministic randomized synthetic indoor room suite for generalization testing.

Generates diverse layouts (rectangular, L-shaped, open-plan, irregular, empty,
cluttered, small bedrooms, large living rooms, offices, shops, varied ceiling
heights, hinged & sliding doors, wall-hugging and mid-room furniture) with exact
known ground truth and controllable prediction perturbations for testing the
evaluation framework and Mode A / Mode B / Mode C calibration separation.

NOTE: Synthetic suite metrics validate math, edge cases, and calibration behavior.
They are NOT real-world video reconstruction accuracy claims.
"""
from __future__ import annotations

from copy import deepcopy
import math
from typing import Any

import numpy as np

from src.reconstruction_modes import (
    MODE_A_AUTOMATIC,
    attach_mode_metadata,
    scale_manifest_uniformly,
)


def _walls_from_polygon(poly: list[list[float]], thickness_m: float = 0.14) -> list[dict[str, Any]]:
    walls: list[dict[str, Any]] = []
    n = len(poly)
    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        walls.append({
            "id": f"Wall_{i + 1:02d}",
            "start_xz": [round(float(a[0]), 3), round(float(a[1]), 3)],
            "end_xz": [round(float(b[0]), 3), round(float(b[1]), 3)],
            "thickness_m": thickness_m,
            "openings": [],
        })
    return walls


def _make_polygon(layout: str, rng: np.random.Generator) -> list[list[float]]:
    w = float(rng.uniform(2.6, 8.5))
    d = float(rng.uniform(2.6, 7.5))
    if layout == "rectangular":
        return [[0.0, 0.0], [round(w, 3), 0.0], [round(w, 3), round(d, 3)], [0.0, round(d, 3)]]
    if layout == "l_shaped":
        cw = round(w * float(rng.uniform(0.32, 0.52)), 3)
        cd = round(d * float(rng.uniform(0.32, 0.52)), 3)
        w, d = round(w, 3), round(d, 3)
        return [[0.0, 0.0], [w, 0.0], [w, d], [cw, d], [cw, cd], [0.0, cd]]
    if layout == "open_plan":
        w = round(float(rng.uniform(6.0, 10.5)), 3)
        d = round(float(rng.uniform(5.0, 8.5)), 3)
        notch_w = round(w * 0.22, 3)
        notch_d = round(d * 0.25, 3)
        return [[0.0, 0.0], [w, 0.0], [w, d - notch_d], [w - notch_w, d - notch_d], [w - notch_w, d], [0.0, d]]
    # irregular chamfered room
    ch = round(min(w, d) * float(rng.uniform(0.18, 0.28)), 3)
    w, d = round(w, 3), round(d, 3)
    return [[0.0, 0.0], [w, 0.0], [w, round(d - ch, 3)], [round(w - ch, 3), d], [0.0, d]]


def _build_ground_truth_scene(idx: int, layout: str, archetype: str, rng: np.random.Generator) -> tuple[dict[str, Any], dict[str, Any]]:
    poly = _walls_from_polygon_coords = _make_polygon(layout, rng)
    ceil_h = round(float(rng.uniform(2.35, 3.65)), 3)
    walls = _walls_from_polygon(poly)

    # Add 1-3 doors (hinged & sliding) and 0-2 windows on walls long enough
    openings_gt: list[dict[str, Any]] = []
    door_count = 0
    win_count = 0
    for wi, wall in enumerate(walls):
        ax, az = wall["start_xz"]
        bx, bz = wall["end_xz"]
        wlen = math.hypot(bx - ax, bz - az)
        if wlen < 1.6:
            continue
        ux, uz = (bx - ax) / wlen, (bz - az) / wlen
        if door_count < 2 and (wi == 0 or (wi == 2 and rng.random() < 0.6)):
            ow = round(float(rng.uniform(0.75, 1.05)), 3)
            oh = round(float(rng.uniform(1.92, min(2.25, ceil_h - 0.15))), 3)
            off = round(float(rng.uniform(0.20, max(0.21, wlen - ow - 0.20))), 3)
            mech = "sliding" if rng.random() < 0.35 else "hinged"
            door_count += 1
            oid = f"Door_{door_count:02d}"
            wall["openings"].append({
                "id": oid, "type": "door", "offset_m": off, "sill_m": 0.0,
                "width_m": ow, "height_m": oh, "mechanism": mech,
                "hinge_side": "left" if rng.random() < 0.5 else "right",
                "swing_direction": "inward" if rng.random() < 0.6 else "outward",
                "initial_state": "closed",
            })
            mid = off + 0.5 * ow
            openings_gt.append({
                "id": oid, "type": "door", "center_xz": [round(ax + ux * mid, 4), round(az + uz * mid, 4)],
                "width_m": ow, "height_m": oh,
            })
        elif win_count < 2 and archetype != "windowless_shop" and rng.random() < 0.7:
            ow = round(float(rng.uniform(0.70, min(1.80, wlen - 0.60))), 3)
            sill = round(float(rng.uniform(0.75, 1.05)), 3)
            oh = round(float(rng.uniform(0.80, max(0.82, min(1.45, ceil_h - sill - 0.20)))), 3)
            off = round(float(rng.uniform(0.25, max(0.26, wlen - ow - 0.25))), 3)
            win_count += 1
            oid = f"Window_{win_count:02d}"
            wall["openings"].append({
                "id": oid, "type": "window", "offset_m": off, "sill_m": sill,
                "width_m": ow, "height_m": oh,
            })
            mid = off + 0.5 * ow
            openings_gt.append({
                "id": oid, "type": "window", "center_xz": [round(ax + ux * mid, 4), round(az + uz * mid, 4)],
                "width_m": ow, "height_m": oh,
            })

    # Place varied furniture based on archetype (empty room has 0 props)
    xs = [p[0] for p in poly]
    zs = [p[1] for p in poly]
    minx, maxx, minz, maxz = min(xs), max(xs), min(zs), max(zs)
    cx, cz = 0.5 * (minx + maxx), 0.5 * (minz + maxz)

    props: list[dict[str, Any]] = []
    if archetype != "empty":
        templates = {
            "bedroom": [("bed", 1.55, 0.55, 2.00), ("wardrobe", 1.20, 2.05, 0.60), ("desk", 1.15, 0.74, 0.60), ("chair", 0.52, 0.88, 0.52)],
            "kitchen": [("counter", 2.10, 0.88, 0.62), ("refrigerator", 0.75, 1.72, 0.72), ("table", 1.30, 0.75, 0.80)],
            "office": [("desk", 1.50, 0.74, 0.75), ("chair", 0.58, 1.05, 0.58), ("bookshelf", 0.90, 1.95, 0.35), ("cabinet", 0.85, 0.80, 0.45)],
            "living": [("sofa", 2.20, 0.85, 0.95), ("table", 1.10, 0.45, 0.65), ("tv", 1.20, 0.70, 0.12), ("chair", 0.78, 0.85, 0.78)],
            "shop": [("counter", 2.40, 0.92, 0.70), ("shelf", 1.60, 1.85, 0.45), ("table", 1.20, 0.76, 0.75)],
            "windowless_shop": [("counter", 2.00, 0.90, 0.65), ("cabinet", 1.10, 1.80, 0.50)],
        }
        items = list(templates.get(archetype, templates["living"]))
        if archetype in {"office", "shop", "living"} and rng.random() < 0.6:
            # Unusual oversized piece to test non-hardcoded dimensions
            items.append(("table", round(float(rng.uniform(1.8, 2.8)), 3), 0.76, round(float(rng.uniform(0.9, 1.3)), 3)))

        for k, (cat, w, h, d) in enumerate(items):
            # Mild random size variation across houses
            sw = round(w * float(rng.uniform(0.88, 1.12)), 3)
            sh = round(h * float(rng.uniform(0.92, 1.08)), 3)
            sd = round(d * float(rng.uniform(0.88, 1.12)), 3)
            # Mix of mid-room and wall-adjacent placement inside safe bounding core
            if k == 0 and layout in {"rectangular", "open_plan"}:
                px = round(cx + float(rng.uniform(-0.35, 0.35)), 3)
                pz = round(cz + float(rng.uniform(-0.35, 0.35)), 3)
            else:
                px = round(float(rng.uniform(minx + 0.5 * sw + 0.3, max(minx + 0.5 * sw + 0.31, maxx - 0.5 * sw - 0.3))), 3)
                pz = round(float(rng.uniform(minz + 0.5 * sd + 0.3, max(minz + 0.5 * sd + 0.31, maxz - 0.5 * sd - 0.3))), 3)
            # Ensure prop stays inside non-convex polygon (skip outside corner cuts)
            from shapely.geometry import Point, Polygon
            if not Polygon(poly).buffer(-0.20).contains(Point(px, pz)):
                px, pz = round(cx, 3), round(cz, 3)
            props.append({
                "id": f"{cat.title()}_{k + 1:02d}",
                "category": cat,
                "center_xyz": [px, round(0.5 * sh, 3), pz],
                "size_whd": [sw, sh, sd],
                "yaw_deg": float(rng.choice([0.0, 90.0])),
                "elevation_m": 0.0,
            })

    gt_manifest = {
        "schema_version": "1.0",
        "room_id": f"synth_{idx:02d}_{archetype}_{layout}",
        "scale_meters_per_unit": 1.0,
        "calibration_source": "synthetic_ground_truth",
        "floor": {"id": "Floor", "polygon_xz": poly, "y": 0.0, "thickness_m": 0.08},
        "ceiling_height_m": ceil_h,
        "walls": walls,
        "props": props,
    }
    from shapely.geometry import Polygon as _Poly
    gt_spec = {
        "scene_id": gt_manifest["room_id"],
        "archetype": archetype,
        "layout": layout,
        "room": {
            "length_m": round(max(maxx - minx, maxz - minz), 4),
            "width_m": round(min(maxx - minx, maxz - minz), 4),
            "ceiling_height_m": ceil_h,
            "area_m2": round(float(_Poly(poly).area), 4),
        },
        "floor_polygon_xz": poly,
        "openings": openings_gt,
        "objects": [
            {"id": p["id"], "category": p["category"], "center_xz": [p["center_xyz"][0], p["center_xyz"][2]], "size_whd": p["size_whd"]}
            for p in props
        ],
    }
    return gt_manifest, gt_spec


def _perturb_to_mode_a(
    gt_manifest: dict[str, Any],
    rng: np.random.Generator,
    *,
    scale_sigma: float = 0.08,
    pos_noise_m: float = 0.06,
) -> dict[str, Any]:
    """Simulate realistic Mode A prediction drift (global scale + local noise) without GT leak."""
    scale_factor = float(np.clip(rng.normal(1.0, scale_sigma), 0.72, 1.35))
    pred = scale_manifest_uniformly(gt_manifest, scale_factor)
    pred["calibration_source"] = "statistical_fusion:multi_cue_consistent"
    for p in pred["props"]:
        p["center_xyz"][0] = round(p["center_xyz"][0] + float(rng.normal(0.0, pos_noise_m)), 4)
        p["center_xyz"][2] = round(p["center_xyz"][2] + float(rng.normal(0.0, pos_noise_m)), 4)
        p["size_whd"] = [round(max(0.08, v * float(rng.uniform(0.94, 1.06))), 4) for v in p["size_whd"]]
    attach_mode_metadata(
        pred,
        mode=MODE_A_AUTOMATIC,
        scale_estimate={
            "status": "multi_cue_consistent",
            "confidence_level": "medium",
            "uncertainty_rel_1sigma": round(scale_sigma, 4),
            "scale_ci90_low": round(pred["scale_meters_per_unit"] * (1.0 - 1.645 * scale_sigma), 4),
            "scale_ci90_high": round(pred["scale_meters_per_unit"] * (1.0 + 1.645 * scale_sigma), 4),
            "limitations": ["Synthetic perturbation simulating uncalibrated Mode A video reconstruction."],
        },
        split_role="synthetic",
    )
    return pred


def generate_synthetic_suite(
    *,
    count: int = 18,
    seed: int = 20261225,
    scale_sigma: float = 0.08,
) -> list[dict[str, Any]]:
    """Return list of `{scene_id, gt_manifest, ground_truth, mode_a_pred, assisted_ref, precision_refs}`."""
    rng = np.random.default_rng(seed)
    layouts = ["rectangular", "l_shaped", "open_plan", "irregular"]
    archetypes = ["bedroom", "kitchen", "office", "living", "shop", "empty", "windowless_shop"]
    suite: list[dict[str, Any]] = []
    for i in range(count):
        layout = layouts[i % len(layouts)]
        archetype = archetypes[i % len(archetypes)]
        gt_m, gt_spec = _build_ground_truth_scene(i + 1, layout, archetype, rng)
        pred_a = _perturb_to_mode_a(gt_m, rng, scale_sigma=scale_sigma)

        # Build independent optional references for Mode B (1 ref) and Mode C (2 refs)
        gt_len = gt_spec["room"]["length_m"]
        pred_xs = [p[0] for p in pred_a["floor"]["polygon_xz"]]
        pred_zs = [p[1] for p in pred_a["floor"]["polygon_xz"]]
        pred_len = max(max(pred_xs) - min(pred_xs), max(pred_zs) - min(pred_zs))
        ref_len = {"id": "room_length", "kind": "room_length", "measured_m": gt_len, "current_m": pred_len}
        ref_ceil = {"id": "ceiling_height", "kind": "ceiling_height", "measured_m": gt_spec["room"]["ceiling_height_m"], "current_m": pred_a["ceiling_height_m"]}

        suite.append({
            "scene_id": gt_spec["scene_id"],
            "gt_manifest": deepcopy(gt_m),
            "ground_truth": gt_spec,
            "mode_a_pred": pred_a,
            "assisted_ref": ref_len,
            "precision_refs": [ref_len, ref_ceil],
        })
    return suite

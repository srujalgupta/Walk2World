"""Realistic independent-error synthetic benchmark generator (Phase 3).

Unlike the v1 uniform-scale perturbation suite, this generator injects
independent, non-uniform error sources matching real indoor video pipelines:
- Anisotropic depth distortion (independent X, Y, Z scale factors)
- Slight wall-angle skew (non-Manhattan drift)
- Partial room coverage / adjacent-room leakage
- Missing doors, false-positive doors, missing/occluded windows
- Misclassified props, cross-category duplicates, mirror-reflection ghosts
- Object dimension errors and displacement
- Capture-quality tiers (`good`, `moderate`, `poor`)
- Realistic measurement noise on optional Mode B / Mode C user references

CRITICAL: Mode A, Mode B, and Mode C ALL receive the exact same imperfect
reconstruction. Separate reproducible splits (`development`, `validation`,
`held_out_synthetic`) prevent tuning leakage.
"""
from __future__ import annotations

from copy import deepcopy
import math
from typing import Any

import numpy as np
from shapely.geometry import Polygon

from src.evaluation.synthetic_rooms import _build_ground_truth_scene
from src.reconstruction_modes import MODE_A_AUTOMATIC, attach_mode_metadata

CAPTURE_PROFILES: dict[str, dict[str, float]] = {
    "good": {
        "scale_sigma": 0.08,
        "aniso_sigma": 0.03,
        "yaw_skew_deg": 1.2,
        "miss_door_prob": 0.06,
        "fp_door_prob": 0.05,
        "miss_win_prob": 0.12,
        "misclass_prob": 0.08,
        "dup_prob": 0.08,
        "ghost_prob": 0.05,
        "leakage_prob": 0.05,
        "pos_noise_m": 0.07,
        "dim_noise_rel": 0.07,
    },
    "moderate": {
        "scale_sigma": 0.14,
        "aniso_sigma": 0.06,
        "yaw_skew_deg": 2.5,
        "miss_door_prob": 0.18,
        "fp_door_prob": 0.12,
        "miss_win_prob": 0.30,
        "misclass_prob": 0.18,
        "dup_prob": 0.18,
        "ghost_prob": 0.12,
        "leakage_prob": 0.14,
        "pos_noise_m": 0.13,
        "dim_noise_rel": 0.13,
    },
    "poor": {
        "scale_sigma": 0.22,
        "aniso_sigma": 0.10,
        "yaw_skew_deg": 4.5,
        "miss_door_prob": 0.35,
        "fp_door_prob": 0.22,
        "miss_win_prob": 0.50,
        "misclass_prob": 0.30,
        "dup_prob": 0.28,
        "ghost_prob": 0.22,
        "leakage_prob": 0.25,
        "pos_noise_m": 0.22,
        "dim_noise_rel": 0.20,
    },
}

_CONFUSION_MAP: dict[str, list[str]] = {
    "desk": ["table", "counter", "cabinet"],
    "table": ["desk", "counter"],
    "counter": ["cabinet", "desk"],
    "wardrobe": ["cabinet", "refrigerator"],
    "cabinet": ["wardrobe", "bookshelf"],
    "refrigerator": ["wardrobe", "cabinet"],
    "tv": ["monitor", "cabinet"],
    "sofa": ["bed", "chair"],
    "chair": ["sofa", "table"],
    "bed": ["sofa", "table"],
    "bookshelf": ["cabinet", "wardrobe"],
    "shelf": ["cabinet", "bookshelf"],
}


def _room_size_bucket(area_m2: float) -> str:
    if area_m2 < 15.0:
        return "small"
    if area_m2 < 32.0:
        return "medium"
    return "large"


def _apply_aniso_and_skew(
    manifest: dict[str, Any],
    sx: float,
    sy: float,
    sz: float,
    skew_rad: float,
) -> dict[str, Any]:
    out = deepcopy(manifest)
    c, s = math.cos(skew_rad), math.sin(skew_rad)

    def xform_xz(x: float, z: float) -> list[float]:
        xx, zz = x * sx, z * sz
        return [round(xx * c - zz * s, 4), round(xx * s + zz * c, 4)]

    out["floor"]["polygon_xz"] = [xform_xz(float(x), float(z)) for x, z in out["floor"]["polygon_xz"]]
    out["ceiling_height_m"] = round(max(1.2, float(out["ceiling_height_m"]) * sy), 4)
    out["scale_meters_per_unit"] = round(float(out["scale_meters_per_unit"]) * ((sx * sy * sz) ** (1.0 / 3.0)), 5)

    for w in out["walls"]:
        old_len = math.hypot(w["end_xz"][0] - w["start_xz"][0], w["end_xz"][1] - w["start_xz"][1])
        w["start_xz"] = xform_xz(float(w["start_xz"][0]), float(w["start_xz"][1]))
        w["end_xz"] = xform_xz(float(w["end_xz"][0]), float(w["end_xz"][1]))
        new_len = math.hypot(w["end_xz"][0] - w["start_xz"][0], w["end_xz"][1] - w["start_xz"][1])
        ratio = new_len / max(old_len, 1e-6)
        for op in w.get("openings", []):
            op["offset_m"] = round(float(op["offset_m"]) * ratio, 4)
            op["width_m"] = round(max(0.30, float(op["width_m"]) * ratio), 4)
            op["height_m"] = round(max(0.30, float(op["height_m"]) * sy), 4)
            if "sill_m" in op:
                op["sill_m"] = round(max(0.0, float(op["sill_m"]) * sy), 4)

    for p in out["props"]:
        nx, nz = xform_xz(float(p["center_xyz"][0]), float(p["center_xyz"][2]))
        ny = round(float(p["center_xyz"][1]) * sy, 4)
        p["center_xyz"] = [nx, ny, nz]
        p["size_whd"] = [
            round(max(0.08, float(p["size_whd"][0]) * sx), 4),
            round(max(0.08, float(p["size_whd"][1]) * sy), 4),
            round(max(0.08, float(p["size_whd"][2]) * sz), 4),
        ]
        p["yaw_deg"] = round(float(p.get("yaw_deg", 0.0)) + math.degrees(skew_rad), 2)
    return out


def _corrupt_scene_independently(
    gt_manifest: dict[str, Any],
    rng: np.random.Generator,
    capture_quality: str,
) -> tuple[dict[str, Any], list[str]]:
    """Inject realistic independent reconstruction failures."""
    prof = CAPTURE_PROFILES[capture_quality]
    flags: list[str] = []

    base_s = float(np.clip(rng.normal(1.0, prof["scale_sigma"]), 0.65, 1.45))
    sx = base_s * float(np.clip(rng.normal(1.0, prof["aniso_sigma"]), 0.80, 1.25))
    sy = base_s * float(np.clip(rng.normal(1.0, prof["aniso_sigma"] * 0.7), 0.82, 1.22))
    sz = base_s * float(np.clip(rng.normal(1.0, prof["aniso_sigma"]), 0.80, 1.25))
    skew_rad = math.radians(float(rng.normal(0.0, prof["yaw_skew_deg"])))

    pred = _apply_aniso_and_skew(gt_manifest, sx, sy, sz, skew_rad)
    pred["calibration_source"] = "statistical_fusion:multi_cue_consistent"
    if abs(sx / sz - 1.0) > 0.05:
        flags.append("anisotropic_depth_distortion")
    if abs(math.degrees(skew_rad)) > 1.5:
        flags.append("wall_angle_skew")

    # Opening failures: missing doors, missing/occluded windows, false-positive doors
    for w in pred["walls"]:
        kept = []
        for op in w.get("openings", []):
            if op["type"] == "door" and rng.random() < prof["miss_door_prob"]:
                flags.append("missing_door")
                continue
            if op["type"] == "window" and rng.random() < prof["miss_win_prob"]:
                flags.append("missing_or_occluded_window")
                continue
            kept.append(op)
        w["openings"] = kept

    # Possible false-positive door on a long bare wall
    if rng.random() < prof["fp_door_prob"]:
        for w in pred["walls"]:
            wlen = math.hypot(w["end_xz"][0] - w["start_xz"][0], w["end_xz"][1] - w["start_xz"][1])
            if not w.get("openings") and wlen >= 1.8:
                w["openings"].append({
                    "id": "Door_FP_01", "type": "door",
                    "offset_m": round(0.45 * (wlen - 0.80), 3),
                    "width_m": 0.80, "height_m": min(2.0, pred["ceiling_height_m"] - 0.15),
                    "sill_m": 0.0, "mechanism": "hinged", "hinge_side": "left",
                    "swing_direction": "inward", "initial_state": "closed",
                })
                flags.append("false_positive_door")
                break

    # Adjacent-room leakage or partial-coverage stretch on one bounding edge (rectangular only to keep valid simple poly)
    if len(pred["floor"]["polygon_xz"]) == 4 and rng.random() < prof["leakage_prob"]:
        sign = 1.0 if rng.random() < 0.65 else -1.0
        delta = float(rng.uniform(0.35, 0.95)) * sign
        xs = [p[0] for p in pred["floor"]["polygon_xz"]]
        max_x = max(xs)
        new_poly = []
        for x, z in pred["floor"]["polygon_xz"]:
            new_poly.append([round(x + delta, 4) if abs(x - max_x) < 0.1 else x, z])
        if Polygon(new_poly).is_valid and Polygon(new_poly).area > 1.5:
            pred["floor"]["polygon_xz"] = new_poly
            flags.append("adjacent_room_leakage" if sign > 0 else "partial_room_coverage")

    # Object perturbations: displacement, dimension error, misclassification, duplicates, mirror ghosts
    extra_props = []
    for p in pred["props"]:
        p["center_xyz"][0] = round(p["center_xyz"][0] + float(rng.normal(0.0, prof["pos_noise_m"])), 4)
        p["center_xyz"][2] = round(p["center_xyz"][2] + float(rng.normal(0.0, prof["pos_noise_m"])), 4)
        p["size_whd"] = [
            round(max(0.08, v * float(np.clip(rng.normal(1.0, prof["dim_noise_rel"]), 0.65, 1.45))), 4)
            for v in p["size_whd"]
        ]
        if rng.random() < prof["misclass_prob"]:
            alts = _CONFUSION_MAP.get(p["category"], [])
            if alts:
                p["category"] = str(rng.choice(alts))
                flags.append("misclassified_object")
        if rng.random() < prof["dup_prob"] and not extra_props:
            dup = deepcopy(p)
            dup["id"] = f"{p['id']}_dup"
            alts = _CONFUSION_MAP.get(p["category"], [p["category"]])
            dup["category"] = str(rng.choice(alts))
            dup["center_xyz"][0] = round(dup["center_xyz"][0] + float(rng.uniform(-0.08, 0.08)), 4)
            dup["center_xyz"][2] = round(dup["center_xyz"][2] + float(rng.uniform(-0.08, 0.08)), 4)
            extra_props.append(dup)
            flags.append("duplicate_furniture")

    if rng.random() < prof["ghost_prob"] and pred["props"]:
        xs = [pt[0] for pt in pred["floor"]["polygon_xz"]]
        zs = [pt[1] for pt in pred["floor"]["polygon_xz"]]
        extra_props.append({
            "id": "Ghost_Mirror_01", "category": "wardrobe",
            "center_xyz": [round(float(rng.uniform(min(xs), max(xs))), 3), 0.95, round(float(rng.uniform(min(zs), max(zs))), 3)],
            "size_whd": [0.75, 1.90, 0.14], "yaw_deg": 0.0, "elevation_m": 0.0,
        })
        flags.append("mirror_reflection_ghost")

    pred["props"].extend(extra_props)

    # Heuristic uncalibrated uncertainty interval (honestly labeled!)
    rel_u = max(0.08, prof["scale_sigma"])
    attach_mode_metadata(
        pred,
        mode=MODE_A_AUTOMATIC,
        scale_estimate={
            "status": "multi_cue_consistent" if capture_quality == "good" else "conflicting_cues_review_required",
            "confidence_level": "medium" if capture_quality == "good" else "low",
            "uncertainty_rel_1sigma": round(rel_u, 4),
            "scale_ci90_low": round(pred["scale_meters_per_unit"] * max(0.25, 1.0 - 1.645 * rel_u), 4),
            "scale_ci90_high": round(pred["scale_meters_per_unit"] * (1.0 + 1.645 * rel_u), 4),
            "interval_kind": "estimated_uncertainty_interval_uncalibrated",
            "limitations": ["Heuristic uncalibrated uncertainty interval; real-world scale requires physical calibration or sensor depth."],
        },
        split_role="synthetic",
    )
    pred["reconstruction_meta"]["true_scale_ratio_hidden_from_mode_a"] = round(base_s, 5)
    return pred, sorted(set(flags))


def generate_realistic_synthetic_splits(
    *,
    dev_count: int = 16,
    val_count: int = 20,
    held_out_count: int = 36,
    seed: int = 20261226,
    tape_noise_rel: float = 0.015,
) -> dict[str, list[dict[str, Any]]]:
    """Generate independent `development`, `validation`, and `held_out_synthetic` splits."""
    layouts = ["rectangular", "l_shaped", "open_plan", "irregular"]
    archetypes = ["bedroom", "kitchen", "office", "living", "shop", "empty", "windowless_shop"]
    qualities = ["good", "moderate", "poor"]
    splits: dict[str, list[dict[str, Any]]] = {}

    for split_idx, (split_name, n) in enumerate([
        ("development", dev_count),
        ("validation", val_count),
        ("held_out_synthetic", held_out_count),
    ]):
        rng = np.random.default_rng(seed + split_idx * 10007)
        items: list[dict[str, Any]] = []
        for i in range(n):
            layout = layouts[i % len(layouts)]
            archetype = archetypes[(i + split_idx) % len(archetypes)]
            quality = qualities[i % len(qualities)]
            gt_m, gt_spec = _build_ground_truth_scene(i + 1, layout, archetype, rng)
            gt_area = float(gt_spec["room"]["area_m2"])
            pred_a, flags = _corrupt_scene_independently(gt_m, rng, quality)

            # Build noisy user tape measurements (same imperfect pred_a used by Mode A/B/C!)
            gt_len = gt_spec["room"]["length_m"]
            pred_xs = [p[0] for p in pred_a["floor"]["polygon_xz"]]
            pred_zs = [p[1] for p in pred_a["floor"]["polygon_xz"]]
            pred_len = max(max(pred_xs) - min(pred_xs), max(pred_zs) - min(pred_zs))
            noisy_len = max(0.5, gt_len * float(np.clip(rng.normal(1.0, tape_noise_rel), 0.94, 1.06)))
            noisy_ceil = max(1.8, gt_spec["room"]["ceiling_height_m"] * float(np.clip(rng.normal(1.0, tape_noise_rel), 0.94, 1.06)))
            ref_len = {"id": "room_length", "kind": "room_length", "measured_m": round(noisy_len, 4), "current_m": round(pred_len, 4)}
            ref_ceil = {"id": "ceiling_height", "kind": "ceiling_height", "measured_m": round(noisy_ceil, 4), "current_m": round(pred_a["ceiling_height_m"], 4)}

            items.append({
                "scene_id": f"{split_name}_{gt_spec['scene_id']}",
                "split": split_name,
                "archetype": archetype,
                "layout": layout,
                "room_size_bucket": _room_size_bucket(gt_area),
                "capture_quality": quality,
                "error_flags": flags,
                "gt_manifest": gt_m,
                "ground_truth": gt_spec,
                "mode_a_pred": pred_a,
                "assisted_ref": ref_len,
                "precision_refs": [ref_len, ref_ceil],
            })
        splits[split_name] = items
    return splits

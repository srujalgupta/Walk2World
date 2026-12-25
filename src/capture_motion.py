"""Image-space overlap estimates for capture advice and adaptive sampling."""
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class Features:
    tiny: np.ndarray
    points: np.ndarray
    descriptors: np.ndarray | None
    diagonal: float


def describe(frame: np.ndarray) -> Features:
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    tiny = cv2.resize(gray, (64, 64), interpolation=cv2.INTER_AREA)
    keys, desc = cv2.ORB_create(nfeatures=600, fastThreshold=12).detectAndCompute(gray, None)
    return Features(tiny, np.float32([p.pt for p in keys]), desc, float(np.hypot(*gray.shape)))


def compare(a: Features, b: Features) -> dict:
    """Measure matched-feature movement. A planar fit cannot establish depth."""
    change = float(cv2.absdiff(a.tiny, b.tiny).mean())
    info = {"mean_change": round(change, 3), "matches": 0, "overlap": 0.,
            "displacement": None, "planar_inlier_fraction": None, "repeat": change < 3}
    if min(len(a.points), len(b.points)) < 8:
        return info
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(a.descriptors, b.descriptors, k=2)
    matches = [p for p,q in pairs if p.distance < .76*q.distance]
    info["matches"] = len(matches)
    if len(matches) < 8:
        return info
    x = np.float32([a.points[p.queryIdx] for p in matches])
    y = np.float32([b.points[p.trainIdx] for p in matches])
    _, mask = cv2.findHomography(x, y, cv2.RANSAC, 3., maxIters=500)
    if mask is None or mask.sum() < 6:
        return info
    keep = mask.ravel().astype(bool)
    displacement = float(np.median(np.linalg.norm(x[keep]-y[keep], axis=1))) / a.diagonal
    info.update(overlap=round(float(keep.sum())/len(a.points), 4),
                displacement=round(displacement, 5),
                planar_inlier_fraction=round(float(keep.mean()), 4),
                repeat=bool(change < 3 or (change < 9 and displacement < .004)))
    return info


def advice(pairs: list[dict]) -> tuple[dict, list[str]]:
    repeated = sum(p["repeat"] for p in pairs)
    weak = sum(p["overlap"] < .025 for p in pairs)
    planar = sum((p["planar_inlier_fraction"] or 0) > .9 and
                 (p["displacement"] or 0) > .03 for p in pairs)
    warnings = []
    if pairs:
        if repeated / len(pairs) > .3:
            warnings.append("Many views repeat. Walk along the perimeter and include new corners.")
        if weak / len(pairs) > .4:
            warnings.append("Weak feature overlap. Slow down, improve lighting and keep some textured objects in view.")
        if planar / len(pairs) > .6:
            warnings.append("Mostly planar motion. Include sideways steps and several object depths to improve parallax.")
    return {"pairs": len(pairs), "repeated_pairs": repeated, "weak_overlap_pairs": weak,
            "mostly_planar_pairs": planar}, warnings


def best_sequence(bins: list[list[dict]], *, hybrid=False) -> tuple[list[dict], int]:
    """Maximize quality and continuity across adjacent temporal bins.

    Each endpoint retains its best predecessor path. Skip bins containing
    only repeats, then remove revisits to near-identical earlier views.
    """
    paths = []
    rejected = 0
    for candidates in bins:
        if not candidates:
            continue
        if hybrid:
            # Keep at least 85% of the sharpest usable view in each temporal bin.
            usable = [c for c in candidates if 35 <= c["brightness"] <= 235] or candidates
            sharp = max(c["sharpness"] for c in usable)
            candidates = [c for c in usable if c["sharpness"] >= .85*sharp]
        peak = max(1., max(c["richness"] for c in candidates))
        next_paths = []
        for item in candidates:
            quality = item["richness"]/peak
            if not 35 <= item["brightness"] <= 235:
                quality *= .5
            if not paths:
                next_paths.append((quality, [dict(item, motion=None)]))
                continue
            options = []
            for score, path in paths:
                pair = compare(path[-1]["features"], item["features"])
                if pair["repeat"]:
                    continue
                continuity = min(1., pair["overlap"]/.12)
                motion = min(1., (pair["displacement"] or 0)/.05)
                bonus = .65*continuity + .15*motion - .6*(pair["overlap"] < .025)
                if hybrid:
                    # Image change is only a proxy for new content. Reward it with overlap.
                    bonus += .2 * continuity * min(1., pair["mean_change"]/30)
                options.append((score + quality + bonus, path + [dict(item, motion=pair)]))
            if options:
                next_paths.append(max(options, key=lambda p: p[0]))
            else:
                rejected += 1
        if next_paths:
            paths = next_paths
    selected = []
    if paths:
        for item in max(paths, key=lambda p: p[0])[1]:
            if any(cv2.absdiff(p["features"].tiny, item["features"].tiny).mean() < 3 for p in selected):
                rejected += 1
                continue
            if selected:
                item["motion"] = compare(selected[-1]["features"], item["features"])
                if item["motion"]["repeat"]:
                    rejected += 1
                    continue
            selected.append(item)
    return selected, rejected


def best_sequence_v2(
    bins: list[list[dict]],
    *,
    min_sharpness_ratio: float = 0.72,
    target_overlap: float = 0.14,
    novelty_weight: float = 0.30,
    exposure_weight: float = 0.20,
    sharpness_weight: float = 0.35,
    continuity_weight: float = 0.40,
) -> tuple[list[dict], int]:
    """Multi-objective keyframe selection v2 balancing sharpness, exposure, novelty & overlap.

    Improves on v1 `best_sequence` by keeping sharper candidates, explicitly
    penalizing near-identical repeats, rewarding translational baseline/parallax,
    and preserving temporal diversity across architectural transitions.
    """
    paths: list[tuple[float, list[dict]]] = []
    rejected = 0

    for candidates in bins:
        if not candidates:
            continue
        usable = [c for c in candidates if 32 <= c["brightness"] <= 238] or candidates
        max_sharp = max(1e-6, max(c["sharpness"] for c in usable))
        filtered = [c for c in usable if c["sharpness"] >= min_sharpness_ratio * max_sharp] or usable
        max_rich = max(1.0, max(c["richness"] for c in filtered))
        next_paths: list[tuple[float, list[dict]]] = []

        for item in filtered:
            sharp_n = min(1.0, item["sharpness"] / max_sharp)
            rich_n = min(1.0, item["richness"] / max_rich)
            b = float(item["brightness"])
            exp_n = 1.0 if 65 <= b <= 200 else max(0.25, 1.0 - min(abs(b - 65), abs(b - 200)) / 120.0)
            unary = sharpness_weight * (0.6 * sharp_n + 0.4 * rich_n) + exposure_weight * exp_n

            if not paths:
                next_paths.append((unary, [dict(item, motion=None)]))
                continue

            options = []
            for score, path in paths:
                pair = compare(path[-1]["features"], item["features"])
                if pair["repeat"]:
                    continue
                ov = float(pair["overlap"])
                disp = float(pair["displacement"] or 0.0)
                planar = float(pair["planar_inlier_fraction"] or 0.5)
                cont_n = min(1.0, ov / max(target_overlap, 0.05))
                # Reward moderate baseline displacement and non-planar parallax
                parallax_bonus = 0.25 * (1.0 - min(1.0, planar)) if disp >= 0.015 else 0.0
                novelty_n = min(1.0, disp / 0.08) + parallax_bonus
                weak_pen = 0.55 if ov < 0.025 else 0.0
                total = score + unary + continuity_weight * cont_n + novelty_weight * novelty_n - weak_pen
                options.append((total, path + [dict(item, motion=pair)]))
            if options:
                next_paths.append(max(options, key=lambda x: x[0]))
            else:
                rejected += 1
        if next_paths:
            paths = next_paths

    selected: list[dict] = []
    if paths:
        for item in max(paths, key=lambda p: p[0])[1]:
            if any(cv2.absdiff(p["features"].tiny, item["features"].tiny).mean() < 3.5 for p in selected):
                rejected += 1
                continue
            if selected:
                item["motion"] = compare(selected[-1]["features"], item["features"])
                if item["motion"]["repeat"]:
                    rejected += 1
                    continue
            selected.append(item)
    return selected, rejected

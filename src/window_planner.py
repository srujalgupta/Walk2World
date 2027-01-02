"""Adaptive video window planner for continuous multi-room walkthroughs (Engine V3.0 Alpha).

CPU-only, pure-metadata planner — does NOT open or decode locked video files.
Scores candidate frames from camera motion, viewpoint diversity, sharpness/blur,
repeated frames, scene changes, feature overlap, tracking confidence, rapid
rotation, doorway transitions, and camera pauses. Plans bounded overlapping
reconstruction windows respecting memory/time budgets and minimum independent
observations.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from typing import Any


@dataclass(frozen=True)
class WindowPlannerConfig:
    sample_stride: int = 1
    max_keyframes: int = 96
    window_size: int = 16
    min_window_size: int = 8
    target_overlap_frames: int = 5
    min_overlap_frames: int = 3
    max_memory_mb: float = 4096.0
    max_processing_s: float = 600.0
    min_independent_observations: int = 6
    blur_threshold: float = 60.0
    duplicate_motion_eps: float = 0.015
    pause_motion_eps: float = 0.04
    rapid_rotation_deg: float = 28.0
    scene_change_threshold: float = 0.68
    weak_overlap_threshold: float = 0.18
    exposure_jump_threshold: float = 0.35
    est_mb_per_frame_vggt: float = 195.0
    est_base_vram_mb: float = 4800.0
    est_s_per_window_gpu: float = 52.0
    est_s_per_window_cpu: float = 11.5


def _score_frame(meta: dict[str, Any], cfg: WindowPlannerConfig) -> dict[str, Any]:
    """Classify and score a single candidate frame without mutating input."""
    sharpness = float(meta.get("sharpness", 200.0))
    motion = float(meta.get("motion", 0.25))
    rot_deg = float(meta.get("rotation_deg", 5.0))
    feat_ov = float(meta.get("feature_overlap_prev", 0.55))
    track_conf = float(meta.get("tracking_confidence", 0.80))
    scene_change = float(meta.get("scene_change", 0.0))
    exposure_delta = float(meta.get("exposure_delta", 0.0))
    tex_strength = float(meta.get("texture_strength", 0.65))
    mirror_frac = float(meta.get("mirror_fraction", 0.0))
    doorway_score = float(meta.get("doorway_transition_score", 0.0))
    is_cut = bool(meta.get("is_discontinuity", False))

    flags: list[str] = []
    if sharpness < cfg.blur_threshold:
        flags.append("blurry")
    if motion < cfg.duplicate_motion_eps and rot_deg < 1.5 and not is_cut:
        flags.append("repeated_frame")
    elif motion < cfg.pause_motion_eps and rot_deg < 4.0:
        flags.append("camera_pause")
    if rot_deg >= cfg.rapid_rotation_deg:
        flags.append("rapid_rotation")
    if scene_change >= cfg.scene_change_threshold or is_cut:
        flags.append("scene_change")
    if feat_ov < cfg.weak_overlap_threshold:
        flags.append("weak_overlap")
    if exposure_delta >= cfg.exposure_jump_threshold:
        flags.append("exposure_jump")
    if tex_strength < 0.22:
        flags.append("weak_texture")
    if mirror_frac >= 0.30:
        flags.append("mirror_dominant")
    if doorway_score >= 0.55:
        flags.append("doorway_transition")

    # Utility score favoring sharp, diverse, well-tracked non-redundant frames.
    sharp_norm = min(1.0, max(0.0, sharpness / max(1.0, cfg.blur_threshold * 3.0)))
    motion_norm = min(1.0, motion / 0.35)
    div_bonus = 0.22 if "doorway_transition" in flags else 0.0
    rot_pen = 0.20 if "rapid_rotation" in flags else 0.0
    blur_pen = 0.45 if "blurry" in flags else 0.0
    exp_pen = 0.18 if "exposure_jump" in flags else 0.0
    mirror_pen = 0.12 if "mirror_dominant" in flags else 0.0
    tex_pen = 0.10 if "weak_texture" in flags else 0.0
    raw_score = (
        0.30 * sharp_norm
        + 0.22 * track_conf
        + 0.20 * min(1.0, feat_ov / 0.65)
        + 0.16 * motion_norm
        + 0.12 * tex_strength
        + div_bonus
        - rot_pen - blur_pen - exp_pen - mirror_pen - tex_pen
    )
    score = max(0.0, min(1.0, raw_score))
    return {
        "frame_idx": int(meta.get("frame_idx", 0)),
        "timestamp_s": round(float(meta.get("timestamp_s", 0.0)), 3),
        "score": round(score, 4),
        "flags": flags,
        "feature_overlap_prev": round(feat_ov, 4),
        "tracking_confidence": round(track_conf, 4),
        "is_doorway": "doorway_transition" in flags,
        "is_cut": is_cut or ("scene_change" in flags and feat_ov < 0.08),
    }


def select_adaptive_keyframes(
    frames_meta: list[dict[str, Any]],
    config: WindowPlannerConfig | None = None,
) -> dict[str, Any]:
    """Select diverse, non-redundant keyframes while preserving doorway/revisit bridges."""
    cfg = config or WindowPlannerConfig()
    if not frames_meta:
        return {"selected": [], "dropped": [], "diagnostics": {"input_count": 0, "selected_count": 0, "warnings": ["empty_input"]}}

    sampled = frames_meta[:: max(1, cfg.sample_stride)]
    scored = [_score_frame(m, cfg) for m in sampled]
    selected: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    warnings: list[str] = []

    for i, item in enumerate(scored):
        must_keep = (
            i == 0
            or i == len(scored) - 1
            or item["is_cut"]
            or (item["is_doorway"] and "blurry" not in item["flags"])
        )
        # Drop exact repeated/paused duplicates unless mandatory bridge frame
        if not must_keep and "repeated_frame" in item["flags"]:
            dropped.append({"frame_idx": item["frame_idx"], "reason": "repeated_frame"})
            continue
        if not must_keep and "camera_pause" in item["flags"] and selected and (item["timestamp_s"] - selected[-1]["timestamp_s"]) < 0.8:
            dropped.append({"frame_idx": item["frame_idx"], "reason": "camera_pause_redundant"})
            continue
        if not must_keep and "blurry" in item["flags"] and item["feature_overlap_prev"] >= cfg.weak_overlap_threshold:
            dropped.append({"frame_idx": item["frame_idx"], "reason": "blurry_low_value"})
            continue
        selected.append(item)

    # Budget cap preserving mandatory doorway/cut/endpoints
    if len(selected) > cfg.max_keyframes:
        mandatory = {
            selected[0]["frame_idx"],
            selected[-1]["frame_idx"],
            *(s["frame_idx"] for s in selected if s["is_cut"] or s["is_doorway"]),
        }
        keep_idx = set(mandatory)
        if len(keep_idx) > cfg.max_keyframes:
            # Keep endpoints + highest-scoring mandatory frames
            top_m = sorted(
                [s for s in selected if s["frame_idx"] in mandatory],
                key=lambda x: (x["frame_idx"] in (selected[0]["frame_idx"], selected[-1]["frame_idx"]), x["score"]),
                reverse=True,
            )[: cfg.max_keyframes]
            keep_idx = {s["frame_idx"] for s in top_m}
        else:
            rem = [s for s in selected if s["frame_idx"] not in keep_idx]
            rem.sort(key=lambda x: x["score"], reverse=True)
            for s in rem[: max(0, cfg.max_keyframes - len(keep_idx))]:
                keep_idx.add(s["frame_idx"])
        new_sel = []
        for s in selected:
            if s["frame_idx"] in keep_idx:
                new_sel.append(s)
            else:
                dropped.append({"frame_idx": s["frame_idx"], "reason": "max_keyframes_budget"})
        selected = new_sel

    flag_counts: dict[str, int] = {}
    for s in scored:
        for fl in s["flags"]:
            flag_counts[fl] = flag_counts.get(fl, 0) + 1

    if len(selected) < cfg.min_independent_observations:
        warnings.append("insufficient_independent_observations")
    if flag_counts.get("weak_texture", 0) > max(2, len(scored) // 3):
        warnings.append("predominantly_weakly_textured")
    if flag_counts.get("mirror_dominant", 0) > 0:
        warnings.append("mirror_observations_present")
    if flag_counts.get("exposure_jump", 0) > 0:
        warnings.append("exposure_changes_detected")
    if flag_counts.get("camera_pause", 0) + flag_counts.get("repeated_frame", 0) > max(2, int(0.6 * len(scored))):
        warnings.append("nearly_stationary_capture")

    return {
        "selected": selected,
        "dropped": dropped,
        "diagnostics": {
            "input_count": len(frames_meta),
            "sampled_count": len(sampled),
            "selected_count": len(selected),
            "dropped_count": len(dropped),
            "flag_counts": flag_counts,
            "warnings": warnings,
        },
    }


def plan_reconstruction_windows(
    frames_meta: list[dict[str, Any]],
    config: WindowPlannerConfig | None = None,
) -> dict[str, Any]:
    """Dry-run adaptive window planner producing windows, overlap graph & resource estimates."""
    cfg = config or WindowPlannerConfig()
    sel_res = select_adaptive_keyframes(frames_meta, cfg)
    selected = sel_res["selected"]
    if not selected:
        return {
            "schema_version": "w2w_window_plan_v3_alpha",
            "config": asdict(cfg),
            "selection": sel_res,
            "windows": [],
            "overlap_graph": [],
            "segments": [],
            "estimates": {"peak_vram_mb": 0.0, "est_gpu_s": 0.0, "est_cpu_s": 0.0, "fits_budget": True},
        }

    # Split into continuous segments at hard cuts / scene discontinuities
    segments: list[list[dict[str, Any]]] = [[selected[0]]]
    for item in selected[1:]:
        if item["is_cut"]:
            segments.append([item])
        else:
            segments[-1].append(item)

    windows: list[dict[str, Any]] = []
    overlap_graph: list[dict[str, Any]] = []
    max_win_frames = max(cfg.min_window_size, min(cfg.window_size, int(cfg.max_memory_mb // max(1.0, cfg.est_mb_per_frame_vggt)) or cfg.window_size))
    effective_win = min(cfg.window_size, max(cfg.min_window_size, max_win_frames))
    # Cap window count against processing time budget softly with explicit warning
    est_per_win = cfg.est_s_per_window_cpu
    budget_warnings: list[str] = list(sel_res["diagnostics"]["warnings"])

    for seg_idx, seg in enumerate(segments):
        if len(seg) <= effective_win:
            windows.append({
                "window_id": f"win_{len(windows):03d}",
                "segment_idx": seg_idx,
                "frame_indices": [s["frame_idx"] for s in seg],
                "start_frame": seg[0]["frame_idx"],
                "end_frame": seg[-1]["frame_idx"],
                "start_s": seg[0]["timestamp_s"],
                "end_s": seg[-1]["timestamp_s"],
                "frame_count": len(seg),
                "has_doorway": any(s["is_doorway"] for s in seg),
                "mean_confidence": round(sum(s["tracking_confidence"] for s in seg) / len(seg), 4),
                "mean_score": round(sum(s["score"] for s in seg) / len(seg), 4),
                "sufficient_observations": len(seg) >= cfg.min_independent_observations,
            })
            continue

        stride = max(1, effective_win - max(cfg.min_overlap_frames, cfg.target_overlap_frames))
        pos = 0
        seg_wids: list[int] = []
        while pos < len(seg):
            end = min(len(seg), pos + effective_win)
            sub = seg[pos:end]
            # Avoid creating a tiny trailing redundant window — merge back if possible
            if end == len(seg) and seg_wids and len(sub) < max(cfg.min_window_size, cfg.min_overlap_frames + 2):
                prev_w = windows[seg_wids[-1]]
                merged_idx = list(dict.fromkeys([*prev_w["frame_indices"], *[s["frame_idx"] for s in sub]]))
                prev_w["frame_indices"] = merged_idx
                prev_w["end_frame"] = merged_idx[-1]
                prev_w["end_s"] = sub[-1]["timestamp_s"]
                prev_w["frame_count"] = len(merged_idx)
                prev_w["has_doorway"] = prev_w["has_doorway"] or any(s["is_doorway"] for s in sub)
                break
            wid_idx = len(windows)
            wid = f"win_{wid_idx:03d}"
            windows.append({
                "window_id": wid,
                "segment_idx": seg_idx,
                "frame_indices": [s["frame_idx"] for s in sub],
                "start_frame": sub[0]["frame_idx"],
                "end_frame": sub[-1]["frame_idx"],
                "start_s": sub[0]["timestamp_s"],
                "end_s": sub[-1]["timestamp_s"],
                "frame_count": len(sub),
                "has_doorway": any(s["is_doorway"] for s in sub),
                "mean_confidence": round(sum(s["tracking_confidence"] for s in sub) / len(sub), 4),
                "mean_score": round(sum(s["score"] for s in sub) / len(sub), 4),
                "sufficient_observations": len(sub) >= cfg.min_independent_observations,
            })
            if seg_wids:
                prev_w = windows[seg_wids[-1]]
                shared = sorted(set(prev_w["frame_indices"]).intersection(sub_i["frame_idx"] for sub_i in sub))
                overlap_graph.append({
                    "from_window": prev_w["window_id"],
                    "to_window": wid,
                    "edge_type": "sequential_overlap",
                    "shared_frames": shared,
                    "shared_count": len(shared),
                    "overlap_ratio": round(len(shared) / max(1, min(prev_w["frame_count"], len(sub))), 4),
                    "sufficient_overlap": len(shared) >= cfg.min_overlap_frames,
                })
            seg_wids.append(wid_idx)
            if end >= len(seg):
                break
            pos += stride

    # Detect revisit / scene-descriptor candidate edges across non-adjacent windows
    meta_by_idx = {int(m.get("frame_idx", i)): m for i, m in enumerate(frames_meta)}
    for i in range(len(windows)):
        room_tags_i = {str(meta_by_idx[fi].get("room_hint")) for fi in windows[i]["frame_indices"] if fi in meta_by_idx and meta_by_idx[fi].get("room_hint")}
        for j in range(i + 2, len(windows)):
            room_tags_j = {str(meta_by_idx[fi].get("room_hint")) for fi in windows[j]["frame_indices"] if fi in meta_by_idx and meta_by_idx[fi].get("room_hint")}
            if room_tags_i and room_tags_i.intersection(room_tags_j):
                overlap_graph.append({
                    "from_window": windows[i]["window_id"],
                    "to_window": windows[j]["window_id"],
                    "edge_type": "revisit_candidate",
                    "shared_frames": [],
                    "shared_count": 0,
                    "overlap_ratio": 0.0,
                    "sufficient_overlap": False,
                    "shared_hints": sorted(room_tags_i.intersection(room_tags_j)),
                })

    max_f = max(w["frame_count"] for w in windows)
    est_cpu_ram_mb = round(420.0 + max_f * cfg.est_mb_per_frame_vggt, 1)
    est_gpu_vram_mb = round(cfg.est_base_vram_mb + max_f * 240.0, 1)
    est_gpu_s = round(len(windows) * cfg.est_s_per_window_gpu, 1)
    est_cpu_s = round(len(windows) * est_per_win, 1)
    fits_budget = (est_cpu_ram_mb <= cfg.max_memory_mb) and (est_cpu_s <= cfg.max_processing_s)
    if est_cpu_ram_mb > cfg.max_memory_mb:
        budget_warnings.append("estimated_memory_exceeds_budget")
    if est_cpu_s > cfg.max_processing_s:
        budget_warnings.append("estimated_time_exceeds_budget")
    if len(segments) > 1:
        budget_warnings.append(f"discontinuous_segments:{len(segments)}")

    return {
        "schema_version": "w2w_window_plan_v3_alpha",
        "config": asdict(cfg),
        "selection": sel_res,
        "windows": windows,
        "overlap_graph": overlap_graph,
        "segments": [
            {"segment_idx": si, "frame_count": len(seg), "start_frame": seg[0]["frame_idx"], "end_frame": seg[-1]["frame_idx"]}
            for si, seg in enumerate(segments)
        ],
        "estimates": {
            "window_count": len(windows),
            "segment_count": len(segments),
            "max_frames_per_window": max_f,
            "est_cpu_ram_mb": est_cpu_ram_mb,
            "est_peak_vram_mb": est_gpu_vram_mb,
            "est_gpu_s": est_gpu_s,
            "est_cpu_s": est_cpu_s,
            "fits_budget": fits_budget,
        },
        "warnings": budget_warnings,
    }


def make_synthetic_walkthrough_metadata(
    scenario: str,
    *,
    num_frames: int = 90,
    fps: float = 1.0,
) -> list[dict[str, Any]]:
    """Generate deterministic synthetic frame metadata streams for dry-run testing."""
    frames: list[dict[str, Any]] = []
    for i in range(num_frames):
        t = i / max(0.1, fps)
        m: dict[str, Any] = {
            "frame_idx": i,
            "timestamp_s": round(t, 3),
            "sharpness": 320.0 + 40.0 * math.sin(i * 0.4),
            "motion": 0.22 + 0.05 * math.cos(i * 0.3),
            "rotation_deg": 6.0 + 3.0 * abs(math.sin(i * 0.25)),
            "feature_overlap_prev": 0.58,
            "tracking_confidence": 0.86,
            "scene_change": 0.10,
            "exposure_delta": 0.03,
            "texture_strength": 0.70,
            "mirror_fraction": 0.0,
            "doorway_transition_score": 0.0,
            "is_discontinuity": False,
        }
        if scenario == "short":
            pass
        elif scenario == "long_continuous":
            if i % 22 == 15:
                m["doorway_transition_score"] = 0.82
        elif scenario == "interrupted":
            if i == num_frames // 2:
                m["is_discontinuity"] = True
                m["feature_overlap_prev"] = 0.01
                m["scene_change"] = 0.95
        elif scenario == "revisited":
            phase = i // max(1, num_frames // 3)
            m["room_hint"] = "room_a" if phase in (0, 2) else "room_b"
            if i in (num_frames // 3, (2 * num_frames) // 3):
                m["doorway_transition_score"] = 0.85
        elif scenario == "narrow_corridor":
            m["texture_strength"] = 0.20
            m["feature_overlap_prev"] = 0.34
            m["motion"] = 0.30
        elif scenario == "fast_motion":
            if i % 4 == 2:
                m["sharpness"] = 35.0
                m["rotation_deg"] = 38.0
                m["feature_overlap_prev"] = 0.14
        elif scenario == "nearly_stationary":
            m["motion"] = 0.008 if i % 5 != 0 else 0.03
            m["rotation_deg"] = 0.5
        elif scenario == "weak_texture_mirror_exposure":
            m["texture_strength"] = 0.15
            if i % 10 == 4:
                m["mirror_fraction"] = 0.42
            if i % 12 == 7:
                m["exposure_delta"] = 0.52
        frames.append(m)
    return frames


# =====================================================================
# Engine V3.0 Alpha 2 — Exact Window Coverage Math & Schedule Validation
# =====================================================================


def exact_max_unique_frames(num_windows: int, window_size: int, overlap: int) -> int:
    """Exact maximum unique frames covered by ``N`` windows of size ``W`` and overlap ``O``.

    Formula: ``W + (N - 1) * (W - O)`` for ``N >= 1`` and ``0 <= O < W``.
    """
    if num_windows <= 0:
        return 0
    if window_size <= 0 or overlap < 0 or overlap >= window_size:
        raise ValueError(f"Invalid window_size={window_size}, overlap={overlap}; require 0 <= O < W.")
    return int(window_size + (num_windows - 1) * (window_size - overlap))


def exact_min_windows_for_frames(unique_frames: int, window_size: int, overlap: int) -> int:
    """Exact minimum windows required to cover ``unique_frames`` with size ``W`` and overlap ``O``."""
    if unique_frames <= 0:
        return 0
    if window_size <= 0 or overlap < 0 or overlap >= window_size:
        raise ValueError(f"Invalid window_size={window_size}, overlap={overlap}; require 0 <= O < W.")
    if unique_frames <= window_size:
        return 1
    stride = window_size - overlap
    return int(1 + math.ceil((unique_frames - window_size) / stride))


def build_exact_frame_schedule(
    frame_ids: list[int | str],
    *,
    window_size: int = 16,
    overlap: int = 5,
    adaptive_extra_overlap_at: set[int] | None = None,
    min_overlap: int = 3,
    merge_tiny_tail: bool = False,
) -> dict[str, Any]:
    """Build a verified overlapping schedule covering every frame in ``frame_ids``.

    Never silently drops final frames and explicitly reports partial final windows,
    exact repeated contextual frames, and per-pair overlap counts.
    """
    if window_size <= 0 or overlap < 0 or overlap >= window_size:
        raise ValueError(f"Invalid window_size={window_size}, overlap={overlap}; require 0 <= O < W.")
    if len(frame_ids) != len(set(frame_ids)):
        raise ValueError("Input frame_ids must be unique (deduplicate before scheduling).")
    n = len(frame_ids)
    if n == 0:
        return {"windows": [], "overlap_edges": [], "unique_frames": 0, "total_contextual_frames": 0, "repeated_frames": 0}

    if n <= window_size:
        w = {
            "window_id": "window_000",
            "window_idx": 0,
            "start_pos": 0,
            "end_pos": n - 1,
            "frame_ids": list(frame_ids),
            "frame_count": n,
            "is_partial_final": n < window_size,
            "overlap_with_prev": 0,
        }
        return {
            "window_size": window_size,
            "target_overlap": overlap,
            "windows": [w],
            "overlap_edges": [],
            "unique_frames": n,
            "total_contextual_frames": n,
            "repeated_frames": 0,
            "theoretical_max_unique": exact_max_unique_frames(1, window_size, overlap),
            "theoretical_min_windows": 1,
        }

    extra_at = adaptive_extra_overlap_at or set()
    windows: list[dict[str, Any]] = []
    pos = 0
    while pos < n:
        end = min(n, pos + window_size)
        sub = list(frame_ids[pos:end])
        is_final = end >= n
        if merge_tiny_tail and is_final and windows and len(sub) < min_overlap + 2:
            prev = windows[-1]
            merged = list(dict.fromkeys([*prev["frame_ids"], *sub]))
            prev["frame_ids"] = merged
            prev["end_pos"] = end - 1
            prev["frame_count"] = len(merged)
            prev["is_partial_final"] = False
            prev["merged_tiny_tail"] = True
            break
        ov_prev = 0 if not windows else len(set(windows[-1]["frame_ids"]).intersection(sub))
        # Ensure final partial window pulls back start_pos slightly if overlap dipped below min_overlap
        if is_final and windows and ov_prev < min_overlap and n >= window_size:
            adj_start = max(windows[-1]["start_pos"] + 1, end - window_size)
            sub = list(frame_ids[adj_start:end])
            pos = adj_start
            ov_prev = len(set(windows[-1]["frame_ids"]).intersection(sub))
        windows.append({
            "window_id": f"window_{len(windows):03d}",
            "window_idx": len(windows),
            "start_pos": pos,
            "end_pos": end - 1,
            "frame_ids": sub,
            "frame_count": len(sub),
            "is_partial_final": bool(is_final and len(sub) < window_size),
            "overlap_with_prev": ov_prev,
        })
        if is_final:
            break
        local_ov = overlap + (1 if any(p in extra_at for p in range(pos, end)) else 0)
        local_ov = min(window_size - 2, max(min_overlap, local_ov))
        pos = max(pos + 1, end - local_ov)

    overlap_edges = []
    for i in range(1, len(windows)):
        wa, wb = windows[i - 1], windows[i]
        shared = [fid for fid in wb["frame_ids"] if fid in set(wa["frame_ids"])]
        overlap_edges.append({
            "from_window": wa["window_id"],
            "to_window": wb["window_id"],
            "shared_count": len(shared),
            "shared_frame_ids": shared,
            "meets_min_overlap": len(shared) >= min_overlap,
        })

    total_ctx = sum(w["frame_count"] for w in windows)
    covered = set(fid for w in windows for fid in w["frame_ids"])
    return {
        "window_size": window_size,
        "target_overlap": overlap,
        "windows": windows,
        "overlap_edges": overlap_edges,
        "unique_frames": len(covered),
        "total_contextual_frames": total_ctx,
        "repeated_frames": total_ctx - len(covered),
        "theoretical_max_unique": exact_max_unique_frames(len(windows), window_size, overlap),
        "theoretical_min_windows": exact_min_windows_for_frames(n, window_size, overlap),
    }


def validate_window_coverage(
    expected_frame_ids: list[int | str],
    schedule: dict[str, Any],
    *,
    min_overlap: int = 3,
) -> dict[str, Any]:
    """Verify complete frame coverage, zero accidental intra-window duplicates & valid overlaps."""
    expected_set = set(expected_frame_ids)
    seen_all: set[Any] = set()
    intra_dupes: list[str] = []
    order_issues: list[str] = []
    pos_map = {fid: i for i, fid in enumerate(expected_frame_ids)}

    for w in schedule.get("windows") or []:
        fids = w["frame_ids"]
        if len(fids) != len(set(fids)):
            intra_dupes.append(w["window_id"])
        idxs = [pos_map[f] for f in fids if f in pos_map]
        if idxs != sorted(idxs):
            order_issues.append(w["window_id"])
        seen_all.update(fids)

    missing = [f for f in expected_frame_ids if f not in seen_all]
    extra = sorted(str(f) for f in seen_all - expected_set)
    bad_overlaps = [e for e in schedule.get("overlap_edges") or [] if e["shared_count"] < min_overlap]
    valid = (not missing) and (not extra) and (not intra_dupes) and (not order_issues) and (not bad_overlaps)
    return {
        "valid": bool(valid),
        "expected_unique": len(expected_frame_ids),
        "covered_unique": len(seen_all & expected_set),
        "window_count": len(schedule.get("windows") or []),
        "repeated_frames": int(schedule.get("repeated_frames", 0)),
        "missing_frames": missing,
        "extra_frames": extra,
        "intra_window_duplicates": intra_dupes,
        "order_issues": order_issues,
        "low_overlap_edges": bad_overlaps,
    }

"""Pre-flight video quality checker and sharpest-bin keyframe sampler."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from src.artifact_io import atomic_bytes, atomic_json, file_digest
from src.capture_motion import advice, best_sequence, compare, describe
from typing import Any

import cv2
import numpy as np

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm"}
FRAME_BUDGETS = {"light": 8, "balanced": 16, "detail": 24, "hybrid": 16}


def find_latest_video(video_dir: str | Path, preferred_name: str = "room_01.mp4") -> Path:
    """Locate preferred test video or fallback to the newest supported video in folder."""
    folder = Path(video_dir)
    if not folder.exists():
        raise FileNotFoundError(f"Video directory does not exist: {folder}")

    preferred = folder / preferred_name
    if preferred.is_file():
        return preferred

    candidates = [
        p for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS
    ]
    if not candidates:
        raise FileNotFoundError(f"No video files ({sorted(VIDEO_EXTENSIONS)}) found in {folder}")

    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


def _normalize_frame_for_analysis(frame_bgr: np.ndarray, target_max_side: int = 640) -> np.ndarray:
    """Downscale large frames to a standardized resolution so sharpness metrics are resolution-invariant."""
    h, w = frame_bgr.shape[:2]
    largest = max(h, w)
    if largest <= target_max_side:
        return frame_bgr
    scale = target_max_side / float(largest)
    new_w = max(2, int(round(w * scale)))
    new_h = max(2, int(round(h * scale)))
    return cv2.resize(frame_bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)


def _frame_metrics(frame_bgr: np.ndarray) -> tuple[float, float]:
    """Return (mean_brightness_0_255, laplacian_sharpness_variance) normalized to standardized resolution."""
    norm_frame = _normalize_frame_for_analysis(frame_bgr)
    gray = cv2.cvtColor(norm_frame, cv2.COLOR_BGR2GRAY)
    brightness = float(np.mean(gray))
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    return brightness, sharpness


def _frame_visual_richness(frame_bgr: np.ndarray) -> float:
    """Score (sharpness * spatial_detail_spread) to avoid blank-wall/close-up door frames."""
    norm_frame = _normalize_frame_for_analysis(frame_bgr)
    gray = cv2.cvtColor(norm_frame, cv2.COLOR_BGR2GRAY)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    h, w = gray.shape
    # Check across a 3x3 spatial grid that edges/contrast appear across multiple regions (not flat close-up)
    active_cells = 0
    for r in range(3):
        for c in range(3):
            patch = gray[r * h // 3:(r + 1) * h // 3, c * w // 3:(c + 1) * w // 3]
            if patch.size > 0 and float(np.std(patch)) >= 14.0:
                active_cells += 1
    spread_weight = 0.25 + 0.75 * (active_cells / 9.0)
    return sharpness * spread_weight


def _read_sampled_frames(cap: cv2.VideoCapture, sorted_indices: list[int],
                         max_side: int | None = None) -> dict[int, np.ndarray]:
    """Decode sampled frame indices in order using fast sequential grab/retrieve when practical."""
    frames: dict[int, np.ndarray] = {}
    if not sorted_indices:
        return frames
    unique_sorted = sorted(set(int(i) for i in sorted_indices if int(i) >= 0))
    if not unique_sorted:
        return frames

    max_idx = unique_sorted[-1]
    if max_idx <= 4500:
        targets = set(unique_sorted)
        pos = 0
        while pos <= max_idx:
            if pos in targets:
                ok, frame = cap.read()
                if not ok:
                    break
                if frame is not None:
                    frames[pos] = _resize_max_side(frame, max_side) if max_side else frame
            elif not cap.grab():
                break
            pos += 1
        if len(frames) == len(unique_sorted):
            return frames

    for idx in unique_sorted:
        if idx in frames:
            continue
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, frame = cap.read()
        if ok and frame is not None:
            frames[idx] = _resize_max_side(frame, max_side) if max_side else frame
    return frames


def check_video_quality(
    video_path: str | Path,
    sample_count: int = 24,
    min_duration_s: float = 8.0,
    max_duration_s: float = 120.0,
    min_sharpness: float = 55.0,
    min_brightness: float = 35.0,
    max_brightness: float = 235.0,
) -> dict[str, Any]:
    """Run fast quality gate checks on a walkthrough video before GPU inference."""
    path = Path(video_path)
    if not path.is_file():
        raise FileNotFoundError(f"Video file not found: {path}")

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"OpenCV could not open video: {path}")

    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        duration_s = (total_frames / fps) if fps > 0 else 0.0

        indices = np.linspace(0, max(total_frames - 1, 0), min(sample_count, max(total_frames, 1)), dtype=int)
        brightness_vals: list[float] = []
        sharpness_vals: list[float] = []
        sampled = _read_sampled_frames(cap, [int(i) for i in indices], max_side=640)
        previous, pairs = None, []
        for idx in indices:
            frame = sampled.get(int(idx))
            if frame is None:
                continue
            b, s = _frame_metrics(frame)
            brightness_vals.append(b)
            sharpness_vals.append(s)
            current = describe(frame)
            if previous is not None:
                pairs.append(compare(previous, current))
            previous = current
    finally:
        cap.release()

    if not sharpness_vals:
        raise RuntimeError(f"No readable frames extracted from {path}")

    mean_brightness = float(np.mean(brightness_vals))
    median_sharpness = float(np.median(sharpness_vals))
    blurry_fraction = float(np.mean([s < min_sharpness for s in sharpness_vals]))

    errors: list[str] = []
    motion, warnings = advice(pairs)

    if duration_s < min_duration_s:
        errors.append(f"Video too short ({duration_s:.1f}s < {min_duration_s:.0f}s). Walk slowly for 20-45s.")
    elif duration_s > max_duration_s:
        warnings.append(f"Video is long ({duration_s:.1f}s). Only sampled keyframes will be processed.")

    if mean_brightness < min_brightness:
        errors.append(f"Video is too dark (brightness {mean_brightness:.1f}/255). Turn on room lights.")
    elif mean_brightness > max_brightness:
        warnings.append(f"Video may be overexposed (brightness {mean_brightness:.1f}/255).")

    if blurry_fraction > 0.60:
        errors.append(
            f"{blurry_fraction * 100:.0f}% of sampled frames are blurry "
            f"(median sharpness {median_sharpness:.1f} < {min_sharpness:.0f}). Pan slower."
        )
    elif blurry_fraction > 0.30:
        warnings.append(
            f"{blurry_fraction * 100:.0f}% of sampled frames show motion blur "
            f"(sharpest-bin sampling will filter them)."
        )

    if min(width, height) < 480:
        warnings.append(f"Low resolution ({width}x{height}); 1080p recommended.")

    return {
        "video_path": str(path),
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "width": width,
            "height": height,
            "fps": round(fps, 2),
            "total_frames": total_frames,
            "duration_s": round(duration_s, 2),
            "mean_brightness": round(mean_brightness, 2),
            "median_sharpness": round(median_sharpness, 2),
            "blurry_fraction": round(blurry_fraction, 3),
            "motion": motion,
        },
    }


def _resize_max_side(frame_bgr: np.ndarray, max_side: int) -> np.ndarray:
    h, w = frame_bgr.shape[:2]
    largest = max(h, w)
    if largest <= max_side:
        return frame_bgr
    scale = max_side / float(largest)
    new_w = max(2, int(round(w * scale)))
    new_h = max(2, int(round(h * scale)))
    return cv2.resize(frame_bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)


def extract_sharp_keyframes(
    video_path: str | Path,
    output_dir: str | Path,
    num_keyframes: int = 16,
    max_side: int = 1024,
    candidates_per_bin: int = 5,
    *,
    preset: str | None = None,
) -> list[Path]:
    """Sample temporal bins. An optional adaptive preset caps distinct views."""
    if min(num_keyframes, max_side, candidates_per_bin) < 1:
        raise ValueError("Frame count, dimensions and probe count must be positive")
    if preset is not None:
        if preset not in FRAME_BUDGETS:
            raise ValueError("Unknown frame budget")
        num_keyframes = FRAME_BUDGETS[preset]
    path = Path(video_path)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    meta_json = out_dir / "keyframes_meta.json"
    if preset and (meta_json.exists() or any(out_dir.glob("frame_*.jpg"))):
        raise FileExistsError("Use a fresh adaptive keyframe directory")

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"OpenCV could not open video: {path}")

    saved_paths: list[Path] = []
    meta_records: list[dict[str, Any]] = []
    try:
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if total_frames <= 0:
            raise RuntimeError(f"Video reports zero frames: {path}")

        actual_bins = min(num_keyframes, total_frames)
        bin_edges = np.linspace(0, total_frames, actual_bins + 1, dtype=int)
        bin_probes: list[np.ndarray] = []
        all_probes: list[int] = []
        for bin_idx in range(actual_bins):
            start_f = int(bin_edges[bin_idx])
            end_f = max(start_f + 1, int(bin_edges[bin_idx + 1]))
            probes = np.unique(
                np.linspace(start_f, end_f - 1, min(candidates_per_bin, end_f - start_f), dtype=int)
            )
            bin_probes.append(probes)
            all_probes.extend(int(i) for i in probes)

        sampled_frames = _read_sampled_frames(cap, all_probes, max_side=640 if preset else None)
        candidate_bins = []
        # Store (frame_idx, frame, score, brightness, sharpness)
        selected_candidates: list[dict[str, Any]] = []
        prev_tiny: np.ndarray | None = None

        for probe_indices in bin_probes:
            best_frame = None
            best_idx = -1
            best_score = -1.0
            best_b = 0.0
            best_s = 0.0
            candidates = []
            for f_idx in probe_indices:
                frame = sampled_frames.get(int(f_idx))
                if frame is None:
                    continue
                richness = _frame_visual_richness(frame)
                b, s = _frame_metrics(frame)
                if preset:
                    candidates.append({"frame_idx": int(f_idx), "features": describe(frame),
                                       "richness": richness, "brightness": round(b, 2),
                                       "sharpness": round(s, 2)})
                    continue

                # Parallax / visual motion diversity bonus: slight penalty if near-identical to previous keyframe
                tiny = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (64, 64), interpolation=cv2.INTER_AREA)
                div_penalty = 1.0
                if prev_tiny is not None:
                    diff = float(np.mean(np.abs(tiny.astype(np.float32) - prev_tiny.astype(np.float32))))
                    if diff < 3.0:  # virtually identical camera pose/freeze
                        div_penalty = 0.65
                combined_score = richness * div_penalty

                if combined_score > best_score:
                    best_score = combined_score
                    best_frame = frame
                    best_idx = int(f_idx)
                    best_b = b
                    best_s = s
            if preset:
                candidate_bins.append(candidates)
                continue
            if best_frame is not None:
                prev_tiny = cv2.resize(cv2.cvtColor(best_frame, cv2.COLOR_BGR2GRAY), (64, 64), interpolation=cv2.INTER_AREA)
                selected_candidates.append({
                    "frame_idx": best_idx,
                    "frame": best_frame,
                    "richness": best_score,
                    "brightness": round(best_b, 2),
                    "sharpness": round(best_s, 2),
                })

        if preset:
            sampled_frames.clear()
            selected_candidates, rejected_repeats = best_sequence(candidate_bins, hybrid=preset=="hybrid")

        # Ensure strict monotonic temporal ordering by original frame index
        selected_candidates.sort(key=lambda x: x["frame_idx"])
        if not selected_candidates:
            raise RuntimeError("No readable keyframe candidates")
        if preset:
            # Retain only thumbnails while scoring. Decode the selected views at output resolution.
            cap.release()
            cap = cv2.VideoCapture(str(path))
            selected_ids = [item["frame_idx"] for item in selected_candidates]
            full = _read_sampled_frames(cap, selected_ids, max_side=max_side)
            if len(full) != len(selected_ids):
                raise RuntimeError("Failed to decode selected views at export resolution")
            for item in selected_candidates:
                item["frame"] = full[item["frame_idx"]]

        for bin_idx, item in enumerate(selected_candidates):
            frame = item["frame"]
            resized = _resize_max_side(frame, max_side)
            out_file = out_dir / f"frame_{bin_idx:03d}.jpg"
            ok, jpg = cv2.imencode(".jpg", resized, [cv2.IMWRITE_JPEG_QUALITY, 95])
            if not ok:
                raise RuntimeError(f"JPEG encoding failed for frame {item['frame_idx']}")
            atomic_bytes(out_file, jpg.tobytes())
            saved_paths.append(out_file)
            ts_s = (item["frame_idx"] / fps) if fps > 0 else 0.0
            meta_records.append({
                "file": out_file.name,
                "frame_idx": item["frame_idx"],
                "timestamp_s": round(ts_s, 3),
                "sharpness": item["sharpness"],
                "brightness": item["brightness"],
                "richness": round(float(item["richness"]), 2),
                **({"motion_from_previous": item["motion"]} if preset else {}),
            })

        meta_doc = {
            "schema_version": "1.0",
            "input_sha256": file_digest(path),
            "selection_configuration": {"num_keyframes": num_keyframes, "max_side": max_side, "candidates_per_bin": candidates_per_bin},
            "video_path": str(path),
            "total_frames": total_frames,
            "fps": round(fps, 2),
            "num_keyframes": len(saved_paths),
            "keyframes": meta_records,
        }
        if preset:
            meta_doc["selection_configuration"].update(preset=preset, method="hybrid_v1" if preset=="hybrid" else "orb_sequence_v1")
            meta_doc["rejected_repeat_probes"] = rejected_repeats
            meta_doc["motion"], meta_doc["warnings"] = advice([x["motion"] for x in selected_candidates[1:]])
            if len(saved_paths) < 3:
                meta_doc["warnings"].append("Too few distinct views. Recapture before running reconstruction.")
        else:
            # Legacy fixed sampling supports refreshing an existing cache.
            for old in out_dir.glob("frame_*.jpg"):
                if old not in saved_paths:
                    old.unlink()
        atomic_json(meta_json, meta_doc)
    finally:
        cap.release()

    return saved_paths


def main() -> None:
    parser = argparse.ArgumentParser(description="Walk2World Pre-Flight Check & Keyframe Extractor")
    parser.add_argument("video", help="Path to input .mp4/.mov video")
    parser.add_argument("--out", default="keyframes", help="Directory to write sampled keyframes")
    budget = parser.add_mutually_exclusive_group()
    budget.add_argument("--count", type=int, default=16, help="Number of keyframes to extract")
    budget.add_argument("--preset", choices=FRAME_BUDGETS, help="Adaptive 8, 16 or 24 view budget")
    parser.add_argument("--max-side", type=int, default=1024, help="Max image dimension in pixels")
    args = parser.parse_args()

    report = check_video_quality(args.video)
    print(json.dumps(report, indent=2))
    if not report["passed"]:
        raise SystemExit(1)

    saved = extract_sharp_keyframes(args.video, args.out, num_keyframes=args.count,
                                    max_side=args.max_side, preset=args.preset)
    if args.preset:
        meta = json.loads((Path(args.out) / "keyframes_meta.json").read_text(encoding="utf-8"))
        for message in meta["warnings"]:
            print(message)
    print(f"Extracted {len(saved)} sharp keyframes to {args.out}")


if __name__ == "__main__":
    main()

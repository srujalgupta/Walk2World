"""Private external dataset registry & cross-device video metadata inspector (Phase 1).

Keeps video checksums, codec/orientation/FPS/resolution metadata, dataset roles
(`development`, `reserved_holdout`, `multi_room_experimental`), and revision links
strictly outside public Git commits. Enforces isolation of reserved holdout videos
so development experiments never accidentally consume them before freeze.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import cv2

from src.artifact_io import atomic_json, file_digest

VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
VALID_ROLES = {"development", "reserved_holdout", "multi_room_experimental", "archived_baseline"}


def _probe_ffprobe(video_path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {"ffprobe_available": False}
    try:
        out = subprocess.check_output(
            [
                ffprobe, "-v", "quiet", "-print_format", "json",
                "-show_format", "-show_streams", str(video_path),
            ],
            text=True, timeout=20,
        )
        data = json.loads(out)
    except (subprocess.SubprocessError, OSError, json.JSONDecodeError):
        return {"ffprobe_available": False}

    vstream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    fmt = data.get("format", {})
    tags = {**(fmt.get("tags") or {}), **(vstream.get("tags") or {})}
    rotation = 0
    if "rotate" in tags:
        try:
            rotation = int(float(tags["rotate"])) % 360
        except ValueError:
            rotation = 0
    for sd in vstream.get("side_data_list") or []:
        if "rotation" in sd:
            try:
                rotation = int(float(sd["rotation"])) % 360
            except ValueError:
                pass
    # Omit GPS/location tags for privacy!
    safe_camera = {
        k: v for k, v in tags.items()
        if any(tok in k.lower() for tok in ("make", "model", "encoder", "handler", "software", "com.android.version", "com.apple.quicktime.make", "com.apple.quicktime.model"))
        and not any(bad in k.lower() for bad in ("location", "gps", "lat", "lon"))
    }
    return {
        "ffprobe_available": True,
        "codec_name": vstream.get("codec_name"),
        "pix_fmt": vstream.get("pix_fmt"),
        "avg_frame_rate": vstream.get("avg_frame_rate"),
        "rotation_deg": rotation,
        "bit_rate": fmt.get("bit_rate"),
        "camera_tags": safe_camera,
    }


def inspect_video_metadata(video_path: str | Path, *, compute_sha256: bool = True) -> dict[str, Any]:
    """Inspect cross-device video characteristics without reading frames into development."""
    path = Path(video_path)
    if not path.is_file():
        raise FileNotFoundError(f"Video not found: {path}")
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {path}")
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        orient_auto = float(cap.get(cv2.CAP_PROP_ORIENTATION_AUTO))
        orient_meta = float(cap.get(cv2.CAP_PROP_ORIENTATION_META))
        ok_f, sample = cap.read()
        dec_h, dec_w = (int(sample.shape[0]), int(sample.shape[1])) if ok_f and sample is not None else (h, w)
        duration_s = round(frame_count / fps, 3) if fps > 0 else 0.0
    finally:
        cap.release()

    probe = _probe_ffprobe(path)
    rot = int(probe.get("rotation_deg", 0))
    # Prefer actual decoded frame dimensions over header tags (iOS/Android encoders vary).
    disp_w, disp_h = dec_w, dec_h
    orientation = "portrait" if disp_h > disp_w else ("landscape" if disp_w > disp_h else "square")
    return {
        "filename": path.name,
        "stem": path.stem,
        "extension": path.suffix.lower(),
        "size_bytes": path.stat().st_size,
        "sha256": file_digest(path) if compute_sha256 else None,
        "width_px": w,
        "height_px": h,
        "decoded_width_px": dec_w,
        "decoded_height_px": dec_h,
        "display_width_px": disp_w,
        "display_height_px": disp_h,
        "aspect_ratio": round(disp_w / max(1, disp_h), 4),
        "orientation": orientation,
        "rotation_deg": rot,
        "opencv_orientation_auto": orient_auto,
        "opencv_orientation_meta": orient_meta,
        "fps": round(fps, 3),
        "frame_count": frame_count,
        "duration_s": duration_s,
        "codec_name": probe.get("codec_name"),
        "pix_fmt": probe.get("pix_fmt"),
        "ffprobe_available": bool(probe.get("ffprobe_available")),
        "camera_tags": probe.get("camera_tags", {}),
    }


def register_dataset_entry(
    registry_path: str | Path,
    *,
    dataset_id: str,
    role: str,
    source_path: str | Path | None = None,
    drive_file_id: str | None = None,
    drive_filename: str | None = None,
    size_bytes: int | None = None,
    house_group: str = "external_house_01",
    notes: str = "",
    status: str = "registered",
) -> dict[str, Any]:
    """Add or update an entry in a private dataset registry JSON (never commit private registries)."""
    if role not in VALID_ROLES:
        raise ValueError(f"Invalid dataset role: {role!r}")
    reg_p = Path(registry_path)
    reg = json.loads(reg_p.read_text(encoding="utf-8")) if reg_p.is_file() else {"schema_version": "1.0", "datasets": {}}

    meta: dict[str, Any] = {}
    if source_path is not None and Path(source_path).is_file():
        meta = inspect_video_metadata(source_path, compute_sha256=True)
    elif drive_filename:
        meta = {"filename": drive_filename, "stem": Path(drive_filename).stem, "extension": Path(drive_filename).suffix.lower(), "size_bytes": size_bytes}

    entry = {
        "dataset_id": dataset_id,
        "role": role,
        "house_group": house_group,
        "status": status,
        "reserved_locked": role == "reserved_holdout",
        "drive_file_id": drive_file_id,
        "metadata": meta,
        "reconstruction_revisions": reg.get("datasets", {}).get(dataset_id, {}).get("reconstruction_revisions", []),
        "notes": notes,
    }
    reg.setdefault("datasets", {})[dataset_id] = entry
    reg_p.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(reg_p, reg)
    return entry


def assert_dataset_allowed(registry_path: str | Path, dataset_id: str, *, allow_reserved: bool = False) -> dict[str, Any]:
    """Fail-closed guard preventing reserved holdout videos from leaking into development."""
    reg = json.loads(Path(registry_path).read_text(encoding="utf-8"))
    entry = reg.get("datasets", {}).get(dataset_id)
    if entry is None:
        raise KeyError(f"Unknown dataset_id: {dataset_id!r}")
    if entry.get("role") == "reserved_holdout" and entry.get("reserved_locked") and not allow_reserved:
        raise PermissionError(
            f"Dataset {dataset_id!r} is a locked reserved holdout. Freeze Engine V2.6 before unlocking validation."
        )
    return entry


def plan_temporal_windows(
    duration_s: float,
    *,
    window_s: float = 24.0,
    overlap_s: float = 6.0,
    target_frames_per_window: int = 16,
) -> list[dict[str, float | int]]:
    """Plan overlapping temporal windows for long continuous recordings (e.g. 90 s house tours).

    Guarantees bounded VRAM per VGGT window while keeping enough temporal overlap
    for Sim(3) cross-window alignment and camera trajectory continuity.
    """
    if duration_s <= 0:
        raise ValueError("duration_s must be positive")
    if window_s <= 0 or overlap_s < 0 or overlap_s >= window_s:
        raise ValueError("Require 0 <= overlap_s < window_s")
    if duration_s <= window_s * 1.15:
        return [{"window_idx": 0, "start_s": 0.0, "end_s": round(duration_s, 3), "overlap_prev_s": 0.0, "target_frames": target_frames_per_window}]

    stride = window_s - overlap_s
    windows: list[dict[str, float | int]] = []
    t = 0.0
    idx = 0
    while t < duration_s:
        end = min(duration_s, t + window_s)
        ov_prev = 0.0 if idx == 0 else min(overlap_s, max(0.0, windows[-1]["end_s"] - t))
        windows.append({
            "window_idx": idx,
            "start_s": round(t, 3),
            "end_s": round(end, 3),
            "overlap_prev_s": round(ov_prev, 3),
            "target_frames": target_frames_per_window,
        })
        if end >= duration_s:
            break
        t += stride
        idx += 1
    return windows

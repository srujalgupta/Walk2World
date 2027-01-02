"""Numerical, pickle-free SAM artifacts. JSON is the last-written commit record."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import re

import numpy as np

from src.artifact_io import atomic_bytes, atomic_json, file_digest

SCHEMA = "w2w_masks_v1"


def frame_token(frame_id):
    value = str(frame_id)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        return "frame_" + hashlib.sha256(value.encode()).hexdigest()
    return value


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def _validate_arrays(arrays, detections, size):
    a = np.asarray(arrays)
    if len(size) != 2 or any(int(x) <= 0 for x in size):
        raise ValueError("Invalid original image size")
    if a.shape != (len(detections), int(size[1]), int(size[0])):
        raise ValueError("Mask dimensions/count do not match detections and original image size")
    if a.dtype.kind not in "buif" or not np.isfinite(a).all():
        raise ValueError("Masks must contain finite numerical arrays, never pickle objects")
    return a


def write_masks(path, arrays, *, global_frame_id, detections, original_image_size,
                input_fingerprint, preprocessing=None, algorithm_version="sam2.1"):
    path = Path(path)
    a = _validate_arrays(arrays, detections, original_image_size)
    buf = io.BytesIO()
    np.savez_compressed(buf, masks=a)
    atomic_bytes(path.with_suffix(".npz"), buf.getvalue())
    # Verify the closed destination before committing metadata or discarding sources.
    with np.load(path.with_suffix(".npz"), allow_pickle=False) as z:
        if not np.array_equal(a, z["masks"]):
            raise ValueError("Mask write verification failed")
    rec = {
        "schema_version": SCHEMA, "global_frame_id": str(global_frame_id),
        "input_fingerprint": input_fingerprint, "algorithm_version": algorithm_version,
        "coordinate_system": "original_image_pixels_xy", "original_image_size": list(original_image_size),
        "preprocessing": preprocessing or {"mask_to_original": "identity", "model_postprocess": "restored_to_original_size"},
        "shape": list(a.shape), "dtype": str(a.dtype),
        "status": "zero_detections" if len(detections) == 0 else "complete",
        "npz_file": path.with_suffix(".npz").name,
        "size_bytes": path.with_suffix(".npz").stat().st_size,
        "sha256": file_digest(path.with_suffix(".npz")),
        "detections_sha256": fingerprint(detections),
        "masks": [{"array_index": i, "source_detection_id": d.get("detection_id", i),
                   "label": d.get("category", d.get("label")), "confidence": d.get("score"),
                   "box_xyxy": d.get("box_xyxy")} for i, d in enumerate(detections)],
    }
    atomic_json(path.with_suffix(".json"), rec)
    read_masks(path, detections=detections, expected_fingerprint=input_fingerprint,
               expected_frame_id=global_frame_id)
    return rec


def read_masks(path, *, detections, expected_fingerprint=None, expected_frame_id=None):
    path = Path(path).with_suffix(".json")
    rec = json.loads(path.read_text(encoding="utf-8"))
    if rec.get("schema_version") != SCHEMA:
        raise ValueError("Mask metadata alone is not numerical segmentation evidence")
    if expected_fingerprint is not None and rec.get("input_fingerprint") != expected_fingerprint:
        raise ValueError("Mask input fingerprint mismatch")
    if expected_frame_id is not None and rec.get("global_frame_id") != str(expected_frame_id):
        raise ValueError("Mask frame identity mismatch")
    npz = path.with_suffix(".npz")
    if rec.get("npz_file") != npz.name or npz.stat().st_size != rec.get("size_bytes") or file_digest(npz) != rec.get("sha256"):
        raise ValueError("Mask checksum/size mismatch")
    if rec.get("detections_sha256") != fingerprint(detections):
        raise ValueError("Mask detection association mismatch")
    with np.load(npz, allow_pickle=False) as z:
        a = z["masks"].copy()
    _validate_arrays(a, detections, rec["original_image_size"])
    if list(a.shape) != rec.get("shape") or str(a.dtype) != rec.get("dtype"):
        raise ValueError("Mask dtype/shape mismatch")
    expected = [{"array_index": i, "source_detection_id": d.get("detection_id", i),
                 "label": d.get("category", d.get("label")), "confidence": d.get("score"),
                 "box_xyxy": d.get("box_xyxy")} for i, d in enumerate(detections)]
    if rec.get("masks") != expected or rec.get("status") != ("zero_detections" if not detections else "complete"):
        raise ValueError("Mask ordering/association/status mismatch")
    return a, rec


def read_legacy_masks(path, frame_stem, detections, original_image_size):
    """Historical SAM format: one [N,H,W] array per source frame stem."""
    with np.load(path, allow_pickle=False) as z:
        if frame_stem in z.files:
            arrays = z[frame_stem].copy()
        elif not detections:
            arrays = np.empty((0, original_image_size[1], original_image_size[0]), dtype=bool)
        else:
            raise ValueError("Missing numerical masks for detected objects")
    return _validate_arrays(arrays, detections, original_image_size)

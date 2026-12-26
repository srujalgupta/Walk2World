"""Extract, perspective-rectify, de-light, and bake PBR textures from Walk2World keyframes.

Given a Phase 0 output folder (vggt_out.npz, masks.npz, detections.json, keyframes/)
and a Milestone 1 scene_manifest.json, extracts clean occlusion-free albedo textures,
normalizes harsh lighting/shadows (de-lighting), produces seamless tileable wall/floor
swatches, synthesizes glTF-compliant roughness & normal maps, and exports SAM2-masked
RGBA hero prop crops for TripoSR.
"""

from __future__ import annotations

import argparse
import json
import math
import warnings
from copy import deepcopy
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from src.preflight_check import extract_sharp_keyframes
from src.artifact_io import atomic_json
from src.scene_reconstructor import (
    LiftedDetection,
    PROP_LABELS,
    _max_true_rect,
    _parse_frame_index,
    _rotate_y_matrix,
    compute_leveling_transform,
    compute_vggt_crop_params,
    filter_frame_detections,
    fit_floor_plane_ransac,
    infer_vggt_preprocess_mode,
    map_mask_to_vggt,
    estimate_manhattan_yaw,
)

TRIPOSR_ELIGIBLE_CATEGORIES = {"bed", "sofa", "chair", "lamp"}

HERO_PRIORITY_CATEGORIES = {
    "bed": 1.40,
    "sofa": 1.35,
    "chair": 1.15,
    "lamp": 0.90,
}


def delight_patch_bgr(
    patch_bgr: np.ndarray,
    valid_mask: np.ndarray | None = None,
    strength: float = 0.85,
    min_target_l: float = 48.0,
) -> np.ndarray:
    """Remove uneven shadows and 2D lighting ramps in LAB space while preserving true albedo & micro-texture."""
    if patch_bgr.size == 0:
        return patch_bgr

    img = patch_bgr.copy()
    if valid_mask is not None and valid_mask.shape[:2] == img.shape[:2]:
        missing = (~valid_mask.astype(bool)).astype(np.uint8) * 255
        if 0 < int(np.count_nonzero(missing)) < img.shape[0] * img.shape[1]:
            img = cv2.inpaint(img, missing, 4, cv2.INPAINT_TELEA)

    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    L, a, b = cv2.split(lab)
    h, w = L.shape[:2]

    # 1. Remove global 2D linear illumination ramp so opposite patch edges match in brightness
    if h >= 12 and w >= 12:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        xn = (xx / max(1.0, float(w - 1))) - 0.5
        yn = (yy / max(1.0, float(h - 1))) - 0.5
        step = max(1, min(h, w) // 24)
        A = np.column_stack([
            xn[::step, ::step].ravel(),
            yn[::step, ::step].ravel(),
            np.ones_like(xn[::step, ::step]).ravel(),
        ])
        coef_L, _, _, _ = np.linalg.lstsq(A, L[::step, ::step].ravel(), rcond=None)
        ramp_L = coef_L[0] * xn + coef_L[1] * yn
        L = np.clip(L - 0.85 * strength * ramp_L, 8.0, 248.0)

        coef_a, _, _, _ = np.linalg.lstsq(A, a[::step, ::step].ravel(), rcond=None)
        coef_b, _, _, _ = np.linalg.lstsq(A, b[::step, ::step].ravel(), rcond=None)
        a = np.clip(a - 0.55 * strength * (coef_a[0] * xn + coef_a[1] * yn), 0.0, 255.0)
        b = np.clip(b - 0.55 * strength * (coef_b[0] * xn + coef_b[1] * yn), 0.0, 255.0)

    # 2. Estimate smooth low-frequency illumination field (clip specular glints at p85 so bright lamps never darken floors)
    l_cap = np.minimum(L, float(np.percentile(L, 86)))
    sigma_x = max(8.0, float(w) * 0.14)
    sigma_y = max(8.0, float(h) * 0.14)
    illum = cv2.GaussianBlur(l_cap, (0, 0), sigmaX=sigma_x, sigmaY=sigma_y, borderType=cv2.BORDER_REFLECT)
    illum = np.maximum(illum, 28.0)

    target_l = float(np.clip(np.median(L), min_target_l, 224.0))
    l_norm = np.clip(L * (target_l / illum), 10.0, 246.0)
    l_delit = np.clip(strength * l_norm + (1.0 - strength) * L, 8.0, 246.0)
    # Lock post-delight median cleanly to target_l so specular highlights cannot shift overall brightness darker
    cur_med = float(np.median(l_delit))
    if cur_med > 5.0 and abs(cur_med - target_l) > 1.0:
        l_delit = np.clip(l_delit * (target_l / cur_med), 8.0, 246.0)

    # 3. Softly flatten uneven chromatic casts on low-frequency chroma while keeping surface hue
    a_blur = cv2.GaussianBlur(a, (0, 0), sigmaX=sigma_x, sigmaY=sigma_y, borderType=cv2.BORDER_REFLECT)
    b_blur = cv2.GaussianBlur(b, (0, 0), sigmaX=sigma_x, sigmaY=sigma_y, borderType=cv2.BORDER_REFLECT)
    a_out = np.clip(a - 0.35 * (a_blur - float(np.median(a))), 0.0, 255.0)
    b_out = np.clip(b - 0.35 * (b_blur - float(np.median(b))), 0.0, 255.0)

    merged = cv2.merge([l_delit, a_out, b_out]).astype(np.uint8)
    return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)


def _blend_axis_seamless(arr: np.ndarray, axis: int, border_frac: float) -> np.ndarray:
    """Apply a 1D cosine-tapered periodic blend along one axis without introducing cross seams."""
    n = arr.shape[axis]
    half = n // 2
    border = max(4, min(n // 2 - 1, int(round(border_frac * n))))
    w1d = np.ones(n, dtype=np.float32)
    ramp = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, border, dtype=np.float32)))
    w1d[:border] = ramp
    w1d[-border:] = ramp[::-1]
    if axis == 0:
        w = w1d[:, None, None]
    else:
        w = w1d[None, :, None]
    shifted = np.roll(arr, half, axis=axis)
    return arr * w + shifted * (1.0 - w)


def make_tileable_patch(patch_bgr: np.ndarray, out_size: int = 512, *, smooth_plain_wall: bool = False) -> np.ndarray:
    """Turn a rectified wall/floor crop into a seamless multi-band tileable PBR texture with zero cross seams."""
    h_in, w_in = patch_bgr.shape[:2]
    interp = cv2.INTER_LANCZOS4 if max(h_in, w_in) < out_size else cv2.INTER_AREA
    sq = cv2.resize(patch_bgr, (out_size, out_size), interpolation=interp).astype(np.float32)

    micro_blur = cv2.GaussianBlur(sq, (0, 0), sigmaX=1.05, sigmaY=1.05)
    sq = np.clip(sq + 0.24 * (sq - micro_blur), 0.0, 255.0)

    mid_blur = cv2.GaussianBlur(sq, (0, 0), sigmaX=max(3.5, out_size / 32.0), sigmaY=max(3.5, out_size / 32.0))
    detail_energy = float(np.std(sq - mid_blur))
    if smooth_plain_wall and detail_energy < 3.4:
        sq = np.clip(0.26 * sq + 0.74 * (np.median(sq, axis=(0, 1), keepdims=True) + (sq - mid_blur) * 1.15), 0.0, 255.0)

    sigma_band = max(6.0, float(out_size) * 0.055)
    low = cv2.GaussianBlur(sq, (0, 0), sigmaX=sigma_band, sigmaY=sigma_band, borderType=cv2.BORDER_REFLECT)
    high = sq - low

    # Sequential X -> Y 1D blends keep 100% periodic wrap without exposing outer corners along the center lines
    low_t = _blend_axis_seamless(_blend_axis_seamless(low, axis=1, border_frac=0.28), axis=0, border_frac=0.28)
    high_t = _blend_axis_seamless(_blend_axis_seamless(high, axis=1, border_frac=0.14), axis=0, border_frac=0.14)
    return np.clip(low_t + high_t, 0.0, 255.0).astype(np.uint8)


def synthesize_pbr_maps(
    albedo_bgr: np.ndarray,
    surface_kind: str = "wall",
    base_roughness: float | None = None,
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Generate (albedo_rgb, metallic_roughness_rgb, normal_rgb) PIL Images compliant with glTF 2.0 (+Y OpenGL nor_gl)."""
    rgb = cv2.cvtColor(albedo_bgr, cv2.COLOR_BGR2RGB)
    gray = cv2.cvtColor(albedo_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)

    default_r = {
        "floor": 0.62, "wall": 0.86, "ceiling": 0.90, "door": 0.58,
        "counter": 0.58, "stone": 0.58, "wood": 0.64, "fabric": 0.90, "prop": 0.72,
    }.get(surface_kind, 0.78)
    r_center = (base_roughness if base_roughness is not None else default_r) * 255.0
    # Smooth luminance before modulating roughness so bright mineral flecks in granite/tile
    # never produce mirror-glossy specular fireflies (e.g. roughness 0.125 right beside 0.85).
    gray_r = cv2.GaussianBlur(gray, (0, 0), sigmaX=2.0, sigmaY=2.0)
    rough_bands = {
        "wall": (198.0, 245.0),
        "ceiling": (212.0, 248.0),
        "floor": (128.0, 212.0),
        "door": (128.0, 192.0),
        "counter": (122.0, 196.0),
        "stone": (122.0, 196.0),
        "wood": (138.0, 206.0),
        "fabric": (214.0, 250.0),
        "prop": (140.0, 224.0),
    }
    r_lo, r_hi = rough_bands.get(surface_kind, (128.0, 238.0))
    rough_g = np.clip(r_center - 0.14 * (gray_r - float(np.mean(gray_r))), r_lo, r_hi).astype(np.uint8)
    mr_rgb = np.stack([np.full_like(rough_g, 255), rough_g, np.zeros_like(rough_g)], axis=-1)

    # Periodic wrap-padded Sobel tangent-space normal map (+Y OpenGL nor_gl matching Poly Haven)
    pad = 4
    padded = np.pad(gray, ((pad, pad), (pad, pad)), mode="wrap")
    smooth = cv2.GaussianBlur(padded, (3, 3), 0.9)
    strength = {"floor": 0.024, "wall": 0.016, "ceiling": 0.012, "door": 0.022, "counter": 0.014, "stone": 0.014, "prop": 0.018}.get(surface_kind, 0.016)
    gx = cv2.Sobel(smooth, cv2.CV_32F, 1, 0, ksize=3)[pad:-pad, pad:-pad] * strength
    gy = cv2.Sobel(smooth, cv2.CV_32F, 0, 1, ksize=3)[pad:-pad, pad:-pad] * strength
    nz = np.ones_like(gray)
    nrm = np.stack([-gx, gy, nz], axis=-1)
    nrm /= np.maximum(1e-6, np.linalg.norm(nrm, axis=-1, keepdims=True))
    nrm_u8 = np.clip((nrm * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)

    return Image.fromarray(rgb), Image.fromarray(mr_rgb), Image.fromarray(nrm_u8)


def _largest_clean_mask_crop(img_bgr: np.ndarray, clean_mask: np.ndarray, min_side: int = 24) -> np.ndarray | None:
    """Extract the largest clean unoccluded rectangular RGB patch inside a boolean mask."""
    if clean_mask.shape[:2] != img_bgr.shape[:2]:
        clean_mask = cv2.resize(clean_mask.astype(np.uint8), (img_bgr.shape[1], img_bgr.shape[0]), interpolation=cv2.INTER_NEAREST) > 0

    h, w = clean_mask.shape
    eroded = cv2.erode(clean_mask.astype(np.uint8), np.ones((11, 11), dtype=np.uint8), iterations=1) > 0
    work = eroded if int(eroded.sum()) >= min_side * min_side else clean_mask
    if int(work.sum()) < min_side * min_side:
        return None

    # Downsample mask to ~64px grid for fast DP largest-rectangle search
    scale = max(1, max(h, w) // 64)
    small = cv2.resize(work.astype(np.uint8), (max(4, w // scale), max(4, h // scale)), interpolation=cv2.INTER_NEAREST) > 0
    area, y0, x0, y1, x1 = _max_true_rect(small)
    if area > 0:
        py0 = max(0, int(y0 * scale))
        py1 = min(h, int(y1 * scale))
        px0 = max(0, int(x0 * scale))
        px1 = min(w, int(x1 * scale))
        bw, bh = px1 - px0, py1 - py0
        if bw >= 50 and bh >= 50:
            # Trim 8% outer border inside the rectangle to skip ceiling seams or edge glare
            mx = min(int(bw * 0.08), (bw - min_side) // 2)
            my = min(int(bh * 0.08), (bh - min_side) // 2)
            px0, px1 = px0 + max(0, mx), px1 - max(0, mx)
            py0, py1 = py0 + max(0, my), py1 - max(0, my)
        if (py1 - py0) >= min_side and (px1 - px0) >= min_side:
            return img_bgr[py0:py1, px0:px1]

    # Fallback: square window centered at maximum distance-transform interior point
    dist = cv2.distanceTransform(work.astype(np.uint8), cv2.DIST_L2, 5)
    cy, cx = np.unravel_index(int(np.argmax(dist)), dist.shape)
    rad = int(max(min_side // 2, min(dist[cy, cx] * 0.72, min(h, w) * 0.35)))
    y0, y1 = max(0, cy - rad), min(h, cy + rad)
    x0, x1 = max(0, cx - rad), min(w, cx + rad)
    if (y1 - y0) >= min_side and (x1 - x0) >= min_side:
        return img_bgr[y0:y1, x0:x1]
    return None


def _synthesize_wood_grain_patch(rgba: list[int] | None, width: int = 256, height: int = 512) -> np.ndarray:
    """Create seamless natural wood-grain PBR texture from an extracted color (zero hardware photo cutouts)."""
    vals = rgba if rgba and len(rgba) >= 3 else [138, 92, 58, 255]
    rng = np.random.default_rng(sum(int(v) for v in vals) + 91)
    bgr = np.array([vals[2], vals[1], vals[0]], dtype=np.float32).reshape(1, 1, 3)
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    warp = 2.8 * np.sin((2.0 * np.pi * yy) / float(height)) + 1.4 * np.cos((4.0 * np.pi * yy) / float(height))
    grain = np.sin((xx + warp) * 0.24) * 0.55 + np.sin((xx * 0.62) + warp * 0.7) * 0.30
    fine = cv2.GaussianBlur(rng.normal(0.0, 4.0, size=(height, width)).astype(np.float32), (3, 15), 0.8)
    factor = 1.0 + 0.075 * grain + 0.014 * fine
    patch = np.broadcast_to(bgr, (height, width, 3)).copy() * factor[:, :, None]
    return np.clip(patch, 12.0, 245.0).astype(np.uint8)


def _synthesize_fallback_patch(rgba: list[int] | None, kind: str, size: int = 512) -> np.ndarray:
    """Create a clean procedural PBR fallback BGR patch from manifest color_rgba."""
    if kind == "door":
        return _synthesize_wood_grain_patch(rgba, width=256, height=512)
    vals = rgba if rgba and len(rgba) >= 3 else [210, 206, 200, 255]
    rng = np.random.default_rng(sum(int(v) for v in vals) + len(kind))
    bgr = np.array([vals[2], vals[1], vals[0]], dtype=np.float32).reshape(1, 1, 3)
    patch = np.broadcast_to(bgr, (size, size, 3)).copy()
    patch += rng.normal(0.0, 3.2, size=(size, size, 3)).astype(np.float32)
    if kind == "floor":
        for y in range(0, size, size // 4):
            patch[y : y + 1, :, :] *= 0.88
    return np.clip(patch, 0, 255).astype(np.uint8)


def _find_keyframes(phase0_dir: Path, keyframes_dir: Path | None = None, video_path: Path | None = None) -> dict[int, Path]:
    """Locate frame_XXX.jpg keyframes or extract them if a video_path was supplied."""
    kf_dir = keyframes_dir if keyframes_dir is not None else (phase0_dir / "keyframes")
    if (not kf_dir.is_dir() or not any(kf_dir.glob("frame_*.jpg"))) and video_path is not None and video_path.is_file():
        extract_sharp_keyframes(video_path, kf_dir, num_keyframes=16, max_side=1024)

    frames: dict[int, Path] = {}
    if kf_dir.is_dir():
        for p in sorted(kf_dir.glob("*.jpg")) + sorted(kf_dir.glob("*.png")):
            idx = _parse_frame_index(p.stem, -1)
            if idx >= 0:
                frames[idx] = p
    return frames


def _resolve_alignment(
    manifest: dict[str, Any],
    vggt_data: Any,
    masks_data: Any,
    detections: dict[str, Any],
) -> tuple[np.ndarray, float, float, str]:
    """Recover (R_total, floor_y_raw, scale_m, preprocess_mode) matching scene_reconstructor."""
    world_points = vggt_data["world_points"].astype(np.float32)
    world_conf = vggt_data["world_conf"].astype(np.float32)
    extrinsic = vggt_data["extrinsic"].astype(np.float64) if "extrinsic" in vggt_data else None
    explicit_mode = str(vggt_data["preprocess_mode"].item()) if "preprocess_mode" in vggt_data else None

    meta = manifest.get("reconstruction_meta", {})
    sample_key = next(iter(masks_data.files), None)
    sample_hw = masks_data[sample_key].shape[-2:] if sample_key else world_points.shape[1:3]
    mode = str(meta.get("vggt_preprocess_mode") or infer_vggt_preprocess_mode(world_conf, sample_hw, explicit_mode))
    scale = float(manifest.get("scale_meters_per_unit", 1.0))

    align = meta.get("alignment")
    if isinstance(align, dict) and "r_total" in align and "floor_y_raw" in align:
        rotation = np.asarray(align["r_total"], dtype=np.float64)
        offset = float(align["floor_y_raw"])
        exact_scale = float(align.get("scale_meters_per_unit", scale))
        if (rotation.shape != (3, 3) or not np.isfinite(rotation).all()
                or not np.allclose(rotation @ rotation.T, np.eye(3), atol=1e-6)
                or not np.isclose(np.linalg.det(rotation), 1, atol=1e-6)
                or not math.isfinite(offset) or not math.isfinite(exact_scale) or exact_scale <= 0):
            raise ValueError("Invalid persisted reconstruction alignment")
        return rotation, offset, exact_scale, mode

    warnings.warn("Legacy manifest lacks exact alignment; texture alignment is re-estimated", UserWarning, stacklevel=2)

    conf_min = 0.99 if float(world_conf.max()) >= 1.0 else 0.0
    valid_grid = np.isfinite(world_points).all(axis=-1) & (world_conf >= conf_min)
    all_valid = world_points[valid_grid]
    _, h_vggt, w_vggt, _ = world_points.shape

    lifted: list[LiftedDetection] = []
    floor_raw: list[np.ndarray] = []
    for f_ord, (frame_name, items) in enumerate(detections.items()):
        stem = Path(frame_name).stem
        if stem not in masks_data:
            continue
        fmasks = masks_data[stem]
        s_idx = _parse_frame_index(frame_name, f_ord)
        if s_idx >= len(world_points) or len(fmasks) == 0:
            continue
        h_img, w_img = fmasks.shape[-2:]
        for det_idx, canon_label, it in filter_frame_detections(items, (h_img, w_img)):
            if det_idx >= len(fmasks):
                continue
            vmask = map_mask_to_vggt(np.asarray(fmasks[det_idx], dtype=bool), (h_vggt, w_vggt), mode=mode)
            px = vmask & valid_grid[s_idx]
            if int(px.sum()) == 0:
                continue
            pts_raw = world_points[s_idx][px]
            lifted.append(
                LiftedDetection(
                    frame_name=frame_name,
                    frame_idx=s_idx,
                    det_idx=det_idx,
                    raw_label=str(it.get("label", "")),
                    label=canon_label,
                    score=float(it.get("score", 0.0)),
                    box_xyxy=tuple(float(v) for v in it["box_xyxy"]),
                    image_hw=(h_img, w_img),
                    points_raw=pts_raw,
                )
            )
            if canon_label == "floor":
                floor_raw.append(pts_raw)

    floor_up, floor_inliers, _ = fit_floor_plane_ransac(floor_raw, all_valid, extrinsic=extrinsic)
    R_level, floor_y_raw, _ = compute_leveling_transform(floor_up, floor_inliers)
    for det in lifted:
        pts_a = det.points_raw.astype(np.float64) @ R_level.T
        pts_a[:, 1] -= floor_y_raw
        det.points_aligned = pts_a

    all_a = all_valid.astype(np.float64) @ R_level.T
    all_a[:, 1] -= floor_y_raw
    y_span = float(np.percentile(all_a[:, 1], 97) - np.percentile(all_a[:, 1], 3))
    xz_span = float(max(np.percentile(all_a[:, 0], 97) - np.percentile(all_a[:, 0], 3), np.percentile(all_a[:, 2], 97) - np.percentile(all_a[:, 2], 3)))
    use_manhattan = abs(float(meta.get("manhattan_yaw_deg", 0.0))) > 1e-4 or "manhattan_yaw_deg" in meta
    yaw_rad = estimate_manhattan_yaw(lifted, y_span, xz_span) if use_manhattan else 0.0
    R_total = _rotate_y_matrix(-yaw_rad) @ R_level
    return R_total, floor_y_raw, scale, mode


def _clean_median_rgba(patch_bgr: np.ndarray, min_l: int = 55) -> list[int]:
    """Compute a clean RGB color from a de-lit BGR swatch with mild dark-shadow floor."""
    if patch_bgr.size == 0:
        return [160, 160, 160, 255]
    med_bgr = np.median(patch_bgr.reshape(-1, 3), axis=0).astype(np.float32)
    rgb = [int(np.clip(round(med_bgr[2]), 0, 255)), int(np.clip(round(med_bgr[1]), 0, 255)), int(np.clip(round(med_bgr[0]), 0, 255))]
    luma = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
    if luma < float(min_l) and luma > 1.0:
        gain = min(1.8, float(min_l) / luma)
        rgb = [int(np.clip(round(c * gain), 0, 255)) for c in rgb]
    return rgb + [255]


def _rectified_planar_crop(
    img_bgr: np.ndarray,
    clean_mask: np.ndarray,
    world_pts_frame: np.ndarray,
    valid_grid_frame: np.ndarray,
    R_total: np.ndarray,
    floor_y_raw: float,
    scale: float,
    vggt_mode: str,
    *,
    plane_origin: np.ndarray,
    axis_u: np.ndarray,
    axis_v: np.ndarray,
    plane_normal: np.ndarray,
    out_size: int = 512,
    perp_tol_m: float = 0.28,
    min_side_px: int = 36,
    u_bounds: tuple[float, float] | None = None,
    v_bounds: tuple[float, float] | None = None,
    flip_v_output: bool = False,
) -> tuple[np.ndarray, float, float] | None:
    """Orthographically rectify a wall/floor surface from perspective camera view into metric (u, v) space."""
    h_img, w_img = img_bgr.shape[:2]
    h_vggt, w_vggt = world_pts_frame.shape[:2]
    if clean_mask.shape[:2] != (h_img, w_img):
        clean_mask = cv2.resize(clean_mask.astype(np.uint8), (w_img, h_img), interpolation=cv2.INTER_NEAREST) > 0

    vmask = map_mask_to_vggt(clean_mask, (h_vggt, w_vggt), mode=vggt_mode) & valid_grid_frame
    vy, vx = np.where(vmask)
    if len(vx) < 60:
        return None

    pts_raw = world_pts_frame[vy, vx].astype(np.float64)
    pts_m = pts_raw @ R_total.T
    pts_m[:, 1] -= floor_y_raw
    pts_m *= scale

    rel = pts_m - plane_origin.reshape(1, 3)
    perp = np.abs(rel @ plane_normal)
    u_m = rel @ axis_u
    v_m = rel @ axis_v

    keep = perp <= perp_tol_m
    if u_bounds is not None:
        keep &= (u_m >= u_bounds[0]) & (u_m <= u_bounds[1])
    if v_bounds is not None:
        keep &= (v_m >= v_bounds[0]) & (v_m <= v_bounds[1])

    if int(np.count_nonzero(keep)) < 50:
        return None

    params = compute_vggt_crop_params((h_img, w_img), (h_vggt, w_vggt), mode=vggt_mode)
    sx, sy = float(params["scale_x"]), float(params["scale_y"])
    ox_off, oy_off = float(params["offset_x"]), float(params["offset_y"])

    # Convert kept VGGT grid coords back to original keyframe pixel coords
    img_x = (vx[keep].astype(np.float64) + 0.5 + ox_off) / sx - 0.5
    img_y = (vy[keep].astype(np.float64) + 0.5 + oy_off) / sy - 0.5
    valid_px = (img_x >= 1.0) & (img_x < w_img - 1.0) & (img_y >= 1.0) & (img_y < h_img - 1.0)
    if int(np.count_nonzero(valid_px)) < 50:
        return None

    src_uv = np.column_stack([u_m[keep][valid_px], v_m[keep][valid_px]]).astype(np.float32)
    dst_xy = np.column_stack([img_x[valid_px], img_y[valid_px]]).astype(np.float32)
    if float(np.ptp(src_uv[:, 0])) < 0.35 or float(np.ptp(src_uv[:, 1])) < 0.35:
        return None

    H_m_to_img, inl = cv2.findHomography(src_uv, dst_xy, cv2.RANSAC, ransacReprojThreshold=4.5)
    if H_m_to_img is None or inl is None or int(inl.sum()) < max(35, int(0.32 * len(src_uv))):
        return None

    inl_uv = src_uv[inl.ravel() > 0]
    u0_min, v0_min = np.percentile(inl_uv, 4, axis=0)
    u0_max, v0_max = np.percentile(inl_uv, 96, axis=0)

    # Fast 128x128 scoring sweep -> single high-res 512x512 LANCZOS4 warp for winning patch (~25x faster)
    mask_u8 = clean_mask.astype(np.uint8) * 255
    thumb_sz = 128
    best_cand: tuple[float, np.ndarray, float, float, float] | None = None
    for patch_m in (1.0, 0.85, 0.65):
        if (u0_max - u0_min) < patch_m * 0.90 or (v0_max - v0_min) < patch_m * 0.90:
            continue
        us = np.linspace(u0_min, max(u0_min, u0_max - patch_m), 4)
        vs = np.linspace(v0_min, max(v0_min, v0_max - patch_m), 4)
        for uc in us:
            for vc in vs:
                if flip_v_output:
                    m_quad = np.array([
                        [uc, vc + patch_m],
                        [uc + patch_m, vc + patch_m],
                        [uc + patch_m, vc],
                        [uc, vc],
                    ], dtype=np.float32).reshape(-1, 1, 2)
                else:
                    m_quad = np.array([
                        [uc, vc],
                        [uc + patch_m, vc],
                        [uc + patch_m, vc + patch_m],
                        [uc, vc + patch_m],
                    ], dtype=np.float32).reshape(-1, 1, 2)

                img_quad = cv2.perspectiveTransform(m_quad, H_m_to_img).reshape(4, 2)
                if (
                    np.min(img_quad[:, 0]) < -4
                    or np.max(img_quad[:, 0]) >= w_img + 4
                    or np.min(img_quad[:, 1]) < -4
                    or np.max(img_quad[:, 1]) >= h_img + 4
                ):
                    continue
                edge_lens = [float(np.linalg.norm(img_quad[(k + 1) % 4] - img_quad[k])) for k in range(4)]
                if min(edge_lens) < min_side_px:
                    continue
                quad_area = abs(0.5 * sum(
                    img_quad[k, 0] * img_quad[(k + 1) % 4, 1] - img_quad[(k + 1) % 4, 0] * img_quad[k, 1]
                    for k in range(4)
                ))
                if quad_area < float(min_side_px * min_side_px):
                    continue

                t_quad = np.array([
                    [0.0, 0.0],
                    [thumb_sz - 1.0, 0.0],
                    [thumb_sz - 1.0, thumb_sz - 1.0],
                    [0.0, thumb_sz - 1.0],
                ], dtype=np.float32)
                M_thumb = cv2.getPerspectiveTransform(img_quad, t_quad)
                warped_mask = cv2.warpPerspective(mask_u8, M_thumb, (thumb_sz, thumb_sz), flags=cv2.INTER_NEAREST) > 127
                cov = float(np.mean(warped_mask))
                if cov < 0.88:
                    continue

                thumb_bgr = cv2.warpPerspective(
                    img_bgr, M_thumb, (thumb_sz, thumb_sz), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REFLECT_101
                )
                gray = cv2.cvtColor(thumb_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
                glare_frac = float(np.mean(gray >= 242.0))
                dark_frac = float(np.mean(gray <= 45.0))
                if glare_frac > 0.22:
                    continue

                # Penalize uneven stripes/objects in color & luminance (e.g., yellow pipes or dark shadows)
                lab_th = cv2.cvtColor(thumb_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
                grid4 = cv2.resize(lab_th, (4, 4), interpolation=cv2.INTER_AREA)
                patch_unif = float(np.std(grid4[:, :, 0]) + 1.8 * np.std(grid4[:, :, 1]) + 1.8 * np.std(grid4[:, :, 2]))
                col_means = lab_th.mean(axis=0)
                col_med = np.median(col_means, axis=0)
                max_col_spike = float(np.max(np.linalg.norm((col_means - col_med) * np.array([0.8, 1.8, 1.8]), axis=1)))
                row_means = lab_th.mean(axis=1)
                row_med = np.median(row_means, axis=0)
                max_row_spike = float(np.max(np.linalg.norm((row_means - row_med) * np.array([0.8, 1.8, 1.8]), axis=1)))
                stripe_pen = 1.0 / (1.0 + max(0.0, max(max_col_spike, max_row_spike) - 10.0) / 8.0)
                unif_bonus = (1.0 / (1.0 + patch_unif / 16.0)) * stripe_pen

                px_per_m = min(edge_lens) / patch_m
                score = (px_per_m * (cov ** 3) * (patch_m ** 0.7)) * unif_bonus * (1.0 - 0.7 * glare_frac) * (1.0 - 0.45 * dark_frac)
                if best_cand is None or score > best_cand[0]:
                    best_cand = (score, img_quad, px_per_m, cov, float(np.median(gray)))
        if best_cand is not None:
            break

    if best_cand is None:
        return None

    score, win_quad, px_per_m, _, _ = best_cand
    out_quad = np.array([
        [0.0, 0.0],
        [out_size - 1.0, 0.0],
        [out_size - 1.0, out_size - 1.0],
        [0.0, out_size - 1.0],
    ], dtype=np.float32)
    M_full = cv2.getPerspectiveTransform(win_quad, out_quad)
    full_mask = cv2.warpPerspective(mask_u8, M_full, (out_size, out_size), flags=cv2.INTER_NEAREST) > 127
    full_bgr = cv2.warpPerspective(
        img_bgr, M_full, (out_size, out_size), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT_101
    )
    if float(np.mean(full_mask)) < 0.995:
        missing = (~full_mask).astype(np.uint8) * 255
        full_bgr = cv2.inpaint(full_bgr, missing, 4, cv2.INPAINT_TELEA)
    return full_bgr, px_per_m, score


def _save_pbr_bundle(
    albedo_bgr: np.ndarray,
    out_dir: Path,
    stem: str,
    rel_prefix: str,
    surface_kind: str,
    *,
    primary_rgba: list[int] | None = None,
    secondary_rgba: list[int] | None = None,
    secondary_albedo_rel: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    alb_img, mr_img, nrm_img = synthesize_pbr_maps(albedo_bgr, surface_kind=surface_kind)
    alb_p = out_dir / f"{stem}_albedo.png"
    mr_p = out_dir / f"{stem}_roughness.png"
    nrm_p = out_dir / f"{stem}_normal.png"
    alb_img.save(alb_p, format="PNG")
    mr_img.save(mr_p, format="PNG")
    nrm_img.save(nrm_p, format="PNG")
    bundle: dict[str, Any] = {
        "albedo": f"{rel_prefix}/{alb_p.name}",
        "roughness": f"{rel_prefix}/{mr_p.name}",
        "normal": f"{rel_prefix}/{nrm_p.name}",
        "primary_rgba": primary_rgba or _clean_median_rgba(albedo_bgr),
    }
    if secondary_rgba is not None:
        bundle["secondary_rgba"] = secondary_rgba
    if secondary_albedo_rel is not None:
        bundle["secondary_albedo"] = secondary_albedo_rel
    if extra:
        bundle.update(extra)
    return bundle


def _extract_rgba_crop_for_triposr(
    img_bgr: np.ndarray,
    mask: np.ndarray,
    box_xyxy: tuple[float, float, float, float],
    out_size: int = 512,
    pad_frac: float = 0.12,
) -> Image.Image:
    """Create a square RGBA crop using SAM 2 mask directly (filling interior holes, no rembg needed)."""
    from scipy.ndimage import binary_fill_holes

    h, w = img_bgr.shape[:2]
    if mask.shape[:2] != (h, w):
        mask = cv2.resize(mask.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST) > 0

    closed = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((21, 21), dtype=np.uint8)) > 0
    solid_mask = binary_fill_holes(closed)
    mask = solid_mask if int(solid_mask.sum()) >= int(mask.sum()) else mask

    ys, xs = np.where(mask)
    if len(xs) >= 20 and len(ys) >= 20:
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        y0, y1 = int(ys.min()), int(ys.max()) + 1
    else:
        x0, y0, x1, y1 = [int(round(v)) for v in box_xyxy]
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(w, x1), min(h, y1)

    bw, bh = max(8, x1 - x0), max(8, y1 - y0)
    side = int(round(max(bw, bh) * (1.0 + 2.0 * pad_frac)))
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    sx0, sy0 = cx - side // 2, cy - side // 2
    sx1, sy1 = sx0 + side, sy0 + side

    canvas = np.zeros((side, side, 4), dtype=np.uint8)
    ix0, iy0 = max(0, sx0), max(0, sy0)
    ix1, iy1 = min(w, sx1), min(h, sy1)
    if ix1 > ix0 and iy1 > iy0:
        dx0, dy0 = ix0 - sx0, iy0 - sy0
        dx1, dy1 = dx0 + (ix1 - ix0), dy0 + (iy1 - iy0)
        crop_rgb = cv2.cvtColor(img_bgr[iy0:iy1, ix0:ix1], cv2.COLOR_BGR2RGB)
        crop_alpha = (mask[iy0:iy1, ix0:ix1].astype(np.uint8)) * 255
        # Softly feather mask boundary by 1px to avoid jagged silhouette fringes in TripoSR
        crop_alpha = cv2.GaussianBlur(crop_alpha, (3, 3), 0.6)
        canvas[dy0:dy1, dx0:dx1, :3] = crop_rgb
        canvas[dy0:dy1, dx0:dx1, 3] = crop_alpha

    return Image.fromarray(canvas, mode="RGBA").resize((out_size, out_size), Image.Resampling.LANCZOS)


def _score_bed_fabric_region(img_bgr: np.ndarray, mask: np.ndarray) -> tuple[np.ndarray, float, str]:
    """Colour-independent material-aware bedsheet vs wooden-frame separator (Phase 7).

    Distinguishes fabric/bedding from structural wooden headboard/footboard frames
    without favouring any specific hue (works for white, beige, red, brown, black,
    blue, or patterned sheets alike, AND handles full-width sheets that touch the
    left/right mask borders above a large flat footboard):
      1. Builds LAB + local texture energy features inside the eroded mask.
      2. Scores both border-contrast interior AND unsupervised 3-cluster material
         segments (via median interior texture energy — immune to single-seam spikes
         and completely hue-agnostic).
    """
    rgb = img_bgr[:, :, [2, 1, 0]].astype(np.float32)
    lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    er = cv2.erode(mask.astype(np.uint8), np.ones((11, 11), dtype=np.uint8), iterations=1) > 0
    border = mask & (~er)
    if int(np.count_nonzero(er)) < 120:
        er = mask
    lap = np.abs(cv2.Laplacian(gray, cv2.CV_32F, ksize=3))
    tex_smooth = cv2.GaussianBlur(lap, (0, 0), sigmaX=5.0, sigmaY=5.0)
    # Local high-frequency woven/pattern energy: median resists mixed-edge spikes
    local_var = float(np.std(gray[er])) if er.any() else 0.0
    mean_tex = float(np.mean(tex_smooth[er])) if er.any() else 0.0

    best_mask = er
    best_score = float(np.count_nonzero(er)) * (0.35 + 0.04 * mean_tex + 0.015 * local_var)
    best_basis = "interior_texture_energy"

    # Candidate A: Border-contrast interior (great when wooden frame surrounds the sheet)
    if int(np.count_nonzero(border)) >= 80:
        border_med = np.median(rgb[border], axis=0)
        dist_from_border = np.linalg.norm(rgb - border_med.reshape(1, 1, 3), axis=2)
        contrast_mask = er & (dist_from_border >= 26.0)
        if int(np.count_nonzero(contrast_mask)) >= 300:
            cand = (cv2.morphologyEx(contrast_mask.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), dtype=np.uint8)) > 0) & mask
            c_tex_med = float(np.median(tex_smooth[cand])) if cand.any() else 0.0
            c_var = float(np.std(gray[cand])) if cand.any() else 0.0
            # Penalize candidates sitting predominantly at the extreme bottom (footboard)
            ys_c, _ = np.where(cand)
            ys_e, _ = np.where(er)
            rel_y = (float(np.median(ys_c)) - float(ys_e.min())) / max(1.0, float(ys_e.max() - ys_e.min()))
            pos_w = 0.45 if rel_y > 0.72 else 1.0
            sc = pos_w * (float(np.count_nonzero(cand)) ** 0.5) * (1.0 + 0.25 * c_tex_med + 0.04 * c_var)
            if sc >= best_score or best_basis == "interior_texture_energy":
                best_mask, best_score, best_basis = cand, sc, "material_contrast_interior"

    # Candidate B: Unsupervised LAB + texture k-means clustering (handles full-width sheets
    # where the fabric touches left/right mask borders above a flat wooden footboard).
    ys_k, xs_k = np.where(er)
    if len(ys_k) >= 600:
        y_span = max(1.0, float(ys_k.max() - ys_k.min()))
        step = max(1, len(ys_k) // 1800)
        feats_full = np.column_stack([
            lab[ys_k, xs_k, 0] * 0.25,
            lab[ys_k, xs_k, 1] * 0.55,
            lab[ys_k, xs_k, 2] * 0.55,
            np.clip(tex_smooth[ys_k, xs_k], 0.0, 45.0) * 4.5,
        ]).astype(np.float32)
        feats_sub = feats_full[::step]
        k = 2
        if len(feats_sub) >= k * 15:
            criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 12, 1.0)
            _, _, centers = cv2.kmeans(feats_sub, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS)
            dists = np.linalg.norm(feats_full[:, None, :] - centers[None, :, :], axis=2)
            labels = np.argmin(dists, axis=1)
            for ci_idx in range(k):
                sel_idx = labels == ci_idx
                if int(np.count_nonzero(sel_idx)) < 600:
                    continue
                cm = np.zeros_like(mask)
                cm[ys_k[sel_idx], xs_k[sel_idx]] = True
                cm = (cv2.morphologyEx(cm.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((21, 21), dtype=np.uint8)) > 0) & mask
                cm = (cv2.morphologyEx(cm.astype(np.uint8), cv2.MORPH_OPEN, np.ones((7, 7), dtype=np.uint8)) > 0) & mask
                if int(np.count_nonzero(cm)) < 600:
                    continue
                ys_cm, _ = np.where(cm)
                rel_y = (float(np.median(ys_cm)) - float(ys_k.min())) / y_span
                if rel_y > 0.78 or rel_y < 0.14:
                    continue  # footboard / headboard band
                # Measure clean interior texture via MEDIAN Laplacian (flat wood -> low; woven/patterned fabric -> high!)
                c_tex_med = float(np.median(tex_smooth[cm]))
                c_var = float(np.std(gray[cm]))
                sc = (float(np.count_nonzero(cm)) ** 0.5) * (0.4 + 0.35 * c_tex_med + 0.04 * c_var)
                if sc > best_score:
                    best_mask, best_score, best_basis = cm, sc, "material_cluster_fabric"

    return best_mask, best_score, best_basis


def extract_realistic_textures(
    phase0_dir: str | Path,
    manifest: dict[str, Any],
    *,
    keyframes_dir: str | Path | None = None,
    video_path: str | Path | None = None,
    out_dir: str | Path | None = None,
    max_triposr_crops: int = 5,
    tile_size: int = 512,
    output_root: str | Path | None = None,
) -> dict[str, Any]:
    """Extract & de-light realistic PBR textures for floor, walls, doors, and props + TripoSR hero crops."""
    projection = manifest.get("reconstruction_meta", {}).get("texture_projection_geometry")
    if projection:
        # Room resizing is not a rigid camera transform. Project captured surfaces
        # using their original geometry, then attach bundles by persistent entity ID.
        source_manifest = deepcopy(manifest)
        source_manifest["reconstruction_meta"].pop("texture_projection_geometry")
        source_manifest.update(deepcopy(projection))
        extracted = extract_realistic_textures(phase0_dir, source_manifest, keyframes_dir=keyframes_dir,
            video_path=video_path, out_dir=out_dir, max_triposr_crops=max_triposr_crops, tile_size=tile_size, output_root=output_root)
        textures = extracted["realistic_textures"]
        groups = {"walls": {w["id"] for w in manifest["walls"]},
                  "doors": {o["id"] for w in manifest["walls"] for o in w.get("openings", [])},
                  "props": {p["id"] for p in manifest.get("props", [])}}
        for group, ids in groups.items():
            textures[group] = {k: v for k, v in textures.get(group, {}).items() if k in ids}
        textures["triposr_crops"] = {k: v for k, v in textures.get("triposr_crops", {}).items() if k in groups["props"]}
        textures["projection_source"] = "pre_resize_geometry"
        manifest["realistic_textures"] = textures
        for p in manifest.get("props", []):
            original = next((s for s in extracted["props"] if s["id"] == p["id"]), {})
            p["texture_source"] = original.get("texture_source", "synthesized")
        return manifest
    root = Path(phase0_dir)
    destination = Path(output_root) if output_root is not None else root
    tex_root = Path(out_dir) if out_dir is not None else (destination / "textures")
    triposr_dir = destination / "triposr_crops"
    tex_root.mkdir(parents=True, exist_ok=True)
    triposr_dir.mkdir(parents=True, exist_ok=True)

    kf_map = _find_keyframes(
        root,
        keyframes_dir=Path(keyframes_dir) if keyframes_dir else None,
        video_path=Path(video_path) if video_path else None,
    )

    vggt_path = root / "vggt_out.npz"
    masks_path = root / "masks.npz"
    det_path = root / "detections.json"
    has_phase0_data = vggt_path.is_file() and masks_path.is_file() and det_path.is_file() and bool(kf_map)

    tex_manifest: dict[str, Any] = {
        "floor": None,
        "walls": {},
        "doors": {},
        "props": {},
        "triposr_crops": {},
        "source": "keyframes" if has_phase0_data else "fallback_synthesized",
    }

    if not has_phase0_data:
        # Synthesize clean textured PBR fallback maps directly from manifest color hints
        fl_patch = _synthesize_fallback_patch(manifest.get("floor", {}).get("color_rgba"), "floor", size=tile_size)
        tex_manifest["floor"] = _save_pbr_bundle(fl_patch, tex_root, "floor", "textures", "floor")
        for w in manifest.get("walls", []):
            wid = w["id"]
            wp = _synthesize_fallback_patch(w.get("color_rgba"), "wall", size=tile_size)
            tex_manifest["walls"][wid] = _save_pbr_bundle(wp, tex_root / "walls", wid, "textures/walls", "wall")
            for op in w.get("openings", []):
                if op.get("type") == "door":
                    did = op["id"]
                    dp = _synthesize_fallback_patch(op.get("color_rgba"), "door", size=tile_size)
                    tex_manifest["doors"][did] = _save_pbr_bundle(dp, tex_root / "doors", did, "textures/doors", "door")
        for p in manifest.get("props", []):
            pid = p["id"]
            pp = _synthesize_fallback_patch(p.get("color_rgba"), "prop", size=tile_size)
            tex_manifest["props"][pid] = _save_pbr_bundle(pp, tex_root / "props", pid, "textures/props", "prop")
        manifest["realistic_textures"] = tex_manifest
        for p in manifest.get("props", []):
            p["texture_source"] = "synthesized"
        return manifest

    vggt_data = np.load(str(vggt_path), allow_pickle=False)
    masks_data = np.load(str(masks_path), allow_pickle=False)
    with det_path.open("r", encoding="utf-8") as f:
        detections = json.load(f)

    R_total, floor_y_raw, scale, vggt_mode = _resolve_alignment(manifest, vggt_data, masks_data, detections)
    world_points = vggt_data["world_points"].astype(np.float32)
    world_conf = vggt_data["world_conf"].astype(np.float32)
    extrinsic = vggt_data["extrinsic"].astype(np.float64) if "extrinsic" in vggt_data else None
    _, h_vggt, w_vggt, _ = world_points.shape
    conf_min = 0.99 if float(world_conf.max()) >= 1.0 else 0.0
    valid_grid = np.isfinite(world_points).all(axis=-1) & (world_conf >= conf_min)

    cam_fwd_m: dict[int, np.ndarray] = {}
    if extrinsic is not None:
        for s_idx in range(len(extrinsic)):
            R_cw = extrinsic[s_idx, :3, :3]
            fwd_raw = R_cw.T @ np.array([0.0, 0.0, 1.0], dtype=np.float64)
            fwd_a = fwd_raw @ R_total.T
            nrm = float(np.linalg.norm(fwd_a))
            cam_fwd_m[s_idx] = fwd_a / max(1e-6, nrm)

    # Load keyframe RGBs and build per-frame occlusion masks (props + doors + windows)
    loaded_frames: dict[int, np.ndarray] = {}
    occlusion_masks: dict[int, np.ndarray] = {}
    parsed_dets: list[dict[str, Any]] = []

    for f_ord, (frame_name, items) in enumerate(detections.items()):
        s_idx = _parse_frame_index(frame_name, f_ord)
        stem = Path(frame_name).stem
        if s_idx not in kf_map or stem not in masks_data or s_idx >= len(world_points):
            continue
        img_bgr = cv2.imread(str(kf_map[s_idx]))
        if img_bgr is None:
            continue
        fmasks = masks_data[stem]
        h_img, w_img = fmasks.shape[-2:]
        if img_bgr.shape[:2] != (h_img, w_img):
            img_bgr = cv2.resize(img_bgr, (w_img, h_img), interpolation=cv2.INTER_AREA)
        loaded_frames[s_idx] = img_bgr

        occ = np.zeros((h_img, w_img), dtype=bool)
        filtered = filter_frame_detections(items, (h_img, w_img))
        for det_idx, canon_label, it in filtered:
            if det_idx >= len(fmasks):
                continue
            mask_orig = np.asarray(fmasks[det_idx], dtype=bool)
            if canon_label in PROP_LABELS or canon_label in {"door", "window"}:
                occ |= mask_orig

            vmask = map_mask_to_vggt(mask_orig, (h_vggt, w_vggt), mode=vggt_mode)
            px = vmask & valid_grid[s_idx]
            if int(px.sum()) < 40:
                continue
            pts_raw = world_points[s_idx][px].astype(np.float64)
            pts_m = pts_raw @ R_total.T
            pts_m[:, 1] -= floor_y_raw
            pts_m *= scale
            parsed_dets.append({
                "frame_idx": s_idx,
                "label": canon_label,
                "score": float(it.get("score", 0.0)),
                "box_xyxy": tuple(float(v) for v in it["box_xyxy"]),
                "mask_orig": mask_orig,
                "pts_m": pts_m,
                "med_m": np.median(pts_m, axis=0),
            })
        # Dilate occlusion mask slightly so furniture silhouette edges never leak onto walls/floor
        occlusion_masks[s_idx] = cv2.dilate(occ.astype(np.uint8), np.ones((7, 7), dtype=np.uint8), iterations=1) > 0

    # 1. Floor texture extraction (3D planar homography rectification + brightness match to clean central tiles)
    best_floor_patch: np.ndarray | None = None
    best_floor_score = -1.0
    floor_origin = np.array([0.0, float(manifest["floor"].get("y", 0.0)), 0.0], dtype=np.float64)
    # Sample global clean floor brightness from all floor frames so dark doormat shadows never win
    floor_vals: list[float] = []
    for d in parsed_dets:
        if d["label"] == "floor":
            cm = d["mask_orig"] & (~occlusion_masks[d["frame_idx"]])
            if int(np.count_nonzero(cm)) >= 100:
                px_l = cv2.cvtColor(loaded_frames[d["frame_idx"]], cv2.COLOR_BGR2GRAY)[cm]
                floor_vals.append(float(np.percentile(px_l, 75)))
    target_floor_l = float(np.percentile(floor_vals, 80)) if floor_vals else 175.0

    for d in parsed_dets:
        if d["label"] != "floor":
            continue
        s_idx = d["frame_idx"]
        clean_mask = d["mask_orig"] & (~occlusion_masks[s_idx])
        rect = _rectified_planar_crop(
            loaded_frames[s_idx],
            clean_mask,
            world_points[s_idx],
            valid_grid[s_idx],
            R_total,
            floor_y_raw,
            scale,
            vggt_mode,
            plane_origin=floor_origin,
            axis_u=np.array([1.0, 0.0, 0.0], dtype=np.float64),
            axis_v=np.array([0.0, 0.0, 1.0], dtype=np.float64),
            plane_normal=np.array([0.0, 1.0, 0.0], dtype=np.float64),
            out_size=tile_size,
            perp_tol_m=0.22,
            min_side_px=30,
            flip_v_output=False,
        )
        if rect is not None:
            patch, _, sc_rect = rect
            med_l = float(np.median(cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)))
            bright_bonus = (min(1.15, max(0.30, med_l / max(80.0, target_floor_l)))) ** 2
            score = sc_rect * max(0.3, d["score"]) * bright_bonus
        else:
            crop = _largest_clean_mask_crop(loaded_frames[s_idx], clean_mask, min_side=28)
            if crop is None:
                continue
            patch = crop
            med_l = float(np.median(cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)))
            bright_bonus = (min(1.15, max(0.25, med_l / max(80.0, target_floor_l)))) ** 2
            score = float(crop.shape[0] * crop.shape[1]) * d["score"] * 0.25 * bright_bonus
        if score > best_floor_score:
            best_floor_score = score
            best_floor_patch = patch

    if best_floor_patch is not None:
        floor_delit = delight_patch_bgr(best_floor_patch, strength=0.88, min_target_l=min(200.0, max(85.0, target_floor_l * 0.92)))
        floor_tiled = make_tileable_patch(floor_delit, out_size=tile_size, smooth_plain_wall=True)
    else:
        floor_tiled = _synthesize_fallback_patch(manifest.get("floor", {}).get("color_rgba"), "floor", size=tile_size)
    tex_manifest["floor"] = _save_pbr_bundle(floor_tiled, tex_root, "floor", "textures", "floor")

    # 2. Per-wall texture extraction (3D planar homography + ortho angle + multi-wall room coherence)
    dominant_wall_tiled: np.ndarray | None = None
    dominant_wall_score = -1.0
    dominant_detail_energy = 0.0
    wall_raw_patches: dict[str, tuple[float, float, np.ndarray]] = {}
    ceil_h = float(manifest.get("ceiling_height_m", 2.65))

    for w_cfg in manifest.get("walls", []):
        wid = w_cfg["id"]
        wx0, wz0 = [float(v) for v in w_cfg["start_xz"]]
        wx1, wz1 = [float(v) for v in w_cfg["end_xz"]]
        dx, dz = wx1 - wx0, wz1 - wz0
        wlen = math.hypot(dx, dz)
        if wlen < 1e-4:
            continue
        ux, uz = dx / wlen, dz / wlen
        in_x, in_z = uz, -ux

        best_w_score = -1.0
        best_w_crop: np.ndarray | None = None
        for d in parsed_dets:
            if d["label"] != "wall":
                continue
            pts = d["pts_m"]
            s_along = (pts[:, 0] - wx0) * ux + (pts[:, 2] - wz0) * uz
            perp = np.abs((pts[:, 0] - wx0) * in_x + (pts[:, 2] - wz0) * in_z)
            on_wall = (s_along >= -0.25) & (s_along <= wlen + 0.25) & (perp <= 0.35)
            frac_on_wall = float(np.mean(on_wall))
            if frac_on_wall < 0.20:
                continue

            s_idx = d["frame_idx"]
            clean_mask = d["mask_orig"] & (~occlusion_masks[s_idx])
            ortho = 1.0
            if s_idx in cam_fwd_m:
                cf = cam_fwd_m[s_idx]
                dot_wall = float(cf[0] * (-in_x) + cf[2] * (-in_z))
                ortho = max(0.25, 0.5 + 0.8 * dot_wall)

            rect = _rectified_planar_crop(
                loaded_frames[s_idx],
                clean_mask,
                world_points[s_idx],
                valid_grid[s_idx],
                R_total,
                floor_y_raw,
                scale,
                vggt_mode,
                plane_origin=np.array([wx0, float(manifest["floor"].get("y", 0.0)), wz0], dtype=np.float64),
                axis_u=np.array([ux, 0.0, uz], dtype=np.float64),
                axis_v=np.array([0.0, 1.0, 0.0], dtype=np.float64),
                plane_normal=np.array([in_x, 0.0, in_z], dtype=np.float64),
                out_size=tile_size,
                perp_tol_m=0.30,
                min_side_px=34,
                u_bounds=(-0.25, wlen + 0.25),
                v_bounds=(0.05, ceil_h + 0.15),
                flip_v_output=True,
            )
            if rect is not None:
                crop, _, sc_rect = rect
                cand_score = sc_rect * ortho * d["score"] * frac_on_wall
            else:
                crop = _largest_clean_mask_crop(loaded_frames[s_idx], clean_mask, min_side=40)
                if crop is None or min(crop.shape[:2]) < 40:
                    continue
                ch, cw = crop.shape[:2]
                if max(ch, cw) > 2.4 * min(ch, cw):
                    s_side = min(ch, cw)
                    y_c, x_c = ch // 2, cw // 2
                    crop = crop[max(0, y_c - s_side // 2):y_c + s_side // 2 + 1, max(0, x_c - s_side // 2):x_c + s_side // 2 + 1]
                cand_score = math.sqrt(float(crop.shape[0] * crop.shape[1])) * ortho * d["score"] * frac_on_wall * 0.22

            if cand_score > best_w_score:
                best_w_score = cand_score
                best_w_crop = crop

        if best_w_crop is not None:
            wall_delit = delight_patch_bgr(best_w_crop, strength=0.88, min_target_l=125.0)
            wall_tiled = make_tileable_patch(wall_delit, out_size=tile_size, smooth_plain_wall=True)
            mid_b = cv2.GaussianBlur(wall_tiled.astype(np.float32), (0, 0), sigmaX=max(3.5, tile_size / 32.0))
            detail_e = float(np.std(wall_tiled.astype(np.float32) - mid_b))
            wall_raw_patches[wid] = (best_w_score, detail_e, wall_tiled)
            if best_w_score > dominant_wall_score:
                dominant_wall_score = best_w_score
                dominant_wall_tiled = wall_tiled
                dominant_detail_energy = detail_e

    # Harmonize walls across same room: match brightness on plain drywall, share clean crisp tiles on tiled rooms
    dom_l = float(np.median(cv2.cvtColor(dominant_wall_tiled, cv2.COLOR_BGR2LAB)[:, :, 0])) if dominant_wall_tiled is not None else 175.0
    for w_cfg in manifest.get("walls", []):
        wid = w_cfg["id"]
        if wid in wall_raw_patches:
            w_sc, w_de, patch = wall_raw_patches[wid]
            if dominant_wall_tiled is not None and (w_sc < dominant_wall_score * 0.28 or (dominant_detail_energy >= 3.6 and w_de < 2.2)):
                patch = dominant_wall_tiled
            elif dominant_detail_energy < 3.4 and dominant_wall_tiled is not None:
                # Harmonize plain painted plaster brightness across shadowed corners
                lab_w = cv2.cvtColor(patch, cv2.COLOR_BGR2LAB).astype(np.float32)
                w_l = float(np.median(lab_w[:, :, 0]))
                if abs(w_l - dom_l) < 42.0:
                    lab_w[:, :, 0] = np.clip(lab_w[:, :, 0] + 0.65 * (dom_l - w_l), 20.0, 244.0)
                    patch = cv2.cvtColor(lab_w.astype(np.uint8), cv2.COLOR_LAB2BGR)
        elif dominant_wall_tiled is not None:
            patch = dominant_wall_tiled
        else:
            patch = _synthesize_fallback_patch(w_cfg.get("color_rgba"), "wall", size=tile_size)
        tex_manifest["walls"][wid] = _save_pbr_bundle(patch, tex_root / "walls", wid, "textures/walls", "wall")

    # 3. Door PBR material & casing trim color (separate inner door panel vs dark stone/wood doorframe)
    for w_cfg in manifest.get("walls", []):
        wx0, wz0 = [float(v) for v in w_cfg["start_xz"]]
        wx1, wz1 = [float(v) for v in w_cfg["end_xz"]]
        dx, dz = wx1 - wx0, wz1 - wz0
        wlen = math.hypot(dx, dz)
        ux, uz = (dx / wlen, dz / wlen) if wlen > 1e-4 else (1.0, 0.0)
        for op in w_cfg.get("openings", []):
            if op.get("type") != "door":
                continue
            did = op["id"]
            d_center_s = float(op["offset_m"]) + 0.5 * float(op["width_m"])
            door_xz = np.array([wx0 + ux * d_center_s, wz0 + uz * d_center_s])
            target_rgba = np.array((op.get("color_rgba") or [138, 92, 58, 255])[:3], dtype=np.float32)

            best_d_score = -1.0
            best_d_swatch: np.ndarray | None = None
            best_d_frame_rgba: list[int] | None = None
            for relax_dist in (False, True):
                for d in parsed_dets:
                    if d["label"] != "door":
                        continue
                    dist_xz = float(np.linalg.norm(d["med_m"][[0, 2]] - door_xz))
                    if not relax_dist and dist_xz > 1.35:
                        continue
                    s_idx = d["frame_idx"]
                    img_bgr = loaded_frames[s_idx]
                    h_img, w_img = img_bgr.shape[:2]
                    ys, xs = np.where(d["mask_orig"])
                    if len(xs) < 60:
                        continue
                    x_min, x_max = int(xs.min()), int(xs.max())
                    y_min, y_max = int(ys.min()), int(ys.max())
                    bw_d, bh_d = x_max - x_min + 1, y_max - y_min + 1
                    aspect = bh_d / max(1.0, float(bw_d))
                    is_full_door = (1.2 <= aspect <= 3.8 and bw_d >= 0.22 * w_img)
                    if relax_dist and not is_full_door:
                        continue

                    # Crop strict interior door panel (55% central width, 15..85% height) so black frames don't pollute
                    ix0, ix1 = x_min + int(0.22 * bw_d), x_min + int(0.78 * bw_d)
                    iy0, iy1 = y_min + int(0.15 * bh_d), y_min + int(0.85 * bh_d)
                    center_mask = d["mask_orig"].copy()
                    center_mask[:, :ix0] = False
                    center_mask[:, ix1:] = False
                    center_mask[:iy0, :] = False
                    center_mask[iy1:, :] = False
                    swatch = _largest_clean_mask_crop(img_bgr, center_mask, min_side=18)
                    if swatch is None or swatch.size == 0:
                        swatch = _largest_clean_mask_crop(img_bgr, d["mask_orig"], min_side=24)
                    if swatch is None or swatch.size == 0:
                        continue

                    aspect_bonus = 1.0 if is_full_door else 0.2
                    med_rgb = np.median(swatch.reshape(-1, 3), axis=0)[[2, 1, 0]].astype(np.float32)
                    col_diff = float(np.linalg.norm(med_rgb - target_rgba))
                    col_bonus = 1.0 / (1.0 + col_diff / 60.0)
                    sc = d["score"] * math.sqrt(float(bw_d * bh_d)) * aspect_bonus * col_bonus / (1.0 + dist_xz)
                    if sc > best_d_score:
                        best_d_score = sc
                        best_d_swatch = swatch
                        # Sample outer perimeter band (around doorframe jamb) for architectural trim color
                        outer = cv2.dilate(d["mask_orig"].astype(np.uint8), np.ones((15, 15), dtype=np.uint8), iterations=1) > 0
                        inner = cv2.dilate(d["mask_orig"].astype(np.uint8), np.ones((3, 3), dtype=np.uint8), iterations=1) > 0
                        jamb_ring = outer & (~inner)
                        if int(jamb_ring.sum()) >= 30:
                            jamb_px = img_bgr[jamb_ring][:, [2, 1, 0]]
                            jamb_l = 0.299 * jamb_px[:, 0] + 0.587 * jamb_px[:, 1] + 0.114 * jamb_px[:, 2]
                            # Prefer darker jamb surround over white wall overlap
                            dark_jamb = jamb_px[jamb_l <= float(np.percentile(jamb_l, 45))]
                            if len(dark_jamb) >= 12:
                                jm = np.median(dark_jamb, axis=0)
                                best_d_frame_rgba = [int(np.clip(round(float(v)), 34, 215)) for v in jm] + [255]
                if best_d_swatch is not None:
                    break

            door_finish = "wood"
            if best_d_swatch is not None:
                raw_rgb = best_d_swatch.reshape(-1, 3)[:, [2, 1, 0]].astype(np.float32)
                raw_med = np.median(raw_rgb, axis=0)
                raw_p75 = np.percentile(raw_rgb, 75, axis=0)
                is_white_painted_door = (
                    float(raw_p75.max()) >= 112.0
                    and float(raw_p75.max() - raw_p75.min()) <= 24.0
                    and float(raw_med.max() - raw_med.min()) <= 22.0
                )
                if is_white_painted_door:
                    door_finish = "painted"
                    door_rgba = [226, 229, 232, 255]
                else:
                    d_delit = delight_patch_bgr(best_d_swatch, strength=0.75, min_target_l=48.0)
                    door_rgba = _clean_median_rgba(d_delit, min_l=46)
                    # Reject cool slate-blue/green shadow bounce casts on stained wood doors
                    if door_rgba[2] > door_rgba[0] + 4 or (max(door_rgba[:3]) - min(door_rgba[:3]) <= 22 and door_rgba[1] >= door_rgba[0]):
                        door_rgba = [90, 63, 49, 255]
            else:
                door_rgba = [int(v) for v in (op.get("color_rgba") or [138, 92, 58, 255])]
                if max(door_rgba[:3]) - min(door_rgba[:3]) <= 18 and min(door_rgba[:3]) >= 105:
                    door_finish = "painted"
                    door_rgba = [226, 229, 232, 255]
            d_grain = _synthesize_wood_grain_patch(door_rgba, width=256, height=512)
            tex_manifest["doors"][did] = _save_pbr_bundle(
                d_grain,
                tex_root / "doors",
                did,
                "textures/doors",
                "door",
                primary_rgba=door_rgba,
                extra={
                    "finish": door_finish,
                    "frame_rgba": best_d_frame_rgba or [62, 58, 56, 255],
                },
            )

    # 4. Prop textures + SAM2 RGBA crops (merge same-frame category masks & exclude stacked clutter)
    hero_candidates: list[tuple[float, dict[str, Any], dict[str, Any]]] = []
    frame_cat_masks: dict[tuple[int, str], np.ndarray] = {}
    for det in parsed_dets:
        key = (det["frame_idx"], det["label"])
        frame_cat_masks[key] = (frame_cat_masks[key] | det["mask_orig"]) if key in frame_cat_masks else det["mask_orig"].copy()

    prop_surface_textures: dict[str, dict[str, Any]] = {}
    for prop in manifest.get("props", []):
        pid = prop["id"]
        pcat = prop["category"]
        pc = np.array(prop["center_xyz"], dtype=np.float64)
        w, h, d_sz = [float(v) for v in prop["size_whd"]]
        vol = max(0.05, w * h * d_sz)

        best_p_score = -1.0
        best_p_det: dict[str, Any] | None = None
        for det in parsed_dets:
            if det["label"] != pcat and not (pcat in {"desk", "table"} and det["label"] in {"desk", "table"}):
                continue
            dist = float(np.linalg.norm(det["med_m"][[0, 2]] - pc[[0, 2]]))
            if dist > max(0.85, 0.75 * max(w, d_sz)):
                continue
            m_area = float(np.count_nonzero(det["mask_orig"]))
            ys_p, xs_p = np.where(det["mask_orig"])
            box_area_p = max(1.0, float((int(xs_p.max()) - int(xs_p.min()) + 1) * (int(ys_p.max()) - int(ys_p.min()) + 1))) if len(xs_p) else 1.0
            fill_p = m_area / box_area_p
            # Reward frames that also observe blue bedspread or wide unoccluded surface area
            sc = det["score"] * math.sqrt(max(1.0, m_area)) * (0.4 + 0.6 * fill_p) / (1.0 + dist)
            if sc > best_p_score:
                best_p_score = sc
                best_p_det = det

        sec_rgba: list[int] | None = None
        sec_albedo_rel: str | None = None
        bed_cover_rel: str | None = None
        bed_cover_rgba: list[int] | None = None
        extra_prop: dict[str, Any] = {}

        if best_p_det is not None:
            s_idx = best_p_det["frame_idx"]
            img_bgr = loaded_frames[s_idx]

            # Union nearby same-category detections in the best frame (fixes bed wood-frame + blanket split)
            mask_p = best_p_det["mask_orig"].copy()
            for other in parsed_dets:
                if other["frame_idx"] == s_idx and other["label"] == best_p_det["label"]:
                    if np.any(mask_p & other["mask_orig"]) or float(np.linalg.norm(other["med_m"][[0, 2]] - best_p_det["med_m"][[0, 2]])) < 0.85:
                        mask_p |= other["mask_orig"]

            # Exclude overlapping foreground appliances/clutter so sink/microwave/laptop don't stain counters/beds
            clutter_cats = {"sink", "stove", "microwave", "tv"} if pcat in {"counter", "desk", "table", "bed"} else set()
            clean_p_mask = mask_p.copy()
            for oc_cat in clutter_cats:
                if (s_idx, oc_cat) in frame_cat_masks:
                    oc_dil = cv2.dilate(frame_cat_masks[(s_idx, oc_cat)].astype(np.uint8), np.ones((7, 7), dtype=np.uint8), iterations=1) > 0
                    if int(np.count_nonzero(clean_p_mask & (~oc_dil))) >= 80:
                        clean_p_mask &= (~oc_dil)

            crop = _largest_clean_mask_crop(img_bgr, clean_p_mask, min_side=20)
            if crop is None:
                ys, xs = np.where(clean_p_mask)
                if len(xs) >= 20:
                    crop = img_bgr[int(ys.min()):int(ys.max()) + 1, int(xs.min()):int(xs.max()) + 1]
            is_dark_cat = pcat in {"refrigerator", "stove", "microwave", "tv", "desk"}
            target_l_prop = 32.0 if is_dark_cat else 64.0
            if crop is not None and crop.size > 0:
                p_delit = delight_patch_bgr(crop, strength=0.68, min_target_l=target_l_prop)
                p_resized = make_tileable_patch(p_delit, out_size=tile_size)
            else:
                p_resized = _synthesize_fallback_patch(prop.get("color_rgba"), "prop", size=tile_size)

            if pcat == "counter":
                # Sample granite slab top (upper 22% of counter mask) separately from wood drawers below
                ys_c, _ = np.where(clean_p_mask)
                if len(ys_c) >= 40:
                    top_band = clean_p_mask.copy()
                    top_band[int(np.percentile(ys_c, 22)):, :] = False
                    if (s_idx, "cabinet") in frame_cat_masks:
                        top_band &= (~frame_cat_masks[(s_idx, "cabinet")])
                    if int(np.count_nonzero(top_band)) >= 40:
                        slab_px = img_bgr[top_band][:, [2, 1, 0]].astype(np.float32)
                        luma_s = 0.299 * slab_px[:, 0] + 0.587 * slab_px[:, 1] + 0.114 * slab_px[:, 2]
                        # Trim extreme white reflections/bowls to recover true granite slab hue
                        mid_slab = slab_px[luma_s <= float(np.percentile(luma_s, 65))]
                        if len(mid_slab) >= 25:
                            s_med = np.median(mid_slab, axis=0)
                            extra_prop["slab_rgba"] = [int(np.clip(round(float(v)), 34, 210)) for v in s_med] + [255]

                for other in parsed_dets:
                    if other["frame_idx"] == s_idx and other["label"] == "cabinet":
                        dist_c = float(np.linalg.norm(other["med_m"][[0, 2]] - pc[[0, 2]]))
                        if dist_c <= max(1.2, 0.75 * max(w, d_sz)):
                            c_crop = _largest_clean_mask_crop(img_bgr, other["mask_orig"], min_side=20)
                            if c_crop is not None and c_crop.size > 0:
                                c_delit = delight_patch_bgr(c_crop, strength=0.72, min_target_l=56.0)
                                c_tiled = make_tileable_patch(c_delit, out_size=tile_size)
                                # Exclude bright chrome handles when measuring brown/wood cabinet door base color
                                c_rgb = c_tiled.reshape(-1, 3)[:, [2, 1, 0]].astype(np.float32)
                                c_l = 0.299 * c_rgb[:, 0] + 0.587 * c_rgb[:, 1] + 0.114 * c_rgb[:, 2]
                                c_base = c_rgb[c_l <= float(np.percentile(c_l, 70))]
                                c_med = np.median(c_base if len(c_base) >= 20 else c_rgb, axis=0)
                                sec_rgba = [int(np.clip(round(float(v)), 42, 220)) for v in c_med] + [255]
                                sec_path = tex_root / "props" / f"{pid}_cabinet_albedo.png"
                                sec_path.parent.mkdir(parents=True, exist_ok=True)
                                Image.fromarray(cv2.cvtColor(c_tiled, cv2.COLOR_BGR2RGB)).save(sec_path, format="PNG")
                                sec_albedo_rel = f"textures/props/{sec_path.name}"
                                break

            elif pcat == "bed":
                # Colour-independent material-aware selection across all bed views (Engine V2.5 Phase 7).
                # Ranks candidate crops by texture energy MEASURED INSIDE the extracted rectangular crop
                # itself (never a border edge!) so a uniform wooden footboard with a sliver of sheet at
                # its edge can never beat an actual full patterned/woven mattress sheet — regardless of hue.
                best_wood_rgba: list[int] | None = None
                best_score = -1.0
                best_cov_patch: np.ndarray | None = None
                best_cov_rgba: list[int] | None = None
                best_basis = "none"

                for fd_idx, f_img in loaded_frames.items():
                    if (fd_idx, "bed") not in frame_cat_masks:
                        continue
                    f_bed = frame_cat_masks[(fd_idx, "bed")]
                    for oc_cat in ("tv", "laptop", "chair"):
                        if (fd_idx, oc_cat) in frame_cat_masks:
                            f_bed = f_bed & (~frame_cat_masks[(fd_idx, oc_cat)])
                    ys_b, _ = np.where(f_bed)
                    if len(ys_b) < 250:
                        continue

                    target_cov_mask, _raw_score, basis = _score_bed_fabric_region(f_img, f_bed)
                    # Evaluate ONLY the coherent region returned by _score_bed_fabric_region
                    # (plus its complement only when border contrast didn't already cluster fabric),
                    # scoring with interior MEDIAN Laplacian so a mixed wood+floral strip cannot win!
                    ys_fb, _ = np.where(f_bed)
                    fb_ymin, fb_yspan = float(ys_fb.min()), max(1.0, float(ys_fb.max() - ys_fb.min()))
                    candidates = [(target_cov_mask, basis)]
                    if basis != "material_cluster_fabric":
                        candidates.append((f_bed & (~target_cov_mask), "complement_texture_energy"))
                    for cand_mask, cand_basis in candidates:
                        if int(np.count_nonzero(cand_mask)) < 400:
                            continue
                        cov_crop = _largest_clean_mask_crop(f_img, cand_mask, min_side=56)
                        if cov_crop is None or cov_crop.size == 0:
                            cov_crop = _largest_clean_mask_crop(f_img, cand_mask, min_side=28)
                        if cov_crop is None or cov_crop.size == 0:
                            continue
                        # Check vertical centroid of candidate inside bed mask to skip extreme footboard bands
                        ys_cm, _ = np.where(cand_mask)
                        rel_y = (float(np.median(ys_cm)) - fb_ymin) / fb_yspan
                        if rel_y > 0.78:
                            continue
                        cg = cv2.cvtColor(cov_crop, cv2.COLOR_BGR2GRAY).astype(np.float32)
                        ch, cw = cg.shape[:2]
                        ci = cg[ch // 5 : max(ch // 5 + 2, 4 * ch // 5), cw // 5 : max(cw // 5 + 2, 4 * cw // 5)]
                        c_lap_med = float(np.median(np.abs(cv2.Laplacian(ci, cv2.CV_32F, ksize=3))))
                        c_int_std = float(np.std(ci))
                        # Homogeneity guard: penalize crops that mix a flat footboard half with a patterned top strip
                        top_std = float(np.std(ci[: max(2, ci.shape[0] // 2), :]))
                        bot_std = float(np.std(ci[ci.shape[0] // 2 :, :]))
                        mix_ratio = min(top_std, bot_std) / max(1.0, max(top_std, bot_std))
                        homog_w = 0.5 + 0.5 * mix_ratio
                        crop_area = float(cov_crop.shape[0] * cov_crop.shape[1])
                        min_dim = float(min(ch, cw))
                        # Engine V2.6.1: mild upscale penalty so crisp native-scale crops beat small
                        # stretched patches (keeps motif scale realistic & reduces softness; zero hue bias).
                        upscale_ratio = float(tile_size) / max(1.0, min_dim)
                        upscale_penalty = 1.0 / (1.0 + 0.25 * max(0.0, upscale_ratio - 1.5))
                        crop_score = homog_w * upscale_penalty * (crop_area ** 0.5) * (0.25 + 0.28 * c_lap_med + 0.08 * c_int_std)
                        if crop_score > best_score:
                            # Use the central 60% for dominant color so border bleed never skews albedo
                            crgb = cov_crop[ch // 5 : max(ch // 5 + 2, 4 * ch // 5), cw // 5 : max(cw // 5 + 2, 4 * cw // 5), [2, 1, 0]].reshape(-1, 3).astype(np.float32)
                            cov_med = np.median(crgb, axis=0)
                            best_score = crop_score
                            best_basis = cand_basis
                            best_cov_rgba = [int(np.clip(round(float(v)), 28, 235)) for v in cov_med] + [255]
                            # When source patch is significantly smaller than tile_size, limit upscale
                            # to 2x native and blend half-shifted seams with a smooth cosine window so
                            # fabric motif scale stays natural without hard checkerboard borders.
                            patch_target = tile_size if min_dim >= tile_size * 0.5 else max(128, min(tile_size, int(min_dim * 2.0)))
                            rect_patch = make_tileable_patch(delight_patch_bgr(cov_crop, strength=0.65, min_target_l=72.0), out_size=patch_target)
                            if patch_target < tile_size:
                                rep = max(1, int(np.ceil(tile_size / float(patch_target))))
                                tiled = np.tile(rect_patch, (rep, rep, 1))[:tile_size, :tile_size].astype(np.float32)
                                # Half-period rolled cosine crossfade eliminates obvious grid lines while keeping crispness
                                shifted = np.roll(np.roll(tiled, patch_target // 2, axis=0), patch_target // 2, axis=1)
                                wy = (0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(tile_size) / float(patch_target))).astype(np.float32)
                                wx = (0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(tile_size) / float(patch_target))).astype(np.float32)
                                w2 = (0.72 + 0.28 * np.outer(wy, wx))[:, :, None]
                                blended = np.clip(tiled * w2 + shifted * (1.0 - w2), 0, 255).astype(np.uint8)
                                best_cov_patch = blended
                            else:
                                best_cov_patch = rect_patch
                            extra_prop["bedcover_source_frame"] = int(fd_idx)
                            extra_prop["bedcover_crop_hw"] = [int(ch), int(cw)]
                            extra_prop["bedcover_upscale_ratio"] = round(upscale_ratio, 2)
                            extra_prop["bedcover_laplacian_med"] = round(c_lap_med, 2)
                            extra_prop["bedcover_material_confidence"] = round(min(0.95, max(0.25, 0.45 * homog_w + 0.35 * min(1.0, c_lap_med / 12.0) + 0.20 * min(1.0, min_dim / 180.0))), 3)

                            frame_mask = f_bed & (~cand_mask)
                            if int(np.count_nonzero(frame_mask)) >= 120:
                                w_crop = _largest_clean_mask_crop(f_img, frame_mask, min_side=14)
                                if w_crop is not None:
                                    best_wood_rgba = _clean_median_rgba(delight_patch_bgr(w_crop, min_target_l=90.0), min_l=68)
                extra_prop["bedcover_selection_basis"] = best_basis

                if best_wood_rgba is not None:
                    sec_rgba = best_wood_rgba
                if best_cov_rgba is not None:
                    bed_cover_rgba = best_cov_rgba
                if best_cov_patch is not None:
                    cov_path = tex_root / "props" / f"{pid}_bedcover_albedo.png"
                    cov_path.parent.mkdir(parents=True, exist_ok=True)
                    Image.fromarray(cv2.cvtColor(best_cov_patch, cv2.COLOR_BGR2RGB)).save(cov_path, format="PNG")
                    bed_cover_rel = f"textures/props/{cov_path.name}"
                    extra_prop["bedcover_albedo"] = bed_cover_rel

            if pcat in TRIPOSR_ELIGIBLE_CATEGORIES:
                prio = HERO_PRIORITY_CATEGORIES.get(pcat, 0.80) * float(prop.get("confidence", 0.5)) * (vol ** 0.25)
                hero_candidates.append((prio, prop, best_p_det))
        else:
            p_resized = _synthesize_fallback_patch(prop.get("color_rgba"), "prop", size=tile_size)

        prop["texture_source"] = "blended" if best_p_det is not None and crop is not None and crop.size else "synthesized"

        min_l_prop = 22 if pcat in {"refrigerator", "stove", "microwave", "tv", "desk"} else (38 if pcat in {"cabinet", "wardrobe", "chair", "counter"} else 55)
        prim_rgba = (
            bed_cover_rgba
            if (pcat == "bed" and bed_cover_rgba is not None)
            else extra_prop.get("slab_rgba") or _clean_median_rgba(p_resized, min_l=min_l_prop)
        )
        surf_kind = (
            "counter" if pcat == "counter"
            else ("fabric" if pcat in {"bed", "sofa", "rug"}
                  else ("wood" if pcat in {"desk", "table", "cabinet", "wardrobe", "bookshelf"}
                        else "prop"))
        )
        prop_surface_textures[pid] = _save_pbr_bundle(
            p_resized,
            tex_root / "props",
            pid,
            "textures/props",
            surf_kind,
            primary_rgba=prim_rgba,
            secondary_rgba=sec_rgba,
            secondary_albedo_rel=sec_albedo_rel,
            extra=extra_prop or None,
        )

    # Unify kitchen granite slab & cabinet wood tone across connected counters so counters match cleanly
    counter_ids = [p["id"] for p in manifest.get("props", []) if p.get("category") == "counter" and p["id"] in prop_surface_textures]
    if counter_ids:
        slab_cands = [prop_surface_textures[cid]["primary_rgba"] for cid in counter_ids if prop_surface_textures[cid].get("slab_rgba")]
        best_slab_rgba = slab_cands[0] if slab_cands else prop_surface_textures[counter_ids[0]]["primary_rgba"]
        cab_cands = [prop_surface_textures[cid]["secondary_rgba"] for cid in counter_ids if prop_surface_textures[cid].get("secondary_rgba")]
        best_cab_rgba = cab_cands[0] if cab_cands else [105, 86, 76, 255]
        for cid in counter_ids:
            prop_surface_textures[cid]["primary_rgba"] = best_slab_rgba
            if prop_surface_textures[cid].get("secondary_rgba") is None:
                prop_surface_textures[cid]["secondary_rgba"] = best_cab_rgba

    tex_manifest["props"] = prop_surface_textures

    hero_candidates.sort(key=lambda x: x[0], reverse=True)
    for _, prop, best_det in hero_candidates[:max_triposr_crops]:
        pid = prop["id"]
        s_idx = best_det["frame_idx"]
        # Union any overlapping same-category masks in this frame (e.g. mattress + headboard detections)
        merged_mask = best_det["mask_orig"].copy()
        for other in parsed_dets:
            if other["frame_idx"] == s_idx and other["label"] == best_det["label"]:
                if np.any(merged_mask & other["mask_orig"]) or float(np.linalg.norm(other["med_m"][[0, 2]] - best_det["med_m"][[0, 2]])) < 0.75:
                    merged_mask |= other["mask_orig"]
        rgba_img = _extract_rgba_crop_for_triposr(
            loaded_frames[s_idx],
            merged_mask,
            best_det["box_xyxy"],
            out_size=512,
        )
        crop_path = triposr_dir / f"{pid}.png"
        rgba_img.save(crop_path, format="PNG")
        tex_manifest["triposr_crops"][pid] = f"triposr_crops/{pid}.png"

    manifest["realistic_textures"] = tex_manifest
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract and de-light Realistic PBR textures for Walk2World")
    parser.add_argument("phase0_dir", help="Directory with scene_manifest.json, vggt_out.npz, masks.npz, detections.json")
    parser.add_argument("--manifest", default=None, help="Path to scene_manifest.json (defaults to <phase0_dir>/scene_manifest.json)")
    parser.add_argument("--keyframes-dir", default=None, help="Optional keyframes directory")
    parser.add_argument("--video", default=None, help="Optional source .mp4 video if keyframes/ are not yet extracted")
    parser.add_argument("--max-hero-crops", type=int, default=5, help="Number of TripoSR hero prop RGBA crops to save")
    args = parser.parse_args()

    phase0_dir = Path(args.phase0_dir)
    manifest_path = Path(args.manifest) if args.manifest else (phase0_dir / "scene_manifest.json")
    with manifest_path.open("r", encoding="utf-8") as f:
        manifest = json.load(f)

    updated = extract_realistic_textures(
        phase0_dir,
        manifest,
        keyframes_dir=args.keyframes_dir,
        video_path=args.video,
        max_triposr_crops=args.max_hero_crops,
    )
    atomic_json(manifest_path, updated)
    print(f"Extracted Realistic PBR textures to {phase0_dir / 'textures'} (source={updated['realistic_textures']['source']})")


if __name__ == "__main__":
    main()

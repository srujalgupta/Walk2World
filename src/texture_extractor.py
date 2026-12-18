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
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from src.preflight_check import extract_sharp_keyframes
from src.scene_reconstructor import (
    LiftedDetection,
    PROP_LABELS,
    _max_true_rect,
    _parse_frame_index,
    _rotate_y_matrix,
    compute_leveling_transform,
    filter_frame_detections,
    fit_floor_plane_ransac,
    infer_vggt_preprocess_mode,
    map_mask_to_vggt,
    estimate_manhattan_yaw,
)

HERO_PRIORITY_CATEGORIES = {
    "bed": 1.40,
    "sofa": 1.35,
    "refrigerator": 1.25,
    "desk": 1.20,
    "table": 1.15,
    "chair": 1.10,
    "stove": 1.05,
    "sink": 1.05,
    "microwave": 1.00,
    "cabinet": 0.95,
    "wardrobe": 0.95,
    "tv": 0.90,
    "lamp": 0.85,
}


def delight_patch_bgr(
    patch_bgr: np.ndarray,
    valid_mask: np.ndarray | None = None,
    strength: float = 0.85,
    min_target_l: float = 48.0,
) -> np.ndarray:
    """Remove uneven shadows and lighting gradients in LAB space while preserving true albedo & texture."""
    if patch_bgr.size == 0:
        return patch_bgr

    img = patch_bgr.copy()
    if valid_mask is not None and valid_mask.shape[:2] == img.shape[:2]:
        missing = (~valid_mask.astype(bool)).astype(np.uint8) * 255
        if 0 < int(np.count_nonzero(missing)) < img.shape[0] * img.shape[1]:
            img = cv2.inpaint(img, missing, 3, cv2.INPAINT_TELEA)

    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    L, a, b = cv2.split(lab)
    h, w = L.shape[:2]

    # Estimate smooth low-frequency illumination field via morphological close + Gaussian blur
    k_morph = max(5, (min(h, w) // 16) | 1)
    closed = cv2.morphologyEx(L, cv2.MORPH_CLOSE, np.ones((k_morph, k_morph), dtype=np.float32))
    sigma_x = max(8.0, float(w) * 0.13)
    sigma_y = max(8.0, float(h) * 0.13)
    illum = cv2.GaussianBlur(closed, (0, 0), sigmaX=sigma_x, sigmaY=sigma_y, borderType=cv2.BORDER_REFLECT)
    illum = np.maximum(illum, 28.0)

    # Preserve overall natural brightness while lifting pitch-dark captures for clean PBR relighting
    target_l = float(np.clip(np.median(L), min_target_l, 222.0))
    l_norm = np.clip(L * (target_l / illum), 10.0, 245.0)
    l_delit = np.clip(strength * l_norm + (1.0 - strength) * L, 8.0, 245.0)

    # Softly flatten extreme chromatic shadow/glare shifts on low-frequency chroma
    a_blur = cv2.GaussianBlur(a, (0, 0), sigmaX=sigma_x, sigmaY=sigma_y, borderType=cv2.BORDER_REFLECT)
    b_blur = cv2.GaussianBlur(b, (0, 0), sigmaX=sigma_x, sigmaY=sigma_y, borderType=cv2.BORDER_REFLECT)
    a_out = np.clip(a - 0.30 * (a_blur - float(np.median(a))), 0.0, 255.0)
    b_out = np.clip(b - 0.30 * (b_blur - float(np.median(b))), 0.0, 255.0)

    merged = cv2.merge([l_delit, a_out, b_out]).astype(np.uint8)
    return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)


def make_tileable_patch(patch_bgr: np.ndarray, out_size: int = 512) -> np.ndarray:
    """Turn a wall/floor crop into a seamless tileable texture while keeping the central 72% razor-sharp."""
    h_in, w_in = patch_bgr.shape[:2]
    interp = cv2.INTER_LANCZOS4 if max(h_in, w_in) < out_size else cv2.INTER_AREA
    sq = cv2.resize(patch_bgr, (out_size, out_size), interpolation=interp).astype(np.float32)

    # Subtle contrast-preserving micro-sharpen so tile grout & grain stay crisp
    blurred = cv2.GaussianBlur(sq, (0, 0), sigmaX=1.1, sigmaY=1.1)
    sq = np.clip(sq + 0.22 * (sq - blurred), 0.0, 255.0)

    half = out_size // 2
    shifted = np.roll(np.roll(sq, half, axis=0), half, axis=1)

    border = max(4, int(round(0.14 * out_size)))
    w1d = np.ones(out_size, dtype=np.float32)
    ramp = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, border, dtype=np.float32)))
    w1d[:border] = ramp
    w1d[-border:] = ramp[::-1]
    w2d = np.outer(w1d, w1d)[:, :, None]

    blended = sq * w2d + shifted * (1.0 - w2d)
    return np.clip(blended, 0.0, 255.0).astype(np.uint8)


def synthesize_pbr_maps(
    albedo_bgr: np.ndarray,
    surface_kind: str = "wall",
    base_roughness: float | None = None,
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Generate (albedo_rgb, metallic_roughness_rgb, normal_rgb) PIL Images compliant with glTF 2.0."""
    rgb = cv2.cvtColor(albedo_bgr, cv2.COLOR_BGR2RGB)
    gray = cv2.cvtColor(albedo_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)

    default_r = {"floor": 0.58, "wall": 0.86, "door": 0.62, "prop": 0.68}.get(surface_kind, 0.78)
    r_center = (base_roughness if base_roughness is not None else default_r) * 255.0
    # Micro-roughness modulated lightly around target roughness (darker grooves slightly rougher)
    rough_g = np.clip(r_center - 0.22 * (gray - float(np.mean(gray))), 35.0, 248.0).astype(np.uint8)
    mr_rgb = np.stack([np.full_like(rough_g, 255), rough_g, np.zeros_like(rough_g)], axis=-1)

    # Tangent-space normal map from gentle Sobel height field
    smooth_gray = cv2.GaussianBlur(gray, (3, 3), 0.7)
    strength = {"floor": 0.028, "wall": 0.018, "door": 0.025, "prop": 0.025}.get(surface_kind, 0.020)
    gx = cv2.Sobel(smooth_gray, cv2.CV_32F, 1, 0, ksize=3) * strength
    gy = cv2.Sobel(smooth_gray, cv2.CV_32F, 0, 1, ksize=3) * strength
    nz = np.ones_like(smooth_gray)
    nrm = np.stack([-gx, -gy, nz], axis=-1)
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
        return np.array(align["r_total"], dtype=np.float64), float(align["floor_y_raw"]), scale, mode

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


def extract_realistic_textures(
    phase0_dir: str | Path,
    manifest: dict[str, Any],
    *,
    keyframes_dir: str | Path | None = None,
    video_path: str | Path | None = None,
    out_dir: str | Path | None = None,
    max_triposr_crops: int = 5,
    tile_size: int = 512,
) -> dict[str, Any]:
    """Extract & de-light realistic PBR textures for floor, walls, doors, and props + TripoSR hero crops."""
    root = Path(phase0_dir)
    tex_root = Path(out_dir) if out_dir is not None else (root / "textures")
    triposr_dir = root / "triposr_crops"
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

    # 1. Floor texture extraction (cleanest unoccluded floor patch + de-light + tile)
    best_floor_patch: np.ndarray | None = None
    best_floor_score = -1.0
    for d in parsed_dets:
        if d["label"] != "floor":
            continue
        s_idx = d["frame_idx"]
        clean_mask = d["mask_orig"] & (~occlusion_masks[s_idx])
        crop = _largest_clean_mask_crop(loaded_frames[s_idx], clean_mask, min_side=28)
        if crop is None:
            continue
        score = float(crop.shape[0] * crop.shape[1]) * d["score"]
        if score > best_floor_score:
            best_floor_score = score
            best_floor_patch = crop

    if best_floor_patch is not None:
        floor_delit = delight_patch_bgr(best_floor_patch, strength=0.86, min_target_l=105.0)
        floor_tiled = make_tileable_patch(floor_delit, out_size=tile_size)
    else:
        floor_tiled = _synthesize_fallback_patch(manifest.get("floor", {}).get("color_rgba"), "floor", size=tile_size)
    tex_manifest["floor"] = _save_pbr_bundle(floor_tiled, tex_root, "floor", "textures", "floor")

    # 2. Per-wall texture extraction (orthogonal cam angle + clean unoccluded wall crop + de-light + tile)
    dominant_wall_tiled: np.ndarray | None = None
    dominant_wall_score = -1.0
    wall_raw_patches: dict[str, tuple[float, np.ndarray]] = {}

    for w_cfg in manifest.get("walls", []):
        wid = w_cfg["id"]
        wx0, wz0 = [float(v) for v in w_cfg["start_xz"]]
        wx1, wz1 = [float(v) for v in w_cfg["end_xz"]]
        dx, dz = wx1 - wx0, wz1 - wz0
        wlen = math.hypot(dx, dz)
        if wlen < 1e-4:
            continue
        ux, uz = dx / wlen, dz / wlen
        # Clockwise wall inward normal is (uz, -ux); camera faces wall orthogonally when cam_fwd dot (-inward) -> +1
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
            crop = _largest_clean_mask_crop(loaded_frames[s_idx], clean_mask, min_side=40)
            if crop is None or min(crop.shape[:2]) < 40:
                continue
            # Trim extreme aspect strips so door jambs don't stretch horizontally across a whole wall
            ch, cw = crop.shape[:2]
            if max(ch, cw) > 2.4 * min(ch, cw):
                s_side = min(ch, cw)
                y_c, x_c = ch // 2, cw // 2
                crop = crop[max(0, y_c - s_side // 2):y_c + s_side // 2 + 1, max(0, x_c - s_side // 2):x_c + s_side // 2 + 1]

            ortho = 1.0
            if s_idx in cam_fwd_m:
                cf = cam_fwd_m[s_idx]
                dot_wall = float(cf[0] * (-in_x) + cf[2] * (-in_z))
                ortho = max(0.25, 0.5 + 0.8 * dot_wall)

            cand_score = math.sqrt(float(crop.shape[0] * crop.shape[1])) * ortho * d["score"] * frac_on_wall
            if cand_score > best_w_score:
                best_w_score = cand_score
                best_w_crop = crop

        if best_w_crop is not None:
            wall_delit = delight_patch_bgr(best_w_crop, min_target_l=110.0)
            wall_tiled = make_tileable_patch(wall_delit, out_size=tile_size)
            wall_raw_patches[wid] = (best_w_score, wall_tiled)
            if best_w_score > dominant_wall_score:
                dominant_wall_score = best_w_score
                dominant_wall_tiled = wall_tiled

    for w_cfg in manifest.get("walls", []):
        wid = w_cfg["id"]
        if wid in wall_raw_patches:
            patch = wall_raw_patches[wid][1]
        elif dominant_wall_tiled is not None:
            patch = dominant_wall_tiled
        else:
            patch = _synthesize_fallback_patch(w_cfg.get("color_rgba"), "wall", size=tile_size)
        tex_manifest["walls"][wid] = _save_pbr_bundle(patch, tex_root / "walls", wid, "textures/walls", "wall")

    # 3. Door PBR material (extract clean de-lit wood color swatch and synthesize seamless wood grain instead of pasting a raw cropped door photo)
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
                    swatch = _largest_clean_mask_crop(img_bgr, d["mask_orig"], min_side=24)
                    if swatch is None or swatch.size == 0:
                        continue
                    ys, xs = np.where(d["mask_orig"])
                    if len(xs) < 60:
                        continue
                    bw_d, bh_d = int(xs.max()) - int(xs.min()) + 1, int(ys.max()) - int(ys.min()) + 1
                    aspect = bh_d / max(1.0, float(bw_d))
                    is_full_door = (1.2 <= aspect <= 3.8 and bw_d >= 0.22 * w_img)
                    if relax_dist and not is_full_door:
                        continue
                    aspect_bonus = 1.0 if is_full_door else 0.2
                    med_rgb = np.median(swatch.reshape(-1, 3), axis=0)[[2, 1, 0]].astype(np.float32)
                    col_diff = float(np.linalg.norm(med_rgb - target_rgba))
                    col_bonus = 1.0 / (1.0 + col_diff / 60.0)
                    sc = d["score"] * math.sqrt(float(bw_d * bh_d)) * aspect_bonus * col_bonus / (1.0 + dist_xz)
                    if sc > best_d_score:
                        best_d_score = sc
                        best_d_swatch = swatch
                if best_d_swatch is not None:
                    break

            if best_d_swatch is not None:
                raw_med = np.median(best_d_swatch.reshape(-1, 3), axis=0)[[2, 1, 0]].astype(np.float32)
                raw_p75 = np.percentile(best_d_swatch.reshape(-1, 3), 75, axis=0)[[2, 1, 0]].astype(np.float32)
                is_white_painted_door = (
                    float(raw_p75.max()) >= 140.0
                    and float(raw_p75.max() - raw_p75.min()) <= 24.0
                    and float(raw_med.max() - raw_med.min()) <= 22.0
                )
                if is_white_painted_door:
                    d_delit = delight_patch_bgr(best_d_swatch, strength=0.80, min_target_l=168.0)
                    door_rgba = [214, 217, 220, 255]
                else:
                    d_delit = delight_patch_bgr(best_d_swatch, strength=0.75, min_target_l=48.0)
                    door_rgba = _clean_median_rgba(d_delit, min_l=42)
            else:
                door_rgba = [int(v) for v in (op.get("color_rgba") or [138, 92, 58, 255])]
            d_grain = _synthesize_wood_grain_patch(door_rgba, width=256, height=512)
            tex_manifest["doors"][did] = _save_pbr_bundle(
                d_grain,
                tex_root / "doors",
                did,
                "textures/doors",
                "door",
                primary_rgba=door_rgba,
            )

    # 4. Prop textures + SAM2 RGBA crops for top hero props (TripoSR-ready)
    hero_candidates: list[tuple[float, dict[str, Any], dict[str, Any]]] = []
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
            # Prefer full, solid, well-centered views over tiny clipped edge fragments
            sc = det["score"] * math.sqrt(max(1.0, m_area)) * (0.4 + 0.6 * fill_p) / (1.0 + dist)
            if sc > best_p_score:
                best_p_score = sc
                best_p_det = det

        sec_rgba: list[int] | None = None
        sec_albedo_rel: str | None = None
        if best_p_det is not None:
            s_idx = best_p_det["frame_idx"]
            img_bgr = loaded_frames[s_idx]
            mask_p = best_p_det["mask_orig"]
            # Extract clean interior surface swatch rather than full cluttered bounding photo
            crop = _largest_clean_mask_crop(img_bgr, mask_p, min_side=20)
            if crop is None:
                ys, xs = np.where(mask_p)
                if len(xs) >= 20:
                    crop = img_bgr[int(ys.min()):int(ys.max()) + 1, int(xs.min()):int(xs.max()) + 1]
            is_dark_cat = pcat in {"refrigerator", "stove", "microwave", "tv", "desk"}
            target_l_prop = 32.0 if is_dark_cat else 64.0
            bed_cover_rgba: list[int] | None = None
            if crop is not None and crop.size > 0:
                p_delit = delight_patch_bgr(crop, strength=0.68, min_target_l=target_l_prop)
                p_resized = make_tileable_patch(p_delit, out_size=tile_size)
            else:
                p_resized = _synthesize_fallback_patch(prop.get("color_rgba"), "prop", size=tile_size)

            # Extract secondary material swatch (e.g., under-counter cabinet doors for counters, wood frame + textile cover for beds)
            if pcat == "counter":
                for other in parsed_dets:
                    if other["frame_idx"] == s_idx and other["label"] == "cabinet":
                        dist_c = float(np.linalg.norm(other["med_m"][[0, 2]] - pc[[0, 2]]))
                        if dist_c <= max(1.2, 0.75 * max(w, d_sz)):
                            c_crop = _largest_clean_mask_crop(img_bgr, other["mask_orig"], min_side=20)
                            if c_crop is not None and c_crop.size > 0:
                                c_delit = delight_patch_bgr(c_crop, strength=0.72, min_target_l=52.0)
                                c_tiled = make_tileable_patch(c_delit, out_size=tile_size)
                                sec_rgba = _clean_median_rgba(c_tiled, min_l=38)
                                sec_path = tex_root / "props" / f"{pid}_cabinet_albedo.png"
                                sec_path.parent.mkdir(parents=True, exist_ok=True)
                                Image.fromarray(cv2.cvtColor(c_tiled, cv2.COLOR_BGR2RGB)).save(sec_path, format="PNG")
                                sec_albedo_rel = f"textures/props/{sec_path.name}"
                                break
            elif pcat == "bed":
                ys_b, xs_b = np.where(mask_p)
                if len(ys_b) >= 40:
                    y_cut = int(np.percentile(ys_b, 28))
                    top_m = mask_p.copy()
                    top_m[y_cut:, :] = False
                    wood_crop = _largest_clean_mask_crop(img_bgr, top_m, min_side=14)
                    if wood_crop is not None and wood_crop.size > 0:
                        sec_rgba = _clean_median_rgba(delight_patch_bgr(wood_crop, min_target_l=80.0), min_l=55)

                    # Extract vibrant bedding bedspread tone from middle zone (excluding wooden footboard/headboard)
                    y_mid0 = int(np.percentile(ys_b, 35))
                    y_mid1 = int(np.percentile(ys_b, 78))
                    cover_m = mask_p.copy()
                    cover_m[:y_mid0, :] = False
                    cover_m[y_mid1:, :] = False
                    cov_px = img_bgr[cover_m]
                    if len(cov_px) >= 40:
                        cov_rgb = cov_px[:, [2, 1, 0]].astype(np.float32)
                        chroma = cov_rgb.max(axis=1) - cov_rgb.min(axis=1)
                        sat_px = cov_rgb[chroma >= 28.0]
                        chosen = sat_px if len(sat_px) >= max(25, int(0.14 * len(cov_rgb))) else cov_rgb
                        med_c = np.median(chosen, axis=0)
                        bed_cover_rgba = [int(np.clip(round(float(v)), 24, 240)) for v in med_c] + [255]

            prio = HERO_PRIORITY_CATEGORIES.get(pcat, 0.80) * float(prop.get("confidence", 0.5)) * (vol ** 0.25)
            hero_candidates.append((prio, prop, best_p_det))
        else:
            bed_cover_rgba = None
            p_resized = _synthesize_fallback_patch(prop.get("color_rgba"), "prop", size=tile_size)

        min_l_prop = 22 if pcat in {"refrigerator", "stove", "microwave", "tv", "desk"} else (38 if pcat in {"cabinet", "wardrobe", "chair", "counter"} else 55)
        prim_rgba = bed_cover_rgba if (pcat == "bed" and bed_cover_rgba is not None) else _clean_median_rgba(p_resized, min_l=min_l_prop)
        tex_manifest["props"][pid] = _save_pbr_bundle(
            p_resized,
            tex_root / "props",
            pid,
            "textures/props",
            "prop",
            primary_rgba=prim_rgba,
            secondary_rgba=sec_rgba,
            secondary_albedo_rel=sec_albedo_rel,
        )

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
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(updated, f, indent=2)
    print(f"Extracted Realistic PBR textures to {phase0_dir / 'textures'} (source={updated['realistic_textures']['source']})")


if __name__ == "__main__":
    main()

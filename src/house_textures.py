"""Evidence-based video-derived house texture baking & dual-sided shared walls (Engine V3.0 Alpha 2).

Key guarantees:
- Loads real authorized room PBR textures (walls, floors, doors, furniture) with explicit
  provenance (``video_derived_cached`` vs ``neutral_fallback_no_evidence``).
- NEVER borrows textures from unrelated rooms when evidence is missing.
- Shared walls emit TWO outward-facing single-sided face slabs separated by full wall
  thickness ``thickness_m`` — opposite room-facing appearances are distinct while
  preventing coplanar Z-fighting and duplicate solid wall volumes.
- Scores candidate camera texture views using viewing angle, distance, visible surface
  area, sharpness, exposure balance, occlusion/mask penalties & mirror contamination guard.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
import trimesh
from trimesh.visual.material import PBRMaterial


def score_texture_view_candidate(view: dict[str, Any]) -> dict[str, Any]:
    """Score a candidate frame/crop for texture baking (higher is better, 0..1)."""
    angle_deg = float(view.get("viewing_angle_deg", 30.0))
    dist_m = float(view.get("distance_m", 2.0))
    vis_area_frac = float(view.get("visible_area_frac", 0.4))
    occlusion_frac = float(view.get("occlusion_frac", 0.0))
    depth_inconsist = float(view.get("depth_inconsistency", 0.0))
    sharpness = float(view.get("sharpness", 250.0))
    exposure_err = float(view.get("exposure_error", 0.05))
    mirror_overlap = float(view.get("mirror_overlap_frac", 0.0))
    foreign_mask_bleed = float(view.get("foreign_object_overlap_frac", 0.0))

    # Hard rejection guards to prevent baking furniture/doors/mirrors onto walls!
    if mirror_overlap >= 0.25:
        return {"accepted": False, "score": 0.0, "reason": "mirror_reflection_contamination"}
    if foreign_mask_bleed >= 0.20:
        return {"accepted": False, "score": 0.0, "reason": "furniture_or_door_mask_bleed"}
    if angle_deg > 72.0:
        return {"accepted": False, "score": 0.0, "reason": "extreme_grazing_angle"}
    if occlusion_frac > 0.65:
        return {"accepted": False, "score": 0.0, "reason": "heavily_occluded"}

    s_angle = max(0.0, math.cos(math.radians(angle_deg)))
    s_dist = max(0.0, min(1.0, 1.0 - abs(dist_m - 2.0) / 4.5))
    s_area = max(0.0, min(1.0, vis_area_frac / 0.5))
    s_sharp = max(0.0, min(1.0, sharpness / 450.0))
    s_exp = max(0.0, 1.0 - min(1.0, exposure_err / 0.45))
    s_occ = max(0.0, 1.0 - occlusion_frac)
    s_depth = max(0.0, 1.0 - min(1.0, depth_inconsist / 0.35))
    score = (
        0.24 * s_angle + 0.14 * s_dist + 0.18 * s_area + 0.16 * s_sharp
        + 0.10 * s_exp + 0.10 * s_occ + 0.08 * s_depth
    )
    return {
        "accepted": score >= 0.30,
        "score": round(max(0.0, min(1.0, score)), 4),
        "reason": "accepted" if score >= 0.30 else "low_evidence_score",
    }


def _load_pil_rgb(path: Path, max_dim: int = 512) -> Image.Image | None:
    try:
        if not path.is_file():
            return None
        with Image.open(path) as im:
            rgb = im.convert("RGB")
            if max(rgb.size) > max_dim:
                rgb.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            return rgb
    except (OSError, ValueError):
        return None


def make_neutral_fallback_material(name: str, rgba: tuple[int, int, int, int] = (205, 208, 214, 255), *, roughness: float = 0.88) -> PBRMaterial:
    return PBRMaterial(
        name=name,
        baseColorFactor=[rgba[0] / 255.0, rgba[1] / 255.0, rgba[2] / 255.0, rgba[3] / 255.0],
        metallicFactor=0.02,
        roughnessFactor=roughness,
        doubleSided=False,
    )


def load_room_texture_bundle(
    room_manifest: dict[str, Any],
    room_asset_dir: Path | None,
    *,
    max_dim: int = 512,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Load genuine video-derived textures for ONE room (zero cross-room borrowing!)."""
    materials: dict[str, PBRMaterial] = {}
    provenance: list[dict[str, Any]] = []
    rt = room_manifest.get("realistic_textures") or {}
    if room_asset_dir is None or not Path(room_asset_dir).is_dir():
        return {"floor": None, "walls": {}, "props": {}}, [
            {"scope": room_manifest.get("room_id", "room"), "source": "neutral_fallback_no_evidence", "reason": "no_asset_dir"}
        ]
    base = Path(room_asset_dir)
    rid = str(room_manifest.get("room_id", "room"))

    def _build_mat(key: str, entry: dict[str, Any] | None, fallback_rgba: tuple[int, int, int, int]) -> PBRMaterial | None:
        if not isinstance(entry, dict) or not entry.get("albedo"):
            provenance.append({"room_id": rid, "entity": key, "source": "neutral_fallback_no_evidence", "reason": "missing_albedo_entry"})
            return None
        alb_p = base / str(entry["albedo"])
        alb_img = _load_pil_rgb(alb_p, max_dim=max_dim)
        if alb_img is None:
            provenance.append({"room_id": rid, "entity": key, "source": "neutral_fallback_no_evidence", "reason": f"unreadable:{entry['albedo']}"})
            return None
        nrm_img = _load_pil_rgb(base / str(entry["normal"]), max_dim=max_dim) if entry.get("normal") else None
        mr_img = _load_pil_rgb(base / str(entry["roughness"]), max_dim=max_dim) if entry.get("roughness") else None
        provenance.append({"room_id": rid, "entity": key, "source": "video_derived_cached", "albedo": str(entry["albedo"])})
        return PBRMaterial(
            name=f"{rid}__{key}",
            baseColorTexture=alb_img,
            baseColorFactor=[1.0, 1.0, 1.0, 1.0],
            metallicFactor=0.0,
            roughnessFactor=1.0 if mr_img is not None else 0.84,
            metallicRoughnessTexture=mr_img,
            normalTexture=nrm_img,
            doubleSided=False,
        )

    floor_mat = _build_mat("floor", rt.get("floor"), (170, 160, 148, 255))
    wall_mats: dict[str, PBRMaterial] = {}
    for wid, w_entry in (rt.get("walls") or {}).items():
        m = _build_mat(f"wall_{wid}", w_entry, (220, 218, 212, 255))
        if m is not None:
            wall_mats[str(wid)] = m
    prop_mats: dict[str, PBRMaterial] = {}
    for pid, p_entry in (rt.get("props") or {}).items():
        m = _build_mat(f"prop_{pid}", p_entry, (160, 166, 174, 255))
        if m is not None:
            prop_mats[str(pid)] = m

    return {"floor": floor_mat, "walls": wall_mats, "props": prop_mats}, provenance


def build_dual_sided_wall_faces(
    start_xz: list[float],
    end_xz: list[float],
    *,
    ceiling_height_m: float,
    floor_y: float = 0.0,
    thickness_m: float = 0.14,
    mat_side_a: PBRMaterial,
    mat_side_b: PBRMaterial,
) -> tuple[trimesh.Trimesh, trimesh.Trimesh]:
    """Emit TWO opposite-facing non-coplanar face quads separated by ``thickness_m``.

    Eliminates Z-fighting while allowing Room A and Room B to display genuinely
    different video-derived wall appearances on opposite sides of a shared wall!
    """
    ax, az = float(start_xz[0]), float(start_xz[1])
    bx, bz = float(end_xz[0]), float(end_xz[1])
    dx, dz = bx - ax, bz - az
    wlen = max(1e-4, math.hypot(dx, dz))
    nx, nz = -dz / wlen, dx / wlen
    half_t = max(0.01, 0.5 * float(thickness_m))
    y0, y1 = float(floor_y), float(floor_y + ceiling_height_m)

    # Side A (+normal outward)
    va = np.array([
        [ax + nx * half_t, y0, az + nz * half_t],
        [bx + nx * half_t, y0, bz + nz * half_t],
        [bx + nx * half_t, y1, bz + nz * half_t],
        [ax + nx * half_t, y1, az + nz * half_t],
    ], dtype=np.float64)
    fa = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int64)
    uva = np.array([[0.0, 0.0], [wlen * 0.5, 0.0], [wlen * 0.5, ceiling_height_m * 0.5], [0.0, ceiling_height_m * 0.5]], dtype=np.float32)
    ma = trimesh.Trimesh(vertices=va, faces=fa, process=False)
    ma.visual = trimesh.visual.TextureVisuals(uv=uva, material=mat_side_a)

    # Side B (-normal outward, reversed winding so normals point strictly outward into Room B!)
    vb = np.array([
        [bx - nx * half_t, y0, bz - nz * half_t],
        [ax - nx * half_t, y0, az - nz * half_t],
        [ax - nx * half_t, y1, az - nz * half_t],
        [bx - nx * half_t, y1, bz - nz * half_t],
    ], dtype=np.float64)
    fb = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int64)
    uvb = np.array([[0.0, 0.0], [wlen * 0.5, 0.0], [wlen * 0.5, ceiling_height_m * 0.5], [0.0, ceiling_height_m * 0.5]], dtype=np.float32)
    mb = trimesh.Trimesh(vertices=vb, faces=fb, process=False)
    mb.visual = trimesh.visual.TextureVisuals(uv=uvb, material=mat_side_b)
    return ma, mb

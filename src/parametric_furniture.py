"""Lightweight parametric multi-part furniture mesh generators (Engine V2.6.3).

Strictly opt-in for Engine V2.6.3 exports so Legacy & V2.0–V2.6.2 GLBs stay
unchanged. Generates clean, low-polygon, UV-mapped, floor-grounded parts that
preserve physical dimensions (`w, h, d`) while replacing boxy stand-ins with
recognizable bed, wardrobe, cabinet, chair, desk/table, kitchen counter,
refrigerator, and thin framed mirror geometry.
"""
from __future__ import annotations

import math
from typing import Any, Callable

import trimesh
from trimesh.visual.material import PBRMaterial


def _box_part(
    extents: tuple[float, float, float],
    center: tuple[float, float, float],
    material: PBRMaterial,
    assign_fn: Callable[..., trimesh.Trimesh],
    *,
    normalize_bounds: tuple[float, float, float] | None = None,
) -> trimesh.Trimesh:
    ex = (max(0.008, float(extents[0])), max(0.008, float(extents[1])), max(0.008, float(extents[2])))
    mesh = trimesh.creation.box(extents=ex)
    mesh.apply_translation([float(center[0]), float(center[1]), float(center[2])])
    return assign_fn(mesh, material, normalize_bounds=normalize_bounds)


def _metal_handle_mat(prop_id: str) -> PBRMaterial:
    return PBRMaterial(
        name=f"{prop_id}_HandleMetal",
        baseColorFactor=[0.74, 0.76, 0.79, 1.0],
        metallicFactor=0.88,
        roughnessFactor=0.26,
    )


def _wood_trim_mat(prop_id: str, rgb: tuple[float, float, float] = (0.32, 0.23, 0.16), roughness: float = 0.56) -> PBRMaterial:
    return PBRMaterial(
        name=f"{prop_id}_TrimWood",
        baseColorFactor=[rgb[0], rgb[1], rgb[2], 1.0],
        metallicFactor=0.04,
        roughnessFactor=roughness,
    )


def _soft_white_mat(prop_id: str, name: str = "Pillow") -> PBRMaterial:
    return PBRMaterial(
        name=f"{prop_id}_{name}",
        baseColorFactor=[0.88, 0.87, 0.84, 1.0],
        metallicFactor=0.0,
        roughnessFactor=0.88,
    )


def build_parametric_prop_parts(
    prop_cfg: dict[str, Any],
    w: float,
    h: float,
    d: float,
    *,
    primary_mat: PBRMaterial,
    secondary_mat: PBRMaterial,
    assign_fn: Callable[..., trimesh.Trimesh],
) -> list[tuple[str, trimesh.Trimesh]] | None:
    """Return multi-part `(part_name, mesh)` list or `None` for unsupported categories."""
    cat = str(prop_cfg.get("category", "")).lower()
    pid = str(prop_cfg.get("id", "Prop"))
    elev = float(prop_cfg.get("elevation_m", 0.0))

    if cat == "mirror":
        frame_t = min(0.045, max(0.022, d))
        border = max(0.024, min(0.055, min(w, h) * 0.06))
        frame_mat = PBRMaterial(
            name=f"{pid}_MirrorFrame",
            baseColorFactor=[0.11, 0.08, 0.06, 1.0],
            metallicFactor=0.22,
            roughnessFactor=0.38,
        )
        glass_mat = PBRMaterial(
            name=f"{pid}_MirrorGlass",
            baseColorFactor=[0.84, 0.89, 0.93, 1.0],
            metallicFactor=0.95,
            roughnessFactor=0.04,
        )
        return [
            ("frame", _box_part((w, h, frame_t), (0.0, 0.5 * h, 0.0), frame_mat, assign_fn)),
            ("glass", _box_part((max(0.05, w - 2.0 * border), max(0.05, h - 2.0 * border), 0.008), (0.0, 0.5 * h, 0.5 * frame_t + 0.002), glass_mat, assign_fn)),
        ]

    if cat == "bed":
        frame_h = max(0.14, min(0.26, h * 0.42))
        mattress_h = max(0.14, min(0.26, h - frame_h + 0.02))
        head_h = max(h, min(1.05, h + 0.34))
        head_t = min(0.08, max(0.045, d * 0.04))
        parts: list[tuple[str, trimesh.Trimesh]] = []
        # Base frame & subtle recessed plinth
        parts.append(("base_frame", _box_part((w * 0.98, frame_h, d * 0.98), (0.0, 0.5 * frame_h, 0.0), secondary_mat, assign_fn)))
        # Headboard along local -Z (backing wall side)
        parts.append(("headboard", _box_part((w, head_h, head_t), (0.0, 0.5 * head_h, -0.5 * d + 0.5 * head_t), secondary_mat, assign_fn)))
        # Mattress core (clean solid side skirt avoids stretched planar XZ UVs on vertical faces)
        # + thin top bedcover sheet receiving the room's real extracted PBR fabric texture!
        m_y = frame_h + 0.5 * mattress_h
        m_w = w * 0.96
        m_d = d - head_t - 0.02
        m_z = 0.5 * head_t
        sheet_t = min(0.052, mattress_h * 0.28)
        core_h = max(0.08, mattress_h - sheet_t)
        core_mat = _soft_white_mat(pid, "MattressCore")
        parts.append(("mattress_core", _box_part((m_w, core_h, m_d), (0.0, frame_h + 0.5 * core_h, m_z), core_mat, assign_fn)))
        parts.append(("bedcover_sheet", _box_part((m_w * 1.005, sheet_t, m_d * 1.005), (0.0, frame_h + core_h + 0.5 * sheet_t, m_z), primary_mat, assign_fn, normalize_bounds=(m_w, sheet_t, m_d))))
        # Low-profile decorative pillows near headboard (clearly procedural_detail)
        if w >= 1.05 and d >= 1.35:
            p_mat = _soft_white_mat(pid)
            p_w = min(0.56, m_w * 0.38)
            p_d = min(0.36, m_d * 0.24)
            p_h = 0.11
            p_y = frame_h + mattress_h + 0.5 * p_h - 0.01
            p_z = -0.5 * d + head_t + 0.5 * p_d + 0.06
            for idx, sx in enumerate((-0.24 * m_w, 0.24 * m_w)):
                parts.append((f"pillow_{idx+1}", _box_part((p_w, p_h, p_d), (sx, p_y, p_z), p_mat, assign_fn)))
        return parts

    if cat in {"wardrobe", "cabinet"}:
        parts = []
        handle_mat = _metal_handle_mat(pid)
        kick_h = 0.07 if elev <= 0.05 and h >= 0.70 else 0.0
        body_h = max(0.18, h - kick_h)
        body_d = max(0.08, d - 0.028)
        body_y = kick_h + 0.5 * body_h
        body_z = -0.014
        if kick_h > 0.0:
            parts.append(("plinth", _box_part((w * 0.96, kick_h, body_d * 0.90), (0.0, 0.5 * kick_h, -0.025), secondary_mat, assign_fn)))
        parts.append(("carcass", _box_part((w, body_h, body_d), (0.0, body_y, body_z), secondary_mat, assign_fn)))

        # Door panels with narrow vertical seam gaps (sliding/hinged visual cue)
        n_panels = max(1, min(4, int(round(w / 0.52))))
        seam = 0.014
        pw = max(0.12, (w - seam * (n_panels + 1)) / n_panels)
        panel_t = 0.024
        panel_z = 0.5 * d - 0.5 * panel_t
        for i in range(n_panels):
            px = -0.5 * w + seam + (i + 0.5) * pw + i * seam
            parts.append((f"door_panel_{i+1}", _box_part((pw, body_h - 0.025, panel_t), (px, body_y, panel_z), primary_mat, assign_fn, normalize_bounds=(pw, body_h, panel_t))))
            hx = px + (0.34 * pw if i % 2 == 0 else -0.34 * pw)
            hy = kick_h + (0.50 * body_h if elev <= 0.05 else 0.24 * body_h)
            hh = min(0.28, body_h * 0.24)
            parts.append((f"handle_{i+1}", _box_part((0.016, hh, 0.022), (hx, hy, 0.5 * d + 0.010), handle_mat, assign_fn)))
        return parts

    if cat == "refrigerator":
        handle_mat = _metal_handle_mat(pid)
        parts = []
        body_d = max(0.22, d - 0.04)
        parts.append(("body", _box_part((w, h, body_d), (0.0, 0.5 * h, -0.02), secondary_mat, assign_fn)))
        # Upper freezer + lower fridge door split
        split_y = h * 0.68
        f_h = h - split_y - 0.025
        m_h = split_y - 0.025
        dz = 0.5 * d - 0.02
        parts.append(("freezer_door", _box_part((w * 0.96, f_h, 0.036), (0.0, split_y + 0.012 + 0.5 * f_h, dz), primary_mat, assign_fn)))
        parts.append(("fridge_door", _box_part((w * 0.96, m_h, 0.036), (0.0, 0.012 + 0.5 * m_h, dz), primary_mat, assign_fn)))
        hx = 0.38 * w
        parts.append(("freezer_handle", _box_part((0.022, min(0.24, f_h * 0.5), 0.032), (hx, split_y + 0.06 + 0.3 * f_h, 0.5 * d + 0.016), handle_mat, assign_fn)))
        parts.append(("fridge_handle", _box_part((0.022, min(0.42, m_h * 0.36), 0.032), (hx, split_y - 0.28, 0.5 * d + 0.016), handle_mat, assign_fn)))
        return parts

    if cat in {"desk", "table"}:
        top_t = max(0.032, min(0.055, h * 0.07))
        apron_h = max(0.05, min(0.11, h * 0.14))
        leg_s = max(0.036, min(0.055, min(w, d) * 0.09))
        leg_h = max(0.18, h - top_t)
        parts = [
            ("tabletop", _box_part((w, top_t, d), (0.0, h - 0.5 * top_t, 0.0), primary_mat, assign_fn, normalize_bounds=(w, top_t, d))),
            ("apron", _box_part((w * 0.88, apron_h, d * 0.82), (0.0, h - top_t - 0.5 * apron_h, 0.0), secondary_mat, assign_fn)),
        ]
        lx_off = max(0.04, 0.5 * w - 0.5 * leg_s - 0.035)
        lz_off = max(0.04, 0.5 * d - 0.5 * leg_s - 0.035)
        for i, (sx, sz) in enumerate(((-lx_off, -lz_off), (lx_off, -lz_off), (-lx_off, lz_off), (lx_off, lz_off))):
            parts.append((f"leg_{i+1}", _box_part((leg_s, leg_h, leg_s), (sx, 0.5 * leg_h, sz), secondary_mat, assign_fn)))
        return parts

    if cat == "chair":
        seat_h = min(0.48, max(0.36, h * 0.49))
        seat_t = 0.048
        leg_s = max(0.028, min(0.042, min(w, d) * 0.08))
        leg_h = max(0.18, seat_h - seat_t)
        back_h = max(0.24, h - seat_h)
        back_t = 0.044
        parts = [
            ("seat", _box_part((w * 0.94, seat_t, d * 0.92), (0.0, seat_h - 0.5 * seat_t, 0.02), primary_mat, assign_fn)),
            ("backrest", _box_part((w * 0.90, back_h, back_t), (0.0, seat_h + 0.5 * back_h, -0.5 * d + 0.5 * back_t + 0.015), primary_mat, assign_fn)),
        ]
        lx_off = max(0.04, 0.5 * w - 0.5 * leg_s - 0.035)
        lz_off = max(0.04, 0.5 * d - 0.5 * leg_s - 0.035)
        for i, (sx, sz) in enumerate(((-lx_off, -lz_off), (lx_off, -lz_off), (-lx_off, lz_off), (lx_off, lz_off))):
            parts.append((f"leg_{i+1}", _box_part((leg_s, leg_h, leg_s), (sx, 0.5 * leg_h, sz), secondary_mat, assign_fn)))
        return parts

    if cat == "counter":
        slab_t = max(0.045, min(0.070, h * 0.08))
        kick_h = 0.09 if elev <= 0.05 else 0.0
        body_h = max(0.20, h - slab_t - kick_h)
        body_d = max(0.24, d - 0.055)
        body_z = -0.027
        parts = []
        if kick_h > 0.0:
            parts.append(("toe_kick", _box_part((w * 0.98, kick_h, body_d * 0.86), (0.0, 0.5 * kick_h, -0.04), _wood_trim_mat(pid, (0.14, 0.13, 0.12), 0.72), assign_fn)))
        parts.append(("base_carcass", _box_part((w * 0.99, body_h, body_d), (0.0, kick_h + 0.5 * body_h, body_z), secondary_mat, assign_fn)))
        parts.append(("countertop", _box_part((w, slab_t, d), (0.0, h - 0.5 * slab_t, 0.0), primary_mat, assign_fn, normalize_bounds=(w, slab_t, d))))
        # Subtle door panel separations across base front
        n_doors = max(1, min(6, int(round(w / 0.55))))
        seam = 0.015
        dw = max(0.14, (w - seam * (n_doors + 1)) / n_doors)
        handle_mat = _metal_handle_mat(pid)
        for i in range(n_doors):
            px = -0.5 * w + seam + (i + 0.5) * dw + i * seam
            parts.append((f"base_door_{i+1}", _box_part((dw, body_h - 0.03, 0.022), (px, kick_h + 0.5 * body_h, 0.5 * body_d + body_z + 0.011), secondary_mat, assign_fn)))
            parts.append((f"pull_{i+1}", _box_part((0.014, min(0.14, body_h * 0.22), 0.020), (px + (0.30 * dw if i % 2 == 0 else -0.30 * dw), kick_h + 0.78 * body_h, 0.5 * body_d + body_z + 0.030), handle_mat, assign_fn)))
        return parts

    return None

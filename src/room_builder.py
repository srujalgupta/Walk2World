"""Convert a Walk2World scene_manifest.json into a clean separated .glb scene.

Supports three visual modes on top of the exact same separated scene hierarchy:
- `greybox`:   Fast semantic solid-colored architecture + oriented prop boxes (Milestone 1)
- `realistic`: De-lit video-extracted PBR wall/floor/door/prop textures + TripoSR hero meshes (Milestone 2)
- `stylized`:  Pre-normalized CC0 Kenney furniture + Poly Haven CC0 PBR materials with metric UVs (Milestone 2)
"""

from __future__ import annotations

import argparse
import json
import math
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import shapely.geometry as sg
import trimesh
from PIL import Image, ImageDraw, ImageFont
from shapely import constrained_delaunay_triangles
from trimesh.visual.material import PBRMaterial

from src.manifest_validation import validate_manifest
from src.artifact_io import atomic_bytes, atomic_json
from src.asset_lifecycle import resolve_hero
from src.glb_resources import share_textures

from src.asset_library import (
    DEFAULT_ASSETS_DIR,
    apply_stylized_theme_to_image,
    load_catalog,
    load_stylized_pbr_material,
    load_stylized_prop_parts,
    select_stylized_asset_id,
)

DEFAULT_PROP_COLORS: dict[str, list[int]] = {
    "bed": [92, 128, 178, 255],
    "chair": [64, 72, 86, 255],
    "desk": [168, 126, 86, 255],
    "table": [168, 126, 86, 255],
    "sofa": [110, 130, 118, 255],
    "cabinet": [145, 102, 68, 255],
    "wardrobe": [132, 98, 72, 255],
    "counter": [182, 176, 166, 255],
    "refrigerator": [195, 202, 210, 255],
    "stove": [62, 66, 74, 255],
    "sink": [175, 184, 192, 255],
    "microwave": [52, 56, 64, 255],
    "appliance": [180, 185, 192, 255],
    "tv": [38, 42, 52, 255],
    "laptop": [46, 52, 66, 255],
    "mirror": [205, 218, 228, 255],
    "lamp": [220, 200, 150, 255],
    "bookshelf": [140, 105, 72, 255],
    "rug": [160, 130, 110, 255],
}


def _srgb_to_linear(v: float) -> float:
    c = min(1.0, max(0.0, float(v)))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _rgba_to_float(rgba: list[int] | None, default: tuple[int, int, int, int]) -> list[float]:
    vals = rgba if rgba and len(rgba) == 4 else list(default)
    return [_srgb_to_linear(float(v) / 255.0) for v in vals[:3]] + [float(vals[3]) / 255.0]


def _make_material(name: str, rgba: list[int] | None, default: tuple[int, int, int, int], roughness: float = 0.8) -> PBRMaterial:
    return PBRMaterial(
        name=name,
        baseColorFactor=_rgba_to_float(rgba, default),
        metallicFactor=0.05,
        roughnessFactor=roughness,
        doubleSided=False,
    )


def _apply_planar_uvs(
    mesh: trimesh.Trimesh,
    *,
    uv_scale: float = 1.0,
    normalize_bounds: tuple[float, float, float] | None = None,
) -> trimesh.Trimesh:
    """Split shared vertices per face and assign clean planar UVs aligned to dominant face normals."""
    out = mesh.copy()
    out.unmerge_vertices()
    verts = np.asarray(out.vertices, dtype=np.float64)
    faces = np.asarray(out.faces, dtype=np.int64)
    fnormals = np.asarray(out.face_normals, dtype=np.float64)

    uv = np.zeros((len(verts), 2), dtype=np.float32)
    if len(faces) == 0:
        out.visual = trimesh.visual.TextureVisuals(uv=uv, material=getattr(mesh.visual, "material", None))
        return out

    # Repeat each face normal across its 3 unique vertices
    vnormals = np.repeat(fnormals, 3, axis=0)
    v_idx = faces.reshape(-1)
    v_pos = verts[v_idx]

    abs_n = np.abs(vnormals)
    is_y = abs_n[:, 1] >= np.maximum(abs_n[:, 0], abs_n[:, 2])
    is_x = (~is_y) & (abs_n[:, 0] >= abs_n[:, 2])
    is_z = ~(is_y | is_x)

    if normalize_bounds is not None:
        bw, bh, bd = [max(1e-4, float(v)) for v in normalize_bounds]
        bmin = verts.min(axis=0)
        rel = v_pos - bmin
        uv_vals = np.zeros((len(v_idx), 2), dtype=np.float32)
        uv_vals[is_y, 0] = rel[is_y, 0] / bw
        uv_vals[is_y, 1] = rel[is_y, 2] / bd
        uv_vals[is_x, 0] = rel[is_x, 2] / bd
        # glTF (0,0) is top-left of texture; flip Y so top of image maps upward along +Y
        uv_vals[is_x, 1] = 1.0 - (rel[is_x, 1] / bh)
        uv_vals[is_z, 0] = rel[is_z, 0] / bw
        uv_vals[is_z, 1] = 1.0 - (rel[is_z, 1] / bh)
    else:
        uv_vals = np.zeros((len(v_idx), 2), dtype=np.float32)
        uv_vals[is_y, 0] = v_pos[is_y, 0] * uv_scale
        uv_vals[is_y, 1] = v_pos[is_y, 2] * uv_scale
        uv_vals[is_x, 0] = v_pos[is_x, 2] * uv_scale
        uv_vals[is_x, 1] = -v_pos[is_x, 1] * uv_scale
        uv_vals[is_z, 0] = v_pos[is_z, 0] * uv_scale
        uv_vals[is_z, 1] = -v_pos[is_z, 1] * uv_scale

    uv[v_idx] = uv_vals
    mat = getattr(mesh.visual, "material", None)
    out.visual = trimesh.visual.TextureVisuals(uv=uv, material=mat)
    return out


def _assign_material(
    mesh: trimesh.Trimesh,
    material: PBRMaterial,
    *,
    uv_scale: float = 1.0,
    normalize_bounds: tuple[float, float, float] | None = None,
) -> trimesh.Trimesh:
    has_tex = getattr(material, "baseColorTexture", None) is not None or getattr(material, "normalTexture", None) is not None
    if has_tex:
        mesh = _apply_planar_uvs(mesh, uv_scale=uv_scale, normalize_bounds=normalize_bounds)
        mesh.visual.material = material
        return mesh
    uv = np.zeros((len(mesh.vertices), 2), dtype=np.float32)
    mesh.visual = trimesh.visual.TextureVisuals(uv=uv, material=material)
    return mesh


def _optional_image(path: Path) -> Image.Image | None:
    try:
        with Image.open(path) as image:
            return image.convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        warnings.warn(f"Cannot read texture {path.name}, using fallback: {exc}", stacklevel=2)
        return None


def _load_realistic_pbr_material(
    tex_bundle: dict[str, Any] | None,
    base_dir: Path | None,
    *,
    name: str,
    fallback_rgba: list[int] | None,
    default_rgba: tuple[int, int, int, int],
    default_roughness: float = 0.78,
) -> PBRMaterial:
    """Load albedo, roughness, and normal PNGs from a realistic_textures entry if present."""
    if tex_bundle and base_dir is not None:
        alb_rel = tex_bundle.get("albedo")
        alb_path = (base_dir / alb_rel) if alb_rel else None
        if alb_path and alb_path.is_file():
            alb_img = _optional_image(alb_path)
            if alb_img is None:
                return _make_material(name, fallback_rgba, default_rgba, roughness=default_roughness)
            mr_rel = tex_bundle.get("roughness")
            nrm_rel = tex_bundle.get("normal")
            mr_img = _optional_image(base_dir / mr_rel) if mr_rel else None
            nrm_img = _optional_image(base_dir / nrm_rel) if nrm_rel else None
            return PBRMaterial(
                name=name,
                baseColorTexture=alb_img,
                baseColorFactor=[1.0, 1.0, 1.0, 1.0],
                metallicFactor=0.0,
                roughnessFactor=1.0 if mr_img is not None else default_roughness,
                metallicRoughnessTexture=mr_img,
                normalTexture=nrm_img,
                doubleSided=False,
            )
    return _make_material(name, fallback_rgba, default_rgba, roughness=default_roughness)


def build_floor_mesh(
    floor_cfg: dict[str, Any],
    *,
    material: PBRMaterial | None = None,
    uv_scale: float = 1.0,
) -> trimesh.Trimesh:
    """Build a flat extruded floor slab whose top surface sits strictly at floor_cfg['y']."""
    pts_xz = floor_cfg["polygon_xz"]
    y_top = float(floor_cfg.get("y", 0.0))
    thickness = float(floor_cfg.get("thickness_m", 0.08))

    poly = sg.Polygon(pts_xz)
    if not poly.is_valid:
        poly = poly.buffer(0)

    tri_collection = constrained_delaunay_triangles(poly)
    triangles_2d = []
    for geom in tri_collection.geoms:
        if isinstance(geom, sg.Polygon) and poly.covers(geom.representative_point()):
            coords = list(geom.exterior.coords)[:3]
            ax, az = coords[0]
            bx, bz = coords[1]
            cx, cz = coords[2]
            cross = (bx - ax) * (cz - az) - (bz - az) * (cx - ax)
            if cross < 0:
                coords = [coords[0], coords[2], coords[1]]
            triangles_2d.append(coords)

    if not triangles_2d:
        raise ValueError("Failed to triangulate floor polygon.")

    vertices: list[list[float]] = []
    faces: list[list[int]] = []

    for tri in triangles_2d:
        base = len(vertices)
        for x, z in tri:
            vertices.append([float(x), y_top, float(z)])
        for x, z in tri:
            vertices.append([float(x), y_top - thickness, float(z)])
        faces.append([base + 0, base + 2, base + 1])
        faces.append([base + 3, base + 4, base + 5])

    ext_coords = list(poly.exterior.coords)
    signed_area = sum(
        ext_coords[i][0] * ext_coords[i + 1][1] - ext_coords[i + 1][0] * ext_coords[i][1]
        for i in range(len(ext_coords) - 1)
    )
    if signed_area < 0:
        ext_coords = list(reversed(ext_coords))

    for i in range(len(ext_coords) - 1):
        x0, z0 = ext_coords[i]
        x1, z1 = ext_coords[i + 1]
        base = len(vertices)
        vertices.extend([
            [float(x0), y_top, float(z0)],
            [float(x1), y_top, float(z1)],
            [float(x1), y_top - thickness, float(z1)],
            [float(x0), y_top - thickness, float(z0)],
        ])
        faces.append([base + 0, base + 1, base + 2])
        faces.append([base + 0, base + 2, base + 3])

    mesh = trimesh.Trimesh(vertices=np.array(vertices, dtype=np.float64), faces=np.array(faces, dtype=np.int64), process=True)
    trimesh.repair.fix_normals(mesh)
    mat = material if material is not None else _make_material("Floor_Mat", floor_cfg.get("color_rgba"), (196, 164, 132, 255), roughness=0.85)
    return _assign_material(mesh, mat, uv_scale=uv_scale)


def _compute_wall_corner_spans(walls: list[dict[str, Any]], floor_poly_xz: list[list[float]] | None = None) -> dict[str, tuple[float, float]]:
    """Compute non-overlapping orthogonal corner extensions/recessions so wall joints have zero Z-fighting."""
    spans: dict[str, tuple[float, float]] = {}
    if not walls:
        return spans

    # Compute signed area directly from walls loop so winding matches walls ordering
    area = 0.0
    for w in walls:
        wx0, wz0 = [float(v) for v in w["start_xz"]]
        wx1, wz1 = [float(v) for v in w["end_xz"]]
        area += wx0 * wz1 - wx1 * wz0
    poly_sign = 1.0 if area >= 0.0 else -1.0

    # Initialize default span [0, length] for every wall
    w_info = []
    for w in walls:
        wid = str(w["id"])
        x0, z0 = [float(v) for v in w["start_xz"]]
        x1, z1 = [float(v) for v in w["end_xz"]]
        wlen = math.hypot(x1 - x0, z1 - z0)
        ux, uz = ((x1 - x0) / wlen, (z1 - z0) / wlen) if wlen > 1e-4 else (1.0, 0.0)
        t = float(w.get("thickness_m", 0.14))
        ops = w.get("openings", [])
        min_op_start = min((float(o["offset_m"]) for o in ops), default=wlen)
        max_op_end = max((float(o["offset_m"]) + float(o["width_m"]) for o in ops), default=0.0)
        w_info.append([wid, x0, z0, x1, z1, wlen, ux, uz, t, min_op_start, max_op_end])
        spans[wid] = (0.0, wlen)

    n = len(w_info)
    if n < 2:
        return spans

    s_adj = [0.0] * n
    e_adj = [w_info[i][5] for i in range(n)]
    for i in range(n):
        nxt = (i + 1) % n
        _, _, _, x1a, z1a, len_a, uxa, uza, ta, _, max_oa = w_info[i]
        _, x0b, z0b, _, _, len_b, uxb, uzb, tb, min_ob, _ = w_info[nxt]
        if math.hypot(x1a - x0b, z1a - z0b) > 0.06:
            continue
        dot_u = uxa * uxb + uza * uzb
        if abs(dot_u) > 0.25:
            continue
        ht = 0.5 * min(ta, tb)
        # Turn sign in XZ (scaled by winding): negative turn == convex outer corner -> wall_a extends +ht, wall_b starts +ht
        cross_u = (uxa * uzb - uza * uxb) * poly_sign
        is_convex = cross_u > 0.0
        # Only recess a wall end if no opening begins/ends inside that half-thickness corner band
        if is_convex:
            if min_ob > ht + 0.02 and len_b > ta + 0.12:
                e_adj[i] = max(e_adj[i], len_a + ht)
                s_adj[nxt] = max(s_adj[nxt], ht)
        else:
            if max_oa < len_a - ht - 0.02 and len_a > ta + 0.12:
                e_adj[i] = min(e_adj[i], len_a - ht)
                s_adj[nxt] = min(s_adj[nxt], -ht)

    for i in range(n):
        spans[w_info[i][0]] = (float(s_adj[i]), float(e_adj[i]))
    return spans


def build_wall_mesh(
    wall_cfg: dict[str, Any],
    ceiling_height: float,
    floor_y: float = 0.0,
    *,
    material: PBRMaterial | None = None,
    uv_scale: float = 1.0,
    span_override: tuple[float, float] | None = None,
) -> tuple[trimesh.Trimesh, list[dict[str, Any]]]:
    """Build a wall mesh with clean rectangular cutouts for doors and windows."""
    x0, z0 = wall_cfg["start_xz"]
    x1, z1 = wall_cfg["end_xz"]
    dx, dz = x1 - x0, z1 - z0
    length = math.hypot(dx, dz)
    if length < 1e-4:
        raise ValueError(f"Wall {wall_cfg.get('id')} has zero length.")

    thickness = float(wall_cfg.get("thickness_m", 0.14))
    ux, uz = dx / length, dz / length
    nx, nz = -uz, ux

    s_start, s_end = span_override if span_override is not None else (0.0, length)
    s_start = min(0.25 * length, s_start)
    s_end = max(s_start + 0.10, s_end)

    openings = wall_cfg.get("openings", [])
    xs = {s_start, s_end}
    ys = {0.0, ceiling_height}
    hole_rects: list[tuple[float, float, float, float]] = []
    doors_meta: list[dict[str, Any]] = []

    for op in openings:
        ox0 = max(s_start, min(s_end, float(op["offset_m"])))
        ox1 = max(s_start, min(s_end, float(op["offset_m"]) + float(op["width_m"])))
        oy0 = max(0.0, min(ceiling_height, float(op.get("sill_m", 0.0))))
        oy1 = max(0.0, min(ceiling_height, oy0 + float(op["height_m"])))
        if ox1 > ox0 + 1e-3 and oy1 > oy0 + 1e-3:
            xs.update([ox0, ox1])
            ys.update([oy0, oy1])
            hole_rects.append((ox0, oy0, ox1, oy1))
            if op.get("type") == "door":
                doors_meta.append({
                    "id": op.get("id", "Door_01"),
                    "hinge_side": op.get("hinge_side", "left"),
                    "ox0": float(op["offset_m"]),
                    "ox1": float(op["offset_m"]) + float(op["width_m"]),
                    "oy0": oy0,
                    "oy1": oy1,
                    "color_rgba": op.get("color_rgba"),
                    "wall_origin": (x0, floor_y, z0),
                    "u_dir": (ux, uz),
                    "n_dir": (nx, nz),
                })

    sorted_x = sorted(xs)
    sorted_y = sorted(ys)
    panels: list[trimesh.Trimesh] = []

    for i in range(len(sorted_x) - 1):
        xa, xb = sorted_x[i], sorted_x[i + 1]
        if xb - xa < 1e-4:
            continue
        for j in range(len(sorted_y) - 1):
            ya, yb = sorted_y[j], sorted_y[j + 1]
            if yb - ya < 1e-4:
                continue
            cx, cy = 0.5 * (xa + xb), 0.5 * (ya + yb)
            inside_hole = any(hx0 + 1e-4 <= cx <= hx1 - 1e-4 and hy0 + 1e-4 <= cy <= hy1 - 1e-4 for (hx0, hy0, hx1, hy1) in hole_rects)
            if inside_hole:
                continue
            box = trimesh.creation.box(extents=[xb - xa, yb - ya, thickness])
            box.apply_translation([cx, cy, 0.0])
            panels.append(box)

    if not panels:
        raise ValueError(f"Wall {wall_cfg.get('id')} has no solid geometry left after openings.")

    wall_mesh = trimesh.util.concatenate(panels)
    mat = material if material is not None else _make_material(f"{wall_cfg.get('id', 'Wall')}_Mat", wall_cfg.get("color_rgba"), (230, 227, 220, 255), roughness=0.9)
    # Assign wall-space (s, y) UVs before rotating into world coords so metric tiling aligns with every wall
    wall_mesh = _assign_material(wall_mesh, mat, uv_scale=uv_scale)

    tf = np.eye(4, dtype=np.float64)
    tf[0:3, 0] = [ux, 0.0, uz]
    tf[0:3, 1] = [0.0, 1.0, 0.0]
    tf[0:3, 2] = [nx, 0.0, nz]
    tf[0:3, 3] = [x0, floor_y, z0]
    wall_mesh.apply_transform(tf)
    return wall_mesh, doors_meta


def build_opening_trim_parts(
    wall_cfg: dict[str, Any],
    ceiling_height: float,
    floor_y: float = 0.0,
    *,
    style_preset: str = "low_poly",
    door_frames_rgba: dict[str, list[int]] | None = None,
) -> list[tuple[str, trimesh.Trimesh]]:
    """Build architectural door/window casings, window mullions, sills, and translucent glass panes in world coords."""
    x0, z0 = wall_cfg["start_xz"]
    x1, z1 = wall_cfg["end_xz"]
    dx, dz = x1 - x0, z1 - z0
    length = math.hypot(dx, dz)
    if length < 1e-4 or not wall_cfg.get("openings"):
        return []

    thickness = float(wall_cfg.get("thickness_m", 0.14))
    ux, uz = dx / length, dz / length
    nx, nz = -uz, ux
    tf = np.eye(4, dtype=np.float64)
    tf[0:3, 0] = [ux, 0.0, uz]
    tf[0:3, 1] = [0.0, 1.0, 0.0]
    tf[0:3, 2] = [nx, 0.0, nz]
    tf[0:3, 3] = [x0, floor_y, z0]

    door_trim_boxes: list[trimesh.Trimesh] = []
    win_trim_boxes: list[trimesh.Trimesh] = []
    glass_boxes: list[trimesh.Trimesh] = []
    jamb_w = 0.048
    frame_d = thickness + 0.024
    picked_door_frame_rgba: list[int] | None = None

    for op in wall_cfg.get("openings", []):
        ox0 = max(0.0, min(length, float(op["offset_m"])))
        ox1 = max(0.0, min(length, ox0 + float(op["width_m"])))
        oy0 = max(0.0, min(ceiling_height, float(op.get("sill_m", 0.0))))
        oy1 = max(0.0, min(ceiling_height, oy0 + float(op["height_m"])))
        if ox1 <= ox0 + 1e-3 or oy1 <= oy0 + 1e-3:
            continue

        oh = oy1 - oy0
        ow = ox1 - ox0
        cx = 0.5 * (ox0 + ox1)
        cy = 0.5 * (oy0 + oy1)
        if op.get("type") == "door" and door_frames_rgba and op.get("id") in door_frames_rgba:
            picked_door_frame_rgba = door_frames_rgba[op["id"]]
        target_list = win_trim_boxes if op.get("type") == "window" else door_trim_boxes

        lj = trimesh.creation.box(extents=[jamb_w, oh, frame_d])
        lj.apply_translation([max(0.025, ox0 - 0.5 * jamb_w), cy, 0.0])
        rj = trimesh.creation.box(extents=[jamb_w, oh, frame_d])
        rj.apply_translation([min(length - 0.025, ox1 + 0.5 * jamb_w), cy, 0.0])
        top_y = min(ceiling_height - 0.5 * jamb_w, oy1 + 0.5 * jamb_w)
        hdr = trimesh.creation.box(extents=[min(length, ow + 2.0 * jamb_w), jamb_w, frame_d])
        hdr.apply_translation([cx, top_y, 0.0])
        target_list.extend([lj, rj, hdr])

        if op.get("type") == "window":
            sill = trimesh.creation.box(extents=[min(length, ow + 2.0 * jamb_w + 0.03), 0.04, thickness + 0.055])
            sill.apply_translation([cx, max(0.02, oy0 - 0.02), 0.0])
            mullion = trimesh.creation.box(extents=[0.028, max(0.08, oh - 0.02), 0.042])
            mullion.apply_translation([cx, cy, 0.0])
            target_list.extend([sill, mullion])

            pane = trimesh.creation.box(extents=[max(0.05, ow - 0.01), max(0.05, oh - 0.01), 0.012])
            pane.apply_translation([cx, cy, 0.0])
            glass_boxes.append(pane)

    wid = str(wall_cfg.get("id", "Wall"))
    parts: list[tuple[str, trimesh.Trimesh]] = []
    if door_trim_boxes:
        m = trimesh.util.concatenate(door_trim_boxes)
        m.apply_transform(tf)
        if picked_door_frame_rgba is not None:
            trim_col = _to_unit_rgba(picked_door_frame_rgba, (74, 62, 54, 255))
        else:
            trim_col = [0.16, 0.12, 0.10, 1.0] if style_preset == "horror" else [0.22, 0.13, 0.08, 1.0]
        mat = PBRMaterial(name=f"{wid}_DoorTrimMat", baseColorFactor=trim_col, metallicFactor=0.06, roughnessFactor=0.46)
        parts.append(("door_trim", _assign_material(m, mat)))
    if win_trim_boxes:
        m = trimesh.util.concatenate(win_trim_boxes)
        m.apply_transform(tf)
        wcol = [0.32, 0.34, 0.36, 1.0] if style_preset == "horror" else [0.88, 0.89, 0.91, 1.0]
        mat = PBRMaterial(name=f"{wid}_WinFrameMat", baseColorFactor=wcol, metallicFactor=0.22, roughnessFactor=0.35)
        parts.append(("win_trim", _assign_material(m, mat)))
    if glass_boxes:
        m = trimesh.util.concatenate(glass_boxes)
        m.apply_transform(tf)
        gmat = PBRMaterial(
            name=f"{wid}_WinGlassMat",
            baseColorFactor=[0.74, 0.87, 0.97, 0.34],
            metallicFactor=0.12,
            roughnessFactor=0.08,
            alphaMode="BLEND",
        )
        parts.append(("win_glass", _assign_material(m, gmat)))
    return parts


def _darker_pbr_variant(mat: PBRMaterial, name_suffix: str, scale: float = 0.86, roughness_delta: float = 0.06) -> PBRMaterial:
    """Create a subtly deeper recessed-panel variant preserving shared PBR maps."""
    raw_bcf = getattr(mat, "baseColorFactor", None)
    bcf = [float(c) for c in raw_bcf] if raw_bcf is not None and len(raw_bcf) >= 3 else [1.0, 1.0, 1.0, 1.0]
    if len(bcf) == 3:
        bcf.append(1.0)
    alb = getattr(mat, "baseColorTexture", None)
    if alb is not None:
        arr = np.asarray(alb.convert("RGB"), dtype=np.float32) * scale
        alb = Image.fromarray(np.clip(arr, 0.0, 255.0).astype(np.uint8))
    else:
        bcf = [max(0.04, bcf[i] * scale) for i in range(3)] + [bcf[3]]
    raw_rough = getattr(mat, "roughnessFactor", None)
    rough = float(raw_rough) if raw_rough is not None else 0.65
    raw_met = getattr(mat, "metallicFactor", None)
    met = float(raw_met) if raw_met is not None else 0.0
    return PBRMaterial(
        name=f"{getattr(mat, 'name', 'Mat')}_{name_suffix}",
        baseColorTexture=alb,
        baseColorFactor=bcf,
        metallicFactor=met,
        roughnessFactor=min(0.96, rough + roughness_delta),
        metallicRoughnessTexture=getattr(mat, "metallicRoughnessTexture", None),
        normalTexture=getattr(mat, "normalTexture", None),
        doubleSided=False,
    )


def build_door_node(
    door_meta: dict[str, Any],
    *,
    material: PBRMaterial | None = None,
    detailed: bool = False,
    style_preset: str = "low_poly",
) -> tuple[list[tuple[str, trimesh.Trimesh]], np.ndarray]:
    """Build an edge-hinged 3D architectural paneled door (x=0 hinge pivot, y=0 bottom) with handles & hinges."""
    width = door_meta["ox1"] - door_meta["ox0"]
    height = door_meta["oy1"] - door_meta["oy0"]
    door_thickness = 0.046
    mat = material if material is not None else _make_material(f"{door_meta['id']}_Mat", door_meta.get("color_rgba"), (138, 92, 58, 255), roughness=0.62)

    if not detailed or width < 0.35 or height < 0.80:
        door_mesh = trimesh.creation.box(extents=[width, height, door_thickness])
        door_mesh.apply_translation([0.5 * width, 0.5 * height, 0.0])
        door_mesh = _assign_material(door_mesh, mat, normalize_bounds=(width, height, door_thickness))
        parts: list[tuple[str, trimesh.Trimesh]] = [("leaf", door_mesh)]
    else:
        # 3D multi-part shaker paneled leaf preserving hinge pivot x=0, y=0
        stile_w = min(0.115, max(0.065, 0.125 * width))
        bot_rail_h = min(0.18, max(0.09, 0.10 * height))
        mid_rail_h = 0.11
        top_rail_h = 0.115
        mid_y = 0.42 * height
        inner_w = max(0.08, width - 2.0 * stile_w)

        def _box_at(x0: float, x1: float, y0: float, y1: float, thick: float) -> trimesh.Trimesh:
            b = trimesh.creation.box(extents=[x1 - x0, y1 - y0, thick])
            b.apply_translation([0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.0])
            return b

        frame_boxes = [
            _box_at(0.0, stile_w, 0.0, height, door_thickness),
            _box_at(width - stile_w, width, 0.0, height, door_thickness),
            _box_at(stile_w, width - stile_w, 0.0, bot_rail_h, door_thickness),
            _box_at(stile_w, width - stile_w, mid_y - 0.5 * mid_rail_h, mid_y + 0.5 * mid_rail_h, door_thickness),
            _box_at(stile_w, width - stile_w, height - top_rail_h, height, door_thickness),
        ]
        leaf_mesh = trimesh.util.concatenate(frame_boxes)
        leaf_mesh = _assign_material(leaf_mesh, mat, uv_scale=0.95)

        panel_thick = 0.022
        panel_boxes = [
            _box_at(stile_w - 0.002, stile_w + inner_w + 0.002, bot_rail_h - 0.002, mid_y - 0.5 * mid_rail_h + 0.002, panel_thick),
            _box_at(stile_w - 0.002, stile_w + inner_w + 0.002, mid_y + 0.5 * mid_rail_h - 0.002, height - top_rail_h + 0.002, panel_thick),
        ]
        # Thin decorative inner bevel beading inside each bay
        bevel_thick = 0.032
        bevel_w = 0.014
        for py0, py1 in (
            (bot_rail_h, mid_y - 0.5 * mid_rail_h),
            (mid_y + 0.5 * mid_rail_h, height - top_rail_h),
        ):
            if py1 - py0 > 0.08:
                panel_boxes.extend([
                    _box_at(stile_w, stile_w + bevel_w, py0, py1, bevel_thick),
                    _box_at(width - stile_w - bevel_w, width - stile_w, py0, py1, bevel_thick),
                    _box_at(stile_w, width - stile_w, py0, py0 + bevel_w, bevel_thick),
                    _box_at(stile_w, width - stile_w, py1 - bevel_w, py1, bevel_thick),
                ])
        panel_mesh = trimesh.util.concatenate(panel_boxes)
        panel_mat = _darker_pbr_variant(mat, "Panel", scale=0.86, roughness_delta=0.04)
        panel_mesh = _assign_material(panel_mesh, panel_mat, uv_scale=0.95)

        # Metallic lockset: escutcheon plate + spindle + dual lever handles opposite hinge stile
        hx = max(stile_w + 0.04, width - 0.068)
        hy = min(height - 0.25, 0.98)
        plate = trimesh.creation.box(extents=[0.042, 0.145, door_thickness + 0.010])
        plate.apply_translation([hx, hy, 0.0])
        spindle = trimesh.creation.box(extents=[0.020, 0.020, door_thickness + 0.072])
        spindle.apply_translation([hx, hy + 0.015, 0.0])
        lever_front = trimesh.creation.box(extents=[0.105, 0.016, 0.014])
        lever_front.apply_translation([hx - 0.040, hy + 0.015, 0.5 * door_thickness + 0.036])
        lever_back = trimesh.creation.box(extents=[0.105, 0.016, 0.014])
        lever_back.apply_translation([hx - 0.040, hy + 0.015, -(0.5 * door_thickness + 0.036)])

        # Barrel hinges seated along x=0 hinge stile
        hinge_boxes = [plate, spindle, lever_front, lever_back]
        for h_y in (0.28, 0.5 * height, max(0.35, height - 0.28)):
            if 0.18 < h_y < height - 0.18:
                hg = trimesh.creation.box(extents=[0.014, 0.085, door_thickness + 0.014])
                hg.apply_translation([0.004, h_y, 0.0])
                hinge_boxes.append(hg)

        hardware_mesh = trimesh.util.concatenate(hinge_boxes)
        handle_col = [92, 96, 102, 255] if style_preset == "horror" else [206, 210, 216, 255]
        h_mat = PBRMaterial(
            name=f"{door_meta['id']}_HardwareMat",
            baseColorFactor=_to_unit_rgba(handle_col, (206, 210, 216, 255)),
            metallicFactor=0.86,
            roughnessFactor=0.20,
        )
        parts = [
            ("leaf", leaf_mesh),
            ("panels", panel_mesh),
            ("handle", _assign_material(hardware_mesh, h_mat)),
        ]

    wx, wy, wz = door_meta["wall_origin"]
    ux, uz = door_meta["u_dir"]
    nx, nz = door_meta["n_dir"]
    ox0, oy0 = door_meta["ox0"], door_meta["oy0"]
    if door_meta.get("hinge_side") == "right":
        ox0 = door_meta["ox1"]
        # Reverse both horizontal axes to keep a proper rotation about the opposite jamb.
        wx, wz = wx + ux * ox0, wz + uz * ox0
        ux, uz, nx, nz = -ux, -uz, -nx, -nz
        ox0 = 0

    tf = np.eye(4, dtype=np.float64)
    tf[0:3, 0] = [ux, 0.0, uz]
    tf[0:3, 1] = [0.0, 1.0, 0.0]
    tf[0:3, 2] = [nx, 0.0, nz]
    tf[0:3, 3] = [wx + ux * ox0, wy + oy0, wz + uz * ox0]
    return parts, tf


def _build_modular_stylized_counter(
    prop_cfg: dict[str, Any],
    w: float,
    h: float,
    d: float,
    *,
    assets_dir: Path,
    style_preset: str,
) -> list[tuple[str, trimesh.Trimesh]]:
    """Tile normalized cabinet modules along wide counters and top with a continuous stone counter slab."""
    n_mods = max(1, min(8, int(round(w / 0.65))))
    mod_w = w / float(n_mods)
    slab_h = min(0.06, 0.12 * h)
    base_h = max(0.15, h - slab_h)

    parts: list[tuple[str, trimesh.Trimesh]] = []
    for idx in range(n_mods):
        mod_parts = load_stylized_prop_parts(
            "kenney/counter_module",
            (mod_w * 0.995, base_h, d),
            assets_dir=assets_dir,
            style_preset=style_preset,
        )
        x_off = -0.5 * w + (idx + 0.5) * mod_w
        for p_name, mesh in mod_parts:
            mesh.apply_translation([x_off, 0.0, 0.0])
            parts.append((f"mod_{idx}_{p_name}", mesh))

    # Continuous stone countertop slab across full width
    slab = trimesh.creation.box(extents=[w, slab_h, d + 0.015])
    slab.apply_translation([0.0, base_h + 0.5 * slab_h, 0.005])
    slab_mat = load_stylized_pbr_material(
        "counter_stone",
        name=f"{prop_cfg['id']}_CounterTopMat",
        tint_rgba=prop_cfg.get("color_rgba"),
        style_preset=style_preset,
        assets_dir=assets_dir,
    )
    parts.append(("countertop_slab", _assign_material(slab, slab_mat, uv_scale=1.0)))
    return parts


def _load_triposr_prop_parts(
    glb_path: Path,
    target_whd: tuple[float, float, float],
) -> list[tuple[str, trimesh.Trimesh]]:
    """Load a generated TripoSR prop GLB, normalize bottom-center pivot (0, 0, 0), and fit target_whd."""
    sc = trimesh.load(glb_path, force="scene")
    bnds = sc.bounds
    nat_w, nat_h, nat_d = [max(1e-4, float(v)) for v in (bnds[1] - bnds[0])]
    tw, th, td = [max(0.02, float(v)) for v in target_whd]
    shift = np.array([
        -0.5 * float(bnds[0][0] + bnds[1][0]),
        -float(bnds[0][1]),
        -0.5 * float(bnds[0][2] + bnds[1][2]),
    ], dtype=np.float64)

    parts: list[tuple[str, trimesh.Trimesh]] = []
    for idx, node_name in enumerate(sc.graph.nodes_geometry):
        tf, gname = sc.graph[node_name]
        m = sc.geometry[gname].copy()
        m.apply_transform(tf)
        m.apply_translation(shift)
        m.apply_scale([tw / nat_w, th / nat_h, td / nat_d])
        parts.append((f"triposr_{idx}", m))
    return parts


def _build_greybox_prop_mesh(prop_cfg: dict[str, Any], w: float, h: float, d: float) -> trimesh.Trimesh:
    mesh = trimesh.creation.box(extents=[w, h, d])
    mesh.apply_translation([0.0, 0.5 * h, 0.0])
    cat_lower = str(prop_cfg.get("category", "")).lower()
    fallback = tuple(DEFAULT_PROP_COLORS.get(cat_lower, [150, 150, 160, 255]))
    roughness = {
        "sink": 0.35,
        "refrigerator": 0.38,
        "counter": 0.45,
        "stove": 0.48,
        "microwave": 0.48,
        "tv": 0.35,
    }.get(cat_lower, 0.72)
    mat = _make_material(f"{prop_cfg['id']}_Mat", prop_cfg.get("color_rgba"), fallback, roughness=roughness)
    return _assign_material(mesh, mat)


def _to_unit_rgba(rgba: list[int] | None, fallback: tuple[int, int, int, int]) -> list[float]:
    """Convert 0-255 sRGB RGBA list to glTF 2.0 linear-RGB baseColorFactor."""
    vals = rgba if rgba and len(rgba) >= 3 else list(fallback)
    out = [_srgb_to_linear(float(v) / 255.0) for v in vals[:3]]
    out.append(float(vals[3]) / 255.0 if len(vals) > 3 else 1.0)
    return out


def _reskin_realistic_parts(
    prop_cfg: dict[str, Any],
    parts: list[tuple[str, trimesh.Trimesh]],
    tex_bundle: dict[str, Any] | None,
    base_dir: Path | None,
    *,
    assets_dir: Path = DEFAULT_ASSETS_DIR,
) -> list[tuple[str, trimesh.Trimesh]]:
    """Apply crisp room-matched PBR textures & de-lit linear-RGB materials onto 3D prop geometry."""
    cat = str(prop_cfg.get("category", "")).lower()
    fallback = tuple(DEFAULT_PROP_COLORS.get(cat, [150, 150, 160, 255]))
    prim_rgba = (tex_bundle or {}).get("primary_rgba") or prop_cfg.get("color_rgba")
    sec_rgba = (tex_bundle or {}).get("secondary_rgba")
    prim_ints = [int(v) for v in (prim_rgba if prim_rgba and len(prim_rgba) >= 3 else fallback)[:3]] + [255]
    sec_ints = ([int(v) for v in sec_rgba[:3]] + [255]) if (sec_rgba and len(sec_rgba) >= 3) else None
    prim_f = _to_unit_rgba(prim_ints, fallback)
    sec_f = _to_unit_rgba(sec_ints, fallback) if sec_ints is not None else None

    mr_img: Image.Image | None = None
    nrm_img: Image.Image | None = None
    bedcover_img: Image.Image | None = None
    if tex_bundle and base_dir is not None:
        mr_rel = tex_bundle.get("roughness")
        if mr_rel and (base_dir / mr_rel).is_file():
            mr_img = _optional_image(base_dir / mr_rel)
        nrm_rel = tex_bundle.get("normal")
        if nrm_rel and (base_dir / nrm_rel).is_file():
            nrm_img = _optional_image(base_dir / nrm_rel)
        bc_rel = tex_bundle.get("bedcover_albedo")
        if bc_rel and (base_dir / bc_rel).is_file():
            bedcover_img = _optional_image(base_dir / bc_rel)

    def _pbr_cc0(mat_key: str, suffix: str, tint_vals: list[int] | None, rough_ov: float | None = None, tint_str: float = 0.84) -> PBRMaterial:
        return load_stylized_pbr_material(
            mat_key,
            name=f"{prop_cfg['id']}_{suffix}",
            tint_rgba=tint_vals,
            style_preset="low_poly",
            assets_dir=assets_dir,
            roughness_override=rough_ov,
            tint_strength=tint_str,
            apply_theme=False,
        )

    all_mins = np.min([m.bounds[0] for _, m in parts], axis=0)
    all_maxs = np.max([m.bounds[1] for _, m in parts], axis=0)
    total_w = max(1e-4, float(all_maxs[0] - all_mins[0]))
    total_h = max(1e-4, float(all_maxs[1] - all_mins[1]))
    total_d = max(1e-4, float(all_maxs[2] - all_mins[2]))
    prim_chroma = max(prim_ints[:3]) - min(prim_ints[:3])

    reskinned: list[tuple[str, trimesh.Trimesh]] = []
    for pname, orig_mesh in parts:
        mesh = orig_mesh.copy()
        orig_mat = getattr(mesh.visual, "material", None)
        mname = str(getattr(orig_mat, "name", "") or pname).lower()

        # Preserve shiny metallic handles, faucets, and chrome pulls (never override counter slab)
        if (cat == "chair" and "metalmedium" in mname) or (
            cat in {"cabinet", "wardrobe", "desk", "refrigerator"}
            and "metal" in mname
            and "metallight" not in mname
            and "countertop" not in pname
        ):
            mat = PBRMaterial(name=f"{prop_cfg['id']}_{pname}_Chrome", baseColorFactor=[0.58, 0.62, 0.67, 1.0], metallicFactor=0.84, roughnessFactor=0.20)
            reskinned.append((pname, _assign_material(mesh, mat)))
            continue

        if cat == "counter":
            if "countertop_slab" in pname:
                mat = _pbr_cc0("counter_stone", "CounterTopReal", prim_ints, rough_ov=0.28, tint_str=0.88)
                reskinned.append((pname, _assign_material(mesh, mat, uv_scale=1.35)))
            elif "metal" in mname:
                # Drawer/door pull handle
                mat = PBRMaterial(name=f"{prop_cfg['id']}_{pname}_Chrome", baseColorFactor=[0.62, 0.66, 0.72, 1.0], metallicFactor=0.86, roughnessFactor=0.18)
                reskinned.append((pname, _assign_material(mesh, mat)))
            else:
                cab_ints = list(sec_ints) if sec_ints is not None else [104, 86, 76, 255]
                is_washed = (max(cab_ints[:3]) - min(cab_ints[:3])) < 14 and max(cab_ints[:3]) > 170
                if is_washed:
                    cab_ints = [104, 86, 76, 255]
                if "wooddark" in mname:
                    cab_ints = [max(24, int(c * 0.72)) for c in cab_ints[:3]] + [255]
                mat = _pbr_cc0("door_wood", f"Cab_{pname}", cab_ints, rough_ov=0.46)
                reskinned.append((pname, _assign_material(mesh, mat, uv_scale=1.0)))
            continue

        if cat == "bed":
            if "carpetwhite" in mname:
                mat = PBRMaterial(name=f"{prop_cfg['id']}_Pillow", baseColorFactor=[0.84, 0.86, 0.90, 1.0], metallicFactor=0.0, roughnessFactor=0.86)
                reskinned.append((pname, _assign_material(mesh, mat)))
            elif "carpet" in mname:
                if bedcover_img is not None:
                    mat = PBRMaterial(
                        name=f"{prop_cfg['id']}_BedCoverReal",
                        baseColorTexture=bedcover_img,
                        baseColorFactor=[1.0, 1.0, 1.0, 1.0],
                        metallicFactor=0.0,
                        roughnessFactor=0.84,
                        normalTexture=nrm_img,
                    )
                    reskinned.append((pname, _assign_material(mesh, mat, uv_scale=1.35)))
                else:
                    mat = PBRMaterial(
                        name=f"{prop_cfg['id']}_BedCoverReal",
                        baseColorFactor=prim_f,
                        metallicFactor=0.0,
                        roughnessFactor=0.84,
                        normalTexture=nrm_img,
                    )
                    reskinned.append((pname, _assign_material(mesh, mat, uv_scale=1.2)))
            else:
                wood_ints = list(sec_ints) if sec_ints is not None else [148, 114, 78, 255]
                mat = _pbr_cc0("door_wood", "BedFrameReal", wood_ints, rough_ov=0.52)
                reskinned.append((pname, _assign_material(mesh, mat, uv_scale=1.0)))
            continue

        if cat in {"sofa", "chair"}:
            if "wood" in mname:
                mat = _pbr_cc0("door_wood", "SeatWood", [112, 74, 48, 255], rough_ov=0.52)
                reskinned.append((pname, _assign_material(mesh, mat, uv_scale=1.0)))
                continue
            if "carpet" in mname:
                mat = PBRMaterial(
                    name=f"{prop_cfg['id']}_FabricReal",
                    baseColorFactor=prim_f,
                    metallicFactor=0.0,
                    roughnessFactor=0.80,
                    normalTexture=nrm_img,
                )
                reskinned.append((pname, _assign_material(mesh, mat, uv_scale=1.2)))
                continue

        if cat == "sink":
            if "wood" in mname:
                mat = PBRMaterial(name=f"{prop_cfg['id']}_SinkCab", baseColorFactor=[0.24, 0.15, 0.08, 1.0], metallicFactor=0.04, roughnessFactor=0.55)
            else:
                mat = PBRMaterial(name=f"{prop_cfg['id']}_Steel", baseColorFactor=[0.56, 0.60, 0.65, 1.0], metallicFactor=0.82, roughnessFactor=0.20)
            reskinned.append((pname, _assign_material(mesh, mat)))
            continue

        if cat == "stove":
            if "metaldark" in mname:
                mat = PBRMaterial(name=f"{prop_cfg['id']}_Grate", baseColorFactor=[0.025, 0.027, 0.032, 1.0], metallicFactor=0.45, roughnessFactor=0.50)
            elif "carpet" in mname:
                mat = PBRMaterial(name=f"{prop_cfg['id']}_Burner", baseColorFactor=[0.14, 0.16, 0.18, 1.0], metallicFactor=0.65, roughnessFactor=0.32)
            else:
                mat = PBRMaterial(name=f"{prop_cfg['id']}_StoveBody", baseColorFactor=prim_f, metallicFactor=0.42, roughnessFactor=0.18)
            reskinned.append((pname, _assign_material(mesh, mat)))
            continue

        if cat == "refrigerator":
            r_col = prim_f if "metallight" in mname else [max(0.02, c * 0.85) for c in prim_f[:3]] + [1.0]
            mat = PBRMaterial(name=f"{prop_cfg['id']}_FridgeReal", baseColorFactor=r_col, metallicFactor=0.36, roughnessFactor=0.18)
            reskinned.append((pname, _assign_material(mesh, mat)))
            continue

        if cat == "microwave":
            pb = mesh.bounds
            p_ext = pb[1] - pb[0]
            pz_ctr = 0.5 * float(pb[0][2] + pb[1][2])
            if "glass" in mname:
                # Extrude/nudge thin flat glass quad strictly forward (+Z) to eliminate any Z-fighting
                if float(p_ext[2]) < 0.004:
                    gw = max(0.05, float(p_ext[0]))
                    gh = max(0.04, float(p_ext[1]))
                    gcx = 0.5 * float(pb[0][0] + pb[1][0])
                    gcy = 0.5 * float(pb[0][1] + pb[1][1])
                    mesh = trimesh.creation.box(extents=[gw, gh, 0.006])
                    mesh.apply_translation([gcx, gcy, float(pb[1][2]) + 0.004])
                else:
                    mesh.apply_translation([0.0, 0.0, 0.004])
                mat = PBRMaterial(name=f"{prop_cfg['id']}_MicroGlass", baseColorFactor=[0.014, 0.018, 0.026, 1.0], metallicFactor=0.48, roughnessFactor=0.06)
            elif "metalmedium" in mname and pz_ctr > float(all_maxs[2]) - 0.15 * total_d and float(p_ext[0]) < 0.25 * total_w:
                mesh.apply_translation([0.0, 0.0, 0.004])
                mat = PBRMaterial(name=f"{prop_cfg['id']}_MicroHandle", baseColorFactor=[0.66, 0.70, 0.76, 1.0], metallicFactor=0.88, roughnessFactor=0.16)
            elif "carpetwhite" in mname and float(p_ext[2]) < 0.22 * total_d and pz_ctr > 0.2 * total_d:
                mat = PBRMaterial(name=f"{prop_cfg['id']}_MicroDoor", baseColorFactor=[0.045, 0.050, 0.062, 1.0], metallicFactor=0.52, roughnessFactor=0.24)
            elif "metaldark" in mname:
                mat = PBRMaterial(name=f"{prop_cfg['id']}_MicroTrim", baseColorFactor=[0.025, 0.028, 0.035, 1.0], metallicFactor=0.32, roughnessFactor=0.38)
            else:
                mat = PBRMaterial(name=f"{prop_cfg['id']}_MicroBody", baseColorFactor=prim_f, metallicFactor=0.42, roughnessFactor=0.26)
            reskinned.append((pname, _assign_material(mesh, mat)))
            continue

        if cat in {"tv", "monitor"}:
            if "metaldark" in mname:
                mat = PBRMaterial(name=f"{prop_cfg['id']}_KeyboardBase", baseColorFactor=[0.020, 0.022, 0.028, 1.0], metallicFactor=0.25, roughnessFactor=0.35)
            elif "metalmedium" in mname:
                mat = PBRMaterial(name=f"{prop_cfg['id']}_Chassis", baseColorFactor=prim_f, metallicFactor=0.42, roughnessFactor=0.28)
            else:
                mat = PBRMaterial(name=f"{prop_cfg['id']}_DisplayScreen", baseColorFactor=[0.014, 0.018, 0.028, 1.0], metallicFactor=0.28, roughnessFactor=0.08)
            reskinned.append((pname, _assign_material(mesh, mat)))
            continue

        if cat == "mirror":
            mat = PBRMaterial(
                name=f"{prop_cfg['id']}_MirrorGlass",
                baseColorFactor=[0.78, 0.84, 0.88, 1.0],
                metallicFactor=0.92,
                roughnessFactor=0.06,
                doubleSided=False,
            )
            reskinned.append((pname, _assign_material(mesh, mat)))
            continue

        if cat in {"cabinet", "wardrobe", "bookshelf"}:
            is_upper = float(prop_cfg.get("elevation_m", 0.0)) >= 1.0
            cab_col = [164, 134, 114, 255] if (is_upper and prim_chroma <= 14) else prim_ints
            if "wooddark" in mname:
                recess_col = _to_unit_rgba([max(28, int(c * 0.76)) for c in cab_col[:3]] + [255], (90, 72, 58, 255))
                mat = PBRMaterial(name=f"{prop_cfg['id']}_PanelRecess", baseColorFactor=recess_col, metallicFactor=0.05, roughnessFactor=0.48)
                reskinned.append((pname, _assign_material(mesh, mat)))
                continue
            if prim_chroma <= 22 and max(prim_ints[:3]) >= 145 and not is_upper:
                # Painted metal/laminate almirah (e.g. Room 1 steel wardrobe) -> satin lacquer/metal finish with micro-normal
                mat = _pbr_cc0("wall_plaster", f"CabLacquer_{pname}", prim_ints, rough_ov=0.40, tint_str=0.92)
                mat.metallicFactor = 0.16
                reskinned.append((pname, _assign_material(mesh, mat, uv_scale=1.1)))
                continue
            mat = _pbr_cc0("door_wood", f"CabWood_{pname}", cab_col, rough_ov=0.46, tint_str=0.86)
            reskinned.append((pname, _assign_material(mesh, mat, uv_scale=1.0)))
            continue

        if cat in {"desk", "table"}:
            desk_col = [110, 78, 54, 255] if max(prim_ints[:3]) < 42 else prim_ints
            mat = _pbr_cc0("door_wood", f"DeskWood_{pname}", desk_col, rough_ov=0.48, tint_str=0.86)
            reskinned.append((pname, _assign_material(mesh, mat, uv_scale=1.0)))
            continue

        # Default realistic material reskinning: real extracted linear de-lit color + planar UVs + micro-normal
        mat = PBRMaterial(
            name=f"{prop_cfg['id']}_{pname}_Real",
            baseColorFactor=prim_f,
            metallicFactor=0.08,
            roughnessFactor=0.54,
            metallicRoughnessTexture=mr_img,
            normalTexture=nrm_img,
        )
        reskinned.append((pname, _assign_material(mesh, mat, uv_scale=1.0)))
    return reskinned


def build_prop_node(
    prop_cfg: dict[str, Any],
    floor_y: float = 0.0,
    *,
    mode: str = "greybox",
    style_preset: str = "low_poly",
    base_dir: Path | None = None,
    assets_dir: Path | None = None,
    catalog: dict[str, Any] | None = None,
    realistic_tex_bundle: dict[str, Any] | None = None,
    hero_crop: str | None = None,
    use_parametric: bool = False,
    counter_roughness: float = 0.30,
    counter_disable_roughness_map: bool = False,
) -> tuple[list[tuple[str, trimesh.Trimesh]] | trimesh.Trimesh, np.ndarray]:
    """Build a floor-snapped or elevated oriented prop mesh/group with local bottom-center origin."""
    w, h, d = [float(v) for v in prop_cfg["size_whd"]]
    cx, _, cz = [float(v) for v in prop_cfg["center_xyz"]]
    elevation_m = float(prop_cfg.get("elevation_m", 0.0))
    yaw_rad = math.radians(float(prop_cfg.get("yaw_deg", 0.0)))

    cos_y, sin_y = math.cos(yaw_rad), math.sin(yaw_rad)
    tf = np.eye(4, dtype=np.float64)
    tf[0, 0], tf[0, 2] = cos_y, sin_y
    tf[2, 0], tf[2, 2] = -sin_y, cos_y
    tf[0:3, 3] = [cx, floor_y + elevation_m, cz]

    mode_l = (mode or "greybox").lower()
    cat_lower = str(prop_cfg.get("category", "")).lower()
    a_dir = assets_dir if assets_dir is not None else DEFAULT_ASSETS_DIR
    locked = prop_cfg.get("stylized_asset_id") if prop_cfg.get("stylized_asset_id_locked") else None
    modular = cat_lower == "counter" and w >= .30 and not locked

    if mode_l == "realistic":
        hero_path, hero_reason = None, "Asset root unavailable"
        if not locked and base_dir is not None:
            hero_path, hero_reason = resolve_hero(prop_cfg, base_dir, crop_reference=hero_crop)
        if hero_path is not None:
            parts = _load_triposr_prop_parts(hero_path, (w, h, d))
            if parts:
                prop_cfg["geometry_source"] = "reconstructed_mesh"
                prop_cfg.setdefault("requires_review", False)
                prop_cfg.pop("geometry_fallback_reason", None)
                return parts, tf
            hero_reason = "Validated mesh could not be converted to renderable parts"
        prop_cfg["geometry_source"] = "library_match"
        if not locked and prop_cfg.get("realistic_mesh"):
            prop_cfg["requires_review"] = True
            prop_cfg["geometry_fallback_reason"] = hero_reason
        else:
            prop_cfg.setdefault("requires_review", False)
            prop_cfg.pop("geometry_fallback_reason", None)

        # Engine V2.6.2+: sleek thin framed mirror instead of a thick TV/box placeholder
        if cat_lower == "mirror":
            frame_thick = min(0.045, max(0.022, d if prop_cfg.get("physical_geometry_kind") == "thin_surface" else d * 0.16))
            border = max(0.025, min(0.055, min(w, h) * 0.06))
            frame_mat = PBRMaterial(name=f"{prop_cfg['id']}_MirrorFrame", baseColorFactor=[0.09, 0.07, 0.06, 1.0], metallicFactor=0.22, roughnessFactor=0.40)
            glass_mat = PBRMaterial(name=f"{prop_cfg['id']}_MirrorGlass", baseColorFactor=[0.82, 0.88, 0.92, 1.0], metallicFactor=0.95, roughnessFactor=0.04)
            frame_mesh = trimesh.creation.box(extents=[w, h, frame_thick])
            frame_mesh.apply_translation([0.0, 0.5 * h, 0.0])
            glass_mesh = trimesh.creation.box(extents=[max(0.05, w - 2.0 * border), max(0.05, h - 2.0 * border), 0.008])
            glass_mesh.apply_translation([0.0, 0.5 * h, 0.5 * frame_thick + 0.002])
            return [
                ("frame", _assign_material(frame_mesh, frame_mat)),
                ("glass", _assign_material(glass_mesh, glass_mat)),
            ], tf

        # Engine V2.6.3 opt-in parametric multi-part furniture generator preserving real extracted PBR textures
        if use_parametric and not locked and cat_lower in {"bed", "wardrobe", "cabinet", "refrigerator", "desk", "table", "chair", "counter"}:
            from src.parametric_furniture import build_parametric_prop_parts
            fb_rgba = tuple(DEFAULT_PROP_COLORS.get(cat_lower, [150, 150, 160, 255]))
            prim_rgba = (realistic_tex_bundle or {}).get("primary_rgba") or prop_cfg.get("color_rgba")
            sec_rgba = (realistic_tex_bundle or {}).get("secondary_rgba") or prim_rgba
            prim_ints = [int(v) for v in (prim_rgba if prim_rgba and len(prim_rgba) >= 3 else fb_rgba)[:3]] + [255]
            sec_ints = [int(v) for v in (sec_rgba if sec_rgba and len(sec_rgba) >= 3 else fb_rgba)[:3]] + [255]
            bc_img = None
            nrm_img = None
            if realistic_tex_bundle and base_dir is not None:
                bc_rel = realistic_tex_bundle.get("bedcover_albedo")
                if bc_rel and (base_dir / bc_rel).is_file():
                    bc_img = _optional_image(base_dir / bc_rel)
                nrm_rel = realistic_tex_bundle.get("normal")
                if nrm_rel and (base_dir / nrm_rel).is_file():
                    nrm_img = _optional_image(base_dir / nrm_rel)
            if cat_lower == "bed":
                if bc_img is not None:
                    prim_mat = PBRMaterial(name=f"{prop_cfg['id']}_BedCoverReal", baseColorTexture=bc_img, baseColorFactor=[1.0, 1.0, 1.0, 1.0], metallicFactor=0.0, roughnessFactor=0.84, normalTexture=nrm_img)
                else:
                    prim_mat = load_stylized_pbr_material("fabric_bed", name=f"{prop_cfg['id']}_BedCoverPBR", tint_rgba=prim_ints, style_preset="low_poly", assets_dir=a_dir, roughness_override=0.84, tint_strength=0.85, apply_theme=False)
                sec_mat = load_stylized_pbr_material("door_wood", name=f"{prop_cfg['id']}_BedFramePBR", tint_rgba=sec_ints if max(sec_ints[:3]) - min(sec_ints[:3]) >= 10 else [96, 72, 54, 255], style_preset="low_poly", assets_dir=a_dir, roughness_override=0.56, tint_strength=0.86, apply_theme=False)
            elif cat_lower == "counter":
                prim_mat = load_stylized_pbr_material("counter_stone", name=f"{prop_cfg['id']}_CounterTopPBR", tint_rgba=prim_ints, style_preset="low_poly", assets_dir=a_dir, roughness_override=counter_roughness, tint_strength=0.88, apply_theme=False, disable_roughness_map=counter_disable_roughness_map)
                cab_ints = sec_ints if not ((max(sec_ints[:3]) - min(sec_ints[:3])) < 14 and max(sec_ints[:3]) > 170) else [104, 86, 76, 255]
                sec_mat = load_stylized_pbr_material("door_wood", name=f"{prop_cfg['id']}_CounterCabPBR", tint_rgba=cab_ints, style_preset="low_poly", assets_dir=a_dir, roughness_override=0.48, tint_strength=0.86, apply_theme=False)
            elif cat_lower == "refrigerator":
                prim_mat = _load_realistic_pbr_material(realistic_tex_bundle, base_dir, name=f"{prop_cfg['id']}_FridgeFront", fallback_rgba=prim_ints, default_rgba=fb_rgba, default_roughness=0.28)
                sec_mat = PBRMaterial(name=f"{prop_cfg['id']}_FridgeBody", baseColorFactor=[c / 255.0 * 0.88 for c in prim_ints[:3]] + [1.0], metallicFactor=0.22, roughnessFactor=0.34)
            elif cat_lower in {"wardrobe", "cabinet", "desk", "table"}:
                prim_mat = load_stylized_pbr_material("door_wood", name=f"{prop_cfg['id']}_FrontPBR", tint_rgba=prim_ints, style_preset="low_poly", assets_dir=a_dir, roughness_override=0.48, tint_strength=0.86, apply_theme=False)
                sec_ints_d = [max(24, int(c * 0.82)) for c in sec_ints[:3]] + [255]
                sec_mat = load_stylized_pbr_material("door_wood", name=f"{prop_cfg['id']}_BodyPBR", tint_rgba=sec_ints_d, style_preset="low_poly", assets_dir=a_dir, roughness_override=0.56, tint_strength=0.86, apply_theme=False)
            else:
                prim_mat = _load_realistic_pbr_material(realistic_tex_bundle, base_dir, name=f"{prop_cfg['id']}_SeatPBR", fallback_rgba=prim_ints, default_rgba=fb_rgba, default_roughness=0.72)
                sec_mat = load_stylized_pbr_material("door_wood", name=f"{prop_cfg['id']}_LegsPBR", tint_rgba=[78, 60, 46, 255], style_preset="low_poly", assets_dir=a_dir, roughness_override=0.54, tint_strength=0.85, apply_theme=False)
            param_parts = build_parametric_prop_parts(prop_cfg, w, h, d, primary_mat=prim_mat, secondary_mat=sec_mat, assign_fn=_assign_material)
            if param_parts:
                prop_cfg["geometry_source"] = "procedural"
                prop_cfg["parametric_generator"] = "v263"
                return param_parts, tf

        # Build 3D multi-part furniture geometry reskinned with the room's real extracted PBR textures/colors
        try:
            if modular:
                raw_parts = _build_modular_stylized_counter(prop_cfg, w, h, d, assets_dir=a_dir, style_preset="low_poly")
            else:
                asset_id = locked or select_stylized_asset_id(prop_cfg, catalog=catalog)
                raw_parts = load_stylized_prop_parts(asset_id, (w, h, d), assets_dir=a_dir, style_preset="low_poly")
            if raw_parts:
                prop_cfg["asset_id"] = "kenney/counter_module" if modular else asset_id
                if prop_cfg.get("stylized_asset_id_locked") and prop_cfg["asset_id"] == prop_cfg.get("stylized_asset_id"):
                    prop_cfg["geometry_source"] = "manually_selected"
                return _reskin_realistic_parts(prop_cfg, raw_parts, realistic_tex_bundle, base_dir, assets_dir=a_dir), tf
        except FileNotFoundError:
            pass

        # Fallback if assets_cc0 is absent: clean textured box
        prop_cfg["geometry_source"] = "greybox"
        prop_cfg["requires_review"] = True
        prop_cfg["geometry_fallback_reason"] = (f"Locked library asset unavailable: {locked}" if locked
                                                else "No usable hero or library mesh")
        fallback = tuple(DEFAULT_PROP_COLORS.get(cat_lower, [150, 150, 160, 255]))
        mat = _load_realistic_pbr_material(
            realistic_tex_bundle,
            base_dir,
            name=f"{prop_cfg['id']}_RealMat",
            fallback_rgba=prop_cfg.get("color_rgba"),
            default_rgba=fallback,
            default_roughness=0.55 if cat_lower in {"sink", "refrigerator", "counter", "stove", "microwave", "tv"} else 0.72,
        )
        mesh = trimesh.creation.box(extents=[w, h, d])
        mesh.apply_translation([0.0, 0.5 * h, 0.0])
        mesh = _assign_material(mesh, mat, normalize_bounds=(w, h, d))
        return [("body", mesh)], tf

    if mode_l == "stylized":
        if use_parametric and not locked and cat_lower in {"bed", "wardrobe", "cabinet", "refrigerator", "desk", "table", "chair", "counter", "mirror"}:
            from src.parametric_furniture import build_parametric_prop_parts
            fb_rgba = tuple(DEFAULT_PROP_COLORS.get(cat_lower, [150, 150, 160, 255]))
            prim_mat = _make_material(f"{prop_cfg['id']}_StyPrim", prop_cfg.get("color_rgba"), fb_rgba, roughness=0.62)
            sec_rgba = [max(24, int(c * 0.78)) for c in (prop_cfg.get("color_rgba") or fb_rgba)[:3]] + [255]
            sec_mat = _make_material(f"{prop_cfg['id']}_StySec", sec_rgba, fb_rgba, roughness=0.68)
            param_parts = build_parametric_prop_parts(prop_cfg, w, h, d, primary_mat=prim_mat, secondary_mat=sec_mat, assign_fn=_assign_material)
            if param_parts:
                prop_cfg["stylized_asset_id"] = f"parametric/{cat_lower}_v263"
                return param_parts, tf
        try:
            if modular:
                parts = _build_modular_stylized_counter(prop_cfg, w, h, d, assets_dir=a_dir, style_preset=style_preset)
                prop_cfg["stylized_asset_id"] = "kenney/counter_module"
                return parts, tf
            asset_id = locked or select_stylized_asset_id(prop_cfg, catalog=catalog)
            prop_cfg["stylized_asset_id"] = asset_id
            parts = load_stylized_prop_parts(asset_id, (w, h, d), assets_dir=a_dir, style_preset=style_preset)
            if parts:
                return parts, tf
        except FileNotFoundError:
            pass

    mesh = _build_greybox_prop_mesh(prop_cfg, w, h, d)
    if mode_l == "greybox":
        return mesh, tf
    return [("body", mesh)], tf


def _add_node_parts(
    scene: trimesh.Scene,
    node_name: str,
    parts: list[tuple[str, trimesh.Trimesh]] | trimesh.Trimesh,
    tf: np.ndarray,
) -> None:
    """Attach a single mesh directly or attach multi-material submeshes under a parent transform node."""
    if isinstance(parts, trimesh.Trimesh):
        scene.add_geometry(parts, node_name=node_name, geom_name=f"{node_name}_Mesh", transform=tf)
        return
    if len(parts) == 1:
        _, only_mesh = parts[0]
        scene.add_geometry(only_mesh, node_name=node_name, geom_name=f"{node_name}_Mesh", transform=tf)
        return

    scene.graph.update(frame_to=node_name, matrix=tf)
    for part_tag, part_mesh in parts:
        child_node = f"{node_name}_{part_tag}"
        scene.add_geometry(
            part_mesh,
            node_name=child_node,
            geom_name=f"{child_node}_Mesh",
            parent_node_name=node_name,
        )


def build_scene_from_manifest(
    manifest: dict[str, Any],
    *,
    mode: str = "greybox",
    style_preset: str = "low_poly",
    base_dir: str | Path | None = None,
    assets_dir: str | Path | None = None,
    uv_scale: float = 1.0,
) -> trimesh.Scene:
    """Assemble a separated hierarchical trimesh.Scene in greybox, realistic, or stylized mode."""
    validate_manifest(manifest, base_dir=base_dir, assets_dir=assets_dir or DEFAULT_ASSETS_DIR)
    scene = trimesh.Scene()
    floor_cfg = manifest["floor"]
    floor_y = float(floor_cfg.get("y", 0.0))
    ceiling_h = float(manifest.get("ceiling_height_m", 2.65))
    mode_l = (mode or "greybox").lower()
    if mode_l not in {"greybox", "realistic", "stylized"}:
        raise ValueError(f"Unsupported mode {mode!r}; expected 'greybox', 'realistic', or 'stylized'.")

    b_dir = Path(base_dir) if base_dir is not None else None
    a_dir = Path(assets_dir) if assets_dir is not None else DEFAULT_ASSETS_DIR
    catalog = load_catalog(a_dir) if mode_l in {"stylized", "realistic"} else None
    real_tex = manifest.get("realistic_textures", {})

    # 1. Floor material & mesh
    floor_mat: PBRMaterial | None = None
    if mode_l == "realistic":
        floor_mat = _load_realistic_pbr_material(
            real_tex.get("floor"),
            b_dir,
            name="Floor_RealMat",
            fallback_rgba=floor_cfg.get("color_rgba"),
            default_rgba=(196, 164, 132, 255),
            default_roughness=0.58,
        )
    elif mode_l == "stylized":
        prop_cats = {str(p.get("category", "")).lower() for p in manifest.get("props", [])}
        hint = str(floor_cfg.get("material_hint", "")).lower()
        is_tile = ("tile" in hint) or bool(prop_cats & {"stove", "sink", "refrigerator", "counter"})
        mat_key = "floor_tile" if is_tile else "floor_wood"
        floor_mat = load_stylized_pbr_material(
            mat_key,
            name=f"Floor_Stylized_{style_preset}",
            tint_rgba=None if style_preset != "low_poly" else floor_cfg.get("color_rgba"),
            style_preset=style_preset,
            assets_dir=a_dir,
        )
    scene.add_geometry(build_floor_mesh(floor_cfg, material=floor_mat, uv_scale=uv_scale), node_name="Floor", geom_name="Floor_Mesh")
    ceiling = manifest.get("ceiling")
    if ceiling is not None and ceiling.get("enabled", True):
        thickness = ceiling.get("thickness_m", .08)
        slab = dict(ceiling, polygon_xz=floor_cfg["polygon_xz"], y=floor_y + ceiling_h + thickness)
        mat = _make_material("Ceiling_Mat", slab.get("color_rgba"), (238, 236, 230, 255))
        scene.add_geometry(build_floor_mesh(slab, material=mat), node_name="Ceiling", geom_name="Ceiling_Mesh")

    # 2. Walls & door openings (clean orthogonal corner spans -> zero Z-fighting)
    walls_list = manifest.get("walls", [])
    corner_spans = _compute_wall_corner_spans(walls_list, floor_cfg.get("polygon_xz"))
    door_frames_map: dict[str, list[int]] = {}
    if mode_l == "realistic":
        for did, dbundle in (real_tex.get("doors") or {}).items():
            if isinstance(dbundle, dict) and dbundle.get("frame_rgba"):
                door_frames_map[did] = dbundle["frame_rgba"]

    all_doors: list[dict[str, Any]] = []
    for wall_cfg in walls_list:
        wall_id = wall_cfg.get("id", "Wall")
        wall_mat: PBRMaterial | None = None
        if mode_l == "realistic":
            wall_mat = _load_realistic_pbr_material(
                real_tex.get("walls", {}).get(wall_id),
                b_dir,
                name=f"{wall_id}_RealMat",
                fallback_rgba=wall_cfg.get("color_rgba"),
                default_rgba=(230, 227, 220, 255),
                default_roughness=0.86,
            )
        elif mode_l == "stylized":
            wall_mat = load_stylized_pbr_material(
                "wall_plaster",
                name=f"{wall_id}_Stylized_{style_preset}",
                tint_rgba=wall_cfg.get("color_rgba") if style_preset == "low_poly" else None,
                style_preset=style_preset,
                assets_dir=a_dir,
            )
        wall_mesh, doors_meta = build_wall_mesh(
            wall_cfg,
            ceiling_h,
            floor_y=floor_y,
            material=wall_mat,
            uv_scale=uv_scale,
            span_override=corner_spans.get(wall_id),
        )
        scene.add_geometry(wall_mesh, node_name=wall_id, geom_name=f"{wall_id}_Mesh")
        if manifest.get("gameplay"):
            for opening in wall_cfg.get("openings", []):
                if opening["type"] != "window":
                    continue
                wid = opening["id"]
                scene.graph.update(frame_to=wid, matrix=np.eye(4))
                parts = build_opening_trim_parts(dict(wall_cfg, openings=[opening]), ceiling_h,
                                                  floor_y=floor_y, style_preset=style_preset)
                for tag, mesh in parts:
                    name = wid + ("_glass" if tag == "win_glass" else "_frame")
                    scene.add_geometry(mesh, node_name=name, geom_name=name + "_Mesh", parent_node_name=wid)
        if mode_l != "greybox":
            trim_parts = build_opening_trim_parts(
                dict(wall_cfg, openings=[o for o in wall_cfg.get("openings", []) if o["type"] != "window"])
                if manifest.get("gameplay") else wall_cfg,
                ceiling_h,
                floor_y=floor_y,
                style_preset=style_preset,
                door_frames_rgba=door_frames_map or None,
            )
            for tag, t_mesh in trim_parts:
                trim_node = f"{wall_id}_{tag}"
                scene.add_geometry(t_mesh, node_name=trim_node, geom_name=f"{trim_node}_Mesh", parent_node_name=wall_id)
        all_doors.extend(doors_meta)

    # 3. Hinged Doors
    for door_meta in all_doors:
        door_id = door_meta["id"]
        door_mat: PBRMaterial | None = None
        if mode_l == "realistic":
            door_bundle = real_tex.get("doors", {}).get(door_id) or {}
            door_tint = list(door_bundle.get("primary_rgba") or door_meta.get("color_rgba") or [138, 92, 58, 255])
            d_rgb = [int(v) for v in door_tint[:3]]
            is_painted_white = (door_bundle.get("finish") == "painted") or (
                (max(d_rgb) - min(d_rgb)) <= 24 and min(d_rgb) >= 165
            )
            if not is_painted_white and (0.299 * d_rgb[0] + 0.587 * d_rgb[1] + 0.114 * d_rgb[2]) < 62.0:
                door_tint = [94, 66, 52, 255]
            door_mat = load_stylized_pbr_material(
                "wall_plaster" if is_painted_white else "door_wood",
                name=f"{door_id}_RealMat",
                tint_rgba=door_tint,
                style_preset="low_poly",
                assets_dir=a_dir,
                roughness_override=0.44 if is_painted_white else 0.54,
                tint_strength=0.92 if is_painted_white else 0.86,
                apply_theme=False,
            )
        elif mode_l == "stylized":
            door_mat = load_stylized_pbr_material(
                "door_wood",
                name=f"{door_id}_Stylized_{style_preset}",
                tint_rgba=door_meta.get("color_rgba") if style_preset == "low_poly" else None,
                style_preset=style_preset,
                assets_dir=a_dir,
            )
        door_parts, door_tf = build_door_node(
            door_meta,
            material=door_mat,
            detailed=(mode_l != "greybox"),
            style_preset=style_preset,
        )
        if mode_l == "greybox" and len(door_parts) == 1:
            _add_node_parts(scene, door_id, door_parts[0][1], door_tf)
        else:
            _add_node_parts(scene, door_id, door_parts, door_tf)

    # 4. Props (seat bed-top laptops/lamps directly onto mattress height for 3D furniture)
    eng_ver = str((manifest.get("reconstruction_meta") or {}).get("engine_version", ""))
    use_parametric_v263 = eng_ver.startswith(("2.6.3", "2.6.4", "2.6.5", "2.8"))
    counter_rough = 0.62 if eng_ver.startswith(("2.6.5", "2.8")) else (0.50 if eng_ver.startswith("2.6.4") else 0.30)
    counter_no_rmap = eng_ver.startswith(("2.6.5", "2.8"))
    beds = [p for p in manifest.get("props", []) if str(p.get("category", "")).lower() == "bed"]
    for raw_prop in manifest.get("props", []):
        prop_cfg = dict(raw_prop)
        prop_id = prop_cfg["id"]
        if (not manifest.get("gameplay") and not manifest.get("studio") and mode_l != "greybox"
                and float(prop_cfg.get("elevation_m", 0.0)) >= 0.30
                and str(prop_cfg.get("category", "")).lower() in {"tv", "monitor", "lamp", "laptop"}):
            px, _, pz = [float(v) for v in prop_cfg["center_xyz"]]
            elev = float(prop_cfg.get("elevation_m", 0.0))
            for bed in beds:
                bx, _, bz = [float(v) for v in bed["center_xyz"]]
                bw, bh, bd = [float(v) for v in bed["size_whd"]]
                if abs(px - bx) <= 0.5 * bw + 0.08 and abs(pz - bz) <= 0.5 * bd + 0.08 and abs(elev - bh) <= 0.18:
                    prop_cfg["elevation_m"] = round(float(bed.get("elevation_m", 0.0)) + 0.675 * bh, 3)
                    break
        prop_parts, prop_tf = build_prop_node(
            prop_cfg,
            floor_y=floor_y,
            mode=mode_l,
            style_preset=style_preset,
            base_dir=b_dir,
            assets_dir=a_dir,
            catalog=catalog,
            realistic_tex_bundle=real_tex.get("props", {}).get(prop_id),
            hero_crop=real_tex.get("triposr_crops", {}).get(prop_id),
            use_parametric=use_parametric_v263,
            counter_roughness=counter_rough,
            counter_disable_roughness_map=counter_no_rmap,
        )
        if prop_cfg.get("stylized_asset_id"):
            raw_prop["stylized_asset_id"] = prop_cfg["stylized_asset_id"]
        if mode_l == "realistic":
            if prop_cfg.get("geometry_source") in {"greybox", "reconstructed_mesh"}:
                prop_cfg.pop("asset_id", None)
            for key in ("geometry_source", "requires_review", "geometry_fallback_reason", "hero_provenance", "asset_id"):
                if key in prop_cfg:
                    raw_prop[key] = prop_cfg[key]
                else:
                    raw_prop.pop(key, None)
        _add_node_parts(scene, prop_id, prop_parts, prop_tf)

    return scene


def export_manifest_to_glb(
    manifest_path: str | Path,
    output_glb: str | Path,
    *,
    mode: str = "greybox",
    style_preset: str = "low_poly",
    base_dir: str | Path | None = None,
    assets_dir: str | Path | None = None,
    uv_scale: float = 1.0,
) -> Path:
    """Read a JSON manifest file and export a separated .glb scene in the requested visual mode."""
    mpath = Path(manifest_path)
    with mpath.open("r", encoding="utf-8") as f:
        manifest = json.load(f)

    resolved_base = Path(base_dir) if base_dir is not None else mpath.parent
    scene = build_scene_from_manifest(
        manifest,
        mode=mode,
        style_preset=style_preset,
        base_dir=resolved_base,
        assets_dir=assets_dir,
        uv_scale=uv_scale,
    )
    out = Path(output_glb)
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic_bytes(out, scene.export(file_type="glb", include_normals=True,
                                   tree_postprocessor=share_textures))
    return out


def render_floorplan_diagram(
    manifest: dict[str, Any],
    output_png: str | Path,
    *,
    px_size: int = 1024,
) -> Path:
    """Render a clean 2D metric CAD architectural floorplan diagram from a scene_manifest."""
    validate_manifest(manifest, base_dir=Path(output_png).parent)
    poly_xz = [(float(x), float(z)) for x, z in manifest["floor"]["polygon_xz"]]
    xs = [p[0] for p in poly_xz]
    zs = [p[1] for p in poly_xz]
    for w in manifest.get("walls", []):
        xs.extend([float(w["start_xz"][0]), float(w["end_xz"][0])])
        zs.extend([float(w["start_xz"][1]), float(w["end_xz"][1])])

    min_x, max_x = min(xs), max(xs)
    min_z, max_z = min(zs), max(zs)
    span_x = max(0.8, max_x - min_x)
    span_z = max(0.8, max_z - min_z)
    pad_px = 96
    header_px = 68
    usable_w = px_size - 2 * pad_px
    usable_h = px_size - pad_px - header_px
    ppm = min(usable_w / span_x, usable_h / span_z)

    ox = 0.5 * (px_size - span_x * ppm)
    oz = header_px + 0.5 * (usable_h - span_z * ppm)

    def _to_px(x: float, z: float) -> tuple[float, float]:
        return ox + (x - min_x) * ppm, oz + (z - min_z) * ppm

    img = Image.new("RGB", (px_size, px_size), (15, 23, 42))
    draw = ImageDraw.Draw(img, "RGBA")
    try:
        font_lg = ImageFont.truetype("arial.ttf", 22)
        font_sm = ImageFont.truetype("arial.ttf", 14)
    except Exception:
        font_lg = ImageFont.load_default()
        font_sm = ImageFont.load_default()

    # Blueprint grid (0.5m steps)
    gx = math.floor(min_x * 2.0) / 2.0
    while gx <= max_x + 0.5:
        px, _ = _to_px(gx, min_z)
        draw.line([(px, header_px - 10), (px, px_size - 24)], fill=(30, 41, 59, 255), width=1)
        gx += 0.5
    gz = math.floor(min_z * 2.0) / 2.0
    while gz <= max_z + 0.5:
        _, py = _to_px(min_x, gz)
        draw.line([(24, py), (px_size - 24, py)], fill=(30, 41, 59, 255), width=1)
        gz += 0.5

    # Floor fill
    floor_poly = [_to_px(x, z) for x, z in poly_xz]
    draw.polygon(floor_poly, fill=(241, 245, 249, 255))

    area_m2 = abs(float(sg.Polygon(poly_xz).area))
    title = f"Walk2World Architectural Diagram | {manifest.get('room_id', 'Room')} | {span_x:.2f}m x {span_z:.2f}m | {area_m2:.1f} m^2"
    draw.text((28, 22), title, fill=(226, 232, 240, 255), font=font_lg)

    # Props (floor-level solid fill, elevated cupboards dashed outline)
    props_sorted = sorted(manifest.get("props", []), key=lambda p: float(p.get("elevation_m", 0.0)))
    for p in props_sorted:
        cx, _, cz = [float(v) for v in p["center_xyz"]]
        pw, _, pd = [float(v) for v in p["size_whd"]]
        yaw = math.radians(float(p.get("yaw_deg", 0.0)))
        elev = float(p.get("elevation_m", 0.0))
        ux, uz = math.cos(yaw), -math.sin(yaw)
        fx, fz = math.sin(yaw), math.cos(yaw)
        hw, hd = 0.5 * pw, 0.5 * pd
        corners_xz = [
            (cx - hw * ux - hd * fx, cz - hw * uz - hd * fz),
            (cx + hw * ux - hd * fx, cz + hw * uz - hd * fz),
            (cx + hw * ux + hd * fx, cz + hw * uz + hd * fz),
            (cx - hw * ux + hd * fx, cz - hw * uz + hd * fz),
        ]
        pts_px = [_to_px(x, z) for x, z in corners_xz]
        rgba = p.get("color_rgba") or [148, 163, 184, 255]
        if elev >= 1.0:
            draw.polygon(pts_px, fill=(rgba[0], rgba[1], rgba[2], 70), outline=(99, 102, 241, 220))
        else:
            draw.polygon(pts_px, fill=(rgba[0], rgba[1], rgba[2], 185), outline=(15, 23, 42, 255))
        # Front direction tick
        f0 = _to_px(cx, cz)
        f1 = _to_px(cx + 0.42 * pd * fx, cz + 0.42 * pd * fz)
        draw.line([f0, f1], fill=(15, 23, 42, 200), width=2)
        lx, ly = f0
        tag = f"{p['id']} ({pw:.1f}×{pd:.1f})" if max(pw, pd) * ppm > 85 else p["id"].split("_")[0]
        draw.text((lx - 26, ly - 8), tag, fill=(15, 23, 42, 255) if elev < 1.0 else (79, 70, 229, 255), font=font_sm)

    # Walls, lengths, doors with 90deg swing arcs, and glazed windows
    for w in manifest.get("walls", []):
        x0, z0 = [float(v) for v in w["start_xz"]]
        x1, z1 = [float(v) for v in w["end_xz"]]
        dx, dz = x1 - x0, z1 - z0
        wlen = math.hypot(dx, dz)
        if wlen < 1e-4:
            continue
        ux, uz = dx / wlen, dz / wlen
        nx, nz = -uz, ux
        in_x, in_z = uz, -ux
        ht = 0.5 * float(w.get("thickness_m", 0.14))

        openings = sorted(w.get("openings", []), key=lambda o: float(o["offset_m"]))
        cursor = 0.0
        for op in openings:
            s0 = max(cursor, float(op["offset_m"]))
            s1 = min(wlen, s0 + float(op["width_m"]))
            if s0 > cursor + 1e-3:
                seg = [
                    _to_px(x0 + cursor * ux + ht * nx, z0 + cursor * uz + ht * nz),
                    _to_px(x0 + s0 * ux + ht * nx, z0 + s0 * uz + ht * nz),
                    _to_px(x0 + s0 * ux - ht * nx, z0 + s0 * uz - ht * nz),
                    _to_px(x0 + cursor * ux - ht * nx, z0 + cursor * uz - ht * nz),
                ]
                draw.polygon(seg, fill=(51, 65, 85, 255))
            p_a = _to_px(x0 + s0 * ux, z0 + s0 * uz)
            p_b = _to_px(x0 + s1 * ux, z0 + s1 * uz)
            if op.get("type") == "door":
                ow = s1 - s0
                p_leaf = _to_px(x0 + s0 * ux + ow * in_x, z0 + s0 * uz + ow * in_z)
                draw.line([p_a, p_leaf], fill=(217, 119, 6, 255), width=4)
                arc_pts = [
                    _to_px(
                        x0 + s0 * ux + ow * (math.cos(t) * ux + math.sin(t) * in_x),
                        z0 + s0 * uz + ow * (math.cos(t) * uz + math.sin(t) * in_z),
                    )
                    for t in np.linspace(0.0, 0.5 * math.pi, 18)
                ]
                draw.line(arc_pts, fill=(217, 119, 6, 200), width=2)
                draw.text((0.5 * (p_a[0] + p_b[0]) - 18, 0.5 * (p_a[1] + p_b[1]) - 10), op["id"], fill=(180, 83, 9, 255), font=font_sm)
            else:
                draw.line([p_a, p_b], fill=(56, 189, 248, 255), width=6)
                draw.text((0.5 * (p_a[0] + p_b[0]) - 22, 0.5 * (p_a[1] + p_b[1]) - 16), op["id"], fill=(2, 132, 199, 255), font=font_sm)
            cursor = s1

        if cursor < wlen - 1e-3:
            seg = [
                _to_px(x0 + cursor * ux + ht * nx, z0 + cursor * uz + ht * nz),
                _to_px(x1 + ht * nx, z1 + ht * nz),
                _to_px(x1 - ht * nx, z1 - ht * nz),
                _to_px(x0 + cursor * ux - ht * nx, z0 + cursor * uz - ht * nz),
            ]
            draw.polygon(seg, fill=(51, 65, 85, 255))

        # Wall metric dimension outside perimeter
        mx, mz = 0.5 * (x0 + x1) - 0.30 * in_x, 0.5 * (z0 + z1) - 0.30 * in_z
        mpx, mpy = _to_px(mx, mz)
        draw.text((mpx - 20, mpy - 8), f"{wlen:.2f}m", fill=(148, 163, 184, 255), font=font_sm)

    out_path = Path(output_png)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return out_path


def export_all_visual_modes(
    manifest_path: str | Path,
    out_dir: str | Path | None = None,
    *,
    style_preset: str = "low_poly",
    assets_dir: str | Path | None = None,
    uv_scale: float = 1.0,
) -> dict[str, Path]:
    """Export greybox, realistic, and stylized GLBs plus 2D CAD floorplan diagram."""
    mpath = Path(manifest_path)
    target_dir = Path(out_dir) if out_dir is not None else mpath.parent
    target_dir.mkdir(parents=True, exist_ok=True)

    with mpath.open("r", encoding="utf-8") as f:
        manifest = json.load(f)

    outputs: dict[str, Path] = {}
    targets = [
        ("greybox", "low_poly", target_dir / "room_scene.glb"),
        ("realistic", "low_poly", target_dir / "room_realistic.glb"),
        ("stylized", style_preset, target_dir / "room_stylized.glb"),
    ]
    for mode_name, preset, glb_file in targets:
        scene = build_scene_from_manifest(
            manifest,
            mode=mode_name,
            style_preset=preset,
            base_dir=mpath.parent,
            assets_dir=assets_dir,
            uv_scale=uv_scale,
        )
        atomic_bytes(glb_file, scene.export(file_type="glb", include_normals=True,
                                           tree_postprocessor=share_textures))
        outputs[mode_name] = glb_file

    diagram_path = render_floorplan_diagram(manifest, target_dir / "floorplan_diagram.png")
    manifest["modes"] = {k: p.name for k, p in outputs.items()}
    manifest["floorplan_diagram"] = diagram_path.name
    manifest["stylized_preset"] = style_preset
    atomic_json(mpath, manifest)
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description="Build separated Walk2World .glb from scene_manifest.json")
    parser.add_argument("manifest", help="Path to scene_manifest.json")
    parser.add_argument("--out", default="outputs/room_scene.glb", help="Output .glb path")
    parser.add_argument("--mode", default="greybox", choices=["greybox", "realistic", "stylized"], help="Visual mode")
    parser.add_argument("--style", default="low_poly", choices=["low_poly", "ps1_retro", "horror"], help="Stylized theme preset")
    parser.add_argument("--base-dir", default=None, help="Base folder for relative realistic textures/meshes")
    parser.add_argument("--assets-dir", default=str(DEFAULT_ASSETS_DIR), help="CC0 assets_cc0 directory")
    parser.add_argument("--uv-scale", type=float, default=1.0, help="Metric UV scale (UV units per meter)")
    parser.add_argument("--export-all-modes", action="store_true", help="Export greybox, realistic, and stylized GLBs alongside manifest")
    args = parser.parse_args()

    if args.export_all_modes:
        outs = export_all_visual_modes(
            args.manifest,
            style_preset=args.style,
            assets_dir=args.assets_dir,
            uv_scale=args.uv_scale,
        )
        for mode_name, path in outs.items():
            print(f"Exported {mode_name} GLB scene to: {path}")
    else:
        out = export_manifest_to_glb(
            args.manifest,
            args.out,
            mode=args.mode,
            style_preset=args.style,
            base_dir=args.base_dir,
            assets_dir=args.assets_dir,
            uv_scale=args.uv_scale,
        )
        print(f"Exported {args.mode} GLB scene to: {out}")


if __name__ == "__main__":
    main()

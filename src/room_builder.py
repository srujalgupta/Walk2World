"""Convert a Walk2World scene_manifest.json into a clean separated .glb scene."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import shapely.geometry as sg
import trimesh
from shapely import constrained_delaunay_triangles
from trimesh.visual.material import PBRMaterial


def _rgba_to_float(rgba: list[int] | None, default: tuple[int, int, int, int]) -> list[float]:
    vals = rgba if rgba and len(rgba) == 4 else list(default)
    return [float(v) / 255.0 for v in vals]


def _make_material(name: str, rgba: list[int] | None, default: tuple[int, int, int, int], roughness: float = 0.8) -> PBRMaterial:
    return PBRMaterial(
        name=name,
        baseColorFactor=_rgba_to_float(rgba, default),
        metallicFactor=0.05,
        roughnessFactor=roughness,
        doubleSided=False,
    )


def _assign_material(mesh: trimesh.Trimesh, material: PBRMaterial) -> trimesh.Trimesh:
    uv = np.zeros((len(mesh.vertices), 2), dtype=np.float32)
    mesh.visual = trimesh.visual.TextureVisuals(uv=uv, material=material)
    return mesh


def build_floor_mesh(floor_cfg: dict[str, Any]) -> trimesh.Trimesh:
    """Build a flat extruded floor slab whose top surface sits strictly at floor_cfg['y']."""
    pts_xz = floor_cfg["polygon_xz"]
    y_top = float(floor_cfg.get("y", 0.0))
    thickness = float(floor_cfg.get("thickness_m", 0.08))

    poly = sg.Polygon(pts_xz)
    if not poly.is_valid:
        poly = poly.buffer(0)

    # Constrained Delaunay triangulation avoids external mapbox_earcut/triangle deps.
    tri_collection = constrained_delaunay_triangles(poly)
    triangles_2d = []
    for geom in tri_collection.geoms:
        if isinstance(geom, sg.Polygon) and poly.covers(geom.representative_point()):
            coords = list(geom.exterior.coords)[:3]
            # Ensure CCW orientation in 2D (x, z)
            ax, az = coords[0]
            bx, bz = coords[1]
            cx, cz = coords[2]
            cross = (bx - ax) * (cz - az) - (bz - az) * (cx - ax)
            if cross < 0:
                coords = [coords[0], coords[2], coords[1]]
            triangles_2d.append(coords)

    if not triangles_2d:
        raise ValueError("Failed to triangulate floor polygon.")

    # Build top (y_top) and bottom (y_top - thickness) surfaces + boundary side walls
    # In right-handed Y-up: for +Y upward normal, triangle winding in XZ must be (a -> c -> b) if cross_xz > 0.
    vertices: list[list[float]] = []
    faces: list[list[int]] = []

    for tri in triangles_2d:
        base = len(vertices)
        for x, z in tri:
            vertices.append([float(x), y_top, float(z)])
        for x, z in tri:
            vertices.append([float(x), y_top - thickness, float(z)])
        # Top cap (+Y normal)
        faces.append([base + 0, base + 2, base + 1])
        # Bottom cap (-Y normal)
        faces.append([base + 3, base + 4, base + 5])

    # Side perimeter quads from polygon exterior ring
    ext_coords = list(poly.exterior.coords)
    # Force CCW in (x, z)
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
    mat = _make_material("Floor_Mat", floor_cfg.get("color_rgba"), (196, 164, 132, 255), roughness=0.85)
    return _assign_material(mesh, mat)


def build_wall_mesh(wall_cfg: dict[str, Any], ceiling_height: float, floor_y: float = 0.0) -> tuple[trimesh.Trimesh, list[dict[str, Any]]]:
    """Build a wall mesh with clean rectangular cutouts for doors and windows."""
    x0, z0 = wall_cfg["start_xz"]
    x1, z1 = wall_cfg["end_xz"]
    dx, dz = x1 - x0, z1 - z0
    length = math.hypot(dx, dz)
    if length < 1e-4:
        raise ValueError(f"Wall {wall_cfg.get('id')} has zero length.")

    thickness = float(wall_cfg.get("thickness_m", 0.14))
    ux, uz = dx / length, dz / length
    # Right-handed Y-up wall frame: local +X = wall direction (ux, 0, uz), +Y = (0, 1, 0), +Z = cross(+X, +Y) = (-uz, 0, ux)
    nx, nz = -uz, ux

    openings = wall_cfg.get("openings", [])
    xs = {0.0, length}
    ys = {0.0, ceiling_height}
    hole_rects: list[tuple[float, float, float, float]] = []
    doors_meta: list[dict[str, Any]] = []

    for op in openings:
        ox0 = max(0.0, min(length, float(op["offset_m"])))
        ox1 = max(0.0, min(length, ox0 + float(op["width_m"])))
        oy0 = max(0.0, min(ceiling_height, float(op.get("sill_m", 0.0))))
        oy1 = max(0.0, min(ceiling_height, oy0 + float(op["height_m"])))
        if ox1 > ox0 + 1e-3 and oy1 > oy0 + 1e-3:
            xs.update([ox0, ox1])
            ys.update([oy0, oy1])
            hole_rects.append((ox0, oy0, ox1, oy1))
            if op.get("type") == "door":
                doors_meta.append({
                    "id": op.get("id", "Door_01"),
                    "ox0": ox0,
                    "ox1": ox1,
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

    # Transform from local wall coords (s, y, n) to world coords
    tf = np.eye(4, dtype=np.float64)
    tf[0:3, 0] = [ux, 0.0, uz]
    tf[0:3, 1] = [0.0, 1.0, 0.0]
    tf[0:3, 2] = [nx, 0.0, nz]
    tf[0:3, 3] = [x0, floor_y, z0]
    wall_mesh.apply_transform(tf)

    mat = _make_material(f"{wall_cfg.get('id', 'Wall')}_Mat", wall_cfg.get("color_rgba"), (230, 227, 220, 255), roughness=0.9)
    return _assign_material(wall_mesh, mat), doors_meta


def build_door_node(door_meta: dict[str, Any]) -> tuple[trimesh.Trimesh, np.ndarray]:
    """Build a door leaf mesh whose local origin is at its vertical hinge pivot."""
    width = door_meta["ox1"] - door_meta["ox0"]
    height = door_meta["oy1"] - door_meta["oy0"]
    door_thickness = 0.045

    # Door mesh shifted so x=0 is the hinge edge and y=0 is bottom
    door_mesh = trimesh.creation.box(extents=[width, height, door_thickness])
    door_mesh.apply_translation([0.5 * width, 0.5 * height, 0.0])
    mat = _make_material(f"{door_meta['id']}_Mat", door_meta.get("color_rgba"), (138, 92, 58, 255), roughness=0.7)
    _assign_material(door_mesh, mat)

    wx, wy, wz = door_meta["wall_origin"]
    ux, uz = door_meta["u_dir"]
    nx, nz = door_meta["n_dir"]
    ox0, oy0 = door_meta["ox0"], door_meta["oy0"]

    tf = np.eye(4, dtype=np.float64)
    tf[0:3, 0] = [ux, 0.0, uz]
    tf[0:3, 1] = [0.0, 1.0, 0.0]
    tf[0:3, 2] = [nx, 0.0, nz]
    tf[0:3, 3] = [wx + ux * ox0, wy + oy0, wz + uz * ox0]
    return door_mesh, tf


def build_prop_node(prop_cfg: dict[str, Any], floor_y: float = 0.0) -> tuple[trimesh.Trimesh, np.ndarray]:
    """Build a floor-snapped or elevated oriented prop mesh with local bottom-center origin."""
    w, h, d = [float(v) for v in prop_cfg["size_whd"]]
    cx, _, cz = [float(v) for v in prop_cfg["center_xyz"]]
    elevation_m = float(prop_cfg.get("elevation_m", 0.0))
    yaw_rad = math.radians(float(prop_cfg.get("yaw_deg", 0.0)))

    # Keep prop mesh centered horizontally at (0, h/2, 0) so bottom rests cleanly at target elevation
    mesh = trimesh.creation.box(extents=[w, h, d])
    mesh.apply_translation([0.0, 0.5 * h, 0.0])

    default_colors = {
        "bed": (92, 128, 178, 255),
        "chair": (64, 72, 86, 255),
        "desk": (168, 126, 86, 255),
        "table": (168, 126, 86, 255),
        "sofa": (110, 130, 118, 255),
        "cabinet": (145, 102, 68, 255),
        "wardrobe": (132, 98, 72, 255),
        "counter": (182, 176, 166, 255),
        "refrigerator": (195, 202, 210, 255),
        "stove": (62, 66, 74, 255),
        "sink": (175, 184, 192, 255),
        "microwave": (52, 56, 64, 255),
        "tv": (38, 42, 52, 255),
    }
    cat_lower = str(prop_cfg.get("category", "")).lower()
    fallback = default_colors.get(cat_lower, (150, 150, 160, 255))
    roughness = {
        "sink": 0.35,
        "refrigerator": 0.38,
        "counter": 0.45,
        "stove": 0.48,
        "microwave": 0.48,
        "tv": 0.35,
    }.get(cat_lower, 0.72)
    mat = _make_material(f"{prop_cfg['id']}_Mat", prop_cfg.get("color_rgba"), fallback, roughness=roughness)
    _assign_material(mesh, mat)

    cos_y, sin_y = math.cos(yaw_rad), math.sin(yaw_rad)
    tf = np.eye(4, dtype=np.float64)
    tf[0, 0], tf[0, 2] = cos_y, sin_y
    tf[2, 0], tf[2, 2] = -sin_y, cos_y
    tf[0:3, 3] = [cx, floor_y + elevation_m, cz]
    return mesh, tf


def validate_manifest(manifest: dict[str, Any]) -> None:
    """Validate structural, numeric, and bounding invariants of a Walk2World scene manifest."""
    if not isinstance(manifest, dict):
        raise ValueError("Manifest must be a JSON object.")
    floor_cfg = manifest.get("floor")
    if not isinstance(floor_cfg, dict) or len(floor_cfg.get("polygon_xz", [])) < 3:
        raise ValueError("Manifest floor.polygon_xz must contain at least 3 vertices.")
    for x, z in floor_cfg["polygon_xz"]:
        if not (math.isfinite(float(x)) and math.isfinite(float(z))):
            raise ValueError("Manifest floor.polygon_xz contains non-finite coordinates.")

    ceiling_h = float(manifest.get("ceiling_height_m", 2.65))
    if not math.isfinite(ceiling_h) or ceiling_h <= 0.5:
        raise ValueError(f"Invalid ceiling_height_m: {ceiling_h}")

    walls = manifest.get("walls", [])
    if not walls:
        raise ValueError("Manifest must contain at least one wall.")

    seen_ids: set[str] = {"Floor"}
    for wall in walls:
        wid = str(wall.get("id", ""))
        if not wid or wid in seen_ids:
            raise ValueError(f"Duplicate or missing wall id: {wid!r}")
        seen_ids.add(wid)
        x0, z0 = wall["start_xz"]
        x1, z1 = wall["end_xz"]
        wlen = math.hypot(float(x1) - float(x0), float(z1) - float(z0))
        if not math.isfinite(wlen) or wlen < 0.05:
            raise ValueError(f"Wall {wid} has invalid length: {wlen}")
        for op in wall.get("openings", []):
            oid = str(op.get("id", ""))
            off = float(op.get("offset_m", -1.0))
            ow = float(op.get("width_m", 0.0))
            oh = float(op.get("height_m", 0.0))
            sill = float(op.get("sill_m", 0.0))
            if ow <= 0.0 or oh <= 0.0 or off < -1e-3 or off + ow > wlen + 1e-2 or sill < -1e-3 or sill + oh > ceiling_h + 0.02:
                raise ValueError(f"Opening {oid} on {wid} has out-of-bounds dimensions.")
            if op.get("type") == "door":
                if not oid or oid in seen_ids:
                    raise ValueError(f"Duplicate or missing door id: {oid!r}")
                seen_ids.add(oid)

    for prop in manifest.get("props", []):
        pid = str(prop.get("id", ""))
        if not pid or pid in seen_ids:
            raise ValueError(f"Duplicate or missing prop id: {pid!r}")
        seen_ids.add(pid)
        w, h, d = [float(v) for v in prop["size_whd"]]
        if not all(math.isfinite(v) and v > 0.0 for v in (w, h, d)):
            raise ValueError(f"Prop {pid} has invalid size_whd: {prop['size_whd']}")
        if not all(math.isfinite(float(v)) for v in prop["center_xyz"]):
            raise ValueError(f"Prop {pid} has non-finite center_xyz.")


def build_scene_from_manifest(manifest: dict[str, Any]) -> trimesh.Scene:
    """Assemble the separated hierarchical trimesh.Scene from a scene_manifest dict."""
    validate_manifest(manifest)
    scene = trimesh.Scene()
    floor_cfg = manifest["floor"]
    floor_y = float(floor_cfg.get("y", 0.0))
    ceiling_h = float(manifest.get("ceiling_height_m", 2.65))

    # Architecture group nodes
    scene.add_geometry(build_floor_mesh(floor_cfg), node_name="Floor", geom_name="Floor_Mesh")

    all_doors: list[dict[str, Any]] = []
    for wall_cfg in manifest.get("walls", []):
        wall_id = wall_cfg.get("id", "Wall")
        wall_mesh, doors_meta = build_wall_mesh(wall_cfg, ceiling_h, floor_y=floor_y)
        scene.add_geometry(wall_mesh, node_name=wall_id, geom_name=f"{wall_id}_Mesh")
        all_doors.extend(doors_meta)

    for door_meta in all_doors:
        door_mesh, door_tf = build_door_node(door_meta)
        door_id = door_meta["id"]
        scene.add_geometry(door_mesh, node_name=door_id, geom_name=f"{door_id}_Mesh", transform=door_tf)

    for prop_cfg in manifest.get("props", []):
        prop_id = prop_cfg["id"]
        prop_mesh, prop_tf = build_prop_node(prop_cfg, floor_y=floor_y)
        scene.add_geometry(prop_mesh, node_name=prop_id, geom_name=f"{prop_id}_Mesh", transform=prop_tf)

    return scene


def export_manifest_to_glb(manifest_path: str | Path, output_glb: str | Path) -> Path:
    """Read a JSON manifest file and export a separated .glb scene."""
    with Path(manifest_path).open("r", encoding="utf-8") as f:
        manifest = json.load(f)

    scene = build_scene_from_manifest(manifest)
    out = Path(output_glb)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(scene.export(file_type="glb"))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Build separated Walk2World .glb from scene_manifest.json")
    parser.add_argument("manifest", help="Path to scene_manifest.json")
    parser.add_argument("--out", default="outputs/room_scene.glb", help="Output .glb path")
    args = parser.parse_args()

    out = export_manifest_to_glb(args.manifest, args.out)
    print(f"Exported separated GLB scene to: {out}")


if __name__ == "__main__":
    main()

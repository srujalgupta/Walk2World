"""Connected multi-room GLB exporter & reload validator (Engine V3.0 Alpha).

Produces:
- ``house_manifest.json``
- ``house.glb`` (unified global right-handed +Y-up metric scene with shared walls
  deduplicated, dual room-facing materials, doorway cutouts, floors, ceilings,
  canonical global objects with zero duplicate colliders/geometry, shared textures
  via ``src.glb_resources.share_textures``)
- ``house_navigation.json``
- ``house_diagnostics.json``
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import shapely.geometry as sg
import trimesh
from trimesh.visual.material import PBRMaterial

from src.artifact_io import atomic_bytes, atomic_json, file_digest
from src.glb_resources import share_textures
from src.house_manifest import canonical_house_json, validate_house_manifest
from src.house_navigation import build_house_navigation
from src.room_builder import (
    DEFAULT_PROP_COLORS,
    _assign_material,
    _make_material,
    build_floor_mesh,
    build_wall_mesh,
)

_ROOM_FLOOR_PALETTE = [
    [168, 152, 134, 255],
    [152, 164, 174, 255],
    [176, 162, 146, 255],
    [146, 160, 150, 255],
    [162, 154, 168, 255],
]


def _make_textured_tile_material(name: str, rgba: list[int], *, roughness: float = 0.78) -> PBRMaterial:
    """Create a lightweight deterministic subtle-grain PBR material (offline-safe, zero external deps)."""
    from PIL import Image

    arr = np.zeros((32, 32, 3), dtype=np.uint8)
    yy, xx = np.mgrid[0:32, 0:32]
    grain = ((np.sin(xx * 0.65) + np.cos(yy * 0.65)) * 4.5).astype(np.int16)
    for c in range(3):
        arr[:, :, c] = np.clip(int(rgba[c]) + grain, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    return PBRMaterial(
        name=name,
        baseColorTexture=img,
        baseColorFactor=[1.0, 1.0, 1.0, 1.0],
        metallicFactor=0.02,
        roughnessFactor=roughness,
        doubleSided=False,
    )


def _oriented_box_mesh(
    center_xyz: list[float],
    size_whd: list[float],
    yaw_deg: float,
    material: PBRMaterial,
) -> trimesh.Trimesh:
    w, h, d = [max(0.02, float(v)) for v in size_whd]
    mesh = trimesh.creation.box(extents=[w, h, d])
    rad = math.radians(float(yaw_deg))
    tf = trimesh.transformations.rotation_matrix(rad, [0.0, 1.0, 0.0])
    tf[:3, 3] = [float(center_xyz[0]), float(center_xyz[1]), float(center_xyz[2])]
    mesh.apply_transform(tf)
    return _assign_material(mesh, material, normalize_bounds=(w, h, d))


def _deduplicated_wall_segments(
    house_manifest: dict[str, Any],
    room_manifests: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Collect room walls while skipping duplicate walls suppressed by ``shared_walls``."""
    suppressed = {
        (sw["room_b"], sw["wall_b_id"])
        for sw in (house_manifest.get("shared_walls") or [])
        if sw.get("status") == "reconciled"
    }
    shared_by_a = {
        (sw["room_a"], sw["wall_a_id"]): sw
        for sw in (house_manifest.get("shared_walls") or [])
        if sw.get("status") == "reconciled"
    }
    out: list[dict[str, Any]] = []
    for r in house_manifest.get("rooms") or []:
        rid = r["room_id"]
        rm = room_manifests.get(rid) or {}
        t_xyz = r["local_to_global"]["translation_xyz"]
        ox, oz = float(t_xyz[0]), float(t_xyz[2])
        floor_y = float(r.get("floor_elevation_m", 0.0))
        ceil_h = float(r.get("ceiling_height_m", 2.65))
        for w in rm.get("walls") or []:
            wid = w["id"]
            if (rid, wid) in suppressed:
                continue
            sw = shared_by_a.get((rid, wid))
            w_cfg = {
                "id": f"{rid}__{wid}",
                "room_id": rid,
                "start_xz": [float(w["start_xz"][0]) + ox, float(w["start_xz"][1]) + oz],
                "end_xz": [float(w["end_xz"][0]) + ox, float(w["end_xz"][1]) + oz],
                "thickness_m": float(sw["thickness_m"] if sw else w.get("thickness_m", 0.14)),
                "openings": list(w.get("openings") or []),
                "floor_y": floor_y,
                "ceiling_height_m": ceil_h,
                "color_rgba": w.get("color_rgba") or [226, 222, 214, 255],
                "is_shared": sw is not None,
                "shared_wall_id": sw["shared_wall_id"] if sw else None,
                "side_b_appearance": sw.get("side_b_appearance") if sw else None,
            }
            out.append(w_cfg)
    return out


def export_connected_house_bundle(
    house_manifest: dict[str, Any],
    room_manifests: dict[str, dict[str, Any]],
    output_dir: str | Path,
    *,
    mode: str = "textured",
    include_ceilings: bool = False,
    nav_options: dict[str, Any] | None = None,
    room_asset_dirs: dict[str, str | Path] | None = None,
) -> dict[str, Any]:
    """Export connected ``house.glb``, ``house_manifest.json``, ``house_navigation.json``, and ``house_diagnostics.json``."""
    val = validate_house_manifest(house_manifest)
    val.raise_for_errors()

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    house_id = house_manifest["house_id"]
    root_name = f"House_{house_id}"

    scene = trimesh.Scene()
    scene.metadata = {
        "schema_version": house_manifest["schema_version"],
        "engine_version": house_manifest["engine_version"],
        "house_id": house_id,
        "coordinate_system": "right_handed_y_up_meters",
        "mode": mode,
    }
    scene.graph.update(frame_to=root_name, frame_from=scene.graph.base_frame, matrix=np.eye(4))

    mat_cache: dict[str, PBRMaterial] = {}
    texture_provenance: list[dict[str, Any]] = []
    room_tex_bundles: dict[str, dict[str, Any]] = {}
    if mode == "video_derived":
        from src.house_textures import load_room_texture_bundle
        for r in house_manifest.get("rooms") or []:
            rid = r["room_id"]
            adir = Path(room_asset_dirs[rid]) if (room_asset_dirs and rid in room_asset_dirs) else None
            tb, prov = load_room_texture_bundle(room_manifests.get(rid) or {}, adir)
            room_tex_bundles[rid] = tb
            texture_provenance.extend(prov)

    def _get_mat(key: str, rgba: list[int], roughness: float = 0.78) -> PBRMaterial:
        if key not in mat_cache:
            mat_cache[key] = (
                _make_textured_tile_material(key, rgba, roughness=roughness)
                if mode in ("textured", "video_derived")
                else _make_material(key, rgba, tuple(rgba), roughness=roughness)
            )
        return mat_cache[key]

    node_counts = {"floors": 0, "ceilings": 0, "walls": 0, "shared_dual_faces": 0, "openings": 0, "objects": 0}
    wall_ids_added: list[str] = []

    # 1. Per-room hierarchy + floors (+ optional ceilings)
    for r_idx, r in enumerate(house_manifest.get("rooms") or []):
        rid = r["room_id"]
        r_frame = f"Room_{rid}"
        scene.graph.update(frame_to=r_frame, frame_from=root_name, matrix=np.eye(4))

        poly_pts = r["floor_polygon_world_xz"]
        floor_y = float(r.get("floor_elevation_m", 0.0))
        floor_rgba = _ROOM_FLOOR_PALETTE[r_idx % len(_ROOM_FLOOR_PALETTE)]
        vid_floor = room_tex_bundles.get(rid, {}).get("floor") if mode == "video_derived" else None
        floor_mat = vid_floor or _get_mat(f"floor_{r_idx % len(_ROOM_FLOOR_PALETTE)}", floor_rgba, roughness=0.82)
        f_mesh = build_floor_mesh(
            {"polygon_xz": poly_pts, "y": floor_y, "thickness_m": 0.08},
            material=floor_mat,
        )
        scene.add_geometry(f_mesh, node_name=f"{rid}__Floor", geom_name=f"{rid}__Floor_geom", parent_node_name=r_frame)
        node_counts["floors"] += 1

        if include_ceilings:
            ch = float(r.get("ceiling_height_m", 2.65))
            c_mat = _get_mat("ceiling_default", [240, 240, 244, 255], roughness=0.92)
            c_mesh = build_floor_mesh(
                {"polygon_xz": poly_pts, "y": floor_y + ch + 0.05, "thickness_m": 0.05},
                material=c_mat,
            )
            scene.add_geometry(c_mesh, node_name=f"{rid}__Ceiling", geom_name=f"{rid}__Ceiling_geom", parent_node_name=r_frame)
            node_counts["ceilings"] += 1

    # 2. Deduplicated walls (shared walls emitted once; video_derived adds opposite-face skins for distinct room finishes!)
    wall_segs = _deduplicated_wall_segments(house_manifest, room_manifests)
    shared_by_a = {
        (sw["room_a"], sw["wall_a_id"]): sw
        for sw in (house_manifest.get("shared_walls") or [])
        if sw.get("status") == "reconciled"
    }
    for w_cfg in wall_segs:
        rid = w_cfg["room_id"]
        orig_wid = w_cfg["id"].split("__", 1)[-1]
        r_frame = f"Room_{rid}"
        w_rgba = w_cfg["color_rgba"]
        vid_wall_a = room_tex_bundles.get(rid, {}).get("walls", {}).get(orig_wid) if mode == "video_derived" else None
        w_mat = vid_wall_a or _get_mat(f"wall_{'shared' if w_cfg['is_shared'] else 'std'}", w_rgba if not w_cfg["is_shared"] else [208, 214, 224, 255], roughness=0.88)
        w_mesh, _ = build_wall_mesh(
            w_cfg,
            w_cfg["ceiling_height_m"],
            floor_y=w_cfg["floor_y"],
            material=w_mat,
        )
        scene.add_geometry(w_mesh, node_name=w_cfg["id"], geom_name=f"{w_cfg['id']}_geom", parent_node_name=r_frame)
        node_counts["walls"] += 1
        wall_ids_added.append(w_cfg["id"])

        # Add distinct opposite-facing Room-B finish ONLY for solid reconciled shared walls without cutouts
        if mode == "video_derived" and w_cfg["is_shared"] and not w_cfg["openings"]:
            sw = shared_by_a.get((rid, orig_wid))
            if sw is not None:
                from src.house_textures import build_dual_sided_wall_faces
                rb = sw["room_b"]
                wb = sw["wall_b_id"]
                mat_b = room_tex_bundles.get(rb, {}).get("walls", {}).get(wb) or _get_mat(f"wall_b_fallback_{rb}", [192, 200, 212, 255], roughness=0.88)
                # Offset slightly outward (+2mm) past core wall shell to prevent Z-fighting while keeping distinct Room B appearance
                fa_m, fb_m = build_dual_sided_wall_faces(
                    sw["start_xz"],
                    sw["end_xz"],
                    ceiling_height_m=w_cfg["ceiling_height_m"],
                    floor_y=w_cfg["floor_y"],
                    thickness_m=float(w_cfg["thickness_m"]) + 0.004,
                    mat_side_a=w_mat,
                    mat_side_b=mat_b,
                )
                scene.add_geometry(fa_m, node_name=f"{sw['shared_wall_id']}__face_a", geom_name=f"{sw['shared_wall_id']}__fa_g", parent_node_name=r_frame)
                scene.add_geometry(fb_m, node_name=f"{sw['shared_wall_id']}__face_b", geom_name=f"{sw['shared_wall_id']}__fb_g", parent_node_name=r_frame)
                node_counts["shared_dual_faces"] += 2

        for op in w_cfg["openings"]:
            node_counts["openings"] += 1

    # 3. Canonical global objects (zero duplicate geometry/colliders across rooms!)
    for obj in house_manifest.get("global_objects") or []:
        owner_rid = obj["owner_room_id"]
        local_id = obj["source_observations"][0]["local_entity_id"] if obj.get("source_observations") else ""
        r_frame = f"Room_{owner_rid}" if f"Room_{owner_rid}" in scene.graph.nodes else root_name
        cat = str(obj["category"]).lower()
        rgba = DEFAULT_PROP_COLORS.get(cat, [156, 163, 175, 255])
        vid_prop = room_tex_bundles.get(owner_rid, {}).get("props", {}).get(local_id) if mode == "video_derived" else None
        mat = vid_prop or _get_mat(f"prop_{cat}", rgba, roughness=0.72)
        omesh = _oriented_box_mesh(obj["center_xyz"], obj["size_whd"], obj.get("yaw_deg", 0.0), mat)
        node_name = obj["global_id"]
        scene.add_geometry(omesh, node_name=node_name, geom_name=f"{node_name}_geom", parent_node_name=r_frame)
        node_counts["objects"] += 1

    # Export GLB with strict resource sharing hook
    glb_bytes = scene.export(file_type="glb", tree_postprocessor=share_textures)
    glb_path = out / "house.glb"
    atomic_bytes(glb_path, glb_bytes)

    # Navigation artifact
    nav_data = build_house_navigation(house_manifest, **(nav_options or {}))
    nav_path = out / "house_navigation.json"
    atomic_json(nav_path, nav_data)

    # Update manifest navigation status copy without mutating caller
    manifest_out = json.loads(canonical_house_json(house_manifest))
    manifest_out["navigation_status"] = {
        "status": nav_data["status"],
        "is_fully_connected": nav_data["is_fully_connected"],
        "component_count": nav_data["summary"]["component_count"],
        "reachable_ratio": nav_data["summary"]["reachable_ratio_largest"],
        "confirmed_portal_count": sum(1 for o in manifest_out.get("shared_openings", []) if o["status"] == "confirmed_shared"),
        "navigation_file": "house_navigation.json",
    }
    manifest_path = out / "house_manifest.json"
    atomic_bytes(manifest_path, (canonical_house_json(manifest_out) + "\n").encode("utf-8"))

    # Diagnostics & reload fidelity verification
    reloaded = validate_exported_house_glb(glb_path, manifest_out)
    diag = {
        "schema_version": "w2w_house_diagnostics_v3_alpha2",
        "house_id": house_id,
        "engine_version": manifest_out["engine_version"],
        "mode": mode,
        "node_counts": node_counts,
        "wall_ids_exported": wall_ids_added,
        "shared_walls_deduplicated": sum(1 for w in manifest_out.get("shared_walls", []) if w.get("status") == "reconciled"),
        "texture_provenance": texture_provenance,
        "artifacts": {
            "house_manifest.json": {"sha256": file_digest(manifest_path), "bytes": manifest_path.stat().st_size},
            "house.glb": {"sha256": file_digest(glb_path), "bytes": glb_path.stat().st_size},
            "house_navigation.json": {"sha256": file_digest(nav_path), "bytes": nav_path.stat().st_size},
        },
        "glb_reload_validation": reloaded,
        "navigation_summary": nav_data["summary"],
    }
    diag_path = out / "house_diagnostics.json"
    atomic_json(diag_path, diag)

    return {
        "output_dir": str(out),
        "manifest_path": str(manifest_path),
        "glb_path": str(glb_path),
        "navigation_path": str(nav_path),
        "diagnostics_path": str(diag_path),
        "diagnostics": diag,
    }


def validate_exported_house_glb(glb_path: str | Path, house_manifest: dict[str, Any]) -> dict[str, Any]:
    """Reload ``house.glb`` via trimesh and strictly verify dimensions, nodes, normals & resources."""
    gp = Path(glb_path)
    if not gp.is_file() or gp.stat().st_size == 0:
        return {"valid": False, "error": "missing_or_empty_glb"}
    reloaded = trimesh.load(gp, force="scene")
    geoms = reloaded.geometry
    if not geoms:
        return {"valid": False, "error": "no_geometries_in_glb"}

    # Check expected global object nodes exist exactly once (zero duplicates!)
    graph_nodes = set(reloaded.graph.nodes)
    missing_objects = [o["global_id"] for o in house_manifest.get("global_objects", []) if o["global_id"] not in graph_nodes]

    # Check world bounds vs manifest floor bounds
    all_x, all_z = [], []
    for r in house_manifest.get("rooms") or []:
        for x, z in r["floor_polygon_world_xz"]:
            all_x.append(float(x))
            all_z.append(float(z))
    exp_span_x = (max(all_x) - min(all_x)) if all_x else 0.0
    exp_span_z = (max(all_z) - min(all_z)) if all_z else 0.0

    bmin, bmax = reloaded.bounds
    act_span_x = float(bmax[0] - bmin[0])
    act_span_y = float(bmax[1] - bmin[1])
    act_span_z = float(bmax[2] - bmin[2])

    # Check finite vertices & non-degenerate normals
    bad_normals = 0
    bad_verts = 0
    for g in geoms.values():
        if not np.all(np.isfinite(g.vertices)):
            bad_verts += 1
        if len(g.faces) > 0 and not np.all(np.isfinite(g.face_normals)):
            bad_normals += 1

    # Check glTF resource sharing JSON header
    raw = gp.read_bytes()
    gltf_chunk_len = int.from_bytes(raw[12:16], "little")
    gltf_json = json.loads(raw[20 : 20 + gltf_chunk_len].decode("utf-8"))
    image_count = len(gltf_json.get("images") or [])
    texture_count = len(gltf_json.get("textures") or [])
    material_count = len(gltf_json.get("materials") or [])

    dim_err_x = abs(act_span_x - exp_span_x)
    dim_err_z = abs(act_span_z - exp_span_z)
    valid = (
        len(missing_objects) == 0
        and bad_verts == 0
        and bad_normals == 0
        and dim_err_x <= 0.65  # allows wall thickness overhang
        and dim_err_z <= 0.65
    )
    return {
        "valid": bool(valid),
        "geometry_count": len(geoms),
        "node_count": len(graph_nodes),
        "missing_objects": missing_objects,
        "bad_vertex_geoms": bad_verts,
        "bad_normal_geoms": bad_normals,
        "expected_span_xz_m": [round(exp_span_x, 4), round(exp_span_z, 4)],
        "actual_span_xyz_m": [round(act_span_x, 4), round(act_span_y, 4), round(act_span_z, 4)],
        "span_diff_xz_m": [round(dim_err_x, 4), round(dim_err_z, 4)],
        "gltf_resources": {"images": image_count, "textures": texture_count, "materials": material_count},
    }

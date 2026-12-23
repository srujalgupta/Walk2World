"""Validate generated assets, track provenance and conservatively retain identities.

Never reconnect orphan files based on filenames. A reconstruction must match the
previous semantic geometry unambiguously before retaining an ID/asset assignment.
"""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import struct
from typing import Any

import numpy as np
import trimesh

from src.artifact_io import file_digest, project_path


def validate_hero_mesh(path: str | Path, *, max_faces: int = 100_000,
                       max_bytes: int = 64 * 1024 * 1024) -> dict[str, Any]:
    """Require a bounded, self-contained GLB with finite nondegenerate geometry."""
    path = Path(path)
    if not path.is_file():
        raise ValueError("Hero mesh file is missing")
    if path.stat().st_size > max_bytes:
        raise ValueError("Hero mesh exceeds size budget")
    try:
        with path.open("rb") as stream:
            magic, version, length = struct.unpack("<III", stream.read(12))
            if magic != 0x46546C67 or version != 2 or length != path.stat().st_size:
                raise ValueError("Expected complete GLB v2")
            chunk_length, kind = struct.unpack("<II", stream.read(8))
            if kind != 0x4E4F534A or chunk_length > max_bytes:
                raise ValueError("Invalid GLB JSON chunk")
            document = json.loads(stream.read(chunk_length))
        for item in document.get("buffers", []) + document.get("images", []):
            if "uri" in item:  # avoid implicit filesystem/network access during load
                raise ValueError("Hero GLB must embed all buffers and images")
        scene = trimesh.load(path, force="scene", process=False)
        faces = 0
        for node in scene.graph.nodes_geometry:
            transform, name = scene.graph[node]
            mesh = scene.geometry[name]
            if not isinstance(mesh, trimesh.Trimesh) or not len(mesh.faces):
                raise ValueError("Hero mesh is empty or is not triangular")
            if not np.isfinite(transform).all() or not np.isfinite(mesh.vertices).all():
                raise ValueError("Hero mesh has non-finite geometry/transforms")
            if not np.isfinite(mesh.face_normals).all() or np.any(mesh.area_faces <= 1e-12):
                raise ValueError("Hero mesh contains degenerate faces")
            material = getattr(mesh.visual, "material", None)
            for key in ("metallicFactor", "roughnessFactor"):
                value = getattr(material, key, None)
                if value is not None and not 0 <= float(value) <= 1:
                    raise ValueError("Hero material has an invalid PBR factor")
            faces += len(mesh.faces)
        if not faces or faces > max_faces:
            raise ValueError("Hero mesh exceeds triangle budget or has no faces")
        bounds = scene.bounds
        if bounds is None or not np.isfinite(bounds).all() or np.any(np.diff(bounds, axis=0) <= 1e-5):
            raise ValueError("Hero mesh has invalid dimensions")
        return {"sha256": file_digest(path), "triangles": faces,
                "size_whd": (bounds[1] - bounds[0]).tolist(),
                "bounds": bounds.tolist(), "bytes": path.stat().st_size}
    except (OSError, KeyError, TypeError, struct.error, IndexError, AttributeError, AssertionError, RuntimeError) as exc:
        raise ValueError(f"Invalid hero GLB: {exc}") from exc


def resolve_hero(prop: dict, root: str | Path, *,
                 crop_reference: str | None = None) -> tuple[Path | None, str | None]:
    reference = prop.get("realistic_mesh")
    if not reference:
        return None, "No generated mesh selected"
    path = project_path(root, reference)  # unsafe references are fatal, not a fallback
    crop = project_path(root, crop_reference) if crop_reference else None
    provenance = prop.get("hero_provenance", {})
    try:
        if expected := provenance.get("crop_sha256"):
            if crop is None or not crop.is_file():
                raise ValueError("Generated mesh source crop is missing")
            if file_digest(crop) != expected:
                raise ValueError("Generated mesh source crop checksum changed")
        metrics = validate_hero_mesh(path)
        previous = provenance.get("sha256")
        if previous and previous != metrics["sha256"]:
            raise ValueError("Hero checksum changed since it was selected")
    except (ValueError, OSError) as exc:
        return None, str(exc)
    if not provenance.get("crop_sha256"):
        prop["requires_review"] = True
    prop.setdefault("hero_provenance", {}).update(metrics)
    return path, None


def geometry_signature(prop: dict) -> str:
    values = {key: prop.get(key, 0.0) for key in
              ("category", "center_xyz", "size_whd", "yaw_deg", "elevation_m")}
    return json.dumps(values, sort_keys=True, allow_nan=False)


def retain_asset_assignments(previous: dict, current: dict, *, asset_root: str | Path) -> list[str]:
    """Reuse IDs and validated assignments only for unique, exact geometric matches.

    This deliberately favors missed reuse over transferring a mesh to the wrong
    chair/cabinet when detectors renumber entities or the coordinate frame changes.
    """
    messages = []
    if previous.get("room_id") != current.get("room_id"):
        return ["Room identity changed; previous assignments were not reused"]
    before, after = {}, {}
    for p in previous.get("props", []):
        before.setdefault(geometry_signature(p), []).append(p)
    for p in current.get("props", []):
        after.setdefault(geometry_signature(p), []).append(p)
    matches = {id(items[0]): before[key][0] for key, items in after.items()
               if len(items) == 1 and len(before.get(key, [])) == 1}
    reserved = {"Floor", "world"} | {w["id"] for w in current.get("walls", [])}
    reserved |= {o["id"] for w in current.get("walls", []) for o in w.get("openings", [])}
    planned = {id(p): matches[id(p)]["id"] if id(p) in matches else p["id"] for p in current.get("props", [])}
    used = set(reserved)
    # Give matched persistent IDs precedence over newly generated ordinal IDs.
    ordered = sorted(current.get("props", []), key=lambda p: id(p) not in matches)
    renamed = {}
    for prop in ordered:
        candidate = planned[id(prop)]
        suffix = 1
        while candidate in used:
            candidate = f"{planned[id(prop)]}_new{suffix}"
            suffix += 1
        used.add(candidate)
        renamed[prop["id"]] = candidate
        prop["id"] = candidate
        old = matches.get(id(prop))
        if old is None:
            continue
        for key in ("stylized_asset_id", "stylized_asset_id_locked"):
            if key in old:
                prop[key] = deepcopy(old[key])
        if old.get("realistic_mesh"):
            checked = deepcopy(old)
            crop = previous.get("realistic_textures", {}).get("triposr_crops", {}).get(old["id"])
            path, reason = resolve_hero(checked, asset_root, crop_reference=crop)
            if path:
                prop["realistic_mesh"] = old["realistic_mesh"]
                prop["hero_provenance"] = checked["hero_provenance"]
                prop["requires_review"] = checked.get("requires_review", False)
                prop["geometry_source"] = "reconstructed_mesh"
            else:
                prop["requires_review"] = True
                messages.append(f"{prop['id']}: {reason}")
    entities = current.get("props", []) + current.get("walls", [])
    for p in current.get("reconstruction_meta", {}).get("texture_projection_geometry", {}).get("props", []):
        p["id"] = renamed.get(p["id"], p["id"])
    entities += [o for w in current.get("walls", []) for o in w.get("openings", [])]
    for entity in entities:
        for relation in ("supported_by", "attached_to", "parent_id"):
            if entity.get(relation) in renamed:
                entity[relation] = renamed[entity[relation]]
    return messages


def audit_orphans(manifest: dict, root: str | Path) -> list[dict]:
    root = Path(root)
    referenced = {project_path(root, p["realistic_mesh"]) for p in manifest.get("props", []) if p.get("realistic_mesh")}
    result = []
    for path in sorted((root / "props").glob("*.glb")):
        if path.resolve() not in referenced:
            row = {"path": path.relative_to(root).as_posix(), "status": "unreferenced", "requires_review": True}
            try:
                row["mesh"] = validate_hero_mesh(path)
            except (ValueError, OSError) as exc:
                row["error"] = str(exc)
            result.append(row)
    return result

"""Versioned House Manifest V3.0 Alpha contract, validator & backward-compatibility layer.

Keeps single-room ``scene_manifest.json`` V1 untouched. Provides deterministic,
stable identifiers, JSON Schema validation, finite/geometry/reference checks,
and conversion from legacy ``walk2world_building_v1`` / ``walk2world_house_v3_experimental``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
import numpy as np
from shapely.geometry import Polygon

HOUSE_SCHEMA_VERSION = "walk2world_house_v3_alpha"
ENGINE_V3_ALPHA_VERSION = "3.0.0-alpha.1"
HOUSE_SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "house_manifest.schema.json"
_VALIDATOR = Draft202012Validator(json.loads(HOUSE_SCHEMA_PATH.read_text(encoding="utf-8")))


@dataclass
class HouseValidationReport:
    errors: list[dict[str, str]] = field(default_factory=list)
    warnings: list[dict[str, str]] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return len(self.errors) == 0

    def raise_for_errors(self) -> None:
        if self.errors:
            msg = "; ".join(f"{e['path']}: {e['message']}" for e in self.errors[:8])
            raise ValueError(f"Invalid house manifest: {msg}")

    def to_dict(self) -> dict[str, Any]:
        return {"valid": self.valid, "errors": list(self.errors), "warnings": list(self.warnings)}


def make_stable_id(prefix: str, *parts: Any) -> str:
    """Deterministic human-readable + short-hash identifier."""
    clean_parts = ["".join(ch if ch.isalnum() or ch in "_-" else "_" for ch in str(p)) for p in parts]
    raw = "|".join(str(p) for p in parts)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]
    head = "_".join(clean_parts)[:40].strip("_")
    return f"{prefix}_{head}_{digest}" if head else f"{prefix}_{digest}"


def identity_transform() -> dict[str, Any]:
    return {
        "scale": 1.0,
        "rotation_3x3": [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        "translation_xyz": [0.0, 0.0, 0.0],
    }


def canonical_house_json(manifest: dict[str, Any]) -> str:
    """Deterministic JSON serialization for checksums and diff-stable exports."""
    return json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True)


def _check_finite(val: Any, path: str, report: HouseValidationReport) -> None:
    if isinstance(val, bool):
        return
    if isinstance(val, (int, float)):
        if not math.isfinite(float(val)):
            report.errors.append({"code": "non_finite", "path": path, "message": "value must be finite"})
    elif isinstance(val, dict):
        for k, v in val.items():
            _check_finite(v, f"{path}.{k}", report)
    elif isinstance(val, list):
        for i, v in enumerate(val):
            _check_finite(v, f"{path}[{i}]", report)


def validate_house_manifest(manifest: dict[str, Any]) -> HouseValidationReport:
    """Validate a V3.0 Alpha house manifest strictly (schema, rotations, IDs, references)."""
    report = HouseValidationReport()
    _check_finite(manifest, "$", report)
    for err in _VALIDATOR.iter_errors(manifest):
        path = "$" + "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in err.absolute_path)
        report.errors.append({"code": "schema", "path": path, "message": err.message})
    if report.errors:
        return report

    room_ids: set[str] = set()
    for i, r in enumerate(manifest["rooms"]):
        rid = r["room_id"]
        if rid in room_ids:
            report.errors.append({"code": "duplicate_room_id", "path": f"$.rooms[{i}].room_id", "message": f"duplicate room {rid!r}"})
        room_ids.add(rid)
        poly = Polygon(r["floor_polygon_world_xz"])
        if not poly.is_valid or poly.area <= 0.05:
            report.errors.append({"code": "invalid_floor", "path": f"$.rooms[{i}].floor_polygon_world_xz", "message": "invalid floor polygon"})
        R = np.asarray(r["local_to_global"]["rotation_3x3"], dtype=np.float64)
        det = float(np.linalg.det(R))
        ortho_err = float(np.max(np.abs(R @ R.T - np.eye(3))))
        if abs(det - 1.0) > 1e-3 or ortho_err > 1e-3:
            report.errors.append({
                "code": "invalid_rotation",
                "path": f"$.rooms[{i}].local_to_global.rotation_3x3",
                "message": f"rotation must be proper SO(3) (det={det:.5f}, ortho_err={ortho_err:.5f})",
            })

    wall_ids: set[str] = set()
    for i, sw in enumerate(manifest["shared_walls"]):
        if sw["shared_wall_id"] in wall_ids:
            report.errors.append({"code": "duplicate_shared_wall_id", "path": f"$.shared_walls[{i}]", "message": "duplicate shared_wall_id"})
        wall_ids.add(sw["shared_wall_id"])
        for key in ("room_a", "room_b"):
            if sw[key] not in room_ids:
                report.errors.append({"code": "unknown_room_ref", "path": f"$.shared_walls[{i}].{key}", "message": f"unknown room {sw[key]!r}"})

    portal_ids: set[str] = set()
    for i, op in enumerate(manifest["shared_openings"]):
        if op["portal_id"] in portal_ids:
            report.errors.append({"code": "duplicate_portal_id", "path": f"$.shared_openings[{i}]", "message": "duplicate portal_id"})
        portal_ids.add(op["portal_id"])
        if op["room_a"] not in room_ids:
            report.errors.append({"code": "unknown_room_ref", "path": f"$.shared_openings[{i}].room_a", "message": f"unknown room {op['room_a']!r}"})
        if op.get("room_b") is not None and op["room_b"] not in room_ids:
            report.errors.append({"code": "unknown_room_ref", "path": f"$.shared_openings[{i}].room_b", "message": f"unknown room {op['room_b']!r}"})
        if op["status"] == "rejected" and op["traversable"]:
            report.errors.append({"code": "rejected_traversable", "path": f"$.shared_openings[{i}]", "message": "rejected opening cannot be traversable"})
        if op["status"] == "ambiguous_shared" and op["traversable"]:
            report.warnings.append({"code": "ambiguous_traversable", "path": f"$.shared_openings[{i}]", "message": "ambiguous opening marked traversable"})

    obj_ids: set[str] = set()
    for i, obj in enumerate(manifest["global_objects"]):
        gid = obj["global_id"]
        if gid in obj_ids:
            report.errors.append({"code": "duplicate_global_object_id", "path": f"$.global_objects[{i}]", "message": f"duplicate object {gid!r}"})
        obj_ids.add(gid)
        if obj["owner_room_id"] not in room_ids:
            report.errors.append({"code": "unknown_room_ref", "path": f"$.global_objects[{i}].owner_room_id", "message": f"unknown room {obj['owner_room_id']!r}"})

    for i, adj in enumerate(manifest["adjacency"]):
        for key in ("room_a", "room_b"):
            if adj[key] not in room_ids:
                report.errors.append({"code": "unknown_room_ref", "path": f"$.adjacency[{i}].{key}", "message": f"unknown room {adj[key]!r}"})
        if adj.get("portal_id") and adj["portal_id"] not in portal_ids:
            report.errors.append({"code": "unknown_portal_ref", "path": f"$.adjacency[{i}].portal_id", "message": f"unknown portal {adj['portal_id']!r}"})

    comp_rooms: set[str] = set()
    for i, comp in enumerate(manifest["connected_components"]):
        for rid in comp["room_ids"]:
            if rid not in room_ids:
                report.errors.append({"code": "unknown_room_ref", "path": f"$.connected_components[{i}]", "message": f"unknown room {rid!r}"})
            comp_rooms.add(rid)
    if room_ids and comp_rooms != room_ids:
        report.warnings.append({"code": "component_coverage", "path": "$.connected_components", "message": "some rooms missing from connected_components"})

    return report


_ROOM_TYPE_MAP = {
    "bedroom": "bedroom",
    "bathroom": "bathroom",
    "kitchen": "kitchen",
    "living_room": "living_room",
    "living": "living_room",
    "corridor": "corridor",
    "hallway": "corridor",
    "hall": "corridor",
    "alcove": "alcove",
    "open_plan": "open_plan",
    "unspecified": "unclassified",
}


def upgrade_legacy_building_to_v3_alpha(
    legacy: dict[str, Any],
    *,
    is_synthetic: bool = True,
    reconstruction_mode: str = "mode_a_automatic",
) -> dict[str, Any]:
    """Convert ``walk2world_building_v1`` or ``walk2world_house_v3_experimental`` to V3.0 Alpha."""
    schema = legacy.get("schema_version")
    if schema == HOUSE_SCHEMA_VERSION:
        return legacy
    if schema not in {"walk2world_building_v1", "walk2world_house_v3_experimental"}:
        raise ValueError(f"Unsupported legacy building schema: {schema!r}")

    house_id = str(legacy.get("building_id") or legacy.get("house_id") or "house_01")
    scale = float(legacy.get("scale_meters_per_unit") or 1.0)
    rooms_dict = legacy.get("rooms") or {}
    rooms_out: list[dict[str, Any]] = []
    for rid in sorted(rooms_dict):
        r = rooms_dict[rid]
        ox, oz = (float(r["offset_xz"][0]), float(r["offset_xz"][1])) if r.get("offset_xz") else (0.0, 0.0)
        rtype = _ROOM_TYPE_MAP.get(str(r.get("room_type", "unclassified")).lower(), "unclassified")
        rooms_out.append({
            "room_id": rid,
            "room_type": rtype,
            "room_type_confidence": 0.5 if rtype != "unclassified" else 0.0,
            "alternative_room_types": [],
            "local_to_global": {
                "scale": 1.0,
                "rotation_3x3": [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
                "translation_xyz": [round(ox, 6), 0.0, round(oz, 6)],
            },
            "floor_polygon_world_xz": r["floor_polygon_world_xz"],
            "floor_elevation_m": 0.0,
            "area_m2": round(float(r["area_m2"]), 4),
            "ceiling_height_m": round(float(r.get("ceiling_height_m", 2.65)), 4),
            "component_id": "comp_0",
            "ownership_confidence": 0.8,
            "scale_uncertainty_rel": None,
            "source_window_ids": [],
            "revisit_count": 1,
            "local_manifest_ref": None,
            "room_glb_ref": None,
        })

    shared_walls_out: list[dict[str, Any]] = []
    for i, sw in enumerate(legacy.get("shared_walls_deduplicated") or []):
        shared_walls_out.append({
            "shared_wall_id": make_stable_id("sw", sw["room_a"], sw["wall_a"], sw["room_b"], sw["wall_b"]),
            "room_a": sw["room_a"],
            "wall_a_id": sw["wall_a"],
            "room_b": sw["room_b"],
            "wall_b_id": sw["wall_b"],
            "start_xz": [0.0, 0.0],
            "end_xz": [round(float(sw.get("overlap_length_m", 1.0)), 4), 0.0],
            "thickness_m": 0.14,
            "overlap_length_m": round(float(sw.get("overlap_length_m", 0.0)), 4),
            "separation_m": round(float(sw.get("separation_m", 0.0)), 4),
            "elevation_diff_m": 0.0,
            "side_a_appearance": None,
            "side_b_appearance": None,
            "owner_room_id": sw.get("deduplicate_owner", sw["room_a"]),
            "status": "reconciled",
        })

    shared_openings_out: list[dict[str, Any]] = []
    adj_out: list[dict[str, Any]] = []
    for c in legacy.get("connections") or []:
        ra = c["room_a"]
        rb = c.get("room_b")
        did = str(c.get("door_id") or "door")
        pid = make_stable_id("portal", ra, rb or "ext", did)
        if rb is None:
            shared_openings_out.append({
                "portal_id": pid,
                "shared_wall_id": None,
                "opening_kind": "hinged_door",
                "room_a": ra,
                "door_a_id": did,
                "room_b": None,
                "door_b_id": None,
                "destination": c.get("destination", "exterior_or_unknown"),
                "center_xz": [0.0, 0.0],
                "normal_xz": [1.0, 0.0],
                "width_m": round(float(c.get("width_m") or 0.85), 4),
                "height_m": 2.05,
                "sill_m": 0.0,
                "floor_elevation_m": 0.0,
                "status": "exterior_or_unvisited",
                "traversable": False,
                "confidence": 0.5,
                "center_disagreement_m": None,
                "width_disagreement_m": None,
            })
        else:
            shared_openings_out.append({
                "portal_id": pid,
                "shared_wall_id": None,
                "opening_kind": "hinged_door",
                "room_a": ra,
                "door_a_id": did,
                "room_b": rb,
                "door_b_id": None,
                "destination": None,
                "center_xz": [0.0, 0.0],
                "normal_xz": [1.0, 0.0],
                "width_m": round(float(c.get("width_m") or 0.85), 4),
                "height_m": 2.05,
                "sill_m": 0.0,
                "floor_elevation_m": 0.0,
                "status": "confirmed_shared",
                "traversable": True,
                "confidence": 0.75,
                "center_disagreement_m": 0.0,
                "width_disagreement_m": 0.0,
            })
            adj_out.append({
                "room_a": ra,
                "room_b": rb,
                "portal_id": pid,
                "connection_type": "doorway",
                "status": "confirmed",
                "confidence": 0.75,
            })

    # Compute connected components from adjacency
    parent = {r["room_id"]: r["room_id"] for r in rooms_out}

    def _find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for e in adj_out:
        if e["status"] == "confirmed":
            pa, pb = _find(e["room_a"]), _find(e["room_b"])
            if pa != pb:
                parent[pb] = pa
    groups: dict[str, list[str]] = {}
    for rid in sorted(parent):
        groups.setdefault(_find(rid), []).append(rid)
    comps = [
        {"component_id": f"comp_{idx}", "room_ids": rlist, "anchored": idx == 0}
        for idx, rlist in enumerate(sorted(groups.values(), key=lambda x: (-len(x), x[0])))
    ]
    room_comp = {rid: c["component_id"] for c in comps for rid in c["room_ids"]}
    for r in rooms_out:
        r["component_id"] = room_comp.get(r["room_id"], "comp_0")

    global_objects_out: list[dict[str, Any]] = []
    cross_refs: list[dict[str, Any]] = []
    for p in legacy.get("props") or []:
        rid = str(p.get("room_id") or "")
        if not rid and "__" in str(p["id"]):
            rid = str(p["id"]).split("__", 1)[0]
        local_id = str(p["id"]).split("__", 1)[-1]
        gid = make_stable_id("obj", rid, local_id)
        global_objects_out.append({
            "global_id": gid,
            "category": str(p["category"]),
            "owner_room_id": rid,
            "visible_from_rooms": [rid],
            "center_xyz": [round(float(v), 4) for v in p["center_xyz"]],
            "size_whd": [round(float(v), 4) for v in p["size_whd"]],
            "yaw_deg": round(float(p.get("yaw_deg", 0.0)), 3),
            "elevation_m": round(max(0.0, float(p["center_xyz"][1]) - 0.5 * float(p["size_whd"][1])), 4),
            "ownership_kind": "single_room",
            "alternative_labels": [],
            "source_observations": [{"room_id": rid, "local_entity_id": local_id, "confidence": 0.7}],
            "merge_confidence": 1.0,
            "merge_history": [],
        })
        cross_refs.append({
            "global_object_id": gid,
            "local_entity_id": local_id,
            "room_id": rid,
            "role": "owner",
        })

    return {
        "schema_version": HOUSE_SCHEMA_VERSION,
        "engine_version": ENGINE_V3_ALPHA_VERSION,
        "experimental": True,
        "house_id": house_id,
        "coordinate_system": "right_handed_y_up_meters",
        "units": "meters",
        "global_scale": {
            "scale_meters_per_unit": round(scale, 6),
            "mode": reconstruction_mode,
            "confidence": "unknown",
            "uncertainty_rel_1sigma": None,
            "ci_90": None,
            "local_accuracy_note": "Upgraded from legacy building schema; global scale uncertainty uncomputed.",
        },
        "rooms": rooms_out,
        "global_camera_poses": [],
        "source_windows": [],
        "adjacency": adj_out,
        "shared_walls": shared_walls_out,
        "shared_openings": shared_openings_out,
        "global_objects": global_objects_out,
        "cross_room_object_refs": cross_refs,
        "unresolved_alignments": [],
        "connected_components": comps,
        "navigation_status": {
            "status": "uncomputed",
            "is_fully_connected": len(comps) == 1,
            "component_count": len(comps),
            "reachable_ratio": None,
            "confirmed_portal_count": sum(1 for o in shared_openings_out if o["status"] == "confirmed_shared"),
            "navigation_file": None,
        },
        "provenance": {
            "reconstruction_mode": reconstruction_mode,
            "is_synthetic": is_synthetic,
            "source_type": f"upgraded_from_{schema}",
            "created_at_stage": "manifest_upgrade",
            "single_room_engine_reference": "v2_8_2_rc1",
        },
    }

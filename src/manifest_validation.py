"""Non-mutating V1 schema, geometry and reference checks; no model dependencies.

Unknown extension fields remain supported. JSON Schema checks the shared shape;
Python checks finite numbers, geometry, cross references and filesystem boundaries.
Missing optional assets are warnings because existing exporters have fallbacks.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, field
import json
import math
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any
import warnings

from src.geometry_tolerances import footprint_outside_floor

from jsonschema import Draft202012Validator
import numpy as np
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "scene_manifest.schema.json"
_VALIDATOR = Draft202012Validator(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))
_TEXTURE_PATHS = ("albedo", "roughness", "normal", "secondary_albedo", "bedcover_albedo")
_RELATIONS = ("parent_id", "supported_by", "attached_to")


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    path: str
    message: str


@dataclass
class ValidationReport:
    errors: list[ValidationIssue] = field(default_factory=list)
    warnings: list[ValidationIssue] = field(default_factory=list)
    quality_concerns: list[ValidationIssue] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not self.errors

    def raise_for_errors(self) -> None:
        if self.errors:
            raise ValueError("Invalid scene manifest: " + "; ".join(
                f"{issue.path}: {issue.message}" for issue in self.errors
            ))

    def to_dict(self) -> dict[str, Any]:
        return {"valid": self.valid, **asdict(self)}


class ManifestWarning(UserWarning):
    """An export can continue, but an asset or geometry needs review."""


def _check_finite(value: Any, path: str, report: ValidationReport) -> None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            finite = math.isfinite(value)
        except OverflowError:
            finite = False
        if not finite:
            report.errors.append(ValidationIssue("non_finite", path, "must be a finite number"))
    elif isinstance(value, dict):
        for key, item in value.items():
            _check_finite(item, f"{path}.{key}", report)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _check_finite(item, f"{path}[{index}]", report)


def _check_file(reference: str, path: str, root: Path | None, report: ValidationReport) -> None:
    """Reject unsafe paths on both Windows and POSIX, including symlink escapes."""
    normalized = reference.replace("\\", "/")
    posix, windows = PurePosixPath(normalized), PureWindowsPath(reference)
    unsafe = (posix.is_absolute() or windows.is_absolute() or windows.drive
              or ".." in posix.parts or ":" in normalized
              or any(ord(char) < 32 for char in reference))
    if unsafe:
        report.errors.append(ValidationIssue("unsafe_path", path, "must be a relative path inside its asset root"))
        return
    if root is None:
        report.warnings.append(ValidationIssue("unchecked_file", path, "file existence not checked without an asset root"))
        return
    try:
        resolved = (root / normalized).resolve()
        if not resolved.is_relative_to(root.resolve()):
            report.errors.append(ValidationIssue("unsafe_path", path, "resolved path leaves its asset root"))
        elif not resolved.is_file():
            report.warnings.append(ValidationIssue("missing_file", path, f"missing optional file: {reference}; exporter fallback may be used"))
    except (OSError, ValueError) as exc:
        report.errors.append(ValidationIssue("invalid_path", path, f"cannot resolve asset path: {exc}"))


def _check_references(manifest: dict[str, Any], entities: dict[str, tuple[dict, str]],
                      base_dir: Path | None, assets_dir: Path | None, report: ValidationReport) -> None:
    graph: dict[str, set[str]] = {key: set() for key in entities}
    for entity_id, (entity, path) in entities.items():
        for relation in _RELATIONS:
            target = entity.get(relation)
            if target is None:
                continue
            if target not in entities:
                report.errors.append(ValidationIssue("unknown_entity", f"{path}.{relation}", f"unknown entity {target!r}"))
            else:
                graph[entity_id].add(target)
        if "belongs_to_room" in entity and entity["belongs_to_room"] != manifest["room_id"]:
            report.errors.append(ValidationIssue("unknown_room", f"{path}.belongs_to_room", "must reference this room_id"))

    # Iterative topological check avoids recursion depth limits on long valid chains.
    incoming = {key: 0 for key in graph}
    for targets in graph.values():
        for target in targets:
            incoming[target] += 1
    queue = [key for key, count in incoming.items() if count == 0]
    visited = 0
    while queue:
        current = queue.pop()
        visited += 1
        for target in graph[current]:
            incoming[target] -= 1
            if incoming[target] == 0:
                queue.append(target)
    if visited != len(graph):
        report.errors.append(ValidationIssue("relationship_cycle", "$", "support/attachment/parent relationships contain a cycle"))

    catalog = None
    if assets_dir is not None:
        catalog_path = assets_dir / "catalog.json"
        try:
            catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            report.warnings.append(ValidationIssue("missing_catalog", "$", "asset catalog is absent or unreadable; library references unchecked"))
        if not isinstance(catalog, dict) or not isinstance(catalog.get("props"), dict):
            catalog = None
    for i, prop in enumerate(manifest.get("props", [])):
        path = f"$.props[{i}]"
        if "realistic_mesh" in prop:
            _check_file(prop["realistic_mesh"], f"{path}.realistic_mesh", base_dir, report)
        asset_id = prop.get("stylized_asset_id")
        if asset_id and catalog is not None:
            info = catalog["props"].get(asset_id)
            if not isinstance(info, dict) or not isinstance(info.get("path"), str):
                report.warnings.append(ValidationIssue("unknown_asset", f"{path}.stylized_asset_id", f"asset {asset_id!r} is unavailable; category fallback may be used"))
            else:
                _check_file(info["path"], f"{path}.stylized_asset_id", assets_dir, report)

    textures = manifest.get("realistic_textures", {})
    bundles = [("$.realistic_textures.floor", textures.get("floor", {}))]
    for group in ("walls", "doors", "props"):
        for entity_id, bundle in textures.get(group, {}).items():
            path = f"$.realistic_textures.{group}.{entity_id}"
            if entity_id not in entities:
                report.warnings.append(ValidationIssue("orphan_texture", path, "texture references an absent entity"))
            bundles.append((path, bundle))
    for path, bundle in bundles:
        for key in _TEXTURE_PATHS:
            if key in bundle:
                _check_file(bundle[key], f"{path}.{key}", base_dir, report)
    for entity_id, reference in textures.get("triposr_crops", {}).items():
        _check_file(reference, f"$.realistic_textures.triposr_crops.{entity_id}", base_dir, report)


def inspect_manifest(manifest: Any, *, base_dir: str | Path | None = None,
                     assets_dir: str | Path | None = None) -> ValidationReport:
    """Return separate fatal errors, recoverable warnings and geometry concerns.

    Does not modify the manifest, repair geometry, load AI models or fetch files.
    File contents/mesh quality and auto-generated asset matches belong to A2.
    """
    report = ValidationReport()
    _check_finite(manifest, "$", report)
    for error in _VALIDATOR.iter_errors(manifest):
        path = "$" + "".join(f"[{key}]" if isinstance(key, int) else f".{key}" for key in error.absolute_path)
        report.errors.append(ValidationIssue("schema", path, error.message))
    if report.errors:
        return report

    floor = manifest["floor"]
    alignment = manifest.get("reconstruction_meta", {}).get("alignment")
    if alignment:
        rotation = np.asarray(alignment["r_total"], dtype=float)
        if not np.allclose(rotation @ rotation.T, np.eye(3), atol=1e-6) or not np.isclose(np.linalg.det(rotation), 1):
            report.errors.append(ValidationIssue("rotation", "$.reconstruction_meta.alignment", "expected a right-handed rotation"))
    polygon = Polygon(floor["polygon_xz"])
    if not polygon.is_valid or not math.isfinite(polygon.area) or polygon.area <= 0.05:
        report.errors.append(ValidationIssue("floor_polygon", "$.floor.polygon_xz", "must form a valid non-self-intersecting polygon with positive area > 0.05 m2"))
        return report

    ceiling = manifest.get("ceiling_height_m", 2.65)
    entities: dict[str, tuple[dict, str]] = {"Floor": (floor, "$.floor")}

    def register(entity: dict, path: str) -> None:
        entity_id = entity["id"]
        if entity_id in entities or entity_id in {"world", "Ceiling"}:
            report.errors.append(ValidationIssue("duplicate_id", f"{path}.id", f"Duplicate or reserved entity id: {entity_id!r}"))
        else:
            entities[entity_id] = (entity, path)

    wall_lines = []
    for i, wall in enumerate(manifest["walls"]):
        path = f"$.walls[{i}]"
        register(wall, path)
        line = LineString([wall["start_xz"], wall["end_xz"]])
        length = line.length
        if not math.isfinite(length) or length < 0.05:
            report.errors.append(ValidationIssue("wall_length", path, "wall length must be finite and >= 0.05 m"))
            continue
        wall_lines.append(line)
        if not polygon.boundary.buffer(0.02).covers(line):
            report.quality_concerns.append(ValidationIssue("wall_boundary", path, "wall does not follow the floor boundary within 2 cm; review intentional internal walls"))
        openings = []
        for j, opening in enumerate(wall.get("openings", [])):
            op_path = f"{path}.openings[{j}]"
            register(opening, op_path)
            x0, y0 = opening["offset_m"], opening.get("sill_m", 0.0)
            x1, y1 = x0 + opening["width_m"], y0 + opening["height_m"]
            if x1 > length + 0.01 or y1 > ceiling + 0.02:
                report.errors.append(ValidationIssue("opening_bounds", op_path, "opening has out-of-bounds dimensions"))
            for prev, bounds in openings:
                px0, py0, px1, py1 = bounds
                if min(x1, px1) - max(x0, px0) > 1e-6 and min(y1, py1) - max(y0, py0) > 1e-6:
                    report.errors.append(ValidationIssue("opening_overlap", op_path, f"opening overlaps {prev!r} on the same wall"))
            openings.append((opening["id"], (x0, y0, x1, y1)))
    if wall_lines and not unary_union(wall_lines).buffer(0.02).covers(polygon.boundary):
        report.quality_concerns.append(ValidationIssue("incomplete_enclosure", "$.walls", "walls do not cover the complete floor boundary within 2 cm"))

    for i, prop in enumerate(manifest.get("props", [])):
        path = f"$.props[{i}]"
        register(prop, path)
        x, y, z = prop["center_xyz"]
        w, h, d = prop["size_whd"]
        elev = prop.get("elevation_m", 0.0)
        if elev > ceiling + 0.05:
            report.errors.append(ValidationIssue("elevation", f"{path}.elevation_m", "out-of-range elevation_m above the ceiling"))
        footprint = affinity.translate(affinity.rotate(box(-w / 2, -d / 2, w / 2, d / 2),
                                                       -prop.get("yaw_deg", 0.0), origin=(0, 0)), x, z)
        if footprint_outside_floor(polygon, footprint):
            report.quality_concerns.append(ValidationIssue("prop_outside_floor", path, "rotated footprint extends outside floor; review overhang or intentional placement"))
        if abs(y - (floor.get("y", 0.0) + elev + h / 2)) > 0.05:
            report.quality_concerns.append(ValidationIssue("prop_center_height", f"{path}.center_xyz", "center Y disagrees with floor/elevation/size; exporter uses floor + elevation"))
        if elev + h > ceiling + 0.05:
            report.quality_concerns.append(ValidationIssue("prop_above_ceiling", path, "prop extends above ceiling height"))

    if game := manifest.get("gameplay"):
        if game["height_m"] <= 2 * game["radius_m"]:
            report.errors.append(ValidationIssue("capsule", "$.gameplay", "height must exceed capsule diameter"))
        x, _, z = game["spawn_xyz"]
        if not polygon.contains(Point(x,z)):
            report.errors.append(ValidationIssue("spawn", "$.gameplay.spawn_xyz", "spawn must be inside floor"))
        expected = {"Floor":"mesh", **{w["id"]:"mesh" for w in manifest["walls"]}}
        if "ceiling" in manifest and manifest["ceiling"].get("enabled", True) and manifest["ceiling"].get("collision", True):
            expected["Ceiling"] = "mesh"
        for w in manifest["walls"]:
            for op in w.get("openings", []):
                if op["type"] == "door":
                    expected[op["id"]] = "box"
                elif op["type"] == "window":
                    expected[op["id"] + "_glass"] = "mesh"
        for p in manifest.get("props", []):
            if p["category"] != "rug" or p["size_whd"][1] > .05:
                expected[p["id"]] = "box"
        for i, collider in enumerate(game["colliders"]):
            key = collider["entity_id"]
            if expected.pop(key, None) != collider["kind"]:
                report.errors.append(ValidationIssue("collider", f"$.gameplay.colliders[{i}]",
                    f"Unexpected, duplicate or wrong collider kind for {key}"))
        if expected:
            report.errors.append(ValidationIssue("collider", "$.gameplay.colliders",
                f"Missing colliders for {sorted(expected)}"))

    _check_references(manifest, entities, Path(base_dir) if base_dir is not None else None,
                      Path(assets_dir) if assets_dir is not None else None, report)
    return report


def validate_manifest(manifest: dict[str, Any], *, base_dir: str | Path | None = None,
                      assets_dir: str | Path | None = None) -> None:
    """Compatibility entry point: raise ValueError for fatal issues; return None."""
    report = inspect_manifest(manifest, base_dir=base_dir, assets_dir=assets_dir)
    report.raise_for_errors()
    findings = report.warnings + report.quality_concerns
    if findings:
        warnings.warn("; ".join(f"{i.path} [{i.code}]: {i.message}" for i in findings),
                      ManifestWarning, stacklevel=2)


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate a scene without changing it or loading models")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--assets-dir", type=Path, default=SCHEMA_PATH.parent.parent / "assets_cc0")
    args = parser.parse_args()
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        report = inspect_manifest(manifest, base_dir=args.manifest.parent, assets_dir=args.assets_dir)
    except (OSError, ValueError) as exc:
        report = ValidationReport(errors=[ValidationIssue("read_error", "$", str(exc))])
    print(json.dumps(report.to_dict(), indent=2, allow_nan=False))
    raise SystemExit(0 if report.valid else 1)


if __name__ == "__main__":
    main()

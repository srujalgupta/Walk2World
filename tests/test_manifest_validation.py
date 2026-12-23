"""Regression coverage for V1 shape, geometry, severity and asset boundaries."""

from copy import deepcopy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from src.manifest_validation import SCHEMA_PATH, inspect_manifest, validate_manifest
from src.room_builder import export_manifest_to_glb

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def manifest():
    return json.loads((ROOT / "schemas/sample_manifest.json").read_text(encoding="utf-8"))


def test_studio_projection_keeps_original_camera_scale(manifest):
    projection = {key: deepcopy(manifest[key]) for key in
                  ("floor", "walls", "props", "scale_meters_per_unit", "ceiling_height_m")}
    manifest["reconstruction_meta"] = {"texture_projection_geometry": projection}
    manifest["scale_meters_per_unit"] *= 1.1
    manifest["studio"] = {"version": 1, "hidden": [], "measurement": {
        "id": "Door_01", "meters": 2.255, "uncertainty_m": None}}
    assert inspect_manifest(manifest).valid
    projection["scale_meters_per_unit"] = 0
    assert not inspect_manifest(manifest).valid


def test_locked_asset_and_crop_digest_require_valid_metadata(manifest):
    item = manifest["props"][0]
    item["stylized_asset_id_locked"] = True
    assert not inspect_manifest(manifest).valid
    item["stylized_asset_id"] = "kenney/bed_double"
    item["hero_provenance"] = {"crop_sha256": "changed"}
    assert not inspect_manifest(manifest).valid
    item["hero_provenance"]["crop_sha256"] = "a"*64
    assert inspect_manifest(manifest).valid


@pytest.mark.parametrize("path,value", [
    (("schema_version",), "9.0"),
    (("scale_meters_per_unit",), -1),
    (("scale_meters_per_unit",), True),
    (("floor", "thickness_m"), 0),
    (("floor", "y"), float("inf")),
    (("floor", "polygon_xz"), [[0, 0], [2, 2], [2, 0], [0, 2]]),
    (("walls", 0, "thickness_m"), -0.14),
    (("walls", 0, "start_xz"), [1]),
    (("walls", 0, "openings", 0, "width_m"), float("nan")),
    (("walls", 0, "openings", 0, "offset_m"), float("nan")),
    (("walls", 0, "openings", 0, "height_m"), float("inf")),
    (("walls", 0, "openings", 0, "sill_m"), -0.1),
    (("walls", 0, "openings", 0, "type"), "unsupported"),
    (("walls", 0, "openings", 0, "offset_m"), 100),
    (("props", 0, "yaw_deg"), float("nan")),
    (("props", 0, "yaw_deg"), "90"),
    (("props", 0, "center_xyz"), [0, 0]),
    (("props", 0, "size_whd"), [1, -2, 3]),
    (("props", 0, "elevation_m"), None),
    (("props", 0, "elevation_m"), 10),
    (("props", 0, "color_rgba"), [0, 0, 256, 255]),
    (("props", 0, "material"), {"roughness": 1.5}),
    (("props", 0, "id"), "../bad"),
])
def test_rejects_audit_gaps_and_malformed_fields(manifest, path, value):
    target = manifest
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    report = inspect_manifest(manifest)
    assert not report.valid
    assert all(issue.path.startswith("$") for issue in report.errors)
    with pytest.raises(ValueError):
        validate_manifest(manifest)


@pytest.mark.parametrize("bad", [None, [], 42, {}, {"floor": []}])
def test_arbitrary_json_fails_with_value_error(bad):
    with pytest.raises(ValueError):
        validate_manifest(bad)


def test_schema_and_existing_contract_are_valid_and_not_mutated(manifest):
    Draft202012Validator.check_schema(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))
    manifest["extension_metadata"] = {"notes": "preserve future editor fields"}
    before = deepcopy(manifest)
    assert inspect_manifest(manifest).valid
    assert manifest == before


def test_non_finite_extension_data_is_rejected(manifest):
    manifest["metadata"] = {"nested": [float("nan")]}
    assert inspect_manifest(manifest).errors[0].path == "$.metadata.nested[0]"


@pytest.mark.parametrize("duplicate", ["Floor", "world", "Door_01", "Wall_North", "Desk_01"])
def test_ids_are_unique_across_all_entity_kinds(manifest, duplicate):
    manifest["props"][0]["id"] = duplicate
    with pytest.raises(ValueError, match="Duplicate"):
        validate_manifest(manifest)


def test_opening_overlap_is_two_dimensional(manifest):
    openings = manifest["walls"][0]["openings"]
    openings.append({"id": "Transom", "type": "window", "offset_m": 0.4,
                     "width_m": 0.9, "height_m": 0.3, "sill_m": 2.1})
    assert inspect_manifest(manifest).valid  # above the door; same horizontal span
    openings[-1]["sill_m"] = 1.9
    assert any(x.code == "opening_overlap" for x in inspect_manifest(manifest).errors)


def test_far_outside_and_rotated_overhang_are_quality_findings(manifest):
    prop = manifest["props"][0]
    prop["center_xyz"] = [999, 0.32, 999]
    report = inspect_manifest(manifest)
    assert report.valid
    assert any(i.code == "prop_outside_floor" and i.path == "$.props[0]" for i in report.quality_concerns)
    prop.update(center_xyz=[1.1, 0.5, 0], size_whd=[2, 1, 0.2], yaw_deg=90)
    report = inspect_manifest(manifest)
    assert not any(i.code == "prop_outside_floor" and i.path == "$.props[0]" for i in report.quality_concerns)
    prop["yaw_deg"] = 45
    prop["center_xyz"][0] = 1.4
    assert any(i.code == "prop_outside_floor" and i.path == "$.props[0]" for i in inspect_manifest(manifest).quality_concerns)


def test_elevated_attached_objects_and_missing_enclosure_are_not_fatal(manifest):
    manifest["props"][0].update(center_xyz=[0, 1.5, 0], size_whd=[0.5, 0.5, 0.5],
                                elevation_m=1.25, attached_to="Wall_North")
    manifest["walls"][0]["start_xz"] = [-1.5, 1.5]
    report = inspect_manifest(manifest)
    assert report.valid
    assert {i.code for i in report.quality_concerns} >= {"wall_boundary", "incomplete_enclosure"}


def test_relationship_references_and_cycles(manifest):
    prop = manifest["props"][0]
    prop.update(supported_by="Floor", belongs_to_room=manifest["room_id"])
    assert inspect_manifest(manifest).valid
    prop["parent_id"] = "Missing"
    assert any(i.code == "unknown_entity" for i in inspect_manifest(manifest).errors)
    prop["parent_id"] = "Desk_01"
    manifest["props"][2]["supported_by"] = "Bed_01"
    assert any(i.code == "relationship_cycle" for i in inspect_manifest(manifest).errors)
    prop["belongs_to_room"] = "other_room"
    assert any(i.code == "unknown_room" for i in inspect_manifest(manifest).errors)


@pytest.mark.parametrize("reference", ["../private.glb", "..\\private.glb", "/tmp/private.glb",
    "C:\\private.glb", "C:private.glb", "\\\\server\\share\\private.glb",
    "https://example.com/private.glb", "props/x.glb:stream", "props/\x00bad.glb"])
def test_unsafe_asset_paths_fail_on_all_platforms(manifest, reference):
    manifest["props"][0]["realistic_mesh"] = reference
    assert any(i.code == "unsafe_path" for i in inspect_manifest(manifest).errors)


def test_optional_files_and_catalog_are_checked_without_loading_models(manifest, tmp_path):
    manifest["props"][0].update(realistic_mesh="props/hero.glb", stylized_asset_id="unknown/bed")
    manifest["realistic_textures"] = {"floor": {"albedo": "textures/floor.png"}}
    report = inspect_manifest(manifest, base_dir=tmp_path, assets_dir=ROOT / "assets_cc0")
    assert report.valid
    assert [x.code for x in report.warnings].count("missing_file") == 2
    assert any(x.code == "unknown_asset" for x in report.warnings)
    manifest["realistic_textures"]["floor"]["albedo"] = "../outside.png"
    assert not inspect_manifest(manifest, base_dir=tmp_path).valid


def test_asset_symlink_escape_is_rejected(manifest, tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    outside = tmp_path / "outside.glb"
    outside.write_bytes(b"fixture")
    link = root / "escape.glb"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("Symlink creation requires OS privileges")
    manifest["props"][0]["realistic_mesh"] = "escape.glb"
    assert any(x.code == "unsafe_path" for x in inspect_manifest(manifest, base_dir=root).errors)


def test_invalid_manifest_never_writes_export(manifest, tmp_path):
    manifest["props"][0]["yaw_deg"] = float("nan")
    source, target = tmp_path / "scene.json", tmp_path / "room.glb"
    source.write_text(json.dumps(manifest), encoding="utf-8")
    target.write_bytes(b"existing successful output")
    with pytest.raises(ValueError, match="finite"):
        export_manifest_to_glb(source, target)
    assert target.read_bytes() == b"existing successful output"

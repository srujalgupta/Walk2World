"""Synthetic-fixture unit tests for functional ARKitScenes & Structured3D adapters."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.evaluation.pipeline_eval import build_pipeline_eval_record
from src.evaluation.real_dataset_adapters import ARKitScenesAdapter, Structured3DAdapter

SAMPLE = Path("schemas/sample_manifest.json")


def test_arkitscenes_adapter_separates_rgb_from_gt_and_converts_z_up(tmp_path: Path):
    scene = tmp_path / "41069021"
    (scene / "lowres_wide").mkdir(parents=True)
    (scene / "lowres_wide_intrinsics").mkdir(parents=True)
    (scene / "lowres_depth").mkdir(parents=True)
    (scene / "lowres_wide" / "0001.png").write_bytes(b"fake_png")
    (scene / "lowres_depth" / "0001.png").write_bytes(b"fake_depth")
    (scene / "lowres_wide_intrinsics" / "0001.pincam").write_text("256 192 210.5 210.5 128.0 96.0\n", encoding="utf-8")
    (scene / "lowres_wide.traj").write_text("100.0 0.0 0.0 0.0 1.2 0.3 1.5\n", encoding="utf-8")
    (scene / "41069021_3dod_annotation.json").write_text(json.dumps({
        "data": [{
            "uid": "obj_bed_1",
            "label": "bed",
            "segments": {
                "obbAligned": {
                    "centroid": [1.0, 2.0, 0.3],
                    "axesLengths": [1.6, 2.0, 0.6],
                    "normalizedAxes": [1, 0, 0, 0, 1, 0, 0, 0, 1],
                }
            },
        }]
    }), encoding="utf-8")

    ad = ARKitScenesAdapter(scene)
    rgb = ad.load_rgb_inputs_only()
    assert rgb["input_only"] is True
    assert len(rgb["rgb_frames"]) == 1
    assert "0001" in rgb["intrinsics_by_stem"]
    assert "depth_frames" not in rgb and "objects" not in rgb

    gt = ad.load_ground_truth()
    assert gt["evaluation_only"] is True
    assert gt["coordinate_frame"] == "walk2world_y_up_meters"
    assert len(gt["camera_poses"]) == 1
    assert len(gt["depth_frames"]) == 1
    obj = gt["objects"][0]
    assert obj["category"] == "bed"
    assert obj["center_xyz"] == [1.0, 0.3, -2.0]  # Z-up -> Y-up: (x, z, -y)
    assert obj["size_whd"] == [1.6, 0.6, 2.0]     # (dx, dz, dy)


def test_structured3d_adapter_converts_mm_z_up_to_meters_y_up(tmp_path: Path):
    scene = tmp_path / "scene_00001"
    scene.mkdir()
    (scene / "rgb_rawlight.png").write_bytes(b"fake_rgb")
    ann = {
        "junctions": [
            {"ID": 0, "coordinate": [0, 0, 0]},
            {"ID": 1, "coordinate": [4000, 0, 0]},
            {"ID": 2, "coordinate": [4000, 3000, 0]},
            {"ID": 3, "coordinate": [0, 3000, 0]},
            {"ID": 4, "coordinate": [0, 0, 2700]},
            {"ID": 5, "coordinate": [4000, 0, 2700]},
            {"ID": 6, "coordinate": [1000, 0, 0]},
            {"ID": 7, "coordinate": [1900, 0, 0]},
            {"ID": 8, "coordinate": [1900, 0, 2100]},
            {"ID": 9, "coordinate": [1000, 0, 2100]},
        ],
        "lines": [
            {"ID": 0, "point": [0, 1]}, {"ID": 1, "point": [1, 2]},
            {"ID": 2, "point": [2, 3]}, {"ID": 3, "point": [3, 0]},
            {"ID": 4, "point": [4, 5]},
            {"ID": 5, "point": [6, 7]}, {"ID": 6, "point": [7, 8]}, {"ID": 7, "point": [8, 9]},
        ],
        "planes": [
            {"ID": 10, "line": [0, 1, 2, 3]},
            {"ID": 11, "line": [4]},
            {"ID": 12, "line": [5, 6, 7]},
        ],
        "semantics": [
            {"ID": 1, "type": "floor", "planeID": [10]},
            {"ID": 2, "type": "ceiling", "planeID": [11]},
            {"ID": 3, "type": "door", "planeID": [12]},
        ],
    }
    (scene / "annotation_3d.json").write_text(json.dumps(ann), encoding="utf-8")

    ad = Structured3DAdapter(scene)
    assert len(ad.load_rgb_inputs_only()["rgb_frames"]) == 1
    gt = ad.load_ground_truth()
    assert gt["room"]["length_m"] == pytest.approx(4.0)
    assert gt["room"]["width_m"] == pytest.approx(3.0)
    assert gt["room"]["area_m2"] == pytest.approx(12.0)
    assert gt["room"]["ceiling_height_m"] == pytest.approx(2.7)
    assert len(gt["openings"]) == 1
    assert gt["openings"][0]["type"] == "door"
    assert gt["openings"][0]["width_m"] == pytest.approx(0.9)
    assert gt["openings"][0]["height_m"] == pytest.approx(2.1)


def test_pipeline_eval_record_requires_explicit_kind():
    m = json.loads(SAMPLE.read_text(encoding="utf-8"))
    with pytest.raises(ValueError, match="Explicit evaluation_kind"):
        build_pipeline_eval_record(manifest=m, evaluation_kind="unspecified", dataset_split="synthetic")
    rec = build_pipeline_eval_record(
        manifest=m,
        evaluation_kind="cached_prediction",
        dataset_split="regression",
        source_revision="abc123",
        model_versions={"vggt": "1B"},
    )
    assert rec["ground_truth_isolated_from_reconstruction"] is True
    assert rec["evaluation_kind"] == "cached_prediction"

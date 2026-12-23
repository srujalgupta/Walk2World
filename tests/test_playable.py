import json
from pathlib import Path

import numpy as np
import pytest
from shapely.geometry import Point

from src.playable import footprint, prepare_playable
from src.room_builder import build_scene_from_manifest


def sample():
    return json.loads(Path("schemas/sample_manifest.json").read_text())


def test_gameplay_contract_rejects_stale_colliders_and_impossible_spawn():
    from src.manifest_validation import inspect_manifest
    m = prepare_playable(sample())
    g = m["gameplay"]
    assert inspect_manifest(m).valid
    box = next(c for c in g["colliders"] if c["kind"] == "box")
    size = box.pop("size")
    assert not inspect_manifest(m).valid
    box["size"] = size
    g["colliders"][0] = box.copy()
    g["radius_m"] = 1.25
    g["spawn_xyz"] = [100,0,0]
    codes = {e.code for e in inspect_manifest(m).errors}
    assert {"spawn","collider","capsule"} <= codes


def test_playable_enclosure_and_safe_spawn():
    source = sample()
    scene = prepare_playable(source)
    assert "gameplay" not in source
    mesh = build_scene_from_manifest(scene)
    assert {"Window_01", "Window_01_frame", "Window_01_glass", "Ceiling"} <= set(mesh.graph.nodes)
    assert mesh.geometry["Ceiling_Mesh"].bounds[0,1] == pytest.approx(scene["ceiling_height_m"])
    g = scene["gameplay"]
    x, y, z = g["spawn_xyz"]
    assert y > 0
    assert all(footprint(p).distance(Point(x,z)) > g["radius_m"] for p in scene["props"])
    assert all(c["kind"] == "mesh" for c in g["colliders"] if c["entity_id"].startswith("Wall"))
    assert next(c for c in g["colliders"] if c["entity_id"] == "Door_01")["center"][0] == .45
    assert scene["walls"][0]["openings"][0]["hinge_source"] == "estimated"


def test_right_hinge_and_archway():
    m = sample()
    door = m["walls"][0]["openings"][0]
    door["hinge_side"] = "right"
    tf, _ = build_scene_from_manifest(prepare_playable(m)).graph["Door_01"]
    assert np.allclose(tf[:3, 3], [-.8, 0, 1.85])
    assert np.allclose(tf[:3, 0], [-1,0,0])
    door["type"] = "archway"
    m["ceiling"] = {"enabled": False}
    result = prepare_playable(m)
    assert {"Door_01", "Ceiling"}.isdisjoint(build_scene_from_manifest(result).graph.nodes)
    assert not any(c["entity_id"] == "Door_01" for c in result["gameplay"]["colliders"])


def test_spawn_rejects_completely_blocked_room():
    m = sample()
    m["props"][0]["size_whd"] = [20, 1, 20]
    with pytest.raises(ValueError, match="safe player spawn"):
        prepare_playable(m)


def test_raised_prop_support_and_invalid_hinge():
    m = sample()
    m["props"].append(dict(id="Lamp", category="lamp", size_whd=[.1,.2,.1],
                           elevation_m=.64, center_xyz=[.95,.74,-.75]))
    assert prepare_playable(m)["props"][-1]["supported_by"] == "Bed_01"
    m["walls"][0]["openings"][0]["hinge_side"] = "unknown"
    with pytest.raises(ValueError, match="hinge_side"):
        prepare_playable(m)

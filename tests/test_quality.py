import json
from pathlib import Path

from src.validation.quality import assess, check_export
from src.playable import prepare_playable
from src.room_builder import build_scene_from_manifest


def sample():
    return json.loads(Path("schemas/sample_manifest.json").read_text())


def test_quality_distinguishes_geometry_warnings_and_fatal_data():
    m = sample()
    p = m["props"][0]
    m["props"].append(dict(p,id="other"))
    m["props"].append(dict(p,id="float",elevation_m=1.7,center_xyz=[5,2,0]))
    r = assess(m)
    assert not r["critical_errors"]
    assert {"possible_duplicate","outside_floor","support_unverified"} <= {a["code"] for a in r["warnings"]}
    assert r["physical_ground_truth"] is None and r["opening_evidence"] is None
    m["floor"]["polygon_xz"] = []
    assert assess(m)["critical_errors"]


def test_glb_hinge_wall_and_prop_audit(tmp_path):
    m = prepare_playable(sample())
    path = tmp_path/"scene.glb"
    build_scene_from_manifest(m).export(path)
    r = check_export(m,path)
    assert not any(r[k] for k in ("missing","collider_or_pivot_mismatch","obstructed_wall_samples"))
    m["walls"][0]["openings"][0]["hinge_side"]="right"
    m["props"][0]["yaw_deg"]=33
    assert set(check_export(m,path)["collider_or_pivot_mismatch"]) == {"Door_01",m["props"][0]["id"]}


def test_door_scale_needs_review_if_all_doors_were_rejected():
    m = sample()
    m["calibration_source"]="door_height_2.05m"
    def warnings():
        return {w["code"] for w in assess(m)["warnings"]}
    assert "door_scale_without_door" not in warnings()
    for wall in m["walls"]:
        wall["openings"]=[o for o in wall.get("openings",[]) if o["type"]!="door"]
    assert "door_scale_without_door" in warnings()
    m["calibration_source"]="multi_cue_scale"
    assert "door_scale_without_door" not in warnings()

import json
from pathlib import Path

import pytest

from src.opening_diagnostics import OpeningTrace, add_reviewed_openings
from src.scene_reconstructor import (apply_target_room_dimensions, filter_frame_detections,
                                     normalize_label, reconstruct_scene)


def sample():
    return json.loads(Path("schemas/sample_manifest.json").read_text())


def test_partial_window_collision_and_transom():
    from src.scene_reconstructor import _merge_1d_openings
    door = dict(type="door",offset_m=.5,width_m=.9,sill_m=0,height_m=2)
    window = dict(type="window",offset_m=1.35,width_m=1,sill_m=1,height_m=.8)
    assert _merge_1d_openings([door,window]) == [door]
    transom = dict(window,offset_m=.5,sill_m=2,height_m=.3)
    assert _merge_1d_openings([door,transom]) == [door,transom]
    assert len(_merge_1d_openings([window,transom])) == 2


@pytest.mark.parametrize("raw,expected", [
    ("open door", "door"), ("closed door", "door"), ("sliding door", "door"),
    ("doorway", "door"), ("cabinet door", "cabinet"), ("mirror door", "mirror")])
def test_labels(raw, expected):
    assert normalize_label(raw) == expected


@pytest.mark.parametrize("blocker,reason", [("mirror","mirror"),("cabinet","storage_overlap")])
def test_false_positive_reasons(blocker, reason):
    items = [dict(label=blocker, score=.8, box_xyxy=[0,0,100,100]),
             dict(label="door", score=.5, box_xyxy=[10,10,90,90])]
    rejected = {}
    filter_frame_detections(items,(100,100),reject=rejected.__setitem__)
    assert rejected[1] == reason


def test_resize_does_not_relocate_trimmed_door():
    m = sample()
    door = m["walls"][0]["openings"].pop()
    m["walls"][1]["openings"] = [dict(door,offset_m=.1)]
    m["props"] = []
    apply_target_room_dimensions(m,target_length_m=2.2)
    assert not m["walls"][0]["openings"]
    assert m["reconstruction_meta"]["trimmed_openings"][0]["wall_id"] == "Wall_East"


def test_reviewed_narrow_passage_and_multiple_doors():
    m = sample()
    edits = {"room_id":m["room_id"], "add":[
        {"wall_id":"Wall_North","opening":dict(id="Passage",type="archway",width_m=.52,height_m=2,offset_m=1.6)},
        {"wall_id":"Wall_North","opening":dict(id="Sliding",type="door",mechanism="sliding",
                                              width_m=.9,height_m=2,offset_m=2.5)}]}
    out = add_reviewed_openings(m,edits)
    assert len(out["walls"][0]["openings"]) == 3
    assert len(m["walls"][0]["openings"]) == 1
    edits["add"][0]["opening"].update(offset_m=.6,type="window")
    with pytest.raises(ValueError,match="overlap"):
        add_reviewed_openings(m,edits)


def test_reviewed_door_rebuilds_playable_colliders():
    from src.playable import prepare_playable
    m = prepare_playable(sample(), radius=.22)
    edited = add_reviewed_openings(m, {"room_id":m["room_id"],"add":[
        {"wall_id":"Wall_North","opening":dict(id="Added",type="door",width_m=.8,height_m=2,offset_m=2.5)}]})
    assert edited["gameplay"]["radius_m"] == .22
    assert len(edited["gameplay"]["colliders"]) == len(m["gameplay"]["colliders"]) + 1


@pytest.mark.parametrize("room",["phase0","room_02"])
def test_local_cached_opening_trace(room, tmp_path):
    p = Path("outputs")/room
    if not (p/"vggt_out.npz").exists():
        pytest.skip("Requires local inference cache")
    trace = OpeningTrace()
    m = reconstruct_scene(p/"vggt_out.npz",p/"masks.npz",p/"detections.json",opening_trace=trace)
    ids = {o["id"] for w in m["walls"] for o in w["openings"]}
    assert ids == {r["opening_id"] for r in trace.rows.values() if r["status"]=="accepted"}
    assert all(r["reason"] or r["status"]=="accepted" for r in trace.rows.values())
    assert "_observations" not in json.dumps(m)
    trace.write(tmp_path,p)
    assert (tmp_path/"opening_debug_overlay.png").stat().st_size > 1000
    if room=="phase0":
        closeup = trace.rows["frame_000.jpg",1]
        assert closeup["supporting_frames"] == 1
        assert closeup["reason"]=="outside_wall_distance" and closeup["wall_distance_m"] > 3
        assert "narrow_projected_span" in trace.rows["frame_004.jpg",7]["reason"]
        assert trace.rows["frame_012.jpg",0]["stage"]=="wall_association"
    else:
        assert len(m["walls"]) == 6 and len(m["props"]) == 17
        assert ids == {"Door_01","Window_01"}

import json
from pathlib import Path

import pytest
from shapely.geometry import Polygon, Point, LineString

from src.validation.playability import analyse, footprint, route


def room():
    m = json.loads(Path("schemas/sample_manifest.json").read_text())
    m["props"] = []
    return m


def obstacle(y=0, yaw=0):
    return dict(id="divider",category="cabinet",center_xyz=[0,y+.2,0],size_whd=[.25,.4,3.7],
                elevation_m=y,yaw_deg=yaw)


def test_height_rotation_and_margin(tmp_path):
    m = room()
    m["props"] = [obstacle()]
    a = analyse(m,out=tmp_path)
    assert a["states"]["closed"]["isolated_m2"] > 0
    assert (tmp_path/"walkability_debug.png").is_file()
    m["props"] = [obstacle(1.9)]
    assert analyse(m)["states"]["closed"]["isolated_m2"] == 0
    assert analyse(m,height=2)["states"]["closed"]["isolated_m2"] > 0
    assert footprint(obstacle(yaw=90)).bounds[2] == pytest.approx(1.85)
    assert analyse(m,height=3)["spawn_xz"] is None
    with pytest.raises(ValueError):
        analyse(m,margin=-.1)


@pytest.mark.parametrize("mechanism", ["hinged","sliding"])
def test_door_thresholds_and_interaction(mechanism):
    m = room()
    door = m["walls"][0]["openings"][0]
    door["mechanism"] = mechanism
    data = analyse(m)["doors"]["Door_01"]
    assert data["closed"]["reachable_threshold_m"] == 0
    assert data["open"]["reachable_threshold_m"] > 0
    assert data["interaction_xz"] and data["operate_then_pass"]
    door.update(initial_state="open",locked=True)
    data = analyse(m)["doors"]["Door_01"]
    assert data["initial"]["path_xz"] and data["interaction_xz"] is None
    door["height_m"] = 1.4
    assert not analyse(m)["doors"]["Door_01"]["open"]["path_xz"]


def test_blocked_entrance_and_narrow_passage():
    m = room()
    door = m["walls"][0]["openings"][0]
    door.update(type="archway", width_m=.5)
    assert not analyse(m)["doors"]["Door_01"]["open"]["path_xz"]
    assert analyse(m,radius=.18)["doors"]["Door_01"]["open"]["path_xz"]
    m["props"]=[dict(obstacle(),center_xyz=[-1.4,.4,1.6],size_whd=[1,.8,.5])]
    assert not analyse(m,radius=.18)["doors"]["Door_01"]["open"]["path_xz"]


def test_route_avoids_obstacle():
    shape = Polygon([(0,0),(5,0),(5,4),(0,4)],holes=[[(2,1),(3,1),(3,3),(2,3)]])
    path = route(shape,Point(1,2),Point(4,2))
    assert len(path)>2 and shape.covers(LineString(path))


@pytest.mark.parametrize("mechanism", ["hinged", "sliding"])
def test_partially_open_door_state_and_mid_swing_collision(mechanism):
    m = room()
    door = m["walls"][0]["openings"][0]
    door["mechanism"] = mechanism
    report = analyse(m)
    assert "partially_open" in report["states"]
    assert "partially_open" in report["doors"]["Door_01"]
    assert report["doors"]["Door_01"]["partial_leaf_intersections"] == []

    if mechanism == "hinged":
        # Place a small prop right along the 45-degree mid-swing arc (centroid ~ [-1.38, 1.53])
        m["props"] = [dict(obstacle(), id="Box", center_xyz=[-1.38, 0.5, 1.53], size_whd=[0.25, 1.0, 0.25])]
        hit = analyse(m)["doors"]["Door_01"]
        assert "Box" in hit["partial_leaf_intersections"]
        assert "Box" in hit["sweep_intersections"]

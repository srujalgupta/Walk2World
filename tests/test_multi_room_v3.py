"""Synthetic regression suite for Experimental Engine V3.0 multi-room reconstruction."""
from __future__ import annotations

import math

import numpy as np

from src.multi_room import (
    BuildingManifest,
    align_overlapping_windows_sim3,
    associate_shared_doorways,
    detect_room_revisits,
    estimate_trajectory_segments,
    export_house_bundle,
)


def _room(rid: str, w: float, d: float, door_wall: str = "east", door_off: float = 1.0) -> dict:
    walls = [
        {"id": "W0", "start_xz": [0.0, 0.0], "end_xz": [w, 0.0], "openings": []},
        {"id": "W1", "start_xz": [w, 0.0], "end_xz": [w, d], "openings": []},
        {"id": "W2", "start_xz": [w, d], "end_xz": [0.0, d], "openings": []},
        {"id": "W3", "start_xz": [0.0, d], "end_xz": [0.0, 0.0], "openings": []},
    ]
    idx = {"north": 0, "east": 1, "south": 2, "west": 3}[door_wall]
    walls[idx]["openings"].append({"id": f"{rid}_D1", "type": "door", "offset_m": door_off, "width_m": 0.85, "height_m": 2.05})
    return {
        "room_id": rid,
        "ceiling_height_m": 2.7,
        "floor": {"polygon_xz": [[0.0, 0.0], [w, 0.0], [w, d], [0.0, d]]},
        "walls": walls,
        "props": [{"id": "P1", "category": "bed", "center_xyz": [w * 0.5, 0.3, d * 0.5], "size_whd": [1.4, 0.6, 1.8], "yaw_deg": 0.0}],
    }


def test_sim3_overlapping_window_alignment_exact():
    rng = np.random.default_rng(11)
    src = rng.uniform(-2.0, 2.0, size=(30, 3))
    ang = math.radians(27.0)
    R_true = np.array([[math.cos(ang), 0.0, math.sin(ang)], [0.0, 1.0, 0.0], [-math.sin(ang), 0.0, math.cos(ang)]])
    s_true = 1.42
    t_true = np.array([3.1, -0.25, -1.8])
    dst = s_true * (src @ R_true.T) + t_true
    res = align_overlapping_windows_sim3(src, dst)
    assert abs(res["scale"] - s_true) < 1e-4
    assert res["rmse_m"] < 1e-4
    assert abs(res["det_r"] - 1.0) < 1e-5


def test_trajectory_cuts_and_drift_detection():
    # Continuous walk with one abrupt cut at frame 5 and one drift jump at frame 8
    traj = [
        [0.0, 1.5, 0.0], [0.2, 1.5, 0.0], [0.4, 1.5, 0.0], [0.6, 1.5, 0.0], [0.8, 1.5, 0.0],
        [4.0, 1.5, 0.0],  # abrupt cut (+3.2 m)
        [4.2, 1.5, 0.0], [4.4, 1.5, 0.0], [5.4, 1.5, 0.0],  # drift spike (+1.0 m)
        [5.6, 1.5, 0.0],
    ]
    res = estimate_trajectory_segments(traj)
    assert res["is_continuous"] is False
    assert len(res["cuts"]) == 1 and res["cuts"][0]["frame_idx"] == 5
    assert len(res["segments"]) == 2
    assert len(res["drift_warnings"]) == 1 and res["drift_warnings"][0]["frame_idx"] == 8


def test_room_revisits_prevent_duplicate_rooms():
    rooms = {
        "living": [[0, 0], [4, 0], [4, 4], [0, 4]],
        "hall": [[4, 1], [7, 1], [7, 3], [4, 3]],
        "bed1": [[7, 0], [11, 0], [11, 4], [7, 4]],
    }
    traj = [[1, 1.5, 2], [3, 1.5, 2], [5, 1.5, 2], [8, 1.5, 2], [5, 1.5, 2], [2, 1.5, 2]]
    revs = detect_room_revisits(traj, rooms)
    assert [(r["frame_idx"], r["room_id"]) for r in revs] == [(4, "hall"), (5, "living")]


def test_shared_doorway_association_and_house_bundle():
    doors_a = [{"door_id": "A_D1", "center_xz": [4.0, 1.5], "normal_xz": [1.0, 0.0], "width_m": 0.85}]
    doors_b = [
        {"door_id": "B_D1", "center_xz": [4.12, 1.48], "normal_xz": [-1.0, 0.0], "width_m": 0.87},
        {"door_id": "B_D2", "center_xz": [8.0, 3.0], "normal_xz": [0.0, 1.0], "width_m": 0.85},
    ]
    matched = associate_shared_doorways(doors_a, doors_b)
    assert len(matched) == 1
    assert matched[0]["door_a_id"] == "A_D1" and matched[0]["door_b_id"] == "B_D1"
    assert matched[0]["status"] == "confirmed_shared_doorway"

    b = BuildingManifest("ext_house_sim", 3.9)
    b.add_room(_room("living", 4.0, 4.0, "east", 1.0), offset_xz=(0.0, 0.0), room_type="living_room")
    b.add_room(_room("hall", 2.0, 4.0, "west", 1.0), offset_xz=(4.0, 0.0), room_type="hallway")
    b.connect_rooms("living", "hall", door_id="living_D1", width_m=0.85)
    b.register_unconnected_door("hall", "hall_ext", destination="exterior")
    bundle = export_house_bundle(b)
    assert bundle["experimental"] is True
    assert bundle["room_count"] == 2
    assert len(bundle["shared_walls_deduplicated"]) == 1
    assert len(bundle["walls"]) == 7  # 8 walls - 1 deduplicated shared wall!
    assert len(bundle["unity_hierarchy"]["groups"]) == 2

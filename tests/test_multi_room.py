"""Synthetic two-room building graph & doorway transition tests (Phase 13)."""
from __future__ import annotations

import json
from pathlib import Path

from src.multi_room import BuildingManifest

SAMPLE = Path("schemas/sample_manifest.json")


def test_two_room_building_graph_and_doorway_transition():
    base_a = json.loads(SAMPLE.read_text(encoding="utf-8"))
    base_b = json.loads(SAMPLE.read_text(encoding="utf-8"))
    base_b["room_id"] = "adjacent_hallway_01"

    bldg = BuildingManifest(building_id="synthetic_apartment_01", scale_meters_per_unit=1.0)
    bldg.add_room(base_a, offset_xz=(0.0, 0.0), room_type="bedroom")
    bldg.add_room(base_b, offset_xz=(4.2, 0.0), room_type="hallway")
    bldg.connect_rooms(base_a["room_id"], base_b["room_id"], door_id="Door_Connect_01", width_m=0.90)

    adj = bldg.adjacency_graph()
    assert adj[base_a["room_id"]] == [base_b["room_id"]]
    assert adj[base_b["room_id"]] == [base_a["room_id"]]

    # Camera trajectory walking from room A across doorway into room B
    cams = [
        [0.0, 1.5, 0.0],
        [1.2, 1.5, 0.0],
        [3.5, 1.5, 0.0],  # inside room B
        [4.8, 1.5, 0.0],
    ]
    trans = bldg.detect_room_transitions(cams)
    assert len(trans) == 1
    assert trans[0].frame_idx == 2
    assert trans[0].from_room_id == base_a["room_id"]
    assert trans[0].to_room_id == base_b["room_id"]
    assert trans[0].confidence == 0.90

    doc = bldg.to_dict()
    assert doc["room_count"] == 2
    assert doc["total_area_m2"] > 20.0

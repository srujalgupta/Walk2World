"""Regression tests ensuring misleading alignment status claims cannot recur (Alpha 3 M1)."""
from __future__ import annotations

from pathlib import Path

from src.evaluation.multi_room_suite import _make_rect_room
from src.house_pipeline import run_house_pipeline
from src.pose_graph import compose_sim3, identity_sim3, invert_sim3


def test_direct_fixture_poses_never_report_global_alignment_complete(tmp_path: Path):
    rooms = [
        _make_rect_room("r1", 3.5, 3.5, offset_xz=(0, 0), doors=[("east", 1.2, 0.9)]),
        _make_rect_room("r2", 3.5, 3.5, offset_xz=(3.5, 0), doors=[("west", 1.4, 0.9)]),
    ]
    res = run_house_pipeline("fixture_only", rooms, tmp_path / "fix", export_glb=False)
    pg = res["telemetry"]["pose_graph"]
    assert pg["status"] == "direct_fixture_poses"
    assert pg["alignment_mode"] == "direct_fixture_poses"
    assert pg["direct_fixture_poses_used"] is True
    assert pg["automatic_alignment_complete"] is False
    assert pg["global_alignment_complete"] is False
    assert pg["all_components_anchored"] is False
    assert pg["fixture_layout_valid"] is True
    assert len(pg["components"]) == 2
    assert pg["disconnected_nodes"] == ["r2"]


def test_automatic_pose_graph_reports_complete_only_when_connected(tmp_path: Path):
    rooms = [
        _make_rect_room("w0", 3.5, 3.5, offset_xz=(0, 0)),
        _make_rect_room("w1", 3.5, 3.5, offset_xz=(3.5, 0)),
        _make_rect_room("w2", 3.5, 3.5, offset_xz=(7.0, 0)),
    ]
    t1 = {"scale": 1.0, "rotation_3x3": [[1, 0, 0], [0, 1, 0], [0, 0, 1]], "translation_xyz": [3.5, 0.0, 0.0]}
    rel_01 = compose_sim3(invert_sim3(t1), identity_sim3())
    # Only w0->w1 connected; w2 missing -> MUST NOT claim complete!
    res_part = run_house_pipeline(
        "partial_pg", rooms, tmp_path / "part", export_glb=False,
        pose_edges=[{"from_node": "w0", "to_node": "w1", "rel_ab": rel_01, "edge_type": "shared_frame"}],
    )
    assert res_part["telemetry"]["automatic_alignment_complete"] is False
    assert res_part["telemetry"]["all_components_anchored"] is False
    assert res_part["telemetry"]["pose_graph"]["disconnected_nodes"] == ["w2"]

    # Connect w1->w2 -> all 3 anchored & converged -> complete!
    t2 = {"scale": 1.0, "rotation_3x3": [[1, 0, 0], [0, 1, 0], [0, 0, 1]], "translation_xyz": [7.0, 0.0, 0.0]}
    rel_12 = compose_sim3(invert_sim3(t2), t1)
    res_full = run_house_pipeline(
        "full_pg", rooms, tmp_path / "full", export_glb=False,
        pose_edges=[
            {"from_node": "w0", "to_node": "w1", "rel_ab": rel_01, "edge_type": "shared_frame"},
            {"from_node": "w1", "to_node": "w2", "rel_ab": rel_12, "edge_type": "shared_frame"},
        ],
    )
    assert res_full["telemetry"]["alignment_mode"] == "automatic_pose_graph"
    assert res_full["telemetry"]["direct_fixture_poses_used"] is False
    assert res_full["telemetry"]["automatic_alignment_complete"] is True
    assert res_full["telemetry"]["all_components_anchored"] is True

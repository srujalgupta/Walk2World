"""Isolation tests for the reusable multi-project workspace manager."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.project_workspace import create_project, list_projects, load_project, resolve_project_file, update_project


def test_projects_are_isolated_and_require_no_hardcoded_names(tmp_path: Path):
    v1 = tmp_path / "office_tour.mp4"
    v1.write_bytes(b"fake_video_1")
    p1 = create_project(tmp_path / "ws", "Downtown Office Floor 3", video_path=v1)
    p2 = create_project(tmp_path / "ws", "Beach Cottage Kitchen", mode="mode_b_assisted")

    assert p1["project_id"] != p2["project_id"]
    listed = list_projects(tmp_path / "ws")
    assert len(listed) == 2

    loaded, _ = load_project(tmp_path / "ws", p1["project_id"])
    assert loaded["video_relpath"] == "input/office_tour.mp4"

    updated = update_project(tmp_path / "ws", p1["project_id"], stage="preflight_passed", capture_preflight={"ok": True})
    assert updated["stage"] == "preflight_passed"

    # Cross-project path traversal must be rejected
    with pytest.raises(ValueError):
        resolve_project_file(tmp_path / "ws", p1["project_id"], f"../{p2['project_id']}/project.json")
    with pytest.raises(ValueError):
        load_project(tmp_path / "ws", "../escape")

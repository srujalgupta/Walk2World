import json
from pathlib import Path

import pytest

from src.artifact_io import atomic_json
from src.pipeline_runner import RunJournal


def test_transient_windows_reader_lock_does_not_discard_journal(tmp_path, monkeypatch):
    import os
    replace = os.replace
    target = tmp_path/"run_manifest.json"
    atomic_json(target, {"value": 1})
    calls = []
    def busy(src, dest):
        calls.append(dest)
        if len(calls)==1:
            assert json.loads(target.read_text()) == {"value":1}
            error = PermissionError("locked")
            error.winerror = 5
            raise error
        replace(src,dest)
    monkeypatch.setattr(os,"replace",busy)
    atomic_json(target,{"value":2})
    assert len(calls)==2 and json.loads(target.read_text())=={"value":2}


def test_saved_project_resume_preserves_edits_and_validates_capture(tmp_path):
    from src.pipeline_runner import run_project
    from src.artifact_io import file_digest
    source = tmp_path / "source"
    scene = json.loads(Path("schemas/sample_manifest.json").read_text())
    scene["props"] = []
    scene["realistic_textures"] = {"floor": {"albedo": "edited.png"}}
    atomic_json(source / "scene_manifest.json", scene)
    from PIL import Image
    Image.new("RGB", (16, 16), "lime").save(source / "edited.png")
    before = file_digest(source / "scene_manifest.json")
    result, run = run_project(source)
    assert file_digest(run / "edited.png") == file_digest(source / "edited.png")
    assert run_project(source, resume=run)[0] == result
    log = json.loads((run / "run_manifest.json").read_text())
    assert all(s["resume_hits"] == 1 for s in log["stages"].values())
    result["room_id"] = "edited"
    atomic_json(run / "scene_manifest.json", result)
    with pytest.raises(ValueError, match="edited"):
        run_project(source, resume=run)
    assert before == file_digest(source / "scene_manifest.json")
    atomic_json(source / "keyframes/keyframes_meta.json", {"input_sha256": "wrong"})
    with pytest.raises(ValueError, match="Video differs"):
        run_project(source, video=source / "edited.png")
    atomic_json(source / "inference_manifest.json", {"artifacts": {}})
    with pytest.raises(ValueError, match="Incomplete inference"):
        run_project(source)


def test_studio_manifest_uses_source_assets_and_tracks_edit_hash(tmp_path):
    from src.pipeline_runner import run_project
    source = tmp_path / "capture"
    scene = json.loads(Path("schemas/sample_manifest.json").read_text())
    scene["props"] = scene["props"][:1]
    atomic_json(source / "scene_manifest.json", scene)
    scene["studio"] = {"version": 1, "hidden": []}
    scene["props"][0]["yaw_deg"] = 45
    edited = tmp_path / "edit.json"
    atomic_json(edited, scene)
    result, run = run_project(source, studio_manifest=edited)
    assert result["props"][0]["yaw_deg"] == 45
    assert json.loads((source / "scene_manifest.json").read_text())["props"][0]["yaw_deg"] == 0
    assert run_project(source, studio_manifest=edited, resume=run)[0] == result
    scene["props"][0]["yaw_deg"] = 50
    atomic_json(edited, scene)
    with pytest.raises(ValueError, match="changed"):
        run_project(source, studio_manifest=edited, resume=run)
    with pytest.raises(ValueError, match="discard"):
        run_project(source, studio_manifest=edited, reconstruct=True)
    scene["room_id"] = "wrong"
    atomic_json(edited, scene)
    with pytest.raises(ValueError, match="match"):
        run_project(source, studio_manifest=edited)


def test_stage_resume_checks_artifacts_and_configuration(tmp_path):
    journal = RunJournal(tmp_path, {"input": "a"})
    called = []
    def action():
        called.append(1)
        (tmp_path / "asset.bin").write_bytes(b"correct")
        return {"ok": True}
    artifacts = lambda _: [tmp_path / "asset.bin"]
    journal.stage("mesh", {"upstream": "one"}, action, artifacts)
    resumed = RunJournal(tmp_path, {"input": "a"}, resume=True)
    assert resumed.stage("mesh", {"upstream": "one"}, action, artifacts) == {"ok": True}
    assert len(called) == 1
    (tmp_path / "asset.bin").write_bytes(b"corrupt")
    resumed.stage("mesh", {"upstream": "one"}, action, artifacts)
    assert len(called) == 2
    resumed.stage("mesh", {"upstream": "two"}, action, artifacts)
    assert len(called) == 3
    with pytest.raises(ValueError, match="changed"):
        RunJournal(tmp_path, {"input": "different"}, resume=True)


def test_failed_stage_is_recorded_and_retryable(tmp_path):
    journal = RunJournal(tmp_path, {})
    def fail():
        raise RuntimeError("deliberate interruption")
    with pytest.raises(RuntimeError):
        journal.stage("geometry", {}, fail, lambda _: [])
    saved = json.loads((tmp_path / "run_manifest.json").read_text())
    assert saved["status"] == "failed" and saved["stages"]["geometry"]["status"] == "failed"
    assert journal.stage("geometry", {}, lambda: {"valid": True}, lambda _: []) == {"valid": True}


def test_no_checkpoint_is_accepted_with_missing_declared_output(tmp_path):
    journal = RunJournal(tmp_path, {})
    with pytest.raises(ValueError, match="declared artifacts"):
        journal.stage("export", {}, lambda: {}, lambda _: [tmp_path / "missing.glb"])
    assert journal.data["stages"]["export"]["status"] == "failed"


def test_new_run_never_reuses_nonempty_directory(tmp_path):
    atomic_json(tmp_path / "precious.json", {"preserve": True})
    with pytest.raises(ValueError, match="empty"):
        RunJournal(tmp_path, {})
    assert json.loads((tmp_path / "precious.json").read_text()) == {"preserve": True}

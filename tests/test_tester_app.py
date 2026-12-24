"""Unit tests for the portable single-screen tester app (CPU-only, no weights/GPU needed)."""
from __future__ import annotations

import json
from pathlib import Path
import zipfile

import cv2
import numpy as np
import pytest

from tools import tester_app


def _make_synthetic_video(path: Path, *, frames: int = 120, fps: float = 10.0, size: tuple[int, int] = (320, 240)) -> Path:
    """Create a sharp, textured synthetic MP4 long enough to pass default preflight checks."""
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, fps, size)
    assert writer.isOpened()
    rng = np.random.default_rng(42)
    try:
        for i in range(frames):
            img = np.full((size[1], size[0], 3), 120, dtype=np.uint8)
            x = int(20 + (i * 2) % 180)
            y = int(20 + (i % 100))
            cv2.rectangle(img, (x, y), (x + 80, y + 60), (235, 235, 235), 3)
            cv2.rectangle(img, (10, 10), (size[0] - 10, size[1] - 10), (30, 30, 30), 2)
            cv2.putText(img, f"F{i}", (30, 120), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 200, 100), 2)
            noise = rng.integers(0, 40, size=(size[1], size[0], 1), dtype=np.uint8)
            img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
            writer.write(img)
    finally:
        writer.release()
    return path


def test_validate_upload_and_room_id(tmp_path: Path):
    good = tmp_path / "My Living Room (v2).mp4"
    good.write_bytes(b"0" * 128)
    resolved, room_id = tester_app.validate_upload(good, max_video_mb=1)
    assert resolved == good.resolve()
    assert room_id == "My_Living_Room_v2"

    bad_ext = tmp_path / "notes.txt"
    bad_ext.write_text("hi", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported video format"):
        tester_app.validate_upload(bad_ext)

    empty = tmp_path / "empty.mp4"
    empty.write_bytes(b"")
    with pytest.raises(ValueError, match="empty"):
        tester_app.validate_upload(empty)

    with pytest.raises(ValueError, match="too large"):
        tester_app.validate_upload(good, max_video_mb=0)


def test_passcode_guard():
    tester_app.check_passcode("", "")
    tester_app.check_passcode("secret", "secret")
    with pytest.raises(PermissionError):
        tester_app.check_passcode("wrong", "secret")


def test_process_video_preflight_only_and_zip(tmp_path: Path):
    video = _make_synthetic_video(tmp_path / "demo_room.mp4")
    runs_dir = tmp_path / "runs"
    cfg = tester_app.TesterConfig(runs_dir=runs_dir, max_video_mb=50, keep_runs=3, allow_downloads=False)

    bundle = tester_app.process_video(video, cfg=cfg, preset="light", preflight_only=True)
    assert bundle["error"] is None
    assert "Preflight passed" in bundle["summary_md"]
    assert any(cap.startswith("Keyframe:") for _, cap in bundle["gallery"])

    # Raw uploaded copy must be deleted after the run finishes.
    run_dir = Path(bundle["run_dir"])
    assert not (run_dir / "demo_room.mp4").exists()

    # Save a bug report and rebuild ZIP; confirm report and logs are bundled.
    bug_path = tester_app.save_bug_report(run_dir, tester_app.BUG_CATEGORIES[0], "Door missing near frame 0", reporter="Test")
    data = json.loads(bug_path.read_text(encoding="utf-8"))
    assert data["reporter"] == "Test"
    assert data["category"] == tester_app.BUG_CATEGORIES[0]

    zip_path = tester_app.build_result_zip(run_dir)
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
    assert "preflight_report.json" in names
    assert "tester_log.txt" in names
    assert f"bug_reports/{bug_path.name}" in names


def test_process_video_cpu_reports_gpu_needed(tmp_path: Path, monkeypatch):
    video = _make_synthetic_video(tmp_path / "cpu_room.mp4")
    cfg = tester_app.TesterConfig(runs_dir=tmp_path / "runs", allow_downloads=False)
    monkeypatch.setattr(tester_app, "detect_backend", lambda: "cpu")
    bundle = tester_app.process_video(video, cfg=cfg, preset="light", preflight_only=False)
    assert bundle["error"] and "No GPU detected" in bundle["error"]
    assert any(row[0] == "CRITICAL" for row in bundle["warnings"])


def test_collect_existing_run_and_prune(tmp_path: Path):
    export = tmp_path / "saved_room"
    export.mkdir()
    (export / "scene_manifest.json").write_text(json.dumps({
        "room_id": "saved_room",
        "floor": {"polygon_xz": [[0, 0], [5, 0], [5, 2.5], [0, 2.5]]},
        "walls": [
            {"id": "w1", "openings": [{"id": "d1", "type": "door"}, {"id": "win1", "type": "window"}]},
        ],
        "props": [{"id": "p1"}, {"id": "p2"}],
        "modes": {"realistic": "room_realistic.glb", "stylized": "room_stylized.glb", "greybox": "room_scene.glb"},
    }), encoding="utf-8")
    for fname in ("room_realistic.glb", "room_stylized.glb", "room_scene.glb"):
        (export / fname).write_bytes(b"glTF")
    (export / "scene_quality_report.json").write_text(json.dumps({
        "critical_errors": [],
        "warnings": [{"code": "TEST_WARN", "message": "Sample warning"}],
    }), encoding="utf-8")

    bundle = tester_app.collect_run_bundle(export, export_dir=export, backend="saved")
    assert "12.50 m²" in bundle["summary_md"]
    assert "1 doors | 1 windows | 2 props" in bundle["summary_md"]
    assert bundle["glbs"]["realistic"] == str((export / "room_realistic.glb").resolve())
    assert bundle["warnings"] == [["WARNING", "TEST_WARN", "Sample warning"]]

    zip_path = tester_app.build_result_zip(export, export_dir=export)
    with zipfile.ZipFile(zip_path) as zf:
        assert {"room_realistic.glb", "room_stylized.glb", "room_scene.glb", "scene_manifest.json", "scene_quality_report.json"}.issubset(zf.namelist())

    runs_root = tmp_path / "prune_root"
    runs_root.mkdir()
    for idx in range(4):
        d = runs_root / f"run_{idx}"
        d.mkdir()
    removed = tester_app.prune_old_runs(runs_root, keep_runs=2)
    assert len(removed) == 2
    assert len([p for p in runs_root.iterdir() if p.is_dir()]) == 2


def test_viewer_iframe_and_kpi_cards(tmp_path: Path):
    export = tmp_path / "room_ui"
    export.mkdir()
    (export / "scene_manifest.json").write_text(json.dumps({
        "room_id": "room_ui",
        "floor": {"polygon_xz": [[0, 0], [4, 0], [4, 3], [0, 3]]},
        "walls": [{"id": "w1", "openings": [{"id": "d1", "type": "door"}]}],
        "props": [{"id": "p1"}],
        "modes": {"realistic": "room_realistic.glb", "stylized": "room_stylized.glb", "greybox": "room_scene.glb"},
    }), encoding="utf-8")
    for fname in ("room_realistic.glb", "room_stylized.glb", "room_scene.glb"):
        (export / fname).write_bytes(b"glTF")

    bundle = tester_app.collect_run_bundle(export, export_dir=export, backend="cuda")
    cards = tester_app.render_kpi_cards(bundle)
    assert "12.00 m²" in cards
    assert "Complete" in cards

    iframe = tester_app.render_viewer_iframe(bundle, initial_mode="realistic")
    assert "<iframe" in iframe
    assert "allow=\"fullscreen\"" in iframe
    assert "Smart Walls" in iframe
    assert "room_realistic.glb" in iframe
    assert "w2w-viewer" not in iframe  # self-contained srcdoc needs no custom server route

    empty_iframe = tester_app.render_viewer_iframe(None)
    assert "Ready for a 3D room" in empty_iframe


def test_gradio_app_builder_optional():
    pytest.importorskip("gradio")
    demo = tester_app.build_gradio_app(tester_app.TesterConfig(allow_downloads=False))
    assert demo is not None

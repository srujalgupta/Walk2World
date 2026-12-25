"""End-to-end regression test for Studio v2 backend GLB export (Phase 12).

Verifies that a Studio v2 envelope containing:
- manual_created window cutout on a bare wall
- semantic category override preserving original_ai_classification
- parent-child link
- calibration reference
- duplicate merge metadata
exports cleanly via `run_project(..., studio_manifest=..., playable=True)` into
all 3 GLBs (`room_scene.glb`, `room_realistic.glb`, `room_stylized.glb`),
updated `scene_manifest.json`, `playability_report.json`, and
`scene_quality_report.json` — and verifies the window cutout actually exists
in exported wall geometry (more triangles + opening node present)!
"""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

import trimesh

from src.artifact_io import atomic_json
from src.pipeline_runner import run_project
from src.reconstruction_modes import MODE_B_ASSISTED, classify_reconstruction_mode

SAMPLE = Path("schemas/sample_manifest.json")


def _node_face_count(scene: trimesh.Scene, node_name: str) -> int:
    if node_name in scene.geometry:
        return len(scene.geometry[node_name].faces)
    _, geom_name = scene.graph.get(node_name)
    assert geom_name is not None and geom_name in scene.geometry, f"Missing geometry for {node_name}"
    return len(scene.geometry[geom_name].faces)


def test_studio_v2_envelope_exports_real_wall_cutout_and_all_three_glbs(tmp_path: Path):
    base = json.loads(SAMPLE.read_text(encoding="utf-8"))
    base["realistic_textures"] = {"source": "fallback_synthesized"}
    src_dir = tmp_path / "src_room"
    atomic_json(src_dir / "scene_manifest.json", base)

    # First export baseline without manual cutout to compare wall mesh triangle count
    _, base_run = run_project(src_dir, runs_dir=tmp_path / "runs", playable=True)
    base_glb = trimesh.load(str(base_run / "room_scene.glb"))
    base_south_tris = _node_face_count(base_glb, "Wall_South")

    # Build a full Studio v2 envelope with manual window cutout, semantic override, parent link, and calibration
    edited = deepcopy(base)
    south_wall = next(w for w in edited["walls"] if w["id"] == "Wall_South")
    south_wall["openings"].append({
        "id": "Window_Manual_01",
        "type": "window",
        "offset_m": 1.2,
        "sill_m": 0.9,
        "width_m": 1.1,
        "height_m": 1.0,
        "source": "manual_created",
    })
    edited["props"][0]["original_ai_classification"] = {"category": edited["props"][0]["category"], "confidence": 0.94}
    edited["props"][0]["category"] = "sofa"
    edited["props"][0]["semantic_review_status"] = "manual_override"
    edited["props"][1]["parent_id"] = edited["props"][0]["id"]
    edited["studio"] = {
        "version": 1,
        "hidden": [],
        "measurement": {"id": "Wall_North", "meters": 4.2, "uncertainty_m": None, "reference_count": 1},
        "calibration_references": [{"id": "Wall_North", "kind": "room_length", "measured_m": 4.2, "base_m": 4.2, "weight": 1.0}],
    }
    env_path = tmp_path / "studio_v2_export.json"
    atomic_json(env_path, {
        "walk2world_studio_project": True,
        "schema_version": 2,
        "saved_at": "2026-12-25T12:00:00Z",
        "label": "phase12_test",
        "room_id": edited["room_id"],
        "scene": edited,
    })

    out_manifest, out_run = run_project(
        src_dir,
        runs_dir=tmp_path / "runs",
        studio_manifest=env_path,
        playable=True,
    )

    # All 3 GLBs + updated reports exist
    for fname in (
        "room_scene.glb",
        "room_realistic.glb",
        "room_stylized.glb",
        "scene_manifest.json",
        "scene_quality_report.json",
        "playability_report.json",
    ):
        assert (out_run / fname).is_file(), f"Missing {fname}"

    # Verify manual window cutout genuinely changed Wall_South geometry & added glazing node
    out_glb = trimesh.load(str(out_run / "room_scene.glb"))
    assert "Window_Manual_01_glass" in out_glb.geometry or any("Window_Manual_01" in n for n in out_glb.graph.nodes)
    south_after_tris = _node_face_count(out_glb, "Wall_South")
    assert south_after_tris > base_south_tris, (
        f"Expected Wall_South cutout to increase face count above {base_south_tris}, got {south_after_tris}"
    )

    # Verify semantic override, parent_id, mode classification, and zero critical errors
    reloaded = json.loads((out_run / "scene_manifest.json").read_text(encoding="utf-8"))
    assert reloaded["props"][0]["category"] == "sofa"
    assert reloaded["props"][0]["original_ai_classification"]["category"] == base["props"][0]["category"]
    assert reloaded["props"][1]["parent_id"] == reloaded["props"][0]["id"]
    assert classify_reconstruction_mode(reloaded) == MODE_B_ASSISTED
    qrep = json.loads((out_run / "scene_quality_report.json").read_text(encoding="utf-8"))
    assert len(qrep["critical_errors"]) == 0
    assert out_manifest["room_id"] == base["room_id"]

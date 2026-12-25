"""Static CPU validation of the Unity 6 importer package (no Editor runtime claim)."""
from __future__ import annotations

import json
from pathlib import Path

UNITY = Path("unity")


def test_unity_package_metadata_and_asmdefs_are_valid_json():
    pkg = json.loads((UNITY / "package.json").read_text(encoding="utf-8"))
    assert pkg["name"] == "com.walk2world.importer"
    assert "version" in pkg
    assert "unity" in pkg

    asmdefs = list(UNITY.rglob("*.asmdef"))
    assert len(asmdefs) >= 4
    for path in asmdefs:
        data = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(data.get("name"), str) and data["name"]


def test_unity_expected_csharp_scripts_and_tests_present():
    required = [
        "Editor/Walk2WorldImporter.cs",
        "Runtime/DoorInteractable.cs",
        "Runtime/ImportedRoom.cs",
        "Runtime/PlayerController.cs",
        "Runtime/SceneManifestLoader.cs",
        "Tests/Editor/ImportTests.cs",
        "Tests/PlayMode/DoorTests.cs",
    ]
    for rel in required:
        p = UNITY / rel
        assert p.is_file(), f"Missing Unity file: {p}"
        text = p.read_text(encoding="utf-8")
        assert len(text) > 100
        assert "class " in text


def test_unity_manifest_loader_references_contract_fields():
    loader_src = (UNITY / "Runtime/SceneManifestLoader.cs").read_text(encoding="utf-8")
    for field in ("schema_version", "room_id", "walls", "openings", "gameplay", "colliders", "spawn_xyz", "modes"):
        assert field in loader_src

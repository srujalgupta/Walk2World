"""Reusable multi-project workspace manager for arbitrary houses/environments (Phase 13).

Zero bedroom-specific paths, names, room IDs, or saved configs are required.
Each project lives in an isolated directory with strict path containment so
multiple independent rooms/houses never leak data across projects.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
from typing import Any
import uuid

from src.artifact_io import atomic_json, project_path

WORKSPACE_SCHEMA = "walk2world_project_v1"
SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9_-]+")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _slugify(name: str) -> str:
    slug = SAFE_NAME_RE.sub("_", name.strip()).strip("_").lower()
    return slug[:32] or "project"


def create_project(
    workspaces_root: str | Path,
    name: str,
    *,
    mode: str = "mode_a_automatic",
    video_path: str | Path | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Create a fresh isolated project workspace for any unseen video."""
    if mode not in {"mode_a_automatic", "mode_b_assisted", "mode_c_precision"}:
        raise ValueError(f"Unsupported mode: {mode!r}")
    root = Path(workspaces_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    pid = f"{_slugify(name)}_{uuid.uuid4().hex[:8]}"
    pdir = root / pid
    for sub in ("input", "runs", "exports", "studio_saves"):
        (pdir / sub).mkdir(parents=True, exist_ok=True)

    copied_video: str | None = None
    if video_path is not None:
        src = Path(video_path)
        if not src.is_file():
            raise FileNotFoundError(f"Video not found: {src}")
        dst = pdir / "input" / src.name
        shutil.copy2(src, dst)
        copied_video = f"input/{src.name}"

    meta: dict[str, Any] = {
        "schema": WORKSPACE_SCHEMA,
        "project_id": pid,
        "name": name.strip() or pid,
        "created_at": _utc_now(),
        "updated_at": _utc_now(),
        "reconstruction_mode": mode,
        "stage": "created",
        "video_relpath": copied_video,
        "capture_preflight": None,
        "active_run_relpath": None,
        "latest_export_relpath": None,
        "studio_save_relpath": None,
        "notes": notes,
    }
    atomic_json(pdir / "project.json", meta)
    return meta


def list_projects(workspaces_root: str | Path) -> list[dict[str, Any]]:
    root = Path(workspaces_root).resolve()
    if not root.is_dir():
        return []
    items: list[dict[str, Any]] = []
    for pjson in sorted(root.glob("*/project.json")):
        try:
            data = json.loads(pjson.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("schema") == WORKSPACE_SCHEMA:
                items.append(data)
        except Exception:
            continue
    return items


def load_project(workspaces_root: str | Path, project_id: str) -> tuple[dict[str, Any], Path]:
    if not project_id or "/" in project_id or "\\" in project_id or ".." in project_id:
        raise ValueError(f"Invalid project_id: {project_id!r}")
    root = Path(workspaces_root).resolve()
    pdir = (root / project_id).resolve()
    if not pdir.is_relative_to(root):
        raise ValueError("Project path escapes workspace root.")
    pjson = pdir / "project.json"
    if not pjson.is_file():
        raise FileNotFoundError(f"Project not found: {project_id}")
    return json.loads(pjson.read_text(encoding="utf-8")), pdir


def resolve_project_file(workspaces_root: str | Path, project_id: str, relpath: str) -> Path:
    """Resolve a file strictly within a single project directory (blocks cross-project access)."""
    _, pdir = load_project(workspaces_root, project_id)
    return project_path(pdir, relpath)


def update_project(workspaces_root: str | Path, project_id: str, **fields: Any) -> dict[str, Any]:
    meta, pdir = load_project(workspaces_root, project_id)
    allowed = {"name", "reconstruction_mode", "stage", "capture_preflight", "active_run_relpath",
               "latest_export_relpath", "studio_save_relpath", "notes"}
    for k, v in fields.items():
        if k not in allowed:
            raise ValueError(f"Cannot update restricted project field: {k!r}")
        if k.endswith("_relpath") and isinstance(v, str):
            # Enforce relative path staying inside this project folder
            project_path(pdir, v)
        meta[k] = v
    meta["updated_at"] = _utc_now()
    atomic_json(pdir / "project.json", meta)
    return meta

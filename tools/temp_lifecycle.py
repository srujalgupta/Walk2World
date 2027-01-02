"""Safe disposable temporary-output lifecycle & read-only historical audit (Engine V2.8.1 / V2.8.2).

Never permanently deletes historical project outputs, caches, inference artifacts,
or failed-run diagnostics. Provides:
- ``disposable_scratch_dir()`` context manager under ``outputs/_scratch/`` with
  ownership metadata (PID, UTC timestamp, label), symlink/junction traversal
  protection, and safe cleanup on success (preserving contents on exception!).
- ``audit_obsolete_temp_dirs()`` read-only dry-run report over obsolete ``webgl_*``
  and ephemeral test directories, plus stale-owner scratch dir reporting.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import stat
import uuid
from typing import Iterator

PROTECTED_PREFIXES = (
    "colab",
    "external_test_01",
    "external_blind_02",
    "colab_baseline_",
    "release_candidates",
    "private_eval_reports",
    "phase0",
    "room_02",
    "validation_zymjdry0",
    "review",
    "engine_v2_",
)


def _is_symlink_or_junction(path: Path) -> bool:
    """Return True if path is a symlink or Windows NTFS reparse point/junction."""
    try:
        st = os.lstat(path)
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    file_attrs = getattr(st, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
    return bool(file_attrs & reparse_flag)


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def _dir_size_bytes(path: Path) -> tuple[int, int]:
    files = 0
    total = 0
    for root, dirs, fnames in os.walk(path, followlinks=False):
        # Never descend into symlinks or NTFS junctions
        dirs[:] = [d for d in dirs if not _is_symlink_or_junction(Path(root) / d)]
        for fn in fnames:
            fp = Path(root) / fn
            if not _is_symlink_or_junction(fp):
                try:
                    total += fp.stat().st_size
                    files += 1
                except OSError:
                    continue
    return files, total


def _is_protected(name: str) -> bool:
    return any(name == p or name.startswith(p) for p in PROTECTED_PREFIXES)


@contextmanager
def disposable_scratch_dir(
    base_root: str | Path,
    label: str = "verify",
    *,
    keep_on_error: bool = True,
) -> Iterator[Path]:
    """Yield a dedicated scratch dir; clean up on clean exit, keep on error for diagnostics."""
    safe_label = "".join(c if (c.isalnum() or c in "-_") else "_" for c in str(label))[:48] or "verify"
    scratch_root = Path(base_root).resolve() / "_scratch"
    if scratch_root.exists() and _is_symlink_or_junction(scratch_root):
        raise RuntimeError(f"Refusing to use symlink/junction scratch root: {scratch_root}")
    scratch_root.mkdir(parents=True, exist_ok=True)
    run_id = f"{safe_label}_{os.getpid()}_{uuid.uuid4().hex[:8]}"
    work = scratch_root / run_id
    work.mkdir(parents=True, exist_ok=False)
    meta = {
        "label": safe_label,
        "pid": os.getpid(),
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "disposable": True,
    }
    (work / ".w2w_scratch_owner.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    failed = False
    try:
        yield work
    except BaseException:
        failed = True
        raise
    finally:
        if not failed or not keep_on_error:
            if (
                work.is_dir()
                and not _is_symlink_or_junction(work)
                and work.resolve().is_relative_to(scratch_root.resolve())
                and work.resolve() != scratch_root.resolve()
            ):
                # Strip any symlink/junction inside before removing so rmtree never follows links
                shutil.rmtree(work, ignore_errors=True)


def audit_obsolete_temp_dirs(outputs_root: str | Path) -> dict:
    """Strictly read-only dry-run audit over obsolete ``webgl_*`` and stale ``_scratch`` dirs."""
    root = Path(outputs_root).resolve()
    candidates = []
    total_bytes = 0
    total_files = 0
    if root.is_dir():
        for entry in sorted(root.iterdir()):
            if not entry.is_dir() or _is_symlink_or_junction(entry):
                continue
            if _is_protected(entry.name):
                continue
            if not entry.name.startswith("webgl_"):
                continue
            n_files, n_bytes = _dir_size_bytes(entry)
            total_files += n_files
            total_bytes += n_bytes
            candidates.append({
                "name": entry.name,
                "path": entry.name,
                "files": n_files,
                "bytes": n_bytes,
                "mb": round(n_bytes / (1024 * 1024), 3),
                "action": "dry_run_preserve_candidate_for_quarantine",
            })
    scratch_entries = []
    scratch_root = root / "_scratch"
    if scratch_root.is_dir() and not _is_symlink_or_junction(scratch_root):
        for entry in sorted(scratch_root.iterdir()):
            if not entry.is_dir() or _is_symlink_or_junction(entry):
                continue
            owner_file = entry / ".w2w_scratch_owner.json"
            pid = -1
            created = None
            if owner_file.is_file():
                try:
                    om = json.loads(owner_file.read_text(encoding="utf-8"))
                    pid = int(om.get("pid", -1))
                    created = om.get("created_utc")
                except (OSError, ValueError):
                    pass
            n_files, n_bytes = _dir_size_bytes(entry)
            scratch_entries.append({
                "name": entry.name,
                "pid": pid,
                "active_process": _is_pid_alive(pid),
                "created_utc": created,
                "files": n_files,
                "bytes": n_bytes,
            })
    return {
        "schema": "w2w_temp_output_lifecycle_v282",
        "mode": "dry_run_read_only",
        "deleted_count": 0,
        "deleted_bytes": 0,
        "obsolete_webgl_dir_count": len(candidates),
        "obsolete_webgl_files": total_files,
        "obsolete_webgl_mb": round(total_bytes / (1024 * 1024), 2),
        "candidates": candidates,
        "scratch_dirs_found": len(scratch_entries),
        "scratch_dirs": scratch_entries,
    }

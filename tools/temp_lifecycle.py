"""Safe disposable temporary-output lifecycle & read-only historical audit (Engine V2.8.1).

Never permanently deletes historical project outputs, caches, inference artifacts,
or failed-run diagnostics. Provides:
- ``disposable_scratch_dir()`` context manager under ``outputs/_scratch/`` with
  ownership metadata (PID, UTC timestamp, label) and safe cleanup on success
  (preserving contents on exception for debugging!).
- ``audit_obsolete_temp_dirs()`` read-only dry-run report over obsolete ``webgl_*``
  and ephemeral test directories.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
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


def _dir_size_bytes(path: Path) -> tuple[int, int]:
    files = 0
    total = 0
    for root, _, fnames in os.walk(path, followlinks=False):
        for fn in fnames:
            fp = Path(root) / fn
            if not fp.is_symlink():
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
    scratch_root = Path(base_root).resolve() / "_scratch"
    scratch_root.mkdir(parents=True, exist_ok=True)
    run_id = f"{label}_{os.getpid()}_{uuid.uuid4().hex[:8]}"
    work = scratch_root / run_id
    work.mkdir(parents=True, exist_ok=False)
    meta = {
        "label": label,
        "pid": os.getpid(),
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "disposable": True,
    }
    (work / ".w2w_scratch_owner.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    failed = False
    try:
        yield work
    except Exception:
        failed = True
        raise
    finally:
        if not failed or not keep_on_error:
            if work.is_dir() and work.resolve().is_relative_to(scratch_root.resolve()):
                shutil.rmtree(work, ignore_errors=True)


def audit_obsolete_temp_dirs(outputs_root: str | Path) -> dict:
    """Strictly read-only dry-run audit over obsolete ``webgl_*`` directories."""
    root = Path(outputs_root).resolve()
    candidates = []
    total_bytes = 0
    total_files = 0
    if root.is_dir():
        for entry in sorted(root.iterdir()):
            if not entry.is_dir() or entry.is_symlink():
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
    return {
        "schema": "w2w_temp_output_lifecycle_v281",
        "mode": "dry_run_read_only",
        "deleted_count": 0,
        "deleted_bytes": 0,
        "obsolete_webgl_dir_count": len(candidates),
        "obsolete_webgl_files": total_files,
        "obsolete_webgl_mb": round(total_bytes / (1024 * 1024), 2),
        "candidates": candidates,
    }

"""Safe project-local references and atomic artifact writes."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import tempfile
import time
from typing import Any


def project_path(root: str | Path, reference: str) -> Path:
    normalized = reference.replace("\\", "/")
    base = Path(root).resolve()
    if (not reference or PureWindowsPath(reference).drive or normalized.startswith("/")
            or ".." in normalized.split("/") or ":" in normalized
            or any(ord(c) < 32 for c in reference)):
        raise ValueError(f"Unsafe project reference: {reference!r}")
    path = (base / normalized).resolve()
    if not path.is_relative_to(base):
        raise ValueError(f"Project reference leaves root: {reference!r}")
    return path


def file_digest(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_bytes(path: str | Path, data: bytes) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        # On Windows a reader can briefly hold the journal without delete sharing.
        for attempt in range(6):
            try:
                os.replace(temporary, target)
                break
            except PermissionError as exc:
                if getattr(exc, "winerror", None) not in (5, 32, 33) or attempt == 5:
                    raise
                time.sleep(.025 * 2**attempt)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return target


def atomic_json(path: str | Path, data: Any) -> Path:
    return atomic_bytes(path, (json.dumps(data, indent=2, allow_nan=False) + "\n").encode("utf-8"))

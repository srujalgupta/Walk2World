"""Strictly read-only (dry-run by default) Walk2World cache & storage audit utility.

IMPORTANT: Walk2World preserves all AI model weights, VGGT/DINO/SAM/camera
predictions, raw inference directories, historical outputs, review archives,
and locked datasets. This tool **never deletes** any protected path and defaults
to non-destructive reporting only.

Features:
- Protected-path enforcement (refuses traversal, symlinks, and protected roots)
- Inference cache integrity verification (checks required artifacts + JSON health)
- Reports stale, partial, or obsolete cache candidates without deleting them
- Computes exact recoverable size estimates for disposable caches only
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

PROTECTED_NAME_PARTS = (
    ".git",
    "phase0",
    "room_02",
    "inference",
    "weights",
    "private_eval",
    "colab_baseline",
    "external_test_01",
    "friend_bedroom_02",
    "friend_full_house_01",
    "review",
    "test_videos",
)

DISPOSABLE_DIR_NAMES = ("__pycache__", ".pytest_cache")

REQUIRED_INFERENCE_FILES = (
    "vggt_out.npz",
    "masks.npz",
    "detections.json",
    "keyframes/keyframes_meta.json",
)


def is_protected_path(path: Path, root: Path) -> bool:
    """Return True if path resolves outside root, is a symlink, or matches any protected name."""
    try:
        resolved = path.resolve(strict=False)
        root_resolved = root.resolve(strict=False)
        if not resolved.is_relative_to(root_resolved):
            return True
    except (OSError, ValueError):
        return True
    if path.is_symlink():
        return True
    rel_lower = str(resolved.relative_to(root_resolved)).lower().replace("\\", "/")
    parts = set(rel_lower.split("/"))
    for token in PROTECTED_NAME_PARTS:
        if token in parts or token in rel_lower:
            return True
    return False


def _dir_size(path: Path) -> tuple[int, int]:
    files = 0
    total = 0
    for p in path.rglob("*"):
        if p.is_symlink():
            continue
        if p.is_file():
            files += 1
            try:
                total += p.stat().st_size
            except OSError:
                pass
    return files, total


def check_inference_cache(inf_dir: Path) -> dict[str, Any]:
    """Validate structural integrity of an inference directory without modifying it."""
    missing = [rel for rel in REQUIRED_INFERENCE_FILES if not (inf_dir / rel).is_file()]
    empty = []
    bad_json = []
    partial_files = []
    for rel in REQUIRED_INFERENCE_FILES:
        fp = inf_dir / rel
        if not fp.is_file():
            continue
        if fp.stat().st_size == 0:
            empty.append(rel)
            continue
        if fp.suffix == ".json":
            try:
                json.loads(fp.read_text(encoding="utf-8"))
            except (ValueError, UnicodeDecodeError) as exc:
                bad_json.append(f"{rel}: {type(exc).__name__}")
    for p in inf_dir.rglob("*.partial"):
        partial_files.append(p.relative_to(inf_dir).as_posix())

    # Optional manifest SHA-256 verification
    manifest_path = inf_dir / "inference_manifest.json"
    digest_mismatches = []
    if manifest_path.is_file():
        try:
            m = json.loads(manifest_path.read_text(encoding="utf-8"))
            for rel, expected in (m.get("artifacts") or {}).items():
                fp = inf_dir / rel
                if not fp.is_file():
                    continue
                if len(expected) == 64:
                    h = hashlib.sha256()
                    with fp.open("rb") as f:
                        for chunk in iter(lambda: f.read(1 << 20), b""):
                            h.update(chunk)
                    if h.hexdigest() != expected:
                        digest_mismatches.append(rel)
        except (ValueError, UnicodeDecodeError):
            bad_json.append("inference_manifest.json: unreadable")

    healthy = not (missing or empty or bad_json or digest_mismatches)
    return {
        "path": str(inf_dir),
        "healthy": healthy,
        "missing": missing,
        "empty": empty,
        "bad_json": bad_json,
        "partial_files": partial_files,
        "digest_mismatches": digest_mismatches,
    }


def audit_workspace_caches(root: Path, *, verify_digests: bool = False) -> dict[str, Any]:
    """Produce a non-destructive cache & obsolete-artifact report for the repository."""
    disposable: list[dict[str, Any]] = []
    total_disp_bytes = 0
    for dname in DISPOSABLE_DIR_NAMES:
        for p in sorted(root.rglob(dname)):
            if ".venv" in p.parts or ".git" in p.parts or not p.is_dir():
                continue
            if is_protected_path(p, root):
                continue
            fcount, bcount = _dir_size(p)
            total_disp_bytes += bcount
            disposable.append({
                "category": dname,
                "path": p.relative_to(root).as_posix(),
                "files": fcount,
                "bytes": bcount,
                "action": "report_only_not_deleted",
            })

    obsolete_reports: list[dict[str, Any]] = []
    outputs = root / "outputs"
    if outputs.is_dir():
        for item in sorted(outputs.iterdir()):
            if not item.is_dir():
                continue
            if item.name.startswith("webgl_"):
                fcount, bcount = _dir_size(item)
                obsolete_reports.append({
                    "category": "ephemeral_webgl_run",
                    "path": item.relative_to(root).as_posix(),
                    "files": fcount,
                    "bytes": bcount,
                    "protected": False,
                    "action": "report_only_not_deleted",
                })

    inference_checks: list[dict[str, Any]] = []
    if verify_digests and outputs.is_dir():
        for inf_m in sorted(outputs.rglob("vggt_out.npz")):
            # Only inspect authorized dev inference roots (never locked videos)
            s = str(inf_m).lower()
            if "friend_bedroom_02" in s or "friend_full_house_01" in s:
                continue
            if inf_m.parent.name == "inference":
                inference_checks.append(check_inference_cache(inf_m.parent))

    return {
        "mode": "dry_run_read_only",
        "deleted_count": 0,
        "deleted_bytes": 0,
        "disposable_cache_count": len(disposable),
        "disposable_recoverable_mb": round(total_disp_bytes / (1024 * 1024), 2),
        "disposable_caches": disposable,
        "obsolete_webgl_count": len(obsolete_reports),
        "obsolete_webgl_mb": round(sum(r["bytes"] for r in obsolete_reports) / (1024 * 1024), 2),
        "inference_checks": inference_checks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Non-destructive Walk2World cache health & storage audit.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--verify-inference", action="store_true", help="Verify SHA-256 digests of cached inference dirs.")
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)

    rep = audit_workspace_caches(args.root.resolve(), verify_digests=args.verify_inference)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in rep.items() if k != "disposable_caches"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Controlled, strictly reversible Stage B cleanup utility (NO permanent deletion).

Modes:
- --dry-run (DEFAULT): validate manifest & print planned operations without modifying disk.
- --quarantine: move allowlisted files into a private recovery root outside the repo,
  preserving relative structure, sizes, and SHA-256 digests (resumable, never overwrites).
- --verify: confirm every quarantined file matches its recorded size and SHA-256 digest.
- --restore: restore quarantined files back to original paths without overwriting existing files.

Safety invariants:
- Rejects paths outside project root, symlinks/junctions/reparse points, protected roots,
  and any file modified since manifest generation (size or SHA-256 mismatch).
- Never implements permanent deletion.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import shutil
import stat
from typing import Any

PROTECTED_EXACT_PREFIXES = (
    "outputs/colab/",
    "outputs/external_test_01/",
    "outputs/colab_baseline_riwljr4z/",
    "outputs/phase0/",
    "outputs/room_02/",
    "outputs/validation_zymjdry0/",
    "outputs/release_candidates/",
    "outputs/private_eval_reports/",
    "outputs/review/",
    "private_eval/",
    "assets_cc0/",
    "test_videos/",
    ".venv/",
    ".git/",
    "src/",
    "viewer/",
    "tools/",
    "scripts/",
    "tests/",
    "docs/",
    "schemas/",
)
LOCKED_TOKENS = ("friend_bedroom_02", "friend_full_house_01")


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_reparse_or_symlink(path: pathlib.Path) -> bool:
    if path.is_symlink():
        return True
    try:
        st = os.lstat(path)
        attrs = getattr(st, "st_file_attributes", 0)
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        return bool(attrs & reparse_flag)
    except OSError:
        return False


def is_strictly_protected(rel_posix: str) -> bool:
    rl = rel_posix.lower().replace("\\", "/")
    if any(tok in rl for tok in LOCKED_TOKENS):
        return True
    for pref in PROTECTED_EXACT_PREFIXES:
        if rl == pref.rstrip("/") or rl.startswith(pref):
            return True
    name = pathlib.PurePosixPath(rl).name
    if name in ("vggt_out.npz", "masks.npz", "detections.json", "keyframes_meta.json", "inference_manifest.json"):
        return True
    if name.endswith(".mp4") or name.endswith(".mov"):
        return True
    return False


def _validate_entry(entry: dict[str, Any], root: pathlib.Path) -> pathlib.Path:
    rel = str(entry["relative_path"]).replace("\\", "/")
    if rel.startswith("/") or ".." in pathlib.PurePosixPath(rel).parts:
        raise ValueError(f"Unsafe relative path rejected: {rel!r}")
    if is_strictly_protected(rel):
        raise ValueError(f"Protected path refused by cleanup guard: {rel!r}")
    src = root / rel
    resolved_root = root.resolve(strict=True)
    # Check no ancestor between root and src is a symlink/junction
    cur = root
    for part in pathlib.PurePosixPath(rel).parts:
        cur = cur / part
        if cur.exists() and is_reparse_or_symlink(cur):
            raise ValueError(f"Symlink/junction/reparse point refused: {cur}")
    if src.exists():
        resolved_src = src.resolve(strict=True)
        if not resolved_src.is_relative_to(resolved_root):
            raise ValueError(f"Path escapes project root: {src}")
    return src


def execute_manifest(
    manifest_path: pathlib.Path,
    *,
    mode: str = "dry-run",
    quarantine_root: pathlib.Path | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    man = json.loads(manifest_path.read_text(encoding="utf-8"))
    root = pathlib.Path(man["project_root"]).resolve(strict=True)
    q_root = (quarantine_root or pathlib.Path(man["quarantine_root"])).resolve(strict=False)
    if q_root.is_relative_to(root):
        raise ValueError(f"Quarantine root must be outside project root: {q_root}")

    entries = list(man["entries"])
    if limit is not None:
        entries = entries[:limit]

    planned = 0
    moved = 0
    already_quarantined = 0
    restored = 0
    verified = 0
    skipped: list[dict[str, Any]] = []
    moved_bytes = 0

    for e in entries:
        rel = str(e["relative_path"]).replace("\\", "/")
        src = _validate_entry(e, root)
        dst = q_root / rel
        exp_sz = int(e["size_bytes"])
        exp_sha = str(e["sha256"])

        if mode == "dry-run":
            if src.is_file():
                planned += 1
                moved_bytes += exp_sz
            else:
                skipped.append({"relative_path": rel, "reason": "missing_on_disk"})
            continue

        if mode == "quarantine":
            if dst.is_file() and not src.exists():
                if dst.stat().st_size == exp_sz and sha256_file(dst) == exp_sha:
                    already_quarantined += 1
                    continue
                raise ValueError(f"Quarantine integrity mismatch on existing {dst}")
            if not src.is_file():
                skipped.append({"relative_path": rel, "reason": "missing_or_not_file"})
                continue
            if src.stat().st_size != exp_sz:
                raise ValueError(f"File size changed since preflight: {rel}")
            if sha256_file(src) != exp_sha:
                raise ValueError(f"File SHA-256 changed since preflight: {rel}")
            if dst.exists():
                raise FileExistsError(f"Refusing to overwrite existing quarantine file: {dst}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            if not dst.is_file() or dst.stat().st_size != exp_sz:
                raise RuntimeError(f"Post-move verification failed on {dst}")
            moved += 1
            moved_bytes += exp_sz
            e["status"] = "quarantined"
            e["quarantine_path"] = str(dst)

        elif mode == "verify":
            if not dst.is_file():
                raise FileNotFoundError(f"Missing quarantined file: {dst}")
            if dst.stat().st_size != exp_sz or sha256_file(dst) != exp_sha:
                raise ValueError(f"Quarantine hash/size mismatch: {dst}")
            verified += 1

        elif mode == "restore":
            if not dst.is_file():
                if src.is_file() and src.stat().st_size == exp_sz and sha256_file(src) == exp_sha:
                    already_quarantined += 1
                    continue
                raise FileNotFoundError(f"Missing quarantined file for restore: {dst}")
            if src.exists():
                raise FileExistsError(f"Refusing to overwrite existing workspace file during restore: {src}")
            if dst.stat().st_size != exp_sz or sha256_file(dst) != exp_sha:
                raise ValueError(f"Quarantined source corrupted before restore: {dst}")
            src.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(dst), str(src))
            if not src.is_file() or src.stat().st_size != exp_sz:
                raise RuntimeError(f"Post-restore verification failed on {src}")
            restored += 1
            moved_bytes += exp_sz
            e["status"] = "restored"

    # Remove empty directories left behind under outputs/ only (never protected roots)
    empty_dirs_removed = 0
    if mode == "quarantine":
        touched_parents = {
            (root / pathlib.PurePosixPath(str(e["relative_path"]).replace("\\", "/")).parent)
            for e in entries
            if e.get("status") == "quarantined"
        }
        # Walk deepest first
        for d in sorted(touched_parents, key=lambda p: len(p.parts), reverse=True):
            cur = d
            while cur != root and cur.name != "outputs":
                try:
                    if cur.is_dir() and not any(cur.iterdir()):
                        cur.rmdir()
                        empty_dirs_removed += 1
                        cur = cur.parent
                    else:
                        break
                except OSError:
                    break
        manifest_path.write_text(json.dumps(man, indent=2), encoding="utf-8")
    elif mode == "restore":
        manifest_path.write_text(json.dumps(man, indent=2), encoding="utf-8")

    return {
        "mode": mode,
        "manifest": str(manifest_path),
        "quarantine_root": str(q_root),
        "planned_count": planned,
        "moved_to_quarantine": moved,
        "already_present": already_quarantined,
        "verified_count": verified,
        "restored_count": restored,
        "skipped_count": len(skipped),
        "skipped": skipped[:50],
        "bytes_affected": moved_bytes,
        "mb_affected": round(moved_bytes / (1024 * 1024), 2),
        "empty_dirs_removed": empty_dirs_removed,
        "physical_disk_space_reclaimed_bytes": 0,
        "physical_disk_note": "Same-volume quarantine moves files out of the active workspace with ZERO physical disk space reclaimed until permanent deletion is explicitly authorized.",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Safe, reversible Stage B quarantine cleanup (no permanent deletion).")
    ap.add_argument("--manifest", type=pathlib.Path, required=True)
    ap.add_argument("--quarantine-root", type=pathlib.Path, default=None)
    grp = ap.add_mutually_exclusive_group()
    grp.add_argument("--dry-run", action="store_true", default=True)
    grp.add_argument("--quarantine", action="store_true")
    grp.add_argument("--verify", action="store_true")
    grp.add_argument("--restore", action="store_true")
    ap.add_argument("--report-out", type=pathlib.Path, default=None)
    args = ap.parse_args(argv)

    if args.quarantine:
        mode = "quarantine"
    elif args.verify:
        mode = "verify"
    elif args.restore:
        mode = "restore"
    else:
        mode = "dry-run"

    res = execute_manifest(args.manifest, mode=mode, quarantine_root=args.quarantine_root)
    if args.report_out:
        args.report_out.parent.mkdir(parents=True, exist_ok=True)
        args.report_out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

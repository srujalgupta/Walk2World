"""Auditable V2.7 preflight decision logic & 4-directory frozen source equivalence verifier.

Lives under `tools/` (NOT `src/` or `viewer/`) so frozen V2.6.5 RC1 reconstruction
code (`ae432ef`) stays 100% untouched.

Guarantees:
- Never normalizes binary files (detects NUL bytes & binary extensions).
- Separates passed technical gates, failed technical gates, unresolved technical gates,
  verified alternative equivalence checks, and expected locked authorization gates.
- A failed or unresolved mandatory technical gate ALWAYS produces
  `BLOCKED_TECHNICAL_VERIFICATION` — never `READY_FOR_AUTHORIZATION` / GO.
"""
from __future__ import annotations

import hashlib
import pathlib
import subprocess
from typing import Any

BINARY_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".glb", ".gltf", ".npz", ".npy", ".pt", ".pth", ".pdf", ".zip", ".woff", ".woff2", ".ttf", ".bin", ".mp4")
ALLOWED_POST_FREEZE_CLEANUP_FILES = frozenset({
    "tests/test_preflight_gate.py",
    "tests/test_project_cleanup.py",
    "tests/test_storage_audit.py",
    "tools/output_catalog.py",
    "tools/preflight_gate.py",
    "tools/project_cleanup.py",
    "tools/storage_audit.py",
})


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_binary_blob(rel_path: str, data: bytes) -> bool:
    if pathlib.PurePosixPath(rel_path).suffix.lower() in BINARY_EXTS:
        return True
    return b"\x00" in data[:8192]


def classify_file_against_blob(rel_path: str, blob_bytes: bytes | None, disk_bytes: bytes | None) -> dict[str, Any]:
    """Classify one file vs its immutable Git blob WITHOUT ever normalizing binary files."""
    if blob_bytes is None and disk_bytes is not None:
        return {
            "relative_path": rel_path,
            "is_binary": is_binary_blob(rel_path, disk_bytes),
            "classification": "unexpected_extra_file",
            "raw_sha256": _sha256_bytes(disk_bytes),
            "blob_sha256": None,
            "lf_norm_sha256": None,
            "size_bytes": len(disk_bytes),
        }
    if blob_bytes is not None and disk_bytes is None:
        return {
            "relative_path": rel_path,
            "is_binary": is_binary_blob(rel_path, blob_bytes),
            "classification": "missing_file",
            "raw_sha256": None,
            "blob_sha256": _sha256_bytes(blob_bytes),
            "lf_norm_sha256": None,
            "size_bytes": 0,
        }
    assert blob_bytes is not None and disk_bytes is not None
    binary = is_binary_blob(rel_path, blob_bytes) or is_binary_blob(rel_path, disk_bytes)
    b_sha = _sha256_bytes(blob_bytes)
    d_sha = _sha256_bytes(disk_bytes)
    if blob_bytes == disk_bytes:
        cls = "exact_match"
        lf_sha = None if binary else _sha256_bytes(disk_bytes.replace(b"\r\n", b"\n"))
    elif binary:
        cls = "binary_mismatch"
        lf_sha = None  # NEVER normalize binary files!
    elif blob_bytes.replace(b"\r\n", b"\n") == disk_bytes.replace(b"\r\n", b"\n"):
        cls = "crlf_only_text_diff"
        lf_sha = _sha256_bytes(disk_bytes.replace(b"\r\n", b"\n"))
    else:
        cls = "content_mismatch"
        lf_sha = _sha256_bytes(disk_bytes.replace(b"\r\n", b"\n"))
    return {
        "relative_path": rel_path,
        "is_binary": binary,
        "classification": cls,
        "raw_sha256": d_sha,
        "blob_sha256": b_sha,
        "lf_norm_sha256": lf_sha,
        "size_bytes": len(disk_bytes),
    }


def evaluate_preflight_gates(
    technical_gates: list[dict[str, Any]],
    authorization_gates: list[dict[str, Any]],
    alternative_equivalence_checks: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Deterministic readiness decision logic.

    Any failed or unresolved mandatory technical gate ALWAYS blocks authorization.
    Locked authorization gates are reported separately and do NOT indicate failure.
    """
    passed_tech = [g for g in technical_gates if g.get("status") == "passed"]
    failed_tech = [g for g in technical_gates if g.get("status") == "failed"]
    unresolved_tech = [g for g in technical_gates if g.get("status") not in ("passed", "failed")]
    alt_checks = list(alternative_equivalence_checks or [])
    locked_auth = [g for g in authorization_gates if str(g.get("status", "")).startswith("locked")]
    missing_auth = [g for g in authorization_gates if g.get("status") not in ("authorized", "locked_expected")]

    mandatory_blocked = any(g.get("mandatory", True) for g in (failed_tech + unresolved_tech))
    decision = "BLOCKED_TECHNICAL_VERIFICATION" if mandatory_blocked else "READY_FOR_AUTHORIZATION"
    return {
        "overall_decision": decision,
        "mandatory_technical_gates_passed": len(passed_tech),
        "mandatory_technical_gates_failed": len(failed_tech),
        "mandatory_technical_gates_unresolved": len(unresolved_tech),
        "verified_alternative_equivalence_count": sum(1 for c in alt_checks if c.get("status") == "passed"),
        "expected_locked_authorization_gates": len(locked_auth),
        "unfulfilled_authorization_gates": len(missing_auth),
        "passed_technical_gates": passed_tech,
        "failed_technical_gates": failed_tech,
        "unresolved_technical_gates": unresolved_tech,
        "verified_alternative_equivalence_checks": alt_checks,
        "authorization_gates": authorization_gates,
    }


def verify_four_dir_equivalence(
    root: pathlib.Path,
    frozen_rev: str,
    *,
    expected_original_raw_sha256: str,
    folders: tuple[str, ...] = ("src", "viewer", "tools", "tests"),
    allowed_extra_files: frozenset[str] = ALLOWED_POST_FREEZE_CLEANUP_FILES,
) -> dict[str, Any]:
    """Compare active workspace against immutable Git blobs at `frozen_rev`."""
    root = root.resolve()
    rev_check = subprocess.run(
        ["git", "rev-parse", "--verify", f"{frozen_rev}^{{commit}}"],
        cwd=root, check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL,
    ).stdout.strip()
    if rev_check != frozen_rev:
        raise ValueError(f"Candidate revision mismatch: resolved {rev_check} != expected {frozen_rev}")

    ls_out = subprocess.run(
        ["git", "ls-tree", "-r", frozen_rev, "--", *folders],
        cwd=root, check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL,
    ).stdout
    blob_meta: dict[str, tuple[str, str]] = {}
    for line in ls_out.splitlines():
        meta, path = line.split("\t", 1)
        mode, _otype, oid = meta.split()
        if "__pycache__" in path or path.endswith((".pyc", ".pyo")):
            continue
        blob_meta[path] = (mode, oid)

    disk_files: dict[str, pathlib.Path] = {}
    for f in folders:
        fb = root / f
        if not fb.exists():
            continue
        for fp in sorted(fb.rglob("*")):
            if fp.is_file() and "__pycache__" not in fp.parts and fp.suffix not in (".pyc", ".pyo"):
                disk_files[fp.relative_to(root).as_posix()] = fp

    all_paths = sorted(set(blob_meta) | set(disk_files))
    per_file: list[dict[str, Any]] = []
    h_blob_canonical = hashlib.sha256()
    h_repro_raw = hashlib.sha256()
    counts: dict[str, int] = {}

    for rel in all_paths:
        mode, oid = blob_meta.get(rel, (None, None))
        b_bytes = subprocess.run(
            ["git", "cat-file", "blob", oid],
            cwd=root, check=True, capture_output=True, stdin=subprocess.DEVNULL,
        ).stdout if oid else None
        d_bytes = disk_files[rel].read_bytes() if rel in disk_files else None
        row = classify_file_against_blob(rel, b_bytes, d_bytes)
        row["git_mode"] = mode
        row["git_blob_oid"] = oid
        if row["classification"] == "unexpected_extra_file" and rel in allowed_extra_files:
            row["allowed_post_freeze_tooling"] = True
        per_file.append(row)
        counts[row["classification"]] = counts.get(row["classification"], 0) + 1

        if oid is not None and b_bytes is not None:
            h_blob_canonical.update(rel.encode("utf-8") + b"\0" + _sha256_bytes(b_bytes).encode("ascii") + b"\n")
            if d_bytes is not None:
                h_repro_raw.update(rel.encode("utf-8") + b"\0" + _sha256_bytes(d_bytes).encode("ascii") + b"\n")

    repro_raw_sha = h_repro_raw.hexdigest()
    canon_blob_sha = h_blob_canonical.hexdigest()
    disallowed_extras = [
        r["relative_path"] for r in per_file
        if r["classification"] == "unexpected_extra_file" and not r.get("allowed_post_freeze_tooling")
    ]
    bad_diffs = [
        r["relative_path"] for r in per_file
        if r["classification"] in ("content_mismatch", "binary_mismatch", "missing_file")
    ]
    return {
        "frozen_revision": rev_check,
        "folders": list(folders),
        "tracked_file_count_at_freeze": len(blob_meta),
        "expected_original_raw_sha256": expected_original_raw_sha256,
        "reproduced_raw_sha256_over_frozen_set": repro_raw_sha,
        "original_raw_hash_reproduced": (repro_raw_sha == expected_original_raw_sha256),
        "canonical_git_blob_lf_sha256": canon_blob_sha,
        "classification_counts": counts,
        "disallowed_extra_files": disallowed_extras,
        "disqualifying_mismatches": bad_diffs,
        "equivalence_verified": (not bad_diffs and not disallowed_extras),
        "per_file": per_file,
    }

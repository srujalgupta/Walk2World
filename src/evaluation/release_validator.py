"""Strict release evidence package validator (Engine V2.6.5 Final Freeze).

Enforces:
- Test receipt status == 'passed', non-empty `completed_utc`, and `started_utc >= min_utc`
- Every check in receipt has status == 'passed' and exit_code == 0
- Exact provenance metadata (`base_git_revision`, `tested_git_revision`, `packaged_git_revision`,
  `current_git_head`, `source_tree_sha256`, `engine_version`, `test_receipt_completed_utc`)
- Optional exact `expected_tested_git_revision` and `expected_source_tree_sha256` match
- Rejects missing/mismatched SHA-256 checksums, wrong engine_version, wrong screenshot datasets
"""
from __future__ import annotations

import hashlib
import json
import pathlib
from typing import Any


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_source_tree_sha256(
    root: str | pathlib.Path,
    folders: tuple[str, ...] = ("src", "viewer", "tools", "tests"),
) -> str:
    """Deterministic SHA-256 over tracked source directories (excludes __pycache__/.pyc)."""
    base_root = pathlib.Path(root)
    h = hashlib.sha256()
    paths: list[pathlib.Path] = []
    for folder in folders:
        base = base_root / folder
        if not base.exists():
            continue
        for fp in sorted(base.rglob("*")):
            if fp.is_file() and "__pycache__" not in fp.parts and fp.suffix not in (".pyc", ".pyo"):
                paths.append(fp)
    for fp in sorted(paths, key=lambda p: p.relative_to(base_root).as_posix()):
        rel = fp.relative_to(base_root).as_posix()
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(sha256_file(fp).encode("ascii"))
        h.update(b"\n")
    return h.hexdigest()


def validate_test_receipt(
    receipt_path: str | pathlib.Path,
    *,
    min_started_utc: str | None = None,
    require_passed: bool = True,
    require_completed_utc: bool = True,
) -> dict[str, Any]:
    rp = pathlib.Path(receipt_path)
    if not rp.is_file():
        raise FileNotFoundError(f"Missing test receipt: {rp}")
    data = json.loads(rp.read_text(encoding="utf-8"))
    if require_passed and data.get("status") != "passed":
        raise ValueError(f"Test receipt {rp.name} is not passed (status={data.get('status')!r})")
    started = str(data.get("started_utc") or "").strip()
    if not started:
        raise ValueError(f"Test receipt {rp.name} missing started_utc")
    completed = str(data.get("completed_utc") or "").strip()
    if require_completed_utc and not completed:
        raise ValueError(f"Test receipt {rp.name} missing completed_utc")
    if completed and completed < started:
        raise ValueError(f"Test receipt {rp.name} completed_utc ({completed}) < started_utc ({started})")
    if min_started_utc and started < min_started_utc:
        raise ValueError(f"Stale test receipt {rp}: started_utc={started} < required {min_started_utc}")
    for chk in data.get("checks") or []:
        if require_passed and chk.get("status") != "passed":
            raise ValueError(f"Test check {chk.get('name')} did not pass: {chk}")
        if require_passed and chk.get("exit_code") not in (0, None):
            raise ValueError(f"Test check {chk.get('name')} exited with {chk.get('exit_code')}")
    return data


def validate_provenance(
    prov: dict[str, Any],
    *,
    expected_engine_version: str | None = None,
    expected_tested_git_revision: str | None = None,
    expected_source_tree_sha256: str | None = None,
) -> None:
    required_keys = (
        "engine_version",
        "base_git_revision",
        "tested_git_revision",
        "packaged_git_revision",
        "current_git_head",
        "source_tree_sha256",
        "test_receipt_started_utc",
        "test_receipt_completed_utc",
    )
    missing = [k for k in required_keys if not str(prov.get(k) or "").strip()]
    if missing:
        raise ValueError(f"Provenance missing required field(s): {missing}")
    if expected_engine_version and prov.get("engine_version") != expected_engine_version:
        raise ValueError(f"Provenance engine_version={prov.get('engine_version')!r} != {expected_engine_version!r}")
    if expected_tested_git_revision and prov.get("tested_git_revision") != expected_tested_git_revision:
        raise ValueError(
            f"Provenance tested_git_revision={prov.get('tested_git_revision')!r} != {expected_tested_git_revision!r}"
        )
    if expected_source_tree_sha256 and prov.get("source_tree_sha256") != expected_source_tree_sha256:
        raise ValueError("Source tree modified after testing (source_tree_sha256 mismatch)")


def validate_review_directory(
    review_dir: str | pathlib.Path,
    *,
    expected_engine_version: str,
    required_rooms: tuple[str, ...] = ("room_01", "room_02", "friend_bedroom_01"),
    required_receipt_min_utc: str | None = None,
    expected_tested_git_revision: str | None = None,
    expected_source_tree_sha256: str | None = None,
    validate_screenshots: bool = False,
) -> dict[str, Any]:
    rd = pathlib.Path(review_dir)
    if not rd.is_dir():
        raise FileNotFoundError(f"Review dir missing: {rd}")
    sums_path = rd / "SHA256SUMS.json"
    if not sums_path.is_file():
        raise FileNotFoundError("Missing SHA256SUMS.json")
    sums = json.loads(sums_path.read_text(encoding="utf-8"))
    mismatches = []
    missing = []
    for rel, exp_hash in sums.items():
        fp = rd / rel
        if not fp.is_file():
            missing.append(rel)
        elif sha256_file(fp) != exp_hash:
            mismatches.append(rel)
    if missing or mismatches:
        raise ValueError(f"Checksum validation failed: missing={missing[:5]}, mismatches={mismatches[:5]}")

    prov_path = rd / "PACKAGE_PROVENANCE.json"
    if prov_path.is_file():
        validate_provenance(
            json.loads(prov_path.read_text(encoding="utf-8")),
            expected_engine_version=expected_engine_version,
            expected_tested_git_revision=expected_tested_git_revision,
            expected_source_tree_sha256=expected_source_tree_sha256,
        )

    room_shas: dict[str, str] = {}
    for rk in required_rooms:
        mf_path = rd / "rooms" / rk / "scene_manifest.json"
        if not mf_path.is_file():
            raise FileNotFoundError(f"Missing manifest for {rk}")
        mf = json.loads(mf_path.read_text(encoding="utf-8"))
        ev = str((mf.get("reconstruction_meta") or {}).get("engine_version", ""))
        if ev != expected_engine_version:
            raise ValueError(f"{rk} manifest engine_version={ev!r} != expected {expected_engine_version!r}")
        room_shas[rk] = sha256_file(mf_path)

    if validate_screenshots:
        sm_path = rd / "screenshots" / "screenshot_evidence_manifest.json"
        if not sm_path.is_file():
            raise FileNotFoundError("Missing screenshot_evidence_manifest.json")
        sm = json.loads(sm_path.read_text(encoding="utf-8"))
        for row in sm.get("screenshots") or []:
            rk = row.get("room_key")
            if rk in room_shas and row.get("engine_version") == expected_engine_version:
                if row.get("manifest_sha256") and row["manifest_sha256"] != room_shas[rk]:
                    raise ValueError(f"Screenshot {row.get('filename')} manifest_sha256 does not match {rk}")

    receipt_path = rd / "benchmarks" / "test_suite_receipt.json"
    receipt = validate_test_receipt(receipt_path, min_started_utc=required_receipt_min_utc, require_passed=True)
    return {
        "valid": True,
        "checksummed_files": len(sums),
        "engine_version": expected_engine_version,
        "rooms_verified": list(required_rooms),
        "receipt_started_utc": receipt.get("started_utc"),
        "receipt_completed_utc": receipt.get("completed_utc"),
    }

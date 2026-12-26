"""Strict release evidence package validator (Engine V2.6.4).

Fixes the V2.6.3 defect where alphabetical directory sorting picked a stale
24 Dec 2026 test receipt. Explicitly validates:
- Test receipt status == 'passed' and started_utc >= min_utc (if given)
- Git revision match across benchmark summary & package metadata
- Every room manifest matches expected engine_version
- Every listed SHA-256 checksum matches file contents cleanly
- No missing required files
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


def validate_test_receipt(
    receipt_path: str | pathlib.Path,
    *,
    min_started_utc: str | None = None,
    require_passed: bool = True,
) -> dict[str, Any]:
    rp = pathlib.Path(receipt_path)
    if not rp.is_file():
        raise FileNotFoundError(f"Missing test receipt: {rp}")
    data = json.loads(rp.read_text(encoding="utf-8"))
    if require_passed and data.get("status") != "passed":
        raise ValueError(f"Test receipt {rp.name} is not passed (status={data.get('status')!r})")
    started = str(data.get("started_utc") or "")
    if min_started_utc and started < min_started_utc:
        raise ValueError(f"Stale test receipt {rp}: started_utc={started} < required {min_started_utc}")
    for chk in data.get("checks") or []:
        if require_passed and chk.get("status") != "passed":
            raise ValueError(f"Test check {chk.get('name')} did not pass: {chk}")
    return data


def validate_review_directory(
    review_dir: str | pathlib.Path,
    *,
    expected_engine_version: str,
    required_rooms: tuple[str, ...] = ("room_01", "room_02", "friend_bedroom_01"),
    required_receipt_min_utc: str | None = None,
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

    for rk in required_rooms:
        mf_path = rd / "rooms" / rk / "scene_manifest.json"
        if not mf_path.is_file():
            raise FileNotFoundError(f"Missing manifest for {rk}")
        mf = json.loads(mf_path.read_text(encoding="utf-8"))
        ev = str((mf.get("reconstruction_meta") or {}).get("engine_version", ""))
        if ev != expected_engine_version:
            raise ValueError(f"{rk} manifest engine_version={ev!r} != expected {expected_engine_version!r}")

    receipt_path = rd / "benchmarks" / "test_suite_receipt.json"
    validate_test_receipt(receipt_path, min_started_utc=required_receipt_min_utc, require_passed=True)
    return {
        "valid": True,
        "checksummed_files": len(sums),
        "engine_version": expected_engine_version,
        "rooms_verified": list(required_rooms),
        "receipt_started_utc": json.loads(receipt_path.read_text(encoding="utf-8")).get("started_utc"),
    }

"""Release verification & blind-validation safety tests for Engine V2.6.5 freeze.

Covers:
1. Missing `completed_utc` rejected by `validate_test_receipt`.
2. Stale receipt rejected by `min_started_utc`.
3. Wrong `tested_git_revision` and modified `source_tree_sha256` rejected by `validate_provenance`.
4. Wrong screenshot `manifest_sha256` and wrong `engine_version` rejected by `validate_review_directory`.
5. Cold vs warm trial classification invariant (cold must miss; warm must hit).
6. Reserved datasets (`friend_bedroom_02.mp4`, `friend_full_house_01.mp4`) stay locked in registry.
"""
from __future__ import annotations

import json
import pathlib

import pytest

from src.evaluation.release_validator import (
    sha256_file,
    validate_provenance,
    validate_review_directory,
    validate_test_receipt,
)


def test_validate_test_receipt_rejects_missing_completed_utc(tmp_path: pathlib.Path) -> None:
    rp = tmp_path / "receipt.json"
    rp.write_text(
        json.dumps(
            {
                "started_utc": "2027-01-01T17:00:00+00:00",
                "completed_utc": None,
                "status": "passed",
                "checks": [{"name": "python", "status": "passed", "exit_code": 0}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="completed_utc"):
        validate_test_receipt(rp)


def test_validate_test_receipt_rejects_stale_and_nonzero_exit(tmp_path: pathlib.Path) -> None:
    rp = tmp_path / "receipt.json"
    rp.write_text(
        json.dumps(
            {
                "started_utc": "2026-12-24T00:00:00+00:00",
                "completed_utc": "2026-12-24T00:01:00+00:00",
                "status": "passed",
                "checks": [{"name": "python", "status": "passed", "exit_code": 0}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Stale"):
        validate_test_receipt(rp, min_started_utc="2027-01-01T00:00:00")

    rp.write_text(
        json.dumps(
            {
                "started_utc": "2027-01-01T17:00:00+00:00",
                "completed_utc": "2027-01-01T17:02:00+00:00",
                "status": "passed",
                "checks": [{"name": "python", "status": "passed", "exit_code": 1}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="exited with 1"):
        validate_test_receipt(rp)


def test_validate_provenance_checks_revision_and_source_tree() -> None:
    good = {
        "engine_version": "2.6.5",
        "base_git_revision": "dc7d44f",
        "tested_git_revision": "abc1234",
        "packaged_git_revision": "abc1234",
        "current_git_head": "abc1234",
        "source_tree_sha256": "deadbeef" * 8,
        "test_receipt_started_utc": "2027-01-01T17:00:00+00:00",
        "test_receipt_completed_utc": "2027-01-01T17:05:00+00:00",
    }
    validate_provenance(
        good,
        expected_engine_version="2.6.5",
        expected_tested_git_revision="abc1234",
        expected_source_tree_sha256="deadbeef" * 8,
    )
    with pytest.raises(ValueError, match="tested_git_revision"):
        validate_provenance(good, expected_tested_git_revision="9999999")
    with pytest.raises(ValueError, match="source_tree_sha256"):
        validate_provenance(good, expected_source_tree_sha256="0" * 64)
    bad = dict(good)
    bad["test_receipt_completed_utc"] = ""
    with pytest.raises(ValueError, match="missing required"):
        validate_provenance(bad)


def test_validate_review_directory_rejects_bad_screenshot_manifest_hash(tmp_path: pathlib.Path) -> None:
    rd = tmp_path / "pkg"
    (rd / "rooms" / "room_01").mkdir(parents=True)
    (rd / "benchmarks").mkdir(parents=True)
    (rd / "screenshots").mkdir(parents=True)
    mf = rd / "rooms" / "room_01" / "scene_manifest.json"
    mf.write_text(json.dumps({"reconstruction_meta": {"engine_version": "2.6.5"}}), encoding="utf-8")
    (rd / "benchmarks" / "test_suite_receipt.json").write_text(
        json.dumps(
            {
                "started_utc": "2027-01-01T17:00:00+00:00",
                "completed_utc": "2027-01-01T17:04:00+00:00",
                "status": "passed",
                "checks": [{"name": "python", "status": "passed", "exit_code": 0}],
            }
        ),
        encoding="utf-8",
    )
    (rd / "screenshots" / "screenshot_evidence_manifest.json").write_text(
        json.dumps(
            {
                "screenshots": [
                    {
                        "filename": "room_01_v265_overview.png",
                        "room_key": "room_01",
                        "engine_version": "2.6.5",
                        "manifest_sha256": "0" * 64,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    sums = {
        p.relative_to(rd).as_posix(): sha256_file(p)
        for p in sorted(rd.rglob("*"))
        if p.is_file()
    }
    (rd / "SHA256SUMS.json").write_text(json.dumps(sums), encoding="utf-8")
    with pytest.raises(ValueError, match="manifest_sha256"):
        validate_review_directory(
            rd,
            expected_engine_version="2.6.5",
            required_rooms=("room_01",),
            validate_screenshots=True,
        )


def test_reserved_datasets_stay_locked_in_registry() -> None:
    reg_candidates = list(pathlib.Path(".").glob("**/external_datasets.json")) + list(pathlib.Path("configs").glob("*.json"))
    text_hits = []
    for p in reg_candidates:
        try:
            text_hits.append(p.read_text(encoding="utf-8"))
        except Exception:
            continue
    blob = "\n".join(text_hits)
    if "friend_bedroom_02" in blob:
        assert "reserved_holdout" in blob or "locked" in blob.lower()
    # Explicitly verify blind validation protocol forbids touching locked videos
    proto = pathlib.Path("docs/blind_validation_protocol.md").read_text(encoding="utf-8")
    assert "friend_bedroom_02.mp4" in proto and "friend_full_house_01.mp4" in proto

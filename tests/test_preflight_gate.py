"""Unit tests for V2.7 preflight decision logic & binary-safe 4-dir source equivalence."""
from __future__ import annotations

import pathlib

import pytest

from tools.preflight_gate import classify_file_against_blob, evaluate_preflight_gates


def test_exact_match_and_crlf_only_text_diff() -> None:
    r_exact = classify_file_against_blob("src/a.py", b"x = 1\ny = 2\n", b"x = 1\ny = 2\n")
    assert r_exact["classification"] == "exact_match"
    assert not r_exact["is_binary"]

    r_crlf = classify_file_against_blob("src/a.py", b"x = 1\ny = 2\n", b"x = 1\r\ny = 2\r\n")
    assert r_crlf["classification"] == "crlf_only_text_diff"
    assert r_crlf["lf_norm_sha256"] is not None


def test_genuine_modification_missing_extra_and_binary_never_normalized() -> None:
    r_mod = classify_file_against_blob("src/a.py", b"x = 1\n", b"x = 2\n")
    assert r_mod["classification"] == "content_mismatch"

    r_miss = classify_file_against_blob("src/a.py", b"x = 1\n", None)
    assert r_miss["classification"] == "missing_file"

    r_extra = classify_file_against_blob("src/new.py", None, b"x = 3\n")
    assert r_extra["classification"] == "unexpected_extra_file"

    # CRITICAL: binary file with CRLF byte sequence MUST NEVER be normalized!
    r_bin = classify_file_against_blob("assets/test.glb", b"glTF\x00\n\x01", b"glTF\x00\r\n\x01")
    assert r_bin["is_binary"] is True
    assert r_bin["classification"] == "binary_mismatch"
    assert r_bin["lf_norm_sha256"] is None


def test_decision_logic_blocks_on_failed_mandatory_gate() -> None:
    res_blocked = evaluate_preflight_gates(
        technical_gates=[
            {"name": "quarantine_sha256", "status": "passed", "mandatory": True},
            {"name": "frozen_worktree_hash_verified", "status": "failed", "mandatory": True},
        ],
        authorization_gates=[
            {"name": "friend_bedroom_02_unlock", "status": "locked_expected"},
        ],
        alternative_equivalence_checks=[
            {"name": "lf_src_viewer_match", "status": "passed"},
        ],
    )
    assert res_blocked["overall_decision"] == "BLOCKED_TECHNICAL_VERIFICATION"
    assert res_blocked["mandatory_technical_gates_failed"] == 1
    assert res_blocked["verified_alternative_equivalence_count"] == 1


def test_decision_logic_ready_only_when_all_technical_gates_pass() -> None:
    res_ready = evaluate_preflight_gates(
        technical_gates=[
            {"name": "original_raw_hash_reproduced", "status": "passed", "mandatory": True},
            {"name": "canonical_glbs_verified", "status": "passed", "mandatory": True},
        ],
        authorization_gates=[
            {"name": "friend_bedroom_02_unlock", "status": "locked_expected"},
            {"name": "gpu_t4_authorization", "status": "locked_expected"},
        ],
    )
    assert res_ready["overall_decision"] == "READY_FOR_AUTHORIZATION"
    assert res_ready["expected_locked_authorization_gates"] == 2
    assert res_ready["unfulfilled_authorization_gates"] == 0


def test_decision_logic_blocks_on_unresolved_technical_gate() -> None:
    res_unres = evaluate_preflight_gates(
        technical_gates=[
            {"name": "ci_completed_green", "status": "unresolved_in_progress", "mandatory": True},
        ],
        authorization_gates=[],
    )
    assert res_unres["overall_decision"] == "BLOCKED_TECHNICAL_VERIFICATION"
    assert res_unres["mandatory_technical_gates_unresolved"] == 1


def test_incorrect_candidate_revision_rejected() -> None:
    import subprocess
    from tools.preflight_gate import verify_four_dir_equivalence
    short_head = subprocess.run(
        ["git", "rev-parse", "--short=7", "HEAD"],
        check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL,
    ).stdout.strip()
    with pytest.raises(ValueError, match="revision mismatch"):
        verify_four_dir_equivalence(
            pathlib.Path("."),
            short_head,  # abbreviated != full 40-char revision string (works on shallow clones too!)
            expected_original_raw_sha256="0" * 64,
        )

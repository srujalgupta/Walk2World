"""Unit tests for the strictly read-only Stage A storage & duplication auditor."""
from __future__ import annotations

import pathlib

from tools.storage_audit import run_storage_audit


def test_storage_audit_read_only_duplicates_and_locked_skip(tmp_path: pathlib.Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "outputs" / "webgl_abc").mkdir(parents=True)
    (tmp_path / "outputs" / "test_videos").mkdir(parents=True)
    # Two exact duplicate GLB files
    payload = b"GLB!" * 600
    f1 = tmp_path / "outputs" / "webgl_abc" / "a.glb"
    f2 = tmp_path / "outputs" / "b.glb"
    f1.write_bytes(payload)
    f2.write_bytes(payload)
    # Locked video — must NEVER be read or hashed
    locked = tmp_path / "outputs" / "test_videos" / "friend_bedroom_02.mp4"
    locked.write_bytes(b"SECRET_LOCKED_VIDEO" * 200)
    # Python duplicate function + unused import
    code_a = "import math\ndef fn_a(x):\n    y = x + 1\n    z = y * 2\n    return z\n"
    code_b = "def fn_b(x):\n    y = x + 1\n    z = y * 2\n    return z\n"
    (tmp_path / "src" / "a.py").write_text(code_a, encoding="utf-8")
    (tmp_path / "src" / "b.py").write_text(code_b, encoding="utf-8")

    rep = run_storage_audit(tmp_path, hash_duplicates=True)

    # Read-only guarantee: every file still exists untouched
    assert f1.is_file() and f2.is_file() and locked.is_file()
    # Locked recording skipped
    assert rep["skipped_locked_count"] == 1
    assert "friend_bedroom_02.mp4" in rep["skipped_locked"][0]["path"]
    # Exact GLB duplicate detected (and locked video NOT included in duplicates)
    assert rep["duplicate_summary"]["duplicate_glb_groups"] == 1
    assert rep["duplicate_summary"]["exact_duplicate_groups"] == 1
    # WebGL test dir detected
    assert rep["webgl_test_directories"]["count"] == 1
    assert rep["webgl_test_directories"]["referenced_in_code_or_tests"] == 0
    # AST duplicate function & unused import detected
    assert rep["code_duplication_and_dependencies"]["duplicate_function_group_count"] == 1
    assert any(u["name"] == "math" for u in rep["code_duplication_and_dependencies"]["unused_imports"])
    # Non-double-counted accounting present
    rec = rep["recoverable_storage_non_double_counted"]
    assert rec["combined_non_overlapping_bytes"] >= rec["potentially_safe_to_remove"]["subtotal_bytes"]

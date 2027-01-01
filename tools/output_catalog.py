"""Read-only Walk2World output catalog classifier (Phase 8 storage governance)."""
from __future__ import annotations

import argparse
import json
import pathlib
from typing import Any


def classify_output_entry(name: str) -> tuple[str, str, str]:
    """Return (category, protection_status, retention_recommendation)."""
    nl = name.lower()
    if nl in ("colab", "external_test_01"):
        return ("inference", "protected", "keep_permanently")
    if nl.startswith("colab_baseline") or nl in ("phase0", "room_02", "validation_zymjdry0") or nl.startswith("sample_bedroom"):
        return ("baseline", "protected", "keep_permanently")
    if nl in ("release_candidates",):
        return ("active_release", "protected", "keep_permanently")
    if nl in ("private_eval_reports",):
        return ("protected", "protected", "keep_locally_never_commit")
    if nl == "review":
        return ("review_package", "protected", "keep_latest_archive_older")
    if nl.startswith("engine_v2_6_5"):
        return ("active_release", "protected", "keep_active_clean_temp_subdirs_only")
    if nl.startswith("engine_v2_"):
        return ("historical", "archive_candidate", "keep_locally_or_cold_archive_after_approval")
    if nl.startswith("webgl_"):
        return ("temporary_test", "quarantine_candidate", "safe_to_quarantine")
    if nl.startswith("validation_"):
        return ("temporary_export", "partial_dedup_candidate", "keep_reports_and_unique_glbs_quarantine_exact_dups")
    if nl.startswith("test_suite_"):
        return ("benchmark_evidence", "retention_window", "keep_newest_2_quarantine_older")
    if "cache" in nl:
        return ("reusable_cache", "protected", "preserve_cache")
    return ("benchmark_evidence", "review_before_action", "preserve_until_reviewed")


def build_output_catalog(root: pathlib.Path) -> dict[str, Any]:
    outputs = root / "outputs"
    items: list[dict[str, Any]] = []
    if outputs.is_dir():
        for ch in sorted(outputs.iterdir()):
            if not ch.is_dir():
                continue
            cat, prot, rec = classify_output_entry(ch.name)
            files = 0
            total = 0
            for fp in ch.rglob("*"):
                if fp.is_file() and not fp.is_symlink():
                    files += 1
                    try:
                        total += fp.stat().st_size
                    except OSError:
                        pass
            items.append({
                "path": ch.relative_to(root).as_posix(),
                "category": cat,
                "protection_status": prot,
                "files": files,
                "bytes": total,
                "mb": round(total / (1024 * 1024), 2),
                "retention_recommendation": rec,
            })
    items.sort(key=lambda x: -x["bytes"])
    return {"schema": "w2w_output_catalog_v1", "total_dirs": len(items), "items": items}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Read-only Walk2World outputs/ catalog generator.")
    ap.add_argument("--root", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent.parent)
    ap.add_argument("--json-out", type=pathlib.Path, default=None)
    args = ap.parse_args(argv)
    cat = build_output_catalog(args.root.resolve())
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(cat, indent=2), encoding="utf-8")
    print(f"Cataloged {cat['total_dirs']} outputs/ directories.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

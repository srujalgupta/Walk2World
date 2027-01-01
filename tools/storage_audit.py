"""Strictly read-only Project Cleanup Stage A storage & duplication audit utility.

Guarantees:
- Never deletes, moves, renames, or modifies any file in the audited workspace.
- Never opens, reads, hashes, or inspects locked recordings (`friend_bedroom_02.mp4`,
  `friend_full_house_01.mp4`).
- Never reads/modifies model weight payloads (size/path metadata only).
- Non-double-counted recoverable storage accounting (disjoint priority buckets).
"""
from __future__ import annotations

import argparse
import ast
import collections
import hashlib
import json
import os
import pathlib
from typing import Any

from tools.cache_audit import is_protected_path

LOCKED_TOKENS = ("friend_bedroom_02", "friend_full_house_01")
WEIGHT_EXTS = (".pt", ".pth", ".safetensors", ".ckpt", ".bin", ".onnx")
TEXTURE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
TEMP_EXTS = (".pyc", ".pyo", ".tmp", ".partial", ".bak")
CODE_DIRS = ("src", "tools", "scripts")


def _is_locked(path: pathlib.Path) -> bool:
    s = path.as_posix().lower()
    return any(tok in s for tok in LOCKED_TOKENS)


def _sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _mb(n_bytes: int) -> float:
    return round(n_bytes / (1024 * 1024), 2)


def _gb(n_bytes: int) -> float:
    return round(n_bytes / (1024 * 1024 * 1024), 3)


def _norm_ast_dump(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    # Strip docstring and function name for structural clone detection
    body = list(node.body)
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        body = body[1:]
    if len(body) < 3:
        return ""
    clone = ast.Module(body=body, type_ignores=[])
    return hashlib.sha256(ast.dump(clone, include_attributes=False).encode("utf-8")).hexdigest()


def _analyze_python_code(root: pathlib.Path) -> dict[str, Any]:
    func_groups: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    unused_imports: list[dict[str, Any]] = []
    broken_internal: list[dict[str, Any]] = []
    module_texts: dict[str, str] = {}

    py_files: list[pathlib.Path] = []
    for cd in CODE_DIRS:
        base = root / cd
        if base.is_dir():
            for fp in sorted(base.rglob("*.py")):
                if "__pycache__" in fp.parts:
                    continue
                py_files.append(fp)
                try:
                    module_texts[fp.relative_to(root).as_posix()] = fp.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    pass

    all_text_blob = "\n".join(module_texts.values())
    # Also scan tests & viewer/workflows for script references
    extra_ref_blob = ""
    for extra_dir in ("tests", ".github", "docs"):
        eb = root / extra_dir
        if eb.is_dir():
            for fp in eb.rglob("*"):
                if fp.is_file() and fp.suffix in (".py", ".mjs", ".yml", ".yaml", ".md") and "__pycache__" not in fp.parts:
                    try:
                        extra_ref_blob += "\n" + fp.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        pass
    ref_blob = all_text_blob + "\n" + extra_ref_blob

    for fp in py_files:
        rel = fp.relative_to(root).as_posix()
        src = module_texts.get(rel, "")
        try:
            tree = ast.parse(src, filename=rel)
        except SyntaxError:
            continue

        used_names: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                used_names.add(node.id)
            elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                used_names.add(node.value.id)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                h = _norm_ast_dump(node)
                if h:
                    func_groups[h].append({
                        "file": rel,
                        "name": node.name,
                        "line": node.lineno,
                        "stmt_count": len(node.body),
                    })

        # Unused import check (skip __init__.py re-exports and __future__)
        if fp.name != "__init__.py":
            for node in tree.body:
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        bound = alias.asname or alias.name.split(".")[0]
                        if bound != "_" and bound not in used_names:
                            unused_imports.append({"file": rel, "line": node.lineno, "name": alias.name})
                elif isinstance(node, ast.ImportFrom):
                    if node.module == "__future__":
                        continue
                    for alias in node.names:
                        if alias.name == "*":
                            continue
                        bound = alias.asname or alias.name
                        if bound != "_" and bound not in used_names:
                            unused_imports.append({"file": rel, "line": node.lineno, "name": f"{node.module}.{alias.name}"})
                    # Broken internal module check for src./tools./scripts. (supports PEP 420 namespace dirs)
                    if node.module and node.level == 0 and node.module.split(".")[0] in CODE_DIRS:
                        cand_py = root.joinpath(*node.module.split(".")).with_suffix(".py")
                        cand_dir = root.joinpath(*node.module.split("."))
                        if not cand_py.is_file() and not cand_dir.is_dir():
                            broken_internal.append({"file": rel, "line": node.lineno, "module": node.module})

    dup_funcs = [
        {"ast_hash": h[:16], "count": len(items), "occurrences": items}
        for h, items in func_groups.items()
        if len(items) >= 2
    ]
    dup_funcs.sort(key=lambda x: (-x["count"], -x["occurrences"][0]["stmt_count"]))

    # Potentially unreferenced scripts in scripts/ and tools/
    unreferenced_scripts = []
    for folder in ("scripts", "tools"):
        base = root / folder
        if not base.is_dir():
            continue
        for fp in sorted(base.glob("*.py")):
            if fp.name in ("__init__.py", "storage_audit.py"):
                continue
            stem = fp.stem
            # Count references outside its own file
            other_hits = 0
            for k, txt in module_texts.items():
                if k == fp.relative_to(root).as_posix():
                    continue
                if stem in txt:
                    other_hits += 1
            if stem in extra_ref_blob:
                other_hits += 1
            if other_hits == 0:
                unreferenced_scripts.append({
                    "file": fp.relative_to(root).as_posix(),
                    "bytes": fp.stat().st_size,
                    "note": "No static references in src/, tools/, scripts/, tests/, .github/, or docs/ (verify CLI usage before removal)",
                })

    return {
        "python_files_scanned": len(py_files),
        "duplicate_function_groups": dup_funcs[:60],
        "duplicate_function_group_count": len(dup_funcs),
        "unused_imports": unused_imports[:120],
        "unused_import_count": len(unused_imports),
        "broken_internal_imports": broken_internal,
        "potentially_unreferenced_scripts": unreferenced_scripts,
    }


def run_storage_audit(root: pathlib.Path, *, hash_duplicates: bool = True) -> dict[str, Any]:
    root = root.resolve()
    total_files = 0
    total_dirs = 0
    total_bytes = 0
    skipped_locked: list[dict[str, Any]] = []

    top_dir_bytes: dict[str, int] = collections.defaultdict(int)
    top_dir_files: dict[str, int] = collections.defaultdict(int)
    dir_bytes: dict[str, int] = collections.defaultdict(int)
    dir_files: dict[str, int] = collections.defaultdict(int)
    outputs_child_bytes: dict[str, int] = collections.defaultdict(int)
    outputs_child_files: dict[str, int] = collections.defaultdict(int)

    all_file_entries: list[dict[str, Any]] = []
    by_size: dict[int, list[pathlib.Path]] = collections.defaultdict(list)
    weights_meta: list[dict[str, Any]] = []
    temp_files: list[dict[str, Any]] = []
    partial_or_empty: list[dict[str, Any]] = []

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dp = pathlib.Path(dirpath)
        rel_dir = "." if dp == root else dp.relative_to(root).as_posix()
        # Exclude .git from deep scanning (still report .git metadata size separately)
        if rel_dir == ".":
            pass
        elif rel_dir.startswith(".git/") or rel_dir == ".git":
            dirnames[:] = []
            continue
        total_dirs += 1
        if _is_locked(dp):
            skipped_locked.append({"path": rel_dir, "type": "dir", "reason": "locked_dataset_never_inspected"})
            dirnames[:] = []
            continue
        for fn in filenames:
            fp = dp / fn
            if fp.is_symlink():
                continue
            rel = fp.relative_to(root).as_posix()
            if _is_locked(fp):
                skipped_locked.append({"path": rel, "type": "file", "reason": "locked_dataset_never_inspected"})
                continue
            try:
                sz = fp.stat().st_size
            except OSError:
                continue
            total_files += 1
            total_bytes += sz
            top = rel.split("/", 1)[0] if "/" in rel else "."
            top_dir_bytes[top] += sz
            top_dir_files[top] += 1
            if rel.startswith("outputs/"):
                parts = rel.split("/")
                if len(parts) >= 2:
                    oc = parts[1]
                    outputs_child_bytes[oc] += sz
                    outputs_child_files[oc] += 1
            # Accumulate direct + ancestor directory sizes
            cur = dp
            while True:
                crel = "." if cur == root else cur.relative_to(root).as_posix()
                dir_bytes[crel] += sz
                dir_files[crel] += 1
                if cur == root:
                    break
                cur = cur.parent

            all_file_entries.append({"path": rel, "bytes": sz, "mb": _mb(sz)})
            if sz >= 1024 and fp.suffix.lower() not in WEIGHT_EXTS:
                by_size[sz].append(fp)

            if fp.suffix.lower() in WEIGHT_EXTS:
                weights_meta.append({"path": rel, "bytes": sz, "mb": _mb(sz), "name": fp.name})

            if "__pycache__" in fp.parts or ".pytest_cache" in fp.parts or fp.suffix.lower() in TEMP_EXTS:
                temp_files.append({"path": rel, "bytes": sz})

            if fp.suffix.lower() in (".partial", ".tmp") or (sz == 0 and fp.name not in ("__init__.py", ".gitkeep")):
                partial_or_empty.append({"path": rel, "bytes": sz, "reason": "partial_or_tmp" if sz > 0 else "zero_byte"})

    # .git size separately (read-only stat)
    git_bytes = 0
    git_files = 0
    git_dir = root / ".git"
    if git_dir.is_dir():
        for p in git_dir.rglob("*"):
            if p.is_file() and not p.is_symlink():
                try:
                    git_bytes += p.stat().st_size
                    git_files += 1
                except OSError:
                    pass

    # Exact SHA-256 duplicates (skip weights payloads; size-grouped)
    exact_dups: list[dict[str, Any]] = []
    glb_dups: list[dict[str, Any]] = []
    tex_shot_dups: list[dict[str, Any]] = []
    dup_wasted_bytes_total = 0
    hash_cache: dict[pathlib.Path, str] = {}

    if hash_duplicates:
        for sz, paths in by_size.items():
            if len(paths) < 2:
                continue
            by_hash: dict[str, list[pathlib.Path]] = collections.defaultdict(list)
            for fp in paths:
                try:
                    digest = _sha256_file(fp)
                    hash_cache[fp] = digest
                    by_hash[digest].append(fp)
                except OSError:
                    continue
            for digest, group in by_hash.items():
                if len(group) < 2:
                    continue
                rels = sorted(p.relative_to(root).as_posix() for p in group)
                wasted = sz * (len(group) - 1)
                dup_wasted_bytes_total += wasted
                rec = {
                    "sha256": digest,
                    "file_bytes": sz,
                    "file_mb": _mb(sz),
                    "count": len(group),
                    "wasted_bytes": wasted,
                    "wasted_mb": _mb(wasted),
                    "paths": rels,
                }
                exact_dups.append(rec)
                ext = group[0].suffix.lower()
                if ext == ".glb":
                    glb_dups.append(rec)
                elif ext in TEXTURE_EXTS:
                    tex_shot_dups.append(rec)

    exact_dups.sort(key=lambda r: -r["wasted_bytes"])
    glb_dups.sort(key=lambda r: -r["wasted_bytes"])
    tex_shot_dups.sort(key=lambda r: -r["wasted_bytes"])

    # Weight duplicate candidates by (name, exact byte size) — metadata ONLY
    w_by_sig: dict[tuple[str, int], list[dict[str, Any]]] = collections.defaultdict(list)
    for w in weights_meta:
        w_by_sig[(w["name"], w["bytes"])].append(w)
    weight_dup_candidates = [
        {"name": k[0], "bytes": k[1], "mb": _mb(k[1]), "count": len(v), "paths": [x["path"] for x in v], "note": "Metadata-only match (payload not read)"}
        for k, v in w_by_sig.items() if len(v) >= 2
    ]

    # Classify major outputs/ buckets (disjoint for non-double-counted accounting!)
    outputs = root / "outputs"
    webgl_dirs = []
    test_suite_dirs = []
    hist_engine_dirs = []
    review_items = []
    failed_runs = []
    isolated_temp_dirs = []

    if outputs.is_dir():
        for item in sorted(outputs.iterdir()):
            if _is_locked(item):
                continue
            rel = item.relative_to(root).as_posix()
            sz = dir_bytes.get(rel, item.stat().st_size if item.is_file() else 0)
            fc = dir_files.get(rel, 1 if item.is_file() else 0)
            if item.is_dir() and item.name.startswith("webgl_"):
                webgl_dirs.append({"path": rel, "files": fc, "bytes": sz, "mb": _mb(sz), "protected": is_protected_path(item, root)})
            elif item.is_dir() and item.name.startswith("test_suite_"):
                rp = item / "receipt.json"
                rstat = "missing_receipt"
                started = None
                if rp.is_file():
                    try:
                        rd = json.loads(rp.read_text(encoding="utf-8"))
                        rstat = str(rd.get("status", "unknown"))
                        started = rd.get("started_utc")
                    except Exception:
                        rstat = "unreadable_receipt"
                test_suite_dirs.append({"path": rel, "files": fc, "bytes": sz, "mb": _mb(sz), "receipt_status": rstat, "started_utc": started})
                if rstat != "passed":
                    failed_runs.append({"path": rel, "status": rstat, "bytes": sz, "mb": _mb(sz)})
            elif item.is_dir() and item.name.startswith("engine_v2_"):
                hist_engine_dirs.append({"path": rel, "files": fc, "bytes": sz, "mb": _mb(sz)})
                for sub in item.iterdir():
                    if sub.is_dir() and (sub.name.startswith("_isolated_perf_") or sub.name.startswith("_mem_loop") or sub.name.startswith("_alt_perf") or sub.name.startswith("_mem64")):
                        srel = sub.relative_to(root).as_posix()
                        isolated_temp_dirs.append({"path": srel, "files": dir_files.get(srel, 0), "bytes": dir_bytes.get(srel, 0), "mb": _mb(dir_bytes.get(srel, 0))})
            elif item.name == "review" and item.is_dir():
                for ri in sorted(item.iterdir()):
                    rrel = ri.relative_to(root).as_posix()
                    rsz = dir_bytes.get(rrel, ri.stat().st_size if ri.is_file() else 0)
                    rfc = dir_files.get(rrel, 1 if ri.is_file() else 0)
                    review_items.append({"path": rrel, "is_dir": ri.is_dir(), "files": rfc, "bytes": rsz, "mb": _mb(rsz)})

    # Non-double-counted disjoint recoverable estimate
    disposable_cache_bytes = sum(t["bytes"] for t in temp_files if not t["path"].startswith("outputs/webgl_") and not t["path"].startswith("outputs/test_suite_"))
    webgl_bytes = sum(w["bytes"] for w in webgl_dirs)
    # Keep newest 2 test_suite_* dirs; older ones are cleanup candidates
    ts_sorted = sorted(test_suite_dirs, key=lambda x: str(x.get("started_utc") or x["path"]), reverse=True)
    old_test_suites = ts_sorted[2:]
    old_ts_bytes = sum(t["bytes"] for t in old_test_suites)
    iso_temp_bytes = sum(x["bytes"] for x in isolated_temp_dirs)
    # Archivable historical review packages (keep latest freeze ZIP + complete V2.6.5)
    keep_reviews = {"v2_6_5_final_freeze_review.zip", "engine_v2_6_5_complete_review"}
    archivable_reviews = [r for r in review_items if pathlib.Path(r["path"]).name not in keep_reviews]
    archivable_review_bytes = sum(r["bytes"] for r in archivable_reviews)
    # Archivable historical engine dirs before V2.6.5 (strictly excluding isolated temp already counted!)
    keep_eng_prefix = ("engine_v2_6_5",)
    archivable_engines = [e for e in hist_engine_dirs if not pathlib.Path(e["path"]).name.startswith(keep_eng_prefix)]
    archivable_eng_names = {pathlib.Path(e["path"]).name for e in archivable_engines}
    iso_inside_archivable_bytes = sum(
        x["bytes"] for x in isolated_temp_dirs if pathlib.Path(x["path"]).parts[1] in archivable_eng_names
    )
    archivable_eng_bytes = max(0, sum(e["bytes"] for e in archivable_engines) - iso_inside_archivable_bytes)

    safe_remove_total = disposable_cache_bytes + webgl_bytes + old_ts_bytes + iso_temp_bytes
    safe_archive_total = archivable_review_bytes + archivable_eng_bytes
    combined_non_overlapping = safe_remove_total + safe_archive_total

    # Check if webgl_* dirs are referenced by any tracked doc/code/test
    webgl_refs = 0
    for sd in ("src", "tools", "scripts", "tests"):
        base = root / sd
        if base.is_dir():
            for fp in base.rglob("*.py"):
                try:
                    t = fp.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                if any(pathlib.Path(w["path"]).name in t for w in webgl_dirs):
                    webgl_refs += 1

    code_audit = _analyze_python_code(root)

    top_50_files = sorted(all_file_entries, key=lambda x: -x["bytes"])[:50]
    top_50_dirs = [
        {"path": p, "files": dir_files[p], "bytes": b, "mb": _mb(b)}
        for p, b in sorted(dir_bytes.items(), key=lambda kv: -kv[1])
        if p != "."
    ][:50]
    major_dirs = [
        {"dir": d, "files": top_dir_files[d], "bytes": b, "mb": _mb(b), "gb": _gb(b)}
        for d, b in sorted(top_dir_bytes.items(), key=lambda kv: -kv[1])
    ]
    major_outputs = [
        {"dir": f"outputs/{d}", "files": outputs_child_files[d], "bytes": b, "mb": _mb(b), "gb": _gb(b)}
        for d, b in sorted(outputs_child_bytes.items(), key=lambda kv: -kv[1])
    ]

    return {
        "schema": "w2w_project_cleanup_stage_a_v1",
        "mode": "read_only_audit_nothing_deleted_or_moved",
        "project_root": str(root),
        "totals": {
            "total_files_excluding_git": total_files,
            "total_dirs_excluding_git": total_dirs,
            "total_bytes_excluding_git": total_bytes,
            "total_mb_excluding_git": _mb(total_bytes),
            "total_gb_excluding_git": _gb(total_bytes),
            "git_files": git_files,
            "git_bytes": git_bytes,
            "git_mb": _mb(git_bytes),
            "combined_with_git_gb": _gb(total_bytes + git_bytes),
        },
        "skipped_locked_count": len(skipped_locked),
        "skipped_locked": skipped_locked,
        "major_directories": major_dirs,
        "major_outputs_children": major_outputs,
        "largest_50_files": top_50_files,
        "largest_50_folders": top_50_dirs,
        "duplicate_summary": {
            "exact_duplicate_groups": len(exact_dups),
            "exact_duplicate_wasted_bytes": dup_wasted_bytes_total,
            "exact_duplicate_wasted_mb": _mb(dup_wasted_bytes_total),
            "duplicate_glb_groups": len(glb_dups),
            "duplicate_glb_wasted_mb": _mb(sum(g["wasted_bytes"] for g in glb_dups)),
            "duplicate_texture_screenshot_groups": len(tex_shot_dups),
            "duplicate_texture_screenshot_wasted_mb": _mb(sum(g["wasted_bytes"] for g in tex_shot_dups)),
        },
        "top_100_exact_duplicates": exact_dups[:100],
        "duplicate_glb_exports": glb_dups[:100],
        "duplicate_textures_and_screenshots": tex_shot_dups[:100],
        "model_weights_metadata": {
            "count": len(weights_meta),
            "total_mb": _mb(sum(w["bytes"] for w in weights_meta)),
            "items": sorted(weights_meta, key=lambda x: -x["bytes"]),
            "size_name_duplicate_candidates": weight_dup_candidates,
        },
        "historical_engine_outputs": hist_engine_dirs,
        "test_suite_directories": ts_sorted,
        "webgl_test_directories": {
            "count": len(webgl_dirs),
            "total_bytes": webgl_bytes,
            "total_mb": _mb(webgl_bytes),
            "referenced_in_code_or_tests": webgl_refs,
            "disposable_assessment": "likely_disposable_ephemeral_webgl_test_runs" if webgl_refs == 0 else "check_references",
            "items": webgl_dirs,
        },
        "isolated_temp_perf_and_soak_dirs": isolated_temp_dirs,
        "failed_and_incomplete_outputs": {
            "failed_test_suites": failed_runs,
            "partial_or_zero_byte_count": len(partial_or_empty),
            "partial_or_zero_byte_sample": partial_or_empty[:100],
        },
        "historical_review_packages": review_items,
        "temp_files_summary": {
            "count": len(temp_files),
            "total_mb": _mb(sum(t["bytes"] for t in temp_files)),
        },
        "code_duplication_and_dependencies": code_audit,
        "recoverable_storage_non_double_counted": {
            "note": "Disjoint priority buckets; zero double counting between removal, archive, and duplicate totals.",
            "potentially_safe_to_remove": {
                "disposable_python_pytest_caches_mb": _mb(disposable_cache_bytes),
                "ephemeral_webgl_test_dirs_mb": _mb(webgl_bytes),
                "old_test_suite_dirs_mb": _mb(old_ts_bytes),
                "isolated_perf_and_soak_temp_runs_mb": _mb(iso_temp_bytes),
                "subtotal_bytes": safe_remove_total,
                "subtotal_mb": _mb(safe_remove_total),
                "subtotal_gb": _gb(safe_remove_total),
            },
            "safe_to_archive_off_workspace": {
                "historical_review_packages_mb": _mb(archivable_review_bytes),
                "historical_engine_outputs_mb": _mb(archivable_eng_bytes),
                "subtotal_bytes": safe_archive_total,
                "subtotal_mb": _mb(safe_archive_total),
                "subtotal_gb": _gb(safe_archive_total),
            },
            "combined_non_overlapping_bytes": combined_non_overlapping,
            "combined_non_overlapping_mb": _mb(combined_non_overlapping),
            "combined_non_overlapping_gb": _gb(combined_non_overlapping),
            "exact_dup_wasted_mb_for_reference_may_overlap_above": _mb(dup_wasted_bytes_total),
        },
        "recommended_long_term_layout": {
            "protected_core": [
                "src/, viewer/, tools/, scripts/, tests/, docs/, schemas/",
                "assets_cc0/ (immutable CC0 textures/models)",
                "private_eval/ (gitignored local GT measurements)",
                "outputs/colab/*/recovery/*/inference/ & outputs/external_test_01/*/inference/ (expensive GPU predictions)",
                "outputs/colab_baseline_riwljr4z/ (historical anchor baseline)",
                "outputs/release_candidates/v2_6_5/ (frozen candidate)",
            ],
            "archive_tier": [
                "outputs/engine_v2_2..v2_6_4/ -> external cold archive",
                "outputs/review/older_packages/ -> external cold archive (keep latest freeze ZIP locally)",
            ],
            "ephemeral_tier": [
                "outputs/webgl_*, old outputs/test_suite_*, outputs/*/_isolated_perf_*, __pycache__, .pytest_cache",
            ],
        },
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Read-only Walk2World Project Cleanup Stage A storage & duplication audit.")
    ap.add_argument("--root", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent.parent)
    ap.add_argument("--json-out", type=pathlib.Path, default=None)
    ap.add_argument("--no-hash", action="store_true", help="Skip SHA-256 duplicate hashing.")
    args = ap.parse_args(argv)

    rep = run_storage_audit(args.root, hash_duplicates=not args.no_hash)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print(json.dumps({
        "totals": rep["totals"],
        "duplicate_summary": rep["duplicate_summary"],
        "webgl_test_directories": {k: v for k, v in rep["webgl_test_directories"].items() if k != "items"},
        "recoverable_storage_non_double_counted": rep["recoverable_storage_non_double_counted"],
        "skipped_locked_count": rep["skipped_locked_count"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

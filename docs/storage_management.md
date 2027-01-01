# Walk2World Storage Management Guide

## 1. Output Classification Taxonomy (`tools/output_catalog.py`)

| Category | Protection | Retention Policy |
|---|---|---|
| `inference` | Protected | Keep permanently (`outputs/colab/`, `outputs/external_test_01/`) |
| `baseline` | Protected | Keep permanently (`outputs/colab_baseline_riwljr4z/`) |
| `active_release` | Protected | Keep permanently (`outputs/release_candidates/`, `outputs/engine_v2_6_5_20261226/`) |
| `reusable_cache` | Protected | Preserve derivative texture caches across benchmarks |
| `protected` | Protected | Local-only private evaluation (`private_eval/`, `outputs/private_eval_reports/`) |
| `review_package` | Protected | Keep latest freeze ZIP locally; archive older ZIPs after approval |
| `historical` | Archive candidate | Keep in place until explicit cold-archive migration approval |
| `temporary_test` | Quarantine candidate | Ephemeral `outputs/webgl_*` browser runs |
| `temporary_export` | Partial dedup candidate | Keep `report.json` + unique GLBs; quarantine byte-identical dup GLBs |
| `benchmark_evidence` | Retention window | Keep raw JSON/receipts; keep newest 2 `test_suite_*` runs |
| `user_project` | Protected | Never remove automatically |

## 2. Preventing Future Accumulation

1. Route repeated perf/memory/soak trials to a single explicit scratch folder per benchmark session and preserve only JSON summaries, receipts, and derivative texture caches.
2. Never overwrite or delete derivative texture caches inside isolated benchmarks without approval.
3. Deduplicate repeated saved-export validation GLBs by keeping one canonical copy + unique signatures + all `report.json` files.
4. Keep review packages uniquely named (`<release>_final_freeze_review.zip`) and avoid storing duplicate uncompressed GLB folders unless actively inspecting them.
5. Run `python -m tools.storage_audit --json-out ...` and `python -m tools.output_catalog --json-out ...` periodically (read-only). No scheduled or background automatic deletion is enabled.

## 3. Deferred Minor Source Cleanup Proposal (Phase 7 — Not Executed)

To preserve frozen V2.6.5 RC1 (`ae432ef`) identity, no reconstruction source files were edited in Stage B. Future maintenance candidate (for V2.7+):
- Consider consolidating duplicate `_sha256_file` helpers (`evaluation/pipeline_eval.py`, `texture_cache.py`, `storage_audit.py`) into one utility helper.
- Review `_wall_points` (`production_path_bench.py`) vs `_wall_pts` (`production_path_suite.py`).
- Prune the `8` minor unused imports flagged by `tools/storage_audit.py` during the next non-frozen branch.

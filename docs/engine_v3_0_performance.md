# Walk2World Engine V3.0 Alpha — Performance, Caching & Telemetry

## 1. Root Cause of V2.8.2 `stages_s = {}` / `texture_cache = null`

Audit of `outputs/engine_v2_8_2_20270102/` proved all 4 individual `run_manifest.json` files **did** record valid `stages[name]["runtime_seconds"]` and `texture_cache` (`w2w_tex_cache_v2`, `hit: True`, `46–71` files restored):
- `room_01`: `geometry 5.11 s`, `textures 0.81 s`, `export 3.90 s`, `quality 0.15 s`
- `room_02`: `geometry 4.32 s`, `textures 1.46 s`, `export 5.66 s`, `quality 0.18 s`
- `friend_bedroom_01`: `geometry 5.28 s`, `textures 0.92 s`, `export 3.51 s`, `quality 0.15 s`
- `friend_bedroom_02`: `geometry 4.24 s`, `textures 0.93 s`, `export 3.96 s`, `quality 0.19 s`

The V2.8.2 aggregation script queried missing top-level `stages_s` fields.

**Fix applied in `src/pipeline_runner.py`**: `run_project()` now always writes top-level `stages_s`, `performance` (`stages_s`, `total_s`, `post_run_rss_mb`, `peak_wset_mb`), and non-null `texture_cache` (explicit `texture_cache_disabled` when off).

## 2. Incremental Multi-Room Pipeline (`src/house_pipeline.py`)

- Per-window cache namespace with SHA-256 input, config & algorithm-version fingerprints (`w2w_house_pipe_v3_alpha_1`).
- Atomic temp-file + `flush()` + `os.fsync()` + `os.replace()` checkpoint writes.
- Verified corruption recovery (`S30`: `corrupt_checkpoint_json` detected and cleanly rebuilt).
- Verified partial-failure resume (`S29`: injected failure on `r2` → rerun reuses `r1` with `1 hit / 1 miss`).

## 3. Measured Synthetic House Benchmark (`house_perf_and_cache_parity.json`)

| Run | Total Time (s) | Cache Hits / Misses | Identical Outputs |
| --- | ---: | ---: | --- |
| `connected_4room` (cold + GLB export) | `0.20096 s` | `0 / 4` | baseline |
| `connected_4room` (warm, manifest/nav) | `0.15859 s` | `4 / 4` | **`True`** |

All 4 authorized raw AI inference caches verified healthy via `tools/cache_audit.py --verify-inference` (`0` deleted, `0` corrupt, `0` digest mismatches).

# Walk2World Engine V3.0 Alpha 3 — Production Multi-Window GPU Worker

**Entrypoint**: `tools/multi_window_gpu_worker.py` (`523d914`)  
**Status**: Implemented & CPU dependency-injection verified; **live T4 execution remains UNTESTED pending explicit single-session authorization**.

## 1. Real Callback Wiring

`build_real_gpu_callbacks()` delegates strictly to:
- `vggt`: `src/gpu_inference.py::geometry` (per window, sequential VRAM check `>= 8.5 GiB` for `conservative`, `>= 10.5 GiB` for `balanced`/`high_detail`)
- `dino`: `src/gpu_inference.py::detect` (deduplicated once per unique `global_frame_id`)
- `sam`: `src/gpu_inference.py::segment` (deduplicated once per unique `global_frame_id`)

Every callback executes `gc.collect()` + `torch.cuda.empty_cache()` in cleanup. `torch` and model libraries are imported lazily so CPU preflight works with zero GPU installed.

## 2. Hard Safety Gates Verified (`tests/test_engine_v3_0_alpha3_m3.py`)

- Missing `AUTHORIZED_SINGLE_T4_*` token → `PermissionError`
- `production=True` with `backend="mock"` or `"replay"` → `ValueError` (no silent mock fallback!)
- Non-40-char SHA model revisions → `ValueError`
- Missing model directory → `FileNotFoundError` **before** inference
- Missing required callback → `ValueError`
- Duplicate/empty `global_frame_id` → `ValueError`

## 3. Exact Future Command (DO NOT RUN WITHOUT AUTHORIZATION)

```bash
python -m tools.multi_window_gpu_worker --run-dir <dir> --frames-json <json> --profile conservative --weights-dir <dir> --revisions-json <json> --auth-token AUTHORIZED_SINGLE_T4_<id> --production
```

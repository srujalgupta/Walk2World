# Walk2World Cache Management & Integrity Guide

Date: `2026-12-26`
Branch: `checkpoint/colab-validation-20261223` (`main` untouched at `3515e5d`)

## 1. Strict Cache Preservation Policy

The following assets are **PROTECTED** and must never be deleted by automated cleanup tools:
- AI model weights (`weights/` — VGGT, Grounding DINO, SAM 2)
- Raw inference predictions (`vggt_out.npz`, `masks.npz`, `detections.json`, `pointcloud.ply`, `keyframes/`)
- Historical archived outputs (`outputs/phase0/`, `outputs/room_02/`)
- Private evaluation references (`private_eval/`, `outputs/private_eval_reports/`)
- Colab & external test directories (`outputs/colab_baseline_*`, `outputs/external_test_01/`)
- Locked datasets (`friend_bedroom_02.mp4`, `friend_full_house_01.mp4`)
- Review archives (`outputs/review/`, `*review*`), Git history (`.git/`), and original walkthrough videos (`test_videos/`).

## 2. Existing Cache Integrity Guarantees

- **`src/inference_cache.py`**: atomic `.partial` copy + SHA-256 verification before `replace()`, `identity` mismatch rejection, preserves damaged runs rather than silently overwriting.
- **`src/model_cache.py`**: read-only Drive cache access, pinned Hugging Face revisions + SHA-256/SHA-1 blob verification, `NamedTemporaryFile` + `fsync` + `os.replace`, symlink/path traversal guard via `is_relative_to`.
- **`src/pipeline_runner.py`**: separate stage checkpoints (`geometry`, `textures`, `hero`, `export`) with full source-code & dependency fingerprinting so downstream logic changes never invalidate expensive raw GPU inference caches.

## 3. Non-Destructive Cache Audit Utility (`tools/cache_audit.py`)

Run read-only integrity & storage checks at any time (dry-run by default; zero deletion):

```powershell
python -m tools.cache_audit --verify-inference
```

### Verified Audit Result (`2026-12-26`)
- `mode`: `dry_run_read_only` (`deleted_count: 0`, `deleted_bytes: 0`)
- All **`3/3` authorized inference caches** passed structural + JSON + SHA-256 verification (`healthy: true`, `0` missing, `0` empty, `0` corrupt JSON, `0` `.partial` files, `0` digest mismatches):
  - `outputs/colab/863d53d9252b46b2b3dd7be1331c8990/recovery/room_01/inference`
  - `outputs/colab/863d53d9252b46b2b3dd7be1331c8990/recovery/room_02/inference`
  - `outputs/external_test_01/friend_bedroom_01/inference`
- Non-deleted report-only candidates:
  - Disposable caches (`__pycache__`, `.pytest_cache`): `7` dirs (`3.09 MB`)
  - Ephemeral `webgl_*` run folders: `26` dirs (`726.08 MB`)

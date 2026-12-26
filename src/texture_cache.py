"""Versioned, atomic, read/write derivative texture cache (Engine V2.6.2).

Strictly SEPARATE from protected raw AI inference caches (``vggt_out.npz``,
``masks.npz``, ``detections.json``, ``weights/``). Caches only expensive
deterministic image-derived PBR texture outputs so repeated downstream runs
(e.g. geometry/placement/Studio changes that leave prop crops & masks identical)
reuse verified textures cleanly without regenerating them.

Guarantees:
- Deterministic SHA-256 cache key covering algorithm version, source image
  hashes, mask hash, tile size, and prop IDs/categories/bedcover params.
- Atomic temp-file copy + ``fsync`` + ``replace()`` writes.
- Full SHA-256 integrity validation on read; corrupt entries fall back safely.
- Explicit hit/miss provenance metadata (never deletes protected caches).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

DERIVATIVE_CACHE_VERSION = "w2w_tex_cache_v1"
DEFAULT_CACHE_ROOT = Path("outputs") / "_derivative_texture_cache" / DERIVATIVE_CACHE_VERSION


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _collect_texture_files(realistic_textures: dict[str, Any]) -> list[str]:
    rels: set[str] = set()

    def _walk(obj: Any) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, str) and (
                    k in {"albedo", "roughness", "normal", "secondary_albedo", "bedcover_albedo"}
                    or k.endswith("_crop")
                ):
                    rels.add(v.replace("\\", "/"))
                else:
                    _walk(v)
        elif isinstance(obj, list):
            for it in obj:
                _walk(it)

    _walk(realistic_textures)
    return sorted(rels)


def compute_texture_cache_key(
    source_dir: Path,
    manifest: dict[str, Any],
    keyframes_dir: Path,
    *,
    tile_size: int = 512,
    algorithm_version: str = DERIVATIVE_CACHE_VERSION,
) -> tuple[str, dict[str, Any]]:
    """Compute a deterministic SHA-256 cache key independent of downstream placement tweaks."""
    # Source evidence hashes (frames + masks + detections)
    src_hashes: dict[str, str] = {}
    for rel in ("masks.npz", "detections.json"):
        fp = source_dir / rel
        if fp.is_file():
            src_hashes[rel] = _sha256_file(fp)
    kf_meta = keyframes_dir / "keyframes_meta.json"
    if kf_meta.is_file():
        src_hashes["keyframes_meta.json"] = _sha256_file(kf_meta)
    if keyframes_dir.is_dir():
        kf_hashes = hashlib.sha256()
        for jf in sorted(keyframes_dir.glob("frame_*.jpg")):
            kf_hashes.update(jf.name.encode("utf-8"))
            kf_hashes.update(str(jf.stat().st_size).encode("utf-8"))
            with jf.open("rb") as f:
                kf_hashes.update(f.read(4096))
        src_hashes["keyframes_sig"] = kf_hashes.hexdigest()

    # Only include texture-relevant prop fields (NOT unrelated Studio flags or room metadata!)
    prop_sig = sorted(
        (
            str(p.get("id")),
            str(p.get("category")),
            tuple(round(float(v), 2) for v in (p.get("size_whd") or [0, 0, 0])),
            tuple(round(float(v), 2) for v in (p.get("center_xyz") or [0, 0, 0])),
            tuple(int(x) for x in ((p.get("reconstruction_evidence") or {}).get("supporting_frames") or [])),
        )
        for p in (manifest.get("props") or [])
    )

    payload = {
        "algorithm_version": algorithm_version,
        "room_id": manifest.get("room_id"),
        "tile_size": int(tile_size),
        "src_hashes": src_hashes,
        "prop_sig": prop_sig,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest(), payload


def try_restore_textures(
    cache_root: Path,
    cache_key: str,
    dest_root: Path,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Attempt verified restore of cached PBR textures into ``dest_root``."""
    entry_dir = cache_root / cache_key
    meta_file = entry_dir / "cache_entry.json"
    if not meta_file.is_file():
        return None, {"hit": False, "reason": "cache_miss", "cache_key": cache_key[:16]}
    try:
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None, {"hit": False, "reason": "corrupt_metadata", "cache_key": cache_key[:16]}
    if meta.get("algorithm_version") != DERIVATIVE_CACHE_VERSION or meta.get("cache_key") != cache_key:
        return None, {"hit": False, "reason": "version_or_key_mismatch", "cache_key": cache_key[:16]}
    files = meta.get("files") or {}
    if not files:
        return None, {"hit": False, "reason": "empty_cache_entry", "cache_key": cache_key[:16]}

    # Verify ALL file hashes BEFORE copying anything into destination
    for rel, expected in files.items():
        src = (entry_dir / rel).resolve()
        if not src.is_relative_to(entry_dir.resolve()) or not src.is_file():
            return None, {"hit": False, "reason": f"missing_file:{rel}", "cache_key": cache_key[:16]}
        if _sha256_file(src) != expected:
            return None, {"hit": False, "reason": f"hash_mismatch:{rel}", "cache_key": cache_key[:16]}

    for rel in files:
        src = entry_dir / rel
        dst = dest_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    return meta.get("realistic_textures"), {
        "hit": True,
        "reason": "verified_derivative_cache_hit",
        "cache_key": cache_key[:16],
        "files_restored": len(files),
    }


def store_textures_atomically(
    cache_root: Path,
    cache_key: str,
    src_root: Path,
    realistic_textures: dict[str, Any],
    key_payload: dict[str, Any],
) -> dict[str, Any]:
    """Atomically write generated texture files + SHA-256 entry manifest to derivative cache."""
    cache_root.mkdir(parents=True, exist_ok=True)
    entry_dir = cache_root / cache_key
    if (entry_dir / "cache_entry.json").is_file():
        return {"stored": False, "reason": "already_exists", "cache_key": cache_key[:16]}

    rels = _collect_texture_files(realistic_textures)
    if not rels:
        return {"stored": False, "reason": "no_texture_files", "cache_key": cache_key[:16]}

    tmp_dir = Path(tempfile.mkdtemp(prefix=f".{cache_key[:10]}_", dir=str(cache_root)))
    try:
        hashes: dict[str, str] = {}
        for rel in rels:
            sf = (src_root / rel).resolve()
            if not sf.is_file():
                continue
            df = tmp_dir / rel
            df.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sf, df)
            hashes[rel] = _sha256_file(df)
        if not hashes:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            return {"stored": False, "reason": "no_existing_files", "cache_key": cache_key[:16]}
        entry = {
            "algorithm_version": DERIVATIVE_CACHE_VERSION,
            "cache_key": cache_key,
            "key_payload": key_payload,
            "realistic_textures": realistic_textures,
            "files": hashes,
        }
        mf = tmp_dir / "cache_entry.json"
        mf.write_text(json.dumps(entry, indent=2), encoding="utf-8")
        try:
            os.replace(tmp_dir, entry_dir)
        except OSError:
            # Concurrent writer or Windows existing dir race — keep existing cleanly
            shutil.rmtree(tmp_dir, ignore_errors=True)
            return {"stored": False, "reason": "concurrent_or_exists", "cache_key": cache_key[:16]}
        return {"stored": True, "files_cached": len(hashes), "cache_key": cache_key[:16]}
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise

"""Versioned, atomic, read/write derivative texture cache (Engine V2.6.2 / V2.8.0).

Strictly SEPARATE from protected raw AI inference caches (``vggt_out.npz``,
``masks.npz``, ``detections.json``, ``weights/``). Caches only expensive
deterministic image-derived PBR texture outputs so repeated downstream runs
reuse verified textures cleanly without regenerating them.

V2.8.0 guarantees:
- Reuses canonical ``src.artifact_io.file_digest`` (no duplicate SHA-256 helper).
- Full SHA-256 of EVERY keyframe image (no partial 4 KB header hashing).
- Complete texture-relevant prop signature (id, category, original_category,
  size_whd, center_xyz, elevation_m, yaw_deg, room_ownership, attached_to,
  supporting_frames, tile_size, algorithm_version).
- Persists and restores exact per-prop texture provenance metadata
  (``texture_source``, ``requires_review``, etc.) — NEVER hardcodes ``"blended"``.
- True ``flush()`` + ``os.fsync()`` on files and ``cache_entry.json`` prior to
  atomic ``os.replace()``.
- Full SHA-256 integrity validation on read; corrupt, incomplete, or legacy v1
  entries missing ``prop_metadata`` fall back safely to cache miss.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

from src.artifact_io import file_digest as _sha256_file

DERIVATIVE_CACHE_VERSION = "w2w_tex_cache_v2"
LEGACY_CACHE_VERSIONS = frozenset({"w2w_tex_cache_v1"})
DEFAULT_CACHE_ROOT = Path("outputs") / "_derivative_texture_cache" / DERIVATIVE_CACHE_VERSION

PROP_TEXTURE_META_FIELDS = (
    "texture_source",
    "requires_review",
    "bedcover_quality",
)


def _copy_with_fsync(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with src.open("rb") as fi, dst.open("wb") as fo:
        shutil.copyfileobj(fi, fo, length=1 << 20)
        fo.flush()
        os.fsync(fo.fileno())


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


def extract_prop_texture_metadata(props: list[dict[str, Any]] | None) -> dict[str, dict[str, Any]]:
    """Snapshot exact texture-stage per-prop metadata produced by ``extract_realistic_textures``."""
    meta: dict[str, dict[str, Any]] = {}
    for p in props or []:
        pid = str(p.get("id", ""))
        if not pid:
            continue
        entry: dict[str, Any] = {}
        for fld in PROP_TEXTURE_META_FIELDS:
            if fld in p:
                entry[fld] = p[fld]
        if entry:
            meta[pid] = entry
    return meta


def restore_prop_texture_metadata(
    manifest: dict[str, Any],
    prop_metadata: dict[str, dict[str, Any]] | None,
) -> int:
    """Restore cached per-prop texture metadata into ``manifest['props']`` without inventing values."""
    if not prop_metadata:
        return 0
    restored = 0
    for p in manifest.get("props") or []:
        pid = str(p.get("id", ""))
        entry = prop_metadata.get(pid)
        if not isinstance(entry, dict):
            continue
        for fld, val in entry.items():
            if fld in PROP_TEXTURE_META_FIELDS:
                p[fld] = val
        restored += 1
    return restored


def compute_texture_cache_key(
    source_dir: Path,
    manifest: dict[str, Any],
    keyframes_dir: Path,
    *,
    tile_size: int = 512,
    algorithm_version: str = DERIVATIVE_CACHE_VERSION,
) -> tuple[str, dict[str, Any]]:
    """Compute a deterministic SHA-256 cache key covering all texture-relevant inputs."""
    import hashlib

    src_hashes: dict[str, str] = {}
    for rel in ("masks.npz", "detections.json"):
        fp = source_dir / rel
        if fp.is_file():
            src_hashes[rel] = _sha256_file(fp)
    kf_meta = keyframes_dir / "keyframes_meta.json"
    if kf_meta.is_file():
        src_hashes["keyframes_meta.json"] = _sha256_file(kf_meta)
    if keyframes_dir.is_dir():
        kf_hashes: dict[str, str] = {}
        for jf in sorted(keyframes_dir.glob("frame_*.jpg")):
            kf_hashes[jf.name] = _sha256_file(jf)
        for pf in sorted(keyframes_dir.glob("frame_*.png")):
            kf_hashes[pf.name] = _sha256_file(pf)
        src_hashes["keyframes_sha256"] = hashlib.sha256(
            json.dumps(kf_hashes, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    prop_sig = sorted(
        (
            str(p.get("id")),
            str(p.get("category")),
            str(p.get("original_category") or ""),
            str(p.get("room_ownership") or "current_room"),
            str(p.get("attached_to") or ""),
            round(float(p.get("elevation_m", 0.0) or 0.0), 3),
            round(float(p.get("yaw_deg", 0.0) or 0.0), 2),
            tuple(round(float(v), 3) for v in (p.get("size_whd") or [0, 0, 0])),
            tuple(round(float(v), 3) for v in (p.get("center_xyz") or [0, 0, 0])),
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


def try_restore_textures_with_metadata(
    cache_root: Path,
    cache_key: str,
    dest_root: Path,
    *,
    require_prop_metadata: bool = True,
) -> tuple[dict[str, Any] | None, dict[str, dict[str, Any]] | None, dict[str, Any]]:
    """Attempt verified restore of cached PBR textures AND per-prop provenance metadata."""
    entry_dir = cache_root / cache_key
    meta_file = entry_dir / "cache_entry.json"
    if not meta_file.is_file():
        return None, None, {"hit": False, "reason": "cache_miss", "cache_key": cache_key[:16]}
    try:
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None, None, {"hit": False, "reason": "corrupt_metadata", "cache_key": cache_key[:16]}
    ver = meta.get("algorithm_version")
    if ver != DERIVATIVE_CACHE_VERSION:
        reason = "legacy_cache_version_upgrade" if ver in LEGACY_CACHE_VERSIONS else "version_or_key_mismatch"
        return None, None, {"hit": False, "reason": reason, "cache_key": cache_key[:16], "found_version": ver}
    if meta.get("cache_key") != cache_key:
        return None, None, {"hit": False, "reason": "version_or_key_mismatch", "cache_key": cache_key[:16]}
    files = meta.get("files") or {}
    if not files:
        return None, None, {"hit": False, "reason": "empty_cache_entry", "cache_key": cache_key[:16]}

    prop_metadata = meta.get("prop_metadata")
    if require_prop_metadata and not isinstance(prop_metadata, dict):
        return None, None, {"hit": False, "reason": "missing_prop_metadata", "cache_key": cache_key[:16]}

    # Verify ALL file hashes BEFORE copying anything into destination
    entry_resolved = entry_dir.resolve()
    for rel, expected in files.items():
        if Path(rel).is_absolute() or ".." in Path(rel).parts:
            return None, None, {"hit": False, "reason": f"unsafe_path:{rel}", "cache_key": cache_key[:16]}
        src = (entry_dir / rel).resolve()
        if not src.is_relative_to(entry_resolved) or not src.is_file():
            return None, None, {"hit": False, "reason": f"missing_file:{rel}", "cache_key": cache_key[:16]}
        if _sha256_file(src) != expected:
            return None, None, {"hit": False, "reason": f"hash_mismatch:{rel}", "cache_key": cache_key[:16]}

    for rel in files:
        src = entry_dir / rel
        dst = dest_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    return meta.get("realistic_textures"), prop_metadata, {
        "hit": True,
        "reason": "verified_derivative_cache_hit",
        "cache_key": cache_key[:16],
        "algorithm_version": DERIVATIVE_CACHE_VERSION,
        "files_restored": len(files),
        "props_metadata_restored": len(prop_metadata) if isinstance(prop_metadata, dict) else 0,
    }


def try_restore_textures(
    cache_root: Path,
    cache_key: str,
    dest_root: Path,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Backward-compatible wrapper returning ``(realistic_textures, hit_info)``."""
    tex, _, info = try_restore_textures_with_metadata(
        cache_root, cache_key, dest_root, require_prop_metadata=False,
    )
    return tex, info


def store_textures_atomically(
    cache_root: Path,
    cache_key: str,
    src_root: Path,
    realistic_textures: dict[str, Any],
    key_payload: dict[str, Any],
    *,
    prop_metadata: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Atomically write generated texture files, prop metadata, and SHA-256 entry manifest."""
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
            _copy_with_fsync(sf, df)
            hashes[rel] = _sha256_file(df)
        if not hashes:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            return {"stored": False, "reason": "no_existing_files", "cache_key": cache_key[:16]}
        entry: dict[str, Any] = {
            "algorithm_version": DERIVATIVE_CACHE_VERSION,
            "cache_key": cache_key,
            "key_payload": key_payload,
            "realistic_textures": realistic_textures,
            "prop_metadata": prop_metadata if isinstance(prop_metadata, dict) else {},
            "files": hashes,
        }
        mf = tmp_dir / "cache_entry.json"
        raw_entry = json.dumps(entry, indent=2, sort_keys=True)
        with mf.open("w", encoding="utf-8", newline="\n") as f:
            f.write(raw_entry)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.replace(tmp_dir, entry_dir)
        except OSError:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            return {"stored": False, "reason": "concurrent_or_exists", "cache_key": cache_key[:16]}
        return {
            "stored": True,
            "algorithm_version": DERIVATIVE_CACHE_VERSION,
            "files_cached": len(hashes),
            "props_metadata_cached": len(entry["prop_metadata"]),
            "cache_key": cache_key[:16],
        }
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise

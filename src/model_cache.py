"""Read existing Drive caches without modifying or downloading model files."""
import hashlib
from pathlib import Path
import os
import tempfile


# Hugging Face model revision metadata. Git blob IDs for text, SHA-256 for LFS.
REVISIONS = {
    "vggt": "ebb29a532abe92960eeb6903a5530f16990ef4ab",
    "dino": "a2bb814dd30d776dcf7e30523b00659f4f141c71",
    "sam": "ee5bba1d82bb8749febdf90f45e84b687142ba03"
}
FILES = {
    "vggt": {
        "config.json": "a974d30bbbf104dbe14e5c4304efcbcdd66dea5d",
        "model.safetensors": "2b766b284359bc47ce26be107254621f685b758a0282082ff109f3ff02788b53"
    },
    "dino": {
        "added_tokens.json": "f84095a3e2962f44bdd2f865e4333c35ae95d73f",
        "config.json": "521abd71ae4ca275a31ea98bc68bd3e41450188c",
        "model.safetensors": "1a2412ef99bd74bcd3c2a246fa1e48581f8889a1300c9051974741314fc042f3",
        "preprocessor_config.json": "5cb45d963917ed130ce46a93204b349cbec21131",
        "special_tokens_map.json": "a8b3208c2884c4efb86e49300fdd3dc877220cdf",
        "tokenizer.json": "688882a79f44442ddc1f60d70334a7ff5df0fb47",
        "tokenizer_config.json": "ed97a84add5f9b2091e756765ad3ba087a345e17",
        "vocab.txt": "fb140275c155a9c7c5a3b3e0e77a9e839594a938"
    },
    "sam": {
        "config.json": "be32655f86eff2add48c6f0b234187ca83df32bd",
        "model.safetensors": "0a4067b11ce1e23d5229203f11c718a823060d15a4b23fa2372a7d4b77cbbc60",
        "preprocessor_config.json": "8499e53cb79bf1786a890021550e6994b9808f39",
        "processor_config.json": "7556f607c3581a19f545de09d8b3fc98502b9f36"
    }
}

FOLDERS = {"vggt":"vggt_1b_commercial","dino":"grounding_dino_tiny","sam":"sam2_1_hiera_small"}


def _stream_digest(reader, expected, writer=None):
    """Hash bounded chunks, optionally copying the same bytes to a staging file."""
    digest = hashlib.sha256() if len(expected) == 64 else hashlib.sha1(usedforsecurity=False)
    if len(expected) != 64:
        digest.update(f"blob {os.fstat(reader.fileno()).st_size}\0".encode())
    while chunk := reader.read(4 * 1024**2):
        digest.update(chunk)
        if writer is not None:
            writer.write(chunk)
    return digest.hexdigest()


def cached_files(weights, key, repo, revision, dest):
    """Publish only verified local files; a failed copy cannot poison retries.

    Source caches are read-only. A valid destination is reused. Invalid local
    files are replaced only after a matching source has been fully copied.
    Temporary files owned by this invocation are cleaned even on interruption;
    abandoned files from a killed process are never candidates for reuse.
    """
    base = weights / FOLDERS[key]
    if revision != REVISIONS[key] or not base.is_dir():
        return None
    dest.mkdir(parents=True, exist_ok=True)
    cache = base / ("models--" + repo.replace("/", "--"))
    for name, expected in FILES[key].items():
        target = dest / name
        if target.is_file():
            with target.open("rb") as reader:
                if _stream_digest(reader, expected) == expected:
                    continue
        sources = [base / name] if key == "vggt" else [
            cache / "blobs" / expected, cache / "snapshots" / revision / name]
        if len(expected) == 64 and key != "vggt":
            sources.extend(sorted((base / "blobs").glob("*/*")))
        rejected = False
        for source in sources:
            if not source.is_file() or not source.resolve().is_relative_to(base.resolve()):
                continue
            temp = None
            try:
                with source.open("rb") as reader, tempfile.NamedTemporaryFile(
                    mode="wb", prefix="." + name + ".", suffix=".partial",
                    dir=dest, delete=False,
                ) as writer:
                    temp = Path(writer.name)
                    digest = _stream_digest(reader, expected, writer)
                    writer.flush()
                    os.fsync(writer.fileno())
                if digest != expected:
                    rejected = True
                    continue
                os.replace(temp, target)
                break
            finally:
                if temp is not None:
                    temp.unlink(missing_ok=True)
        else:
            if rejected or target.exists():
                raise ValueError(f"No cached {key} file matches the pinned revision: {name}")
            raise FileNotFoundError(f"Missing verified {key} file {name}")
    return str(dest)

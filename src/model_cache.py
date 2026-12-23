"""Read existing Drive caches without modifying or downloading model files."""
import hashlib
from pathlib import Path
import shutil

from src.artifact_io import file_digest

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


def cached_files(weights, key, repo, revision, dest):
    """Copy and verify the pinned files once on the ephemeral Colab disk."""
    base = weights / FOLDERS[key]
    if revision != REVISIONS[key] or not base.is_dir():
        return None
    dest.mkdir(parents=True,exist_ok=True)
    cache = base / ("models--"+repo.replace("/","--"))
    for name,expected in FILES[key].items():
        target = dest/name
        if not target.exists():
            # DriveFS may expose a symlink as a tiny pointer file. Prefer the
            # content-addressed blob, and never interpret arbitrary pointer text.
            sources = [base/name] if key=="vggt" else [
                cache/"blobs"/expected,cache/"snapshots"/revision/name]
            if len(expected)==64 and key!="vggt":
                sources.extend((base/"blobs").glob("*/*"))
            for source in sources:
                if not source.is_file() or not source.resolve().is_relative_to(base.resolve()):
                    continue
                if len(expected)==64 and source.stat().st_size<1024:
                    continue
                with source.open("rb") as reader, target.open("xb") as writer:
                    shutil.copyfileobj(reader,writer,4*1024**2)
                break
            else:
                raise FileNotFoundError(f"Missing verified {key} file {name}")
        if len(expected)==64:
            digest=file_digest(target)
        else:
            payload=target.read_bytes()
            digest=hashlib.sha1(f"blob {len(payload)}\0".encode()+payload,usedforsecurity=False).hexdigest()
        if digest!=expected:
            raise ValueError(f"Cached {key} file differs from the pinned revision: {name}")
    return str(dest)

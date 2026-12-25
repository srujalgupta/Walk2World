"""Self-contained setup shared by the CLI and Run All notebook."""
import base64
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unpack(archive, target, expected):
    if digest(archive) != expected:
        raise ValueError("Wrong worker archive SHA-256")
    with zipfile.ZipFile(archive) as bundle:
        doc = json.loads(bundle.read("worker.json"))
        names = bundle.namelist()
        if len(set(names)) != len(names) or set(names) != set(doc["files"]) | {"worker.json"}:
            raise ValueError("Worker inventory mismatch")
        for name, sha in doc["files"].items():
            path = (target / name).resolve()
            if not path.is_relative_to(target) or path == target:
                raise ValueError("Unsafe archive path")
            content = bundle.read(name)
            if hashlib.sha256(content).hexdigest() != sha:
                raise ValueError(f"Digest mismatch for {name}")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(content)
    return doc["base_commit"]


def start(config, embedded=None):
    import torch
    if not torch.cuda.is_available() or not re.search(r"\bT4\b", torch.cuda.get_device_name(0)):
        raise RuntimeError("A T4 CUDA runtime is required")
    if any(k in {"src", "vggt", "tools"} or k.startswith(("src.", "vggt.", "tools.")) for k in sys.modules):
        raise RuntimeError("Restart with a clean runtime")
    drive = Path(config["drive_root"]).resolve()
    vsub = config.get("drive_videos_subpath") or "test_videos"
    if not drive.is_relative_to("/content/drive") or not (drive/vsub).is_dir():
        raise ValueError("Inspect the mounted Walk2World folder and correct drive_root/drive_videos_subpath")
    # Some DriveFS builds expose the folder ID. Never infer it from the name alone.
    try:
        actual = os.getxattr(drive, "user.drive.id").decode()
    except OSError:
        actual = None
    if actual and config.get("drive_id") and actual != config["drive_id"]:
        raise ValueError("Mounted folder ID differs from configured folder")
    print("Drive root", drive, "ID verified" if actual and config.get("drive_id") else "ID unavailable, checking video hashes")
    for name, expected in config["videos"].items():
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.(mp4|mov|avi|mkv|webm)", name, re.I):
            raise ValueError("Use simple video filenames")
        if digest(drive/vsub/name) != expected:
            raise ValueError(f"Source video mismatch for {name}")
    if not config["videos"] or not re.fullmatch(r"[0-9a-f]{32}", config["batch"]):
        raise ValueError("Set videos and a valid batch ID")
    if not config["allow_downloads"] and not (drive/"weights").is_dir():
        raise FileNotFoundError("Provision the Drive weights directory first")
    root = Path(tempfile.mkdtemp(prefix="w2w_", dir="/content"))
    sha = config["revision"]
    if config["source"] == "github":
        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("Use a full reviewed GitHub commit")
        def git(*args):
            return subprocess.check_output(["git","-C",str(root),*args], text=True,
                                           env={**os.environ, "GIT_TERMINAL_PROMPT":"0"}).strip()
        git("init","-q")
        git("fetch","--depth=1","https://github.com/srujalgupta/Walk2World.git",sha)
        git("checkout","--detach","FETCH_HEAD")
        if git("rev-parse","HEAD") != sha:
            raise ValueError("Wrong Git revision")
        commit = sha
    else:
        if not re.fullmatch("[0-9a-f]{64}",sha):
            raise ValueError("Use a full archive SHA-256")
        if embedded:
            archive = root/"bundle.zip"
            archive.write_bytes(base64.b64decode(embedded, validate=True))
        elif config["source"] == "cli":
            archive = Path("/content")/("worker_"+config["batch"]+".zip")
        elif config["source"] == "drive":
            archive = drive/"workers"/sha/"worker.zip"
        else:
            raise ValueError("Unknown source selection")
        commit = unpack(archive,root,sha)
    if not (root/"tools/colab_job.py").is_file():
        raise ValueError("Selected revision lacks the Walk2World GPU job")
    # Run in a separate Python process so notebook imports cannot shadow installed packages.
    version = importlib.metadata.version("torch")
    (root/"constraint.txt").write_text("torch=="+version+"\n")
    subprocess.run([sys.executable,"-m","pip","install","-q","-c","constraint.txt",
                    "-r","requirements-inference.txt"],cwd=root,check=True)
    if importlib.metadata.version("torch") != version:
        raise RuntimeError("Torch changed, discard runtime")
    config.update(base_commit=commit,drive_id_verified=bool(actual and config.get("drive_id")))
    (root/"config.json").write_text(json.dumps(config))
    if config["allow_downloads"] and not config.get("cli"):
        from google.colab import userdata
        os.environ["HF_TOKEN"] = userdata.get("HF_TOKEN")
    try:
        subprocess.run([sys.executable,"-u","-m","tools.colab_job","config.json"],cwd=root,check=True)
    finally:
        if config["allow_downloads"] and not config.get("cli"):
            os.environ.pop("HF_TOKEN",None)

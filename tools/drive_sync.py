"""Append-only sync with an explicitly mounted Drive folder. Dry run by default."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil

from src.artifact_io import file_digest, project_path

CHUNK = 1024*1024


def transfer(source, target, apply=False):
    if source.is_symlink() or not source.is_file():
        raise ValueError("Require a regular source file")
    sha = file_digest(source)
    part = target.with_name(target.name+".partial")
    if target.is_symlink() or part.is_symlink():
        raise ValueError("Refusing a symlink destination")
    if target.exists():
        if not target.is_file() or file_digest(target)!=sha:
            raise FileExistsError(f"Conflict at {target}. Choose a new version")
        return "verified",sha
    with source.open("rb") as incoming:
        if part.exists():
            with part.open("rb") as saved:
                while block := saved.read(CHUNK):
                    if incoming.read(len(block))!=block:
                        raise FileExistsError("Unrelated partial transfer")
        if not apply:
            return ("resume" if part.exists() else "create"),sha
        target.parent.mkdir(exist_ok=True,parents=True)
        with part.open("ab" if part.exists() else "xb") as temp:
            shutil.copyfileobj(incoming,temp,CHUNK)
        if file_digest(part)!=sha:
            raise IOError("Partial file verification failed")
        if os.name=="nt":
            part.rename(target)  # Windows rename fails if the destination exists.
        else:
            os.link(part,target)  # Atomic no-replace. Fail closed on unsupported mounts.
            part.unlink()
    if file_digest(target)!=sha:
        raise IOError("Destination verification failed")
    return "copied",sha


def sync(root, batch, download=False, apply=False):
    root = root.resolve(strict=True)
    if not (root/"test_videos").is_dir() or not re.fullmatch("[a-f0-9]{32}",batch):
        raise ValueError("Check mounted Walk2World root and batch ID")
    local = Path("outputs/colab")/batch
    config = json.loads((local/"plan.json").read_text())
    if config["batch"]!=batch:
        raise ValueError("Different batch")
    pairs = []
    if download:
        for name in config["videos"]:
            stem = Path(name).stem
            folder = project_path(root,f"outputs/{stem}/runs/{batch}")
            receipt = json.loads((folder/"completed.json").read_text(encoding="utf-8"))
            run = project_path(folder,receipt["run"])
            if not run.is_dir() or file_digest(run/"benchmark.json")!=receipt["benchmark_sha256"]:
                raise ValueError("Missing completed run")
            for file in sorted(run.rglob("*")):
                if file.is_symlink():
                    raise ValueError("Unexpected link")
                if file.is_file():
                    rel = file.relative_to(run).as_posix()
                    pairs.append((file,project_path(local,f"results/{stem}/{rel}")))
    else:
        if config["source"]=="github":
            raise ValueError("GitHub jobs do not need a Drive worker")
        sha = file_digest(local/"worker.zip")
        if sha != config["revision"]:
            raise ValueError("Wrong worker digest")
        from tools.run_colab_tests import notebook
        local_notebook = json.loads((local/"Walk2World_RunAll.ipynb").read_text(encoding="utf-8"))
        if local_notebook != notebook(config,local/"worker.zip" if config["source"]=="cli" else None):
            raise ValueError("Notebook differs from reviewed batch")
        pairs = [(local/"worker.zip",project_path(root,f"workers/{sha}/worker.zip")),
                 (local/"Walk2World_RunAll.ipynb",project_path(root,f"notebooks/{batch}/Walk2World_RunAll.ipynb"))]
    # Check all conflicts before writing the first byte.
    plan = [transfer(a,b) for a,b in pairs]
    for (src,dest),status in zip(pairs,plan):
        if apply:
            status = transfer(src,dest,True)
        print(*status,dest)
    if apply and download:
        from tools.run_colab_tests import review
        review(local,config)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("batch")
    p.add_argument("--download",action="store_true")
    p.add_argument("--apply",action="store_true",help="Authorize creating missing files")
    sync(**vars(p.parse_args()))

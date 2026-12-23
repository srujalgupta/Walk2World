"""Verified, resumable inference stages with isolated temporary outputs."""
import gc
import json
from pathlib import Path
import shutil
import tempfile
import time

from src.artifact_io import file_digest, project_path, atomic_json


def run_stage(root, name, identity, action, cuda=None):
    root = Path(root)
    root.mkdir(parents=True,exist_ok=True)
    checkpoint = root/(name+"_checkpoint.json")
    if checkpoint.exists():
        old = json.loads(checkpoint.read_text(encoding="utf-8"))
        if old["identity"] != identity:
            raise ValueError(f"{name} inputs changed. Start a fresh run")
        if old["status"]=="complete":
            for rel,digest in old["artifacts"].items():
                path = project_path(root,rel)
                if not path.is_file() or file_digest(path)!=digest:
                    raise ValueError(f"Damaged {name} artifact {rel}. Preserve this run and start a new one")
            return old
    record={"identity":identity,"status":"running"}
    atomic_json(checkpoint,record)
    start=time.perf_counter()
    try:
        if cuda:
            cuda.synchronize()
            cuda.reset_peak_memory_stats()
        with tempfile.TemporaryDirectory(prefix="walk2world_") as local:
            folder=Path(local)
            record["details"]=action(folder)
            if cuda:
                cuda.synchronize()
                record["peak_cuda_allocated_bytes"]=cuda.max_memory_allocated()
                record["peak_cuda_reserved_bytes"]=cuda.max_memory_reserved()
            record["artifacts"]={}
            for src in sorted(folder.rglob("*")):
                if not src.is_file():
                    continue
                rel=src.relative_to(folder).as_posix()
                dest=project_path(root,rel)
                dest.parent.mkdir(exist_ok=True,parents=True)
                temp=dest.with_name(dest.name+".partial")
                shutil.copyfile(src,temp)
                digest=file_digest(src)
                if file_digest(temp)!=digest:
                    raise IOError(f"Copy mismatch for {rel}")
                temp.replace(dest)
                record["artifacts"][rel]=digest
            if not record["artifacts"]:
                raise ValueError("Stage produced no artifacts")
        record["status"]="complete"
    except Exception as exc:
        record.update(status="failed",error_type=type(exc).__name__)
        raise
    finally:
        gc.collect()
        if cuda:
            cuda.empty_cache()
        record["seconds"]=time.perf_counter()-start
        atomic_json(checkpoint,record)
    return record

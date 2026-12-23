"""Pack local inference sources without Git history, media, credentials or weights."""
from pathlib import Path
import json
import subprocess
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import hashlib

from src.artifact_io import file_digest


def package(root, target):
    files = [root/"requirements-local.txt",root/"requirements-inference.txt",
             root/"notebooks/Walk2World_Phase0.ipynb",root/"scripts/compare_runs.py",
             root/"scripts/verify_manifest_exports.py",root/"tools/__init__.py",
             root/"tools/colab_job.py",root/"tools/benchmarks.py",root/"tools/colab_bootstrap.py"]
    # Include only the catalog's public assets, even if an experimental photo
    # or generated mesh has been dropped into the library.
    catalog = root/"assets_cc0/catalog.json"
    contents = json.loads(catalog.read_text(encoding="utf-8"))
    files.extend([catalog,root/"schemas/scene_manifest.schema.json",root/"schemas/sample_manifest.json"])
    files.extend(root.glob("src/**/*.py"))
    for entry in contents["props"].values():
        files.append(catalog.parent/entry["path"])
    for entry in contents["materials"].values():
        files.extend(catalog.parent/entry[k] for k in ("diffuse","roughness","normal"))
    for f in files:
        if ".." in f.parts or (f.suffix in {".glb",".jpg"} and
                not f.resolve().is_relative_to(catalog.parent.resolve())):
            raise ValueError("Unexpected asset reference")
    for cell in json.loads((root/"notebooks/Walk2World_Phase0.ipynb").read_text(encoding="utf-8"))["cells"]:
        if cell.get("outputs") or cell.get("execution_count") is not None:
            raise ValueError("Clear notebook outputs before packaging")
    files = sorted(set(files))
    if any(p.is_symlink() or not p.resolve().is_relative_to(root.resolve()) for p in files):
        raise ValueError("Worker source must be local to the project")
    commit = subprocess.run(["git","rev-parse","HEAD"],cwd=root,text=True,
                            stdin=subprocess.DEVNULL,capture_output=True,check=True).stdout.strip()
    doc = {"base_commit":commit, "files":{f.relative_to(root).as_posix():file_digest(f) for f in files}}
    with ZipFile(target,"x",compression=ZIP_DEFLATED) as archive:
        for name in doc["files"]:
            content = (root/name).read_bytes()
            if hashlib.sha256(content).hexdigest()!=doc["files"][name]:
                raise ValueError("Source changed while packing")
            archive.writestr(ZipInfo(name),content,compress_type=ZIP_DEFLATED)
        archive.writestr(ZipInfo("worker.json"),json.dumps(doc,indent=2))
    return doc


if __name__=="__main__":
    root = Path(__file__).resolve().parents[1]
    (root/"outputs").mkdir(exist_ok=True)
    target = Path(tempfile.mkdtemp(prefix="worker_",dir=root/"outputs"))/"worker.zip"
    package(root,target)
    print(target)
    print(file_digest(target))

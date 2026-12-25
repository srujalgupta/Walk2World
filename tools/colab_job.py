"""Remote worker. Run only from a verified snapshot on an authorized T4."""
import importlib.metadata
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from src import gpu_inference as gpu
from src import model_cache
from src.artifact_io import atomic_json, file_digest, project_path
from src.inference_cache import run_stage
from src.pipeline_runner import run_project
from src.preflight_check import check_video_quality, extract_sharp_keyframes
from tools.benchmarks import measure


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def record_once(path, value):
    if path.exists():
        if read(path) != value:
            raise ValueError(f"Changed {path.name}. Preserve this job and start a new batch.")
    else:
        atomic_json(path,value)


def revisions(config, drive):
    from huggingface_hub import HfApi
    lock_file = drive/"benchmarks"/config["batch"]/"revisions.json"
    repo = "https://github.com/facebookresearch/vggt.git"
    lock = config.get("lock") or (read(lock_file) if lock_file.exists() else None)
    cached = drive/"weights/revisions.json"
    if not lock and cached.exists():
        lock = read(cached)
    if not lock:
        api = HfApi()
        lock = {}
        for k,name in gpu.MODELS.items():
            cache = "vggt_snapshots" if k=="vggt" else "hf_cache"
            folder = drive/"weights"/cache/("models--"+name.replace("/","--"))/"snapshots"
            choices = [p.name for p in folder.glob("*") if p.is_dir() and re.fullmatch("[0-9a-f]{40}",p.name)]
            if len(choices)>1:
                raise ValueError(f"Select a revision lock for multiple {k} snapshots")
            if choices:
                lock[k] = choices[0]
            elif (drive/"weights"/model_cache.FOLDERS[k]).is_dir():
                lock[k] = model_cache.REVISIONS[k]
            elif config["allow_downloads"]:
                lock[k] = api.model_info(name).sha
            else:
                raise FileNotFoundError(f"Missing cached {k} snapshot in {folder}. Downloads disabled.")
        lock["vggt_code"] = subprocess.check_output(["git","ls-remote",repo,"HEAD"],text=True).split()[0]
    if not all(re.fullmatch("[0-9a-f]{40}",lock[k]) for k in [*gpu.MODELS,"vggt_code"]):
        raise ValueError("Incomplete model or VGGT source pin")
    record_once(lock_file,lock)
    checkout = Path(tempfile.mkdtemp(prefix="vggt_"))
    subprocess.run(["git","clone","--no-checkout",repo,str(checkout)],check=True)
    subprocess.run(["git","-C",str(checkout),"checkout","--detach",lock["vggt_code"]],check=True)
    if subprocess.check_output(["git","-C",str(checkout),"rev-parse","HEAD"],text=True).strip()!=lock["vggt_code"]:
        raise ValueError("VGGT source mismatch")
    sys.path.insert(0,str(checkout))
    return lock


# Cache pinned DINO and SAM snapshots on Drive and load local copies for mmap.
def prepare_model(key, weights, batch, lock, allowed):
    from huggingface_hub import snapshot_download
    snapshot = Path(snapshot_download(repo_id=gpu.MODELS[key],revision=lock[key],
        cache_dir=str(weights/"hf_cache"),local_files_only=not allowed,
        allow_patterns=["*.json","*.txt","*.model","*.safetensors","*.jinja"]))
    dest = Path("/content")/("w2w_"+batch+"_"+key)
    if not dest.exists():
        shutil.copytree(snapshot,dest)
    for f in snapshot.rglob("*"):
        if f.is_file() and file_digest(f)!=file_digest(dest/f.relative_to(snapshot)):
            raise IOError("Local model snapshot differs from Drive")
    return str(dest)


def run_room(config,drive,video,lock):
    import torch
    batch = config["batch"]
    allowed = config["allow_downloads"]
    if file_digest(video) != config["videos"][video.name]:
        raise ValueError("Video changed since preflight")
    folder = drive/"outputs"/video.stem/"runs"/batch
    source = folder/"inference"
    versions = {p:importlib.metadata.version(p) for p in ("numpy","torch","transformers",
        "huggingface_hub","opencv-python","trimesh","shapely","Pillow","safetensors","scipy","einops")}
    job = {"batch":batch,"source":config["source"],"revision":config["revision"],
           "base_commit":config["base_commit"],"video_sha256":config["videos"][video.name],
           "preset":config["preset"],"preprocess":config["preprocess"],"revisions":lock,
           "versions":versions,"python":sys.version,"cuda":torch.version.cuda,
           "gpu":torch.cuda.get_device_name(0),"vram_bytes":torch.cuda.get_device_properties(0).total_memory,
           "triposr":config["triposr"],"drive_id_verified":config["drive_id_verified"]}
    if not re.search(r"\bT4\b",job["gpu"]) or not job["cuda"]:
        raise RuntimeError("No T4 CUDA device")
    if folder.exists() and not (source/"job.json").exists():
        raise ValueError("Unrecognized output directory. Use a new batch ID.")
    record_once(source/"job.json",job)
    record_once(source/"revisions.json",lock)
    free = torch.cuda.mem_get_info()[0]
    print("Starting",video.name,"on",job["gpu"],"free VRAM",free,flush=True)
    hardware = source/"device.json"
    if not hardware.exists():
        atomic_json(hardware,{"free_bytes_at_start":free,"total_bytes":job["vram_bytes"],"device":job["gpu"]})

    def select(temp):
        report = check_video_quality(video)
        if not report["passed"]:
            raise ValueError(report["errors"])
        frames = extract_sharp_keyframes(video,temp/"keyframes",preset=config["preset"])
        if len(frames)<3:
            raise ValueError("Too few distinct views")
        return report

    stages = {"selection":run_stage(source,"selection",job,select)}
    keyframes = source/"keyframes"
    frames = [project_path(keyframes,k["file"]) for k in read(keyframes/"keyframes_meta.json")["keyframes"]]
    inputs = {"job":job,"frames":stages["selection"]["artifacts"]}
    weights = drive/"weights"

    # Fail before expensive inference if later models are missing.
    dirs = {}
    for k in ("dino","sam","vggt"):
        checkpoint = source/(k+"_checkpoint.json")
        if not checkpoint.exists() or read(checkpoint).get("status")!="complete":
            print("Checking cached",k,flush=True)
            dirs[k] = model_cache.cached_files(weights,k,gpu.MODELS[k],lock[k],
                                               Path("/content")/("w2w_verified_"+batch+"_"+k))
            if not dirs[k] and k!="vggt":
                dirs[k] = prepare_model(k,weights,batch,lock,allowed)
    stages["vggt"] = run_stage(source,"vggt",inputs,lambda dest:
        gpu.geometry(dest,frames,weights,lock["vggt"],allowed,config["preprocess"],local_model=dirs["vggt"]),torch.cuda)
    stages["dino"] = run_stage(source,"dino",inputs,lambda dest:
        gpu.detect(dest,frames,lock["dino"],local_model=dirs["dino"]),torch.cuda)
    stages["sam"] = run_stage(source,"sam",{**inputs,"boxes":stages["dino"]["artifacts"]},lambda dest:
        gpu.segment(dest,frames,source/"detections.json",lock["sam"],local_model=dirs["sam"]),torch.cuda)
    models = {k:{"id":name,"revision":lock[k]} for k,name in gpu.MODELS.items()}
    models["vggt"]["weights"] = stages["vggt"]["details"]["weights"]
    artifacts = {p:d for stage in stages.values() for p,d in stage["artifacts"].items()
                 if not p.startswith("masks_preview/")}
    inference = {"schema_version":"1.0","job":job,"device":read(hardware),"models":models,"prompts":list(map(list,gpu.PROMPT_GROUPS)),
        "stages":{k:{a:b for a,b in v.items() if a not in ("identity","artifacts")} for k,v in stages.items()},
        "artifacts":artifacts}
    record_once(source/"inference_manifest.json",inference)
    if config["triposr"]:
        if not allowed or not Path("/content/TripoSR/tsr").is_dir():
            raise ValueError("TripoSR requires separate approval and a provisioned checkout")
        sys.path.insert(0,"/content/TripoSR")
    pointer = folder/"completed.json"
    prior = project_path(folder,read(pointer)["run"]) if pointer.exists() else None
    if prior:
        expected = read(prior/"run_manifest.json")["stages"]
        for stage in expected.values():
            for name,sha in stage["artifacts"].items():
                if file_digest(project_path(prior,name))!=sha:
                    raise ValueError(f"Damaged prior result {name}")
        if file_digest(prior/"benchmark.json")!=read(pointer)["benchmark_sha256"]:
            raise ValueError("Damaged benchmark")
        return prior
    _,run = run_project(source,video=video,reconstruct=True,playable=True,runs_dir=folder/"exports",
        reconstruction_config={"room_id":video.stem},run_triposr=config["triposr"])
    atomic_json(run/"benchmark.json",measure(run))
    record_once(pointer,{"run":run.relative_to(folder).as_posix(),
                         "benchmark_sha256":file_digest(run/"benchmark.json")})
    return run


def export_results(batch, runs, destination):
    """Split the output for the CLI's in-memory Jupyter file transfer API."""
    index = {"batch":batch,"rooms":list(runs),"parts":[]}
    with tempfile.TemporaryDirectory() as temp:
        archive = Path(temp)/"results.zip"
        with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED) as z:
            for room,run in runs.items():
                for f in sorted(run.rglob("*")):
                    if f.is_file() and not f.is_symlink():
                        z.write(f,room+"/"+f.relative_to(run).as_posix())
        index["sha256"] = file_digest(archive)
        with archive.open("rb") as stream:
            while chunk := stream.read(4*1024*1024):
                name = f"w2w_{batch}_{len(index['parts']):04}.part"
                path = destination/name
                with path.open("xb") as out:
                    out.write(chunk)
                index["parts"].append({"name":name,"sha256":file_digest(path)})
    atomic_json(destination/f"w2w_{batch}.json",index)


def main(config):
    drive = Path(config["drive_root"])
    lock = revisions(config,drive)
    runs = {}
    vsub = config.get("drive_videos_subpath") or "test_videos"
    for name in config["videos"]:
        video = project_path(drive/vsub,name)
        run = run_room(config,drive,video,lock)
        runs[video.stem] = run
        print("Completed",run,flush=True)
    record_once(drive/"benchmarks"/config["batch"]/"rooms.json",
                {k:read(v/"benchmark.json") for k,v in runs.items()})
    if config.get("cli"):
        export_results(config["batch"],runs,Path("/content"))


if __name__=="__main__":
    main(read(Path(sys.argv[1])))

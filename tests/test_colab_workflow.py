"""Offline tests of command ordering, simulated model handoff and transfers."""
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

import pytest

from scripts.package_worker import package
from src.artifact_io import atomic_json, file_digest
from tools import colab_job as worker, run_colab_tests as cli
from tools.drive_sync import sync, transfer

BATCH = "a"*32
USAGE = "Current balance: 0.00 compute units\nUsage rate: 0.00/hr\nActive assignments: 0\n"


@pytest.mark.parametrize("bad",["",USAGE.replace("balance: 0","balance: 9"),
                                  USAGE.replace("rate: 0","rate: 1"),USAGE.replace("assignments: 0","assignments: 1"),
                                  USAGE+USAGE])
def test_free_idle_account_required(bad):
    cli.require_idle_free(USAGE)
    with pytest.raises(ValueError):
        cli.require_idle_free(bad)


def test_execute_requires_opt_in():
    with pytest.raises(SystemExit) as err:
        cli.main(["--all-rooms","--execute"])
    assert err.value.code==2


def test_resume_completed_batch_stays_offline_after_checkout(tmp_path,monkeypatch):
    folder=tmp_path/BATCH
    plan=dict(batch=BATCH,videos={"test.mp4":"abc"})
    atomic_json(folder/"plan.json",plan)
    atomic_json(folder/"results/test/benchmark.json",{})
    monkeypatch.setattr(cli,"JOBS",tmp_path)
    monkeypatch.setattr(cli,"prepare",lambda *_:pytest.fail("Repacked completed job"))
    monkeypatch.setattr(cli,"Colab",lambda *_:pytest.fail("Requested a runtime"))
    calls=[]
    monkeypatch.setattr(cli,"review",lambda f,c,**kwargs:calls.append((f,c)))
    cli.main(["--resume",BATCH,"--execute","--confirm-free"])
    assert calls==[(folder,plan)]


def test_lost_openings_flagged_even_if_props_increase():
    from tools.benchmarks import compare
    before=dict(props={},width_m=4,depth_m=4,area_m2=16,walls=4,counts={"door":2,"window":1})
    assert compare(before,dict(before,counts={"props":9}))["lost_opening_types"]==["door","window"]
    assert compare(before,before)["lost_opening_types"]==[]


@pytest.mark.parametrize("key",["vggt","dino","sam"])
def test_legacy_model_cache(tmp_path,monkeypatch,key):
    import hashlib
    from src import model_cache
    repo=worker.gpu.MODELS[key]
    rev=model_cache.REVISIONS[key]
    root=tmp_path/model_cache.FOLDERS[key]
    data=b"test"*512
    sha=hashlib.sha256(data).hexdigest()
    text=hashlib.sha1(b"blob 2\0{}",usedforsecurity=False).hexdigest()
    monkeypatch.setitem(model_cache.FILES,key,{"model.safetensors":sha,"config.json":text})
    out=tmp_path/"local"
    def stage():
        return model_cache.cached_files(tmp_path,key,repo,rev,out)
    assert stage() is None
    root.mkdir()
    with pytest.raises(FileNotFoundError):
        stage()
    if key=="vggt":
        (root/"model.safetensors").write_bytes(data)
        (root/"config.json").write_bytes(b"{}")
    else:
        blobs=root/("models--"+repo.replace("/","--"))/"blobs"
        blobs.mkdir(parents=True)
        (blobs/text).write_bytes(b"{}")
        (blobs/sha).write_bytes(data if key=="dino" else b"link")
        if key=="sam":
            shared=root/"blobs"/"aa"
            shared.mkdir(parents=True)
            (shared/"blob").write_bytes(data)
    assert stage()==str(out)
    assert (out/"model.safetensors").read_bytes()==data
    (out/"config.json").write_bytes(b"changed")
    assert stage() == str(out)
    assert (out/"config.json").read_bytes() == b"{}"


@pytest.mark.parametrize("message", ["HTTP 429", "Quota exceeded", "RESOURCE_EXHAUSTED"])
def test_transfer_quota_failure_never_retried(monkeypatch,message):
    calls = []
    def fail(*args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=1,stdout=message,stderr="")
    client = cli.Colab.__new__(cli.Colab)
    client.prefix = ["colab"]
    monkeypatch.setattr(cli.subprocess,"run",fail)
    with pytest.raises(ValueError,match="quota"):
        cli.retry(lambda:client.call("upload","worker.zip","content/worker.zip"),3)
    assert len(calls)==1


@pytest.mark.parametrize("usage,expected", [
    ([0,1.32,1],1), ([0,0,0],0), ([.001,0,0],0), ([1,1.32,1],1),
    ([0,1.32,0],0), ([0,0,2],1), ([0,-1,1],1), ([0,0,0],1)])
def test_exact_colab_balance(monkeypatch,usage,expected):
    client=cli.Colab.__new__(cli.Colab)
    client.prefix=["colab","--auth","adc"]
    client.wsl=[]
    monkeypatch.setattr(cli.subprocess,"run",lambda *a,**k:SimpleNamespace(returncode=0,stdout=str(usage)))
    if usage in ([0,1.32,1],[0,0,0]) and usage[2]==expected:
        assert client.verify_balance(expected)["balance"]==0
    else:
        with pytest.raises(ValueError):
            client.verify_balance(expected)


class FakeSession:
    def __init__(self,store,fail=None):
        self.store = store
        self.fail = fail
        self.calls = []

    def check(self):
        if self.fail=="check":
            raise ValueError("no credentials")

    def verify_balance(self,assignments):
        assert assignments==1
        if self.fail=="balance":
            raise ValueError("unexpected paid balance")
        return {"balance":0,"rate_per_hour":1.32,"active_assignments":1}

    def call(self,cmd,*args,**kwargs):
        if cmd=="exec" and "mount_" in args[-1]:
            return "" if self.fail=="probe" else "W2W_DRIVE_READY\n"
        self.calls.append(cmd)
        assert args[:2]==("-s",self.session)
        if cmd=="upload":
            assert args[3]==f"content/worker_{BATCH}.zip"
        if cmd=="download":
            assert args[2].startswith(f"content/w2w_{BATCH}")
        if cmd==self.fail:
            raise RuntimeError("simulated "+cmd)
        if cmd=="new":
            assert args[2:]==("--gpu","T4")
        if cmd=="download":
            shutil.copyfile(self.store/args[2].removeprefix("content/"),cli.ROOT/args[3])


@pytest.mark.parametrize("failure",["check","new","balance","drivemount","probe","upload","exec","download","stop"])
def test_cleanup_and_bounded_retries(tmp_path,monkeypatch,failure):
    monkeypatch.setattr(cli,"ROOT",tmp_path)
    monkeypatch.setattr(cli.time,"sleep",lambda _:None)
    if failure=="stop":
        monkeypatch.setattr(cli,"retrieve",lambda *args:None)
    client = FakeSession(tmp_path,failure)
    with pytest.raises((ValueError,RuntimeError)):
        cli.execute(client,tmp_path,{"batch":BATCH,"source":"cli","drive_root":cli.DEFAULT_DRIVE},1,90)
    if failure=="check":
        assert not client.calls
        return
    assert client.calls[-1]=="stop" and client.calls.count("stop")==1
    if failure=="balance":
        assert client.calls==["new","stop"]
    if failure=="probe":
        assert client.calls==["new","drivemount","stop"]
    assert client.calls.count("new")==1 and client.calls.count("exec")<=1
    if failure in ("upload","download"):
        assert client.calls.count(failure)==2
    assert cli.load(next(tmp_path.glob("session_*.json")))["released"] == (failure!="stop")


def test_deterministic_package_and_safe_drive_sync(tmp_path,monkeypatch):
    local = tmp_path/"outputs/colab"/BATCH
    local.mkdir(parents=True)
    doc = package(cli.ROOT,local/"worker.zip")
    package(cli.ROOT,local/"second.zip")
    sha = file_digest(local/"worker.zip")
    assert sha==file_digest(local/"second.zip")
    assert not any(k.startswith(("outputs/","test_videos/","weights/")) for k in doc["files"])
    assert cli.unpack(local/"worker.zip",tmp_path/"test",sha)==doc["base_commit"]
    with pytest.raises(ValueError,match="SHA-256"):
        cli.unpack(local/"worker.zip",tmp_path/"bad","0"*64)
    config = dict(batch=BATCH,source="cli",revision=sha)
    cli.generate(local,config)
    book = cli.load(local/"Walk2World_RunAll.ipynb")
    for cell in book["cells"]:
        if cell["cell_type"]=="code":
            assert not cell["outputs"]
            compile("".join(cell["source"]),"cell","exec")
    drive = tmp_path/"drive"
    (drive/"test_videos").mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    sync(drive,BATCH)
    assert not (drive/"workers").exists()
    sync(drive,BATCH,apply=True)
    dest = drive/"workers"/sha/"worker.zip"
    assert file_digest(dest)==sha
    sync(drive,BATCH,apply=True)
    dest.write_bytes(b"other")
    with pytest.raises(FileExistsError):
        sync(drive,BATCH,apply=True)
    assert dest.read_bytes()==b"other"


def test_resume_transfer_and_reject_unrelated_partial(tmp_path):
    src, dest = tmp_path/"source",tmp_path/"dest"
    src.write_bytes(b"abcdef")
    part = tmp_path/"dest.partial"
    part.write_bytes(b"wrong")
    with pytest.raises(FileExistsError):
        transfer(src,dest,True)
    part.write_bytes(b"abc")
    assert transfer(src,dest)[0]=="resume"
    assert transfer(src,dest,True)[0]=="copied"
    assert dest.read_bytes()==src.read_bytes()


def test_invalid_remote_part_cannot_escape(tmp_path,monkeypatch):
    monkeypatch.setattr(cli,"ROOT",tmp_path)
    client = FakeSession(tmp_path)
    client.session = "synthetic"
    atomic_json(tmp_path/f"w2w_{BATCH}.json",{"batch":BATCH,"rooms":["x"],"parts":[{"name":"../outside"}]})
    with pytest.raises(ValueError,match="part name"):
        cli.retrieve(client,tmp_path,dict(batch=BATCH,videos={"x.mp4":"sha"}),0)
    assert client.calls==["download"]


def test_offline_job_through_export_download_and_review(tmp_path,monkeypatch):
    """Mock predictions, CUDA and network. Use real checkpoint, GLB and quality code."""
    monkeypatch.setattr(cli,"ROOT",tmp_path)
    video = tmp_path/"drive/test_videos/example.mp4"
    video.parent.mkdir(parents=True)
    video.write_bytes(b"synthetic")
    config = dict(batch=BATCH,videos={video.name:file_digest(video)},allow_downloads=False,drive_root=cli.DEFAULT_DRIVE,
                  source="cli",revision="a"*64,base_commit="a"*40,drive_id_verified=False,
                  preset=None,preprocess="pad",triposr=False,lock=None)
    lock = {k:"b"*40 for k in [*worker.gpu.MODELS,"vggt_code"]}
    fake = SimpleNamespace(cuda=SimpleNamespace(get_device_name=lambda _: "synthetic T4",
        get_device_properties=lambda _:SimpleNamespace(total_memory=10), mem_get_info=lambda:(8,10),
        synchronize=lambda:None,reset_peak_memory_stats=lambda:None,max_memory_allocated=lambda:2,
        max_memory_reserved=lambda:3,empty_cache=lambda:None),version=SimpleNamespace(cuda="simulated"))
    monkeypatch.setitem(sys.modules,"torch",fake)
    monkeypatch.setitem(sys.modules,"huggingface_hub",SimpleNamespace(snapshot_download=lambda **kw:tmp_path/"snapshot"))
    monkeypatch.setattr(worker.importlib.metadata,"version",lambda _: "synthetic")
    monkeypatch.setattr(worker,"check_video_quality",lambda _:{"passed":True})
    def select(video,folder,preset):
        rows = [{"file":f"frame_{i:03d}.jpg"} for i in range(3)]
        atomic_json(folder/"keyframes_meta.json",dict(keyframes=rows,input_sha256=file_digest(video),video_path=video.name))
        for r in rows:
            (folder/r["file"]).write_bytes(b"mock")
        return rows
    monkeypatch.setattr(worker,"extract_sharp_keyframes",select)
    calls = []
    def action(*files):
        def mock(path,*args,**kwargs):
            calls.append(files)
            for file in files:
                (path/file).write_bytes(b"placeholder")
            return {"weights":{}}
        return mock
    monkeypatch.setattr(worker.gpu,"geometry",action("vggt_out.npz","pointcloud.ply"))
    monkeypatch.setattr(worker.gpu,"detect",action("pre_sam_decisions.json","detections.json"))
    monkeypatch.setattr(worker.gpu,"segment",action("masks.npz"))
    monkeypatch.setattr(worker,"prepare_model",lambda *args: "mock")
    real = worker.run_project
    def fixture(source,video,runs_dir,**kwargs):
        sample = cli.load(Path("schemas/sample_manifest.json"))
        sample.update(room_id=video.stem,realistic_textures={"source":"fallback_synthesized"})
        atomic_json(source/"scene_manifest.json",sample)
        return real(source,video=video,runs_dir=runs_dir,playable=True)
    monkeypatch.setattr(worker,"run_project",fixture)
    run = worker.run_room(config,tmp_path/"drive",video,lock)
    assert worker.run_room(config,tmp_path/"drive",video,lock)==run and len(calls)==3
    remote = tmp_path/"remote"
    remote.mkdir()
    worker.export_results(BATCH,{"example":run},remote)
    client = FakeSession(remote)
    local = tmp_path/"local"
    local.mkdir()
    cli.execute(client,local,config,0,60)
    assert client.calls[-1]=="stop"
    cli.review(local,config)
    assert cli.load(next(local.glob("comparison_*.json")))["critical"]==[]
    evidence=tmp_path/"drive/outputs/example/runs"/BATCH
    inference=cli.load(evidence/"inference/inference_manifest.json")
    assert cli.verify_recovery(evidence,run,inference)==len(inference["artifacts"])
    (evidence/"inference/masks.npz").write_bytes(b"damaged")
    with pytest.raises(ValueError,match="Corrupt inference artifact"):
        cli.verify_recovery(evidence,run,inference)
    with pytest.raises(ValueError, match="Unverified"):
        cli.review(local,dict(config,revision="0"*64))
    (local/"results/example/room_scene.glb").write_bytes(b"damaged")
    with pytest.raises(ValueError,match="Corrupt result"):
        cli.review(local,config)


@pytest.mark.parametrize("response", [
    "", "null", "{}", "[]", "[0,null,0]", '[0,"0",0]',
    "[false,0,0]", "[0,0,false]", "[0,NaN,0]", "[0,Infinity,0]",
    "[0,0,0,0]", "not json", "[0,{},0]", "[0,0,-1]",
])
def test_ambiguous_balance_fails_safely(monkeypatch, response):
    client = cli.Colab.__new__(cli.Colab)
    client.prefix = ["colab", "--auth", "adc"]
    client.wsl = []
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **k:
                        SimpleNamespace(returncode=0, stdout=response))
    with pytest.raises(ValueError):
        client.verify_balance(0)

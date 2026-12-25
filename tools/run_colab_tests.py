"""Prepare a private Run All notebook. --execute --confirm-free runs one official Colab T4 session."""
import argparse
import base64
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
import zipfile

from scripts.package_worker import package
from src.artifact_io import atomic_json, file_digest, project_path
from tools.colab_bootstrap import unpack
from tools.drive_sync import transfer

ROOT = Path(__file__).resolve().parents[1]
JOBS = ROOT/"outputs/colab"
DEFAULT_DRIVE = "/content/drive/MyDrive/Walk2World"
SCOPES = "openid,"+",".join("https://www.googleapis.com/auth/"+s for s in
                            ("cloud-platform","userinfo.email","colaboratory"))


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def notebook(config, archive=None):
    cfg = dict(config, cli=False)
    if archive:
        cfg["source"] = "embedded"
    bootstrap = (ROOT/"tools/colab_bootstrap.py").read_text(encoding="utf-8")
    setup = ("import json, uuid\nfrom google.colab import drive\n"
             "CONFIG = json.loads("+repr(json.dumps(cfg))+")\n"
             "CONFIG['batch'] = CONFIG['batch'] or uuid.uuid4().hex\n"
             "print('Batch', CONFIG['batch'])\n"
             "drive.mount('/content/drive')\n")
    payload = base64.b64encode(archive.read_bytes()).decode("ascii") if archive else None
    cells = [{"cell_type":"markdown","id":"intro","metadata":{},"source":[
        "# Walk2World | T4 validation\n",
        "Use only an approved free T4 session. Run All writes new versioned results to the configured Drive folder. "
        "Check the folder and video hashes before running. Accept the Drive prompt. "
        "Weight downloads require separate approval. Keep this batch ID for recovery. "
        "Disconnect and delete the runtime after the results are saved or if a cell fails."]}]
    for key,code in (("settings",setup),("bootstrap",bootstrap),("worker","start(CONFIG, "+repr(payload)+")")):
        cells.append({"cell_type":"code","id":key,"metadata":{"collapsed":key=="worker"},
                      "outputs":[],"execution_count":None,"source":code.splitlines(keepends=True)})
    return {"nbformat":4,"nbformat_minor":5,"cells":cells,
            "metadata":{"accelerator":"GPU","colab":{"gpuType":"T4","omit_outputs":True},
                        "kernelspec":{"name":"python3","display_name":"Python 3","language":"python"}}}


def generate(folder,config):
    atomic_json(folder/"plan.json",config)
    archive = folder/"worker.zip" if config["source"]=="cli" else None
    atomic_json(folder/"Walk2World_RunAll.ipynb",notebook(config,archive))
    script = (ROOT/"tools/colab_bootstrap.py").read_text(encoding="utf-8")
    (folder/"launch.py").write_text(script+"\nstart("+repr(config)+")\n",encoding="utf-8")


def prepare(args):
    if args.resume:
        if not re.fullmatch(r"[0-9a-f]{32}",args.resume):
            raise ValueError("Invalid batch ID")
        folder = JOBS/args.resume
        config = load(folder/"plan.json")
        if config["batch"]!=args.resume or config.get("allow_downloads") is not False or config.get("triposr") is not False:
            raise ValueError("Mismatched batch")
    else:
        local_videos_dir = Path(args.videos_dir).resolve() if args.videos_dir else (ROOT / "test_videos")
        names = args.room or (sorted(f.name for f in local_videos_dir.iterdir()
            if f.suffix.lower() in {".mp4",".mov",".avi",".mkv",".webm"}) if args.all_rooms else [])
        if not names or len({Path(n).stem.lower() for n in names})!=len(names):
            raise ValueError("Choose --all-rooms or distinct --room video filenames")
        if any(not re.fullmatch(r"[A-Za-z0-9_-]+\.(mp4|mov|avi|mkv|webm)",n,re.I) for n in names):
            raise ValueError("Use simple video filenames")
        batch = uuid.uuid4().hex
        folder = JOBS/batch
        folder.mkdir(parents=True)
        videos = {n:file_digest(project_path(local_videos_dir,n)) for n in names}
        source = "github" if args.commit else "drive" if args.drive_worker else "cli"
        if args.commit:
            if not re.fullmatch("[0-9a-f]{40}",args.commit):
                raise ValueError("Use the complete Git commit SHA")
            subprocess.run(["git","cat-file","-e",args.commit+":tools/colab_job.py"],check=True,cwd=ROOT)
            tracked = subprocess.check_output(["git","show",args.commit+":tools/colab_bootstrap.py"],cwd=ROOT)
            if tracked.decode("utf-8").replace("\r\n","\n") != (ROOT/"tools/colab_bootstrap.py").read_text(encoding="utf-8"):
                raise ValueError("Use the bootstrap from the selected GitHub commit")
            revision = args.commit
        else:
            package(ROOT,folder/"worker.zip")
            revision = file_digest(folder/"worker.zip")
        config = dict(batch=batch,drive_root=args.drive_root,drive_id=args.drive_id,source=source,
                      drive_videos_subpath=args.drive_videos_subpath,
                      local_videos_dir=str(local_videos_dir.relative_to(ROOT)).replace("\\","/") if local_videos_dir.is_relative_to(ROOT) else str(local_videos_dir),
                      revision=revision,videos=videos,cli=True,preset=args.preset,
                      preprocess=args.preprocess,triposr=False,allow_downloads=False,
                      lock=load(args.lock) if args.lock else None)
        generate(folder,config)
    if config["source"]!="github":
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            unpack(folder/"worker.zip",root,config["revision"])
            current = root/"current.zip"
            package(ROOT,current)
            if file_digest(current)!=config["revision"]:
                raise ValueError("Source changed. Use a new batch or the original reviewed checkout.")
    vdir = Path(config.get("local_videos_dir") or "test_videos")
    if not vdir.is_absolute():
        vdir = ROOT / vdir
    for name,sha in config["videos"].items():
        if file_digest(project_path(vdir,name))!=sha:
            raise ValueError("Input video changed")
    expected = (ROOT/"tools/colab_bootstrap.py").read_text(encoding="utf-8")+"\nstart("+repr(config)+")\n"
    if (folder/"launch.py").read_text(encoding="utf-8")!=expected:
        raise ValueError("Launcher changed")
    return folder,config


class Colab:
    def __init__(self,auth="adc",distro="Ubuntu"):
        self.wsl = ["wsl.exe","-d",distro,"--exec"] if os.name=="nt" else []
        home = subprocess.check_output(self.wsl+["printenv","HOME"],text=True,timeout=45).strip() if self.wsl else str(Path.home())
        local = home+"/.local/share/walk2world/"
        config = home+"/.config/walk2world-gcloud"
        self.login = self.wsl+["env","CLOUDSDK_CONFIG="+config,local+"google-cloud-sdk/bin/gcloud",
                        "auth","application-default","login","--no-launch-browser","--disable-quota-project",
                        "--scopes="+SCOPES]
        command = local+"colab/bin/colab" if self.wsl else shutil.which("colab") or local+"colab/bin/colab"
        self.prefix = self.wsl+["env"]
        if auth=="adc":
            self.prefix.append("GOOGLE_APPLICATION_CREDENTIALS="+config+"/application_default_credentials.json")
        self.prefix.extend([command,"--auth",auth])

    def verify_balance(self, assignments):
        # CLI 0.8.1 formats the balance to two decimals. Query its own client
        # in the same environment, so a small positive balance cannot round to zero.
        probe = """import json,sys
from colab_cli.common import state,AuthProvider
state.auth_provider=AuthProvider(sys.argv[1])
u=state.client.get_consumption_user_info()
print(json.dumps([u.paid_compute_units_balance,u.consumption_rate_hourly,u.assignments_count]))
"""
        python = str(Path(self.prefix[-3]).with_name("python")) if not self.wsl else self.prefix[-3].rsplit("/",1)[0]+"/python"
        result = subprocess.run([*self.prefix[:-3],python,"-c",probe,self.prefix[-1]],cwd=ROOT,
                                capture_output=True,stdin=subprocess.DEVNULL,text=True,timeout=90)
        if result.returncode:
            raise RuntimeError("Cannot verify precise Colab balance with the installed CLI environment")
        try:
            values = json.loads(result.stdout.strip().splitlines()[-1])
            if not isinstance(values, list) or len(values) != 3:
                raise ValueError("Expected three usage values")
            balance, rate, count = values
            if any(type(value) not in (int, float) or not math.isfinite(value) for value in values):
                raise ValueError("Expected finite numeric usage values")
        except (ValueError, TypeError, IndexError, OverflowError) as exc:
            raise ValueError("Cannot establish free-compute eligibility from the CLI response") from exc
        if (balance!=0 or count!=assignments or rate<0
                or (assignments==0 and rate!=0)):
            raise ValueError("Paid balance, unexpected assignments or invalid usage. Stopping.")
        return {"balance":balance,"rate_per_hour":rate,"active_assignments":count}

    def call(self,*args,timeout=120,interactive=False,capture=False):
        # Relative paths work on the Windows mount and native Linux. Never log OAuth URLs.
        capture = capture or args[0] in {"upload", "download"}
        prefix = self.prefix
        if args[0]=="drivemount" and self.wsl:
            # Detach from WSL's separate /dev/tty. The CLI then reads the
            # user's approval from the same stdin as the Windows terminal.
            prefix = [*self.wsl,"setsid","--wait",*self.prefix[len(self.wsl):]]
        proc = subprocess.run([*prefix,*map(str,args)],cwd=ROOT,text=True,encoding="utf-8",errors="replace",
            timeout=timeout,stdin=None if interactive else subprocess.DEVNULL,
            stdout=subprocess.PIPE if capture else None,stderr=subprocess.PIPE if capture else None)
        if proc.returncode:
            if capture and re.search(r"quota|rate.?limit|resource.?exhausted|\b429\b|too many requests",
                                     (proc.stdout or "")+" "+(proc.stderr or ""), re.I):
                raise ValueError("Colab quota or rate limit reached. No automatic retry.")
            raise RuntimeError(f"Colab {args[0]} failed ({proc.returncode}). Check authentication, entitlement and quota.")
        return proc.stdout or ""

    def check(self):
        version = self.call("version",capture=True)
        if not re.search(r"^Version: 0\.8\.1\s*$",version,re.M):
            raise RuntimeError("Use the tested google-colab-cli 0.8.1 or review CLI changes first")
        try:
            usage = self.call("usage",capture=True)
        except RuntimeError as exc:
            raise RuntimeError("Colab account unavailable. Run python -m tools.run_colab_tests --login "
                               "in VS Code, then --check. No allocation.") from exc
        require_idle_free(usage)
        self.verify_balance(0)
        print("CLI available. Zero reported balance, rate and active assignments. T4 capacity unknown until allocation.")


def require_idle_free(usage):
    for pattern in (r"Current balance: ([0-9.]+) compute units",r"Usage rate: ([0-9.]+)/hr",r"Active assignments: (\d+)"):
        matches = re.findall("^"+pattern+"$",usage,re.M)
        if len(matches)!=1 or float(matches[0])!=0:
            raise ValueError("Paid balance, active usage or unknown account state. No allocation.")


def retry(action,limit):
    for attempt in range(limit+1):
        try:
            return action()
        except (RuntimeError,subprocess.TimeoutExpired,OSError):
            if attempt==limit:
                raise
            time.sleep(min(2**attempt,8))


def retrieve(client,folder,config,retries):
    batch = config["batch"]
    chunks = folder/"downloads"
    chunks.mkdir(exist_ok=True)
    def fetch(name,sha=None):
        dest = chunks/name
        if dest.exists() and sha and file_digest(dest)==sha:
            return dest
        def once():
            path = chunks/(uuid.uuid4().hex+".partial")
            client.call("download","-s",client.session,"content/"+name,path.relative_to(ROOT).as_posix(),timeout=300)
            if sha and file_digest(path)!=sha:
                raise IOError("Download digest mismatch")
            path.replace(dest)
        retry(once,retries)
        return dest
    idx = load(fetch(f"w2w_{batch}.json"))
    rooms = [Path(k).stem for k in config["videos"]]
    if idx["batch"]!=batch or idx["rooms"]!=rooms or not 0<len(idx["parts"])<=512:
        raise ValueError("Unexpected result inventory")
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        archive = Path(temp)/"result.zip"
        with archive.open("xb") as f:
            for i,part in enumerate(idx["parts"]):
                if part["name"]!=f"w2w_{batch}_{i:04}.part":
                    raise ValueError("Unexpected part name")
                f.write(fetch(part["name"],part["sha256"]).read_bytes())
        if file_digest(archive)!=idx["sha256"]:
            raise ValueError("Damaged result")
        with zipfile.ZipFile(archive) as bundle:
            if sum(x.file_size for x in bundle.infolist())>4*1024**3:
                raise ValueError("Oversized result")
            for item in bundle.infolist():
                if item.filename.split("/")[0] not in rooms or item.is_dir():
                    raise ValueError("Unknown result path")
                path = project_path(temp,"unpacked/"+item.filename)
                path.parent.mkdir(exist_ok=True,parents=True)
                with path.open("xb") as out, bundle.open(item) as src:
                    shutil.copyfileobj(src,out)
                transfer(path,project_path(folder/"results",item.filename),True)


def execute(client,folder,config,retries,timeout):
    client.check()
    client.session = "w2w-"+uuid.uuid4().hex[:14]
    session = client.session
    state = {"session":session,"batch":config["batch"],"status":"requesting","released":False}
    log = folder/("session_"+session+".json")
    atomic_json(log,state)
    try:
        client.call("new","-s",session,"--gpu","T4",timeout=240)
        state["status"]="allocated"
        atomic_json(log,state)
        state["allocation_usage"]=client.verify_balance(1)
        atomic_json(log,state)
        print("Allocated session usage",state["allocation_usage"],flush=True)
        client.call("drivemount","-s",session,timeout=420,interactive=True)
        # CLI 0.8.1 can exit zero after a Python exception in drive.mount().
        probe = folder/("mount_"+session+".py")
        probe.write_text("from pathlib import Path\n"
                         "mount=Path('/content/drive/MyDrive')\n"
                         "if not mount.is_dir(): raise RuntimeError('Drive mount failed')\n"
                         f"root=Path({config['drive_root']!r}).resolve()\n"
                         f"vsub={config.get('drive_videos_subpath','test_videos')!r}\n"
                         "if not root.is_relative_to('/content/drive') or not (root/vsub).is_dir(): "
                         "raise RuntimeError('Check the Walk2World video folder path')\n"
                         "if not (root/'weights').is_dir(): raise RuntimeError('Drive weights missing')\n"
                         "print('W2W_DRIVE_READY')\n",encoding="utf-8")
        state["status"]="checking_drive"
        atomic_json(log,state)
        try:
            output = client.call("exec","-s",session,"--timeout","60","-f",
                                 probe.relative_to(ROOT).as_posix(),capture=True)
        except RuntimeError as exc:
            raise RuntimeError("Drive mount or project folder check failed before upload") from exc
        if "W2W_DRIVE_READY" not in output.splitlines():
            raise RuntimeError("Missing Drive mount evidence before upload")
        state["before_upload"]=client.verify_balance(1)
        atomic_json(log,state)
        if config["source"]=="cli":
            retry(lambda:client.call("upload","-s",session,(folder/"worker.zip").relative_to(ROOT).as_posix(),
                                     "content/worker_"+config["batch"]+".zip"),retries)
        state["status"]="executing"
        atomic_json(log,state)
        client.call("exec","-s",session,"--timeout",str(timeout),"-f",
                    (folder/"launch.py").relative_to(ROOT).as_posix(),timeout=timeout+120)
        state["status"]="retrieving"
        atomic_json(log,state)
        retrieve(client,folder,config,retries)
        state["status"]="downloaded"
    finally:
        try:
            client.call("stop","-s",session,timeout=120)
            state["released"]=True
        except (Exception,KeyboardInterrupt):
            print("Cleanup unconfirmed. Check Colab Manage Sessions for",session,file=sys.stderr)
            raise
        finally:
            atomic_json(log,state)


def verify_recovery(directory, result, inference):
    """Cross-check an interrupted batch against its archived Drive evidence."""
    receipt = load(directory/"completed.json")
    if file_digest(result/"benchmark.json")!=receipt["benchmark_sha256"]:
        raise ValueError("Benchmark differs from Drive receipt")
    source = directory/"inference"
    if (load(source/"inference_manifest.json")!=inference or load(source/"job.json")!=inference["job"]
            or load(source/"revisions.json")!=inference["job"]["revisions"]):
        raise ValueError("Drive inference record differs from the local export")
    for name in ("selection","vggt","dino","sam"):
        checkpoint = load(source/(name+"_checkpoint.json"))
        details = {k:v for k,v in checkpoint.items() if k not in ("artifacts","identity")}
        if details!=inference["stages"][name] or details["status"]!="complete":
            raise ValueError(f"Drive checkpoint mismatch for {name}")
        for rel,digest in checkpoint["artifacts"].items():
            if not rel.startswith("masks_preview/") and inference["artifacts"].get(rel)!=digest:
                raise ValueError(f"Drive checkpoint artifact mismatch for {rel}")
    for rel,sha in inference["artifacts"].items():
        if file_digest(project_path(source,rel))!=sha:
            raise ValueError(f"Corrupt inference artifact {rel}")
    return len(inference["artifacts"])


def review(folder,config,*,recovery=None):
    from tools.benchmarks import measure,compare
    from src.pipeline_runner import verify_inference
    from src.validation.quality import assess
    comparisons = {}
    issues = []
    checks = {}
    warnings = {}
    if recovery:
        if config["source"]!="github" and file_digest(folder/"worker.zip")!=config["revision"]:
            raise ValueError("Archived worker checksum mismatch")
    for name,digest in config["videos"].items():
        stem = Path(name).stem
        result = project_path(folder/"results",stem)
        manifest = load(result/"scene_manifest.json")
        journal = load(result/"run_manifest.json")
        inference = journal["inference"]
        job = inference["job"]
        if (job["video_sha256"]!=digest or job["batch"]!=config["batch"] or job["revision"]!=config["revision"]
                or journal["status"]!="complete" or not job["cuda"] or not re.search(r"\bT4\b",job["gpu"])
                or job["preset"]!=config["preset"] or job["preprocess"]!=config["preprocess"]
                or (config["lock"] and job["revisions"]!=config["lock"])
                or manifest["room_id"]!=stem or set(manifest["modes"])!={"greybox","realistic","stylized"}
                or len(set(manifest["modes"].values()))!=3):
            raise ValueError("Unverified source, device or incomplete scene")
        verify_inference(inference,journal["keyframe_selection"],journal["identity"]["inputs"])
        if recovery:
            vdir_r = Path(config.get("local_videos_dir") or "test_videos")
            if not vdir_r.is_absolute():
                vdir_r = ROOT / vdir_r
            if file_digest(project_path(vdir_r,name))!=digest:
                raise ValueError(f"Original video changed for {stem}")
            checks[stem]=verify_recovery(project_path(recovery,stem),result,inference)
        for k in ("vggt","dino","sam"):
            stage = inference["stages"][k]
            if stage["status"]!="complete" or stage["peak_cuda_allocated_bytes"]<=0:
                raise ValueError("Missing GPU stage evidence")
        stages = journal["stages"]
        if not {"geometry","textures","export","quality"} <= stages.keys():
            raise ValueError("Missing CPU stages")
        if not {"scene_manifest.json", "playability_report.json", *manifest["modes"].values()} <= stages["export"]["artifacts"].keys():
            raise ValueError("Incomplete export evidence")
        for stage in stages.values():
            if stage["status"]!="complete":
                raise ValueError("Incomplete CPU stage")
            for rel,sha in stage["artifacts"].items():
                if file_digest(project_path(result,rel))!=sha:
                    raise ValueError(f"Corrupt result {rel}")
        for rel in manifest["modes"].values():
            project_path(result,rel)
        current = measure(result)
        assessment = assess(manifest,result)
        issues.extend(assessment["critical_errors"])
        warnings[stem] = assessment["warnings"]
        baseline = ROOT/"outputs"/("phase0" if stem=="room_01" else stem)
        if config.get("baselines",{}).get(stem):
            baseline = Path(config["baselines"][stem])
            if not (baseline/"scene_manifest.json").is_file():
                raise FileNotFoundError(f"Missing comparison baseline for {stem}")
        comparisons[stem] = compare(measure(baseline),current) if (baseline/"scene_manifest.json").is_file() else {"current":current}
        lost = comparisons[stem].get("lost_opening_types",[])
        if lost:
            print(f"{stem}: no remaining {', '.join(lost)} openings from the baseline. Inspect source frames and wall fit.")
        print(f"{stem}: {len(warnings[stem])} quality warnings, {len(assessment['critical_errors'])} critical errors")
    report = folder/("comparison_"+uuid.uuid4().hex[:8]+".json")
    atomic_json(report,{"batch":config["batch"],"rooms":comparisons,"critical":issues,
                        "review_warnings":warnings,"verified_inference_files":checks})
    print("Verified result report",report)
    if issues:
        raise ValueError("Critical geometry findings, inspect the report")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--login",action="store_true")
    mode.add_argument("--all-rooms",action="store_true")
    mode.add_argument("--room",action="append")
    mode.add_argument("--resume")
    mode.add_argument("--review")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--drive-worker",action="store_true")
    source.add_argument("--commit")
    p.add_argument("--drive-root",default=DEFAULT_DRIVE)
    p.add_argument("--drive-videos-subpath",default="test_videos",help="Subfolder inside drive-root containing authorized input videos")
    p.add_argument("--videos-dir",help="Local directory containing the input videos (default: test_videos)")
    settings = ROOT/"outputs/walk2world.local.json"
    p.add_argument("--drive-id",default=os.environ.get("W2W_DRIVE_ID") or
                   (load(settings).get("drive_id") if settings.is_file() else None))
    p.add_argument("--lock",type=Path)
    p.add_argument("--baseline",type=Path,help="Compare to a previous verified results folder with one subfolder per room")
    p.add_argument("--recovery-dir",type=Path,help="With --review, verify archived ROOM/completed.json and ROOM/inference files")
    p.add_argument("--preset",choices=["light","balanced","hybrid","detail"])
    p.add_argument("--preprocess",choices=["pad","crop"],default="pad")
    p.add_argument("--auth",choices=["adc","oauth2"],default="adc")
    p.add_argument("--distro",default="Ubuntu")
    p.add_argument("--retries",type=int,choices=range(4),default=1,help="File transfers only")
    p.add_argument("--timeout",type=int,default=3600)
    p.add_argument("--execute",action="store_true",help="Authorize Drive writes and a single T4 request")
    p.add_argument("--confirm-free",action="store_true",help="Confirm account has no paid units or billing")
    a = p.parse_args(argv)
    if a.recovery_dir and not a.review:
        p.error("--recovery-dir requires --review")
    if a.check or a.login:
        cli = Colab(a.auth,a.distro)
        if a.login:
            if a.auth=="adc":
                subprocess.run(cli.login,check=True)
            else:
                cli.call("usage",interactive=True,timeout=420)
        return cli.check()
    if a.review or a.resume:
        batch = a.review or a.resume
        if not re.fullmatch("[0-9a-f]{32}",batch):
            p.error("Invalid batch ID")
        folder = JOBS/batch
        config = load(folder/"plan.json")
        if config["batch"]!=batch or not config["videos"]:
            p.error("Batch identity or input list mismatch")
        if a.review or all((project_path(folder/"results",Path(n).stem)/"benchmark.json").is_file() for n in config["videos"]):
            if a.baseline:
                config["baselines"] = {Path(n).stem:str(a.baseline/Path(n).stem) for n in config["videos"]}
            print("Reviewing existing outputs locally. No runtime requested.")
            return review(folder,config,recovery=a.recovery_dir)
    if a.execute and (not a.confirm_free or a.timeout<60):
        p.error("Live runs need --confirm-free and a timeout of at least 60 seconds")
    folder,config = prepare(a)
    print("Batch",config["batch"],"revision",config["revision"],flush=True)
    print("Notebook",folder/"Walk2World_RunAll.ipynb",flush=True)
    if not a.execute:
        print("Prepared locally. No cloud write or GPU request.")
        return
    if a.baseline:
        config["baselines"] = {Path(n).stem:str(a.baseline/Path(n).stem) for n in config["videos"]}
    execute(Colab(a.auth,a.distro),folder,config,a.retries,a.timeout)
    review(folder,config)


if __name__=="__main__":
    try:
        main()
    except (ValueError,KeyError,OSError,RuntimeError,subprocess.SubprocessError) as error:
        sys.exit(f"Stopped: {error}")

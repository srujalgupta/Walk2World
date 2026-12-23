"""Run repository tasks from a Windows or Linux development terminal."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

from src.artifact_io import atomic_json
from tools.run_colab_tests import ROOT, JOBS


def run(*cmd):
    subprocess.run(list(map(str,cmd)),cwd=ROOT,check=True)


def python(*args):
    run(sys.executable,"-m",*args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=["doctor","test","preflight","studio","webgl","validate","cached","export",
        "benchmark","worker","sync-status","sync-dry","report","unity-fixture","login","check"])
    parser.add_argument("args",nargs="*")
    a = parser.parse_args()
    if a.task=="doctor":
        print("Python",sys.version.split()[0])
        for name in ("git","gh","node","wsl","nvidia-smi","Unity","colab"):
            print(name,"found" if shutil.which(name) else "not on PATH")
        if shutil.which("wsl"):
            run("wsl.exe","-l","-v")
            run("wsl.exe","-d","Ubuntu","--exec","sh","-lc","~/.local/share/walk2world/colab/bin/colab version")
        python("pip","check")
    elif a.task in ("test","preflight"):
        python("pytest","-q","-rs","--tb=short","-p","no:cacheprovider")
        run("node","--test","tests/test_studio.mjs")
        if all((ROOT/"outputs"/room/"scene_manifest.json").exists() for room in ("phase0","room_02")):
            python("scripts.verify_manifest_exports","--strict-resources")
        if a.task=="preflight":
            python("tools.run_colab_tests","--all-rooms")
    elif a.task=="studio":
        print("http://127.0.0.1:8080/viewer/",flush=True)
        python("http.server","8080","--bind","127.0.0.1")
    elif a.task=="webgl":
        python("scripts.verify_studio","--headless","--channel","bundled",*(["--sample"] if a.args==["sample"] else []))
    elif a.task=="validate":
        for path in a.args or ["schemas/sample_manifest.json"]:
            python("src.manifest_validation",path)
    elif a.task in ("cached","export"):
        for path in a.args or ["outputs/phase0","outputs/room_02"]:
            python("src.pipeline_runner",path,"--playable",*(["--reconstruct"] if a.task=="cached" else []))
    elif a.task=="benchmark":
        from tools.benchmarks import measure,compare
        paths = [Path(s) for s in a.args]
        if len(paths)!=2:
            parser.error("Supply baseline and new run directories")
        print(json.dumps(compare(*map(measure,paths)),indent=2))
    elif a.task=="worker":
        python("tools.run_colab_tests","--all-rooms")
    elif a.task in ("login","check"):
        python("tools.run_colab_tests","--"+a.task)
    elif a.task=="sync-status":
        run("git","status","-sb")
        run("git","ls-remote","--heads","origin")
    elif a.task=="sync-dry":
        if len(a.args)!=2:
            parser.error("Supply mounted Drive folder and batch ID")
        python("tools.drive_sync",*a.args)
    elif a.task=="report":
        import tempfile
        folder = ROOT/"outputs"
        folder.mkdir(exist_ok=True)
        out = Path(tempfile.mkdtemp(prefix="dev_",dir=folder))/"status.json"
        def git(*args):
            return subprocess.check_output(["git",*args],cwd=ROOT,text=True).strip()
        atomic_json(out,{"head":git("rev-parse","HEAD"),"branch":git("branch","--show-current"),
            "changed_paths":len(git("status","--porcelain","-uall").splitlines()),
            "jobs":{p.parent.name:{"revision":json.loads(p.read_text())["revision"],
                "comparisons":[f.name for f in p.parent.glob("comparison_*.json")]} for p in JOBS.glob("*/plan.json")}})
        print(out)
    else:
        python("scripts.unity_fixture")


if __name__=="__main__":
    main()

"""Read-only pre-staging checks. Report paths only, never matched secrets."""
from pathlib import Path
import json
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = re.compile(r"(?i)(^|/)(outputs|weights|test_videos|keyframes|\.venv[^/]*|__pycache__|\.env[^/]*|\.config)(/|$)|"
                     r"(?i:credentials|secret|token\.json|\.pem$|\.key$)")
SENSITIVE = re.compile(r"(?i)\b(?:gh[pousr]_|github_pat_|hf_|AIza)[a-z0-9_-]{18,}|-----BEGIN [A-Z ]*PRIVATE KEY|"
                       r"(?:drive\.google\.com/drive/folders|colab\.research\.google\.com/drive)/[a-z0-9_-]{15,}|"
                       r"(?i:[A-Z]:[\\/]Users[\\/]|/home/[a-z0-9_.-]+/)|"
                       r"(?i:(?:api_key|password|client_secret|refresh_token)\s*[=:]\s*['\"][a-z0-9_-]{8,})")
SAFE_SUFFIXES = {".md",".py",".mjs",".js",".html",".cs",".asmdef",".json",".yml",".yaml",".ipynb",".txt"}


def candidates():
    def paths(*cmd):
        data = subprocess.check_output(["git",*cmd,"-z"],cwd=ROOT)
        return {n.decode("utf-8") for n in data.split(b"\0") if n}
    return sorted(paths("diff","--name-only","HEAD") | paths("ls-files","--others","--exclude-standard"))


def review():
    files = candidates()
    issues = []
    for rel in files:
        p = ROOT/rel
        if (PRIVATE.search(rel) or p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(ROOT)
                or p.stat().st_size>2_000_000 or (p.suffix not in SAFE_SUFFIXES and rel!=".gitignore")):
            issues.append(rel)
            continue
        text = p.read_text(encoding="utf-8-sig")
        if SENSITIVE.search(text) or "\0" in text:
            issues.append(rel)
        if p.suffix==".ipynb":
            for cell in json.loads(text)["cells"]:
                if cell.get("outputs") or cell.get("execution_count") is not None:
                    issues.append(rel)
    print(len(files),"changed or new paths.",len(set(issues)),"flagged.")
    if issues:
        raise SystemExit("\n".join(sorted(set(issues))))
    return files


if __name__=="__main__":
    review()

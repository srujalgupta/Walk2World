"""Create a self-contained Unity fixture in an isolated run directory."""
import json
from pathlib import Path
import tempfile

from src.artifact_io import atomic_json
from src.pipeline_runner import run_project


def main():
    Path("outputs").mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="unity_fixture_",dir="outputs"))
    sample = json.loads(Path("schemas/sample_manifest.json").read_text(encoding="utf-8"))
    sample["realistic_textures"] = {"source":"fallback_synthesized"}
    atomic_json(root/"source/scene_manifest.json",sample)
    _, out = run_project(root/"source", playable=True, runs_dir=root/"runs")
    report = json.loads((out/"scene_quality_report.json").read_text(encoding="utf-8"))
    if report["critical_errors"]:
        raise ValueError(report["critical_errors"])
    print(out)


if __name__ == "__main__":
    main()

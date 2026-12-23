"""Compare fixed and sequence-based selection without running inference."""
import argparse
from pathlib import Path
import statistics
import tempfile
import time
import json

import cv2
import numpy as np

from src.artifact_io import atomic_json, file_digest
from scripts.frame_evidence import match_cache, coverage
from src.capture_motion import describe, compare, advice
from src.preflight_check import extract_sharp_keyframes, check_video_quality, _resize_max_side


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("videos", nargs="*", type=Path, default=sorted(Path("test_videos").glob("room_0?.mp4")))
    args = parser.parse_args()
    if not args.videos:
        parser.error("Supply a video path")
    Path("outputs").mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="capture_", dir="outputs"))
    reports = []
    for i, video in enumerate(args.videos):
        digest = file_digest(video)
        report = {"quality": check_video_quality(video), "sha256": digest}
        cache = {"room_01": "phase0", "room_02": "room_02"}.get(video.stem)
        evidence = match_cache(video, Path("outputs")/cache) if cache else {}
        report["cache_evidence"] = evidence
        for preset in (None, "balanced", "hybrid"):
            name = preset or "fixed"
            dest = root / f"{i}_{video.stem}" / name
            start = time.perf_counter()
            saved = extract_sharp_keyframes(video, dest, preset=preset)
            seconds = round(time.perf_counter() - start, 3)
            meta = json.loads((dest/"keyframes_meta.json").read_text(encoding="utf-8"))
            assert digest == meta["input_sha256"]
            ids = [k["frame_idx"] for k in meta["keyframes"]]
            assert sorted(set(ids)) == ids
            views = [describe(_resize_max_side(cv2.imread(str(f)), 640)) for f in saved]
            pairs = [compare(a,b) for a,b in zip(views,views[1:])]
            report[name] = {
                "frames": len(saved), "seconds": seconds, "motion": advice(pairs)[0],
                "source_indices":ids, "timestamps_s":[k["timestamp_s"] for k in meta["keyframes"]],
                "blurry_views":sum(k["sharpness"] < 55 for k in meta["keyframes"]),
                "non_adjacent_repeats":int(sum(cv2.absdiff(a.tiny,b.tiny).mean()<3
                                               for i,a in enumerate(views) for b in views[i+2:])),
                "matched_evidence":coverage(ids,evidence),
                "median_matched_displacement":float(np.median([p["displacement"] for p in pairs if p["displacement"] is not None]))
                if any(p["displacement"] is not None for p in pairs) else None,
                "median_overlap": statistics.median(p["overlap"] for p in pairs) if pairs else None,
                "median_sharpness": statistics.median(k["sharpness"] for k in meta["keyframes"])
            }
        reports.append(report)
        atomic_json(root/"report.json", reports)
        for key in ("fixed","balanced","hybrid"):
            print(video.name,key,{k:v for k,v in report[key].items() if k not in ("timestamps_s","source_indices")},flush=True)
    print(root/"report.json")


if __name__ == "__main__":
    main()

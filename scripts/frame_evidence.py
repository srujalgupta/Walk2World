"""Relate legacy keyframes to the video without assuming identical sampling."""
import json
import re

import cv2
import numpy as np


def match_cache(video, root):
    paths = sorted((root/"keyframes").glob("frame_*.jpg"))
    if not paths or not (root/"detections.json").is_file():
        return {}
    detections = json.loads((root/"detections.json").read_text(encoding="utf-8"))
    frames = [cv2.imread(str(f)) for f in paths]
    originals = [f.read_bytes() for f in paths]
    def thumb(frame):
        return cv2.resize(frame,(48,48),interpolation=cv2.INTER_AREA)
    targets = np.float32([thumb(frame) for frame in frames])
    nearest = [None]*len(frames)
    cap = cv2.VideoCapture(str(video))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        index = 0
        while True:
            ok,frame = cap.read()
            if not ok:
                break
            errors = np.abs(targets-thumb(frame)).mean(axis=(1,2,3))
            encoded = {}
            for i,error in enumerate(errors):
                if nearest[i] and error>=nearest[i]["thumbnail_mae"]:
                    continue
                size = frames[i].shape[:2][::-1]
                scaled = frame if frame.shape[:2][::-1]==size else cv2.resize(frame,size,interpolation=cv2.INTER_AREA)
                if size not in encoded:
                    encoded[size] = cv2.imencode(".jpg",scaled,[cv2.IMWRITE_JPEG_QUALITY,95])[1].tobytes()
                jpg = encoded[size]
                nearest[i] = {"file":paths[i].name, "source_index":index,
                              "timestamp_s":round(index/fps,3) if fps else None,
                              "thumbnail_mae":float(error),"exact_jpeg":jpg==originals[i],
                              "labels":[d["label"] for d in detections.get(paths[i].name,[])],
                              "has_detections_record":paths[i].name in detections}
            index+=1
    finally:
        cap.release()
    if None in nearest:
        return {}
    if (root/"vggt_out.npz").is_file():
        with np.load(root/"vggt_out.npz",allow_pickle=False) as npz:
            if "extrinsic" in npz:
                poses = npz["extrinsic"]
                for row in nearest:
                    idx = int(re.search(r"(\d+)\.jpg",row["file"])[1])
                    if idx<len(poses):
                        pose=poses[idx]
                        row["camera_raw"]=(-pose[:3,:3].T @ pose[:3,3]).tolist()
    return nearest


def coverage(indices,evidence):
    # A nearest neighbour alone does not authorize transferring semantic labels.
    by_index = {r["source_index"]:r for r in evidence or [] if r["exact_jpeg"]}
    matched = [by_index[i] for i in indices if i in by_index]
    known = [r for r in matched if r["has_detections_record"]]
    result = {"exact_matches":len(matched),"labelled_views":len(known),"parallax_m":None}
    for token in ("door","window","floor","wall","bed","cabinet","counter"):
        result[token] = sum(any(token in label.split() for label in r["labels"]) for r in known) if known else None
    result["camera_step_raw"] = [float(np.linalg.norm(np.subtract(by_index[a]["camera_raw"],by_index[b]["camera_raw"])))
        for a,b in zip(indices,indices[1:]) if all(i in by_index and "camera_raw" in by_index[i] for i in (a,b))]
    return result

"""Trace observed openings independently of the generated wall IDs."""
from collections import Counter
import json
from pathlib import Path
import re

import cv2
import numpy as np

from src.artifact_io import atomic_bytes, atomic_json

FILES = ("opening_candidates.json", "opening_diagnostics.json", "opening_debug_overlay.png")


class OpeningTrace:
    def __init__(self):
        self.rows = {}
        self.meta = {}

    def register(self, frame, items, normalize):
        for i, item in enumerate(items):
            label = item["label"]
            category = normalize(label)
            if category not in ("window", "door") and not re.search("door|window|mirror", label, re.I):
                continue
            self.rows[frame, i] = dict(
                candidate_id=f"{Path(frame).stem}:{i}", frame=frame, detection_index=i,
                raw_label=label, category=category, score=item.get("score", 0),
                box_xyxy=item["box_xyxy"], valid_points=None, supporting_frames=0,
                width_m=None, height_m=None, wall_id=None, wall_distance_m=None,
                status="rejected", stage="normalization", reason="not_an_opening")
            if category in ("window", "door"):
                self.update(frame, i, stage="mask", reason="missing_frame_masks")

    def update(self, frame, i, **fields):
        row = self.rows.get((frame, i))
        if row is not None and row["category"] in ("door", "window"):
            row.update(fields)

    def observe(self, det, **fields):
        self.update(det.frame_name, det.det_idx, **fields)

    def finish(self, manifest):
        final = {}
        for wall in manifest["reconstruction_meta"].get("texture_projection_geometry", {}).get("walls", []):
            for op in wall.get("openings", []):
                op.pop("_observations", None)
        for wall in manifest["walls"]:
            for op in wall["openings"]:
                ids = op.pop("_observations", [])
                for cid in ids:
                    final[cid] = (wall["id"], op["id"])
        for row in self.rows.values():
            cid = row["candidate_id"]
            if cid in final:
                wall, opening = final[cid]
                row.update(status="accepted", stage="manifest", reason=None,
                           final_wall_id=wall, opening_id=opening)
            elif row["stage"] == "resize":
                row.update(status="uncertain", reason="trimmed_by_resize")
        self.meta.update(alignment=manifest["reconstruction_meta"]["alignment"],
                         calibration=manifest["calibration_source"],
                         final_polygon=manifest["floor"]["polygon_xz"],
                         counts=dict(Counter(r["status"] for r in self.rows.values())))

    def write(self, destination, source):
        dest, src = Path(destination), Path(source)
        rows = list(self.rows.values())
        audit = src / "pre_sam_decisions.json"
        self.meta["pre_sam_available"] = audit.is_file()
        if audit.is_file():
            for item in json.loads(audit.read_text(encoding="utf-8")):
                if "detection_index" in item:
                    row = self.rows.get((item["frame"], item["detection_index"]))
                    if row is not None:
                        row["raw_id"] = item["raw_id"]
                elif item["category"] in ("door", "window"):
                    rows.append(dict(candidate_id=f'{Path(item["frame"]).stem}:raw{item["raw_id"]}',
                                     frame=item["frame"], raw_id=item["raw_id"], detection_index=None,
                                     raw_label=item["label"], category=item["category"], score=item["score"],
                                     box_xyxy=item["box_xyxy"], valid_points=None, supporting_frames=0,
                                     width_m=None, height_m=None, wall_id=None, wall_distance_m=None,
                                     status="rejected", stage="pre_sam", reason=item["reason"]))
            self.meta["counts"] = dict(Counter(r["status"] for r in rows))
        atomic_json(dest / FILES[0], rows)
        atomic_json(dest / FILES[1], self.meta)
        # One panel per candidate keeps overlapping duplicate masks legible.
        cols = 5
        sheet = np.full((max(1, (len(rows)+cols-1)//cols)*286, cols*212, 3), 28, np.uint8)
        colors = {"accepted": (90,215,100), "uncertain": (60,190,255), "rejected": (90,90,250)}
        with np.load(src / "masks.npz", allow_pickle=False) as masks:
            for n, row in enumerate(rows):
                x, y = (n % cols)*212, (n // cols)*286
                color = colors[row["status"]]
                frame = Path(row["frame"]).name
                path = src / "keyframes" / frame
                img = cv2.imread(str(path)) if path.is_file() else None
                if img is not None:
                    h, w = img.shape[:2]
                    mask_set = masks.get(Path(frame).stem)
                    if row["detection_index"] is not None and mask_set is not None and len(mask_set) > row["detection_index"]:
                        mask = mask_set[row["detection_index"]].astype(bool)
                        if mask.shape == (h,w):
                            img[mask] = .58*img[mask] + .42*np.asarray(color)
                    a,b,c,d = map(int,row["box_xyxy"])
                    cv2.rectangle(img, (a,b), (c,d), color, 3)
                    k = min(205/w, 222/h)
                    view = cv2.resize(img, (max(1,int(w*k)),max(1,int(h*k))))
                    sheet[y:y+len(view), x:x+view.shape[1]] = view
                lines = [row["candidate_id"]+" "+row["category"], row["status"],
                         row["reason"] or row["opening_id"]]
                for j, line in enumerate(lines):
                    scale = min(.39, 201/max(1, cv2.getTextSize(line, 0, 1, 1)[0][0]))
                    cv2.putText(sheet,line,(x+2,y+237+j*19),0,scale,color,1,cv2.LINE_AA)
        if not rows:
            cv2.putText(sheet,"No opening candidates",(10,40),0,.65,(220,220,220))
        atomic_bytes(dest / FILES[2], cv2.imencode(".png",sheet)[1].tobytes())


def add_reviewed_openings(manifest, edits):
    """Apply explicit measurements only. Require a matching room and unique IDs."""
    from copy import deepcopy
    from src.manifest_validation import inspect_manifest

    if edits.get("room_id") != manifest["room_id"] or not edits.get("add"):
        raise ValueError("Expected matching room_id and nonempty add list")
    result = deepcopy(manifest)
    # The opening changes both the reserved spawn area and the required colliders.
    previous_game = result.pop("gameplay", None)
    walls = {w["id"]: w for w in result["walls"]}
    for entry in edits["add"]:
        wall_id = entry["wall_id"]
        if wall_id not in walls:
            raise ValueError(f"Unknown wall {wall_id}")
        opening = dict(entry["opening"], source="manual", reviewed_candidate=entry.get("candidate_id"))
        walls[wall_id].setdefault("openings", []).append(opening)
    inspect_manifest(result).raise_for_errors()
    if previous_game:
        from src.playable import prepare_playable
        return prepare_playable(result, radius=previous_game["radius_m"], height=previous_game["height_m"],
                                margin=previous_game.get("margin_m", .025))
    return result

"""Summarize structural differences without claiming physical accuracy."""
from pathlib import Path
import argparse
import json
from collections import Counter

from shapely.geometry import Polygon


def summarize(folder):
    def read(name):
        path=folder/name
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    m=read("scene_manifest.json")
    poly=Polygon(m["floor"]["polygon_xz"])
    x,z,u,v=poly.bounds
    q=read("scene_quality_report.json")
    j=read("run_manifest.json")
    return {"folder":str(folder),"room":m["room_id"],"width_m":u-x,"depth_m":v-z,"area_m2":poly.area,
            "calibration":m.get("calibration_source"),"walls":len(m["walls"]),
            "openings":[[w["id"],o["type"],o["offset_m"],o["width_m"]] for w in m["walls"] for o in w.get("openings",[])],
            "categories":dict(Counter(p["category"] for p in m.get("props",[]))),
            "texture_source":m.get("realistic_textures",{}).get("source"),
            "warnings":[w["code"] for w in q["warnings"]] if q else None,
            "critical":q.get("critical_errors"),"accessibility":q.get("accessibility"),
            "gpu":j.get("inference",{}).get("stages"),"models":j.get("models"),
            "video":j.get("identity",{}).get("video")}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders",nargs="+",type=Path)
    print(json.dumps([summarize(p) for p in parser.parse_args().folders],indent=2))

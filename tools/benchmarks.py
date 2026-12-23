"""Measure local GLBs and compare matching semantic IDs. No scoring or inference."""
from collections import Counter
import json
from pathlib import Path

from scripts.compare_runs import summarize
from scripts.verify_manifest_exports import metrics
from src.artifact_io import project_path


def measure(folder):
    folder = Path(folder)
    data = summarize(folder)
    manifest = json.loads((folder/"scene_manifest.json").read_text(encoding="utf-8"))
    data["props"] = {p["id"]:{key:p.get(key) for key in
        ("category","center_xyz","size_whd","yaw_deg","confidence","geometry_source",
         "texture_source","stylized_asset_id","requires_review")} for p in manifest.get("props",[])}
    data["counts"] = dict(Counter(o[1] for o in data["openings"]), props=len(data["props"]))
    for kind in ("door","window"):
        data["counts"].setdefault(kind,0)
    catalog = json.loads((Path(__file__).resolve().parents[1]/"assets_cc0/catalog.json").read_text(encoding="utf-8"))
    data["asset_review"] = []
    for prop in manifest.get("props",[]):
        asset = prop.get("asset_id") or prop.get("stylized_asset_id")
        if not asset or prop.get("stylized_asset_id_locked"):
            continue
        category = catalog["props"].get(asset,{}).get("category")
        if category != prop["category"] or (asset=="kenney/laptop" and prop["category"]!="laptop"):
            data["asset_review"].append({"id":prop["id"],"category":prop["category"],
                "asset":asset,"catalog_category":category,"action":"Confirm asset against source views"})
    data["modes"] = {}
    for name, filename in manifest.get("modes",{}).items():
        detail = metrics(project_path(folder,filename))
        detail.pop("nodes")
        data["modes"][name] = detail
    for filename, field in (("scene_quality_report.json","textures"),("playability_report.json","doors")):
        path = folder/filename
        if path.exists():
            data[field] = json.loads(path.read_text(encoding="utf-8")).get(field)
    journal = folder/"run_manifest.json"
    if journal.exists():
        log = json.loads(journal.read_text(encoding="utf-8"))
        data["unreferenced_meshes"] = [item["path"] for item in log.get("orphan_assets",[])]
        stages = log["stages"]
        data["stage_seconds"] = {k:v["runtime_seconds"] for k,v in stages.items()}
    return data


def compare(before, after):
    old, new = before["props"], after["props"]
    lost = [kind for kind in ("door","window")
            if before["counts"].get(kind,0)>0 and after["counts"].get(kind,0)==0]
    return {"baseline":before,"current":after,
            "lost_opening_types":lost,
            "delta":{k:after[k]-before[k] for k in ("width_m","depth_m","area_m2","walls")},
            "count_delta":{k:after["counts"].get(k,0)-before["counts"].get(k,0)
                           for k in ("door","window","props")},
            "added_ids":sorted(new.keys()-old.keys()),"missing_ids":sorted(old.keys()-new.keys()),
            "changed_ids":sorted(k for k in old.keys() & new.keys() if old[k]!=new[k]),
            "interpretation":"IDs can change across fits. Verify poses and materials against the footage."}

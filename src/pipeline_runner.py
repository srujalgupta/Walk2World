"""Isolated, content-checked, resumable CPU reconstruction/material/export runs.

Legacy phase2_pipeline remains available. This entry point never overwrites its
source folder, and reuses a checkpoint only when its inputs AND artifacts match.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from importlib import metadata
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import time
from typing import Callable
import uuid
import warnings

from src.artifact_io import atomic_json, file_digest, project_path
from src.asset_lifecycle import audit_orphans, retain_asset_assignments
from src.manifest_validation import inspect_manifest
from src.opening_diagnostics import FILES, OpeningTrace, add_reviewed_openings
from src.validation import playability

ROOT = Path(__file__).resolve().parent.parent
PIPELINE_VERSION = "0.3.0"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def fingerprints(paths: list[Path], root: Path) -> dict:
    return {p.relative_to(root).as_posix(): file_digest(p) for p in sorted(set(paths)) if p.is_file()}


def environment() -> dict:
    packages = {}
    for name in ("numpy", "scipy", "shapely", "trimesh", "opencv-python", "Pillow", "jsonschema", "torch", "transformers"):
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            packages[name] = None
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, check=False) if shutil.which("git") else None
    return {"python": platform.python_version(), "dependencies": packages,
            "repository_commit": (commit.stdout.strip() if commit else "") or "unknown",
            "source_files": fingerprints(list((ROOT / "src").rglob("*.py")) + list((ROOT / "schemas").glob("*.json")), ROOT)}


def _referenced_files(manifest: dict) -> set[str]:
    result = {p["realistic_mesh"] for p in manifest.get("props", []) if p.get("realistic_mesh")}
    def walk(value):
        if isinstance(value, dict):
            for k, v in value.items():
                if isinstance(v, str) and (k in {"albedo", "roughness", "normal", "secondary_albedo", "bedcover_albedo"} or k.endswith("_crop")):
                    result.add(v)
                else:
                    walk(v)
    textures = manifest.get("realistic_textures", {})
    walk(textures)
    result.update(textures.get("triposr_crops", {}).values())
    return result


def verify_inference(inference, selection, inputs):
    """Keep the original notebook format readable and validate staged worker jobs."""
    required = {"vggt_out.npz", "masks.npz", "detections.json", "keyframes/keyframes_meta.json"}
    required.update(p for p in inputs if p.startswith("keyframes/frame_") or
                    p in {"pointcloud.ply", "pre_sam_decisions.json"})
    artifacts = inference.get("artifacts", {})
    for name in sorted(required):
        if name not in artifacts:
            raise ValueError(f"Incomplete inference manifest: {name}")
    for name, digest in artifacts.items():
        if name not in inputs or inputs[name] != digest:
            raise ValueError(f"Stale inference input: {name}")
    models = inference.get("models", {})
    if not all(models.get(k, {}).get("id") for k in ("vggt", "dino", "sam")):
        raise ValueError("Incomplete inference model identities")
    if "job" not in inference and "pre_sam_decisions.json" not in inputs:
        return
    job = inference.get("job", {})
    if not selection.get("input_sha256") or selection["input_sha256"] != job.get("video_sha256"):
        raise ValueError("Inference video differs from selected frames")
    frames = [f["file"] for f in selection.get("keyframes", [])]
    actual = sorted(p for p in inputs if p.startswith("keyframes/frame_"))
    if (not frames or frames != [f"frame_{i:03d}.jpg" for i in range(len(frames))]
            or actual != ["keyframes/" + name for name in frames]):
        raise ValueError("Inference frame order or coverage differs from selection")
    for name in ("pre_sam_decisions.json", "pointcloud.ply"):
        if name not in artifacts:
            raise ValueError(f"Missing worker artifact: {name}")
    for name in ("vggt", "dino", "sam", "vggt_code"):
        sha = job.get("revisions", {}).get(name)
        if not re.fullmatch("[0-9a-f]{40}", sha or "") or (name in models and models[name].get("revision") != sha):
            raise ValueError(f"Inconsistent inference revision for {name}")


class RunJournal:
    def __init__(self, root: Path, identity: dict, *, resume: bool = False):
        self.root = root
        self.path = root / "run_manifest.json"
        if resume:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
            if self.data.get("pipeline_version") != PIPELINE_VERSION or self.data["identity"] != identity:
                raise ValueError("Run inputs, configuration or implementation changed; start a new run")
            exported = self.data["stages"].get("export", {}).get("artifacts", {})
            scene_path = root / "scene_manifest.json"
            if "scene_manifest.json" in exported and scene_path.exists() and file_digest(scene_path) != exported["scene_manifest.json"]:
                raise ValueError("Scene edited after export. Use its directory as a new source.")
        else:
            if root.exists() and any(root.iterdir()):
                raise ValueError("New run directory must be empty")
            root.mkdir(parents=True, exist_ok=True)
            self.data = {"schema_version": "1.0", "pipeline_version": PIPELINE_VERSION,
                         "run_id": root.name, "created_at": utc_now(), "identity": identity,
                         "stages": {}, "warnings": [], "errors": [], "status": "running"}
        self.save()

    def save(self):
        self.data["updated_at"] = utc_now()
        atomic_json(self.path, self.data)

    def stage(self, name: str, key: dict, action: Callable[[], dict], artifacts: Callable[[dict], list[Path]]) -> dict:
        old = self.data["stages"].get(name, {})
        checkpoint = self.root / "checkpoints" / f"{name}.json"
        hashes = old.get("artifacts", {})
        if (old.get("status") == "complete" and old.get("key") == key and f"checkpoints/{name}.json" in hashes
                and all(project_path(self.root, p).is_file() and file_digest(project_path(self.root, p)) == h
                        for p, h in hashes.items())):
            old["resume_hits"] = old.get("resume_hits", 0) + 1
            self.save()
            return json.loads(checkpoint.read_text(encoding="utf-8"))
        start = time.perf_counter()
        record = {"status": "running", "key": key, "started_at": utc_now()}
        self.data["status"] = "running"
        self.data["stages"][name] = record
        self.save()
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", UserWarning)
                result = action()
            record["warnings"] = list(dict.fromkeys(str(w.message) for w in caught))
            atomic_json(checkpoint, result)
            produced = [checkpoint, *artifacts(result)]
            if not all(path.is_file() for path in produced):
                raise ValueError(f"Stage {name} did not produce all declared artifacts")
            record.update(status="complete", artifacts=fingerprints(produced, self.root))
            return result
        except Exception as exc:
            record.update(status="failed", error=f"{type(exc).__name__}: {exc}")
            self.data["errors"].append({"stage": name, "time": utc_now(), "error": record["error"]})
            self.data["status"] = "failed"
            raise
        finally:
            record["runtime_seconds"] = round(time.perf_counter() - start, 4)
            record["peak_cpu_memory_bytes"] = None
            record["peak_gpu_memory_bytes"] = None
            # Windows peak working set is a process lifetime peak, not per-stage.
            try:
                import psutil
                record["process_peak_working_set_bytes"] = getattr(psutil.Process().memory_info(), "peak_wset", None)
            except ImportError:
                pass
            self.save()


def run_project(source: str | Path, *, runs_dir: str | Path | None = None,
                resume: str | Path | None = None, reconstruct: bool = False,
                style: str = "low_poly", video: str | Path | None = None,
                reconstruction_config: dict | None = None, run_triposr: bool = False,
                assets_dir: str | Path = ROOT / "assets_cc0", playable: bool = False,
                studio_manifest: str | Path | None = None,
                opening_edits: str | Path | None = None, radius: float | None = None,
                height: float | None = None, margin: float | None = None,
                texture_cache_dir: str | Path | None = None) -> tuple[dict, Path]:
    from src.room_builder import export_all_visual_modes
    from src.scene_reconstructor import reconstruct_scene
    from src.texture_extractor import extract_realistic_textures

    source, assets_dir = Path(source).resolve(), Path(assets_dir).resolve()
    initial = source / "scene_manifest.json"
    previous = json.loads(initial.read_text(encoding="utf-8")) if initial.is_file() else None
    if studio_manifest is not None:
        if reconstruct:
            raise ValueError("Reconstruction would discard Studio edits")
        raw = json.loads(Path(studio_manifest).read_text(encoding="utf-8"))
        if isinstance(raw, dict) and raw.get("walk2world_studio_project") is True and raw.get("schema_version") == 2:
            if not isinstance(raw.get("scene"), dict):
                raise ValueError("Invalid Studio v2 envelope")
            edited = raw["scene"]
        else:
            edited = raw
        if not isinstance(edited, dict) or not isinstance(edited.get("studio"), dict) or edited["studio"].get("version") != 1:
            raise ValueError("Expected a Studio version 1 manifest or version 2 project envelope")
        for stale in ("gameplay", "modes", "floorplan_diagram"):
            edited.pop(stale, None)
        if previous is None and (source / "sample_manifest.json").is_file():
            previous = json.loads((source / "sample_manifest.json").read_text(encoding="utf-8"))
        if not previous or edited.get("room_id") != previous.get("room_id"):
            raise ValueError("Studio file must match the source room")
        previous = edited
    if previous:
        inspect_manifest(previous, base_dir=source, assets_dir=assets_dir).raise_for_errors()
    inputs = [source / n for n in ("scene_manifest.json", "vggt_out.npz", "masks.npz", "detections.json",
                                    "pre_sam_decisions.json", "pointcloud.ply", "inference_manifest.json")]
    inputs += list((source / "keyframes").glob("*"))
    inputs += list((source / "props").glob("*.glb"))
    if previous:
        inputs += [project_path(source, p) for p in _referenced_files(previous)]
        for reference in _referenced_files(previous):
            if Path(reference).suffix.lower() not in {".glb", ".png", ".jpeg", ".jpg", ".webp"}:
                raise ValueError(f"Unsupported project asset: {reference}")
    if reconstruction_config and previous and not reconstruct:
        raise ValueError("Choose reconstruction to apply reconstruction_config")
    import inspect
    defaults = {k: p.default for k, p in inspect.signature(reconstruct_scene).parameters.items()
                if p.kind == p.KEYWORD_ONLY and k not in {"pointcloud_ply", "opening_trace"}}
    defaults["room_id"] = previous["room_id"] if previous else source.name
    game = (previous or {}).get("gameplay", {})
    capsule = {"radius": radius if radius is not None else game.get("radius_m",.28),
               "height": height if height is not None else game.get("height_m",1.75),
               "margin": margin if margin is not None else game.get("margin_m",.025)}
    config = {"reconstruct": reconstruct or previous is None, "style": style,
              "reconstruction": {**defaults, **(reconstruction_config or {})} if reconstruct or previous is None else {},
              "triposr": run_triposr, "playable": playable, "capsule": capsule}
    identity = {"source": str(source), "inputs": fingerprints(inputs, source), "configuration": config,
                "environment": environment(), "assets": fingerprints([p for p in assets_dir.rglob("*")
                    if p.suffix.lower() in {".glb", ".jpg", ".png", ".jpeg", ".webp", ".json"}], assets_dir),
                "video": {"filename": Path(video).name, "sha256": file_digest(video)} if video else None}
    if studio_manifest is not None:
        identity["inputs"]["studio_edit"] = file_digest(Path(studio_manifest))
    if opening_edits:
        identity["inputs"]["opening_edits"] = file_digest(Path(opening_edits))
    metadata_file = source / "keyframes/keyframes_meta.json"
    selection = json.loads(metadata_file.read_text(encoding="utf-8")) if metadata_file.exists() else {}
    video_hash = selection.get("input_sha256")
    if video and video_hash and identity["video"]["sha256"] != video_hash:
        raise ValueError("Video differs from cached keyframes. Rebuild inference inputs.")
    inference_file = source / "inference_manifest.json"
    inference = json.loads(inference_file.read_text(encoding="utf-8")) if inference_file.exists() else {}
    if inference_file.exists():
        verify_inference(inference, selection, identity["inputs"])
    elif (source / "job.json").exists() or (source / "pre_sam_decisions.json").exists():
        raise ValueError("Incomplete worker job. Finish inference first.")
    if not video and video_hash:
        identity["video"] = {"filename": Path(selection["video_path"]).name, "sha256": video_hash}
    base = Path(runs_dir).resolve() if runs_dir else source.parent / "runs" / source.name
    destination = Path(resume).resolve() if resume else base / (datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:8])
    if destination.resolve() == source or source.is_relative_to(destination.resolve()):
        raise ValueError("Output must be a separate run directory")
    journal = RunJournal(destination, identity, resume=bool(resume))
    if previous:
        journal.data["orphan_assets"] = audit_orphans(previous, source)
    journal.data["models"] = {"vggt": {"id": "facebook/VGGT-1B-Commercial", "revision": "unrecorded_in_legacy_cache"},
                              "dino": {"id": "IDEA-Research/grounding-dino-tiny", "revision": "unrecorded_in_legacy_cache"},
                              "sam": {"id": "facebook/sam2.1-hiera-small", "revision": "unrecorded_in_legacy_cache"}}
    journal.data["warnings"] = []
    if inference:
        journal.data["inference"] = inference
        journal.data["models"] = dict(inference["models"])
        if not all(model.get("revision") for model in inference["models"].values()):
            journal.data["warnings"].append("Incomplete model revision history")
    else:
        journal.data["warnings"].append("Legacy inference inputs lack a verified capture and model revision history")
    if run_triposr:
        journal.data["models"]["triposr"] = {"id": "stabilityai/TripoSR", "revision": "unrecorded"}
    if not selection:
        journal.data["warnings"].append("Original keyframe indices and timestamps unavailable")
    if not video_hash:
        journal.data["warnings"].append("Source video association unverified")

    def geometry():
        if reconstruct or previous is None:
            cfg = dict(reconstruction_config or {})
            trace = OpeningTrace()
            cfg["opening_trace"] = trace
            cfg.setdefault("room_id", previous["room_id"] if previous else source.name)
            result = reconstruct_scene(source / "vggt_out.npz", source / "masks.npz", source / "detections.json",
                                       pointcloud_ply=source / "pointcloud.ply" if (source / "pointcloud.ply").is_file() else None, **cfg)
            trace.write(destination, source)
            if previous:
                result.setdefault("reconstruction_meta", {})["asset_reconciliation_warnings"] = retain_asset_assignments(previous, result, asset_root=source)
        else:
            result = json.loads(json.dumps(previous))
        if opening_edits:
            result = add_reviewed_openings(result, json.loads(Path(opening_edits).read_text(encoding="utf-8")))
        inspect_manifest(result, base_dir=source, assets_dir=assets_dir).raise_for_errors()
        for reference in {p["realistic_mesh"] for p in result.get("props", []) if p.get("realistic_mesh")}:
            origin, target = project_path(source, reference), project_path(destination, reference)
            if origin.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(origin, target)
        return result

    manifest = journal.stage("geometry", {"inputs": identity["inputs"], "configuration": config}, geometry,
        lambda m: [project_path(destination, p["realistic_mesh"]) for p in m.get("props", []) if p.get("realistic_mesh") and project_path(destination, p["realistic_mesh"]).is_file()]
        + ([destination / name for name in FILES] if config["reconstruct"] else []))
    def stage_key(name):
        return journal.data["stages"][name]["artifacts"]

    texture_key = {"geometry": stage_key("geometry")}
    keyframes = source / "keyframes"
    journal.data["keyframe_selection"] = selection or None
    def textures():
        if studio_manifest is not None and not manifest.get("realistic_textures"):
            manifest["realistic_textures"] = {"source": "fallback_synthesized"}
        if manifest.get("realistic_textures") and not reconstruct:
            # Keep edited materials and crops when exporting a saved scene.
            for reference in _referenced_files({"realistic_textures": manifest["realistic_textures"]}):
                origin = project_path(source, reference)
                if origin.is_file():
                    target = project_path(destination, reference)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(origin, target)
            for prop in manifest.get("props", []):
                if "texture_source" not in prop:
                    if manifest["realistic_textures"].get("source") == "fallback_synthesized":
                        prop["texture_source"] = "synthesized"
                    else:
                        prop["texture_source"] = "unknown"
                        prop["requires_review"] = True
            return manifest
        if texture_cache_dir is not None:
            from src.texture_cache import (
                compute_texture_cache_key,
                extract_prop_texture_metadata,
                restore_prop_texture_metadata,
                store_textures_atomically,
                try_restore_textures_with_metadata,
            )
            c_root = Path(texture_cache_dir).resolve()
            ckey, cpayload = compute_texture_cache_key(source, manifest, keyframes)
            cached_tex, cached_prop_meta, hit_info = try_restore_textures_with_metadata(
                c_root, ckey, destination, require_prop_metadata=True,
            )
            journal.data["texture_cache"] = hit_info
            if cached_tex is not None:
                manifest["realistic_textures"] = cached_tex
                restore_prop_texture_metadata(manifest, cached_prop_meta)
                return manifest
            extracted = extract_realistic_textures(source, manifest, keyframes_dir=keyframes, output_root=destination)
            prop_meta = extract_prop_texture_metadata(extracted.get("props"))
            store_info = store_textures_atomically(
                c_root, ckey, destination, extracted.get("realistic_textures") or {}, cpayload,
                prop_metadata=prop_meta,
            )
            journal.data["texture_cache"].update(store_info)
            return extracted
        return extract_realistic_textures(source, manifest, keyframes_dir=keyframes, output_root=destination)

    manifest = journal.stage("textures", texture_key, textures,
        lambda m: [project_path(destination, ref) for ref in _referenced_files({"realistic_textures": m["realistic_textures"]})
                   if project_path(destination, ref).is_file()])
    if run_triposr:
        from src.triposr_runner import generate_triposr_hero_meshes
        manifest = journal.stage("hero", {"textures": stage_key("textures")},
            lambda: generate_triposr_hero_meshes(destination, manifest),
            lambda m: [project_path(destination, p["realistic_mesh"]) for p in m.get("props", []) if p.get("realistic_mesh")])
    input_stage = "hero" if run_triposr else "textures"

    def export():
        inspect_manifest(manifest, base_dir=destination, assets_dir=assets_dir).raise_for_errors()
        from src.playable import prepare_playable
        if playable or "gameplay" in manifest:
            result = prepare_playable(manifest, **capsule, report_dir=destination)
        else:
            playability.analyse(manifest, **capsule, out=destination)
            result = manifest
        atomic_json(destination / "scene_manifest.json", result)
        export_all_visual_modes(destination / "scene_manifest.json", style_preset=style, assets_dir=assets_dir)
        return json.loads((destination / "scene_manifest.json").read_text(encoding="utf-8"))

    manifest = journal.stage("export", {"input": stage_key(input_stage), "style": style}, export,
        lambda m: [destination / "scene_manifest.json", destination / "floorplan_diagram.png",
                   *[destination / n for n in (*m["modes"].values(), *playability.FILES)]])
    from src.validation.quality import assess
    def quality():
        report = assess(manifest,destination)
        atomic_json(destination / "scene_quality_report.json",report)
        return {"critical":len(report["critical_errors"]),"warnings":len(report["warnings"])}
    journal.data["quality"] = journal.stage("quality", {"export":stage_key("export"),
        "geometry":stage_key("geometry")}, quality,lambda _: [destination / "scene_quality_report.json"])
    journal.data["status"] = "complete"
    journal.data["alignment"] = manifest.get("reconstruction_meta", {}).get("alignment")
    journal.data["calibration_source"] = manifest.get("calibration_source")
    journal.data["shape_adjustments"] = manifest.get("reconstruction_meta", {}).get("shape_adjustments", [])
    journal.data["completed_stages"] = [n for n, s in journal.data["stages"].items() if s["status"] == "complete"]
    # V3.0 Alpha telemetry fix: always expose top-level stages_s, performance, and texture_cache
    stages_s = {n: s.get("runtime_seconds") for n, s in journal.data["stages"].items() if s.get("runtime_seconds") is not None}
    journal.data["stages_s"] = stages_s
    if journal.data.get("texture_cache") is None:
        journal.data["texture_cache"] = {
            "hit": False,
            "reason": "texture_cache_disabled" if texture_cache_dir is None else "not_invoked",
            "algorithm_version": None,
        }
    rss_mb = None
    peak_mb = None
    try:
        import psutil
        mi = psutil.Process().memory_info()
        rss_mb = round(mi.rss / (1024.0 * 1024.0), 2)
        pw = getattr(mi, "peak_wset", None)
        peak_mb = round(pw / (1024.0 * 1024.0), 2) if pw is not None else None
    except ImportError:
        pass
    journal.data["performance"] = {
        "stages_s": stages_s,
        "total_s": round(sum(float(v) for v in stages_s.values()), 4),
        "post_run_rss_mb": rss_mb,
        "peak_wset_mb": peak_mb,
    }
    journal.save()
    return manifest, destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--runs-dir", type=Path)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--reconstruct", action="store_true")
    parser.add_argument("--radius",type=float,help="Capsule radius in metres")
    parser.add_argument("--height",type=float,help="Standing height in metres")
    parser.add_argument("--margin",type=float,help="Additional horizontal clearance in metres")
    parser.add_argument("--opening-edits", type=Path, help="Reviewed wall IDs and measured openings in JSON")
    parser.add_argument("--studio-manifest", type=Path, help="Export Studio edits against the source room's assets")
    parser.add_argument("--playable", action="store_true", help="Include ceiling, independent windows and gameplay metadata")
    parser.add_argument("--triposr", action="store_true")
    parser.add_argument("--video", type=Path, help="Record and compare source checksum against cached keyframe metadata")
    parser.add_argument("--style", choices=["low_poly", "ps1_retro", "horror"], default="low_poly")
    args = parser.parse_args()
    _, destination = run_project(args.source, runs_dir=args.runs_dir, resume=args.resume,
                                reconstruct=args.reconstruct, style=args.style, video=args.video,
                                run_triposr=args.triposr, playable=args.playable, studio_manifest=args.studio_manifest,
                                opening_edits=args.opening_edits, radius=args.radius, height=args.height,
                                margin=args.margin)
    print(destination)


if __name__ == "__main__":
    main()

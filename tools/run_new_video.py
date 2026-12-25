"""Single reproducible end-to-end workflow for an unseen walkthrough video (Phase 12).

Performs without ANY bedroom/kitchen configuration or private ground-truth reads:
1. Isolated project creation under a dedicated workspace directory
2. Input validation & CPU capture quality assessment (``src.capture_assistant``)
3. Processing profile selection (``fast_preview``, ``balanced``, ``high_quality``)
4. Keyframe selection (``fixed`` default or opt-in ``best_sequence_v2``)
5. Optional GPU/cached inference verification -> reconstruction -> 3-mode GLB export
6. Quality report & Mode A evaluation summary (frozen before any external GT eval)
7. Checksummed summary receipt (``workflow_receipt.json``)

Does NOT download model weights, allocate paid GPUs, or read ``private_eval/``.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.artifact_io import atomic_json, file_digest
from src.capture_assistant import assess_capture_quality
from src.preflight_check import check_video_quality, extract_sharp_keyframes
from src.processing_profiles import PROCESSING_PROFILES, get_processing_profile
from src.project_workspace import create_project, update_project
from src.reconstruction_modes import MODE_A_AUTOMATIC, classify_reconstruction_mode


def run_new_video_workflow(
    *,
    video_path: str | Path | None = None,
    inference_dir: str | Path | None = None,
    workspace_root: str | Path = "outputs/workspaces",
    project_name: str = "unseen_room",
    profile_name: str = "balanced",
    boundary_policy: str | None = None,
    entrance_policy: str | None = None,
    scale_policy: str | None = None,
    ceiling_policy: str | None = None,
    prop_bounds_policy: str = "visibility_aware",
    style: str = "low_poly",
    sample_count: int = 24,
) -> dict[str, Any]:
    """Execute the complete reproducible Mode A workflow for an unseen environment."""
    if not video_path and not inference_dir:
        raise ValueError("Provide either --video or --inference-dir.")

    profile = get_processing_profile(profile_name)
    meta = create_project(workspace_root, project_name, mode=MODE_A_AUTOMATIC, video_path=video_path)
    pid = meta["project_id"]
    project_dir = Path(workspace_root).resolve() / pid
    # Use the isolated project directory cleanly via its resolved path
    receipt: dict[str, Any] = {
        "schema_version": "1.0",
        "project_name": project_name,
        "project_dir": str(project_dir),
        "profile_name": profile_name,
        "profile": profile,
        "private_ground_truth_read": False,
        "reconstruction_mode": MODE_A_AUTOMATIC,
        "stages": {},
    }

    # Stage 1 & 2: Input validation, capture quality assistant, and keyframe extraction
    if video_path is not None:
        vpath = Path(video_path).resolve()
        if not vpath.is_file():
            raise FileNotFoundError(f"Video not found: {vpath}")
        receipt["input_video"] = {"name": vpath.name, "sha256": file_digest(vpath)}
        pf = check_video_quality(vpath)
        cq = assess_capture_quality(vpath, sample_count=sample_count)
        kf_dir = project_dir / "keyframes"
        frames = extract_sharp_keyframes(vpath, kf_dir, num_keyframes=int(profile["num_keyframes"])) if pf.get("passed") else []
        atomic_json(project_dir / "preflight_report.json", pf)
        atomic_json(project_dir / "capture_quality_report.json", cq)
        receipt["stages"]["capture_analysis"] = {
            "preflight_passed": bool(pf.get("passed")),
            "capture_state": cq.get("state"),
            "keyframes_extracted": len(frames),
            "problematic_timestamps_s": cq.get("problematic_timestamps_s", []),
            "recommendations": cq.get("recommendations", []),
        }

    # Stage 3: Reconstruction + GLB export when inference cache is provided
    if inference_dir is not None:
        from src.pipeline_runner import run_project
        inf = Path(inference_dir).resolve()
        if not (inf / "vggt_out.npz").is_file():
            raise FileNotFoundError(f"Missing vggt_out.npz in {inf}")
        recon_cfg = {
            "room_id": project_name,
            "boundary_policy": boundary_policy or profile["boundary_policy"],
            "entrance_policy": entrance_policy or profile["entrance_policy"],
            "scale_policy": scale_policy or profile["scale_policy"],
            "ceiling_policy": ceiling_policy or "plane_filtered",
            "prop_bounds_policy": prop_bounds_policy,
        }
        manifest, export_dir = run_project(
            inf,
            runs_dir=project_dir / "exports",
            reconstruct=True,
            playable=True,
            style=style,
            reconstruction_config=recon_cfg,
            run_triposr=bool(profile.get("run_triposr", False)),
        )
        mode = classify_reconstruction_mode(manifest)
        if mode != MODE_A_AUTOMATIC:
            raise RuntimeError(f"Expected Mode A output, got {mode!r}")
        # Freeze original Mode A prediction separately before any external evaluation
        frozen_path = project_dir / "frozen_mode_a_manifest.json"
        atomic_json(frozen_path, manifest)
        quality_path = export_dir / "scene_quality_report.json"
        q_rep = json.loads(quality_path.read_text(encoding="utf-8")) if quality_path.is_file() else {}
        glbs = {
            k: str(export_dir / v)
            for k, v in (manifest.get("modes") or {}).items()
            if (export_dir / v).is_file()
        }
        receipt["stages"]["reconstruction"] = {
            "export_dir": str(export_dir),
            "frozen_mode_a_manifest": str(frozen_path),
            "frozen_mode_a_sha256": file_digest(frozen_path),
            "config_used": recon_cfg,
            "scale_meters_per_unit": manifest.get("scale_meters_per_unit"),
            "ceiling_height_m": manifest.get("ceiling_height_m"),
            "walls": len(manifest.get("walls", [])),
            "doors": sum(len([o for o in w["openings"] if o["type"] == "door"]) for w in manifest.get("walls", [])),
            "windows": sum(len([o for o in w["openings"] if o["type"] == "window"]) for w in manifest.get("walls", [])),
            "props": len(manifest.get("props", [])),
            "critical_errors": len(q_rep.get("critical_errors", [])),
            "warnings": len(q_rep.get("warnings", [])),
            "glbs": glbs,
        }
        receipt["status"] = "complete"
    else:
        receipt["status"] = "capture_analyzed_gpu_inference_required"

    receipt_path = project_dir / "workflow_receipt.json"
    atomic_json(receipt_path, receipt)
    update_project(workspace_root, pid, stage=receipt["status"])
    receipt["receipt_path"] = str(receipt_path)
    return receipt


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=None, help="Input walkthrough video (.mp4/.mov)")
    parser.add_argument("--inference-dir", type=Path, default=None, help="Directory with vggt_out.npz/masks.npz/detections.json")
    parser.add_argument("--workspace", type=Path, default=Path("outputs/workspaces"))
    parser.add_argument("--name", default="unseen_room", help="New isolated project name")
    parser.add_argument("--profile", default="balanced", choices=sorted(PROCESSING_PROFILES))
    parser.add_argument("--boundary-policy", default=None)
    parser.add_argument("--entrance-policy", default=None)
    parser.add_argument("--scale-policy", default=None)
    parser.add_argument("--ceiling-policy", default=None)
    parser.add_argument("--prop-bounds-policy", default="visibility_aware")
    parser.add_argument("--style", default="low_poly", choices=["low_poly", "ps1_retro", "horror"])
    args = parser.parse_args(argv)
    out = run_new_video_workflow(
        video_path=args.video,
        inference_dir=args.inference_dir,
        workspace_root=args.workspace,
        project_name=args.name,
        profile_name=args.profile,
        boundary_policy=args.boundary_policy,
        entrance_policy=args.entrance_policy,
        scale_policy=args.scale_policy,
        ceiling_policy=args.ceiling_policy,
        prop_bounds_policy=args.prop_bounds_policy,
        style=args.style,
    )
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()

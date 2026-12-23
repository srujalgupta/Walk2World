"""End-to-end Milestone 2 (Phase 2) Dual-Mode Scene Pipeline for Walk2World.

Runs on top of Phase 0 + Milestone 1 outputs to produce:
1. Extracted & de-lit Realistic PBR textures + SAM 2 RGBA hero crops (`textures/`, `triposr_crops/`)
2. Optional TripoSR 3D hero prop `.glb` meshes (`props/*_triposr.glb`)
3. Separated `.glb` scenes in all modes:
   - `room_scene.glb`     (Greybox)
   - `room_realistic.glb` (Realistic PBR)
   - `room_stylized.glb`  (Stylized CC0: Low-Poly / PS1 Retro / Horror)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.asset_library import DEFAULT_ASSETS_DIR
from src.room_builder import export_all_visual_modes, validate_manifest
from src.scene_reconstructor import reconstruct_from_phase0_dir
from src.texture_extractor import extract_realistic_textures
from src.artifact_io import atomic_json


def run_phase2(
    phase0_dir: str | Path,
    *,
    room_id: str | None = None,
    keyframes_dir: str | Path | None = None,
    video_path: str | Path | None = None,
    assets_dir: str | Path = DEFAULT_ASSETS_DIR,
    style_preset: str = "low_poly",
    uv_scale: float = 1.0,
    max_triposr_crops: int = 5,
    run_triposr: bool = False,
    triposr_repo_dir: str | Path | None = None,
    triposr_resolution: int = 192,
    reconstruct: bool = False,
) -> tuple[dict[str, Any], dict[str, Path]]:
    """Execute Milestone 2 texture extraction, optional TripoSR generation, and dual-mode GLB export."""
    root = Path(phase0_dir)
    manifest_path = root / "scene_manifest.json"

    if reconstruct or not manifest_path.is_file():
        manifest, _ = reconstruct_from_phase0_dir(
            root,
            out_manifest=manifest_path,
            out_glb=None,
            room_id=room_id or root.name,
        )
    else:
        with manifest_path.open("r", encoding="utf-8") as f:
            manifest = json.load(f)

    validate_manifest(manifest, base_dir=root, assets_dir=assets_dir)
    for prop in manifest.get("props", []):
        if not prop.get("stylized_asset_id_locked"):
            prop.pop("stylized_asset_id", None)
    manifest = extract_realistic_textures(
        root,
        manifest,
        keyframes_dir=keyframes_dir,
        video_path=video_path,
        max_triposr_crops=max_triposr_crops,
    )

    if run_triposr:
        from src.triposr_runner import generate_triposr_hero_meshes

        manifest = generate_triposr_hero_meshes(
            root,
            manifest,
            triposr_repo_dir=triposr_repo_dir,
            mc_resolution=triposr_resolution,
        )

    validate_manifest(manifest, base_dir=root, assets_dir=assets_dir)
    atomic_json(manifest_path, manifest)

    glbs = export_all_visual_modes(
        manifest_path,
        out_dir=root,
        style_preset=style_preset,
        assets_dir=assets_dir,
        uv_scale=uv_scale,
    )

    with manifest_path.open("r", encoding="utf-8") as f:
        final_manifest = json.load(f)
    return final_manifest, glbs


def main() -> None:
    parser = argparse.ArgumentParser(description="Walk2World Milestone 2: Dual-Mode Realistic + Stylized Pipeline")
    parser.add_argument("phase0_dir", help="Directory with Phase 0 outputs and/or scene_manifest.json")
    parser.add_argument("--room-id", default=None, help="Room ID if reconstructing manifest")
    parser.add_argument("--keyframes-dir", default=None, help="Optional keyframes directory")
    parser.add_argument("--video", default=None, help="Optional source video if keyframes/ are missing")
    parser.add_argument("--assets-dir", default=str(DEFAULT_ASSETS_DIR), help="CC0 assets_cc0 directory")
    parser.add_argument("--style", default="low_poly", choices=["low_poly", "ps1_retro", "horror"], help="Stylized theme preset")
    parser.add_argument("--uv-scale", type=float, default=1.0, help="Metric UV scale (UV units per meter)")
    parser.add_argument("--max-hero-crops", type=int, default=5, help="Max TripoSR hero prop crops")
    parser.add_argument("--triposr", action="store_true", help="Run TripoSR to generate hero prop .glb meshes")
    parser.add_argument("--triposr-repo", default="/content/TripoSR", help="Path to cloned TripoSR repo")
    parser.add_argument("--triposr-res", type=int, default=192, help="TripoSR marching cubes resolution")
    parser.add_argument("--reconstruct", action="store_true", help="Re-run Milestone 1 geometric reconstruction first")
    args = parser.parse_args()

    manifest, glbs = run_phase2(
        args.phase0_dir,
        room_id=args.room_id,
        keyframes_dir=args.keyframes_dir,
        video_path=args.video,
        assets_dir=args.assets_dir,
        style_preset=args.style,
        uv_scale=args.uv_scale,
        max_triposr_crops=args.max_hero_crops,
        run_triposr=args.triposr,
        triposr_repo_dir=args.triposr_repo if Path(args.triposr_repo).is_dir() else None,
        triposr_resolution=args.triposr_res,
        reconstruct=args.reconstruct,
    )
    print(json.dumps({
        "room_id": manifest["room_id"],
        "texture_source": manifest.get("realistic_textures", {}).get("source"),
        "modes": manifest.get("modes"),
        "triposr_crops": list(manifest.get("realistic_textures", {}).get("triposr_crops", {}).keys()),
        "stylized_assets": {p["id"]: p.get("stylized_asset_id") for p in manifest.get("props", [])},
        "exported_glbs": {k: str(v) for k, v in glbs.items()},
    }, indent=2))


if __name__ == "__main__":
    main()

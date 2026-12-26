"""Commercial-safe TripoSR hero prop mesh generator (MIT License) for Walk2World.

Uses SAM 2 alpha-masked RGBA crops directly (zero rembg bloat) and automatically
installs a CPU `skimage.measure.marching_cubes` shim whenever `torchmcubes` fails
to import or compile on Google Colab / local Windows environments.
"""

from __future__ import annotations

import argparse
import gc
import json
import sys
import types
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import trimesh
from PIL import Image
from src.artifact_io import atomic_bytes, atomic_json, file_digest, project_path
from src.asset_lifecycle import validate_hero_mesh


def _remap_tsr_vit_keys(state_dict: dict[str, Any], model_keys: Any) -> dict[str, Any]:
    """Remap transformers v4 ViT keys in TripoSR checkpoint to transformers v5 `layers.*` names."""
    if not any(k.startswith("image_tokenizer.model.layers.") for k in model_keys):
        return state_dict
    remapped: dict[str, Any] = {}
    for k, v in state_dict.items():
        nk = k
        if nk.startswith("image_tokenizer.model.encoder.layer."):
            sub = "layers." + nk[len("image_tokenizer.model.encoder.layer."):]
            sub = (
                sub.replace(".attention.attention.query.", ".attention.q_proj.")
                .replace(".attention.attention.key.", ".attention.k_proj.")
                .replace(".attention.attention.value.", ".attention.v_proj.")
                .replace(".attention.output.dense.", ".attention.o_proj.")
                .replace(".intermediate.dense.", ".mlp.fc1.")
                .replace(".output.dense.", ".mlp.fc2.")
            )
            nk = "image_tokenizer.model." + sub
        remapped[nk] = v
    return remapped


def install_tsr_transformers_v5_patch(tsr_cls: Any) -> None:
    """Wrap `TSR.load_state_dict` to remap ViT keys when running under transformers v5.x."""
    orig_lsd = getattr(tsr_cls, "load_state_dict", None)
    if orig_lsd is None or getattr(orig_lsd, "_w2w_patched", False):
        return

    def _compat_lsd(self: Any, state_dict: dict[str, Any], strict: bool = True, assign: bool = False) -> Any:
        remapped = _remap_tsr_vit_keys(state_dict, self.state_dict().keys())
        return orig_lsd(self, remapped, strict=strict, assign=assign)

    _compat_lsd._w2w_patched = True  # type: ignore[attr-defined]
    tsr_cls.load_state_dict = _compat_lsd


def install_rembg_fallback(force: bool = False) -> bool:
    """Stub `rembg` when unavailable so `tsr.utils` imports cleanly (Walk2World uses SAM 2 alpha masks)."""
    if not force:
        try:
            import rembg  # type: ignore  # noqa: F401
            return False
        except ImportError:
            pass
        except Exception as exc:
            import warnings
            warnings.warn(f"rembg import failed unexpectedly ({type(exc).__name__}: {exc}); using passthrough shim.", RuntimeWarning)

    shim = types.ModuleType("rembg")
    shim.remove = lambda image, *args, **kwargs: image  # type: ignore[attr-defined]
    shim.new_session = lambda *args, **kwargs: None  # type: ignore[attr-defined]
    sys.modules["rembg"] = shim
    return True


def install_torchmcubes_fallback(force: bool = False) -> bool:
    """Ensure `import torchmcubes` succeeds, falling back to skimage.measure.marching_cubes if needed.

    Returns True if the fallback shim was installed, False if native torchmcubes is usable.
    """
    if not force:
        try:
            import torchmcubes  # type: ignore  # noqa: F401
            if hasattr(torchmcubes, "marching_cubes"):
                return False
        except ImportError:
            pass
        except Exception as exc:
            import warnings
            warnings.warn(f"torchmcubes import failed unexpectedly ({type(exc).__name__}: {exc}); using skimage fallback.", RuntimeWarning)

    import torch
    from skimage.measure import marching_cubes as sk_marching_cubes

    def _fallback_marching_cubes(volume: torch.Tensor, level: float = 0.0):
        vol_np = volume.detach().float().cpu().numpy()
        # Handle constant volumes gracefully instead of crashing marching_cubes
        vmin, vmax = float(vol_np.min()), float(vol_np.max())
        if vmax <= level or vmin >= level or abs(vmax - vmin) < 1e-7:
            return (
                torch.zeros((0, 3), dtype=torch.float32),
                torch.zeros((0, 3), dtype=torch.int64),
            )
        verts_xyz, faces, _, _ = sk_marching_cubes(vol_np, level=float(level))
        # Match torchmcubes (z, y, x) output convention expected by tsr/models/isosurface.py
        verts_zyx = np.ascontiguousarray(verts_xyz[:, [2, 1, 0]], dtype=np.float32)
        faces_i64 = np.ascontiguousarray(faces[:, [0, 2, 1]], dtype=np.int64)
        return torch.from_numpy(verts_zyx), torch.from_numpy(faces_i64)

    shim = types.ModuleType("torchmcubes")
    shim.marching_cubes = _fallback_marching_cubes  # type: ignore[attr-defined]
    sys.modules["torchmcubes"] = shim
    return True


def rgba_to_triposr_rgb(rgba_image: Image.Image, bg_gray: float = 0.5) -> Image.Image:
    """Composite a SAM 2 RGBA hero crop onto a neutral gray background for TripoSR."""
    arr = np.asarray(rgba_image.convert("RGBA"), dtype=np.float32) / 255.0
    alpha = arr[:, :, 3:4]
    rgb = arr[:, :, :3] * alpha + (1.0 - alpha) * float(bg_gray)
    return Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), mode="RGB")


def postprocess_triposr_mesh(
    mesh: trimesh.Trimesh,
    target_size_whd: tuple[float, float, float],
    *,
    rotate_z_up_to_y_up: bool = True,
    max_faces: int = 16_000,
) -> trimesh.Trimesh:
    """Convert raw TripoSR mesh to Y-up, bottom-center (0, 0, 0) pivot, decimate if dense, and fit target bounds."""
    out = mesh.copy()
    if len(out.faces) == 0:
        raise ValueError("TripoSR produced an empty mesh.")

    if rotate_z_up_to_y_up:
        rot = trimesh.transformations.rotation_matrix(-np.pi / 2.0, [1.0, 0.0, 0.0])
        out.apply_transform(rot)

    if len(out.faces) > max_faces:
        try:
            orig_verts = np.asarray(out.vertices, dtype=np.float64)
            orig_vcols = (
                np.asarray(out.visual.vertex_colors, dtype=np.uint8)
                if getattr(out.visual, "kind", None) == "vertex" and getattr(out.visual, "vertex_colors", None) is not None
                else None
            )
            dec = out.simplify_quadric_decimation(face_count=max_faces)
            if orig_vcols is not None and len(orig_vcols) == len(orig_verts) and (
                getattr(dec.visual, "vertex_colors", None) is None or len(dec.visual.vertex_colors) != len(dec.vertices)
            ):
                from scipy.spatial import cKDTree

                _, nn_idx = cKDTree(orig_verts).query(np.asarray(dec.vertices, dtype=np.float64))
                dec.visual = trimesh.visual.ColorVisuals(mesh=dec, vertex_colors=orig_vcols[nn_idx])
            out = dec
        except Exception as exc:
            import warnings
            warnings.warn(f"TripoSR mesh decimation failed ({type(exc).__name__}: {exc}); keeping undecimated mesh.", RuntimeWarning)

    trimesh.repair.fix_normals(out)

    bnds = out.bounds
    nat_w, nat_h, nat_d = [max(1e-4, float(v)) for v in (bnds[1] - bnds[0])]
    tw, th, td = [max(0.05, float(v)) for v in target_size_whd]

    # Shift to bottom-center pivot (0, 0, 0)
    out.apply_translation([
        -0.5 * float(bnds[0][0] + bnds[1][0]),
        -float(bnds[0][1]),
        -0.5 * float(bnds[0][2] + bnds[1][2]),
    ])
    # Fit into target room-scale dimensions while preserving proportions loosely around target box
    sx, sy, sz = tw / nat_w, th / nat_h, td / nat_d
    out.apply_scale([sx, sy, sz])
    return out


def generate_triposr_hero_meshes(
    phase0_dir: str | Path,
    manifest: dict[str, Any],
    *,
    triposr_repo_dir: str | Path | None = None,
    model_id: str = "stabilityai/TripoSR",
    mc_resolution: int = 192,
    chunk_size: int = 8192,
    max_faces_per_prop: int = 16_000,
    device: str | None = None,
) -> dict[str, Any]:
    """Run TripoSR sequentially on saved SAM 2 crops in `triposr_crops/` and write `props/*_triposr.glb`."""
    root = Path(phase0_dir)
    crops_meta = manifest.get("realistic_textures", {}).get("triposr_crops", {})
    from src.texture_extractor import TRIPOSR_ELIGIBLE_CATEGORIES
    eligible = {p["id"] for p in manifest.get("props", [])
                if p["category"] in TRIPOSR_ELIGIBLE_CATEGORIES and not p.get("stylized_asset_id_locked")}
    crops_meta = {k: v for k, v in crops_meta.items() if k in eligible}
    if not crops_meta:
        return manifest

    import torch

    if triposr_repo_dir is not None and str(triposr_repo_dir) not in sys.path:
        sys.path.insert(0, str(triposr_repo_dir))

    install_torchmcubes_fallback()
    install_rembg_fallback()
    from tsr.system import TSR  # type: ignore

    install_tsr_transformers_v5_patch(TSR)

    dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
    model = TSR.from_pretrained(model_id, config_name="config.yaml", weight_name="model.ckpt")
    model.renderer.set_chunk_size(chunk_size)
    model.to(dev)

    props_out_dir = root / "props"
    props_out_dir.mkdir(parents=True, exist_ok=True)
    props_by_id = {p["id"]: p for p in manifest.get("props", [])}

    try:
        for prop_id, rel_crop in crops_meta.items():
            prop = props_by_id.get(prop_id)
            crop_path = project_path(root, rel_crop)
            if prop is None or not crop_path.is_file():
                continue
            rgba = Image.open(crop_path)
            rgb = rgba_to_triposr_rgb(rgba)
            with torch.no_grad():
                scene_codes = model([rgb], device=dev)
                meshes = model.extract_mesh(scene_codes, has_vertex_color=True, resolution=mc_resolution)
            if not meshes or len(meshes[0].faces) == 0:
                continue

            w, h, d = [float(v) for v in prop["size_whd"]]
            cleaned = postprocess_triposr_mesh(meshes[0], (w, h, d), max_faces=max_faces_per_prop)
            out_glb = project_path(props_out_dir, f"{prop_id}_triposr.glb")
            data = cleaned.export(file_type="glb", include_normals=True)
            # Validate before publishing. Preserve earlier successful mesh versions.
            with tempfile.TemporaryDirectory(prefix="hero_check_", dir=root) as scratch:
                candidate = atomic_bytes(Path(scratch) / "candidate.glb", data)
                try:
                    metrics = validate_hero_mesh(candidate, max_faces=max_faces_per_prop)
                except ValueError as error:
                    prop.update(requires_review=True, geometry_fallback_reason=str(error))
                    continue
            if out_glb.exists() and file_digest(out_glb) != metrics["sha256"]:
                out_glb = props_out_dir / f"{prop_id}_triposr_{metrics['sha256'][:12]}.glb"
            atomic_bytes(out_glb, data)
            prop["realistic_mesh"] = f"props/{out_glb.name}"
            prop["geometry_source"] = "reconstructed_mesh"
            prop["requires_review"] = False
            prop["hero_provenance"] = {**metrics, "generator": model_id,
                                       "crop_sha256": file_digest(crop_path),
                                       "mc_resolution": mc_resolution,
                                       "model_revision": "unrecorded"}
    finally:
        del model
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate TripoSR realistic hero prop .glb meshes")
    parser.add_argument("phase0_dir", help="Directory containing scene_manifest.json and triposr_crops/")
    parser.add_argument("--triposr-repo", default="/content/TripoSR", help="Path to cloned TripoSR repo")
    parser.add_argument("--resolution", type=int, default=192, help="Marching cubes resolution")
    parser.add_argument("--max-faces", type=int, default=16000, help="Max triangle faces per hero prop")
    args = parser.parse_args()

    root = Path(args.phase0_dir)
    manifest_path = root / "scene_manifest.json"
    with manifest_path.open("r", encoding="utf-8") as f:
        manifest = json.load(f)

    updated = generate_triposr_hero_meshes(
        root,
        manifest,
        triposr_repo_dir=args.triposr_repo if Path(args.triposr_repo).is_dir() else None,
        mc_resolution=args.resolution,
        max_faces_per_prop=args.max_faces,
    )
    atomic_json(manifest_path, updated)
    built = [p["id"] for p in updated.get("props", []) if p.get("realistic_mesh")]
    print(f"Generated TripoSR hero meshes for: {built}")


if __name__ == "__main__":
    main()

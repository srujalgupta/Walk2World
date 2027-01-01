"""CC0 Stylized 3D Asset & Poly Haven PBR Material Library for Walk2World.

Downloads, normalizes (bottom-center pivot y=0, +Z forward, lit PBR materials),
and caches lightweight CC0 assets from Kenney Furniture Kit and Poly Haven textures
into `assets_cc0/` so Stylized Mode runs completely offline after one sync.
"""

from __future__ import annotations

import argparse
import io
import json
import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import requests
import trimesh
from PIL import Image
from trimesh.visual.material import PBRMaterial

DEFAULT_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets_cc0"

KENNEY_RAW_BASE = "https://raw.githubusercontent.com/shorepine/kenney/main/3d/furniture"
POLYHAVEN_FILES_API = "https://api.polyhaven.com/files"
USER_AGENT = "Walk2World/1.0 (https://github.com/srujalgupta/Walk2World)"

# Canonical Walk2World CC0 prop definitions backed by Kenney Furniture Kit (CC0 1.0)
KENNEY_ASSET_SPECS: dict[str, dict[str, Any]] = {
    "kenney/bed_double": {"source": "bedDouble.glb", "category": "bed"},
    "kenney/bed_single": {"source": "bedSingle.glb", "category": "bed"},
    "kenney/chair_wooden": {"source": "chair.glb", "category": "chair"},
    "kenney/chair_office": {"source": "chairDesk.glb", "category": "chair"},
    "kenney/sofa_3seat": {"source": "loungeSofa.glb", "category": "sofa"},
    "kenney/sofa_armchair": {"source": "loungeChair.glb", "category": "sofa"},
    "kenney/desk_modern": {"source": "desk.glb", "category": "desk"},
    "kenney/table_dining": {"source": "table.glb", "category": "table"},
    "kenney/table_coffee": {"source": "tableCoffee.glb", "category": "table"},
    "kenney/cabinet_floor": {"source": "kitchenCabinet.glb", "category": "cabinet"},
    "kenney/cabinet_drawer": {"source": "kitchenCabinetDrawer.glb", "category": "cabinet"},
    "kenney/cabinet_upper": {"source": "kitchenCabinetUpper.glb", "category": "cabinet"},
    "kenney/cabinet_tv": {"source": "cabinetTelevision.glb", "category": "cabinet"},
    "kenney/wardrobe": {"source": "bookcaseClosedDoors.glb", "category": "wardrobe"},
    "kenney/bookshelf": {"source": "bookcaseOpen.glb", "category": "bookshelf"},
    "kenney/counter_module": {"source": "kitchenCabinet.glb", "category": "counter", "exclude_min_y_above": 0.385},
    "kenney/refrigerator": {"source": "kitchenFridgeLarge.glb", "category": "refrigerator"},
    "kenney/stove_full": {"source": "kitchenStove.glb", "category": "stove"},
    "kenney/stove_countertop": {"source": "kitchenStove.glb", "category": "stove", "clip_min_y": 0.388},
    "kenney/sink_full": {"source": "kitchenSink.glb", "category": "sink"},
    "kenney/sink_countertop": {"source": "kitchenSink.glb", "category": "sink", "exclude_min_y_below": 0.315},
    "kenney/microwave": {"source": "kitchenMicrowave.glb", "category": "microwave"},
    "kenney/appliance": {"source": "washer.glb", "category": "appliance"},
    "kenney/tv_flatscreen": {"source": "televisionModern.glb", "category": "tv"},
    "kenney/laptop": {"source": "laptop.glb", "category": "tv"},
    "kenney/lamp_floor": {"source": "lampRoundFloor.glb", "category": "lamp"},
    "kenney/lamp_table": {"source": "lampRoundTable.glb", "category": "lamp"},
    "kenney/rug_rect": {"source": "rugRectangle.glb", "category": "rug"},
}

POLYHAVEN_MATERIAL_SPECS: dict[str, dict[str, str]] = {
    "floor_wood": {"slug": "oak_wood_planks", "kind": "wood"},
    "floor_tile": {"slug": "floor_tiles_04", "kind": "tile"},
    "wall_plaster": {"slug": "painted_plaster_wall", "kind": "plaster"},
    "door_wood": {"slug": "fine_grained_wood", "kind": "wood"},
    "counter_stone": {"slug": "seamless_granite_slab", "kind": "stone"},
}


def _material_pbr_props(mat_name: str) -> tuple[float, float]:
    """Return (metallicFactor, roughnessFactor) suited to Kenney material names."""
    n = (mat_name or "").lower()
    if "glass" in n:
        return 0.1, 0.12
    if "metaldark" in n:
        return 0.65, 0.35
    if "metallight" in n or "metalmedium" in n or n.startswith("metal"):
        return 0.55, 0.30
    if "carpet" in n:
        return 0.0, 0.92
    if "lamp" in n:
        return 0.0, 0.45
    if "wood" in n:
        return 0.04, 0.72
    return 0.05, 0.68


def _convert_to_lit_pbr(orig_mat: Any, fallback_name: str) -> PBRMaterial:
    """Convert any Kenney unlit or legacy material into a standard lit PBRMaterial."""
    mname = str(getattr(orig_mat, "name", "") or fallback_name)
    base_rgba = [0.78, 0.76, 0.72, 1.0]
    if orig_mat is not None:
        bcf = getattr(orig_mat, "baseColorFactor", None)
        if bcf is not None and len(bcf) >= 3:
            vals = [float(v) for v in bcf]
            if max(vals[:3]) > 1.01:
                vals = [v / 255.0 for v in vals]
            if len(vals) == 3:
                vals.append(1.0)
            base_rgba = vals[:4]
        elif hasattr(orig_mat, "diffuse") and orig_mat.diffuse is not None:
            vals = [float(v) / 255.0 for v in orig_mat.diffuse[:4]]
            if len(vals) == 3:
                vals.append(1.0)
            base_rgba = vals

    metallic, roughness = _material_pbr_props(mname)
    emissive = [0.22, 0.20, 0.14] if "lamp" in mname.lower() else [0.0, 0.0, 0.0]
    alpha_mode = "BLEND" if ("glass" in mname.lower() or base_rgba[3] < 0.98) else None
    if "glass" in mname.lower():
        base_rgba = [0.54, 0.72, 0.80, 0.42]
    # Replace Kenney's default bright coral-pink upholstery with muted slate-blue in normalized packs
    if "carpet" in mname.lower() and "white" not in mname.lower() and "darker" not in mname.lower():
        if base_rgba[0] > 0.85 and base_rgba[1] < 0.48 and base_rgba[2] < 0.48:
            base_rgba = [0.11, 0.20, 0.34, 1.0]
    return PBRMaterial(
        name=mname,
        baseColorFactor=base_rgba,
        metallicFactor=metallic,
        roughnessFactor=roughness,
        emissiveFactor=emissive,
        alphaMode=alpha_mode,
        doubleSided=False,
    )


def _clip_mesh_above_y(mesh: trimesh.Trimesh, min_y: float) -> trimesh.Trimesh | None:
    """Keep only faces whose vertices sit cleanly at or above min_y."""
    if len(mesh.faces) == 0:
        return None
    tri_y = mesh.vertices[mesh.faces][:, :, 1]
    keep = np.min(tri_y, axis=1) >= (min_y - 1e-4)
    if not np.any(keep):
        return None
    sub = mesh.submesh([np.where(keep)[0]], append=True, repair=False)
    if not isinstance(sub, trimesh.Trimesh) or len(sub.faces) == 0:
        return None
    sub.remove_unreferenced_vertices()
    return sub if len(sub.faces) > 0 else None


def normalize_kenney_glb_bytes(
    raw_bytes: bytes,
    asset_id: str,
    *,
    clip_min_y: float | None = None,
    exclude_min_y_below: float | None = None,
    exclude_min_y_above: float | None = None,
) -> tuple[trimesh.Scene, list[float]]:
    """Load a raw Kenney GLB, bake transforms, enforce lit PBR, and set bottom-center pivot (0, 0, 0)."""
    src = trimesh.load(io.BytesIO(raw_bytes), file_type="glb", force="scene")
    parts: list[tuple[str, trimesh.Trimesh]] = []

    for idx, node_name in enumerate(src.graph.nodes_geometry):
        tf, geom_name = src.graph[node_name]
        geom = src.geometry[geom_name]
        if not isinstance(geom, trimesh.Trimesh) or len(geom.faces) == 0:
            continue
        mesh = geom.copy()
        mesh.remove_unreferenced_vertices()
        mesh.apply_transform(tf)

        if exclude_min_y_below is not None and float(mesh.bounds[0][1]) < exclude_min_y_below:
            continue
        if exclude_min_y_above is not None and float(mesh.bounds[0][1]) >= exclude_min_y_above:
            continue
        if clip_min_y is not None:
            clipped = _clip_mesh_above_y(mesh, clip_min_y)
            if clipped is None:
                continue
            mesh = clipped

        orig_mat = getattr(mesh.visual, "material", None)
        lit_mat = _convert_to_lit_pbr(orig_mat, f"{asset_id}_mat_{idx}")
        uv = getattr(mesh.visual, "uv", None)
        if uv is None or len(uv) != len(mesh.vertices):
            uv = np.zeros((len(mesh.vertices), 2), dtype=np.float32)
        mesh.visual = trimesh.visual.TextureVisuals(uv=np.asarray(uv, dtype=np.float32), material=lit_mat)
        parts.append((f"part_{idx:02d}", mesh))

    if not parts:
        raise ValueError(f"Asset {asset_id} produced no valid geometry after normalization.")

    all_mins = np.min([m.bounds[0] for _, m in parts], axis=0)
    all_maxs = np.max([m.bounds[1] for _, m in parts], axis=0)
    shift = np.array(
        [
            -0.5 * float(all_mins[0] + all_maxs[0]),
            -float(all_mins[1]),
            -0.5 * float(all_mins[2] + all_maxs[2]),
        ],
        dtype=np.float64,
    )
    extents = [round(float(v), 5) for v in (all_maxs - all_mins)]

    out_scene = trimesh.Scene()
    for part_name, mesh in parts:
        mesh.apply_translation(shift)
        out_scene.add_geometry(mesh, node_name=part_name, geom_name=f"{part_name}_geom")

    return out_scene, extents


def _download_bytes(url: str, timeout: int = 25) -> bytes:
    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    resp.raise_for_status()
    return resp.content


def _resize_and_save_jpg(raw_bytes: bytes, dest_path: Path, max_dim: int = 512, quality: int = 88) -> None:
    img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    if max(img.size) > max_dim:
        img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest_path, format="JPEG", quality=quality)


def sync_cc0_assets(
    assets_dir: str | Path = DEFAULT_ASSETS_DIR,
    *,
    force: bool = False,
    include_materials: bool = True,
) -> dict[str, Any]:
    """Download and normalize Kenney Furniture Kit (.glb) + Poly Haven PBR textures into assets_cc0/."""
    root = Path(assets_dir)
    props_dir = root / "props"
    mats_dir = root / "materials"
    props_dir.mkdir(parents=True, exist_ok=True)
    mats_dir.mkdir(parents=True, exist_ok=True)

    catalog: dict[str, Any] = {
        "schema_version": "1.0",
        "license": "CC0-1.0",
        "coordinate_frame": {"up": "+Y", "forward": "+Z", "pivot": "bottom_center"},
        "props": {},
        "materials": {},
    }

    raw_cache: dict[str, bytes] = {}
    for asset_id, spec in KENNEY_ASSET_SPECS.items():
        short_name = asset_id.split("/", 1)[-1]
        out_glb = props_dir / f"{short_name}.glb"
        src_name = spec["source"]

        if out_glb.is_file() and not force:
            sc = trimesh.load(out_glb, force="scene")
            bnds = sc.bounds
            extents = [round(float(v), 5) for v in (bnds[1] - bnds[0])]
            tri_count = sum(len(g.faces) for g in sc.geometry.values())
        else:
            if src_name not in raw_cache:
                raw_cache[src_name] = _download_bytes(f"{KENNEY_RAW_BASE}/{src_name}")
            norm_scene, extents = normalize_kenney_glb_bytes(
                raw_cache[src_name],
                asset_id,
                clip_min_y=spec.get("clip_min_y"),
                exclude_min_y_below=spec.get("exclude_min_y_below"),
                exclude_min_y_above=spec.get("exclude_min_y_above"),
            )
            out_glb.write_bytes(norm_scene.export(file_type="glb", include_normals=True))
            tri_count = sum(len(g.faces) for g in norm_scene.geometry.values())

        catalog["props"][asset_id] = {
            "path": f"props/{short_name}.glb",
            "category": spec["category"],
            "source": f"Kenney Furniture Kit ({src_name})",
            "license": "CC0-1.0",
            "native_size_whd": extents,
            "triangles": int(tri_count),
        }

    for mat_key, mat_spec in POLYHAVEN_MATERIAL_SPECS.items():
        slug = mat_spec["slug"]
        mat_folder = mats_dir / mat_key
        diff_p = mat_folder / "diffuse.jpg"
        rough_p = mat_folder / "roughness.jpg"
        norm_p = mat_folder / "normal.jpg"
        if mat_key == "counter_stone" and (force or not diff_p.is_file()):
            stone = _procedural_fallback_texture("stone", (184, 178, 170, 255), size=512)
            mat_folder.mkdir(parents=True, exist_ok=True)
            stone["diffuse"].save(diff_p, format="JPEG", quality=92)
            stone["roughness"].convert("L").save(rough_p, format="JPEG", quality=90)
            stone["normal"].save(norm_p, format="JPEG", quality=90)
        if diff_p.is_file() and rough_p.is_file() and norm_p.is_file() and (not force or not include_materials):
            catalog["materials"][mat_key] = {
                "slug": slug,
                "kind": mat_spec["kind"],
                "license": "CC0-1.0",
                "diffuse": f"materials/{mat_key}/diffuse.jpg",
                "roughness": f"materials/{mat_key}/roughness.jpg",
                "normal": f"materials/{mat_key}/normal.jpg",
            }
            continue
        if not include_materials or slug == "seamless_granite_slab":
            continue

        files_meta = json.loads(_download_bytes(f"{POLYHAVEN_FILES_API}/{slug}").decode("utf-8"))
        map_targets = [("Diffuse", diff_p), ("Rough", rough_p), ("nor_gl", norm_p)]
        saved_maps: dict[str, str] = {"slug": slug, "kind": mat_spec["kind"], "license": "CC0-1.0"}
        for api_key, target_path in map_targets:
            res_dict = files_meta.get(api_key, {})
            picked = res_dict.get("1k", {}).get("jpg") or res_dict.get("1k", {}).get("png")
            if picked and "url" in picked:
                img_bytes = _download_bytes(picked["url"], timeout=35)
                _resize_and_save_jpg(img_bytes, target_path, max_dim=512, quality=88)
                key_out = {"Diffuse": "diffuse", "Rough": "roughness", "nor_gl": "normal"}[api_key]
                saved_maps[key_out] = f"materials/{mat_key}/{target_path.name}"
        catalog["materials"][mat_key] = saved_maps

    catalog_path = root / "catalog.json"
    with catalog_path.open("w", encoding="utf-8") as f:
        json.dump(catalog, f, indent=2)
    return catalog


def load_catalog(assets_dir: str | Path = DEFAULT_ASSETS_DIR) -> dict[str, Any]:
    """Load assets_cc0/catalog.json if available, otherwise return an empty catalog structure."""
    cat_path = Path(assets_dir) / "catalog.json"
    if cat_path.is_file():
        with cat_path.open("r", encoding="utf-8") as f:
            return json.load(f)
    return {"props": {}, "materials": {}}


def select_stylized_asset_id(prop_cfg: dict[str, Any], catalog: dict[str, Any] | None = None) -> str:
    """Choose the best normalized CC0 asset ID for a prop based on category, size, and elevation."""
    explicit = prop_cfg.get("stylized_asset_id")
    cat_props = (catalog or {}).get("props", {})
    if explicit and (not cat_props or explicit in cat_props):
        return str(explicit)

    cat = str(prop_cfg.get("category", "")).lower()
    w, h, d = [float(v) for v in prop_cfg.get("size_whd", [0.6, 0.7, 0.6])]
    elev = float(prop_cfg.get("elevation_m", 0.0))

    if cat == "bed":
        return "kenney/bed_double" if (max(w, d) >= 1.25 and min(w, d) >= 1.10) else "kenney/bed_single"
    if cat == "chair":
        if max(w, d) >= 0.72 and h <= 0.90:
            return "kenney/sofa_armchair"
        return "kenney/chair_office" if (h >= 0.78 and w >= 0.45) else "kenney/chair_wooden"
    if cat == "sofa":
        return "kenney/sofa_3seat" if max(w, d) >= 1.25 else "kenney/sofa_armchair"
    if cat == "cabinet":
        if elev >= 0.90:
            return "kenney/cabinet_upper"
        if h >= 1.15:
            return "kenney/wardrobe"
        if w >= 0.90 and h <= 0.75:
            return "kenney/cabinet_tv"
        return "kenney/cabinet_floor"
    if cat == "sink":
        return "kenney/sink_countertop" if elev >= 0.30 else "kenney/sink_full"
    if cat == "stove":
        return "kenney/stove_countertop" if elev >= 0.30 else "kenney/stove_full"
    if cat == "lamp":
        return "kenney/lamp_floor" if (h >= 0.75 and elev < 0.30) else "kenney/lamp_table"
    if cat == "table":
        return "kenney/table_coffee" if h <= 0.55 else "kenney/table_dining"

    if cat in {"tv", "monitor"}:
        if max(w, d) <= 0.60 and h <= 0.42:
            return "kenney/laptop"
        return "kenney/tv_flatscreen"

    direct_map = {
        "desk": "kenney/desk_modern",
        "wardrobe": "kenney/wardrobe",
        "bookshelf": "kenney/bookshelf",
        "counter": "kenney/counter_module",
        "refrigerator": "kenney/refrigerator",
        "microwave": "kenney/microwave",
        "appliance": "kenney/appliance",
        "laptop": "kenney/laptop",
        "rug": "kenney/rug_rect",
    }
    return direct_map.get(cat, "kenney/cabinet_drawer")


def apply_stylized_theme_to_image(img: Image.Image, style_preset: str = "low_poly") -> Image.Image:
    """Apply a deterministic Stylized Mode palette transform (low_poly | ps1_retro | horror)."""
    preset = (style_preset or "low_poly").lower()
    if preset == "low_poly":
        arr = np.asarray(img.convert("RGB"), dtype=np.float32)
        # Mild clean stylized saturation boost and soft contrast smoothing
        hsv = cv2.cvtColor(arr.astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
        hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.18, 0, 255)
        hsv[:, :, 2] = np.clip(hsv[:, :, 2] * 1.04 + 4.0, 0, 255)
        out = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)
        return Image.fromarray(out)

    if preset == "ps1_retro":
        # Classic 64x64 pixel-art nearest-neighbor upsample + 5-bit RGB color quantization
        small = img.convert("RGB").resize((64, 64), Image.Resampling.BILINEAR)
        arr = np.asarray(small, dtype=np.uint8)
        quant = ((arr >> 3) << 3) + 4
        retro = Image.fromarray(np.clip(quant, 0, 255).astype(np.uint8)).resize(
            (256, 256), Image.Resampling.NEAREST
        )
        return retro

    if preset == "horror":
        arr = np.asarray(img.convert("RGB"), dtype=np.float32)
        hsv = cv2.cvtColor(arr.astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
        hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 0.45, 0, 255)
        hsv[:, :, 2] = np.clip((hsv[:, :, 2] - 128.0) * 1.25 + 95.0, 12, 230)
        desat = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32)
        # Subtle cold greenish-slate shadow cast
        desat[:, :, 0] *= 0.92
        desat[:, :, 1] *= 0.98
        desat[:, :, 2] *= 1.04
        return Image.fromarray(np.clip(desat, 0, 255).astype(np.uint8))

    return img.convert("RGB")


def _periodic_fbm(size: int, seed: int, octaves: tuple[tuple[int, float], ...], n_waves: int = 10) -> np.ndarray:
    """Generate a 100% seamlessly tileable isotropic multi-octave 2D noise field."""
    rng = np.random.default_rng(seed)
    field = np.zeros((size, size), dtype=np.float32)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) * (2.0 * np.pi / float(size))
    for freq, amp in octaves:
        sub = np.zeros((size, size), dtype=np.float32)
        for _ in range(n_waves):
            ang = float(rng.uniform(0.0, 2.0 * np.pi))
            kx = int(round(math.cos(ang) * freq))
            ky = int(round(math.sin(ang) * freq))
            if kx == 0 and ky == 0:
                kx = max(1, freq)
            phase = float(rng.uniform(0.0, 2.0 * np.pi))
            sub += np.sin(kx * xx + ky * yy + phase)
        field += amp * (sub / max(1.0, float(n_waves) ** 0.5))
    std = float(np.std(field))
    return (field - float(np.mean(field))) / max(1e-5, std)


def _wrap_blur(arr: np.ndarray, ksize: int = 3, sigma: float = 0.7) -> np.ndarray:
    pad = max(2, ksize)
    padded = np.pad(arr, ((pad, pad), (pad, pad)), mode="wrap")
    blurred = cv2.GaussianBlur(padded, (ksize, ksize), sigma)
    return blurred[pad:-pad, pad:-pad]


def _wrap_sobel(arr: np.ndarray, dx: int, dy: int, ksize: int = 3) -> np.ndarray:
    pad = max(2, ksize)
    padded = np.pad(arr, ((pad, pad), (pad, pad)), mode="wrap")
    grad = cv2.Sobel(padded, cv2.CV_32F, dx, dy, ksize=ksize)
    return grad[pad:-pad, pad:-pad]


def _procedural_fallback_texture(kind: str, rgba: tuple[int, int, int, int], size: int = 512) -> dict[str, Image.Image]:
    """Generate seamless procedural albedo, roughness, and OpenGL-tangent normal images."""
    rng = np.random.default_rng(abs(hash(kind)) % (2**31) + 42)
    base = np.array(rgba[:3], dtype=np.float32).reshape(1, 1, 3)

    if kind == "wood":
        fbm = _periodic_fbm(size, 101, ((2, 1.0), (4, 0.55), (9, 0.25)))
        yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) * (2.0 * np.pi / float(size))
        grain = 8.0 * np.sin(8.0 * yy + 1.8 * fbm) + 3.5 * np.sin(21.0 * yy + 0.8 * xx + fbm)
        albedo = np.broadcast_to(base, (size, size, 3)).copy() + grain[:, :, None] + 3.0 * fbm[:, :, None]
        for seam_y in range(0, size, size // 4):
            albedo[seam_y : seam_y + 2, :, :] *= 0.80
        rough_val = 152.0
    elif kind == "tile":
        fbm = _periodic_fbm(size, 202, ((2, 1.0), (5, 0.4)))
        albedo = np.broadcast_to(base, (size, size, 3)).copy() + 3.5 * fbm[:, :, None]
        step = size // 4
        albedo[::step, :, :] *= 0.76
        albedo[:, ::step, :] *= 0.76
        rough_val = 92.0
    elif kind == "stone":
        # Fine isotropic speckled granite / honed quartz slab (zero tile seams)
        broad = _periodic_fbm(size, 303, ((2, 1.0), (4, 0.55), (7, 0.30)), n_waves=12)
        quartz = rng.normal(0.0, 1.0, size=(size, size)).astype(np.float32)
        quartz_med = _wrap_blur(quartz, 5, 1.3) * 1.4
        crystals_dark = np.clip(-quartz - 0.55, 0.0, 2.5)
        crystals_light = np.clip(quartz - 0.90, 0.0, 2.5)
        tint = np.array([186.0, 180.0, 173.0], dtype=np.float32).reshape(1, 1, 3)
        albedo = np.broadcast_to(tint, (size, size, 3)).copy()
        albedo += (5.0 * broad + 4.5 * quartz_med + 2.5 * _wrap_blur(quartz, 3, 0.5))[:, :, None]
        albedo -= crystals_dark[:, :, None] * np.array([16.0, 15.0, 14.0], dtype=np.float32)
        albedo += crystals_light[:, :, None] * np.array([22.0, 21.0, 19.0], dtype=np.float32)
        rough_val = 74.0
    else:
        fbm = _periodic_fbm(size, 404, ((3, 1.0), (8, 0.5), (16, 0.25)))
        albedo = np.broadcast_to(base, (size, size, 3)).copy() + 4.0 * fbm[:, :, None]
        rough_val = 216.0

    albedo_u8 = np.clip(albedo, 0, 255).astype(np.uint8)
    luma = cv2.cvtColor(albedo_u8, cv2.COLOR_RGB2GRAY).astype(np.float32)
    gx = _wrap_sobel(luma, 1, 0, ksize=3) * 0.028
    gy = _wrap_sobel(luma, 0, 1, ksize=3) * 0.028
    nz = np.ones_like(luma)
    # Match Poly Haven OpenGL (nor_gl) convention: G = +gy
    nrm = np.stack([-gx, gy, nz], axis=-1)
    nrm /= np.maximum(1e-6, np.linalg.norm(nrm, axis=-1, keepdims=True))
    nrm_u8 = np.clip((nrm * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)

    rough_arr = np.clip(rough_val - (luma - luma.mean()) * 0.35, 32, 246).astype(np.uint8)
    rough_rgb = np.stack([rough_arr, rough_arr, rough_arr], axis=-1)

    return {
        "diffuse": Image.fromarray(albedo_u8),
        "roughness": Image.fromarray(rough_rgb),
        "normal": Image.fromarray(nrm_u8),
    }


def load_stylized_pbr_material(
    mat_key: str,
    *,
    name: str,
    tint_rgba: list[int] | None = None,
    style_preset: str = "low_poly",
    assets_dir: str | Path = DEFAULT_ASSETS_DIR,
    roughness_override: float | None = None,
    tint_strength: float = 0.35,
    apply_theme: bool = True,
    disable_roughness_map: bool = False,
) -> PBRMaterial:
    """Load a CC0 Poly Haven material (or deterministic fallback), apply style preset, and return PBRMaterial."""
    root = Path(assets_dir)
    mat_folder = root / "materials" / mat_key
    spec = POLYHAVEN_MATERIAL_SPECS.get(mat_key, {"kind": "plaster"})
    kind = spec["kind"]
    fallback_rgba = {
        "floor_wood": (196, 164, 132, 255),
        "floor_tile": (214, 212, 206, 255),
        "wall_plaster": (232, 229, 222, 255),
        "door_wood": (138, 92, 58, 255),
        "counter_stone": (184, 178, 170, 255),
    }.get(mat_key, (210, 210, 210, 255))

    diff_path = mat_folder / "diffuse.jpg"
    rough_path = mat_folder / "roughness.jpg"
    norm_path = mat_folder / "normal.jpg"

    if diff_path.is_file():
        diff_img = Image.open(diff_path).convert("RGB")
        rough_raw = Image.open(rough_path).convert("L") if rough_path.is_file() else None
        norm_img = Image.open(norm_path).convert("RGB") if norm_path.is_file() else None
    else:
        proc = _procedural_fallback_texture(kind, fallback_rgba)
        diff_img = proc["diffuse"]
        rough_raw = proc["roughness"].convert("L")
        norm_img = proc["normal"]

    # Pack glTF 2.0 metallicRoughnessTexture: G=roughness, B=metallic (0 for dielectric surfaces)
    rough_img = None
    if rough_raw is not None and not disable_roughness_map:
        r_arr = np.asarray(rough_raw, dtype=np.uint8)
        mr_arr = np.stack([np.full_like(r_arr, 255), r_arr, np.zeros_like(r_arr)], axis=-1)
        rough_img = Image.fromarray(mr_arr)

    # Harmonize albedo with extracted or manifest room color hint
    if tint_rgba and len(tint_rgba) >= 3:
        tint = np.array(tint_rgba[:3], dtype=np.float32) / 255.0
        arr = np.asarray(diff_img, dtype=np.float32)
        tint_chroma = float(tint.max() - tint.min())
        if tint_chroma < 0.08:
            # Neutralize warm yellow cast on base textures before tinting cool grey/white finishes
            luma_2d = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2])[:, :, None]
            desat = 0.65 * (1.0 - tint_chroma / 0.08)
            arr = arr * (1.0 - desat) + luma_2d * desat
        mean_rgb = np.maximum(1e-3, arr.mean(axis=(0, 1)) / 255.0)
        ts = float(np.clip(tint_strength, 0.0, 1.0))
        gain = (1.0 - ts) + ts * (tint / np.maximum(0.14, mean_rgb))
        max_gain = 1.45 if ts <= 0.45 else 2.15
        min_gain = 0.45 if ts <= 0.45 else 0.22
        gain = np.clip(gain, min_gain, max_gain)
        diff_img = Image.fromarray(np.clip(arr * gain.reshape(1, 1, 3), 0, 255).astype(np.uint8))

    if apply_theme:
        diff_img = apply_stylized_theme_to_image(diff_img, style_preset=style_preset)
    if (style_preset or "").lower() == "ps1_retro":
        # Crisp flat roughness for PS1 retro aesthetic
        rough_img = None
        norm_img = None

    default_rough = {"wood": 0.72, "tile": 0.38, "plaster": 0.88, "stone": 0.42}.get(kind, 0.75)
    if (style_preset or "").lower() == "horror":
        default_rough = min(0.95, default_rough + 0.12)
    effective_rough = (
        roughness_override
        if roughness_override is not None
        else (1.0 if rough_img is not None else default_rough)
    )

    return PBRMaterial(
        name=name,
        baseColorTexture=diff_img,
        baseColorFactor=[1.0, 1.0, 1.0, 1.0],
        metallicFactor=0.0,
        roughnessFactor=effective_rough,
        metallicRoughnessTexture=rough_img,
        normalTexture=norm_img,
        doubleSided=False,
    )


def _tint_material_for_preset(mat: PBRMaterial, style_preset: str) -> PBRMaterial:
    """Adjust prop PBRMaterial colors for ps1_retro or horror themes."""
    preset = (style_preset or "low_poly").lower()
    if preset == "low_poly":
        return mat
    raw_bcf = getattr(mat, "baseColorFactor", None)
    if raw_bcf is not None and len(raw_bcf) >= 3:
        bcf = [float(c) for c in raw_bcf]
        if max(bcf[:3]) > 1.01:
            bcf = [c / 255.0 for c in bcf]
        if len(bcf) == 3:
            bcf.append(1.0)
    else:
        bcf = [0.8, 0.8, 0.8, 1.0]

    raw_emissive = getattr(mat, "emissiveFactor", None)
    emissive = [float(c) for c in raw_emissive[:3]] if raw_emissive is not None and len(raw_emissive) >= 3 else [0.0, 0.0, 0.0]

    if preset == "ps1_retro":
        bcf = [round(round(c * 7.0) / 7.0, 3) for c in bcf[:3]] + [bcf[3]]
        rough = min(1.0, float(getattr(mat, "roughnessFactor", 0.7) if getattr(mat, "roughnessFactor", None) is not None else 0.7) + 0.15)
    elif preset == "horror":
        gray = 0.299 * bcf[0] + 0.587 * bcf[1] + 0.114 * bcf[2]
        bcf = [
            float(np.clip((0.55 * gray + 0.45 * bcf[0]) * 0.62, 0.04, 0.85)),
            float(np.clip((0.55 * gray + 0.45 * bcf[1]) * 0.66, 0.04, 0.85)),
            float(np.clip((0.55 * gray + 0.45 * bcf[2]) * 0.70, 0.04, 0.85)),
            bcf[3],
        ]
        rough = min(1.0, float(getattr(mat, "roughnessFactor", 0.7) if getattr(mat, "roughnessFactor", None) is not None else 0.7) + 0.18)
        emissive = [0.0, 0.0, 0.0]
    else:
        return mat

    raw_met = getattr(mat, "metallicFactor", 0.05)
    return PBRMaterial(
        name=getattr(mat, "name", "prop_mat"),
        baseColorFactor=bcf[:4],
        metallicFactor=float(raw_met) if raw_met is not None else 0.05,
        roughnessFactor=rough,
        emissiveFactor=emissive,
        doubleSided=False,
    )


def load_stylized_prop_parts(
    asset_id: str,
    target_size_whd: tuple[float, float, float],
    *,
    assets_dir: str | Path = DEFAULT_ASSETS_DIR,
    style_preset: str = "low_poly",
) -> list[tuple[str, trimesh.Trimesh]]:
    """Load a pre-normalized CC0 prop GLB and scale it cleanly into target_size_whd with bottom-center pivot."""
    short_name = asset_id.split("/", 1)[-1]
    from src.artifact_io import project_path
    glb_path = project_path(Path(assets_dir) / "props", f"{short_name}.glb")
    if not glb_path.is_file():
        raise FileNotFoundError(f"Normalized CC0 prop asset not found: {glb_path}")

    sc = trimesh.load(glb_path, force="scene")
    bnds = sc.bounds
    nat_w, nat_h, nat_d = [max(1e-4, float(v)) for v in (bnds[1] - bnds[0])]
    tw, th, td = [max(0.02, float(v)) for v in target_size_whd]
    sx, sy, sz = tw / nat_w, th / nat_h, td / nat_d

    shift = np.array(
        [
            -0.5 * float(bnds[0][0] + bnds[1][0]),
            -float(bnds[0][1]),
            -0.5 * float(bnds[0][2] + bnds[1][2]),
        ],
        dtype=np.float64,
    )

    parts: list[tuple[str, trimesh.Trimesh]] = []
    for idx, node_name in enumerate(sc.graph.nodes_geometry):
        tf, gname = sc.graph[node_name]
        mesh = sc.geometry[gname].copy()
        mesh.apply_transform(tf)
        mesh.apply_translation(shift)
        mesh.apply_scale([sx, sy, sz])
        orig_mat = getattr(mesh.visual, "material", None)
        if isinstance(orig_mat, PBRMaterial):
            new_mat = _tint_material_for_preset(orig_mat, style_preset)
            uv = getattr(mesh.visual, "uv", None)
            if uv is None or len(uv) != len(mesh.vertices):
                uv = np.zeros((len(mesh.vertices), 2), dtype=np.float32)
            mesh.visual = trimesh.visual.TextureVisuals(uv=np.asarray(uv, dtype=np.float32), material=new_mat)
        parts.append((f"{short_name}_{idx}", mesh))
    return parts


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync & normalize Walk2World CC0 asset pack")
    parser.add_argument("--out", default=str(DEFAULT_ASSETS_DIR), help="Target assets_cc0 directory")
    parser.add_argument("--force", action="store_true", help="Re-download and re-normalize existing assets")
    parser.add_argument("--no-materials", action="store_true", help="Skip Poly Haven texture download")
    args = parser.parse_args()

    catalog = sync_cc0_assets(args.out, force=args.force, include_materials=not args.no_materials)
    print(
        f"Synced {len(catalog['props'])} CC0 prop meshes and "
        f"{len(catalog['materials'])} CC0 PBR materials to {args.out}"
    )


if __name__ == "__main__":
    main()

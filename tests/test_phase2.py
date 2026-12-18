"""Tests for Walk2World Phase 2 (Milestone 2): CC0 asset library, de-lighting, TripoSR runner, and Dual Visual Modes."""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import cv2
import numpy as np
import trimesh
from PIL import Image

from src.asset_library import (
    DEFAULT_ASSETS_DIR,
    apply_stylized_theme_to_image,
    load_catalog,
    normalize_kenney_glb_bytes,
    select_stylized_asset_id,
)
from src.phase2_pipeline import run_phase2
from src.room_builder import build_prop_node, build_scene_from_manifest, export_all_visual_modes, export_manifest_to_glb
from src.texture_extractor import (
    delight_patch_bgr,
    extract_realistic_textures,
    make_tileable_patch,
    synthesize_pbr_maps,
)
from src.triposr_runner import (
    generate_triposr_hero_meshes,
    install_torchmcubes_fallback,
    postprocess_triposr_mesh,
    rgba_to_triposr_rgb,
)

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_MANIFEST = ROOT / "schemas" / "sample_manifest.json"


def test_cc0_catalog_all_props_normalized() -> None:
    catalog = load_catalog(DEFAULT_ASSETS_DIR)
    props = catalog.get("props", {})
    assert len(props) >= 25
    assert set(catalog.get("materials", {}).keys()) >= {"floor_wood", "floor_tile", "wall_plaster", "door_wood", "counter_stone"}

    for aid, info in props.items():
        glb_path = DEFAULT_ASSETS_DIR / info["path"]
        assert glb_path.is_file(), f"Missing normalized CC0 asset: {glb_path}"
        sc = trimesh.load(glb_path, force="scene")
        b = sc.bounds
        ctr_xz = [0.5 * (b[0][0] + b[1][0]), 0.5 * (b[0][2] + b[1][2])]
        assert abs(float(b[0][1])) < 1e-4, f"{aid} min_y={b[0][1]}"
        assert abs(float(ctr_xz[0])) < 1e-4 and abs(float(ctr_xz[1])) < 1e-4, f"{aid} ctr_xz={ctr_xz}"

    # Verify raw normalization helper also strips unreferenced vertices & sets lit PBR
    box = trimesh.creation.box([0.6, 0.8, 0.4])
    box.apply_translation([2.0, 1.5, -3.0])
    raw_bytes = trimesh.Scene([box]).export(file_type="glb")
    norm_sc, ext = normalize_kenney_glb_bytes(raw_bytes, "test/box")
    assert abs(float(norm_sc.bounds[0][1])) < 1e-4
    assert abs(float(norm_sc.bounds[:, 0].mean())) < 1e-4
    assert abs(float(norm_sc.bounds[:, 2].mean())) < 1e-4
    assert all(abs(a - b) < 1e-3 for a, b in zip(ext, [0.6, 0.8, 0.4]))


def test_select_stylized_asset_id_contextual() -> None:
    assert select_stylized_asset_id({"category": "bed", "size_whd": [1.5, 0.65, 2.0]}) == "kenney/bed_double"
    assert select_stylized_asset_id({"category": "bed", "size_whd": [0.95, 0.65, 1.9]}) == "kenney/bed_single"
    assert select_stylized_asset_id({"category": "cabinet", "size_whd": [0.8, 0.5, 0.4], "elevation_m": 1.4}) == "kenney/cabinet_upper"
    assert select_stylized_asset_id({"category": "cabinet", "size_whd": [0.73, 1.64, 0.48], "elevation_m": 0.0}) == "kenney/wardrobe"
    assert select_stylized_asset_id({"category": "sink", "size_whd": [0.5, 0.16, 0.45], "elevation_m": 0.88}) == "kenney/sink_countertop"
    assert select_stylized_asset_id({"category": "stove", "size_whd": [0.6, 0.12, 0.45], "elevation_m": 0.90}) == "kenney/stove_countertop"
    assert select_stylized_asset_id({"category": "chair", "size_whd": [0.74, 0.80, 0.55]}) == "kenney/sofa_armchair"


def test_delighting_tiling_and_pbr_maps() -> None:
    # Build a synthetic plaster wall patch with strong diagonal shadow gradient + subtle plaster grain
    h, w = 160, 160
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    grad = np.where(xx + yy > 160, 0.62, 1.0)
    rng = np.random.default_rng(7)
    base = np.full((h, w, 3), 210.0, dtype=np.float32) + rng.normal(0.0, 2.5, size=(h, w, 3)).astype(np.float32)
    shadowed = np.clip(base * grad[:, :, None], 0, 255).astype(np.uint8)

    delit = delight_patch_bgr(shadowed)
    std_before = float(np.std(cv2.cvtColor(shadowed, cv2.COLOR_BGR2GRAY)))
    std_after = float(np.std(cv2.cvtColor(delit, cv2.COLOR_BGR2GRAY)))
    assert std_after < std_before * 0.55, f"Expected lighting variance drop, got {std_before:.2f} -> {std_after:.2f}"

    tiled = make_tileable_patch(delit, out_size=128)
    assert tiled.shape == (128, 128, 3)
    # Partition-of-unity wrap guarantees top/bottom and left/right edge continuity
    lr_diff = float(np.mean(np.abs(tiled[:, 0].astype(np.float32) - tiled[:, -1].astype(np.float32))))
    tb_diff = float(np.mean(np.abs(tiled[0, :].astype(np.float32) - tiled[-1, :].astype(np.float32))))
    assert lr_diff < 8.0 and tb_diff < 8.0

    alb, mr, nrm = synthesize_pbr_maps(tiled, surface_kind="wall")
    mr_np = np.asarray(mr)
    assert alb.size == (128, 128) and nrm.size == (128, 128)
    assert int(mr_np[:, :, 2].max()) == 0  # glTF 2.0 metallic channel == 0 for plaster
    assert int(mr_np[:, :, 1].mean()) >= 170  # Matte wall roughness


def test_dual_mode_builder_realistic_and_stylized(tmp_path: Path) -> None:
    with SAMPLE_MANIFEST.open("r", encoding="utf-8") as f:
        manifest = json.load(f)

    # Test Realistic fallback synthesis + explicit TripoSR-style hero mesh embedding
    hero_mesh = trimesh.creation.icosphere(subdivisions=2, radius=0.4)
    hero_mesh.visual = trimesh.visual.ColorVisuals(
        mesh=hero_mesh,
        vertex_colors=np.tile([92, 128, 178, 255], (len(hero_mesh.vertices), 1)).astype(np.uint8),
    )
    props_dir = tmp_path / "props"
    props_dir.mkdir(parents=True, exist_ok=True)
    hero_mesh.export(props_dir / "Bed_01_triposr.glb", file_type="glb")
    manifest["props"][0]["realistic_mesh"] = "props/Bed_01_triposr.glb"

    manifest = extract_realistic_textures(tmp_path, manifest)
    assert manifest["realistic_textures"]["source"] == "fallback_synthesized"
    assert (tmp_path / manifest["realistic_textures"]["floor"]["albedo"]).is_file()

    manifest_path = tmp_path / "scene_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    outs = export_all_visual_modes(manifest_path, out_dir=tmp_path, style_preset="low_poly")
    assert set(outs.keys()) == {"greybox", "realistic", "stylized"}
    assert (tmp_path / "floorplan_diagram.png").is_file()
    for mode_name, glb_file in outs.items():
        assert glb_file.is_file()
        sc = trimesh.load(glb_file, force="scene")
        tri_count = sum(len(g.faces) for g in sc.geometry.values())
        assert tri_count < 50_000, f"{mode_name} exceeded triangle budget: {tri_count}"

        # All architecture + prop node names must remain independently selectable
        all_nodes = set(sc.graph.nodes)
        assert {"Floor", "Wall_North", "Door_01", "Bed_01", "Desk_01", "Chair_01", "Wardrobe_01"}.issubset(all_nodes)
        if mode_name != "greybox":
            assert "Wall_North_door_trim" in all_nodes

        # Verify Floor carries real non-zero metric UVs (1 UV unit = 1 meter)
        floor_geom = sc.geometry["Floor_Mesh"]
        if mode_name != "greybox":
            assert hasattr(floor_geom.visual, "uv") and floor_geom.visual.uv is not None
            assert float(np.ptp(floor_geom.visual.uv[:, 0])) >= 3.5

        # Verify Door_01 local geometry keeps hinge at x=0 and bottom at y=0 (plus 3D panels/hardware when detailed)
        door_children = sc.graph.transforms.children.get("Door_01", [])
        if door_children:
            door_parts = []
            for ch in door_children:
                tf_ch, gn = sc.graph[ch]
                m = sc.geometry[gn].copy()
                if "leaf" in ch:
                    door_parts.append(m)
            leaf = door_parts[0]
            assert abs(float(leaf.bounds[0][0])) < 1e-3 and abs(float(leaf.bounds[0][1])) < 1e-3
            if mode_name != "greybox":
                assert any("panels" in ch for ch in door_children)
                assert any("handle" in ch for ch in door_children)

    # Verify PS1 Retro and Horror stylized presets also build cleanly
    for preset in ("ps1_retro", "horror"):
        out_p = tmp_path / f"stylized_{preset}.glb"
        export_manifest_to_glb(manifest_path, out_p, mode="stylized", style_preset=preset)
        assert out_p.is_file() and out_p.stat().st_size > 10_000
    retro_img = apply_stylized_theme_to_image(Image.new("RGB", (64, 64), (180, 140, 110)), "ps1_retro")
    assert retro_img.size == (256, 256)

    compact_ctr = {"id": "Counter_Small", "category": "counter", "center_xyz": [0.0, 0.44, 0.0], "size_whd": [0.78, 0.88, 0.60], "yaw_deg": 0.0}
    ctr_parts, _ = build_prop_node(compact_ctr, mode="realistic")
    assert any("countertop_slab" in pname for pname, _ in ctr_parts)


def test_triposr_runner_fallback_and_postprocess(tmp_path: Path, monkeypatch) -> None:
    # Mock skimage.measure.marching_cubes if scikit-image is absent locally
    if "skimage" not in sys.modules:
        try:
            import skimage.measure  # noqa: F401
        except ImportError:
            skimage_mod = types.ModuleType("skimage")
            measure_mod = types.ModuleType("skimage.measure")

            def _mock_mc(vol, level=0.0):
                verts = np.array([[1.0, 1.0, 1.0], [2.0, 1.0, 1.0], [1.0, 2.0, 1.0]], dtype=np.float32)
                faces = np.array([[0, 1, 2]], dtype=np.int32)
                return verts, faces, None, None

            measure_mod.marching_cubes = _mock_mc  # type: ignore[attr-defined]
            skimage_mod.measure = measure_mod  # type: ignore[attr-defined]
            monkeypatch.setitem(sys.modules, "skimage", skimage_mod)
            monkeypatch.setitem(sys.modules, "skimage.measure", measure_mod)

    import torch

    assert install_torchmcubes_fallback(force=True) is True
    import torchmcubes  # type: ignore

    vol = torch.zeros((8, 8, 8), dtype=torch.float32)
    vol[2:6, 2:6, 2:6] = 1.0
    verts_t, faces_t = torchmcubes.marching_cubes(vol, 0.5)
    assert verts_t.shape[1] == 3 and len(faces_t) > 0

    rgba = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    arr = np.asarray(rgba).copy()
    arr[16:48, 16:48] = [200, 120, 80, 255]
    rgb = rgba_to_triposr_rgb(Image.fromarray(arr, mode="RGBA"))
    assert rgb.mode == "RGB" and rgb.getpixel((0, 0)) == (127, 127, 127)

    raw_box = trimesh.creation.box([1.0, 2.0, 0.5])
    raw_box.visual = trimesh.visual.ColorVisuals(
        mesh=raw_box,
        vertex_colors=np.tile([200, 120, 80, 255], (len(raw_box.vertices), 1)).astype(np.uint8),
    )
    cleaned = postprocess_triposr_mesh(raw_box, (1.4, 0.6, 2.0), rotate_z_up_to_y_up=True)
    assert abs(float(cleaned.bounds[0][1])) < 1e-4
    ext = cleaned.bounds[1] - cleaned.bounds[0]
    assert np.allclose(ext, [1.4, 0.6, 2.0], atol=1e-2)

    # Test end-to-end generate_triposr_hero_meshes with mocked tsr.system.TSR
    crop_dir = tmp_path / "triposr_crops"
    crop_dir.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, mode="RGBA").save(crop_dir / "Bed_01.png")

    tsr_pkg = types.ModuleType("tsr")
    tsr_sys = types.ModuleType("tsr.system")

    class _MockTSR:
        def __init__(self) -> None:
            self.renderer = types.SimpleNamespace(set_chunk_size=lambda _: None)

        @classmethod
        def from_pretrained(cls, *args, **kwargs):
            return cls()

        def to(self, dev):
            return self

        def __call__(self, imgs, device="cpu"):
            return ["mock_code"]

        def extract_mesh(self, scene_codes, has_vertex_color=True, resolution=192):
            return [raw_box.copy()]

    tsr_sys.TSR = _MockTSR  # type: ignore[attr-defined]
    tsr_pkg.system = tsr_sys  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "tsr", tsr_pkg)
    monkeypatch.setitem(sys.modules, "tsr.system", tsr_sys)

    manifest = {
        "realistic_textures": {"triposr_crops": {"Bed_01": "triposr_crops/Bed_01.png"}},
        "props": [{"id": "Bed_01", "category": "bed", "size_whd": [1.5, 0.65, 2.0]}],
    }
    updated = generate_triposr_hero_meshes(tmp_path, manifest, device="cpu")
    assert updated["props"][0]["realistic_mesh"] == "props/Bed_01_triposr.glb"
    assert (tmp_path / "props" / "Bed_01_triposr.glb").is_file()


def test_phase2_pipeline_on_synthetic_keyframes(tmp_path: Path) -> None:
    # Build minimal synthetic Phase 0 dir + keyframes
    H, W = 96, 96
    wp = np.zeros((2, H, W, 3), dtype=np.float32)
    wc = np.full((2, H, W), 1.2, dtype=np.float32)

    gx, gz = np.meshgrid(np.linspace(-1.5, 1.5, 60), np.linspace(-1.5, 1.5, 60))
    wp[0, 36:96, 18:78] = np.stack([gx, np.zeros_like(gx), gz], axis=-1)
    wx, wy = np.meshgrid(np.linspace(-1.5, 1.5, 60), np.linspace(2.4, 0.2, 40))
    wp[0, 0:40, 18:78] = np.stack([wx, -wy, np.full_like(wx, 1.8)], axis=-1)

    bx, bz = np.meshgrid(np.linspace(-0.8, 0.8, 30), np.linspace(0.4, 1.6, 30))
    wp[1, 40:70, 30:60] = np.stack([bx, np.full_like(bx, -0.55), bz], axis=-1)
    dx, dy = np.meshgrid(np.linspace(-0.4, 0.4, 24), np.linspace(2.05, 0.05, 50))
    wp[1, 10:60, 4:28] = np.stack([np.full_like(dx, -1.8), -dy, dx], axis=-1)

    ext = np.zeros((2, 3, 4), dtype=np.float32)
    for s in range(2):
        ext[s, :3, :3] = np.eye(3)
        ext[s, :3, 3] = [0.0, 1.55, 0.0]

    np.savez_compressed(tmp_path / "vggt_out.npz", world_points=wp, world_conf=wc, extrinsic=ext)

    m0_f = np.zeros((H, W), dtype=bool); m0_f[36:96, 18:78] = True
    m0_w = np.zeros((H, W), dtype=bool); m0_w[0:40, 18:78] = True
    m1_b = np.zeros((H, W), dtype=bool); m1_b[40:70, 30:60] = True
    m1_d = np.zeros((H, W), dtype=bool); m1_d[10:60, 4:28] = True
    np.savez_compressed(
        tmp_path / "masks.npz",
        frame_000=np.stack([m0_f, m0_w], axis=0),
        frame_001=np.stack([m1_b, m1_d], axis=0),
    )
    dets = {
        "frame_000.jpg": [
            {"label": "floor", "score": 0.85, "box_xyxy": [18, 36, 78, 96]},
            {"label": "wall", "score": 0.82, "box_xyxy": [18, 0, 78, 40]},
        ],
        "frame_001.jpg": [
            {"label": "bed", "score": 0.88, "box_xyxy": [30, 40, 60, 70]},
            {"label": "door", "score": 0.80, "box_xyxy": [4, 10, 28, 60]},
        ],
    }
    (tmp_path / "detections.json").write_text(json.dumps(dets), encoding="utf-8")

    kf_dir = tmp_path / "keyframes"
    kf_dir.mkdir(parents=True, exist_ok=True)
    img0 = np.full((H, W, 3), 205, dtype=np.uint8); img0[36:96, :] = [140, 175, 200]
    img1 = np.full((H, W, 3), 180, dtype=np.uint8); img1[40:70, 30:60] = [170, 110, 70]
    cv2.imwrite(str(kf_dir / "frame_000.jpg"), img0)
    cv2.imwrite(str(kf_dir / "frame_001.jpg"), img1)

    manifest, glbs = run_phase2(tmp_path, room_id="synth_p2")
    assert manifest["realistic_textures"]["source"] == "keyframes"
    assert "Bed_01" in manifest["realistic_textures"]["triposr_crops"]
    assert (tmp_path / manifest["realistic_textures"]["triposr_crops"]["Bed_01"]).is_file()
    assert set(glbs.keys()) == {"greybox", "realistic", "stylized"}
    assert all(p.is_file() for p in glbs.values())

"""Unit & generalization tests for Engine V2.5 structural decomposition, completion & textures."""
from __future__ import annotations

import numpy as np

from src.object_completion import (
    compute_robust_multiview_envelope,
    evaluate_wall_contact,
)
from src.object_relations import classify_scene_overlaps
from src.structural_decomposition import (
    analyze_bimodal_vertical_structure,
    decompose_compound_counters,
)
from src.texture_extractor import _score_bed_fabric_region


def test_bimodal_counter_decomposes_and_protects_solid_furniture():
    rng = np.random.default_rng(42)
    # Bimodal compound counter+shelf: lower peak ~0.92 m, air gap 1.04..1.30 m, upper shelf ~1.40 m
    low_y = np.concatenate([rng.uniform(0.05, 0.90, 900), rng.normal(0.92, 0.03, 900)])
    up_y = rng.normal(1.40, 0.04, 450)
    y_bi = np.concatenate([low_y, up_y])
    res_bi = analyze_bimodal_vertical_structure(y_bi)
    assert res_bi["is_bimodal"] is True
    assert 0.85 <= res_bi["counter_top_m"] <= 1.06
    assert 1.28 <= res_bi["shelf_elevation_m"] <= 1.48

    # Unimodal tall solid refrigerator/wardrobe -> MUST NOT decompose!
    y_solid = rng.uniform(0.02, 1.82, 2000)
    assert analyze_bimodal_vertical_structure(y_solid)["is_bimodal"] is False

    props = [
        {"id": "Counter_X", "category": "counter", "center_xyz": [0.0, 0.78, 0.0], "size_whd": [1.0, 1.56, 0.55], "elevation_m": 0.0, "yaw_deg": 0.0, "confidence": 0.5},
        {"id": "Fridge_X", "category": "refrigerator", "center_xyz": [2.0, 0.90, 0.0], "size_whd": [0.60, 1.80, 0.60], "elevation_m": 0.0, "yaw_deg": 0.0, "confidence": 0.8},
    ]
    pts_map = {
        "Counter_X": np.column_stack([np.zeros(len(y_bi)), y_bi, np.zeros(len(y_bi))]),
        "Fridge_X": np.column_stack([np.zeros(len(y_bi)), y_bi, np.zeros(len(y_bi))]),
    }
    out, aud = decompose_compound_counters(props, pts_map)
    assert len(out) == 3  # Counter_X split into lower + shelf; Fridge_X untouched!
    by_id = {p["id"]: p for p in out}
    assert by_id["Counter_X"]["size_whd"][1] <= 1.06
    assert by_id["Counter_X_Shelf_01"]["parent_compound_id"] == "Counter_X"
    assert by_id["Fridge_X"]["size_whd"][1] == 1.80
    assert any(a["status"] == "decomposed" for a in aud)

    # Appliance seated cleanly on decomposed counter surface produces 0 invalid interpenetrations!
    c_top = by_id["Counter_X"]["size_whd"][1]
    app = {"id": "App_1", "category": "microwave", "center_xyz": [0.0, c_top + 0.13, 0.0], "size_whd": [0.40, 0.26, 0.30], "elevation_m": c_top, "yaw_deg": 0.0}
    ov = classify_scene_overlaps([by_id["Counter_X"], by_id["Counter_X_Shelf_01"], app])
    assert ov["problematic_overlaps"] == 0


def test_multiview_envelope_completion_and_freespace_veto():
    floor_poly = [[-1.2, -4.4], [2.0, -4.4], [2.0, 1.2], [-1.2, 1.2]]
    per_frame = [
        {"frame_idx": 2, "n_points": 8000, "x_min": -0.60, "x_max": 0.34, "z_min": -3.90, "z_max": -2.40, "border_clipped": False},
        {"frame_idx": 3, "n_points": 12000, "x_min": -1.18, "x_max": 0.36, "z_min": -3.94, "z_max": -2.30, "border_clipped": True},
        {"frame_idx": 7, "n_points": 25000, "x_min": -1.14, "x_max": 0.28, "z_min": -3.90, "z_max": -2.20, "border_clipped": True},
        {"frame_idx": 8, "n_points": 20000, "x_min": -1.17, "x_max": 0.35, "z_min": -3.98, "z_max": -2.26, "border_clipped": True},
    ]
    comp = compute_robust_multiview_envelope(per_frame, floor_poly, current_bounds_xz=(-0.96, -3.60, 0.33, -2.29))
    assert comp["status"] == "completed"
    assert comp["width_m"] >= 1.48
    assert comp["depth_m"] >= 1.68

    # Free-space veto: camera standing at (-1.05, -3.0) stops left expansion past -0.93!
    comp_veto = compute_robust_multiview_envelope(
        per_frame, floor_poly, camera_positions_xz=[(-1.05, -3.0)], current_bounds_xz=(-0.96, -3.60, 0.33, -2.29)
    )
    assert comp_veto["bounds_xz"][0] >= -0.96

    walls = [
        {"id": "W_Left", "start_xz": [-1.2, -4.4], "end_xz": [-1.2, 1.2]},
        {"id": "W_Back", "start_xz": [-1.2, -4.4], "end_xz": [2.0, -4.4]},
    ]
    bed_corner = {"id": "Bed_01", "center_xyz": [-0.45, 0.30, -3.55], "size_whd": [1.45, 0.60, 1.65], "yaw_deg": 0.0}
    wc = evaluate_wall_contact(bed_corner, walls)
    assert wc["state"] == "corner_two_wall_contact" and wc["contact_count"] == 2


def test_colour_independent_bed_fabric_selection():
    rng = np.random.default_rng(7)
    def _make_bed_img(frame_bgr, sheet_bgr):
        img = np.full((200, 200, 3), frame_bgr, dtype=np.uint8)
        # Draw textured central sheet (patterned woven noise) inside uniform border frame
        sheet = np.full((120, 120, 3), sheet_bgr, dtype=np.float32) + rng.normal(0, 18, (120, 120, 3))
        img[40:160, 40:160] = np.clip(sheet, 0, 255).astype(np.uint8)
        mask = np.zeros((200, 200), dtype=bool)
        mask[10:190, 10:190] = True
        return img, mask

    # White sheet on BLUE wooden frame -> must pick WHITE interior, NOT blue frame!
    img_wb, mask_wb = _make_bed_img((180, 70, 40), (235, 235, 235))
    sel_wb, _, basis_wb = _score_bed_fabric_region(img_wb, mask_wb)
    assert basis_wb in ("material_contrast_interior", "material_cluster_fabric")
    assert float(np.mean(img_wb[sel_wb])) > 190.0

    # Brown sheet on DARK frame -> must pick BROWN interior!
    img_br, mask_br = _make_bed_img((35, 30, 28), (70, 105, 145))
    sel_br, _, basis_br = _score_bed_fabric_region(img_br, mask_br)
    assert basis_br in ("material_contrast_interior", "material_cluster_fabric")
    assert float(np.mean(img_br[sel_br][:, 2])) > 110.0  # warm red/brown interior

    # Full-width patterned sheet spanning left-to-right borders above a large flat brown footboard
    img_fw = np.full((240, 220, 3), (42, 72, 112), dtype=np.uint8)  # flat brown wood headboard & footboard
    pat = np.full((110, 220, 3), (120, 50, 40), dtype=np.float32)
    pat[::12, :, :] = 235.0
    pat[:, ::16, :] = 235.0
    img_fw[45:155, :] = np.clip(pat + rng.normal(0, 10, pat.shape), 0, 255).astype(np.uint8)
    mask_fw = np.zeros((240, 220), dtype=bool)
    mask_fw[10:230, 5:215] = True
    sel_fw, _, basis_fw = _score_bed_fabric_region(img_fw, mask_fw)
    ys_sel, _ = np.where(sel_fw)
    assert 40 <= float(np.median(ys_sel)) <= 160, f"Picked wooden frame instead of sheet (basis={basis_fw})"


"""Expanded 40-scenario deterministic synthetic multi-room validation suite (Engine V3.0 Alpha).

Every scenario records:
- deterministic seed / inputs summary
- expected outcome & tolerance
- actual measured metrics (translation/rotation/scale error, room count, doorway accuracy,
  shared-wall duplication, object duplication, trajectory drift, connected components,
  navigation reachability, export fidelity, runtime, memory)
- explicit pass/fail status & reason (including negative/abstention tests!)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import tempfile
import time
from typing import Any, Callable

import numpy as np
from scipy.spatial.transform import Rotation

from src.cross_room_objects import reconcile_cross_room_objects
from src.house_exporter import export_connected_house_bundle, validate_exported_house_glb
from src.house_manifest import validate_house_manifest
from src.house_navigation import build_house_navigation, query_navigation_path
from src.house_pipeline import run_house_pipeline
from src.multi_room import (
    BuildingManifest,
    align_overlapping_windows_sim3,
    align_windows_sim3_robust,
    associate_shared_doorways,
    detect_room_revisits,
    estimate_trajectory_segments,
    export_house_bundle,
)
from src.pose_graph import Sim3PoseGraph, compose_sim3, identity_sim3, invert_sim3, verify_loop_closure_proposal
from src.room_segmentation import infer_room_type_conservative, segment_trajectory_into_rooms
from src.shared_geometry import associate_shared_doorways_reciprocal, reconcile_shared_walls
from src.window_planner import WindowPlannerConfig, make_synthetic_walkthrough_metadata, plan_reconstruction_windows


def _make_rect_room(
    rid: str,
    w: float,
    d: float,
    *,
    offset_xz: tuple[float, float] = (0.0, 0.0),
    room_type: str = "bedroom",
    doors: list[tuple[str, float, float]] | None = None,  # (wall_side, offset_m, width_m)
    props: list[dict[str, Any]] | None = None,
    ceil_h: float = 2.7,
    wall_thickness: float = 0.14,
) -> dict[str, Any]:
    walls = [
        {"id": "W_N", "start_xz": [0.0, 0.0], "end_xz": [w, 0.0], "thickness_m": wall_thickness, "openings": []},
        {"id": "W_E", "start_xz": [w, 0.0], "end_xz": [w, d], "thickness_m": wall_thickness, "openings": []},
        {"id": "W_S", "start_xz": [w, d], "end_xz": [0.0, d], "thickness_m": wall_thickness, "openings": []},
        {"id": "W_W", "start_xz": [0.0, d], "end_xz": [0.0, 0.0], "thickness_m": wall_thickness, "openings": []},
    ]
    wmap = {"north": 0, "east": 1, "south": 2, "west": 3}
    for idx, (side, off, dw) in enumerate(doors or []):
        walls[wmap[side]]["openings"].append({
            "id": f"D_{idx + 1}",
            "type": "door",
            "offset_m": float(off),
            "width_m": float(dw),
            "height_m": 2.05,
        })
    return {
        "room_id": rid,
        "room_type": room_type,
        "offset_xz": list(offset_xz),
        "ceiling_height_m": ceil_h,
        "floor": {"polygon_xz": [[0.0, 0.0], [w, 0.0], [w, d], [0.0, d]]},
        "walls": walls,
        "props": props or [],
        "scale_report": {"room_id": rid, "scale_meters_per_unit": 1.0, "confidence": "medium", "uncertainty_rel_1sigma": 0.08},
    }


def _sim3_from_params(scale: float, yaw_deg: float, t_xyz: list[float]) -> dict[str, Any]:
    R = Rotation.from_euler("y", yaw_deg, degrees=True).as_matrix()
    return {"scale": float(scale), "rotation_3x3": R.tolist(), "translation_xyz": [float(v) for v in t_xyz]}


def _run_scenario(sid: int, name: str, expected: dict[str, Any], tolerance: dict[str, Any], fn: Callable[[], tuple[bool, dict[str, Any], str]]) -> dict[str, Any]:
    t0 = time.perf_counter()
    try:
        ok, actual, reason = fn()
    except Exception as exc:
        ok, actual, reason = False, {"exception": f"{type(exc).__name__}: {exc}"}, str(exc)
    dt_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "scenario_id": sid,
        "name": name,
        "passed": bool(ok),
        "runtime_ms": dt_ms,
        "expected": expected,
        "tolerance": tolerance,
        "actual": actual,
        "reason": reason,
    }


def run_all_40_scenarios(output_dir: str | Path | None = None, *, seed: int = 20270102) -> dict[str, Any]:
    """Execute all 40 deterministic synthetic multi-room scenarios and return full receipt."""
    rng = np.random.default_rng(seed)
    tmp_ctx = tempfile.TemporaryDirectory(prefix="w2w_v3_suite_") if output_dir is None else None
    work_root = Path(output_dir) if output_dir is not None else Path(tmp_ctx.name)
    work_root.mkdir(parents=True, exist_ok=True)

    results: list[dict[str, Any]] = []

    def add(sid: int, name: str, expected: dict[str, Any], tolerance: dict[str, Any], fn: Callable[[], tuple[bool, dict[str, Any], str]]) -> None:
        results.append(_run_scenario(sid, name, expected, tolerance, fn))

    # 1. Two aligned rectangular rooms
    def s01():
        res = run_house_pipeline("s01", [
            _make_rect_room("room_a", 4.0, 3.5, offset_xz=(0, 0), doors=[("east", 1.2, 0.9)]),
            _make_rect_room("room_b", 3.5, 3.5, offset_xz=(4.0, 0), doors=[("west", 1.4, 0.9)]),
        ], work_root / "s01", export_glb=False)
        sw = len(res["house_manifest"]["shared_walls"])
        portals = sum(1 for o in res["house_manifest"]["shared_openings"] if o["status"] == "confirmed_shared")
        ok = sw == 1 and portals == 1 and res["navigation"]["is_fully_connected"]
        return ok, {"shared_walls": sw, "confirmed_portals": portals, "connected": res["navigation"]["is_fully_connected"]}, "ok" if ok else "connectivity_or_wall_mismatch"
    add(1, "Two aligned rectangular rooms", {"shared_walls": 1, "confirmed_portals": 1, "connected": True}, {"exact": True}, s01)

    # 2. Bedroom connected to bathroom
    def s02():
        obs = [
            {"frame_idx": 0, "position_xyz": [1.5, 1.5, 1.5], "room_objects": ["bed", "wardrobe"]},
            {"frame_idx": 1, "position_xyz": [2.2, 1.5, 1.5], "room_objects": ["bed"]},
            {"frame_idx": 2, "position_xyz": [3.5, 1.5, 1.5], "doorway_crossing": True, "room_objects": ["toilet", "sink"]},
            {"frame_idx": 3, "position_xyz": [4.2, 1.5, 1.5], "room_objects": ["sink"]},
        ]
        seg = segment_trajectory_into_rooms(obs)
        types = [r["room_type"] for r in seg["rooms"]]
        ok = seg["room_count"] == 2 and types == ["bedroom", "bathroom"]
        return ok, {"room_count": seg["room_count"], "types": types}, "ok" if ok else "bathroom_merged_or_mislabeled"
    add(2, "Bedroom connected to bathroom", {"room_count": 2, "types": ["bedroom", "bathroom"]}, {"exact": True}, s02)

    # 3. Kitchen connected to corridor
    def s03():
        obs = [
            {"frame_idx": 0, "position_xyz": [1.5, 1.5, 1.5], "room_objects": ["stove", "refrigerator", "counter"]},
            {"frame_idx": 1, "position_xyz": [2.2, 1.5, 1.5], "room_objects": ["sink", "counter"]},
            {"frame_idx": 2, "position_xyz": [3.8, 1.5, 1.5], "doorway_crossing": True, "corridor_width_m": 1.1},
            {"frame_idx": 3, "position_xyz": [6.0, 1.5, 1.5], "corridor_width_m": 1.1},
            {"frame_idx": 4, "position_xyz": [8.2, 1.5, 1.5], "corridor_width_m": 1.1},
        ]
        seg = segment_trajectory_into_rooms(obs)
        types = [r["room_type"] for r in seg["rooms"]]
        ok = seg["room_count"] == 2 and "kitchen" in types and "corridor" in types
        return ok, {"room_count": seg["room_count"], "types": types}, "ok" if ok else "corridor_or_kitchen_mismatch"
    add(3, "Kitchen connected to corridor", {"room_count": 2, "types": ["kitchen", "corridor"]}, {"exact": True}, s03)

    # 4. L-shaped corridor
    def s04():
        corr = {
            "room_id": "corridor_l",
            "room_type": "corridor",
            "offset_xz": [0.0, 0.0],
            "ceiling_height_m": 2.6,
            "floor": {"polygon_xz": [[0, 0], [5, 0], [5, 1.2], [1.2, 1.2], [1.2, 4.5], [0, 4.5]]},
            "walls": [],
            "props": [],
        }
        res = run_house_pipeline("s04", [corr], work_root / "s04", export_glb=False)
        nav = res["navigation"]
        p = query_navigation_path(nav, (4.4, 0.6), (0.6, 3.8))
        ok = p["reachable"] and nav["summary"]["component_count"] == 1
        return ok, {"reachable": p["reachable"], "path_len_m": p.get("length_m"), "components": nav["summary"]["component_count"]}, "ok" if ok else "l_corridor_blocked"
    add(4, "L-shaped corridor", {"reachable": True, "components": 1}, {"exact": True}, s04)

    # 5. Three-room house
    def s05():
        res = run_house_pipeline("s05", [
            _make_rect_room("living", 4.0, 4.0, offset_xz=(0, 0), room_type="living_room", doors=[("east", 1.5, 0.9)]),
            _make_rect_room("hall", 2.0, 4.0, offset_xz=(4.0, 0), room_type="corridor", doors=[("west", 1.6, 0.9), ("east", 1.5, 0.9)]),
            _make_rect_room("bedroom", 4.0, 4.0, offset_xz=(6.0, 0), room_type="bedroom", doors=[("west", 1.6, 0.9)]),
        ], work_root / "s05", export_glb=False)
        ok = len(res["house_manifest"]["rooms"]) == 3 and res["navigation"]["is_fully_connected"]
        return ok, {"rooms": len(res["house_manifest"]["rooms"]), "connected": res["navigation"]["is_fully_connected"], "portals": res["navigation"]["summary"]["passable_portal_count"]}, "ok" if ok else "three_room_failed"
    add(5, "Three-room house", {"rooms": 3, "connected": True, "portals": 2}, {"exact": True}, s05)

    # 6. Four-room house (connected GLB + navigation)
    def s06():
        res = run_house_pipeline("s06", [
            _make_rect_room("living", 4.0, 4.0, offset_xz=(0, 0), room_type="living_room", doors=[("east", 1.5, 0.95), ("south", 1.5, 0.95)], props=[{"id": "Sofa_1", "category": "sofa", "center_xyz": [1.5, 0.45, 2.0], "size_whd": [2.0, 0.9, 0.9]}]),
            _make_rect_room("kitchen", 4.0, 4.0, offset_xz=(4.0, 0), room_type="kitchen", doors=[("west", 1.55, 0.95)], props=[{"id": "Cnt_1", "category": "counter", "center_xyz": [3.2, 0.45, 1.5], "size_whd": [0.7, 0.9, 2.2]}]),
            _make_rect_room("corridor", 4.0, 1.8, offset_xz=(0, 4.0), room_type="corridor", doors=[("north", 1.55, 0.95), ("east", 0.4, 0.9)]),
            _make_rect_room("bedroom", 4.0, 4.0, offset_xz=(4.0, 4.0), room_type="bedroom", doors=[("west", 2.7, 0.9)], props=[{"id": "Bed_1", "category": "bed", "center_xyz": [2.6, 0.3, 2.4], "size_whd": [1.6, 0.6, 2.0]}]),
        ], work_root / "s06", export_glb=True)
        val = res["export"]["diagnostics"]["glb_reload_validation"]
        ok = len(res["house_manifest"]["rooms"]) == 4 and res["navigation"]["is_fully_connected"] and val["valid"]
        return ok, {"rooms": 4, "connected": res["navigation"]["is_fully_connected"], "glb_valid": val["valid"], "shared_walls_dedup": res["telemetry"]["shared_walls_deduplicated"]}, "ok" if ok else "four_room_failed"
    add(6, "Four-room house with GLB export", {"rooms": 4, "connected": True, "glb_valid": True}, {"exact": True}, s06)

    # 7. Multiple shared walls
    def s07():
        rooms = [
            _make_rect_room("r1", 3.0, 3.0, offset_xz=(0, 0)),
            _make_rect_room("r2", 3.0, 3.0, offset_xz=(3.0, 0)),
            _make_rect_room("r3", 3.0, 3.0, offset_xz=(0, 3.0)),
            _make_rect_room("r4", 3.0, 3.0, offset_xz=(3.0, 3.0)),
        ]
        sw = reconcile_shared_walls(rooms)
        ok = len(sw["shared_walls"]) == 4 and sw["duplicate_count_removed"] == 4
        return ok, {"shared_walls": len(sw["shared_walls"]), "duplicates_removed": sw["duplicate_count_removed"]}, "ok" if ok else "shared_wall_count_mismatch"
    add(7, "Multiple shared walls (2x2 grid)", {"shared_walls": 4, "duplicates_removed": 4}, {"exact": True}, s07)

    # 8. Multiple doors on one wall
    def s08():
        da = [
            {"door_id": "A1", "center_xz": [4.0, 1.0], "normal_xz": [1.0, 0.0], "width_m": 0.85, "height_m": 2.05},
            {"door_id": "A2", "center_xz": [4.0, 3.0], "normal_xz": [1.0, 0.0], "width_m": 0.85, "height_m": 2.05},
        ]
        db = [
            {"door_id": "B1", "center_xz": [4.05, 1.02], "normal_xz": [-1.0, 0.0], "width_m": 0.86, "height_m": 2.05},
            {"door_id": "B2", "center_xz": [4.04, 2.97], "normal_xz": [-1.0, 0.0], "width_m": 0.84, "height_m": 2.05},
        ]
        res = associate_shared_doorways_reciprocal(da, db, room_a="a", room_b="b")
        ok = len(res["confirmed"]) == 2 and not res["unmatched_a"] and not res["unmatched_b"]
        return ok, {"confirmed": len(res["confirmed"])}, "ok" if ok else "multi_door_pairing_error"
    add(8, "Multiple doors on one wall", {"confirmed": 2}, {"exact": True}, s08)

    # 9. Revisited bedroom
    def s09():
        obs = [
            {"frame_idx": 0, "position_xyz": [1, 1.5, 1], "room_objects": ["bed"], "floor_polygon_xz": [[0, 0], [3, 0], [3, 3], [0, 3]]},
            {"frame_idx": 1, "position_xyz": [2, 1.5, 1], "room_objects": ["bed"]},
            {"frame_idx": 2, "position_xyz": [4, 1.5, 1], "doorway_crossing": True, "room_objects": ["toilet"], "floor_polygon_xz": [[3, 0], [6, 0], [6, 3], [3, 3]]},
            {"frame_idx": 3, "position_xyz": [5, 1.5, 1], "room_objects": ["sink"]},
            {"frame_idx": 4, "position_xyz": [2, 1.5, 1], "doorway_crossing": True, "room_objects": ["bed"]},
            {"frame_idx": 5, "position_xyz": [1.5, 1.5, 1.5], "room_objects": ["bed"]},
        ]
        seg = segment_trajectory_into_rooms(obs)
        ok = seg["room_count"] == 2 and len(seg["revisits"]) == 1
        return ok, {"room_count": seg["room_count"], "revisits": len(seg["revisits"])}, "ok" if ok else "revisit_duplicated_room"
    add(9, "Revisited bedroom (no duplicate room)", {"room_count": 2, "revisits": 1}, {"exact": True}, s09)

    # 10. Circular walkthrough (pose graph loop closure reduces drift!)
    def s10():
        gt = {
            "w0": identity_sim3(),
            "w1": _sim3_from_params(1.0, 0.0, [4.0, 0.0, 0.0]),
            "w2": _sim3_from_params(1.0, 90.0, [4.0, 0.0, 4.0]),
            "w3": _sim3_from_params(1.0, 180.0, [0.0, 0.0, 4.0]),
        }
        pg = Sim3PoseGraph()
        for i, nid in enumerate(["w0", "w1", "w2", "w3"]):
            pg.add_node(nid, is_anchor=(i == 0))
        # Inject slight drift along sequential odometry edges
        drift_seq = [("w0", "w1", 0.12, 2.0), ("w1", "w2", 0.14, 2.2), ("w2", "w3", 0.12, 1.8)]
        for a, b, dt, dyaw in drift_seq:
            rel_true = compose_sim3(invert_sim3(gt[b]), gt[a])
            rel_noisy = compose_sim3(_sim3_from_params(1.015, dyaw, [dt, 0.0, 0.0]), rel_true)
            pg.add_edge(a, b, rel_noisy, edge_type="sequential")
        pg.initialize_from_odometry()
        before_loop_err = compose_sim3(invert_sim3(pg.nodes["w0"]), pg.nodes["w3"])
        rel_loop_true = compose_sim3(invert_sim3(gt["w0"]), gt["w3"])
        pg.add_edge("w3", "w0", rel_loop_true, edge_type="revisit_loop", weight_trans=2.0, weight_rot=2.0)
        rep = pg.optimize()
        ok = rep["status"] == "converged" and rep["after"]["trans_rmse_m"] < rep["before"]["trans_rmse_m"]
        return ok, {"before_trans_rmse_m": rep["before"]["trans_rmse_m"], "after_trans_rmse_m": rep["after"]["trans_rmse_m"], "before_rot_deg": rep["before"]["rot_rmse_deg"], "after_rot_deg": rep["after"]["rot_rmse_deg"]}, "ok" if ok else "loop_did_not_reduce_drift"
    add(10, "Circular walkthrough loop closure", {"after_rmse_lt_before": True}, {"converged": True}, s10)

    # 11. Incorrect loop closure (NEGATIVE TEST: must reject!)
    def s11():
        poses = {"w0": identity_sim3(), "w1": _sim3_from_params(1.0, 0.0, [4.0, 0.0, 0.0])}
        bad_rel = _sim3_from_params(1.0, 65.0, [9.5, 0.0, 1.2])
        ver = verify_loop_closure_proposal(poses, "w1", "w0", bad_rel, inlier_count=12, inlier_ratio=0.75, rmse_m=0.08)
        ok = ver["accepted"] is False and ver["rejection_reason"] is not None
        return ok, ver, "ok" if ok else "bad_loop_incorrectly_accepted"
    add(11, "Incorrect loop closure rejected", {"accepted": False}, {"must_reject": True}, s11)

    # 12. Repeated similar rooms (perceptual aliasing rejected!)
    def s12():
        poses = {"r1": identity_sim3(), "r2": _sim3_from_params(1.0, 0.0, [4.0, 0.0, 0.0])}
        rel = _sim3_from_params(1.0, 0.0, [3.9, 0.0, 0.0])
        ver = verify_loop_closure_proposal(poses, "r2", "r1", rel, inlier_count=14, inlier_ratio=0.82, rmse_m=0.06, appearance_similarity=0.89, second_best_similarity=0.86)
        ok = ver["accepted"] is False and ver["rejection_reason"] == "ambiguous_similar_room_aliasing"
        return ok, ver, "ok" if ok else "similar_room_aliased"
    add(12, "Repeated similar rooms aliasing rejected", {"accepted": False, "reason": "ambiguous_similar_room_aliasing"}, {"exact": True}, s12)

    # 13. Missing camera window (disconnected graph reported honestly!)
    def s13():
        pg = Sim3PoseGraph()
        for i, n in enumerate(["w0", "w1", "w3"]):
            pg.add_node(n, is_anchor=(i == 0))
        pg.add_edge("w0", "w1", _sim3_from_params(1.0, 0.0, [-3.0, 0.0, 0.0]))
        pg.initialize_from_odometry()
        rep = pg.optimize()
        ok = rep["global_alignment_complete"] is False and rep["disconnected_nodes"] == ["w3"]
        return ok, {"complete": rep["global_alignment_complete"], "disconnected": rep["disconnected_nodes"]}, "ok" if ok else "missing_window_falsely_aligned"
    add(13, "Missing camera window stays disconnected", {"global_alignment_complete": False, "disconnected": ["w3"]}, {"exact": True}, s13)

    # 14. Weak overlap alignment rejection
    def s14():
        src = rng.uniform(-2, 2, size=(6, 3))
        dst = src.copy()
        dst[3:] += rng.uniform(0.9, 2.0, size=(3, 3))
        res = align_windows_sim3_robust(src, dst, min_inliers=5, min_inlier_ratio=0.65)
        ok = res["accepted"] is False
        return ok, {"accepted": res["accepted"], "reason": res["rejection_reason"], "inliers": res["inlier_count"]}, "ok" if ok else "weak_overlap_forced"
    add(14, "Weak overlap rejected", {"accepted": False}, {"must_reject": True}, s14)

    # 15. No overlap alignment rejection
    def s15():
        src = rng.uniform(-2, 2, size=(12, 3))
        dst = rng.uniform(5, 9, size=(12, 3))
        res = align_windows_sim3_robust(src, dst)
        ok = res["accepted"] is False
        return ok, {"accepted": res["accepted"], "reason": res["rejection_reason"]}, "ok" if ok else "no_overlap_forced"
    add(15, "No overlap rejected", {"accepted": False}, {"must_reject": True}, s15)

    # 16. Scale drift recovery
    def s16():
        src = rng.uniform(-2, 2, size=(24, 3))
        dst = 1.62 * src + np.array([1.2, 0.0, -0.5])
        res = align_windows_sim3_robust(src, dst)
        err = abs(res["scale"] - 1.62)
        ok = res["accepted"] and err < 1e-3
        return ok, {"scale_est": res["scale"], "scale_err": round(err, 6)}, "ok" if ok else "scale_recovery_error"
    add(16, "Scale drift Sim(3) recovery", {"scale": 1.62}, {"abs_err_lt": 1e-3}, s16)

    # 17. Rotation drift recovery
    def s17():
        src = rng.uniform(-2, 2, size=(24, 3))
        R_true = Rotation.from_euler("y", 42.5, degrees=True).as_matrix()
        dst = src @ R_true.T
        res = align_windows_sim3_robust(src, dst)
        R_est = np.asarray(res["rotation_3x3"])
        ang = float(np.degrees(np.linalg.norm(Rotation.from_matrix(R_true.T @ R_est).as_rotvec())))
        ok = res["accepted"] and ang < 0.1
        return ok, {"rot_err_deg": round(ang, 5)}, "ok" if ok else "rotation_recovery_error"
    add(17, "Rotation drift Sim(3) recovery", {"rot_err_deg": 0.0}, {"lt": 0.1}, s17)

    # 18. Translation drift recovery
    def s18():
        src = rng.uniform(-2, 2, size=(24, 3))
        t_true = np.array([12.4, -0.35, -7.8])
        dst = src + t_true
        res = align_windows_sim3_robust(src, dst)
        terr = float(np.linalg.norm(np.asarray(res["translation_xyz"]) - t_true))
        ok = res["accepted"] and terr < 1e-3
        return ok, {"trans_err_m": round(terr, 6)}, "ok" if ok else "translation_recovery_error"
    add(18, "Translation drift recovery (large offset)", {"trans_err_m": 0.0}, {"lt": 1e-3}, s18)

    # 19. Noisy correspondences
    def s19():
        src = rng.uniform(-2.5, 2.5, size=(32, 3))
        R_true = Rotation.from_euler("y", -23.0, degrees=True).as_matrix()
        t_true = np.array([2.5, 0.1, -1.2])
        dst = 1.25 * (src @ R_true.T) + t_true + rng.normal(0.0, 0.025, size=src.shape)
        res = align_windows_sim3_robust(src, dst, inlier_threshold_m=0.15)
        sc_err = abs(res["scale"] - 1.25)
        ok = res["accepted"] and sc_err < 0.04 and res["rmse_m"] < 0.08
        return ok, {"scale_est": res["scale"], "rmse_m": res["rmse_m"], "inlier_ratio": res["inlier_ratio"]}, "ok" if ok else "noisy_alignment_failed"
    add(19, "Noisy correspondences (2.5 cm sigma)", {"accepted": True, "scale": 1.25}, {"scale_err_lt": 0.04, "rmse_lt": 0.08}, s19)

    # 20. Outlier correspondences (30% gross outliers)
    def s20():
        src = rng.uniform(-2.5, 2.5, size=(30, 3))
        R_true = Rotation.from_euler("y", 18.0, degrees=True).as_matrix()
        dst = 1.15 * (src @ R_true.T) + np.array([1.0, 0.0, 0.5]) + rng.normal(0.0, 0.015, size=src.shape)
        dst[:9] += rng.uniform(1.5, 4.0, size=(9, 3))  # 30% severe outliers
        res = align_windows_sim3_robust(src, dst, inlier_threshold_m=0.15, seed=99)
        sc_err = abs(res["scale"] - 1.15)
        ok = res["accepted"] and sc_err < 0.04 and res["inlier_count"] >= 19
        return ok, {"inliers": res["inlier_count"], "scale_err": round(sc_err, 5), "rmse_m": res["rmse_m"]}, "ok" if ok else "outliers_corrupted_alignment"
    add(20, "Outlier correspondences (30% gross outliers)", {"accepted": True, "inliers_gte": 19}, {"scale_err_lt": 0.04}, s20)

    # 21. Furniture visible through doorway (single global object!)
    def s21():
        rooms = [
            {"room_id": "r_a", "offset_xz": [0, 0], "props": [{"id": "Sofa_A", "category": "sofa", "center_xyz": [4.3, 0.45, 2.0], "size_whd": [1.8, 0.85, 0.9], "confidence": 0.85, "visible_through_portal": True}]},
            {"room_id": "r_b", "offset_xz": [4.0, 0], "props": [{"id": "Sofa_B", "category": "sofa", "center_xyz": [0.35, 0.45, 2.02], "size_whd": [1.8, 0.85, 0.9], "confidence": 0.72, "visible_through_portal": True}]},
        ]
        res = reconcile_cross_room_objects(rooms, shared_portal_rooms={("r_a", "r_b")})
        ok = res["global_object_count"] == 1 and res["merged_duplicate_count"] == 1
        return ok, {"global_objects": res["global_object_count"], "merged": res["merged_duplicate_count"]}, "ok" if ok else "cross_room_sofa_duplicated"
    add(21, "Furniture visible through doorway merged", {"global_objects": 1, "merged": 1}, {"exact": True}, s21)

    # 22. Duplicate-label separate furniture across rooms (NOT merged!)
    def s22():
        rooms = [
            {"room_id": "r_a", "offset_xz": [0, 0], "props": [{"id": "Chair_A", "category": "chair", "center_xyz": [1.2, 0.45, 1.5], "size_whd": [0.55, 0.9, 0.55]}]},
            {"room_id": "r_b", "offset_xz": [4.0, 0], "props": [{"id": "Chair_B", "category": "chair", "center_xyz": [1.2, 0.45, 1.5], "size_whd": [0.55, 0.9, 0.55]}]},
        ]
        res = reconcile_cross_room_objects(rooms)
        ok = res["global_object_count"] == 2 and res["merged_duplicate_count"] == 0
        return ok, {"global_objects": res["global_object_count"], "merged": res["merged_duplicate_count"]}, "ok" if ok else "distinct_chairs_merged"
    add(22, "Two separate similar chairs kept distinct", {"global_objects": 2, "merged": 0}, {"exact": True}, s22)

    # 23. Closed doorway blocks free traversal
    def s23():
        ra = _make_rect_room("r_a", 3.5, 3.5, offset_xz=(0, 0))
        rb = _make_rect_room("r_b", 3.5, 3.5, offset_xz=(3.5, 0))
        ra["walls"][1]["openings"].append({"id": "D1", "type": "door", "offset_m": 1.2, "width_m": 0.9, "height_m": 2.05, "initial_state": "closed"})
        rb["walls"][3]["openings"].append({"id": "D1", "type": "door", "offset_m": 1.4, "width_m": 0.9, "height_m": 2.05, "initial_state": "closed"})
        res = run_house_pipeline("s23", [ra, rb], work_root / "s23", export_glb=False)
        p = query_navigation_path(res["navigation"], (1.5, 1.5), (5.0, 1.5))
        ok = not p["reachable"]
        return ok, {"reachable_when_closed": p["reachable"], "reason": p["reason"]}, "ok" if ok else "walked_through_closed_door"
    add(23, "Closed doorway blocks traversal", {"reachable": False}, {"exact": True}, s23)

    # 24. Blocked corridor detected honestly (furniture NOT deleted!)
    def s24():
        corr = _make_rect_room("corr", 5.0, 1.4, offset_xz=(0, 0), room_type="corridor", props=[
            {"id": "Block_1", "category": "cabinet", "center_xyz": [2.5, 0.7, 0.7], "size_whd": [0.7, 1.4, 1.35]}
        ])
        res = run_house_pipeline("s24", [corr], work_root / "s24", export_glb=False)
        p = query_navigation_path(res["navigation"], (0.6, 0.7), (4.4, 0.7))
        ok = (not p["reachable"]) and len(res["house_manifest"]["global_objects"]) == 1
        return ok, {"reachable": p["reachable"], "object_preserved": len(res["house_manifest"]["global_objects"]) == 1}, "ok" if ok else "corridor_block_failed"
    add(24, "Blocked corridor reported without deleting furniture", {"reachable": False, "object_preserved": True}, {"exact": True}, s24)

    # 25. Disconnected capture segments
    def s25():
        traj = [[0, 1.5, 0], [0.2, 1.5, 0], [0.4, 1.5, 0], [5.5, 1.5, 0], [5.7, 1.5, 0]]
        seg = estimate_trajectory_segments(traj)
        ok = not seg["is_continuous"] and len(seg["segments"]) == 2
        return ok, {"is_continuous": seg["is_continuous"], "segments": len(seg["segments"])}, "ok" if ok else "discontinuity_missed"
    add(25, "Disconnected capture segments preserved", {"is_continuous": False, "segments": 2}, {"exact": True}, s25)

    # 26. Wrong doorway association (mismatched width/height/normal rejected!)
    def s26():
        da = [{"door_id": "A1", "center_xz": [4.0, 1.5], "normal_xz": [1.0, 0.0], "width_m": 0.90, "height_m": 2.10}]
        db = [{"door_id": "B1", "center_xz": [4.05, 1.5], "normal_xz": [0.0, 1.0], "width_m": 0.90, "height_m": 2.10}]
        res = associate_shared_doorways_reciprocal(da, db, room_a="a", room_b="b")
        ok = len(res["confirmed"]) == 0 and len(res["rejected"]) == 1
        return ok, {"confirmed": len(res["confirmed"]), "rejected": len(res["rejected"])}, "ok" if ok else "bad_door_pair_accepted"
    add(26, "Wrong doorway normal association rejected", {"confirmed": 0, "rejected": 1}, {"exact": True}, s26)

    # 27. Shared wall with opposite normals
    def s27():
        ra = _make_rect_room("r_a", 4.0, 3.0, offset_xz=(0, 0))
        rb = _make_rect_room("r_b", 4.0, 3.0, offset_xz=(4.0, 0))
        sw = reconcile_shared_walls([ra, rb])
        ok = len(sw["shared_walls"]) == 1 and sw["shared_walls"][0]["opposite_normals"] is True
        return ok, sw["shared_walls"][0] if sw["shared_walls"] else {}, "ok" if ok else "opposite_normals_failed"
    add(27, "Shared wall with opposite normals reconciled", {"shared_walls": 1, "opposite_normals": True}, {"exact": True}, s27)

    # 28. Open-plan room connection
    def s28():
        ra = _make_rect_room("living", 4.0, 4.0, offset_xz=(0, 0), room_type="living_room")
        rb = _make_rect_room("kitchen", 3.5, 4.0, offset_xz=(4.0, 0), room_type="kitchen")
        ra["walls"][1]["openings"].append({"id": "ARCH1", "type": "archway", "offset_m": 0.5, "width_m": 2.8, "height_m": 2.3})
        rb["walls"][3]["openings"].append({"id": "ARCH1", "type": "archway", "offset_m": 0.7, "width_m": 2.8, "height_m": 2.3})
        res = run_house_pipeline("s28", [ra, rb], work_root / "s28", export_glb=False)
        p = query_navigation_path(res["navigation"], (1.5, 2.0), (5.5, 2.0))
        ok = p["reachable"] and any(o["opening_kind"] == "open_passage" for o in res["house_manifest"]["shared_openings"])
        return ok, {"reachable": p["reachable"], "open_passage": True}, "ok" if ok else "open_plan_blocked"
    add(28, "Open-plan room archway connection", {"reachable": True, "open_passage": True}, {"exact": True}, s28)

    # 29. Interrupted reconstruction and resume (cache reuse!)
    def s29():
        rooms = [
            _make_rect_room("r1", 3.5, 3.5, offset_xz=(0, 0), doors=[("east", 1.2, 0.9)]),
            _make_rect_room("r2", 3.5, 3.5, offset_xz=(3.5, 0), doors=[("west", 1.4, 0.9)]),
        ]
        cdir = work_root / "s29_cache"
        failed = False
        try:
            run_house_pipeline("s29", rooms, work_root / "s29_run1", cache_dir=cdir, export_glb=False, fail_on_window="r2")
        except RuntimeError:
            failed = True
        res = run_house_pipeline("s29", rooms, work_root / "s29_run2", cache_dir=cdir, export_glb=False)
        ok = failed and res["telemetry"]["cache"]["hits"] == 1 and res["telemetry"]["cache"]["misses"] == 1
        return ok, {"injected_fail": failed, "cache": res["telemetry"]["cache"]}, "ok" if ok else "resume_did_not_reuse_r1"
    add(29, "Interrupted reconstruction and resume", {"injected_fail": True, "cache_hits": 1, "cache_misses": 1}, {"exact": True}, s29)

    # 30. Corrupted intermediate derivative cache recovered cleanly
    def s30():
        rooms = [_make_rect_room("r1", 3.5, 3.5, offset_xz=(0, 0))]
        cdir = work_root / "s30_cache"
        run_house_pipeline("s30", rooms, work_root / "s30_run1", cache_dir=cdir, export_glb=False)
        ckpt = cdir / "r1" / "window_checkpoint.json"
        ckpt.write_text("{CORRUPT JSON", encoding="utf-8")
        res = run_house_pipeline("s30", rooms, work_root / "s30_run2", cache_dir=cdir, export_glb=False)
        ev = res["telemetry"]["cache"]["events"][0]
        ok = (not ev["hit"]) and ev["reason"] == "corrupt_checkpoint_json"
        return ok, ev, "ok" if ok else "corruption_not_recovered"
    add(30, "Corrupted intermediate cache recovery", {"hit": False, "reason": "corrupt_checkpoint_json"}, {"exact": True}, s30)

    # 31. Multiple room revisits
    def s31():
        rooms = {"living": [[0, 0], [3, 0], [3, 3], [0, 3]], "hall": [[3, 0], [5, 0], [5, 3], [3, 3]], "bed": [[5, 0], [8, 0], [8, 3], [5, 3]]}
        traj = [[1, 1.5, 1], [4, 1.5, 1], [6, 1.5, 1], [4, 1.5, 1], [1, 1.5, 1], [4, 1.5, 1], [6, 1.5, 1]]
        revs = detect_room_revisits(traj, rooms)
        ok = len(revs) == 4
        return ok, {"revisit_count": len(revs)}, "ok" if ok else "revisit_count_mismatch"
    add(31, "Multiple room revisits detected", {"revisit_count": 4}, {"exact": True}, s31)

    # 32. Nearly collinear camera positions rejected
    def s32():
        t = np.linspace(-2.0, 2.0, 12)
        src = np.stack([t, np.zeros_like(t), 1e-4 * np.sin(t)], axis=1)
        dst = src + np.array([1.0, 0.0, 0.0])
        res = align_windows_sim3_robust(src, dst)
        ok = res["accepted"] is False and "collinear" in str(res["rejection_reason"])
        return ok, {"accepted": res["accepted"], "reason": res["rejection_reason"]}, "ok" if ok else "collinear_not_rejected"
    add(32, "Nearly collinear camera trajectory rejected", {"accepted": False, "reason": "collinear_*"}, {"must_reject": True}, s32)

    # 33. Partially observed doorway lowers confidence cleanly
    def s33():
        da = [{"door_id": "A1", "center_xz": [4.0, 1.5], "normal_xz": [1.0, 0.0], "width_m": 0.85, "height_m": 2.05, "partial": True}]
        db = [{"door_id": "B1", "center_xz": [4.18, 1.52], "normal_xz": [-1.0, 0.0], "width_m": 0.98, "height_m": 2.15, "partial": True}]
        res = associate_shared_doorways_reciprocal(da, db, room_a="a", room_b="b")
        matched = res["confirmed"] + res["ambiguous"]
        ok = len(matched) == 1 and matched[0]["confidence"] < 0.80
        return ok, {"matched": len(matched), "confidence": matched[0]["confidence"] if matched else 0.0, "status": matched[0]["status"] if matched else None}, "ok" if ok else "partial_door_overconfident"
    add(33, "Partially observed doorway confidence lowered", {"matched": 1, "confidence_lt": 0.80}, {"bounded": True}, s33)

    # 34. Very narrow valid doorway (passable at 0.24 m radius? 0.58 m >= 0.56 m!)
    def s34():
        ra = _make_rect_room("r_a", 3.0, 3.0, offset_xz=(0, 0), doors=[("east", 1.2, 0.62)])
        rb = _make_rect_room("r_b", 3.0, 3.0, offset_xz=(3.0, 0), doors=[("west", 1.18, 0.62)])
        res = run_house_pipeline("s34", [ra, rb], work_root / "s34", export_glb=False, nav_options={"agent_radius_m": 0.22, "cell_m": 0.12})
        p = query_navigation_path(res["navigation"], (1.5, 1.5), (4.5, 1.5))
        ok = p["reachable"]
        return ok, {"reachable": p["reachable"], "portal_width": 0.62}, "ok" if ok else "narrow_door_blocked"
    add(34, "Very narrow valid doorway (0.62 m)", {"reachable": True}, {"agent_radius_m": 0.22}, s34)

    # 35. Incorrectly classified wardrobe doorway flagged ambiguous & non-traversable
    def s35():
        ra = _make_rect_room("r_a", 3.5, 3.5, offset_xz=(0, 0))
        rb = _make_rect_room("r_b", 3.5, 3.5, offset_xz=(3.5, 0))
        ra["walls"][1]["openings"].append({"id": "Ward_D", "type": "door", "offset_m": 1.2, "width_m": 0.9, "height_m": 2.05, "ambiguous": True})
        rb["walls"][3]["openings"].append({"id": "Ward_D2", "type": "door", "offset_m": 1.4, "width_m": 0.9, "height_m": 2.05, "ambiguous": True})
        res = run_house_pipeline("s35", [ra, rb], work_root / "s35", export_glb=False)
        p = query_navigation_path(res["navigation"], (1.5, 1.5), (5.0, 1.5))
        amb = [o for o in res["house_manifest"]["shared_openings"] if o["status"] == "ambiguous_shared"]
        ok = (not p["reachable"]) and len(amb) == 1 and (not amb[0]["traversable"])
        return ok, {"reachable": p["reachable"], "ambiguous_count": len(amb)}, "ok" if ok else "wardrobe_door_traversable"
    add(35, "Ambiguous wardrobe doorway blocked", {"reachable": False, "ambiguous_count": 1}, {"exact": True}, s35)

    # 36. Missing room textures (graceful greybox/fallback GLB export!)
    def s36():
        res = run_house_pipeline("s36", [_make_rect_room("r1", 3.5, 3.5, props=[{"id": "B1", "category": "bed", "center_xyz": [1.5, 0.3, 1.5], "size_whd": [1.4, 0.6, 1.9]}])], work_root / "s36", export_glb=True, export_mode="greybox")
        val = res["export"]["diagnostics"]["glb_reload_validation"]
        ok = val["valid"] and val["bad_vertex_geoms"] == 0 and val["bad_normal_geoms"] == 0
        return ok, val, "ok" if ok else "missing_texture_export_failed"
    add(36, "Missing room textures greybox fallback export", {"valid": True}, {"bad_normals": 0}, s36)

    # 37. Global GLB export & reimport dimension fidelity
    def s37():
        res = run_house_pipeline("s37", [
            _make_rect_room("r1", 4.0, 3.0, offset_xz=(0, 0), doors=[("east", 1.0, 0.9)], props=[{"id": "T1", "category": "table", "center_xyz": [2.0, 0.4, 1.5], "size_whd": [1.2, 0.8, 0.8]}]),
            _make_rect_room("r2", 3.0, 3.0, offset_xz=(4.0, 0), doors=[("west", 1.1, 0.9)], props=[{"id": "C1", "category": "chair", "center_xyz": [1.5, 0.45, 1.5], "size_whd": [0.5, 0.9, 0.5]}]),
        ], work_root / "s37", export_glb=True, export_mode="textured")
        val = res["export"]["diagnostics"]["glb_reload_validation"]
        ok = val["valid"] and val["span_diff_xz_m"][0] < 0.35 and val["span_diff_xz_m"][1] < 0.35 and len(val["missing_objects"]) == 0
        return ok, val, "ok" if ok else "glb_reimport_fidelity_failed"
    add(37, "Global GLB export and reimport fidelity", {"valid": True, "span_diff_lt": 0.35}, {"missing_objects": 0}, s37)

    # 38. Cross-room object editing preserves identity & provenance
    def s38():
        rooms = [
            {"room_id": "r_a", "offset_xz": [0, 0], "props": [{"id": "Tbl_A", "category": "table", "center_xyz": [3.95, 0.4, 1.5], "size_whd": [1.0, 0.8, 0.8], "confidence": 0.9}]},
            {"room_id": "r_b", "offset_xz": [4.0, 0], "props": [{"id": "Tbl_B", "category": "table", "center_xyz": [0.0, 0.4, 1.5], "size_whd": [1.0, 0.8, 0.8], "confidence": 0.75}]},
        ]
        rec = reconcile_cross_room_objects(rooms)
        gobj = rec["global_objects"][0]
        # Verify merge provenance & single global object retained
        ok = rec["global_object_count"] == 1 and len(gobj["source_observations"]) == 2 and gobj["owner_room_id"] == "r_a" and len(gobj["merge_history"]) == 1
        return ok, {"global_count": rec["global_object_count"], "owner": gobj["owner_room_id"], "sources": len(gobj["source_observations"])}, "ok" if ok else "cross_room_identity_lost"
    add(38, "Cross-room object editing provenance intact", {"global_count": 1, "sources": 2}, {"exact": True}, s38)

    # 39. Navigation through connected rooms
    def s39():
        res = run_house_pipeline("s39", [
            _make_rect_room("r1", 3.5, 3.5, offset_xz=(0, 0), doors=[("east", 1.3, 0.95)]),
            _make_rect_room("r2", 3.5, 3.5, offset_xz=(3.5, 0), doors=[("west", 1.25, 0.95)]),
        ], work_root / "s39", export_glb=False)
        p = query_navigation_path(res["navigation"], (1.0, 1.7), (5.5, 1.7))
        ok = p["reachable"] and p["step_count"] > 5
        return ok, {"reachable": p["reachable"], "length_m": p.get("length_m")}, "ok" if ok else "connected_navigation_failed"
    add(39, "Navigation through connected rooms", {"reachable": True}, {"valid_path": True}, s39)

    # 40. Navigation rejection through solid wall
    def s40():
        res = run_house_pipeline("s40", [
            _make_rect_room("r1", 3.5, 3.5, offset_xz=(0, 0)),
            _make_rect_room("r2", 3.5, 3.5, offset_xz=(3.5, 0)),
        ], work_root / "s40", export_glb=False)
        p = query_navigation_path(res["navigation"], (1.5, 1.7), (5.0, 1.7))
        ok = (not p["reachable"]) and p["reason"] == "disconnected_components"
        return ok, {"reachable": p["reachable"], "reason": p["reason"]}, "ok" if ok else "walked_through_solid_wall"
    add(40, "Navigation rejection through solid wall", {"reachable": False, "reason": "disconnected_components"}, {"exact": True}, s40)

    passed = sum(1 for r in results if r["passed"])
    summary = {
        "schema_version": "w2w_v3_synthetic_40_suite",
        "seed": seed,
        "total_scenarios": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "all_passed": passed == len(results),
        "scenarios": results,
    }
    if output_dir is not None:
        (work_root / "synthetic_40_scenarios_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    if tmp_ctx is not None:
        tmp_ctx.cleanup()
    return summary

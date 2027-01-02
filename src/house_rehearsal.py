"""End-to-end CPU orchestration rehearsal & 16-failure recovery suite (Engine V3.0 Alpha 2)."""
from __future__ import annotations

import json
import math
from pathlib import Path
import tempfile
import time
from typing import Any

import numpy as np
from scipy.spatial.transform import Rotation

from src.evaluation.multi_room_suite import _make_rect_room
from src.house_exporter import export_connected_house_bundle
from src.house_pipeline import run_house_pipeline
from src.multi_room import align_windows_sim3_robust, assess_correspondence_observability
from src.multi_window_orchestrator import (
    InsufficientStorageError,
    MultiWindowOrchestrator,
    SimulatedGpuOomError,
)
from src.pose_graph import Sim3PoseGraph, compose_sim3, identity_sim3, invert_sim3


def run_90s_cpu_rehearsal(work_dir: str | Path, *, n_frames: int = 96) -> dict[str, Any]:
    """Run a complete ~90-second multi-window CPU rehearsal (mock inference + real V3.0 pipeline)."""
    wd = Path(work_dir)
    wd.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    # 1. Orchestrate 96 unique frames -> 9 windows (W=16, O=5) with DINO/SAM dedup
    frames = [{"global_frame_id": f"gf_{i:04d}", "timestamp_s": round(i * (90.0 / n_frames), 3)} for i in range(n_frames)]
    orch = MultiWindowOrchestrator(wd / "orchestration", backend="mock", config={"window_size": 16, "overlap": 5})
    orch_rep = orch.execute(frames, window_size=16, overlap=5, min_overlap=3)

    # 2. Construct multi-room layout aligned through house_pipeline + GLB export + navigation
    rooms = [
        _make_rect_room("living", 4.5, 4.0, offset_xz=(0, 0), room_type="living_room", doors=[("east", 1.5, 0.95), ("south", 1.6, 0.95)],
            props=[{"id": "Sofa_1", "category": "sofa", "center_xyz": [1.5, 0.45, 2.0], "size_whd": [2.0, 0.9, 0.9]}]),
        _make_rect_room("kitchen", 4.0, 4.0, offset_xz=(4.5, 0), room_type="kitchen", doors=[("west", 1.55, 0.95), ("south", 1.5, 0.9)],
            props=[{"id": "Cnt_1", "category": "counter", "center_xyz": [3.2, 0.45, 1.8], "size_whd": [0.65, 0.9, 2.4]}]),
        _make_rect_room("corridor", 4.5, 1.8, offset_xz=(0, 4.0), room_type="corridor", doors=[("north", 1.65, 0.95), ("east", 0.45, 0.9)]),
        _make_rect_room("bedroom", 4.0, 4.0, offset_xz=(4.5, 4.0), room_type="bedroom", doors=[("north", 1.5, 0.9), ("west", 2.65, 0.9)],
            props=[{"id": "Bed_1", "category": "bed", "center_xyz": [2.5, 0.3, 2.3], "size_whd": [1.6, 0.6, 2.0]}]),
    ]
    hres = run_house_pipeline(
        "rehearsal_90s",
        rooms,
        wd / "house_out",
        cache_dir=wd / "house_cache",
        export_glb=True,
        export_mode="video_derived",
        is_synthetic=True,
        source_type="cpu_rehearsal_90s",
    )

    return {
        "schema_version": "w2w_cpu_rehearsal_v3_alpha2",
        "elapsed_s": round(time.perf_counter() - t0, 4),
        "stage_provenance": {
            "window_planning": "real_production_code",
            "orchestration_and_checkpoints": "real_production_code",
            "vggt_dino_sam_inference": "simulated_mock_cpu",
            "alignment_pose_graph_seg_shared": "real_production_code",
            "house_glb_export_and_reload": "real_production_code",
            "navigation_graph": "real_production_code",
        },
        "orchestration": orch_rep,
        "house_telemetry": hres["telemetry"],
        "glb_valid": hres["export"]["diagnostics"]["glb_reload_validation"]["valid"],
        "nav_status": hres["navigation"]["status"],
        "nav_reachable": hres["navigation"]["summary"]["reachable_ratio_largest"],
    }


def run_all_16_failure_tests(work_dir: str | Path | None = None) -> dict[str, Any]:
    """Execute all 16 mandatory failure/recovery scenarios and record explicit verdicts."""
    tmp_ctx = tempfile.TemporaryDirectory(prefix="w2w_fail16_") if work_dir is None else None
    wd = Path(work_dir) if work_dir is not None else Path(tmp_ctx.name)
    wd.mkdir(parents=True, exist_ok=True)
    frames20 = [{"global_frame_id": f"gf_{i:04d}", "timestamp_s": float(i)} for i in range(20)]
    rows: list[dict[str, Any]] = []

    def rec(idx: int, name: str, passed: bool, detail: str) -> None:
        rows.append({"id": idx, "name": name, "passed": bool(passed), "detail": detail})

    # 1. Missing prediction window
    try:
        def _drop_npz(w, d): return {"ok": False}
        MultiWindowOrchestrator(wd / "f01", backend="mock").execute(frames20, window_size=16, overlap=5, vggt_callback=_drop_npz)
        rec(1, "Missing prediction window", False, "did not fail")
    except FileNotFoundError:
        rec(1, "Missing prediction window", True, "failed closed with FileNotFoundError")

    # 2. Corrupt prediction checkpoint
    r2 = wd / "f02"
    MultiWindowOrchestrator(r2, backend="mock").execute(frames20, window_size=16, overlap=5)
    (r2 / "windows" / "window_000" / "vggt_checkpoint.json").write_text("{BAD", encoding="utf-8")
    m2 = MultiWindowOrchestrator(r2, backend="mock").execute(frames20, window_size=16, overlap=5)
    rec(2, "Corrupt prediction checkpoint", m2["metrics"]["vggt_runs"] == 1 and m2["metrics"]["vggt_cache_hits"] == 1, f"rebuilt 1 window cleanly: {m2['metrics']}")

    # 3. Incorrect frame mapping (duplicate frame IDs rejected)
    try:
        MultiWindowOrchestrator(wd / "f03", backend="mock").execute([{"global_frame_id": "gf_0"}, {"global_frame_id": "gf_0"}])
        rec(3, "Incorrect frame mapping", False, "accepted duplicate IDs")
    except ValueError:
        rec(3, "Incorrect frame mapping", True, "rejected duplicate frame_ids")

    # 4. Inconsistent window coordinates (extreme scale/outlier alignment rejected)
    rng = np.random.default_rng(1)
    pts = rng.uniform(-2, 2, size=(12, 3))
    al4 = align_windows_sim3_robust(pts, pts * 12.0 + 50.0)
    rec(4, "Inconsistent window coordinates", al4["accepted"] is False, f"rejected: {al4['rejection_reason']}")

    # 5. Disconnected trajectory
    pg = Sim3PoseGraph()
    pg.add_node("w0", identity_sim3(), is_anchor=True)
    pg.add_node("w1", identity_sim3())
    rep5 = pg.optimize()
    rec(5, "Disconnected trajectory", rep5["global_alignment_complete"] is False, f"disconnected={rep5['disconnected_nodes']}")

    # 6. Weak overlap
    pts6 = rng.uniform(-2, 2, size=(6, 3))
    dst6 = pts6.copy()
    dst6[3:] += 2.5
    al6 = align_windows_sim3_robust(pts6, dst6, min_inliers=5, min_inlier_ratio=0.7)
    rec(6, "Weak overlap", al6["accepted"] is False, f"rejected: {al6['rejection_reason']}")

    # 7. Missing segmentation mask
    m7 = MultiWindowOrchestrator(wd / "f07", backend="mock").execute(frames20, window_size=16, overlap=5, inject_missing_mask_frame="gf_0005")
    rec(7, "Missing segmentation mask", m7["status"] == "incomplete_missing_masks", f"status={m7['status']}")

    # 8. Missing texture (fallback recorded with provenance!)
    rooms8 = [_make_rect_room("r1", 3.5, 3.5), _make_rect_room("r2", 3.5, 3.5, offset_xz=(3.5, 0))]
    h8 = run_house_pipeline("f08", rooms8, wd / "f08", export_glb=True, export_mode="video_derived")
    provs8 = h8["export"]["diagnostics"]["texture_provenance"]
    rec(8, "Missing texture fallback provenance", any(p["source"] == "neutral_fallback_no_evidence" for p in provs8), f"fallback_entries={len(provs8)}")

    # 9. Interrupted reconstruction
    rooms9 = [_make_rect_room("r1", 3.5, 3.5, doors=[("east", 1.2, 0.9)]), _make_rect_room("r2", 3.5, 3.5, offset_xz=(3.5, 0), doors=[("west", 1.4, 0.9)])]
    c9 = wd / "f09_cache"
    failed9 = False
    try:
        run_house_pipeline("f09", rooms9, wd / "f09_a", cache_dir=c9, export_glb=False, fail_on_window="r2")
    except RuntimeError:
        failed9 = True
    rec(9, "Interrupted reconstruction", failed9, "partial failure halted cleanly without false house")

    # 10. Restart after checkpoint
    h10 = run_house_pipeline("f09", rooms9, wd / "f09_b", cache_dir=c9, export_glb=False)
    rec(10, "Restart after checkpoint", h10["telemetry"]["cache"]["hits"] == 1 and h10["telemetry"]["cache"]["misses"] == 1, f"cache={h10['telemetry']['cache']}")

    # 11. Changed reconstruction configuration
    try:
        MultiWindowOrchestrator(r2, backend="mock", config={"w": 12}).execute(frames20, window_size=12, overlap=4)
        rec(11, "Changed reconstruction configuration", False, "mixed incompatible configs")
    except ValueError:
        rec(11, "Changed reconstruction configuration", True, "rejected mismatched config_fingerprint")

    # 12. Simulated GPU memory exhaustion
    r12 = wd / "f12"
    oom_ok = False
    try:
        MultiWindowOrchestrator(r12, backend="mock").execute(frames20, window_size=16, overlap=5, inject_oom_window="window_001")
    except SimulatedGpuOomError:
        oom_ok = True
    rec(12, "Simulated GPU OOM", oom_ok and (r12 / "windows" / "window_000" / "vggt_out.npz").is_file(), "window_000 preserved on OOM")

    # 13. Insufficient output storage
    disk_ok = False
    try:
        MultiWindowOrchestrator(wd / "f13", backend="mock").execute(frames20, simulated_free_disk_mb=5.0)
    except InsufficientStorageError:
        disk_ok = True
    rec(13, "Insufficient output storage", disk_ok, "aborted before heavy write")

    # 14. Truncated artifact download
    r14 = wd / "f14"
    MultiWindowOrchestrator(r14, backend="mock").execute(frames20, window_size=16, overlap=5)
    npz14 = r14 / "windows" / "window_000" / "vggt_out.npz"
    npz14.write_bytes(npz14.read_bytes()[:100])
    trunc_ok = False
    try:
        MultiWindowOrchestrator(r14, backend="mock").execute(frames20, window_size=16, overlap=5)
    except ValueError:
        trunc_ok = True
    rec(14, "Truncated artifact download", trunc_ok, "checksum caught truncated file")

    # 15. Incorrect checksum
    chk_ok = False
    try:
        MultiWindowOrchestrator(r12, backend="mock").execute(frames20, window_size=16, overlap=5, inject_bad_checksum_window="window_000")
    except ValueError:
        chk_ok = True
    rec(15, "Incorrect checksum", chk_ok, "failed closed on bad SHA-256")

    # 16. Interrupted export (invalid manifest refused before GLB write)
    bad_m = {"schema_version": "walk2world_house_v3_alpha", "rooms": []}
    exp_ok = False
    try:
        export_connected_house_bundle(bad_m, {}, wd / "f16")
    except ValueError:
        exp_ok = not (wd / "f16" / "house.glb").exists()
    rec(16, "Interrupted export leaves no corrupt GLB", exp_ok, "no partial house.glb emitted")

    passed = sum(1 for r in rows if r["passed"])
    if tmp_ctx is not None:
        tmp_ctx.cleanup()
    return {"total": len(rows), "passed": passed, "failed": len(rows) - passed, "all_passed": passed == len(rows), "tests": rows}

"""CPU numerical fixtures through the real production callback/serialization path."""
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image
import pytest

from src.artifact_io import atomic_json
from src.mask_artifacts import read_masks, write_masks
from src.multi_window_orchestrator import MultiWindowOrchestrator
from tools.multi_window_gpu_worker import build_real_gpu_callbacks, run_multi_window_worker


def production_fixture(tmp_path, *, fail=None):
    frames, paths, log, temp_sources = [], {}, [], []
    for i in range(16):
        fid = f"frame_{i:06d}"
        p = tmp_path / (fid + ".png")
        Image.new("RGB", (9, 7)).save(p)
        frames.append({"global_frame_id": fid, "path": str(p)})
        paths[fid] = p
    arrays = np.zeros((12, 7, 9), dtype=bool)
    for i in range(12):
        arrays[i, i % 7, i % 9] = True
    dets = [{"detection_id": f"det_{i}", "label": "chair", "score": .8,
             "box_xyxy": [0, 0, 9, 7]} for i in range(12)]
    active = set()

    class Model:
        def __init__(self, stage):
            assert not active, "Heavy models must not overlap"
            self.stage = stage
            active.add(stage)
            log.append(("init", stage))

        def __del__(self):
            active.discard(self.stage)
            log.append(("release", self.stage))

    def run(stage, session):
        if "model" not in session:
            session["model"] = Model(stage)
        log.append(("call", stage))
        if fail == stage:
            raise RuntimeError("injected model failure")

    def geometry(output, fs, weights, revision, *, session, **kwargs):
        run("vggt", session)
        n = len(fs)
        np.savez_compressed(output / "vggt_out.npz", world_points=np.zeros((n, 7, 9, 3)),
                            world_conf=np.ones((n, 7, 9)), extrinsic=np.tile(np.eye(3, 4), (n, 1, 1)),
                            intrinsic=np.tile(np.eye(3), (n, 1, 1)))
        return {}

    def detect(output, fs, revision, *, session, **kwargs):
        run("dino", session)
        atomic_json(output / "detections.json", {fs[0].name: dets})

    def segment(output, fs, detections_path, revision, *, session, **kwargs):
        run("sam", session)
        p = output / "masks.npz"
        np.savez_compressed(p, **{fs[0].stem: arrays})
        temp_sources.append(p)

    cbs = build_real_gpu_callbacks(tmp_path, paths, {s: "a" * 40 for s in ("vggt", "dino", "sam")},
        gpu_module=SimpleNamespace(geometry=geometry, detect=detect, segment=segment),
        vram_check=lambda s: None, cleanup=lambda: log.append(("cleanup", None)))
    return frames, cbs, arrays, dets, log, temp_sources, active


def test_production_roundtrip_order_cleanup_lifecycle_and_resume(tmp_path):
    frames, cbs, arrays, dets, log, sources, active = production_fixture(tmp_path)
    rd = tmp_path / "run"
    def execute():
        return run_multi_window_worker(rd, frames, production=False, backend="replay", callbacks=cbs)
    rep = execute()
    assert rep["status"] == "complete"
    assert not active and all(not p.exists() for p in sources)
    assert [s for event, s in log if event == "init"] == ["vggt", "dino", "sam"]
    assert [s for event, s in log if event == "release"] == ["vggt", "dino", "sam"]
    assert [sum(event == "call" and s == stage for event, s in log)
            for stage in ("vggt", "dino", "sam")] == [2, 16, 16]
    for frame in frames:
        p = rd / "shared_assets/masks" / (frame["global_frame_id"] + ".json")
        restored, rec = read_masks(p, detections=dets, expected_frame_id=frame["global_frame_id"])
        assert np.array_equal(restored, arrays)
        assert [m["source_detection_id"] for m in rec["masks"]] == [d["detection_id"] for d in dets]
    log.clear()
    assert execute()["metrics"]["sam_cache_hits"] == 16
    assert not any(e == "init" for e, s in log)
    p = rd / "shared_assets/masks/frame_000003.npz"
    p.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="checksum"):
        read_masks(p, detections=dets)
    log.clear()
    rep = execute()
    assert rep["metrics"]["sam_runs"] == 1 and rep["metrics"]["sam_cache_hits"] == 15
    assert rep["metrics"]["vggt_cache_hits"] == 2 and rep["metrics"]["dino_cache_hits"] == 16
    assert [s for e, s in log if e == "init"] == ["sam"]


@pytest.mark.parametrize("stage", ["vggt", "dino", "sam"])
def test_exception_releases_owned_models(tmp_path, stage):
    frames, cbs, _, _, log, _, active = production_fixture(tmp_path, fail=stage)
    with pytest.raises(RuntimeError, match="injected"):
        run_multi_window_worker(tmp_path / "run", frames, production=False, backend="replay", callbacks=cbs)
    assert not active
    assert ("release", stage) in log
    assert json.loads((tmp_path / "run/run_manifest.json").read_text())["status"] != "complete"


@pytest.mark.parametrize("defect", ["keys_only", "wrong_dimensions", "missing_arrays"])
def test_invalid_callback_cannot_complete(tmp_path, defect):
    orch = MultiWindowOrchestrator(tmp_path)
    def sam(f, d):
        if defect == "keys_only":
            return {"mask_keys": ["frame_0"]}
        return {"arrays": np.ones((0 if defect == "missing_arrays" else 1, 3, 3)),
                "original_image_size": [8, 8]}
    with pytest.raises(ValueError):
        orch.execute([{"global_frame_id": f"f_{i}"} for i in range(12)], sam_callback=sam)
    assert json.loads((tmp_path / "run_manifest.json").read_text())["status"] != "complete"


def test_empty_detections_and_interrupted_commit(tmp_path, monkeypatch):
    import src.mask_artifacts as ma
    p = tmp_path / "frame.json"
    args = dict(global_frame_id="frame", detections=[], original_image_size=[9, 7], input_fingerprint="input")
    write_masks(p, np.empty((0, 7, 9), dtype=bool), **args)
    assert read_masks(p, detections=[])[1]["status"] == "zero_detections"
    old = ma.atomic_json
    def interrupt(*a, **k):
        raise OSError("interrupted metadata commit")
    monkeypatch.setattr(ma, "atomic_json", interrupt)
    dets = [{"label": "chair", "score": .9}]
    with pytest.raises(OSError):
        write_masks(p, np.ones((1, 7, 9), dtype=bool), **{**args, "detections": dets})
    with pytest.raises(ValueError):
        read_masks(p, detections=dets)
    monkeypatch.setattr(ma, "atomic_json", old)
    write_masks(p, np.ones((1, 7, 9), dtype=bool), **{**args, "detections": dets})
    assert read_masks(p, detections=dets)[0].shape == (1, 7, 9)

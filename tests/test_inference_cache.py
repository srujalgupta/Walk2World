"""CPU contract checks. No network, torch, CUDA or model weights required."""
import json
from pathlib import Path
import sys
from contextlib import nullcontext
from types import SimpleNamespace

import numpy as np
from PIL import Image
import pytest

from src import gpu_inference as gpu
from src.artifact_io import atomic_json, file_digest
from src.inference_cache import run_stage
from src.opening_diagnostics import OpeningTrace
from src.pipeline_runner import run_project, verify_inference
from src.scene_reconstructor import normalize_label


def test_checkpoint_interruption_recovery_and_integrity(tmp_path):
    calls = []
    class Cuda:
        def synchronize(self): pass
        def reset_peak_memory_stats(self): pass
        def max_memory_allocated(self): return 21
        def max_memory_reserved(self): return 42
        def empty_cache(self): calls.append("cleanup")
    def fail(folder):
        atomic_json(folder/"a.json", [0])
        raise RuntimeError("interrupted")
    def succeed(folder):
        atomic_json(folder/"a.json", [1])
        return {"count": 1}
    identity = {"video": "a"}
    with pytest.raises(RuntimeError, match="interrupted"):
        run_stage(tmp_path, "sam", identity, fail, Cuda())
    assert not (tmp_path/"a.json").exists()
    assert json.loads((tmp_path/"sam_checkpoint.json").read_text())["status"] == "failed"
    result = run_stage(tmp_path, "sam", identity, succeed, Cuda())
    assert result["peak_cuda_reserved_bytes"] == 42
    assert run_stage(tmp_path, "sam", identity, fail) == result
    assert calls == ["cleanup", "cleanup"]
    with pytest.raises(ValueError, match="inputs changed"):
        run_stage(tmp_path, "sam", {"video": "b"}, succeed)
    atomic_json(tmp_path/"a.json", [])
    with pytest.raises(ValueError, match="Damaged"):
        run_stage(tmp_path, "sam", identity, succeed)


def test_worker_manifest_and_resume(tmp_path):
    # Exercise ingestion and saved-scene export with placeholder inference files.
    source = tmp_path/"job"
    manifest = json.loads(Path("schemas/sample_manifest.json").read_text())
    manifest.update(props=[], realistic_textures={"source": "fallback_synthesized"})
    atomic_json(source/"scene_manifest.json", manifest)
    selection = {"video_path": "test.mp4", "input_sha256": "a"*64,
                 "keyframes": [{"file": "frame_000.jpg"}]}
    atomic_json(source/"keyframes/keyframes_meta.json", selection)
    for name in ("pre_sam_decisions.json", "vggt_out.npz", "masks.npz", "pointcloud.ply",
                 "detections.json", "keyframes/frame_000.jpg"):
        (source/name).write_bytes(b"placeholder")
    inputs = {f.relative_to(source).as_posix():file_digest(f) for f in source.rglob("*")
              if f.is_file() and f.name != "scene_manifest.json"}
    record = {"artifacts": inputs.copy(), "models": {k:{"id":v,"revision":"b"*40} for k,v in gpu.MODELS.items()},
              "job": {"video_sha256":"a"*64, "revisions":{k:"b"*40 for k in [*gpu.MODELS,"vggt_code"]}}}
    with pytest.raises(ValueError, match="Finish inference"):
        run_project(source)
    atomic_json(source/"inference_manifest.json", record)
    scene, run = run_project(source)
    assert run_project(source, resume=run)[0] == scene
    assert json.loads((run/"run_manifest.json").read_text())["inference"] == record
    for name in ("pre_sam_decisions.json","keyframes/frame_000.jpg","pointcloud.ply"):
        with pytest.raises(ValueError, match="Stale"):
            verify_inference(record, selection, {**inputs, name:"changed"})
    with pytest.raises(ValueError, match="coverage"):
        verify_inference(record, dict(selection,keyframes=[]), inputs)
    with pytest.raises(ValueError, match="video"):
        verify_inference(record, dict(selection,input_sha256="other"), inputs)
    record["models"]["sam"]["revision"] = None
    with pytest.raises(ValueError, match="revision"):
        verify_inference(record, selection, inputs)
    del record["artifacts"]["keyframes/frame_000.jpg"]
    with pytest.raises(ValueError, match="Incomplete"):
        verify_inference(record, selection, inputs)


def test_mock_detector_and_masks(monkeypatch, tmp_path):
    class Tensor(np.ndarray):
        def cpu(self): return self
        def numpy(self): return np.asarray(self)
        def argmax(self, dim): return np.asarray(self).argmax(axis=dim).view(Tensor)
    def tensor(data):
        return np.asarray(data).view(Tensor)
    class Inputs(dict):
        input_ids = None
        def to(self, device): return self
    class Processor:
        @classmethod
        def from_pretrained(cls, name, **kwargs):
            assert kwargs["local_files_only"] and kwargs["revision"] == "test"
            return cls()
        def __call__(self, **kwargs):
            return Inputs(original_sizes=[(32,32)])
        def post_process_grounded_object_detection(self, out, ids, threshold, **kwargs):
            return [{"text_labels":["doorway","mirror","window","window"],
                     "scores":tensor([.7,.8,.6,.5]),
                     "boxes":tensor([[1,1,9,9],[0,0,10,10],[16,16,30,30],[18,18,29,29]])}]
        def post_process_masks(self, masks, sizes):
            return [masks]
    class Model(Processor):
        def to(self, device): return self
        def eval(self): return self
        def __call__(self, **kwargs):
            masks = np.zeros((2,2,32,32))
            masks[:,1,10:12] = 1
            return SimpleNamespace(pred_masks=tensor(masks),iou_scores=tensor([[[0,1],[1,0]]]))
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(no_grad=nullcontext))
    monkeypatch.setitem(sys.modules, "transformers", SimpleNamespace(
        AutoProcessor=Processor, AutoModelForZeroShotObjectDetection=Model,
        Sam2Processor=Processor, Sam2Model=Model))
    frame = tmp_path/"keyframes/frame_000.jpg"
    frame.parent.mkdir()
    Image.new("RGB", (32,32)).save(frame)
    assert gpu.detect(tmp_path,[frame],"test") == {"raw_candidates":12,"selected":2}
    path = tmp_path/"detections.json"
    gpu.segment(tmp_path,[frame],path,"test")
    with np.load(tmp_path/"masks.npz") as masks:
        assert masks[frame.stem].sum(axis=(1,2)).tolist() == [64,0]
    trace = OpeningTrace()
    trace.register(frame.name,json.loads(path.read_text())[frame.name],normalize_label)
    trace.write(tmp_path,tmp_path)
    rows = json.loads((tmp_path/"opening_candidates.json").read_text())
    assert {r["reason"] for r in rows if r["stage"]=="pre_sam"} == {"mirror","nested_window"}
    assert all("raw_id" in r for r in rows)


def test_notebook_python_cells_compile():
    notebook = json.loads(Path("notebooks/Walk2World_Phase0.ipynb").read_text(encoding="utf-8"))
    for i,cell in enumerate(notebook["cells"]):
        if cell["cell_type"]=="code":
            compile("".join(cell["source"]),f"cell-{i}","exec")

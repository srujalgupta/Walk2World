import json

import cv2
import numpy as np
import pytest
from types import SimpleNamespace

from src.capture_motion import advice, compare, describe
from src.preflight_check import check_video_quality, extract_sharp_keyframes


def test_sequence_uses_the_next_view_to_avoid_losing_overlap(monkeypatch):
    from src import capture_motion

    def candidate(index, richness):
        return {"features": SimpleNamespace(index=index, tiny=np.full((4,4), index*25, np.uint8)),
                "frame_idx": index, "brightness": 100, "richness": richness}

    def compare_pair(left, right):
        link = (left.index, right.index)
        return {"repeat": False, "overlap": 0 if link == (1,3) else .2, "displacement": .05}

    monkeypatch.setattr(capture_motion, "compare", compare_pair)
    selected, rejected = capture_motion.best_sequence([
        [candidate(0,100)], [candidate(1,100),candidate(2,80)], [candidate(3,100)]])
    assert [c["frame_idx"] for c in selected] == [0,2,3]
    assert rejected == 0


def test_repeat_translation_and_low_detail_are_distinguishable():
    frame = np.random.default_rng(42).integers(0, 255, (240, 320, 3), dtype=np.uint8)
    a = describe(frame)
    same = compare(a,a)
    assert same["repeat"]
    shifted = compare(a,describe(np.roll(frame, 18, axis=1)))
    assert not shifted["repeat"]
    assert shifted["overlap"] > .1
    assert shifted["displacement"] == pytest.approx(18/400, abs=.005)
    blank = compare(a,describe(np.zeros_like(frame)))
    assert blank["matches"] == 0 and blank["displacement"] is None
    assert advice([blank])[0]["weak_overlap_pairs"] == 1
    assert "feature overlap" in advice([blank])[1][0]


def test_stationary_capture_and_adaptive_cache_protection(tmp_path):
    path = tmp_path / "still.avi"
    writer = cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*"MJPG"),10.,(320,240))
    assert writer.isOpened()
    frame = np.random.default_rng(4).integers(40,200,(240,320,3),np.uint8)
    for _ in range(90):
        writer.write(frame)
    writer.release()
    quality = check_video_quality(path, sample_count=10)
    assert quality["stats"]["motion"]["repeated_pairs"] == 9
    assert any("repeat" in w for w in quality["warnings"])
    out = tmp_path / "adaptive"
    paths = extract_sharp_keyframes(path,out,preset="light",max_side=150,candidates_per_bin=2)
    assert len(paths) == 1
    assert max(cv2.imread(str(paths[0])).shape) == 150
    meta = json.loads((out / "keyframes_meta.json").read_text())
    assert meta["selection_configuration"]["num_keyframes"] == 8
    assert meta["rejected_repeat_probes"] == 14
    assert any("Recapture" in w for w in meta["warnings"])
    before = paths[0].read_bytes()
    with pytest.raises(FileExistsError):
        extract_sharp_keyframes(path,out,preset="light")
    assert paths[0].read_bytes() == before
    with pytest.raises(ValueError):
        extract_sharp_keyframes(path,out,preset="unknown")


def test_hybrid_keeps_sharp_candidates_and_ignores_unknown_evidence():
    from src.capture_motion import best_sequence
    from scripts.frame_evidence import coverage
    sharp = dict(frame_idx=0, brightness=100, sharpness=100, richness=90)
    soft = dict(frame_idx=1, brightness=100, sharpness=72, richness=100)
    assert best_sequence([[sharp,soft]],hybrid=True)[0][0]["frame_idx"] == 0
    raw = [{"source_index":4,"labels":["door"],"exact_jpeg":False,"has_detections_record":True}]
    assert coverage([4],raw)["door"] is None
    raw[0]["exact_jpeg"] = True
    assert coverage([4],raw)["door"] == 1

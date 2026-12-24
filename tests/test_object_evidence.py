"""Source evidence must survive semantic clustering without changing dimensions."""
import json
import numpy as np
from src.scene_reconstructor import LiftedDetection, _extract_props


def observation(frame, label, score, points):
    return LiftedDetection(f'frame_{frame:03d}.jpg', frame, 2, label, label, score,
                           (0,0,100,100), (100,100), points, points)


def test_merged_observations_preserve_categories_and_finite_extents():
    rng=np.random.default_rng(23)
    points=rng.uniform([0,0,0],[1,1.8,.5],size=(500,3))
    detections=[observation(0,'wardrobe',.8,points),observation(1,'cabinet',.6,points)]
    props=_extract_props(detections,np.zeros((2,3)),None,None)
    assert len(props)==1
    evidence=props[0]['reconstruction_evidence']
    assert [r['id'] for r in evidence['observations']]==['frame_000:2','frame_001:2']
    assert evidence['category_scores']=={'wardrobe':.8,'cabinet':.6}
    assert evidence['supporting_frames']==[0,1]
    assert evidence['review_status']=='unreviewed'
    assert evidence['physically_measured'] is False
    assert len(evidence['observed_extent_m'])==3
    json.dumps(evidence,allow_nan=False)


def test_minimum_dimensions_do_not_replace_observed_extent():
    rng=np.random.default_rng(24)
    points=rng.uniform([0,0,0],[1,.5,.15],size=(500,3))
    prop=_extract_props([observation(0,'bed',.8,points)],np.zeros((1,3)),None,None)[0]
    evidence=prop['reconstruction_evidence']
    assert evidence['observed_extent_m'][2]<.2
    assert evidence['provisional_size_whd_m'][2]==.65
    assert prop['size_whd'][2]==.65

import numpy as np
import pytest
from src.opening_evidence import storage_conflicts


def storage(**kwargs):
    return dict(id='Storage', category='wardrobe', center_xyz=[0,1,0],
                size_whd=[2,2,.4], yaw_deg=90, confidence=.9, _supporting_frames=3, **kwargs)


def test_storage_uses_yaw_height_and_point_containment():
    p=storage()
    points=np.tile([0,1,.8], (100,1))
    assert storage_conflicts(points,.5,[p])[0]['decision']=='reject'
    assert storage_conflicts(np.tile([.8,1,0],(100,1)),.5,[p]) == []
    assert storage_conflicts(points+[0,3,0],.5,[p]) == []
    contaminated=np.vstack([points[:40],np.tile([4,1,0],(60,1))])
    assert storage_conflicts(contaminated,.5,[p]) == []


@pytest.mark.parametrize('confidence,frames',[(.4,3),(.9,1),(.65,4)])
def test_weak_or_single_frame_storage_requires_review(confidence,frames):
    p=storage();p.update(confidence=confidence,_supporting_frames=frames)
    row=storage_conflicts(np.tile([0,1,0],(100,1)),.65,[p])[0]
    assert row['decision']=='review'
    assert row['supporting_frames']==frames


def test_calibration_exclusion_records_anchor_and_preserves_manual_override():
    from src.scene_reconstructor import LiftedDetection, calibrate_metric_scale
    rng=np.random.default_rng(83)
    points=rng.uniform([0,0,0],[.5,.65,.04],size=(600,3))
    d=LiftedDetection('frame_000.jpg',0,0,'door','door',.8,(0,0,640,480),(480,640),points,points)
    world=np.ones((1,8,8,3));cam=np.array([[0,.45,0]])
    diagnostics={}
    scale,_,source=calibrate_metric_scale([d],world,None,cam,np.eye(3),0,'pad',diagnostics=diagnostics)
    assert source.startswith('door_height')
    assert diagnostics['door_candidates'][0]['candidate_id']=='frame_000:0'
    excluded={}
    _,_,source=calibrate_metric_scale([d],world,None,cam,np.eye(3),0,'pad',
                                     excluded_door_ids={'frame_000:0'},diagnostics=excluded)
    assert source=='camera_eye_height_1.55m'
    assert excluded['excluded_door_ids']==['frame_000:0']
    assert excluded['door_candidates']==[]
    scale,_,source=calibrate_metric_scale([d],world,None,cam,np.eye(3),0,'pad',manual_scale=2,
                                        excluded_door_ids={'frame_000:0'})
    assert (scale,source)==(2,'manual_scale')

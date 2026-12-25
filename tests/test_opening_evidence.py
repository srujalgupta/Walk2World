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


def observed_storage(bounds):
    p = storage()
    p['yaw_deg'] = 0
    p['reconstruction_evidence'] = {
        'scope': 'source_cluster_before_final_fit',
        'coordinate_space': 'aligned_metric_before_room_resize',
        'part_bounds_m': bounds,
    }
    return p


def test_padded_depth_cannot_establish_observed_storage_containment():
    p = observed_storage([[-1, 0, -.01], [1, 2, .01]])
    points = np.tile([0, 1, .15], (100, 1))
    row = storage_conflicts(points, .5, [p], use_observed_bounds=True)[0]
    assert row['contained_fraction'] == 1
    assert row['observed_contained_fraction'] == 0
    assert row['decision'] == 'review'
    assert row['decision_basis'] == 'provisional_without_observed_support'
    # Explicit opt-in prevents comparing pre-fit evidence to final scene points.
    assert storage_conflicts(points, .5, [p])[0]['decision'] == 'reject'


def test_observed_storage_support_still_requires_confidence_and_consensus():
    p = observed_storage([[-1, 0, -.2], [1, 2, .2]])
    points = np.tile([0, 1, .15], (100, 1))
    row = storage_conflicts(points, .5, [p], use_observed_bounds=True)[0]
    assert row['decision'] == 'reject'
    assert row['observed_contained_fraction'] == 1
    p['_supporting_frames'] = 1
    assert storage_conflicts(points, .5, [p], use_observed_bounds=True)[0]['decision'] == 'review'


@pytest.mark.parametrize('bounds', [None, [[0, 0, 0]], [[1, 0, 0], [0, 1, 1]],
                                   [[0, 0, 0], [1, float('nan'), 1]]])
def test_malformed_observed_bounds_cannot_reject_opening(bounds):
    row = storage_conflicts(np.tile([0, 1, 0], (100, 1)), .5,
                            [observed_storage(bounds)], use_observed_bounds=True)[0]
    assert row['observed_bounds_status'] == 'incompatible'
    assert row['decision'] == 'review'


def test_observed_bounds_require_matching_coordinate_space():
    p = observed_storage([[-1, 0, -.2], [1, 2, .2]])
    p['reconstruction_evidence']['coordinate_space'] = 'final_scene'
    assert storage_conflicts(np.tile([0, 1, 0], (100, 1)), .5, [p],
                             use_observed_bounds=True)[0]['decision'] == 'review'


def test_legacy_storage_evidence_remains_compatible():
    row = storage_conflicts(np.tile([0, 1, 0], (100, 1)), .5, [storage()],
                            use_observed_bounds=True)[0]
    assert row['observed_bounds_status'] == 'absent'
    assert row['decision'] == 'reject'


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

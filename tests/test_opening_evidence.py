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


def test_flat_door_duplicate_guard_requires_thin_depth_and_unanimous_frames():
    from src.opening_evidence import is_flat_door_duplicate_storage, storage_conflicts
    points = np.array([[0.0, 1.0, 0.0], [0.2, 1.5, 0.02], [-0.2, 0.8, -0.02]])
    flat_dup = {
        'id': 'Wardrobe_Flat', 'category': 'wardrobe', 'center_xyz': [0, 1, 0],
        'size_whd': [0.85, 2.0, 0.45], 'yaw_deg': 0, 'elevation_m': 0,
        'confidence': 0.42, '_supporting_frames': 2,
        'reconstruction_evidence': {
            'coordinate_space': 'aligned_metric_before_room_resize',
            'scope': 'source_cluster_before_final_fit',
            'part_bounds_m': [[-0.4, 0.2, -0.035], [0.45, 2.0, 0.035]],  # 7 cm flat
            'observations': [
                {'frame_index': 0, 'dominant_door_overlap': True},
                {'frame_index': 1, 'dominant_door_overlap': True},
            ],
        },
    }
    assert is_flat_door_duplicate_storage(flat_dup)
    legacy_c = storage_conflicts(points, 0.46, [flat_dup], use_observed_bounds=True)
    assert legacy_c[0]['decision'] == 'review'
    guarded_c = storage_conflicts(points, 0.46, [flat_dup], use_observed_bounds=True,
                                  allow_flat_door_duplicate=True)
    assert guarded_c[0]['decision'] == 'door_dominant_duplicate'
    assert guarded_c[0]['decision_basis'] == 'flat_door_duplicate_review'

    deep_ward = dict(flat_dup, reconstruction_evidence=dict(
        flat_dup['reconstruction_evidence'],
        part_bounds_m=[[-0.4, 0.2, -0.20], [0.45, 2.0, 0.20]],
    ))
    assert not is_flat_door_duplicate_storage(deep_ward)
    assert storage_conflicts(points, 0.46, [deep_ward], use_observed_bounds=True,
                             allow_flat_door_duplicate=True)[0]['decision'] == 'review'

    mixed = dict(flat_dup, reconstruction_evidence=dict(
        flat_dup['reconstruction_evidence'],
        observations=[
            {'frame_index': 0, 'dominant_door_overlap': True},
            {'frame_index': 1, 'dominant_door_overlap': False},
        ],
    ))
    assert not is_flat_door_duplicate_storage(mixed)

    single = dict(flat_dup, reconstruction_evidence=dict(
        flat_dup['reconstruction_evidence'],
        observations=[{'frame_index': 0, 'dominant_door_overlap': True}],
    ))
    assert not is_flat_door_duplicate_storage(single)


def test_curtained_window_hints_surface_multiview_wall_curtains_only():
    from dataclasses import dataclass
    from src.opening_evidence import curtained_window_hints

    @dataclass
    class _Det:
        frame_name: str
        frame_idx: int
        det_idx: int
        raw_label: str
        label: str
        score: float
        points_aligned: np.ndarray

    pts = np.column_stack([
        np.full(250, 1.48),
        np.linspace(0.9, 1.9, 250),
        np.linspace(-3.5, -2.8, 250),
    ])
    low_sheet = np.column_stack([
        np.full(250, 0.2),
        np.linspace(0.2, 0.8, 250),
        np.linspace(-3.5, -2.8, 250),
    ])
    walls = [{'id': 'Wall_East', 'start_xz': [1.5, -5.0], 'end_xz': [1.5, 0.0]}]
    dets = [
        _Det('frame_009.jpg', 9, 0, 'curtain', 'curtain', 0.57, pts),
        _Det('frame_010.jpg', 10, 1, 'curtain', 'curtain', 0.54, pts),
        _Det('frame_010.jpg', 10, 15, 'window', 'window', 0.31, pts[:150]),
        _Det('frame_007.jpg', 7, 11, 'curtain', 'curtain', 0.45, low_sheet),
        _Det('frame_008.jpg', 8, 10, 'curtain', 'curtain', 0.45, low_sheet),
    ]
    hints = curtained_window_hints(dets, walls)
    assert len(hints) == 1
    assert hints[0]['wall_id'] == 'Wall_East'
    assert hints[0]['status'] == 'manual_review_only'
    assert hints[0]['nearby_window_candidates'] == ['frame_010:15']
    assert hints[0]['supporting_frames'] == [9, 10]

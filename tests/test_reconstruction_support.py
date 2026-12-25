import json
from pathlib import Path

import pytest

from src.validation.quality import assess
from src.validation.reconstruction_support import camera_floor_coverage


SQUARE = [[0, 0], [2, 0], [2, 2], [0, 2]]


def coverage(cameras, polygon=SQUARE):
    return camera_floor_coverage({'fitted_polygon': polygon, 'camera_centers_m': cameras})


def test_camera_tolerance_and_retraced_path_are_measured_separately():
    result = coverage([[1, 1.6, 1], [3, 1.6, 1], [1, 1.6, 1]])
    assert result['outside_frame_indices'] == [1]
    assert result['frames'][1]['distance_to_floor_m'] == 1
    assert result['interpolated_path_m'] == 4
    assert result['interpolated_path_outside_m'] == pytest.approx(1.96)
    assert coverage([[2.019, 1.6, 1]])['outside_frame_indices'] == []
    assert coverage([[2.021, 1.6, 1]])['outside_frame_indices'] == [0]


def test_concave_floor_can_exclude_path_with_both_endpoints_inside():
    polygon = [[0, 0], [3, 0], [3, 1], [1, 1], [1, 3], [0, 3]]
    result = coverage([[.5, 1.6, 2.5], [2.5, 1.6, .5]], polygon)
    assert result['outside_frame_indices'] == []
    assert result['interpolated_path_outside_m'] > 1


def test_single_or_repeated_pose_has_no_invented_path():
    for cameras in ([[1, 1.6, 1]], [[1, 1.6, 1], [1, 1.6, 1]]):
        result = coverage(cameras)
        assert result['interpolated_path_m'] == 0
        assert result['interpolated_path_outside_fraction'] is None


@pytest.mark.parametrize('data', [None, {}, {'fitted_polygon': SQUARE, 'camera_centers_m': []},
    {'fitted_polygon': SQUARE, 'camera_centers_m': [[0, float('nan'), 0]]},
    {'fitted_polygon': [[0, 0], [2, 2], [2, 0], [0, 2]], 'camera_centers_m': [[0, 1, 0]]}])
def test_unavailable_geometry_is_not_reported_as_zero_disagreement(data):
    result = camera_floor_coverage(data)
    assert result['status'] == 'unavailable'
    assert 'outside_frame_indices' not in result


def test_quality_uses_source_floor_not_final_manifest_coordinates(tmp_path):
    manifest = json.loads(Path('schemas/sample_manifest.json').read_text())
    manifest['modes'] = {}
    # This source coordinate frame is deliberately far from the final floor.
    source = {'fitted_polygon': [[100, 100], [102, 100], [102, 102], [100, 102]],
              'camera_centers_m': [[101, 1.6, 101], [103, 1.6, 101]]}
    (tmp_path/'opening_diagnostics.json').write_text(json.dumps(source))
    report = assess(manifest, tmp_path)
    result = report['structure']['camera_floor_coverage']
    assert result['outside_frame_indices'] == [1]
    assert report['diagnostic_version'] == '2.3'
    assert any(row['code'] == 'camera_floor_disagreement' for row in report['warnings'])
    assert not report['critical_errors']
    (tmp_path/'opening_diagnostics.json').write_text('invalid json')
    assert any(row['code'] == 'camera_coverage_unavailable' for row in assess(manifest, tmp_path)['warnings'])
    (tmp_path/'opening_diagnostics.json').unlink()
    assert assess(manifest, tmp_path)['structure']['camera_floor_coverage'] is None

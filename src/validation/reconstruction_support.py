"""Consistency checks within the reconstruction's pre-resize coordinate space."""
import numpy as np
from shapely.geometry import LineString, Point, Polygon

from src.geometry_tolerances import FLOOR_CONTAINMENT_DISTANCE_M


def camera_floor_coverage(diagnostics):
    """Compare recorded cameras with the recorded fit, never the final scene floor.

    Connecting consecutive poses is interpolation, not measured travel. Camera
    drift and capture outside the room can cause real disagreements with the fit.
    This reports evidence for review and does not choose or repair a perimeter.
    """
    base = {'coordinate_space': 'aligned_metric_before_room_resize',
            'floor_source': 'opening_diagnostics.fitted_polygon',
            'tolerance_m': FLOOR_CONTAINMENT_DISTANCE_M}
    if not isinstance(diagnostics, dict):
        return dict(base, status='unavailable', reason='invalid_diagnostics')
    if 'fitted_polygon' not in diagnostics or 'camera_centers_m' not in diagnostics:
        return dict(base, status='unavailable', reason='missing_source_geometry')
    try:
        coords = np.asarray(diagnostics['fitted_polygon'], dtype=float)
        cameras = np.asarray(diagnostics['camera_centers_m'], dtype=float)
    except (ValueError, TypeError):
        return dict(base, status='unavailable', reason='invalid_source_geometry')
    if (coords.ndim != 2 or coords.shape[1] != 2 or len(coords) < 3
            or cameras.ndim != 2 or cameras.shape[1] != 3 or len(cameras) == 0
            or not np.isfinite(coords).all() or not np.isfinite(cameras).all()):
        return dict(base, status='unavailable', reason='invalid_source_geometry')
    floor = Polygon(coords)
    if not floor.is_valid or floor.is_empty or floor.area <= 0:
        return dict(base, status='unavailable', reason='invalid_source_polygon')
    allowed = floor.buffer(FLOOR_CONTAINMENT_DISTANCE_M)
    xz = cameras[:, [0, 2]]
    frames = []
    for index, position in enumerate(xz):
        point = Point(position)
        frames.append({'frame_index': index, 'xz_m': position.tolist(),
                       'outside': not allowed.covers(point),
                       'distance_to_floor_m': float(floor.distance(point))})
    # Sum each segment separately: geometry union would lose retraced travel.
    total, outside = 0.0, 0.0
    for start, end in zip(xz[:-1], xz[1:]):
        if np.array_equal(start, end):
            continue
        segment = LineString([start, end])
        total += segment.length
        outside += segment.difference(allowed).length
    return dict(base, status='available', frames=frames, camera_count=len(frames),
                outside_frame_indices=[row['frame_index'] for row in frames if row['outside']],
                fitted_area_m2=float(floor.area),
                interpolated_path_m=float(total), interpolated_path_outside_m=float(outside),
                interpolated_path_outside_fraction=float(outside / total) if total > 0 else None)

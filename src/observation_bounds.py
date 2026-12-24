"""Opt-in empirical bounds with equal mass per source frame, not per pixel."""
import numpy as np


def equal_frame_bounds(groups, percentiles=(5, 95)):
    """Exact weighted empirical quantiles; inputs are metric Nx3 point arrays.

    Each dictionary key is a frame; multiple detections from that frame should
    be combined by the caller. More pixels in one frame cannot increase its mass.
    This addresses sampling density, not pose error or semantic contamination.
    """
    if not groups:
        raise ValueError('At least one frame is required')
    arrays = [np.asarray(points, dtype=float) for points in groups.values()]
    if any(a.ndim != 2 or a.shape[1] != 3 or not len(a) or not np.isfinite(a).all() for a in arrays):
        raise ValueError('Frame points must be nonempty finite Nx3 arrays')
    q = np.asarray(percentiles, dtype=float)
    if q.shape != (2,) or not np.isfinite(q).all() or not 0 <= q[0] < q[1] <= 100:
        raise ValueError('Two ordered percentiles in [0,100] are required')
    points = np.vstack(arrays)
    weights = np.concatenate([np.full(len(a), 1.0 / len(a)) for a in arrays])
    bounds = np.empty((2,3))
    for axis in range(3):
        order = np.argsort(points[:,axis], kind='stable')
        cumulative = np.cumsum(weights[order])
        indices = np.searchsorted(cumulative, q / 100 * cumulative[-1], side='left')
        bounds[:,axis] = points[order[np.minimum(indices,len(order)-1)],axis]
    return bounds

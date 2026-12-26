"""Metric tolerances for diagnostic geometry, distinct from player clearance."""
FLOOR_CONTAINMENT_DISTANCE_M = .02
WALL_GAP_NOISE_LENGTH_M = 1e-6


def footprint_outside_floor(floor, footprint):
    """True beyond the shared 2 cm distance allowance; not an area threshold."""
    return not floor.buffer(FLOOR_CONTAINMENT_DISTANCE_M).covers(footprint)


def box_iou_xyxy(box_a, box_b) -> float:
    """Compute exact 2D axis-aligned IoU for ``(x0, y0, x1, y1)`` boxes.

    Single canonical helper shared across opening classification, semantic
    validation, opening evidence, and multi-view reprojection. Handles
    zero-area or inverted boxes safely by returning ``0.0``.
    """
    ax0, ay0, ax1, ay1 = (float(v) for v in box_a)
    bx0, by0, bx1, by1 = (float(v) for v in box_b)
    if ax1 <= ax0 or ay1 <= ay0 or bx1 <= bx0 or by1 <= by0:
        return 0.0
    iw = max(0.0, min(ax1, bx1) - max(ax0, bx0))
    ih = max(0.0, min(ay1, by1) - max(ay0, by0))
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    aa = (ax1 - ax0) * (ay1 - ay0)
    ab = (bx1 - bx0) * (by1 - by0)
    denom = aa + ab - inter
    return float(inter / denom) if denom > 0.0 else 0.0

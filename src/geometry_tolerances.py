"""Metric tolerances for diagnostic geometry, distinct from player clearance."""
FLOOR_CONTAINMENT_DISTANCE_M = .02
WALL_GAP_NOISE_LENGTH_M = 1e-6


def footprint_outside_floor(floor, footprint):
    """True beyond the shared 2 cm distance allowance; not an area threshold."""
    return not floor.buffer(FLOOR_CONTAINMENT_DISTANCE_M).covers(footprint)

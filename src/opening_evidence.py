"""Conservative storage conflicts for observed openings, in metric coordinates."""
import numpy as np

STORAGE = {'cabinet', 'wardrobe', 'bookshelf', 'refrigerator', 'appliance'}


def _observed_support(points, prop, margin_m):
    """Inspect pre-fit metric evidence; never reinterpret it as final scene bounds."""
    evidence = prop.get('reconstruction_evidence')
    if evidence is None:
        return {'observed_bounds_status': 'absent', 'observed_contained_fraction': None}
    unavailable = {'observed_bounds_status': 'incompatible', 'observed_contained_fraction': None}
    if not isinstance(evidence, dict):
        return unavailable
    if (evidence.get('coordinate_space') != 'aligned_metric_before_room_resize'
            or evidence.get('scope') != 'source_cluster_before_final_fit'):
        return unavailable
    try:
        bounds = np.asarray(evidence.get('part_bounds_m'), dtype=float)
    except (ValueError, TypeError):
        return unavailable
    if (bounds.shape != (2, 3) or not np.isfinite(bounds).all()
            or np.any(bounds[1] < bounds[0])):
        return unavailable
    inside = np.all((points >= bounds[0]-margin_m) & (points <= bounds[1]+margin_m), axis=1)
    return {'observed_bounds_status': 'available',
            'observed_contained_fraction': float(np.mean(inside)),
            'observed_bounds_m': bounds.tolist(),
            'observed_extent_m': (bounds[1]-bounds[0]).tolist()}


def storage_conflicts(points, score, props, margin_m=.04, *, use_observed_bounds=False):
    """Return measured conflicts; weak furniture evidence cannot reject a door.

    Coordinates use +Y up, bottom elevation, and the exporter yaw convention.
    The small distance margin covers quantization, not an expanded doorway box.
    Ambiguous conflicts require review rather than an automatic wall opening.
    Enable observed bounds only for points and props before final fit/room resize.
    A dimensional prior cannot establish observed storage containment. Legacy
    props without evidence retain the earlier confidence/consensus behavior.
    """
    points = np.asarray(points)
    records = []
    for p in props:
        if p['category'] not in STORAGE:
            continue
        x, _, z = p['center_xyz']
        w, h, d = p['size_whd']
        yaw = np.radians(p.get('yaw_deg', 0))
        delta = points[:, [0, 2]] - [x, z]
        local_x = delta[:, 0]*np.cos(yaw) - delta[:, 1]*np.sin(yaw)
        local_z = delta[:, 0]*np.sin(yaw) + delta[:, 1]*np.cos(yaw)
        horizontal = (abs(local_x) <= w/2+margin_m) & (abs(local_z) <= d/2+margin_m)
        bottom = p.get('elevation_m', 0)
        vertical = (points[:, 1] >= bottom-margin_m) & (points[:, 1] <= bottom+h+margin_m)
        fraction = float(np.mean(horizontal & vertical))
        if fraction < .5:
            continue
        confidence = float(p.get('confidence', 0))
        frames = int(p.get('_supporting_frames', 0))
        reliable = fraction >= .8 and confidence >= max(.55, score+.08) and frames >= 2
        observed = (_observed_support(points, p, margin_m) if use_observed_bounds else
                    {'observed_bounds_status': 'not_requested', 'observed_contained_fraction': None})
        basis = 'provisional_volume_only'
        if observed['observed_bounds_status'] == 'available':
            supported = observed['observed_contained_fraction'] >= .8
            reliable = reliable and supported
            basis = 'observed_and_provisional' if supported else 'provisional_without_observed_support'
        elif observed['observed_bounds_status'] == 'incompatible':
            reliable = False
            basis = 'incompatible_observed_bounds'
        records.append(dict(entity_id=p['id'], contained_fraction=fraction,
                            storage_confidence=confidence, supporting_frames=frames,
                            decision_basis=basis, **observed,
                            decision='reject' if reliable else 'review'))
    return records

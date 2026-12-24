"""Conservative storage conflicts for observed openings, in metric coordinates."""
import numpy as np

STORAGE = {'cabinet', 'wardrobe', 'bookshelf', 'refrigerator', 'appliance'}


def storage_conflicts(points, score, props, margin_m=.04):
    """Return measured conflicts; weak furniture evidence cannot reject a door.

    Coordinates use +Y up, bottom elevation, and the exporter yaw convention.
    The small distance margin covers quantization, not an expanded doorway box.
    Ambiguous conflicts require review rather than an automatic wall opening.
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
        records.append(dict(entity_id=p['id'], contained_fraction=fraction,
                            storage_confidence=confidence, supporting_frames=frames,
                            decision='reject' if reliable else 'review'))
    return records

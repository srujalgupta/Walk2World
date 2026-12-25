"""Conservative storage conflicts for observed openings, in metric coordinates."""
import math
import numpy as np

STORAGE = {'cabinet', 'wardrobe', 'bookshelf', 'refrigerator', 'appliance'}
FLAT_DOOR_MAX_DEPTH_M = 0.14


def _box_iou_xyxy(box_a, box_b):
    ax1, ay1, ax2, ay2 = [float(v) for v in box_a]
    bx1, by1, bx2, by2 = [float(v) for v in box_b]
    iw = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    ih = max(0.0, min(ay2, by2) - max(ay1, by1))
    inter = iw * ih
    aa = max(1e-6, (ax2 - ax1) * (ay2 - ay1))
    ab = max(1e-6, (bx2 - bx1) * (by2 - by1))
    return inter / max(1e-6, aa + ab - inter)


def is_flat_door_duplicate_storage(prop, *, max_depth_m=FLAT_DOOR_MAX_DEPTH_M, min_frames=2):
    """Return True only when a storage cluster is both flat and unanimously door-dominated.

    This protects real wardrobes/cabinets (deep >= 14 cm, or where storage wins in
    even a single view) while recognizing flat door leaves double-labeled as storage.
    """
    evidence = prop.get('reconstruction_evidence')
    if not isinstance(evidence, dict):
        return False
    if (evidence.get('coordinate_space') != 'aligned_metric_before_room_resize'
            or evidence.get('scope') != 'source_cluster_before_final_fit'):
        return False
    try:
        bounds = np.asarray(evidence.get('part_bounds_m'), dtype=float)
    except (ValueError, TypeError):
        return False
    if bounds.shape != (2, 3) or not np.isfinite(bounds).all() or np.any(bounds[1] < bounds[0]):
        return False
    ext = bounds[1] - bounds[0]
    min_horiz = float(min(ext[0], ext[2]))
    if min_horiz >= max_depth_m:
        return False
    observations = evidence.get('observations')
    if not isinstance(observations, list) or not observations:
        return False
    frames = {o.get('frame_index') for o in observations if isinstance(o, dict) and o.get('frame_index') is not None}
    if len(frames) < min_frames:
        return False
    return all(isinstance(o, dict) and bool(o.get('dominant_door_overlap')) for o in observations)


def curtained_window_hints(lifted_detections, walls_cfg, *, min_score=0.38, min_frames=2, max_wall_dist_m=0.65):
    """Surface read-only review hints for curtained/occluded windows near walls.

    Never punches automatic wall holes; preserves uncertainty for human review.
    """
    clusters = []
    for det in lifted_detections:
        raw = str(getattr(det, 'raw_label', '')).lower()
        if not any(tok in raw for tok in ('curtain', 'blinds', 'drape')):
            continue
        if float(getattr(det, 'score', 0.0)) < min_score or len(getattr(det, 'points_aligned', ())) < 200:
            continue
        pts = np.asarray(det.points_aligned, dtype=float)
        med = np.median(pts, axis=0)
        p10 = np.percentile(pts, 10, axis=0)
        p90 = np.percentile(pts, 90, axis=0)
        # Skip low floor-level false curtain detections (e.g. bedsheets/clothing)
        if float(p90[1]) < 1.25:
            continue
        merged = False
        for cl in clusters:
            if math.hypot(float(med[0]) - float(cl['med'][0]), float(med[2]) - float(cl['med'][2])) <= 0.70:
                cl['pts'].append(pts)
                cl['frames'].add(int(det.frame_idx))
                cl['ids'].append(f"{str(det.frame_name).rsplit('.', 1)[0]}:{det.det_idx}")
                cl['max_score'] = max(cl['max_score'], float(det.score))
                cl['med'] = np.median(np.vstack(cl['pts']), axis=0)
                merged = True
                break
        if not merged:
            clusters.append({
                'pts': [pts], 'frames': {int(det.frame_idx)},
                'ids': [f"{str(det.frame_name).rsplit('.', 1)[0]}:{det.det_idx}"],
                'max_score': float(det.score), 'med': med,
            })

    sliver_windows = []
    for det in lifted_detections:
        if getattr(det, 'label', None) == 'window' and len(getattr(det, 'points_aligned', ())) >= 100:
            sliver_windows.append((
                f"{str(det.frame_name).rsplit('.', 1)[0]}:{det.det_idx}",
                np.median(np.asarray(det.points_aligned, dtype=float), axis=0),
            ))

    hints = []
    for cl in clusters:
        if len(cl['frames']) < min_frames:
            continue
        med = cl['med']
        best_wall, best_dist = None, float('inf')
        for w in walls_cfg:
            wx0, wz0 = w['start_xz']
            wx1, wz1 = w['end_xz']
            dx, dz = wx1 - wx0, wz1 - wz0
            wlen = math.hypot(dx, dz)
            if wlen < 1e-4:
                continue
            ux, uz = dx / wlen, dz / wlen
            nx, nz = -uz, ux
            perp = abs((float(med[0]) - wx0) * nx + (float(med[2]) - wz0) * nz)
            along = (float(med[0]) - wx0) * ux + (float(med[2]) - wz0) * uz
            if perp < best_dist and -0.25 <= along <= wlen + 0.25:
                best_dist = perp
                best_wall = w
        if best_wall is None or best_dist > max_wall_dist_m:
            continue
        all_pts = np.vstack(cl['pts'])
        p10 = np.percentile(all_pts, 10, axis=0)
        p90 = np.percentile(all_pts, 90, axis=0)
        nearby_windows = [
            wid for wid, wmed in sliver_windows
            if math.hypot(float(wmed[0]) - float(med[0]), float(wmed[2]) - float(med[2])) <= 0.85
        ]
        hints.append({
            'wall_id': best_wall['id'],
            'wall_distance_m': round(float(best_dist), 4),
            'supporting_frames': sorted(cl['frames']),
            'covering_candidates': sorted(set(cl['ids'])),
            'nearby_window_candidates': sorted(set(nearby_windows)),
            'max_score': round(float(cl['max_score']), 3),
            'median_xyz': [round(float(v), 4) for v in med],
            'sill_estimate_m': round(float(p10[1]), 3),
            'top_estimate_m': round(float(p90[1]), 3),
            'status': 'manual_review_only',
            'reason': 'curtained_or_occluded_window_hint',
        })
    return hints


def diagnose_window_evidence(lifted_detections, walls_cfg, *, max_wall_dist_m=0.65):
    """Classify window/curtain/mirror evidence into explicit diagnostic categories (Phase 8).

    Separates:
    - ``confirmed_window``: already accepted wall opening of type ``window``
    - ``probable_occluded_window``: multi-view curtain/blinds + co-located sliver window candidate
    - ``curtain_only_observation``: multi-view curtain/blinds near a wall without window detection
    - ``reflection_candidate``: mirror detection or window-labeled region overlapping a mirror
    - ``unsupported_opening``: isolated/weak window detection without corroboration

    Read-only: never punches automatic wall cutouts.
    """
    records = []
    # 1. Confirmed wall openings
    for w in walls_cfg:
        for op in w.get('openings', []):
            if op.get('type') == 'window':
                records.append({
                    'wall_id': w['id'],
                    'opening_id': op.get('id'),
                    'classification': 'confirmed_window',
                    'auto_cutout': True,
                    'width_m': op.get('width_m'),
                    'height_m': op.get('height_m'),
                    'sill_m': op.get('sill_m'),
                    'reason': 'accepted_multi_view_window',
                })

    # 2. Curtain / blinds hints upgraded with occlusion distinction
    hints = curtained_window_hints(lifted_detections, walls_cfg, max_wall_dist_m=max_wall_dist_m)
    for h in hints:
        cls = 'probable_occluded_window' if h['nearby_window_candidates'] else 'curtain_only_observation'
        records.append({
            'wall_id': h['wall_id'],
            'classification': cls,
            'auto_cutout': False,
            'wall_distance_m': h['wall_distance_m'],
            'supporting_frames': h['supporting_frames'],
            'covering_candidates': h['covering_candidates'],
            'nearby_window_candidates': h['nearby_window_candidates'],
            'sill_estimate_m': h['sill_estimate_m'],
            'top_estimate_m': h['top_estimate_m'],
            'max_score': h['max_score'],
            'reason': 'curtain_with_co_located_window_sliver' if h['nearby_window_candidates'] else 'curtain_or_blinds_without_visible_glazing',
        })

    # 3. Mirrors & distant/weak unsupported window observations
    confirmed_walls = {w['id'] for w in walls_cfg if any(o.get('type') == 'window' for o in w.get('openings', []))}
    mirror_meds = []
    for det in lifted_detections:
        raw = str(getattr(det, 'raw_label', '')).lower()
        lbl = getattr(det, 'label', '')
        pts = getattr(det, 'points_aligned', ())
        if (lbl == 'mirror' or 'mirror' in raw) and len(pts) >= 120:
            mirror_meds.append(np.median(np.asarray(pts, dtype=float), axis=0))

    seen_unsupported = set()
    for det in lifted_detections:
        if getattr(det, 'label', '') != 'window' or len(getattr(det, 'points_aligned', ())) < 100:
            continue
        med = np.median(np.asarray(det.points_aligned, dtype=float), axis=0)
        cand_id = f"{str(det.frame_name).rsplit('.', 1)[0]}:{det.det_idx}"
        if cand_id in seen_unsupported:
            continue
        if any(math.hypot(float(med[0] - mm[0]), float(med[2] - mm[2])) <= 0.60 for mm in mirror_meds):
            seen_unsupported.add(cand_id)
            records.append({
                'candidate_id': cand_id,
                'classification': 'reflection_candidate',
                'auto_cutout': False,
                'supporting_frames': [int(det.frame_idx)],
                'max_score': round(float(getattr(det, 'score', 0.0)), 3),
                'reason': 'co_located_with_mirror_surface',
            })
            continue
        # Check if already captured inside a hint or confirmed wall
        in_hint = any(cand_id in h['nearby_window_candidates'] for h in hints)
        if in_hint:
            continue
        # Find nearest wall to detect distant windows seen through doorways or weak candidates
        best_wall, best_dist = None, float('inf')
        for w in walls_cfg:
            wx0, wz0 = w['start_xz']
            wx1, wz1 = w['end_xz']
            dx, dz = wx1 - wx0, wz1 - wz0
            wlen = math.hypot(dx, dz)
            if wlen < 1e-4:
                continue
            ux, uz = dx / wlen, dz / wlen
            perp = abs((float(med[0]) - wx0) * (-uz) + (float(med[2]) - wz0) * ux)
            if perp < best_dist:
                best_dist = perp
                best_wall = w
        if best_wall is not None and best_wall['id'] in confirmed_walls and best_dist <= max_wall_dist_m:
            continue
        if best_dist > max_wall_dist_m:
            seen_unsupported.add(cand_id)
            records.append({
                'candidate_id': cand_id,
                'wall_id': best_wall['id'] if best_wall else None,
                'classification': 'unsupported_opening',
                'auto_cutout': False,
                'wall_distance_m': round(float(best_dist), 4),
                'supporting_frames': [int(det.frame_idx)],
                'max_score': round(float(getattr(det, 'score', 0.0)), 3),
                'reason': 'distant_or_off_wall_window_candidate',
            })
    return records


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


def storage_conflicts(points, score, props, margin_m=.04, *, use_observed_bounds=False,
                      allow_flat_door_duplicate=False):
    """Return measured conflicts; weak furniture evidence cannot reject a door.

    Coordinates use +Y up, bottom elevation, and the exporter yaw convention.
    The small distance margin covers quantization, not an expanded doorway box.
    Ambiguous conflicts require review rather than an automatic wall opening.
    Enable observed bounds only for points and props before final fit/room resize.
    A dimensional prior cannot establish observed storage containment. Legacy
    props without evidence retain the earlier confidence/consensus behavior.
    When allow_flat_door_duplicate is True, a thin (<14 cm) storage cluster whose
    multi-view source observations are unanimously dominated by co-located higher-
    scoring door detections is flagged as door_dominant_duplicate instead of blocking.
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
        decision = 'reject' if reliable else 'review'
        if (allow_flat_door_duplicate and observed['observed_bounds_status'] == 'available'
                and is_flat_door_duplicate_storage(p)):
            decision = 'door_dominant_duplicate'
            basis = 'flat_door_duplicate_review'
        records.append(dict(entity_id=p['id'], contained_fraction=fraction,
                            storage_confidence=confidence, supporting_frames=frames,
                            decision_basis=basis, **observed,
                            decision=decision))
    return records

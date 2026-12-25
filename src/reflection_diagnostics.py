"""Conservative, general mirror and reflection-risk diagnostics for boundary cells.

Does NOT automatically remove regions solely because they have zero camera
positions (for example, a strongly floor-supported kitchen L-wing). Flags a
boundary cell as `uncertain_mirror_adjacent` only when all of:
  1. Zero inlier camera centers lie inside the cell.
  2. Flat-floor frame support is absent.
  3. At least one detected mirror plane sits near the cell AND a substantial
     fraction of the cell's points originate from frames containing a mirror.

Uncertain geometry always remains reviewable rather than silently deleted.
"""
from __future__ import annotations

from typing import Any


def assess_cell_reflection_risk(
    cells: list[dict[str, Any]],
    *,
    mirror_proximity_m: float = 0.80,
    min_mirror_frame_fraction: float = 0.25,
    mirror_hits: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Annotate each boundary cell dict with reflection-risk diagnostics.

    Each input cell expects:
      - `bounds_xz`: [xa, za, xb, zb]
      - `inlier_cams` (or `inlier_camera_indices`): list[int]
      - `floor_frames`: list of [frame_idx, count] (optional)
      - `mirror_frame_pt_fraction`: float in [0, 1]
    """
    mirrors = mirror_hits or []
    results: list[dict[str, Any]] = []
    for c in cells:
        xa, za, xb, zb = [float(v) for v in c["bounds_xz"]]
        cams = c.get("inlier_cams") if "inlier_cams" in c else c.get("inlier_camera_indices", [])
        floor_frames = c.get("floor_frames") or []
        mf_frac = float(c.get("mirror_frame_pt_fraction", 0.0))

        if "near_mirror_count" in c:
            near_count = int(c["near_mirror_count"])
        else:
            near_count = sum(
                1 for mh in mirrors
                if (xa - mirror_proximity_m <= float(mh["median_xyz"][0]) <= xb + mirror_proximity_m
                    and za - mirror_proximity_m <= float(mh["median_xyz"][2]) <= zb + mirror_proximity_m)
            )

        has_camera = len(cams) > 0
        has_flat_floor = len(floor_frames) > 0
        flagged = (
            not has_camera
            and not has_flat_floor
            and near_count >= 1
            and mf_frac >= min_mirror_frame_fraction
        )
        results.append({
            "ij": c.get("ij", [c.get("i"), c.get("j")]),
            "bounds_xz": [xa, za, xb, zb],
            "area_m2": c.get("area_m2"),
            "has_inlier_camera": has_camera,
            "flat_floor_support_frames": len(floor_frames),
            "mirror_frame_pt_fraction": round(mf_frac, 4),
            "near_mirror_count": near_count,
            "reflection_risk": "uncertain_mirror_adjacent" if flagged else "low",
            "auto_removed": False,
            "review_note": (
                "No cameras or flat-floor frames; adjacent mirror plane may contaminate depth. Review manually."
                if flagged
                else "No reflection-only ambiguity flagged."
            ),
        })
    return results

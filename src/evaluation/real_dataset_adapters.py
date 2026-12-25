"""Functional local-folder adapters for ARKitScenes & Structured3D (Phase 8).

Zero downloads and zero automatic agreement acceptance. These adapters read
locally stored dataset samples, normalize units/coordinate frames into
Walk2World's meter-scale right-handed +Y-up frame, and strictly separate
video/RGB-only inputs (for Mode A) from ground-truth poses, depth, and 3D
annotations (for evaluation only).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from src.evaluation.dataset_adapters import PublicDatasetAdapterStub


def _rotation_matrix_z_up_to_y_up() -> np.ndarray:
    """Convert right-handed Z-up (x, y, z) -> Walk2World Y-up (x, z, -y)."""
    return np.array([
        [1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0],
        [0.0, -1.0, 0.0],
    ], dtype=np.float64)


def _arkit_euler_to_yaw_deg(rot_3x3: np.ndarray) -> float:
    """Extract horizontal yaw (degrees) around +Y from a 3x3 rotation matrix."""
    return float(math.degrees(math.atan2(float(rot_3x3[0, 2]), float(rot_3x3[2, 2]))))


def _load_pincam(path: Path) -> dict[str, float]:
    """Parse ARKitScenes `.pincam` single-line intrinsics: `w h fx fy cx cy`."""
    parts = path.read_text(encoding="utf-8").strip().split()
    if len(parts) != 6:
        raise ValueError(f"Expected 6 values in .pincam file {path}, got {len(parts)}")
    w, h, fx, fy, cx, cy = [float(v) for v in parts]
    return {"width": w, "height": h, "fx": fx, "fy": fy, "cx": cx, "cy": cy}


def _load_arkit_traj(path: Path) -> list[dict[str, Any]]:
    """Parse ARKitScenes `.traj` lines: `timestamp rx ry rz tx ty tz` (axis-angle)."""
    import cv2

    poses: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s:
            continue
        vals = [float(v) for v in s.split()]
        if len(vals) != 7:
            raise ValueError(f"Malformed ARKitScenes trajectory line in {path}")
        ts, rx, ry, rz, tx, ty, tz = vals
        R_cw, _ = cv2.Rodrigues(np.array([rx, ry, rz], dtype=np.float64))
        poses.append({
            "timestamp": ts,
            "rotation_3x3": R_cw.tolist(),
            "translation_m": [tx, ty, tz],
        })
    return poses


class ARKitScenesAdapter(PublicDatasetAdapterStub):
    """Functional local-folder adapter for ARKitScenes RGB + intrinsics + 3D bbox GT."""

    def __init__(self, scene_root: str | Path):
        super().__init__("arkitscenes", scene_root)

    def load_rgb_inputs_only(self) -> dict[str, Any]:
        """Return ONLY RGB frame paths & optional camera metadata for Mode A (no GT)."""
        rgb_dir = self.root / "lowres_wide"
        frames = sorted(p for p in rgb_dir.glob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg"}) if rgb_dir.is_dir() else []
        intr_dir = self.root / "lowres_wide_intrinsics"
        intrinsics = {}
        if intr_dir.is_dir():
            for p in sorted(intr_dir.glob("*.pincam")):
                intrinsics[p.stem] = _load_pincam(p)
        return {
            "dataset": "arkitscenes",
            "scene_id": self.root.name,
            "input_only": True,
            "rgb_frames": [str(p) for p in frames],
            "intrinsics_by_stem": intrinsics,
        }

    def load_ground_truth(self) -> dict[str, Any]:
        """Load isolated ground-truth poses, depth paths, and oriented 3D object boxes."""
        ann_files = sorted(self.root.glob("*_3dod_annotation.json"))
        objects: list[dict[str, Any]] = []
        if ann_files:
            raw = json.loads(ann_files[0].read_text(encoding="utf-8"))
            z2y = _rotation_matrix_z_up_to_y_up()
            for idx, entry in enumerate(raw.get("data", [])):
                label = str(entry.get("label", "unknown")).lower()
                segs = entry.get("segments", {})
                obb = segs.get("obbAligned") or entry.get("obbAligned") or {}
                centroid = np.array(obb.get("centroid", [0.0, 0.0, 0.0]), dtype=np.float64)
                axes_len = [float(v) for v in obb.get("axesLengths", [0.5, 0.5, 0.5])]
                norm_axes = np.array(obb.get("normalizedAxes", np.eye(3).ravel().tolist()), dtype=np.float64).reshape(3, 3)
                c_y = z2y @ centroid
                r_y = z2y @ norm_axes
                # ARKitScenes obb axesLengths are (dx, dy, dz) in Z-up -> (w=dx, h=dz, d=dy) in Y-up
                objects.append({
                    "id": str(entry.get("uid", f"arkit_obj_{idx:03d}")),
                    "category": label,
                    "center_xz": [round(float(c_y[0]), 4), round(float(c_y[2]), 4)],
                    "center_xyz": [round(float(c_y[0]), 4), round(float(c_y[1]), 4), round(float(c_y[2]), 4)],
                    "size_whd": [round(axes_len[0], 4), round(axes_len[2], 4), round(axes_len[1], 4)],
                    "yaw_deg": round(_arkit_euler_to_yaw_deg(r_y), 2),
                })

        traj_file = self.root / "lowres_wide.traj"
        poses = _load_arkit_traj(traj_file) if traj_file.is_file() else []
        depth_dir = self.root / "lowres_depth"
        depth_frames = sorted(str(p) for p in depth_dir.glob("*.png")) if depth_dir.is_dir() else []

        return {
            "scene_id": self.root.name,
            "dataset": "arkitscenes",
            "evaluation_only": True,
            "coordinate_frame": "walk2world_y_up_meters",
            "objects": objects,
            "camera_poses": poses,
            "depth_frames": depth_frames,
        }


class Structured3DAdapter(PublicDatasetAdapterStub):
    """Functional local-folder adapter for Structured3D `annotation_3d.json` layouts."""

    def __init__(self, scene_root: str | Path):
        super().__init__("structured3d", scene_root)

    def load_rgb_inputs_only(self) -> dict[str, Any]:
        """Return ONLY RGB perspective/pano image paths for Mode A (no layout/depth GT)."""
        rgb_dir = self.root / "2D_rendering"
        frames = sorted(str(p) for p in rgb_dir.rglob("rgb_rawlight.png")) if rgb_dir.is_dir() else []
        if not frames:
            frames = sorted(str(p) for p in self.root.glob("*.png"))
        return {
            "dataset": "structured3d",
            "scene_id": self.root.name,
            "input_only": True,
            "rgb_frames": frames,
        }

    def load_ground_truth(self) -> dict[str, Any]:
        """Parse Structured3D `annotation_3d.json` (mm, Z-up) -> Walk2World (m, Y-up)."""
        ann_path = self.root / "annotation_3d.json"
        if not ann_path.is_file():
            raise FileNotFoundError(f"Structured3D annotation_3d.json not found under {self.root}")
        raw = json.loads(ann_path.read_text(encoding="utf-8"))
        scale = 0.001  # Structured3D stores coordinates in millimeters
        junctions = {
            int(j["ID"]): [float(v) * scale for v in j["coordinate"]]
            for j in raw.get("junctions", [])
        }
        lines = {int(ln["ID"]): [int(p) for p in ln["point"]] for ln in raw.get("lines", [])}
        planes = {int(pl["ID"]): pl for pl in raw.get("planes", [])}

        # Extract floor/ceiling plane Z heights & semantic polygons
        floor_pts_xz: list[list[float]] = []
        floor_zs: list[float] = []
        ceil_zs: list[float] = []
        openings: list[dict[str, Any]] = []

        def _plane_points(plane_id: int) -> list[list[float]]:
            pl = planes.get(plane_id)
            if not pl:
                return []
            pts: list[list[float]] = []
            for lid in pl.get("line", []):
                jids = lines.get(int(lid), [])
                for jid in jids:
                    if jid in junctions:
                        pts.append(junctions[jid])
            return pts

        for sem in raw.get("semantics", []):
            stype = str(sem.get("type", "")).lower()
            pl_ids = [int(x) for x in sem.get("planeID", [])]
            for pid in pl_ids:
                pts = _plane_points(pid)
                if not pts:
                    continue
                if stype == "floor":
                    floor_zs.extend(p[2] for p in pts)
                    floor_pts_xz.extend([[round(p[0], 4), round(-p[1], 4)] for p in pts])
                elif stype == "ceiling":
                    ceil_zs.extend(p[2] for p in pts)
                elif stype in {"door", "window"}:
                    arr = np.array(pts, dtype=np.float64)
                    # Convert (x, y, z) mm->m Z-up -> (x, z, -y) Y-up
                    y_up = np.column_stack([arr[:, 0], arr[:, 2], -arr[:, 1]])
                    cx = float(np.mean(y_up[:, 0]))
                    cz = float(np.mean(y_up[:, 2]))
                    span_x = float(np.max(y_up[:, 0]) - np.min(y_up[:, 0]))
                    span_z = float(np.max(y_up[:, 2]) - np.min(y_up[:, 2]))
                    width_m = max(span_x, span_z)
                    height_m = float(np.max(y_up[:, 1]) - np.min(y_up[:, 1]))
                    openings.append({
                        "id": f"{stype.title()}_{sem.get('ID', len(openings))}",
                        "type": stype,
                        "center_xz": [round(cx, 4), round(cz, 4)],
                        "width_m": round(max(0.05, width_m), 4),
                        "height_m": round(max(0.05, height_m), 4),
                    })

        # Deduplicate floor points into clean convex/CCW polygon for room bounds
        poly_xz: list[list[float]] | None = None
        room: dict[str, Any] = {}
        if floor_pts_xz:
            from shapely.geometry import MultiPoint
            hull = MultiPoint(floor_pts_xz).convex_hull
            if hull.geom_type == "Polygon" and hull.area > 0.1:
                poly_xz = [[round(float(x), 4), round(float(z), 4)] for x, z in list(hull.exterior.coords)[:-1]]
                minx, minz, maxx, maxz = hull.bounds
                room["length_m"] = round(max(maxx - minx, maxz - minz), 4)
                room["width_m"] = round(min(maxx - minx, maxz - minz), 4)
                room["area_m2"] = round(float(hull.area), 4)

        if ceil_zs and floor_zs:
            room["ceiling_height_m"] = round(float(np.median(ceil_zs) - np.median(floor_zs)), 4)

        return {
            "scene_id": self.root.name,
            "dataset": "structured3d",
            "evaluation_only": True,
            "coordinate_frame": "walk2world_y_up_meters",
            "room": room,
            "floor_polygon_xz": poly_xz,
            "openings": openings,
        }

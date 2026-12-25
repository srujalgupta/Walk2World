"""Read-only dataset adapter specs & private ground-truth loader.

No datasets are ever downloaded automatically. Public dataset entries record
verified licensing, access requirements, annotations, and local-folder adapter
hooks for future authorized held-out evaluations.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# Verified licensing & access requirements (see docs/public_datasets_evaluation.md).
DATASET_REGISTRY: dict[str, dict[str, Any]] = {
    "scannet": {
        "name": "ScanNet / ScanNet++",
        "license": "ScanNet Terms of Use (non-commercial research & education; employer agreement for commercial)",
        "access": "gated_registration_approval",
        "annotations": ["camera_poses", "surface_mesh", "instance_segmentation", "3d_bboxes", "cad_retrieval"],
        "suitability": "high",
        "downloaded": False,
        "notes": "Handheld RGB-D video trajectories with metric meshes and 3D bounding boxes.",
    },
    "arkitscenes": {
        "name": "ARKitScenes",
        "license": "Apple data/software terms (research, development & evaluation)",
        "access": "github_repository_terms",
        "annotations": ["lidar_rgbd_frames", "laser_gt_depth", "camera_poses", "oriented_3d_bboxes"],
        "suitability": "very_high",
        "downloaded": False,
        "notes": "Consumer iOS captures with laser-scanner depth GT and oriented furniture 3D boxes.",
    },
    "matterport3d": {
        "name": "Matterport3D",
        "license": "Matterport Academic EULA (non-commercial academic use only)",
        "access": "signed_eula_approval",
        "annotations": ["rgbd_panoramas", "camera_poses", "textured_meshes", "floor_plans", "semantic_instances"],
        "suitability": "medium_high",
        "downloaded": False,
        "notes": "Multi-room panoramic captures; useful for floor plans and room layout diversity.",
    },
    "replica": {
        "name": "Replica",
        "license": "Replica Dataset Research Terms (non-commercial research & education)",
        "access": "public_download_with_terms",
        "annotations": ["hdr_meshes", "semantic_instances", "mirror_glass_planes", "navmesh"],
        "suitability": "high",
        "downloaded": False,
        "notes": "Small high-fidelity set with planar mirror/glass annotations and navmeshes.",
    },
    "hypersim": {
        "name": "Hypersim",
        "license": "CC BY-SA 3.0",
        "access": "open_script_download_large",
        "annotations": ["gt_depth", "surface_normals", "instance_segmentation", "intrinsic_decomposition", "camera_params"],
        "suitability": "high",
        "downloaded": False,
        "notes": "Full dataset ~1.9 TB; authorize only small curated subsets before downloading.",
    },
    "structured3d": {
        "name": "Structured3D",
        "license": "Structured3D Terms of Use (Data) / MIT (Code)",
        "access": "gated_agreement_form",
        "annotations": ["junctions_planes_lines", "room_layouts", "3d_bboxes", "pinhole_and_pano_views", "depth_normals_albedo"],
        "suitability": "very_high",
        "downloaded": False,
        "notes": "Exact architectural layouts, openings, and empty-vs-furnished indoor pairs.",
    },
}


class PrivateMeasurementAdapter:
    """Load private local ground-truth JSON measurements without embedding them in code or Git.

    Expected JSON shape (all keys optional):
    ```json
    {
      "scene_id": "private_sample",
      "dataset_split": "development",
      "room": {"length_m": ..., "width_m": ..., "ceiling_height_m": ...},
      "floor_polygon_xz": [[x, z], ...],
      "openings": [{"id": "...", "type": "door", "width_m": ..., "height_m": ...}],
      "objects": [{"id": "...", "category": "...", "center_xz": [x, z], "size_whd": [w, h, d]}]
    }
    ```
    """

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def load(self) -> dict[str, Any]:
        if not self.path.is_file():
            raise FileNotFoundError(f"Private measurement file not found: {self.path}")
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Private ground-truth JSON must be an object.")
        return data


class PublicDatasetAdapterStub:
    """Read-only local-folder adapter base for future authorized public dataset evaluations."""

    def __init__(self, dataset_key: str, root: str | Path):
        if dataset_key not in DATASET_REGISTRY:
            raise ValueError(f"Unknown dataset key: {dataset_key!r}")
        self.dataset_key = dataset_key
        self.meta = DATASET_REGISTRY[dataset_key]
        self.root = Path(root)

    def check_local_availability(self) -> dict[str, Any]:
        present = self.root.is_dir() and any(self.root.iterdir())
        return {
            "dataset": self.dataset_key,
            "name": self.meta["name"],
            "license": self.meta["license"],
            "access": self.meta["access"],
            "local_root": str(self.root),
            "available_locally": bool(present),
            "auto_download": False,
        }


def list_public_datasets() -> list[dict[str, Any]]:
    """Return registry metadata for all documented indoor reconstruction datasets."""
    return [{"key": k, **v} for k, v in DATASET_REGISTRY.items()]

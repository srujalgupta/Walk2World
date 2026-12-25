"""Foundational multi-room building representation & transition detector (Phase 13).

Additive architecture designed to coexist cleanly with single-room
`scene_manifest.json` V1 files. Supports connected rooms, shared walls,
connecting doors, consistent building coordinates, shared physical scale,
cross-room adjacency graphs, and doorway-crossing room transition detection.

NOTE: Foundational data structures & synthetic two-room tests only; real
multi-room walkthrough reconstruction is not yet claimed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any

from shapely.geometry import Point, Polygon

BUILDING_SCHEMA = "walk2world_building_v1"


@dataclass(frozen=True)
class RoomTransition:
    """Detected camera transition crossing a doorway between two rooms."""
    frame_idx: int
    from_room_id: str
    to_room_id: str
    crossing_xz: tuple[float, float]
    confidence: float


@dataclass
class BuildingManifest:
    """Multi-room building graph sharing one right-handed meter-scale coordinate frame."""
    building_id: str
    scale_meters_per_unit: float
    rooms: dict[str, dict[str, Any]] = field(default_factory=dict)
    connections: list[dict[str, Any]] = field(default_factory=list)
    schema_version: str = BUILDING_SCHEMA

    def add_room(self, manifest: dict[str, Any], *, offset_xz: tuple[float, float] = (0.0, 0.0), room_type: str = "unspecified") -> None:
        rid = str(manifest["room_id"])
        if rid in self.rooms:
            raise ValueError(f"Duplicate room_id in building: {rid!r}")
        ox, oz = float(offset_xz[0]), float(offset_xz[1])
        poly_world = [[round(float(x) + ox, 4), round(float(z) + oz, 4)] for x, z in manifest["floor"]["polygon_xz"]]
        poly = Polygon(poly_world)
        if not poly.is_valid or poly.area <= 0.1:
            raise ValueError(f"Invalid floor polygon for room {rid!r}")
        self.rooms[rid] = {
            "room_id": rid,
            "room_type": room_type,
            "offset_xz": [ox, oz],
            "floor_polygon_world_xz": poly_world,
            "area_m2": round(float(poly.area), 4),
            "ceiling_height_m": float(manifest.get("ceiling_height_m") or 2.65),
            "manifest_ref": manifest,
        }

    def connect_rooms(
        self,
        room_a: str,
        room_b: str,
        *,
        door_id: str,
        shared_wall_xz: tuple[tuple[float, float], tuple[float, float]] | None = None,
        width_m: float = 0.85,
    ) -> None:
        if room_a not in self.rooms or room_b not in self.rooms:
            raise ValueError("Both rooms must exist before connecting them.")
        if room_a == room_b:
            raise ValueError("Cannot connect a room to itself.")
        self.connections.append({
            "connection_id": f"{room_a}__{room_b}__{door_id}",
            "room_a": room_a,
            "room_b": room_b,
            "door_id": door_id,
            "width_m": round(float(width_m), 4),
            "shared_wall_xz": [[float(p[0]), float(p[1])] for p in shared_wall_xz] if shared_wall_xz else None,
        })

    def adjacency_graph(self) -> dict[str, list[str]]:
        adj: dict[str, set[str]] = {rid: set() for rid in self.rooms}
        for c in self.connections:
            adj[c["room_a"]].add(c["room_b"])
            adj[c["room_b"]].add(c["room_a"])
        return {k: sorted(v) for k, v in sorted(adj.items())}

    def detect_room_transitions(self, cam_centers_world_xyz: list[list[float]]) -> list[RoomTransition]:
        """Detect frame indices where camera centers move from one room polygon into another."""
        polys = {rid: Polygon(r["floor_polygon_world_xz"]) for rid, r in self.rooms.items()}
        current: str | None = None
        transitions: list[RoomTransition] = []
        for idx, pt in enumerate(cam_centers_world_xyz):
            p = Point(float(pt[0]), float(pt[2]))
            hit = next((rid for rid, poly in polys.items() if poly.buffer(0.02).covers(p)), None)
            if hit is None:
                continue
            if current is not None and hit != current:
                prev_pt = cam_centers_world_xyz[max(0, idx - 1)]
                mid = (0.5 * (float(prev_pt[0]) + float(pt[0])), 0.5 * (float(prev_pt[2]) + float(pt[2])))
                connected = hit in self.adjacency_graph().get(current, [])
                transitions.append(RoomTransition(
                    frame_idx=idx,
                    from_room_id=current,
                    to_room_id=hit,
                    crossing_xz=(round(mid[0], 4), round(mid[1], 4)),
                    confidence=0.90 if connected else 0.55,
                ))
            current = hit
        return transitions

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "building_id": self.building_id,
            "scale_meters_per_unit": round(float(self.scale_meters_per_unit), 6),
            "total_area_m2": round(sum(r["area_m2"] for r in self.rooms.values()), 4),
            "room_count": len(self.rooms),
            "rooms": {
                rid: {k: v for k, v in r.items() if k != "manifest_ref"}
                for rid, r in self.rooms.items()
            },
            "connections": list(self.connections),
            "adjacency_graph": self.adjacency_graph(),
        }

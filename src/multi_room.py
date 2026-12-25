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

    def find_shared_and_duplicate_walls(self, *, tol_m: float = 0.25) -> list[dict[str, Any]]:
        """Detect overlapping collinear wall segments between adjacent rooms to prevent duplicates."""
        walls_world: list[tuple[str, dict[str, Any], tuple[float, float], tuple[float, float]]] = []
        for rid, r in self.rooms.items():
            ox, oz = r["offset_xz"]
            for w in r["manifest_ref"].get("walls", []):
                p0 = (float(w["start_xz"][0]) + ox, float(w["start_xz"][1]) + oz)
                p1 = (float(w["end_xz"][0]) + ox, float(w["end_xz"][1]) + oz)
                walls_world.append((rid, w, p0, p1))

        shared: list[dict[str, Any]] = []
        for i in range(len(walls_world)):
            ra, wa, a0, a1 = walls_world[i]
            da = (a1[0] - a0[0], a1[1] - a0[1])
            la = math.hypot(*da)
            if la < 0.2:
                continue
            ua = (da[0] / la, da[1] / la)
            na = (-ua[1], ua[0])
            for j in range(i + 1, len(walls_world)):
                rb, wb, b0, b1 = walls_world[j]
                if ra == rb:
                    continue
                db = (b1[0] - b0[0], b1[1] - b0[1])
                lb = math.hypot(*db)
                if lb < 0.2:
                    continue
                ub = (db[0] / lb, db[1] / lb)
                if abs(ua[0] * ub[0] + ua[1] * ub[1]) < 0.95:
                    continue
                # Perpendicular separation between wall centerlines
                d_perp = abs((b0[0] - a0[0]) * na[0] + (b0[1] - a0[1]) * na[1])
                if d_perp > tol_m:
                    continue
                # Longitudinal overlap along wall A
                t0 = (b0[0] - a0[0]) * ua[0] + (b0[1] - a0[1]) * ua[1]
                t1 = (b1[0] - a0[0]) * ua[0] + (b1[1] - a0[1]) * ua[1]
                ov = min(la, max(t0, t1)) - max(0.0, min(t0, t1))
                if ov >= 0.35:
                    shared.append({
                        "room_a": ra,
                        "wall_a": wa["id"],
                        "room_b": rb,
                        "wall_b": wb["id"],
                        "separation_m": round(d_perp, 4),
                        "overlap_length_m": round(ov, 4),
                        "deduplicate_owner": ra,
                    })
        return shared

    def register_unconnected_door(self, room_id: str, door_id: str, *, destination: str = "exterior_or_unknown") -> None:
        """Record a door leading outside the captured building (never force a fake adjacent room)."""
        if room_id not in self.rooms:
            raise ValueError(f"Unknown room_id: {room_id!r}")
        if destination not in {"exterior_or_unknown", "exterior", "unvisited_interior"}:
            raise ValueError(f"Unsupported door destination: {destination!r}")
        self.connections.append({
            "connection_id": f"{room_id}__{destination}__{door_id}",
            "room_a": room_id,
            "room_b": None,
            "destination": destination,
            "door_id": door_id,
        })

    def export_combined_scene(self) -> dict[str, Any]:
        """Export combined building geometry with duplicate shared walls removed & props room-tagged."""
        shared_walls = self.find_shared_and_duplicate_walls()
        skip_walls = {(sw["room_b"], sw["wall_b"]) for sw in shared_walls}
        walls_out: list[dict[str, Any]] = []
        props_out: list[dict[str, Any]] = []
        for rid, r in sorted(self.rooms.items()):
            ox, oz = r["offset_xz"]
            m = r["manifest_ref"]
            for w in m.get("walls", []):
                if (rid, w["id"]) in skip_walls:
                    continue
                walls_out.append({
                    "id": f"{rid}__{w['id']}",
                    "room_id": rid,
                    "start_xz": [round(float(w["start_xz"][0]) + ox, 4), round(float(w["start_xz"][1]) + oz, 4)],
                    "end_xz": [round(float(w["end_xz"][0]) + ox, 4), round(float(w["end_xz"][1]) + oz, 4)],
                    "thickness_m": float(w.get("thickness_m", 0.14)),
                    "openings": list(w.get("openings", [])),
                })
            for p in m.get("props", []):
                props_out.append({
                    "id": f"{rid}__{p['id']}",
                    "room_id": rid,
                    "category": p["category"],
                    "center_xyz": [
                        round(float(p["center_xyz"][0]) + ox, 4),
                        round(float(p["center_xyz"][1]), 4),
                        round(float(p["center_xyz"][2]) + oz, 4),
                    ],
                    "size_whd": list(p["size_whd"]),
                    "yaw_deg": float(p.get("yaw_deg", 0.0)),
                })
        return {
            "schema_version": self.schema_version,
            "building_id": self.building_id,
            "scale_meters_per_unit": round(float(self.scale_meters_per_unit), 6),
            "rooms": self.to_dict()["rooms"],
            "connections": list(self.connections),
            "shared_walls_deduplicated": shared_walls,
            "walls": walls_out,
            "props": props_out,
        }

    def adjacency_graph(self) -> dict[str, list[str]]:
        adj: dict[str, set[str]] = {rid: set() for rid in self.rooms}
        for c in self.connections:
            if c.get("room_b") is None:
                continue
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

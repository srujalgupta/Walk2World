/**
 * Walk2World Engine V3.0 Alpha — Experimental Multi-Room House Mode core helpers.
 * Pure ES module (Node-testable, zero DOM dependencies, zero external imports).
 */

export const HOUSE_SCHEMA_VERSION = "walk2world_house_v3_alpha";

export function parseHouseManifest(input) {
  const data = typeof input === "string" ? JSON.parse(input) : input;
  if (!data || typeof data !== "object") {
    throw new Error("House manifest must be a JSON object");
  }
  if (data.schema_version !== HOUSE_SCHEMA_VERSION) {
    throw new Error(`Unsupported house schema_version: ${data.schema_version}`);
  }
  if (!data.house_id || !Array.isArray(data.rooms)) {
    throw new Error("House manifest missing house_id or rooms array");
  }
  return structuredClone(data);
}

export function pointInPolygonXZ(x, z, poly) {
  if (!Array.isArray(poly) || poly.length < 3) return false;
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const xi = Number(poly[i][0]), zi = Number(poly[i][1]);
    const xj = Number(poly[j][0]), zj = Number(poly[j][1]);
    const intersect = ((zi > z) !== (zj > z)) && (x < (xj - xi) * (z - zi) / ((zj - zi) || 1e-12) + xi);
    if (intersect) inside = !inside;
  }
  return inside;
}

export function getHouseBounds(house) {
  let minX = Infinity, minZ = Infinity, maxX = -Infinity, maxZ = -Infinity;
  let maxY = 2.6;
  for (const r of house.rooms || []) {
    maxY = Math.max(maxY, Number(r.floor_elevation_m || 0) + Number(r.ceiling_height_m || 2.6));
    for (const [x, z] of r.floor_polygon_world_xz || []) {
      minX = Math.min(minX, Number(x));
      maxX = Math.max(maxX, Number(x));
      minZ = Math.min(minZ, Number(z));
      maxZ = Math.max(maxZ, Number(z));
    }
  }
  if (!Number.isFinite(minX)) {
    return { minX: -2, minZ: -2, maxX: 2, maxZ: 2, centerX: 0, centerZ: 0, spanX: 4, spanZ: 4, maxY: 2.6 };
  }
  return {
    minX, minZ, maxX, maxZ,
    centerX: 0.5 * (minX + maxX),
    centerZ: 0.5 * (minZ + maxZ),
    spanX: Math.max(1, maxX - minX),
    spanZ: Math.max(1, maxZ - minZ),
    maxY,
  };
}

export function findRoomAtPosition(house, x, z) {
  for (const r of house.rooms || []) {
    if (pointInPolygonXZ(x, z, r.floor_polygon_world_xz)) {
      return r;
    }
  }
  return null;
}

export function pointInPortalBridge(portal, x, z, radiusM = 0.24) {
  if (!portal || portal.status !== "confirmed_shared" || !portal.traversable || !portal.room_b) {
    return false;
  }
  const [cx, cz] = portal.center_xz.map(Number);
  const [nxRaw, nzRaw] = portal.normal_xz.map(Number);
  const nlen = Math.hypot(nxRaw, nzRaw) || 1;
  const nx = nxRaw / nlen, nz = nzRaw / nlen;
  const tx = -nz, tz = nx;
  const dx = x - cx, dz = z - cz;
  const alongN = Math.abs(dx * nx + dz * nz);
  const alongT = Math.abs(dx * tx + dz * tz);
  const halfLen = 0.42;
  const halfW = Math.max(0.08, 0.5 * Number(portal.width_m || 0.85) - radiusM * 0.4);
  return alongN <= halfLen && alongT <= halfW;
}

export function pointHitsObject(obj, x, z, radiusM = 0.24) {
  if (!obj) return false;
  const cat = String(obj.category || "").toLowerCase();
  if (["rug", "carpet", "mat", "mirror"].includes(cat)) return false;
  const elev = Number(obj.elevation_m ?? (Number(obj.center_xyz[1]) - 0.5 * Number(obj.size_whd[1])));
  if (elev >= 1.75) return false;
  const dx = x - Number(obj.center_xyz[0]);
  const dz = z - Number(obj.center_xyz[2]);
  const rad = -(Number(obj.yaw_deg || 0) * Math.PI) / 180;
  const lx = dx * Math.cos(rad) - dz * Math.sin(rad);
  const lz = dx * Math.sin(rad) + dz * Math.cos(rad);
  const hw = 0.5 * Number(obj.size_whd[0]) + radiusM * 0.65;
  const hd = 0.5 * Number(obj.size_whd[2]) + radiusM * 0.65;
  return Math.abs(lx) <= hw && Math.abs(lz) <= hd;
}

export function canMoveInHouse(house, x, z, options = {}) {
  const radiusM = Number(options.radiusM ?? 0.24);
  const fromX = options.fromX !== undefined ? Number(options.fromX) : null;
  const fromZ = options.fromZ !== undefined ? Number(options.fromZ) : null;

  for (const obj of house.global_objects || []) {
    if (pointHitsObject(obj, x, z, radiusM)) {
      return { allowed: false, reason: "furniture_collision", blocker_id: obj.global_id };
    }
  }

  const inPortal = (house.shared_openings || []).find((p) => pointInPortalBridge(p, x, z, radiusM));
  const destRoom = findRoomAtPosition(house, x, z);

  if (!destRoom && !inPortal) {
    return { allowed: false, reason: "outside_floor_or_solid_wall", blocker_id: null };
  }

  if (fromX !== null && fromZ !== null && destRoom) {
    const srcRoom = findRoomAtPosition(house, fromX, fromZ);
    if (srcRoom && srcRoom.room_id !== destRoom.room_id) {
      const mx = 0.5 * (fromX + x), mz = 0.5 * (fromZ + z);
      const viaPortal = (house.shared_openings || []).some(
        (p) =>
          p.status === "confirmed_shared" &&
          p.traversable &&
          ((p.room_a === srcRoom.room_id && p.room_b === destRoom.room_id) ||
            (p.room_b === srcRoom.room_id && p.room_a === destRoom.room_id)) &&
          (pointInPortalBridge(p, mx, mz, radiusM) || pointInPortalBridge(p, x, z, radiusM) || pointInPortalBridge(p, fromX, fromZ, radiusM)),
      );
      if (!viaPortal) {
        return { allowed: false, reason: "solid_wall_or_unconfirmed_connection", blocker_id: `${srcRoom.room_id}__${destRoom.room_id}` };
      }
    }
  }

  return { allowed: true, reason: inPortal ? "portal_transition" : "room_interior", room_id: destRoom ? destRoom.room_id : inPortal.room_a };
}

export function selectBestInteriorViewpoint(house, roomId) {
  const room = (house.rooms || []).find((r) => r.room_id === roomId);
  if (!room) throw new Error(`Unknown room_id: ${roomId}`);
  const poly = room.floor_polygon_world_xz;
  const xs = poly.map((p) => Number(p[0]));
  const zs = poly.map((p) => Number(p[1]));
  const minX = Math.min(...xs), maxX = Math.max(...xs);
  const minZ = Math.min(...zs), maxZ = Math.max(...zs);
  const fy = Number(room.floor_elevation_m || 0);
  const eyeY = fy + Math.min(1.85, Math.max(1.45, Number(room.ceiling_height_m || 2.65) * 0.65));

  // Gather interesting targets inside this room (furniture + connected portals)
  const roomObjects = (house.global_objects || []).filter(
    (o) => o.owner_room_id === roomId || (o.visible_from_rooms || []).includes(roomId),
  );
  const roomPortals = (house.shared_openings || []).filter(
    (p) => p.room_a === roomId || p.room_b === roomId,
  );
  const focalPts = [
    ...roomObjects.map((o) => ({ x: Number(o.center_xyz[0]), y: Number(o.center_xyz[1]), z: Number(o.center_xyz[2]), w: 2.0 })),
    ...roomPortals.map((p) => ({ x: Number(p.center_xz[0]), y: fy + 1.0, z: Number(p.center_xz[1]), w: 1.4 })),
  ];
  const fallbackCx = 0.5 * (minX + maxX), fallbackCz = 0.5 * (minZ + maxZ);
  const wSum = focalPts.reduce((s, f) => s + f.w, 0);
  const target = wSum > 0
    ? [
        focalPts.reduce((s, f) => s + f.x * f.w, 0) / wSum,
        focalPts.reduce((s, f) => s + f.y * f.w, 0) / wSum,
        focalPts.reduce((s, f) => s + f.z * f.w, 0) / wSum,
      ]
    : [fallbackCx, fy + 1.0, fallbackCz];

  // Sample interior corner-offset candidates staying well clear of walls & furniture!
  let best = null;
  const fracs = [0.22, 0.35, 0.50, 0.65, 0.78];
  for (const fx of fracs) {
    for (const fz of fracs) {
      const px = minX + fx * (maxX - minX);
      const pz = minZ + fz * (maxZ - minZ);
      if (!pointInPolygonXZ(px, pz, poly)) continue;
      if ((house.global_objects || []).some((o) => pointHitsObject(o, px, pz, 0.30))) continue;
      const distTarget = Math.hypot(target[0] - px, target[2] - pz);
      if (distTarget < 0.9) continue;
      const wallDist = Math.min(px - minX, maxX - px, pz - minZ, maxZ - pz);
      // Score rewards clear sightline distance to furniture/doors + safe wall margin
      const score = Math.min(3.5, distTarget) * 1.4 + Math.min(1.0, wallDist) * 0.6 + roomObjects.length * 0.3 + roomPortals.length * 0.2;
      if (!best || score > best.score) {
        best = {
          room_id: room.room_id,
          room_type: room.room_type,
          position: [Number(px.toFixed(3)), Number(eyeY.toFixed(3)), Number(pz.toFixed(3))],
          target: [Number(target[0].toFixed(3)), Number(target[1].toFixed(3)), Number(target[2].toFixed(3))],
          visible_entity_count: roomObjects.length + roomPortals.length,
          distance_to_target_m: Number(distTarget.toFixed(3)),
          score: Number(score.toFixed(4)),
        };
      }
    }
  }
  return best || {
    room_id: room.room_id,
    room_type: room.room_type,
    position: [fallbackCx, eyeY, maxZ - 0.5],
    target: [fallbackCx, fy + 1.0, fallbackCz],
    visible_entity_count: roomObjects.length + roomPortals.length,
    distance_to_target_m: Number(Math.max(0.5, 0.5 * (maxZ - minZ) - 0.5).toFixed(3)),
    score: 0.5,
  };
}

export function jumpToRoomTarget(house, roomId) {
  const vp = selectBestInteriorViewpoint(house, roomId);
  return {
    ...vp,
    overviewPosition: [vp.target[0] + 2.8, vp.target[1] + 3.2, vp.target[2] + 3.4],
  };
}

export function worldToLocalCoords(house, roomId, xyz) {
  const room = (house.rooms || []).find((r) => r.room_id === roomId);
  if (!room) return [...xyz];
  const t = room.local_to_global?.translation_xyz || [0, 0, 0];
  return [
    Number((xyz[0] - t[0]).toFixed(4)),
    Number((xyz[1] - t[1]).toFixed(4)),
    Number((xyz[2] - t[2]).toFixed(4)),
  ];
}

export function editGlobalObject(house, globalId, patch) {
  const next = structuredClone(house);
  const obj = (next.global_objects || []).find((o) => o.global_id === globalId);
  if (!obj) throw new Error(`Unknown global_id: ${globalId}`);
  if (patch.center_xyz) {
    obj.center_xyz = patch.center_xyz.map((v) => Number(Number(v).toFixed(4)));
    // Dynamic ownership update when edited across room boundaries (or flag ambiguity if outside!)
    const destRoom = findRoomAtPosition(next, obj.center_xyz[0], obj.center_xyz[2]);
    if (destRoom && destRoom.room_id !== obj.owner_room_id) {
      obj.previous_owner_room_id = obj.owner_room_id;
      obj.owner_room_id = destRoom.room_id;
      if (!obj.visible_from_rooms.includes(destRoom.room_id)) {
        obj.visible_from_rooms.push(destRoom.room_id);
      }
      obj.ownership_update_reason = "moved_across_room_boundary";
    } else if (!destRoom) {
      obj.ownership_ambiguous = true;
      obj.ownership_update_reason = "outside_reconstructed_rooms";
    } else {
      obj.ownership_ambiguous = false;
    }
  }
  if (patch.yaw_deg !== undefined) {
    obj.yaw_deg = Number(Number(patch.yaw_deg).toFixed(3));
  }
  if (patch.category) {
    if (!obj.alternative_labels.includes(obj.category) && obj.category !== patch.category) {
      obj.alternative_labels.push(obj.category);
    }
    obj.category = String(patch.category);
  }
  obj.last_edited = "studio_house_mode";
  // Invalidate cached navigation reachability indicator so callers know to refresh
  if (next.navigation_status) {
    next.navigation_status.dirty_after_edit = true;
  }
  return next;
}

export function createHouseEditorHistory(initialHouse) {
  const stack = [structuredClone(initialHouse)];
  let index = 0;
  return {
    get current() {
      return structuredClone(stack[index]);
    },
    get canUndo() {
      return index > 0;
    },
    get canRedo() {
      return index < stack.length - 1;
    },
    push(nextHouse) {
      stack.splice(index + 1);
      stack.push(structuredClone(nextHouse));
      index = stack.length - 1;
      return this.current;
    },
    undo() {
      if (index > 0) index -= 1;
      return this.current;
    },
    redo() {
      if (index < stack.length - 1) index += 1;
      return this.current;
    },
  };
}

export function serializeHouseProject(house, meta = {}) {
  return JSON.stringify({
    walk2world_house_project: true,
    schema_version: HOUSE_SCHEMA_VERSION,
    saved_utc: new Date().toISOString(),
    meta,
    house,
  }, null, 2);
}

export function restoreHouseProject(jsonText, expectedHouseId = null) {
  const env = JSON.parse(jsonText);
  if (!env || env.walk2world_house_project !== true || !env.house) {
    throw new Error("Invalid Walk2World house project file");
  }
  const house = parseHouseManifest(env.house);
  if (expectedHouseId && house.house_id !== expectedHouseId) {
    throw new Error(`House ID mismatch: expected ${expectedHouseId}, got ${house.house_id}`);
  }
  return house;
}

export function summarizeHouseDiagnostics(house, navData = null) {
  const comps = house.connected_components || [];
  const warnings = [];
  if (comps.length > 1) {
    warnings.push(`${comps.length} disconnected room components detected`);
  }
  if ((house.unresolved_alignments || []).length > 0) {
    warnings.push(`${house.unresolved_alignments.length} unresolved alignment(s)`);
  }
  const ambOpen = (house.shared_openings || []).filter((o) => o.status === "ambiguous_shared").length;
  if (ambOpen > 0) {
    warnings.push(`${ambOpen} ambiguous opening(s) blocked from traversal`);
  }
  return {
    house_id: house.house_id,
    engine_version: house.engine_version,
    room_count: (house.rooms || []).length,
    shared_wall_count: (house.shared_walls || []).length,
    confirmed_portal_count: (house.shared_openings || []).filter((o) => o.status === "confirmed_shared").length,
    ambiguous_portal_count: ambOpen,
    global_object_count: (house.global_objects || []).length,
    cross_room_shared_objects: (house.global_objects || []).filter((o) => o.ownership_kind === "cross_room_shared").length,
    component_count: comps.length,
    scale_confidence: house.global_scale?.confidence ?? "unknown",
    nav_status: navData?.status ?? house.navigation_status?.status ?? "uncomputed",
    reachable_ratio: navData?.summary?.reachable_ratio_largest ?? house.navigation_status?.reachable_ratio ?? null,
    warnings,
  };
}

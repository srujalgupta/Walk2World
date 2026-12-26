// Pure Studio editing helpers for Milestones E–I (zero Three.js dependency).
import { area, length, openings, prop, StudioValidationError } from "./project.mjs";
import { calibrateMultiReference, collectDescendants } from "./diagnostics.mjs";

export const UNIT_TO_METERS = { m: 1.0, cm: 0.01, mm: 0.001 };

export function parseToMeters(value, unit = "m") {
  const factor = UNIT_TO_METERS[unit];
  if (!factor) throw Error(`Unsupported unit: ${unit}`);
  const v = Number(value);
  if (!Number.isFinite(v) || v <= 0) throw Error("Measurement must be a positive finite number.");
  return v * factor;
}

export function formatLength(meters, unit = "m") {
  const factor = UNIT_TO_METERS[unit] ?? 1.0;
  const val = Number(meters) / factor;
  const dec = unit === "mm" ? 0 : unit === "cm" ? 1 : 3;
  return `${val.toFixed(dec)} ${unit}`;
}

export function applyUniformScaleRatio(m, k) {
  if (!Number.isFinite(k) || k <= 0) throw Error("Scale factor must be positive finite.");
  if (k * m.ceiling_height_m <= 0.5 || k * m.ceiling_height_m > 100) throw Error("Resulting ceiling height out of range.");
  if (k * k * area(m.floor.polygon_xz) <= 0.05) throw Error("Resulting floor area out of range.");
  const mul = x => x * k;
  const fields = (obj, keys) => keys.forEach(key => { if (key in obj) obj[key] *= k; });
  fields(m, ["ceiling_height_m", "scale_meters_per_unit"]);
  m.floor.polygon_xz = m.floor.polygon_xz.map(pt => pt.map(mul));
  fields(m.floor, ["y", "thickness_m"]);
  if (m.ceiling) fields(m.ceiling, ["thickness_m"]);
  for (const w of m.walls) {
    w.start_xz = w.start_xz.map(mul);
    w.end_xz = w.end_xz.map(mul);
    fields(w, ["thickness_m", "height_m"]);
    for (const o of w.openings ?? []) fields(o, ["offset_m", "sill_m", "width_m", "height_m"]);
  }
  for (const p of m.props) {
    p.center_xyz = p.center_xyz.map(mul);
    p.size_whd = p.size_whd.map(mul);
    fields(p, ["elevation_m"]);
  }
}

export function applyMultiReferenceCalibration(m, base, refs) {
  const res = calibrateMultiReference(refs);
  // Scale cleanly relative to base scale to eliminate cumulative drift across repeated calibrations.
  const targetScale = base.scale_meters_per_unit * res.factor;
  const k = targetScale / m.scale_meters_per_unit;
  applyUniformScaleRatio(m, k);
  m.calibration_source = refs.length === 1 ? "manual_reference" : "manual_multi_reference";
  m.studio ??= { version: 1, hidden: [] };
  m.studio.calibration_references = structuredClone(refs);
  m.studio.measurement = {
    id: refs.map(r => r.id).join("+"),
    meters: refs[0].measured_m,
    uncertainty_m: res.conflict ? Number((res.spread * refs[0].measured_m).toFixed(4)) : null,
    reference_count: refs.length,
    conflict: res.conflict,
  };
  return res;
}

export function resetCalibrationToBase(m, base) {
  const k = base.scale_meters_per_unit / m.scale_meters_per_unit;
  applyUniformScaleRatio(m, k);
  m.calibration_source = base.calibration_source;
  if (m.studio) {
    delete m.studio.measurement;
    delete m.studio.calibration_references;
  }
}

export function updateOpening(m, openingId, patch) {
  const wall = m.walls.find(w => (w.openings ?? []).some(o => o.id === openingId));
  if (!wall) throw new StudioValidationError("Opening not found.", openingId);
  const op = wall.openings.find(o => o.id === openingId);
  const wlen = length(wall);
  const ceil = m.ceiling_height_m ?? 2.65;
  const off = patch.offset_m !== undefined ? Number(patch.offset_m) : op.offset_m;
  const width = patch.width_m !== undefined ? Number(patch.width_m) : op.width_m;
  const height = patch.height_m !== undefined ? Number(patch.height_m) : op.height_m;
  const sill = op.type === "door" ? 0 : (patch.sill_m !== undefined ? Number(patch.sill_m) : (op.sill_m ?? 0));
  if (![off, width, height, sill].every(Number.isFinite) || width < 0.30 || height < 0.30 || off < 0.05 || sill < 0)
    throw new StudioValidationError("Invalid opening dimensions or corner clearance.", openingId);
  if (off + width > wlen - 0.05) throw new StudioValidationError("Opening extends past wall corner.", openingId);
  if (sill + height > ceil - 0.05) throw new StudioValidationError("Opening exceeds ceiling height.", openingId);
  const overlaps = wall.openings.some(other => {
    if (other.id === openingId) return false;
    const os = other.sill_m ?? 0;
    const hOv = Math.min(off + width, other.offset_m + other.width_m) - Math.max(off, other.offset_m) > 1e-4;
    const vOv = Math.min(sill + height, os + other.height_m) - Math.max(sill, os) > 1e-4;
    return hOv && vOv;
  });
  if (overlaps) throw new StudioValidationError("Opening overlaps another opening.", openingId);
  op.offset_m = Number(off.toFixed(3));
  op.width_m = Number(width.toFixed(3));
  op.height_m = Number(height.toFixed(3));
  op.sill_m = Number(sill.toFixed(3));
  if (patch.hinge_side && ["left", "right"].includes(patch.hinge_side)) { op.hinge_side = patch.hinge_side; delete op.signed_angle_deg; }
  if (patch.swing_direction && ["inward", "outward"].includes(patch.swing_direction)) { op.swing_direction = patch.swing_direction; delete op.signed_angle_deg; }
  if (patch.mechanism && ["hinged", "sliding"].includes(patch.mechanism)) { op.mechanism = patch.mechanism; delete op.signed_angle_deg; }
  if (op.source !== "manual_created") op.source = "manual_confirmed";
  return op;
}

export function removeOpeningById(m, openingId) {
  for (const wall of m.walls) {
    const idx = (wall.openings ?? []).findIndex(o => o.id === openingId);
    if (idx >= 0) {
      const [removed] = wall.openings.splice(idx, 1);
      if (m.studio?.hidden) m.studio.hidden = m.studio.hidden.filter(x => x !== openingId);
      return removed;
    }
  }
  throw new StudioValidationError("Opening not found.", openingId);
}

export function toggleDoorHinge(m, doorId) {
  const op = openings(m).find(o => o.id === doorId && o.type === "door");
  if (!op) throw new StudioValidationError("Select a door first.", doorId);
  op.hinge_side = op.hinge_side === "right" ? "left" : "right";
  delete op.signed_angle_deg;
  if (op.source !== "manual_created") op.source = "manual_confirmed";
  return op.hinge_side;
}

export function toggleDoorSwing(m, doorId) {
  const op = openings(m).find(o => o.id === doorId && o.type === "door");
  if (!op) throw new StudioValidationError("Select a door first.", doorId);
  op.swing_direction = op.swing_direction === "outward" ? "inward" : "outward";
  delete op.signed_angle_deg;
  if (op.source !== "manual_created") op.source = "manual_confirmed";
  return op.swing_direction;
}

export function buildWallCutoutSpec(wall, ceilingHeightM = 2.65) {
  // Pure 2D cutout description matching Python room_builder & Three.js ExtrudeGeometry.
  const wlen = length(wall);
  const h = wall.height_m ?? ceilingHeightM;
  const holes = (wall.openings ?? [])
    .filter(o => o.offset_m >= 0 && o.offset_m + o.width_m <= wlen + 1e-3 && o.width_m > 0.05 && o.height_m > 0.05)
    .map(o => ({
      id: o.id,
      type: o.type,
      x0: o.offset_m,
      x1: o.offset_m + o.width_m,
      y0: o.sill_m ?? 0,
      y1: Math.min(h, (o.sill_m ?? 0) + o.height_m),
    }));
  return { id: wall.id, length_m: wlen, height_m: h, thickness_m: wall.thickness_m ?? 0.14, holes };
}

export function reclassifyProp(m, propId, newCategory) {
  const p = prop(m, propId);
  if (!p) throw new StudioValidationError("Select furniture first.", propId);
  const cat = String(newCategory ?? "").trim().toLowerCase();
  if (!cat || !/^[a-z0-9_]+$/.test(cat)) throw new StudioValidationError("Invalid semantic category.", propId);
  if (!p.original_ai_classification) {
    p.original_ai_classification = {
      category: p.category,
      confidence: p.confidence ?? null,
    };
  }
  p.category = cat;
  p.semantic_review_status = "manual_override";
  return p;
}

export function mergeDuplicateProps(m, keepId, dropId) {
  const keep = prop(m, keepId);
  const drop = prop(m, dropId);
  if (!keep || !drop || keepId === dropId) throw new StudioValidationError("Select two distinct props to merge.", dropId);
  keep.alternative_semantic_labels ??= [];
  keep.alternative_semantic_labels.push({
    merged_from_id: drop.id,
    category: drop.category,
    confidence: drop.confidence ?? null,
    observations: drop.reconstruction_evidence?.observations ?? [],
  });
  // Reparent any children pointing at dropId to keepId
  for (const item of m.props) {
    if (item.parent_id === dropId) item.parent_id = keepId;
    if (item.supported_by === dropId) item.supported_by = keepId;
  }
  m.props = m.props.filter(p => p.id !== dropId);
  if (m.studio?.hidden) m.studio.hidden = m.studio.hidden.filter(x => x !== dropId);
  delete m.realistic_textures?.props?.[dropId];
  delete m.realistic_textures?.triposr_crops?.[dropId];
  return keep;
}

export function transformWithChildren(m, rootId, { dx = 0, dz = 0, dy = 0, dYawDeg = 0, scaleFactor = 1.0 } = {}) {
  const root = prop(m, rootId);
  if (!root) throw new StudioValidationError("Select furniture first.", rootId);
  if (!(scaleFactor > 0) || !Number.isFinite(scaleFactor)) throw new StudioValidationError("Invalid scale factor.", rootId);
  const ox = root.center_xyz[0], oy = root.elevation_m ?? 0, oz = root.center_xyz[2];
  const rad = (dYawDeg * Math.PI) / 180;
  const cos = Math.cos(rad), sin = Math.sin(rad);
  const descendants = collectDescendants(m, rootId);

  // Move, rotate, and scale root in place
  root.center_xyz = [ox + dx, root.center_xyz[1] + dy, oz + dz];
  if ("elevation_m" in root) root.elevation_m = oy + dy;
  root.yaw_deg = (root.yaw_deg ?? 0) + dYawDeg;
  root.size_whd = root.size_whd.map(v => v * scaleFactor);
  // Keep vertical center consistent with scaled height
  root.center_xyz[1] = (m.floor.y ?? 0) + (root.elevation_m ?? 0) + root.size_whd[1] / 2;

  // Orbit descendants around root's XZ pivot and apply scale delta
  for (const cid of descendants) {
    const ch = prop(m, cid);
    if (!ch) continue;
    const rx = (ch.center_xyz[0] - ox) * scaleFactor;
    const rz = (ch.center_xyz[2] - oz) * scaleFactor;
    const nx = ox + dx + (rx * cos - rz * sin);
    const nz = oz + dz + (rx * sin + rz * cos);
    const relElev = ((ch.elevation_m ?? 0) - oy) * scaleFactor;
    const newElev = oy + dy + relElev;
    ch.size_whd = ch.size_whd.map(v => v * scaleFactor);
    ch.elevation_m = newElev;
    ch.center_xyz = [nx, (m.floor.y ?? 0) + newElev + ch.size_whd[1] / 2, nz];
    ch.yaw_deg = (ch.yaw_deg ?? 0) + dYawDeg;
  }
  return [rootId, ...descendants];
}

function pointInPoly(x, z, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [p, q] = poly[i], [r, s] = poly[j];
    if ((q > z) !== (s > z) && x < ((r - p) * (z - q)) / (s - q) + p) inside = !inside;
  }
  return inside;
}

function pointToSegDist(px, pz, x0, z0, x1, z1) {
  const dx = x1 - x0, dz = z1 - z0;
  const l2 = dx * dx + dz * dz;
  if (l2 < 1e-9) return Math.hypot(px - x0, pz - z0);
  const t = Math.max(0, Math.min(1, ((px - x0) * dx + (pz - z0) * dz) / l2));
  return Math.hypot(px - (x0 + t * dx), pz - (z0 + t * dz));
}

export function isWalkPositionClear(m, x, z, radiusM = 0.28, { playerHeightM = 1.75 } = {}) {
  const poly = m.floor.polygon_xz;
  // Check solid wall segments first (skipping open doorways) so wall contact reports "wall".
  for (const w of m.walls ?? []) {
    const spec = buildWallCutoutSpec(w, m.ceiling_height_m ?? 2.65);
    const [ax, az] = w.start_xz, [bx, bz] = w.end_xz;
    const ux = (bx - ax) / spec.length_m, uz = (bz - az) / spec.length_m;
    const openDoors = (w.openings ?? [])
      .filter(o => o.type === "door" && o.initial_state === "open" && o.height_m >= playerHeightM)
      .sort((a, b) => a.offset_m - b.offset_m);
    let cursor = 0;
    const segs = [];
    for (const d of openDoors) {
      if (d.offset_m > cursor) segs.push([cursor, d.offset_m]);
      cursor = Math.max(cursor, d.offset_m + d.width_m);
    }
    if (cursor < spec.length_m) segs.push([cursor, spec.length_m]);
    const halfThick = spec.thickness_m / 2;
    for (const [s0, s1] of segs) {
      const dist = pointToSegDist(x, z, ax + ux * s0, az + uz * s0, ax + ux * s1, az + uz * s1);
      if (dist < radiusM + halfThick) return { clear: false, reason: "wall", entity_id: w.id };
    }
  }
  if (!pointInPoly(x, z, poly)) return { clear: false, reason: "outside_floor" };
  // Check solid floor-level props
  for (const p of m.props ?? []) {
    if (m.studio?.hidden?.includes(p.id)) continue;
    const elev = p.elevation_m ?? 0;
    const h = p.size_whd[1];
    if (elev >= playerHeightM || elev + h <= 0.05) continue;
    if (p.category === "rug" && h <= 0.05) continue;
    const dx = x - p.center_xyz[0], dz = z - p.center_xyz[2];
    const yaw = ((p.yaw_deg ?? 0) * Math.PI) / 180;
    const lx = dx * Math.cos(yaw) - dz * Math.sin(yaw);
    const lz = dx * Math.sin(yaw) + dz * Math.cos(yaw);
    const hx = p.size_whd[0] / 2, hz = p.size_whd[2] / 2;
    if (Math.abs(lx) < hx + radiusM && Math.abs(lz) < hz + radiusM) {
      return { clear: false, reason: "prop", entity_id: p.id };
    }
  }
  return { clear: true, reason: null };
}

/** Raymarch distance along camera forward vector (-sin(yaw), -cos(yaw)) until hitting wall, prop, or outside floor. */
export function measureForwardSightline(m, x, z, yawRad, { maxDistM = 6.0, stepM = 0.12, radiusM = 0.06, playerHeightM = 1.75 } = {}) {
  const dx = -Math.sin(yawRad), dz = -Math.cos(yawRad);
  let d = stepM;
  while (d <= maxDistM) {
    const chk = isWalkPositionClear(m, x + dx * d, z + dz * d, radiusM, { playerHeightM });
    if (!chk.clear) return d - stepM;
    d += stepM;
  }
  return maxDistM;
}

/** Score how informative a camera yaw is (major visible props, windows/doors, plus open sightline). */
export function scoreWalkthroughViewpoint(m, cx, cz, yawRad, { fovDeg = 72, maxDistM = 6.0, playerHeightM = 1.75 } = {}) {
  const sight = measureForwardSightline(m, cx, cz, yawRad, { maxDistM, playerHeightM });
  if (sight < 0.85) return { sightline_m: sight, visible_props: 0, visible_openings: 0, viewpoint_score: sight * 0.25 };
  const fx = -Math.sin(yawRad), fz = -Math.cos(yawRad);
  const cosHalf = Math.cos(((fovDeg * 0.5) * Math.PI) / 180);
  let visProps = 0;
  let visOpenings = 0;
  for (const p of m.props ?? []) {
    if (m.studio?.hidden?.includes(p.id)) continue;
    const vx = p.center_xyz[0] - cx, vz = p.center_xyz[2] - cz;
    const dist = Math.hypot(vx, vz);
    if (dist < 0.45 || dist > maxDistM) continue;
    const dot = (vx * fx + vz * fz) / dist;
    if (dot >= cosHalf) visProps += 1;
  }
  for (const w of m.walls ?? []) {
    const [ax, az] = w.start_xz, [bx, bz] = w.end_xz;
    const wlen = Math.max(Math.hypot(bx - ax, bz - az), 1e-6);
    const ux = (bx - ax) / wlen, uz = (bz - az) / wlen;
    for (const o of w.openings ?? []) {
      const mid = o.offset_m + 0.5 * o.width_m;
      const vx = ax + ux * mid - cx, vz = az + uz * mid - cz;
      const dist = Math.hypot(vx, vz);
      if (dist < 0.45 || dist > maxDistM) continue;
      if ((vx * fx + vz * fz) / dist >= cosHalf) visOpenings += 1;
    }
  }
  // Reward viewpoints that balance depth clearance AND visible furniture/openings (avoids staring at bare wing walls!).
  const vpScore = Math.min(sight, 4.5) * 0.55 + Math.min(visProps, 6) * 0.65 + Math.min(visOpenings, 3) * 0.40;
  return { sightline_m: Number(sight.toFixed(3)), visible_props: visProps, visible_openings: visOpenings, viewpoint_score: Number(vpScore.toFixed(3)) };
}

/**
 * Select a guaranteed-clear interior walkthrough spawn point & informative viewing yaw for any room shape
 * (including concave L-shaped / U-shaped rooms where the naive vertex-average centroid lands in a wall).
 */
export function selectWalkthroughSpawn(m, { radiusM = 0.28, playerHeightM = 1.75, preferExisting = true } = {}) {
  const poly = m?.floor?.polygon_xz ?? [];
  if (poly.length < 3) {
    return { x: 0, y: Number(m?.floor?.y ?? 0), z: 0, yaw: 0, clear: false, sightline_m: 0, visible_props: 0, visible_openings: 0, source: "empty_polygon" };
  }
  const fy = Number(m?.floor?.y ?? 0);
  const pickBestYaw = (cx, cz) => {
    let bestYaw = 0, bestInfo = { sightline_m: -1, visible_props: 0, visible_openings: 0, viewpoint_score: -1 };
    for (let i = 0; i < 12; i++) {
      const y = (i * Math.PI) / 6;
      const info = scoreWalkthroughViewpoint(m, cx, cz, y, { playerHeightM });
      if (info.viewpoint_score > bestInfo.viewpoint_score) {
        bestInfo = info;
        bestYaw = y;
      }
    }
    return { yaw: bestYaw, ...bestInfo };
  };

  if (preferExisting && Array.isArray(m.spawn_xyz) && m.spawn_xyz.length >= 3) {
    const sx = Number(m.spawn_xyz[0]), sz = Number(m.spawn_xyz[2]);
    if (Number.isFinite(sx) && Number.isFinite(sz) && isWalkPositionClear(m, sx, sz, radiusM, { playerHeightM }).clear) {
      const info = pickBestYaw(sx, sz);
      if (info.sightline_m >= 1.50 && info.visible_props >= 1) {
        return { x: sx, y: fy, z: sz, clear: true, source: "manifest_spawn_verified", ...info };
      }
    }
  }

  let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
  for (const [px, pz] of poly) {
    if (px < x0) x0 = px; if (px > x1) x1 = px;
    if (pz < z0) z0 = pz; if (pz > z1) z1 = pz;
  }
  const span = Math.max(x1 - x0, z1 - z0, 0.5);
  const step = Math.max(0.18, Math.min(0.35, span / 18));

  let best = null;
  for (const radTry of [radiusM, 0.22, 0.14]) {
    for (let x = x0 + 0.18; x <= x1 - 0.18; x += step) {
      for (let z = z0 + 0.18; z <= z1 - 0.18; z += step) {
        const chk = isWalkPositionClear(m, x, z, radTry, { playerHeightM });
        if (!chk.clear) continue;
        let minWall = 3.0;
        for (const w of m.walls ?? []) {
          const [ax, az] = w.start_xz, [bx, bz] = w.end_xz;
          minWall = Math.min(minWall, pointToSegDist(x, z, ax, az, bx, bz));
        }
        const info = pickBestYaw(x, z);
        const wideBonus = isWalkPositionClear(m, x, z, radTry + 0.18, { playerHeightM }).clear ? 0.8 : 0.0;
        const score = Math.min(minWall, 1.5) * 1.1 + info.viewpoint_score * 0.95 + wideBonus;
        if (!best || score > best.score) {
          best = { x: Number(x.toFixed(4)), y: fy, z: Number(z.toFixed(4)), clear: true, min_wall_m: Number(minWall.toFixed(3)), score: Number(score.toFixed(3)), source: "interior_grid_search", ...info };
        }
      }
    }
    if (best) break;
  }
  if (best) return best;
  const fx = poly.reduce((s, p) => s + p[0], 0) / poly.length;
  const fz = poly.reduce((s, p) => s + p[1], 0) / poly.length;
  return { x: fx, y: fy, z: fz, yaw: 0, clear: false, sightline_m: 0, visible_props: 0, visible_openings: 0, source: "fallback_centroid" };
}

export function createProjectEnvelope(scene, { label = "autosave" } = {}) {
  return {
    walk2world_studio_project: true,
    schema_version: 2,
    saved_at: new Date().toISOString(),
    label,
    room_id: scene.room_id,
    scene: structuredClone(scene),
  };
}

export function parseProjectEnvelope(rawJson, expectedRoomId) {
  let parsed;
  try { parsed = typeof rawJson === "string" ? JSON.parse(rawJson) : rawJson; }
  catch { throw Error("Corrupted project file: invalid JSON."); }
  if (!parsed || typeof parsed !== "object") throw Error("Invalid project payload.");
  if (parsed.walk2world_studio_project === true && parsed.schema_version === 2) {
    if (!parsed.scene || parsed.room_id !== expectedRoomId || parsed.scene.room_id !== expectedRoomId) {
      throw Error("Project room mismatch.");
    }
    return { version: 2, saved_at: parsed.saved_at, label: parsed.label, scene: parsed.scene };
  }
  // Backward-compatible v1 raw manifest format
  if (parsed.schema_version === "1.0" && parsed.room_id === expectedRoomId) {
    return { version: 1, saved_at: null, label: "legacy_v1", scene: parsed };
  }
  throw Error("Invalid Studio project file or different source room.");
}

export function pushBackupSnapshot(storage, keyPrefix, scene, { maxSlots = 5 } = {}) {
  const ringKey = `${keyPrefix}:backups`;
  let ring = [];
  try { ring = JSON.parse(storage.getItem(ringKey) || "[]"); } catch { ring = []; }
  if (!Array.isArray(ring)) ring = [];
  ring.unshift(createProjectEnvelope(scene, { label: `snapshot_${Date.now()}` }));
  if (ring.length > maxSlots) ring.length = maxSlots;
  storage.setItem(ringKey, JSON.stringify(ring));
  return ring.length;
}

export function listBackupSnapshots(storage, keyPrefix) {
  try {
    const ring = JSON.parse(storage.getItem(`${keyPrefix}:backups`) || "[]");
    return Array.isArray(ring) ? ring : [];
  } catch { return []; }
}

// --- Engine V2.6.1 Studio Object Correction Helpers ---

export const VALID_ROOM_OWNERSHIPS = ["current_room", "shared_boundary", "adjacent_room", "uncertain_ownership"];

export function setPropRoomOwnership(m, propId, ownership) {
  if (!VALID_ROOM_OWNERSHIPS.includes(ownership)) {
    throw new Error(`Invalid room ownership: ${ownership}`);
  }
  const p = m.props.find(x => x.id === propId);
  if (!p) throw new Error(`Unknown prop: ${propId}`);
  if (!p.original_room_ownership) {
    p.original_room_ownership = p.room_ownership ?? "current_room";
  }
  p.room_ownership = ownership;
  p.requires_review = ownership === "uncertain_ownership";
  p.studio_modified = true;
  return p;
}

export function restorePropToBase(m, base, propId) {
  const orig = base?.props?.find(x => x.id === propId);
  if (!orig) throw new Error(`No original generated object found for: ${propId}`);
  const idx = m.props.findIndex(x => x.id === propId);
  const copy = JSON.parse(JSON.stringify(orig));
  if (idx >= 0) {
    m.props[idx] = copy;
  } else {
    m.props.push(copy);
  }
  if (m.studio?.hidden) {
    m.studio.hidden = m.studio.hidden.filter(id => id !== propId);
  }
  return copy;
}

export function restoreRejectedCandidate(m, candidateId) {
  const list = m.reconstruction_meta?.rejected_semantic_candidates;
  if (!Array.isArray(list)) throw new Error("No rejected semantic candidates in manifest.");
  const idx = list.findIndex(c => c.id === candidateId);
  if (idx < 0) throw new Error(`Rejected candidate not found: ${candidateId}`);
  const [cand] = list.splice(idx, 1);
  const restored = JSON.parse(JSON.stringify(cand));
  restored.semantic_decision_state = "ambiguous";
  restored.restored_from_rejected = true;
  restored.manual_review_required = true;
  restored.requires_review = true;
  m.props.push(restored);
  return restored;
}

export function setPropSupport(m, propId, supportedById) {
  const p = m.props.find(x => x.id === propId);
  if (!p) throw new Error(`Unknown prop: ${propId}`);
  if (!p.original_supported_by && p.supported_by !== undefined) {
    p.original_supported_by = p.supported_by;
  }
  if (!supportedById) {
    delete p.supported_by;
    delete p.parent_id;
  } else {
    if (supportedById === propId) throw new Error("Object cannot support itself.");
    const host = m.props.find(x => x.id === supportedById);
    if (!host) throw new Error(`Unknown support object: ${supportedById}`);
    p.supported_by = supportedById;
  }
  p.studio_modified = true;
  return p;
}

export function computeVersionDiff(baseManifest, targetManifest) {
  const bProps = new Map((baseManifest?.props ?? []).map(p => [p.id, p]));
  const tProps = new Map((targetManifest?.props ?? []).map(p => [p.id, p]));
  const added = [...tProps.keys()].filter(id => !bProps.has(id));
  const removed = [...bProps.keys()].filter(id => !tProps.has(id));
  const changed = [];
  for (const [id, tp] of tProps.entries()) {
    const bp = bProps.get(id);
    if (!bp) continue;
    const catChanged = bp.category !== tp.category;
    const ownChanged = (bp.room_ownership ?? "current_room") !== (tp.room_ownership ?? "current_room");
    const sizeDelta = (bp.size_whd ?? [0, 0, 0]).map((v, i) => Number(((tp.size_whd?.[i] ?? 0) - v).toFixed(3)));
    const moved = Math.hypot(
      (tp.center_xyz?.[0] ?? 0) - (bp.center_xyz?.[0] ?? 0),
      (tp.center_xyz?.[1] ?? 0) - (bp.center_xyz?.[1] ?? 0),
      (tp.center_xyz?.[2] ?? 0) - (bp.center_xyz?.[2] ?? 0),
    );
    if (catChanged || ownChanged || moved > 0.02 || sizeDelta.some(d => Math.abs(d) > 0.02)) {
      changed.push({
        id,
        category_before: bp.category,
        category_after: tp.category,
        ownership_before: bp.room_ownership ?? "current_room",
        ownership_after: tp.room_ownership ?? "current_room",
        moved_m: Number(moved.toFixed(3)),
        size_delta_whd: sizeDelta,
      });
    }
  }
  return {
    engine_before: baseManifest?.reconstruction_meta?.engine_version ?? "unknown",
    engine_after: targetManifest?.reconstruction_meta?.engine_version ?? "unknown",
    props_before: bProps.size,
    props_after: tProps.size,
    added,
    removed,
    changed,
  };
}

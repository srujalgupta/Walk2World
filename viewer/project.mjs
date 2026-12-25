// Keep the editable V1 document independent of Three.js and of the current GLB.
const copy = structuredClone;
const sum = (a, b) => a + b;
const mul = k => x => x * k;
export const openings = m => m.walls.flatMap(w => w.openings ?? []);
export const prop = (m, id) => m.props.find(p => p.id === id);
export const length = w => Math.hypot(...w.start_xz.map((a, i) => a - w.end_xz[i]));
export const measure = w => w.type === "door" ? w.height_m : length(w);
export const references = m => [...m.walls, ...openings(m).filter(o => o.type === "door")];
export function area(points) {
  return Math.abs(points.map(([x,z], i) => {
    const [u,v] = points[(i+1) % points.length];
    return x*v - z*u;
  }).reduce(sum, 0)) / 2;
}

export function doorAngle(m, id) {
  const w = m.walls.find(w => w.openings?.some(o => o.id === id));
  const o = w?.openings.find(o => o.id === id);
  if (o?.type !== "door" || o.initial_state !== "open") return 0;
  if (Number.isFinite(o.signed_angle_deg)) return o.signed_angle_deg;
  const [a,b] = w.start_xz, [c,d] = w.end_xz;
  const u = (c-a)/length(w), v = (d-b)/length(w);
  const t = o.offset_m + o.width_m/2;
  const x = a + u*t - v*.02, z = b + v*t + u*.02;
  const poly = m.floor.polygon_xz;
  let inside = false;
  for (let i=0, j=poly.length-1; i<poly.length; j=i++) {
    const [p,q] = poly[i], [r,s] = poly[j];
    if ((q>z) !== (s>z) && x < (r-p)*(z-q)/(s-q)+p) inside = !inside;
  }
  return (inside ? -1 : 1) * (o.hinge_side === "right" ? -1 : 1) *
    (o.swing_direction === "outward" ? -1 : 1) * (o.opening_angle_deg ?? 90);
}

export function snapWall(m, p) {
  // Project the rotated footprint onto the closest finite wall segment.
  let best = Infinity, point;
  const [x,,z] = p.center_xyz, [width,,depth] = p.size_whd;
  const yaw = (p.yaw_deg ?? 0) * Math.PI / 180;
  const cos = Math.cos(yaw), sin = Math.sin(yaw);
  for (const w of m.walls) {
    const [a,b] = w.start_xz, [c,d] = w.end_xz;
    const u = (c-a)/length(w), v = (d-b)/length(w);
    const t = Math.min(length(w), Math.max(0, (x-a)*u + (z-b)*v));
    const dx = x-a-u*t, dz = z-b-v*t;
    if (Math.hypot(dx,dz) >= best) continue;
    best = Math.hypot(dx,dz);
    const radius = (Math.abs(v*cos+u*sin)*width + Math.abs(u*cos-v*sin)*depth + (w.thickness_m??.14))/2;
    const k = (dz*u - dx*v < 0 ? -1 : 1)*radius;
    point = [a+u*t-v*k, b+v*t+u*k];
  }
  return point;
}

export function transform(m, id, {x, z, elevation, size, yaw}) {
  const p = prop(m,id);
  if (!p || ![x,z,elevation,yaw,...size].every(Number.isFinite) ||
      Math.max(Math.abs(x), Math.abs(z), Math.abs(yaw)) > 10000 ||
      size.length !== 3 || size.some(n => n < .001 || n > 100) ||
      elevation < -.05 || elevation > (m.ceiling_height_m ?? 2.65)+.05)
    throw Error("Check the position, dimensions and elevation.");
  p.center_xyz = [x, (m.floor.y ?? 0) + elevation + size[1]/2, z];
  p.elevation_m = elevation;
  p.size_whd = [...size];
  p.yaw_deg = yaw;
}

export class StudioValidationError extends Error {
  constructor(message, entityId) {
    super(message);
    this.name = "StudioValidationError";
    this.code = "INVALID_ENTITY";
    this.entityId = entityId;
  }
}

export function calibrate(m, id, meters) {
  const target = references(m).find(w => w.id === id);
  if (!target) throw new StudioValidationError("Select an existing wall or door to calibrate.", id);
  const k = meters / measure(target);
  if (!Number.isFinite(meters) || !Number.isFinite(k) || k <= 0 || k*m.ceiling_height_m <= .5 ||
      k*m.ceiling_height_m > 100 || k*k*area(m.floor.polygon_xz) <= .05 ||
      m.walls.some(w => length(w)*k < .05) ||
      m.props.some(p => p.size_whd.some(x => x*k < .001 || x*k > 100) ||
        (p.elevation_m ?? 0)*k < -.05 || (p.elevation_m ?? 0)*k > m.ceiling_height_m*k+.05))
    throw Error("Check the known measurement in metres.");
  const scale = mul(k);
  const fields = (obj, keys) => keys.forEach(key => {
    if (key in obj) obj[key] *= k;
  });
  fields(m, ["ceiling_height_m", "scale_meters_per_unit"]);
  m.floor.polygon_xz = m.floor.polygon_xz.map(pt => pt.map(scale));
  fields(m.floor, ["y", "thickness_m"]);
  if (m.ceiling) fields(m.ceiling, ["thickness_m"]);
  for (const w of m.walls) {
    w.start_xz = w.start_xz.map(scale);
    w.end_xz = w.end_xz.map(scale);
    fields(w, ["thickness_m", "height_m"]);
    for (const o of w.openings ?? []) fields(o, ["offset_m","sill_m","width_m","height_m"]);
  }
  for (const p of m.props) {
    p.center_xyz = p.center_xyz.map(scale);
    p.size_whd = p.size_whd.map(scale);
    fields(p, ["elevation_m"]);
  }
  m.calibration_source = "manual_" + (target.type === "door" ? "door_height" : "wall_length");
  m.studio.measurement = {id, meters, uncertainty_m: null};
}

export function duplicate(m, id, base = null) {
  const p = copy(prop(base ?? m,id));
  const used = new Set([...m.walls,...openings(m),...m.props].map(x => x.id));
  p.studio_template ??= id;
  let n=1;
  do { p.id = p.studio_template + "_copy" + n++; } while (used.has(p.id));
  if (base) {
    const k = m.scale_meters_per_unit/base.scale_meters_per_unit;
    p.center_xyz = p.center_xyz.map(mul(k));
    p.size_whd = p.size_whd.map(mul(k));
    if ("elevation_m" in p) p.elevation_m *= k;
  } else p.center_xyz[0] += .2;
  for (const key of ["confidence","parent_id","attached_to","supported_by"]) delete p[key];
  const textures = m.realistic_textures?.props;
  const template = (base ?? m).realistic_textures?.props?.[id];
  if (template) textures[p.id] = copy(template);
  const crop = (base ?? m).realistic_textures?.triposr_crops?.[id];
  if (crop) m.realistic_textures.triposr_crops[p.id] = crop;
  m.props.push(p);
  return p.id;
}

export function replaceFromRoom(m, id, base, template) {
  const old = prop(m,id);
  if (!old) throw new StudioValidationError("Select existing furniture to replace.", id);
  if (!base?.props?.some(p => p.id === template))
    throw new StudioValidationError("Select an existing replacement template.", template);
  const replacement = duplicate(m,template,base);
  const [x,,z] = old.center_xyz;
  transform(m,replacement,{x,z,elevation:old.elevation_m ?? 0,yaw:old.yaw_deg ?? 0,
                           size:prop(m,replacement).size_whd});
  if (m.studio.hidden.includes(id)) m.studio.hidden.push(replacement);
  remove(m,id);
  return replacement;
}

export function remove(m, id) {
  if (!prop(m,id)) throw Error("Select furniture first.");
  if ([...m.walls,...openings(m),...m.props].some(p =>
    [p.parent_id,p.supported_by,p.attached_to].includes(id)))
    throw Error("Remove dependent items first.");
  m.props = m.props.filter(p => p.id !== id);
  m.studio.hidden = m.studio.hidden.filter(x => x !== id);
  delete m.realistic_textures?.props?.[id];
  delete m.realistic_textures?.triposr_crops?.[id];
}

function initial(base) {
  const m = copy(base);
  m.props ??= [];
  m.ceiling_height_m ??= 2.65;
  m.studio = {version: 1, hidden: []};
  delete m.gameplay;
  delete m.modes;
  delete m.floorplan_diagram;
  const meta = m.reconstruction_meta ??= {};
  // Camera alignment belongs to the captured geometry, even after an edit.
  meta.texture_projection_geometry ??= copy({floor:m.floor, walls:m.walls, props:m.props});
  meta.texture_projection_geometry.scale_meters_per_unit ??= m.scale_meters_per_unit;
  meta.texture_projection_geometry.ceiling_height_m ??= m.ceiling_height_m;
  return m;
}

export class Project {
  constructor(base) {
    this.base = base;
    this.scene = initial(base);
    this.past = [];
    this.future = [];
  }
  get factor() { return this.scene.scale_meters_per_unit / this.base.scale_meters_per_unit; }
  edit(fn) {
    const next = copy(this.scene);
    const result = fn(next);
    this.commit(next);
    return result;
  }
  commit(next) {
    if (next.props.length > 256) throw Error("Project limited to 256 props.");
    this.past.push(this.scene);
    if (this.past.length > 60) this.past.shift();
    this.future.length = 0;
    this.scene = next;
  }
  undo() {
    if (this.past.length) { this.future.push(this.scene); this.scene = this.past.pop(); }
  }
  redo() {
    if (this.future.length) { this.past.push(this.scene); this.scene = this.future.pop(); }
  }
  restore(data) {
    // Replay only supported fields against trusted preset assets and geometry.
    const m = initial(this.base);
    const bad = () => { throw Error("Invalid Studio file or different source room."); };
    if (data?.studio?.version !== 1 || data.room_id !== m.room_id ||
        !Array.isArray(data.props) || data.props.length > 256 ||
        !Array.isArray(data.studio.hidden)) bad();
    const ref = data.studio.measurement;
    const calRefs = data.studio.calibration_references;
    if (Array.isArray(calRefs) && calRefs.length) {
      const pairs = calRefs.map(r => {
        if (!r || !(r.measured_m > 0) || !(r.base_m > 0) || !Number.isFinite(r.measured_m) || !Number.isFinite(r.base_m)) bad();
        return { v: r.measured_m / r.base_m, w: r.weight > 0 && Number.isFinite(r.weight) ? r.weight : 1 };
      }).sort((a, b) => a.v - b.v);
      const total = pairs.reduce((s, x) => s + x.w, 0);
      let cum = 0, factor = pairs[pairs.length - 1].v;
      for (let i = 0; i < pairs.length; i++) {
        cum += pairs[i].w / total;
        if (Math.abs(cum - 0.5) <= 1e-12 && i + 1 < pairs.length) { factor = 0.5 * (pairs[i].v + pairs[i + 1].v); break; }
        if (cum >= 0.5) { factor = pairs[i].v; break; }
      }
      const k = (this.base.scale_meters_per_unit * factor) / m.scale_meters_per_unit;
      if (!Number.isFinite(k) || k <= 0 || k*m.ceiling_height_m <= .5 || k*m.ceiling_height_m > 100) bad();
      const scale = mul(k);
      for (const field of ["ceiling_height_m", "scale_meters_per_unit"]) if (field in m) m[field] *= k;
      m.floor.polygon_xz = m.floor.polygon_xz.map(pt => pt.map(scale));
      for (const field of ["y", "thickness_m"]) if (field in m.floor) m.floor[field] *= k;
      if (m.ceiling && "thickness_m" in m.ceiling) m.ceiling.thickness_m *= k;
      for (const w of m.walls) {
        w.start_xz = w.start_xz.map(scale);
        w.end_xz = w.end_xz.map(scale);
        for (const field of ["thickness_m", "height_m"]) if (field in w) w[field] *= k;
        for (const o of w.openings ?? []) for (const field of ["offset_m","sill_m","width_m","height_m"]) if (field in o) o[field] *= k;
      }
      for (const p of m.props) {
        p.center_xyz = p.center_xyz.map(scale);
        p.size_whd = p.size_whd.map(scale);
        if ("elevation_m" in p) p.elevation_m *= k;
      }
      m.calibration_source = calRefs.length === 1 ? "manual_reference" : "manual_multi_reference";
      m.studio.calibration_references = copy(calRefs);
      if (ref) m.studio.measurement = copy(ref);
    } else if (ref) {
      calibrate(m, ref.id, ref.meters);
    }
    const ids = new Set();
    const textures = m.realistic_textures?.props;
    const props = data.props.map(item => {
      const id = item.id, source = item.studio_template ?? id;
      const p = copy(prop(m,source));
      if (!p || ids.has(id) || typeof id !== "string") bad();
      ids.add(id);
      if (id !== source) {
        if (!id.startsWith(source+"_copy") || !/^[1-9]\d{0,5}$/.test(id.slice(source.length+5)) ||
            [...m.props,...references(m),...openings(m)].some(x => x.id === id)) bad();
        p.id = id;
        p.studio_template = source;
        for (const key of ["confidence","parent_id","attached_to","supported_by"]) delete p[key];
        if (textures?.[source]) textures[id] = copy(textures[source]);
        const crops = m.realistic_textures?.triposr_crops;
        if (crops?.[source]) crops[id] = crops[source];
      }
      const [x,y,z] = item.center_xyz;
      transform({...m,props:[p]}, id, {x,z,elevation:item.elevation_m ?? 0,
        size:item.size_whd,yaw:item.yaw_deg ?? 0});
      // Legacy centres can disagree with the builder's floor-relative elevation.
      if (Number.isFinite(y) && Math.abs(y)<10000) p.center_xyz[1] = y;
      if (!("yaw_deg" in item)) delete p.yaw_deg;
      if (!("elevation_m" in item)) delete p.elevation_m;
      if (item.original_ai_classification && typeof item.original_ai_classification === "object") {
        if (typeof item.category !== "string" || !/^[a-z0-9_]+$/.test(item.category)) bad();
        p.original_ai_classification = copy(item.original_ai_classification);
        p.category = item.category;
        if (item.semantic_review_status === "manual_override") p.semantic_review_status = "manual_override";
      }
      if (Array.isArray(item.alternative_semantic_labels)) {
        p.alternative_semantic_labels = copy(item.alternative_semantic_labels);
      }
      if (item.parent_id !== undefined) {
        if (typeof item.parent_id !== "string" || item.parent_id === id) bad();
        p.parent_id = item.parent_id;
      } else {
        delete p.parent_id;
      }
      if (item.supported_by !== undefined && typeof item.supported_by === "string") {
        p.supported_by = item.supported_by;
      }
      return p;
    });
    for (const p of props) {
      if (p.parent_id) {
        if (!ids.has(p.parent_id)) bad();
        const seen = new Set([p.id]);
        let cur = p;
        while (cur?.parent_id) {
          if (seen.has(cur.parent_id)) bad();
          seen.add(cur.parent_id);
          cur = props.find(x => x.id === cur.parent_id);
        }
      }
    }
    for (const p of m.props) {
      if (p.parent_id && !ids.has(p.parent_id)) delete p.parent_id;
      if (p.supported_by && !ids.has(p.supported_by)) delete p.supported_by;
      if (p.attached_to && !ids.has(p.attached_to)) delete p.attached_to;
    }
    for (const p of [...m.props]) if (!ids.has(p.id)) remove(m,p.id);
    m.props = props;
    // Replay manual openings, edits, hinge/swing changes, and removals safely.
    const usedOpeningIds = new Set();
    for (const w of m.walls) {
      const srcWall = data.walls?.find(x => x.id === w.id);
      if (!srcWall) bad();
      const wlen = length(w), ceil = m.ceiling_height_m ?? 2.65;
      const nextOpenings = [];
      for (const input of srcWall.openings ?? []) {
        const baseOp = (w.openings ?? []).find(o => o.id === input.id);
        const isManualNew = !baseOp && /^(Door|Window)_Manual_0*[1-9]\d*$/.test(input.id) &&
          ["manual_created", "manual_confirmed"].includes(input.source);
        if (!baseOp && !isManualNew) bad();
        if (usedOpeningIds.has(input.id)) bad();
        usedOpeningIds.add(input.id);
        const op = baseOp ? copy(baseOp) : copy(input);
        if (baseOp && (input.source === "manual_confirmed" || input.source === "manual_created")) {
          const off = Number(input.offset_m), ow = Number(input.width_m), oh = Number(input.height_m), os = Number(input.sill_m ?? 0);
          if (![off, ow, oh, os].every(Number.isFinite) || ow < 0.30 || oh < 0.30 || off < 0.05 || os < 0 ||
              off + ow > wlen - 0.05 || os + oh > ceil - 0.05) bad();
          op.offset_m = off; op.width_m = ow; op.height_m = oh; op.sill_m = os;
          op.source = input.source;
          if (["left", "right"].includes(input.hinge_side)) { op.hinge_side = input.hinge_side; delete op.signed_angle_deg; }
          if (["inward", "outward"].includes(input.swing_direction)) { op.swing_direction = input.swing_direction; delete op.signed_angle_deg; }
          if (["hinged", "sliding"].includes(input.mechanism)) { op.mechanism = input.mechanism; delete op.signed_angle_deg; }
        }
        if (isManualNew) {
          const off = Number(input.offset_m), ow = Number(input.width_m), oh = Number(input.height_m), os = Number(input.sill_m ?? 0);
          if (!["door", "window"].includes(input.type) ||
              ![off, ow, oh, os].every(Number.isFinite) || ow < 0.30 || oh < 0.30 || off < 0.05 || os < 0 ||
              off + ow > wlen - 0.05 || os + oh > ceil - 0.05) bad();
        }
        if (op.type === "door" && ["closed","open"].includes(input?.initial_state)) op.initial_state = input.initial_state;
        nextOpenings.push(op);
      }
      w.openings = nextOpenings;
    }
    // Validate no overlapping openings on each wall
    for (const w of m.walls) {
      const ops = w.openings ?? [];
      for (let i = 0; i < ops.length; i++) {
        for (let j = i + 1; j < ops.length; j++) {
          const a = ops[i], b = ops[j];
          const as = a.sill_m ?? 0, bs = b.sill_m ?? 0;
          const hOv = Math.min(a.offset_m + a.width_m, b.offset_m + b.width_m) - Math.max(a.offset_m, b.offset_m) > 1e-4;
          const vOv = Math.min(as + a.height_m, bs + b.height_m) - Math.max(as, bs) > 1e-4;
          if (hOv && vOv) bad();
        }
      }
    }
    const allowed = new Set(["Floor","Ceiling",...ids,...m.walls.map(w=>w.id),...openings(m).map(o=>o.id)]);
    if (new Set(data.studio.hidden).size !== data.studio.hidden.length ||
        !data.studio.hidden.every(x => allowed.has(x))) bad();
    m.studio.hidden = [...data.studio.hidden];
    // Tolerate floating point roundoff from repeated uniform calibration.
    const stable = value => JSON.stringify(value, (_, v) => {
      if (typeof v === "number") return Number(v.toPrecision(12));
      if (v && typeof v === "object" && !Array.isArray(v))
        return Object.fromEntries(Object.keys(v).sort().map(k => [k,v[k]]));
      return v;
    });
    if (stable(m) !== stable(data)) bad();
    this.commit(m);
  }
}

/**
 * Plan a non-destructive migration from a saved Studio envelope/scene onto a newer
 * revision of the same room. Matches props by exact ID first, then by same category
 * within `maxMatchDistM`. Never mutates inputs.
 */
export function planSaveMigration(rawSaved, targetManifest, { maxMatchDistM = 0.75 } = {}) {
  const srcScene = rawSaved && typeof rawSaved === "object"
    ? (rawSaved.scene && typeof rawSaved.scene === "object" ? rawSaved.scene : rawSaved)
    : null;
  if (!srcScene || !Array.isArray(srcScene.props)) {
    return { status: "unrecoverable", reason: "Saved payload has no props list.", recoverable: [], unresolved: [], scale_factor: null };
  }
  const targetProps = targetManifest?.props ?? [];
  const usedTargets = new Set();
  const recoverable = [];
  const unresolved = [];

  for (const sp of srcScene.props) {
    if (!sp || !sp.id || !Array.isArray(sp.center_xyz) || !Array.isArray(sp.size_whd)) {
      unresolved.push({ id: sp?.id ?? "unknown", reason: "malformed_saved_prop" });
      continue;
    }
    let match = targetProps.find(tp => tp.id === sp.id && !usedTargets.has(tp.id));
    let matchMode = "exact_id";
    if (!match) {
      let bestDist = maxMatchDistM;
      for (const tp of targetProps) {
        if (usedTargets.has(tp.id)) continue;
        if (String(tp.category).toLowerCase() !== String(sp.category).toLowerCase()) continue;
        const dist = Math.hypot(
          Number(tp.center_xyz[0]) - Number(sp.center_xyz[0]),
          Number(tp.center_xyz[2]) - Number(sp.center_xyz[2]),
        );
        if (dist <= bestDist) {
          bestDist = dist;
          match = tp;
          matchMode = `category_proximity_${dist.toFixed(2)}m`;
        }
      }
    }
    if (!match) {
      unresolved.push({ id: sp.id, category: sp.category, reason: "no_matching_entity_in_target_revision" });
      continue;
    }
    usedTargets.add(match.id);
    const changes = [];
    const moved = Math.hypot(
      Number(match.center_xyz[0]) - Number(sp.center_xyz[0]),
      Number(match.center_xyz[2]) - Number(sp.center_xyz[2]),
    );
    if (moved > 0.02) changes.push("position");
    const resized = [0, 1, 2].some(i => Math.abs(Number(match.size_whd[i]) - Number(sp.size_whd[i])) > 0.02);
    if (resized) changes.push("size");
    if (Math.abs((Number(match.yaw_deg) || 0) - (Number(sp.yaw_deg) || 0)) > 1.0) changes.push("yaw");
    if (Math.abs((Number(match.elevation_m) || 0) - (Number(sp.elevation_m) || 0)) > 0.02) changes.push("elevation");
    if (String(match.category) !== String(sp.category)) changes.push("category");
    if (changes.length > 0) {
      recoverable.push({
        source_id: sp.id,
        target_id: match.id,
        match_mode: matchMode,
        changes,
        pose: {
          x: Number(sp.center_xyz[0]),
          z: Number(sp.center_xyz[2]),
          elevation: Number(sp.elevation_m ?? 0),
          size: sp.size_whd.map(Number),
          yaw: Number(sp.yaw_deg ?? 0),
        },
        category: String(sp.category),
      });
    }
  }
  const srcScale = Number(srcScene.scale_meters_per_unit);
  const tgtScale = Number(targetManifest?.scale_meters_per_unit);
  const scaleDiff = (Number.isFinite(srcScale) && Number.isFinite(tgtScale) && tgtScale > 0)
    ? Math.abs(srcScale - tgtScale) / tgtScale
    : null;
  return {
    status: recoverable.length > 0 ? "migratable" : (unresolved.length > 0 ? "partial_unresolved" : "no_changes"),
    recoverable,
    unresolved,
    source_scale: Number.isFinite(srcScale) ? srcScale : null,
    target_scale: Number.isFinite(tgtScale) ? tgtScale : null,
    scale_rel_diff: scaleDiff !== null ? Number(scaleDiff.toFixed(4)) : null,
  };
}

/** Apply a `planSaveMigration` plan onto a Studio `Project` instance atomically (single undo step). */
export function applySaveMigration(projectInstance, plan) {
  if (!plan || !Array.isArray(plan.recoverable) || plan.recoverable.length === 0) return 0;
  const next = copy(projectInstance.scene);
  let applied = 0;
  for (const r of plan.recoverable) {
    const p = next.props.find(x => x.id === r.target_id);
    if (!p) continue;
    try {
      transform(next, p.id, r.pose);
      if (r.changes.includes("category") && r.category) {
        p.original_category = p.original_category ?? p.category;
        p.category = r.category;
      }
      applied++;
    } catch {
      // Skip individual out-of-bounds migrated edits safely without corrupting the project
    }
  }
  if (applied > 0) projectInstance.commit(next);
  return applied;
}

// Pure, zero-Three.js Studio diagnostics & editing helpers matching Python contracts.
import { area, length, openings, prop, StudioValidationError } from "./project.mjs";

const CROSS_CAT_PAIRS = [
  ["desk", "counter"],
  ["desk", "table"],
  ["refrigerator", "wardrobe"],
  ["cabinet", "bookshelf"],
  ["tv", "monitor"],
];
const SURFACE_HOSTS = new Set(["bed", "desk", "table", "counter", "cabinet", "sofa", "shelf", "bookshelf", "chair"]);

function compatCats(a, b) {
  if (a === b) return true;
  return CROSS_CAT_PAIRS.some(([x, y]) => (a === x && b === y) || (a === y && b === x));
}

function aabbXZ(p) {
  const [x, , z] = p.center_xyz;
  const [w, , d] = p.size_whd;
  const yaw = ((p.yaw_deg ?? 0) * Math.PI) / 180;
  const c = Math.abs(Math.cos(yaw));
  const s = Math.abs(Math.sin(yaw));
  const hx = 0.5 * (c * w + s * d);
  const hz = 0.5 * (s * w + c * d);
  return { x0: x - hx, z0: z - hz, x1: x + hx, z1: z + hz, area: Math.max(0, 2 * hx * 2 * hz) };
}

function boxInterArea(a, b) {
  const ix = Math.max(0, Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0));
  const iz = Math.max(0, Math.min(a.z1, b.z1) - Math.max(a.z0, b.z0));
  return ix * iz;
}

function boxDistXZ(a, b) {
  const dx = Math.max(0, a.x0 - b.x1, b.x0 - a.x1);
  const dz = Math.max(0, a.z0 - b.z1, b.z0 - a.z1);
  return Math.hypot(dx, dz);
}

function pointInPoly(x, z, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [p, q] = poly[i];
    const [r, s] = poly[j];
    if ((q > z) !== (s > z) && x < ((r - p) * (z - q)) / (s - q) + p) inside = !inside;
  }
  return inside;
}

function segBoxDist(x0, z0, x1, z1, box) {
  // Sample along door leaf segment for fast deterministic clearance checks in JS
  const samples = 12;
  let minD = Infinity;
  for (let i = 0; i <= samples; i++) {
    const t = i / samples;
    const x = x0 + (x1 - x0) * t;
    const z = z0 + (z1 - z0) * t;
    const dx = Math.max(0, box.x0 - x, x - box.x1);
    const dz = Math.max(0, box.z0 - z, z - box.z1);
    const d = Math.hypot(dx, dz);
    if (d < minD) minD = d;
  }
  return minD;
}

export function doorLeafSegment(wall, op, poly, fraction = 0) {
  const [a, b] = wall.start_xz;
  const [c, d] = wall.end_xz;
  const wlen = Math.hypot(c - a, d - b);
  const ux = (c - a) / wlen;
  const uz = (d - b) / wlen;
  const right = op.hinge_side === "right";
  const width = op.width_m;
  const px = a + ux * (op.offset_m + (right ? width : 0));
  const pz = b + uz * (op.offset_m + (right ? width : 0));
  const mx = a + ux * (op.offset_m + width / 2);
  const mz = b + uz * (op.offset_m + width / 2);
  const insideLeft = pointInPoly(mx - uz * 0.02, mz + ux * 0.02, poly);
  let sign = insideLeft ? -1 : 1;
  if (right) sign *= -1;
  if (op.swing_direction === "outward") sign *= -1;
  const targetDeg = op.opening_angle_deg ?? 90;
  const theta0 = Math.atan2(uz, ux) + (right ? Math.PI : 0);
  const f = Math.max(0, Math.min(1, fraction));
  if (op.mechanism === "sliding") {
    const dir = theta0 + Math.PI;
    const sx = Math.cos(dir) * width * f;
    const sz = Math.sin(dir) * width * f;
    return {
      x0: px + sx, z0: pz + sz,
      x1: px + Math.cos(theta0) * width + sx,
      z1: pz + Math.sin(theta0) * width + sz,
      angleDeg: 0,
      signedAngleDeg: 0,
    };
  }
  const signedRad = ((sign * targetDeg) * Math.PI) / 180;
  const curTheta = theta0 - signedRad * f;
  return {
    x0: px, z0: pz,
    x1: px + Math.cos(curTheta) * width,
    z1: pz + Math.sin(curTheta) * width,
    angleDeg: targetDeg * f,
    signedAngleDeg: sign * targetDeg * f,
  };
}

export function analyseDoorSweeps(m, { sweepBufferM = 0.065, leafHalfThickM = 0.023 } = {}) {
  const poly = m.floor.polygon_xz;
  const props = (m.props ?? []).map(p => ({ p, box: aabbXZ(p) }));
  const out = {};
  for (const w of m.walls ?? []) {
    for (const op of w.openings ?? []) {
      if (op.type !== "door") continue;
      const targetDeg = op.opening_angle_deg ?? 90;
      const steps = op.mechanism === "sliding" ? 100 : Math.max(10, Math.round(targetDeg));
      const dBot = op.sill_m ?? 0;
      const dTop = dBot + op.height_m;
      const relevant = props.filter(({ p }) => {
        const y0 = p.elevation_m ?? 0;
        const y1 = y0 + p.size_whd[1];
        return y0 < dTop && y1 > dBot && !(p.category === "rug" && p.size_whd[1] <= 0.05);
      });
      let firstHitFrac = null;
      let lastClearFrac = 0;
      let minClear = Infinity;
      const physHits = new Set();
      const bufHits = new Set();
      for (let k = 0; k <= steps; k++) {
        const f = k / steps;
        const seg = doorLeafSegment(w, op, poly, f);
        let hitStep = false;
        for (const { p, box } of relevant) {
          const d = segBoxDist(seg.x0, seg.z0, seg.x1, seg.z1, box);
          const clear = Math.max(0, d - leafHalfThickM);
          if (clear < minClear) minClear = clear;
          if (d <= leafHalfThickM) {
            hitStep = true;
            physHits.add(p.id);
          } else if (d <= leafHalfThickM + sweepBufferM) {
            bufHits.add(p.id);
          }
        }
        if (hitStep && firstHitFrac === null) firstHitFrac = f;
        if (!hitStep && firstHitFrac === null) lastClearFrac = f;
      }
      const bufferOnly = [...bufHits].filter(id => !physHits.has(id)).sort();
      const physList = [...physHits].sort();
      out[op.id] = {
        wall_id: w.id,
        mechanism: op.mechanism ?? "hinged",
        target_angle_deg: op.mechanism === "sliding" ? null : targetDeg,
        first_collision_deg: firstHitFrac !== null && op.mechanism !== "sliding" ? Number((firstHitFrac * targetDeg).toFixed(1)) : null,
        max_achievable_angle_deg: op.mechanism === "sliding" ? null : Number(((firstHitFrac === null ? 1 : lastClearFrac) * targetDeg).toFixed(1)),
        min_clearance_m: Number.isFinite(minClear) ? Number(minClear.toFixed(4)) : null,
        physical_blocking_entities: physList,
        buffer_only_entities: bufferOnly,
        classification: physList.length ? "physically_obstructed" : bufferOnly.length ? "buffer_warning_only" : "clear",
      };
    }
  }
  return out;
}

export function analyzeDuplicates(props) {
  const shapes = (props ?? []).map(p => ({ p, box: aabbXZ(p) }));
  const dups = [];
  for (let i = 0; i < shapes.length; i++) {
    for (let j = i + 1; j < shapes.length; j++) {
      const a = shapes[i], b = shapes[j];
      if (!compatCats(a.p.category, b.p.category)) continue;
      const inter = boxInterArea(a.box, b.box);
      if (inter <= 1e-4) continue;
      const iou = inter / Math.max(1e-6, a.box.area + b.box.area - inter);
      if (iou < 0.78) continue;
      const ya0 = a.p.elevation_m ?? 0, yb0 = b.p.elevation_m ?? 0;
      const ha = a.p.size_whd[1], hb = b.p.size_whd[1];
      const vOv = Math.min(ya0 + ha, yb0 + hb) - Math.max(ya0, yb0);
      if (vOv <= 0.01) continue;
      const vFrac = vOv / Math.max(1e-6, Math.min(ha, hb));
      if (vFrac >= 0.78 && Math.abs(ya0 - yb0) <= 0.08) {
        dups.push({ a: a.p.id, b: b.p.id, iou: Number(iou.toFixed(3)), categories: [a.p.category, b.p.category] });
      }
    }
  }
  return dups;
}

export function inferSupportRelations(props, walls = []) {
  const shapes = (props ?? []).map(p => ({ p, box: aabbXZ(p) }));
  return (props ?? []).map(p => {
    const elev = p.elevation_m ?? 0;
    if (elev <= 0.035) return { entity_id: p.id, relation: "resting_on_floor", supported_by: "Floor", gap_m: elev };
    if (p.parent_id || p.supported_by || p.attached_to) {
      return { entity_id: p.id, relation: "explicit_link", supported_by: p.parent_id ?? p.supported_by ?? p.attached_to, gap_m: null };
    }
    const sp = shapes.find(s => s.p.id === p.id).box;
    let best = null, bestScore = Infinity;
    for (const { p: q, box: sq } of shapes) {
      if (q.id === p.id) continue;
      const gap = elev - ((q.elevation_m ?? 0) + q.size_whd[1]);
      if (Math.abs(gap) > 0.055) continue;
      const dist = boxDistXZ(sp, sq);
      if (dist > 0.16) continue;
      const score = dist + (SURFACE_HOSTS.has(q.category) ? 0 : 0.08);
      if (score < bestScore) { bestScore = score; best = { entity_id: p.id, relation: dist === 0 ? "resting_on_prop" : "resting_on_prop_near_edge", supported_by: q.id, gap_m: Number(gap.toFixed(3)) }; }
    }
    if (best) return best;
    const [cx, , cz] = p.center_xyz;
    let bestWall = null, bestWDist = Infinity;
    for (const w of walls ?? []) {
      const [x0, z0] = w.start_xz, [x1, z1] = w.end_xz;
      const wl = Math.hypot(x1 - x0, z1 - z0);
      if (wl < 1e-4) continue;
      const ux = (x1 - x0) / wl, uz = (z1 - z0) / wl;
      const t = Math.max(0, Math.min(wl, (cx - x0) * ux + (cz - z0) * uz));
      const d = Math.hypot(cx - (x0 + ux * t), cz - (z0 + uz * t));
      if (d < bestWDist) { bestWDist = d; bestWall = w.id; }
    }
    if (bestWall && bestWDist <= 0.30) return { entity_id: p.id, relation: "wall_mounted_candidate", supported_by: bestWall, gap_m: Number(elev.toFixed(3)) };
    return { entity_id: p.id, relation: "unverified", supported_by: null, gap_m: Number(elev.toFixed(3)) };
  });
}

export function evaluateQualityGates(m, { baselineManifest = null, qualityReport = null, openingDiagnostics = null, maxAreaDriftWarningPct = 15.0, maxAreaDriftFailPct = 65.0 } = {}) {
  const gates = [];
  const add = (gate, status, detail, affected = []) => gates.push({ gate, status, detail, affected });
  const a = area(m.floor.polygon_xz);
  add("floor_geometry", a > 0.5 ? "passed" : "failed", `Floor area ${a.toFixed(2)} m²`, ["Floor"]);
  if (!baselineManifest) {
    add("floor_area_drift", "unverified", "No baseline manifest supplied.", []);
  } else {
    const ba = area(baselineManifest.floor.polygon_xz);
    const pct = ((a - ba) / Math.max(ba, 1e-6)) * 100.0;
    const st = Math.abs(pct) > maxAreaDriftFailPct ? "failed" : Math.abs(pct) > maxAreaDriftWarningPct ? "warning" : "passed";
    add("floor_area_drift", st, `Area changed by ${pct >= 0 ? "+" : ""}${pct.toFixed(2)}% vs baseline.`, ["Floor"]);
  }
  const ops = openings(m);
  const doors = ops.filter(o => o.type === "door");
  const wins = ops.filter(o => o.type === "window");
  if (!baselineManifest) {
    add("opening_retention", doors.length || wins.length ? "passed" : "warning",
      `${doors.length} door(s), ${wins.length} window(s)`, ops.map(o => o.id));
  } else {
    const bOps = openings(baselineManifest);
    const bd = bOps.filter(o => o.type === "door").length;
    const bw = bOps.filter(o => o.type === "window").length;
    const lost = doors.length < bd || wins.length < bw;
    add("opening_retention", lost ? "failed" : "passed",
      `${lost ? "Lost" : "Retained"} openings: doors ${bd}->${doors.length}, windows ${bw}->${wins.length}.`,
      ops.map(o => o.id));
  }
  const meas = m.studio?.measurement || m.studio?.calibration_references?.length;
  add("metric_scale", meas ? "passed" : "manual_review_required",
    meas ? `User-confirmed (${m.calibration_source})` : `Inferred prior (${m.calibration_source ?? "unknown"}) — measure a reference length`, []);
  const dups = analyzeDuplicates(m.props);
  add("duplicate_objects", dups.length ? "warning" : "passed",
    dups.length ? `${dups.length} suspected multi-label duplicate(s)` : "No cross-category duplicates",
    dups.flatMap(d => [d.a, d.b]));
  const rels = inferSupportRelations(m.props, m.walls);
  const unv = rels.filter(r => r.relation === "unverified").map(r => r.entity_id);
  add("object_support", unv.length ? "warning" : "passed",
    unv.length ? `${unv.length} elevated prop(s) unverified` : "All props grounded/supported/wall-mounted", unv);
  const sweeps = analyseDoorSweeps(m);
  const phys = Object.entries(sweeps).filter(([, s]) => s.classification === "physically_obstructed").map(([id]) => id);
  const buf = Object.entries(sweeps).filter(([, s]) => s.classification === "buffer_warning_only").map(([id]) => id);
  add("door_sweep_clearance", phys.length || buf.length ? "warning" : "passed",
    phys.length ? `Physical collision: ${phys.join(", ")}` : buf.length ? `Sweep buffer only: ${buf.join(", ")}` : "All doors clear 0°–90°",
    [...phys, ...buf]);
  const hints = openingDiagnostics?.curtained_window_hints ?? m.reconstruction_meta?.curtained_window_hints ?? [];
  add("occluded_window_review", hints.length ? "manual_review_required" : "passed",
    hints.length ? `${hints.length} curtained window hint(s) (manual review)` : "No pending occluded window hints",
    hints.map(h => h.wall_id));
  const bd = openingDiagnostics?.boundary_diagnostics;
  const unc = bd ? (bd.cells ?? []).filter(c => String(c.status ?? "").startsWith("borderline_")).length : 0;
  add("boundary_uncertainty", bd ? (unc ? "warning" : "passed") : "unverified",
    bd ? `${unc} borderline cell(s) promoted by evidence` : "No boundary diagnostics loaded", []);
  if (!qualityReport) {
    add("export_integrity", "unverified", "No quality report / GLB export check supplied.", []);
  } else {
    const crit = qualityReport.critical_errors ?? [];
    add("export_integrity", crit.length ? "failed" : "passed",
      crit.length ? `${crit.length} critical validation/export error(s).` : "Zero critical validation/export errors.",
      crit.flatMap(c => c.affected_ids ?? []));
  }
  const overall = gates.some(g => g.status === "failed") ? "failed"
    : gates.some(g => g.status === "manual_review_required") ? "manual_review_required"
    : gates.some(g => g.status === "warning") ? "warning"
    : gates.some(g => g.status === "unverified") ? "unverified" : "passed";
  return { overall_status: overall, gate_count: gates.length, gates, sweeps, duplicates: dups, supports: rels, window_hints: hints };
}

export function weightedMedian(values, weights) {
  if (!values.length || values.length !== weights.length) throw Error("Invalid weighted median inputs");
  const pairs = values.map((v, i) => ({ v, w: weights[i] })).sort((a, b) => a.v - b.v);
  const total = pairs.reduce((s, x) => s + x.w, 0);
  if (!(total > 0) || pairs.some(x => !Number.isFinite(x.v) || !(x.w > 0))) throw Error("Weights must be positive finite numbers");
  let cum = 0;
  for (let i = 0; i < pairs.length; i++) {
    cum += pairs[i].w / total;
    if (Math.abs(cum - 0.5) <= 1e-12 && i + 1 < pairs.length) return 0.5 * (pairs[i].v + pairs[i + 1].v);
    if (cum >= 0.5) return pairs[i].v;
  }
  return pairs[pairs.length - 1].v;
}

export function calibrateMultiReference(refs) {
  if (!Array.isArray(refs) || !refs.length) throw Error("Add at least one reference measurement.");
  const scales = [], weights = [];
  for (const r of refs) {
    if (!(r.measured_m > 0) || !(r.base_m > 0)) throw Error(`Invalid reference values for ${r.id}`);
    scales.push(r.measured_m / r.base_m);
    weights.push(r.weight > 0 ? r.weight : 1);
  }
  const factor = weightedMedian(scales, weights);
  const minS = Math.min(...scales), maxS = Math.max(...scales);
  const spread = (maxS - minS) / factor;
  const residuals = refs.map((r, i) => ({
    id: r.id,
    measured_m: r.measured_m,
    predicted_m: Number((r.base_m * factor).toFixed(4)),
    error_m: Number((r.base_m * factor - r.measured_m).toFixed(4)),
  }));
  return { factor, conflict: scales.length >= 2 && spread > 0.18, spread: Number(spread.toFixed(4)), residuals };
}

export function addManualOpening(m, { wall_id, type = "window", offset_m, width_m, height_m, sill_m = 0.9, hinge_side = "left", swing_direction = "inward", provenance = "manual_created" }) {
  const wall = m.walls.find(w => w.id === wall_id);
  if (!wall) throw new StudioValidationError("Select a valid wall.", wall_id);
  const wlen = length(wall);
  const off = Number(offset_m), w = Number(width_m), h = Number(height_m), sill = type === "door" ? 0 : Number(sill_m);
  const ceil = m.ceiling_height_m ?? 2.65;
  if (![off, w, h, sill].every(Number.isFinite) || w < 0.30 || h < 0.30 || off < 0.05 || sill < 0)
    throw new StudioValidationError("Opening dimensions or corner clearance invalid.", wall_id);
  if (off + w > wlen - 0.05) throw new StudioValidationError("Opening extends past wall corner.", wall_id);
  if (sill + h > ceil - 0.05) throw new StudioValidationError("Opening exceeds ceiling height.", wall_id);
  wall.openings ??= [];
  const overlaps = wall.openings.some(o => {
    const oSill = o.sill_m ?? 0;
    const hOv = Math.min(off + w, o.offset_m + o.width_m) - Math.max(off, o.offset_m) > 1e-4;
    const vOv = Math.min(sill + h, oSill + o.height_m) - Math.max(sill, oSill) > 1e-4;
    return hOv && vOv;
  });
  if (overlaps) throw new StudioValidationError("Opening overlaps an existing opening on this wall.", wall_id);
  const used = new Set(openings(m).map(o => o.id));
  const prefix = type === "door" ? "Door_Manual_" : "Window_Manual_";
  let n = 1;
  while (used.has(prefix + String(n).padStart(2, "0"))) n++;
  const id = prefix + String(n).padStart(2, "0");
  const op = {
    id, type, offset_m: Number(off.toFixed(3)), width_m: Number(w.toFixed(3)),
    height_m: Number(h.toFixed(3)), sill_m: Number(sill.toFixed(3)),
    source: provenance,
    ...(type === "door" ? { hinge_side, swing_direction, mechanism: "hinged", initial_state: "closed", interactable: true, locked: false } : {}),
  };
  wall.openings.push(op);
  return op;
}

export function attachParent(m, childId, parentId) {
  const child = prop(m, childId);
  if (!child) throw new StudioValidationError("Select child furniture first.", childId);
  if (!parentId) { delete child.parent_id; return; }
  const parent = prop(m, parentId);
  if (!parent || childId === parentId) throw new StudioValidationError("Select a different valid parent prop.", parentId);
  // Prevent cycles
  let cur = parent;
  while (cur?.parent_id) {
    if (cur.parent_id === childId) throw new StudioValidationError("Circular parent-child link rejected.", parentId);
    cur = prop(m, cur.parent_id);
  }
  child.parent_id = parentId;
}

export function collectDescendants(m, rootId) {
  const out = [];
  const queue = [rootId];
  const seen = new Set([rootId]);
  while (queue.length) {
    const pid = queue.shift();
    for (const p of m.props ?? []) {
      if (p.parent_id === pid && !seen.has(p.id)) {
        seen.add(p.id);
        out.push(p.id);
        queue.push(p.id);
      }
    }
  }
  return out;
}

export function moveWithChildren(m, rootId, dx, dz, dy = 0) {
  const ids = [rootId, ...collectDescendants(m, rootId)];
  for (const id of ids) {
    const p = prop(m, id);
    if (!p) continue;
    p.center_xyz = [p.center_xyz[0] + dx, p.center_xyz[1] + dy, p.center_xyz[2] + dz];
    if ("elevation_m" in p) p.elevation_m = (p.elevation_m ?? 0) + dy;
  }
  return ids;
}

export function detectReconstructionMode(m) {
  const studio = m?.studio ?? {};
  const refs = Array.isArray(studio.calibration_references) ? studio.calibration_references : [];
  const meas = studio.measurement;
  const calSrc = String(m?.calibration_source ?? "").toLowerCase();
  const explicit = m?.reconstruction_meta?.mode_info?.mode;

  if (refs.length >= 2) return { mode: "mode_c_precision", label: "Mode C · Precision", automatic_ai_only: false, reference_count: refs.length };
  if (refs.length === 1) return { mode: "mode_b_assisted", label: "Mode B · Assisted", automatic_ai_only: false, reference_count: 1 };
  if (meas && typeof meas === "object") {
    const n = Number.isInteger(meas.reference_count) ? meas.reference_count : 1;
    return n >= 2
      ? { mode: "mode_c_precision", label: "Mode C · Precision", automatic_ai_only: false, reference_count: n }
      : { mode: "mode_b_assisted", label: "Mode B · Assisted", automatic_ai_only: false, reference_count: 1 };
  }
  if (calSrc.includes("multi_reference") || calSrc.includes("precision") || (m?.reconstruction_meta?.shape_adjustments?.length ?? 0) > 0 || explicit === "mode_c_precision") {
    return { mode: "mode_c_precision", label: "Mode C · Precision", automatic_ai_only: false, reference_count: 0 };
  }
  if (["manual_scale", "manual_reference", "assisted_single_reference"].includes(calSrc) || explicit === "mode_b_assisted") {
    return { mode: "mode_b_assisted", label: "Mode B · Assisted", automatic_ai_only: false, reference_count: 1 };
  }
  return { mode: "mode_a_automatic", label: "Mode A · Automatic", automatic_ai_only: true, reference_count: 0 };
}

export function summarizeScaleUncertainty(m) {
  const modeInfo = detectReconstructionMode(m);
  const su = m?.reconstruction_meta?.scale_uncertainty;
  if (!modeInfo.automatic_ai_only) {
    const conflict = Boolean(m?.studio?.measurement?.conflict);
    return {
      ...modeInfo,
      confidence_level: conflict ? "low" : (modeInfo.mode === "mode_c_precision" ? "high" : "medium"),
      summary: conflict ? "Calibrated (conflicting references — review)" : `Calibrated (${modeInfo.reference_count || "manual"} ref)`,
    };
  }
  if (su && su.scale_ci90_low != null && su.scale_ci90_high != null) {
    const pct = su.uncertainty_rel_1sigma != null ? `~±${(su.uncertainty_rel_1sigma * 100).toFixed(0)}% est.` : "";
    return {
      ...modeInfo,
      confidence_level: su.confidence_level ?? "low",
      interval_kind: su.interval_kind ?? "estimated_uncertainty_interval_uncalibrated",
      summary: `Uncalibrated scale ${pct} (est. range ${su.scale_ci90_low.toFixed(2)}–${su.scale_ci90_high.toFixed(2)} m/u)` + (su.conflict_detected ? " · conflict" : ""),
    };
  }
  return {
    ...modeInfo,
    confidence_level: "unverified",
    summary: "Estimated from priors (not tape-measured)",
  };
}

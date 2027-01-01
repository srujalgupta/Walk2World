import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import {
  parseToMeters, formatLength,
  applyMultiReferenceCalibration, resetCalibrationToBase,
  updateOpening, removeOpeningById, toggleDoorHinge, toggleDoorSwing, buildWallCutoutSpec,
  reclassifyProp, mergeDuplicateProps, transformWithChildren,
  isWalkPositionClear, selectWalkthroughSpawn, selectInformativeOverviewCandidate, formatActiveVersionLabel, measureForwardSightline, scoreWalkthroughViewpoint, scoreCameraFrustumComposition,
  createProjectEnvelope, parseProjectEnvelope, pushBackupSnapshot, listBackupSnapshots,
  setPropRoomOwnership, restorePropToBase, restoreRejectedCandidate, setPropSupport, computeVersionDiff,
} from "../viewer/editor.mjs";
import { Project, doorAngle, planSaveMigration, applySaveMigration } from "../viewer/project.mjs";
import { attachParent, addManualOpening, detectReconstructionMode, summarizeScaleUncertainty } from "../viewer/diagnostics.mjs";

const sample = JSON.parse(readFileSync("schemas/sample_manifest.json", "utf8"));

test("unit conversion and drift-free multi-reference calibration", () => {
  assert.equal(parseToMeters(205, "cm"), 2.05);
  assert.equal(parseToMeters(2050, "mm"), 2.05);
  assert.equal(formatLength(2.05, "cm"), "205.0 cm");

  const base = structuredClone(sample);
  const m = structuredClone(sample);
  const r1 = applyMultiReferenceCalibration(m, base, [
    { id: "wall_0", base_m: 4.2, measured_m: 4.62, weight: 1 },
    { id: "door_h", base_m: 2.0, measured_m: 2.20, weight: 1 },
  ]);
  assert.ok(Math.abs(r1.factor - 1.1) < 1e-6);
  // Repeat calibration with identical refs must NOT drift cumulatively
  applyMultiReferenceCalibration(m, base, [
    { id: "wall_0", base_m: 4.2, measured_m: 4.62, weight: 1 },
    { id: "door_h", base_m: 2.0, measured_m: 2.20, weight: 1 },
  ]);
  assert.ok(Math.abs(m.scale_meters_per_unit / base.scale_meters_per_unit - 1.1) < 1e-9);
  resetCalibrationToBase(m, base);
  assert.ok(Math.abs(m.scale_meters_per_unit - base.scale_meters_per_unit) < 1e-9);
});

test("opening move, resize, hinge/swing toggle, cutout spec and remove", () => {
  const m = structuredClone(sample);
  const doorId = m.walls[0].openings[0].id;
  updateOpening(m, doorId, { offset_m: 0.6, width_m: 0.95 });
  assert.equal(m.walls[0].openings[0].offset_m, 0.6);
  assert.equal(toggleDoorHinge(m, doorId), "right");
  assert.equal(toggleDoorSwing(m, doorId), "outward");
  const spec = buildWallCutoutSpec(m.walls[0], m.ceiling_height_m);
  assert.equal(spec.holes.length, 1);
  assert.equal(spec.holes[0].x0, 0.6);
  assert.throws(() => updateOpening(m, doorId, { offset_m: 3.9, width_m: 0.95 }));
  removeOpeningById(m, doorId);
  assert.equal(m.walls[0].openings.length, 0);
});

test("semantic reclassify, duplicate merge, and nested parent-child rotation/scale", () => {
  const m = structuredClone(sample);
  const [a, b, c] = m.props;
  // Reclassify keeps original AI label
  const origCat = a.category;
  reclassifyProp(m, a.id, "laptop");
  assert.equal(a.category, "laptop");
  assert.equal(a.original_ai_classification.category, origCat);
  reclassifyProp(m, a.id, "notebook_pc");
  assert.equal(a.original_ai_classification.category, origCat);

  // Nested chain a -> b -> c
  attachParent(m, b.id, a.id);
  attachParent(m, c.id, b.id);
  const b0 = [...b.center_xyz];
  const moved = transformWithChildren(m, a.id, { dx: 1.0, dz: 0.0, dYawDeg: 90, scaleFactor: 1.0 });
  assert.equal(moved.length, 3);
  assert.notEqual(b.center_xyz[0], b0[0]);

  // Duplicate merge reparents children safely and cleans up orphaned texture entries
  const dup = structuredClone(b);
  dup.id = "Dup_Temp";
  m.props.push(dup);
  m.realistic_textures = { props: { [dup.id]: { albedo: "x.png" } }, triposr_crops: { [dup.id]: "c.png" } };
  mergeDuplicateProps(m, b.id, dup.id);
  assert.equal(m.props.some(p => p.id === dup.id), false);
  assert.equal(m.realistic_textures.props[dup.id], undefined);
  assert.equal(m.realistic_textures.triposr_crops[dup.id], undefined);
  assert.ok(b.alternative_semantic_labels.some(x => x.merged_from_id === dup.id));
});

test("walkthrough collision blocks walls and outside floor, allows clear center", () => {
  const m = structuredClone(sample);
  m.props = [];
  assert.equal(isWalkPositionClear(m, 0, 0).clear, true);
  assert.equal(isWalkPositionClear(m, 50, 50).reason, "outside_floor");
  assert.equal(isWalkPositionClear(m, 0, m.walls[0].start_xz[1]).reason, "wall");
});

test("versioned project envelope, v1 migration, and backup ring recovery", () => {
  const env = createProjectEnvelope(sample, { label: "test_save" });
  const loadedV2 = parseProjectEnvelope(JSON.stringify(env), sample.room_id);
  assert.equal(loadedV2.version, 2);
  const loadedV1 = parseProjectEnvelope(JSON.stringify(sample), sample.room_id);
  assert.equal(loadedV1.version, 1);
  assert.throws(() => parseProjectEnvelope("not-json", sample.room_id));
  assert.throws(() => parseProjectEnvelope(JSON.stringify(env), "other_room"));

  const mem = new Map();
  const storage = { getItem: k => mem.get(k) ?? null, setItem: (k, v) => mem.set(k, v) };
  for (let i = 0; i < 7; i++) pushBackupSnapshot(storage, "w2w:test", sample, { maxSlots: 5 });
  assert.equal(listBackupSnapshots(storage, "w2w:test").length, 5);
});

test("Project.restore round-trips multi-ref calibration, manual cutouts, hinge flip, reclassify, merge and nested parent_id", () => {
  const p = new Project(sample);
  const [a, b, c] = sample.props;
  const doorId = sample.walls[0].openings[0].id;
  // Reclassify, attach nested parent, merge duplicate
  p.edit(m => reclassifyProp(m, a.id, "laptop"));
  p.edit(m => attachParent(m, b.id, a.id));
  p.edit(m => {
    const dup = structuredClone(b);
    dup.id = "Dup_Temp";
    m.props.push(dup);
    mergeDuplicateProps(m, b.id, dup.id);
  });
  // Add manual window cutout on Wall_01
  p.edit(m => addManualOpening(m, {
    wall_id: m.walls[0].id, type: "window", offset_m: 2.2, width_m: 0.7, height_m: 0.9, sill_m: 0.9,
  }));
  // Flip door hinge & swing and ensure stale signed_angle_deg cannot freeze doorAngle
  p.edit(m => {
    const op = m.walls[0].openings[0];
    op.signed_angle_deg = 90;
    op.initial_state = "open";
    toggleDoorHinge(m, doorId);
    toggleDoorSwing(m, doorId);
  });
  // Multi-ref calibration
  p.edit(m => applyMultiReferenceCalibration(m, p.base, [
    { id: m.walls[0].id, base_m: 4.2, measured_m: 4.41, weight: 1 },
    { id: doorId, base_m: 2.0, measured_m: 2.10, weight: 1 },
  ]));
  const env = createProjectEnvelope(p.scene, { label: "e2e" });
  const reloaded = new Project(sample);
  const parsed = parseProjectEnvelope(JSON.stringify(env), sample.room_id);
  reloaded.restore(parsed.scene);
  assert.equal(reloaded.scene.props.find(x => x.id === a.id).category, "laptop");
  assert.equal(reloaded.scene.props.find(x => x.id === a.id).original_ai_classification.category, a.category);
  assert.equal(reloaded.scene.props.find(x => x.id === b.id).parent_id, a.id);
  assert.ok(reloaded.scene.walls[0].openings.some(o => o.source === "manual_created"));
  assert.equal(reloaded.scene.walls[0].openings[0].signed_angle_deg, undefined);
  assert.equal(Math.abs(doorAngle(reloaded.scene, doorId)), 90);
  assert.ok(Math.abs(reloaded.factor - 1.05) < 1e-6);

  // Overlapping opening in corrupted import must be rejected
  const badOverlap = structuredClone(reloaded.scene);
  badOverlap.walls[0].openings.push({
    id: "Window_Manual_99", type: "window", source: "manual_created",
    offset_m: 2.3, width_m: 0.7, height_m: 0.9, sill_m: 0.9,
  });
  assert.throws(() => new Project(sample).restore(badOverlap));
  // Circular parent_id must be rejected
  const badCycle = structuredClone(reloaded.scene);
  badCycle.props.find(x => x.id === a.id).parent_id = b.id;
  assert.throws(() => new Project(sample).restore(badCycle));
  // Stale Prop ID sanity (keep c unused check clean)
  assert.ok(reloaded.scene.props.some(x => x.id === c.id));
});

test("detectReconstructionMode and summarizeScaleUncertainty distinguish Modes A/B/C", () => {
  const m = structuredClone(sample);
  // Sample carries manual_reference -> Mode B by default
  assert.equal(detectReconstructionMode(m).mode, "mode_b_assisted");

  m.calibration_source = "door_height_2.05m";
  const modeA = summarizeScaleUncertainty(m);
  assert.equal(modeA.mode, "mode_a_automatic");
  assert.equal(modeA.automatic_ai_only, true);
  assert.equal(modeA.confidence_level, "unverified");

  m.studio = { version: 1, hidden: [], calibration_references: [{ id: "d1", measured_m: 2.05, base_m: 2.0 }] };
  const modeB = detectReconstructionMode(m);
  assert.equal(modeB.mode, "mode_b_assisted");
  assert.equal(modeB.automatic_ai_only, false);

  m.studio.calibration_references.push({ id: "w1", measured_m: 3.5, base_m: 3.4 });
  const modeC = detectReconstructionMode(m);
  assert.equal(modeC.mode, "mode_c_precision");
  assert.equal(modeC.reference_count, 2);
});

test("planSaveMigration and applySaveMigration recover compatible edits safely", () => {
  const target = structuredClone(sample);
  const saved = structuredClone(sample);
  const bed = saved.props[0];
  bed.center_xyz[0] += 0.25;
  bed.original_category = bed.category;
  // Rename prop to verify category+proximity fallback matching, plus add an orphan prop
  const origBedId = bed.id;
  bed.id = "LegacyBed_99";
  saved.props.push({ id: "DeletedProp_01", category: "lamp", center_xyz: [9, 0.5, 9], size_whd: [0.3, 0.8, 0.3], elevation_m: 0, yaw_deg: 0 });
  saved.scale_meters_per_unit = (target.scale_meters_per_unit ?? 1) * 1.05;

  const plan = planSaveMigration({ walk2world_studio_project: true, scene: saved }, target);
  assert.equal(plan.status, "migratable");
  assert.equal(plan.recoverable.length, 1);
  assert.equal(plan.recoverable[0].target_id, origBedId);
  assert.match(plan.recoverable[0].match_mode, /^category_proximity_/);
  assert.equal(plan.unresolved.length, 1);
  assert.equal(plan.unresolved[0].id, "DeletedProp_01");

  const proj = new Project(target);
  const applied = applySaveMigration(proj, plan);
  assert.equal(applied, 1);
  assert.ok(Math.abs(proj.scene.props.find(p => p.id === origBedId).center_xyz[0] - bed.center_xyz[0]) < 1e-3);
  proj.undo();
  assert.ok(Math.abs(proj.scene.props.find(p => p.id === origBedId).center_xyz[0] - target.props[0].center_xyz[0]) < 1e-3);
});

test("selectWalkthroughSpawn avoids L-shaped concave corner wall and faces open interior sightline", () => {
  if (existsSync("outputs/room_02/scene_manifest.json")) {
    const kitchen = JSON.parse(readFileSync("outputs/room_02/scene_manifest.json", "utf8"));
    const spK = selectWalkthroughSpawn(kitchen);
    assert.equal(spK.clear, true);
    assert.ok(spK.sightline_m >= 1.2, `Expected >=1.2m clear kitchen sightline, got ${spK.sightline_m}`);
    assert.equal(isWalkPositionClear(kitchen, spK.x, spK.z, 0.28).clear, true);
    assert.ok(measureForwardSightline(kitchen, spK.x, spK.z, spK.yaw) >= 1.2);
  }

  // Synthetic concave L-shape where vertex-average centroid lands OUTSIDE the floor polygon
  const concave = {
    floor: { y: 0, polygon_xz: [[0, 0], [4, 0], [4, 1], [1, 1], [1, 4], [0, 4]] },
    ceiling_height_m: 2.6,
    walls: [
      { id: "W1", start_xz: [0, 0], end_xz: [4, 0], thickness_m: 0.14, openings: [] },
      { id: "W2", start_xz: [4, 0], end_xz: [4, 1], thickness_m: 0.14, openings: [] },
      { id: "W3", start_xz: [4, 1], end_xz: [1, 1], thickness_m: 0.14, openings: [] },
      { id: "W4", start_xz: [1, 1], end_xz: [1, 4], thickness_m: 0.14, openings: [] },
      { id: "W5", start_xz: [1, 4], end_xz: [0, 4], thickness_m: 0.14, openings: [] },
      { id: "W6", start_xz: [0, 4], end_xz: [0, 0], thickness_m: 0.14, openings: [] },
    ],
    props: [],
  };
  const spC = selectWalkthroughSpawn(concave);
  assert.equal(spC.clear, true);
  assert.equal(isWalkPositionClear(concave, spC.x, spC.z, 0.28).clear, true);
});

test("scoreWalkthroughViewpoint prefers informative furniture/openings over bare wing wall", () => {
  const lroom = {
    floor: { y: 0, polygon_xz: [[0, 0], [5, 0], [5, 2], [2, 2], [2, 5], [0, 5]] },
    ceiling_height_m: 2.6,
    walls: [
      { id: "W0", start_xz: [0, 0], end_xz: [5, 0], thickness_m: 0.14, openings: [{ id: "Win_1", type: "window", offset_m: 1.0, width_m: 1.2, height_m: 1.1, sill_m: 0.9 }] },
      { id: "W1", start_xz: [5, 0], end_xz: [5, 2], thickness_m: 0.14, openings: [] },
      { id: "W2", start_xz: [5, 2], end_xz: [2, 2], thickness_m: 0.14, openings: [] },
      { id: "W3", start_xz: [2, 2], end_xz: [2, 5], thickness_m: 0.14, openings: [] },
      { id: "W4", start_xz: [2, 5], end_xz: [0, 5], thickness_m: 0.14, openings: [] },
      { id: "W5", start_xz: [0, 5], end_xz: [0, 0], thickness_m: 0.14, openings: [] },
    ],
    props: [
      { id: "C1", category: "counter", center_xyz: [1.0, 0.45, 0.4], size_whd: [1.2, 0.9, 0.55], elevation_m: 0, yaw_deg: 0 },
      { id: "S1", category: "sink", center_xyz: [1.6, 0.9, 0.4], size_whd: [0.5, 0.2, 0.45], elevation_m: 0.85, yaw_deg: 0 },
      { id: "F1", category: "refrigerator", center_xyz: [0.4, 0.9, 1.5], size_whd: [0.6, 1.8, 0.6], elevation_m: 0, yaw_deg: 0 },
    ],
  };
  // Looking north toward counter/sink/window (yaw=0 -> -Z) vs looking south into bare wing wall (yaw=PI -> +Z)
  const towardFurniture = scoreWalkthroughViewpoint(lroom, 1.1, 2.2, 0);
  const towardBareWall = scoreWalkthroughViewpoint(lroom, 1.1, 2.2, Math.PI);
  assert.ok(towardFurniture.visible_props >= 2);
  assert.equal(towardBareWall.visible_props, 0);
  assert.ok(towardFurniture.viewpoint_score > towardBareWall.viewpoint_score);
});

test("V2.6.1 room ownership, support, restore base, and rejected candidate restore", () => {
  const base = {
    room_id: "test_r",
    reconstruction_meta: {
      engine_version: "2.6.1",
      rejected_semantic_candidates: [
        { id: "Ghost_1", category: "stove", center_xyz: [0, 1.8, 0], size_whd: [0.5, 0.5, 0.5], yaw_deg: 0, semantic_decision_state: "rejected_with_evidence" },
      ],
    },
    floor: { y: 0, polygon_xz: [[0, 0], [4, 0], [4, 4], [0, 4]] },
    walls: [],
    props: [
      { id: "Sink_1", category: "sink", center_xyz: [1, 0.9, 5], size_whd: [0.5, 0.2, 0.4], room_ownership: "adjacent_room" },
      { id: "Counter_1", category: "counter", center_xyz: [1, 0.45, 5], size_whd: [0.6, 0.9, 0.5], room_ownership: "adjacent_room" },
    ],
    studio: { version: 1, hidden: [] },
  };
  const m = JSON.parse(JSON.stringify(base));
  setPropRoomOwnership(m, "Sink_1", "shared_boundary");
  assert.equal(m.props[0].room_ownership, "shared_boundary");
  assert.equal(m.props[0].original_room_ownership, "adjacent_room");
  setPropSupport(m, "Sink_1", "Counter_1");
  assert.equal(m.props[0].supported_by, "Counter_1");

  const diff = computeVersionDiff(base, m);
  assert.equal(diff.changed.length, 1);
  assert.equal(diff.changed[0].ownership_after, "shared_boundary");

  restorePropToBase(m, base, "Sink_1");
  assert.equal(m.props[0].room_ownership, "adjacent_room");
  assert.equal(m.props[0].supported_by, undefined);

  const restored = restoreRejectedCandidate(m, "Ghost_1");
  assert.equal(restored.semantic_decision_state, "ambiguous");
  assert.equal(restored.restored_from_rejected, true);
  assert.equal(m.props.length, 3);
  assert.equal(m.reconstruction_meta.rejected_semantic_candidates.length, 0);
});

test("V2.6.3 frustum camera composition penalizes foreground cupboard & blank wall", () => {
  const room = {
    room_id: "frustum_test",
    floor: { y: 0, polygon_xz: [[0, 0], [4, 0], [4, 4], [0, 4]] },
    ceiling_height_m: 2.7,
    walls: [
      { id: "W_N", start_xz: [0, 0], end_xz: [4, 0], thickness_m: 0.14, openings: [] },
      { id: "W_E", start_xz: [4, 0], end_xz: [4, 4], thickness_m: 0.14, openings: [] },
      { id: "W_S", start_xz: [4, 4], end_xz: [0, 4], thickness_m: 0.14, openings: [] },
      { id: "W_W", start_xz: [0, 4], end_xz: [0, 0], thickness_m: 0.14, openings: [] },
    ],
    props: [
      { id: "Wardrobe_FG", category: "wardrobe", center_xyz: [0.35, 1.0, 2.0], size_whd: [0.55, 2.0, 1.4], elevation_m: 0, yaw_deg: 0 },
      { id: "Bed_1", category: "bed", center_xyz: [3.0, 0.3, 1.6], size_whd: [1.5, 0.6, 1.8], elevation_m: 0, yaw_deg: 0 },
      { id: "Desk_1", category: "desk", center_xyz: [3.2, 0.38, 3.3], size_whd: [1.0, 0.76, 0.6], elevation_m: 0, yaw_deg: 0 },
      { id: "Mirror_1", category: "mirror", center_xyz: [3.75, 1.1, 3.3], size_whd: [0.7, 0.9, 0.04], elevation_m: 0.65, yaw_deg: -90 },
    ],
  };
  // Standing at (1.3, 2.0): yaw=+PI/2 looks -X straight into foreground wardrobe (0.7m away); yaw=-PI/2 looks +X across room at bed, desk & mirror!
  const towardWardrobe = scoreCameraFrustumComposition(room, 1.3, 2.0, Math.PI / 2);
  const towardInterior = scoreCameraFrustumComposition(room, 1.3, 2.0, -Math.PI / 2);
  assert.ok(towardWardrobe.foreground_occlusion_fraction > towardInterior.foreground_occlusion_fraction);
  assert.ok(towardInterior.visible_props >= 2);
  assert.ok(towardInterior.viewpoint_score > towardWardrobe.viewpoint_score);
});

test("V2.6.5 authoritative version label and separated overview camera", () => {
  const manifest = {
    room_id: "friend_bedroom_01",
    reconstruction_meta: { engine_version: "2.6.5" },
    floor: { y: 0, polygon_xz: [[0, 0], [4, 0], [4, 3.2], [0, 3.2]] },
    ceiling_height_m: 2.7,
    walls: [
      { id: "W_N", start_xz: [0, 0], end_xz: [4, 0], thickness_m: 0.14, openings: [] },
      { id: "W_E", start_xz: [4, 0], end_xz: [4, 3.2], thickness_m: 0.14, openings: [] },
      { id: "W_S", start_xz: [4, 3.2], end_xz: [0, 3.2], thickness_m: 0.14, openings: [] },
      { id: "W_W", start_xz: [0, 3.2], end_xz: [0, 0], thickness_m: 0.14, openings: [] },
    ],
    props: [
      { id: "Bed_1", category: "bed", center_xyz: [2.9, 0.3, 1.5], size_whd: [1.6, 0.6, 1.8], elevation_m: 0, yaw_deg: 0 },
      { id: "Mirror_1", category: "mirror", center_xyz: [3.8, 1.2, 2.7], size_whd: [0.6, 0.9, 0.04], elevation_m: 0.75, yaw_deg: -90 },
      { id: "Desk_1", category: "desk", center_xyz: [2.1, 0.38, 2.8], size_whd: [1.0, 0.76, 0.55], elevation_m: 0, yaw_deg: 0 },
      { id: "Wardrobe_1", category: "wardrobe", center_xyz: [0.35, 1.0, 1.6], size_whd: [0.55, 2.0, 1.5], elevation_m: 0, yaw_deg: 0 },
    ],
  };
  const label = formatActiveVersionLabel(manifest);
  assert.equal(label, "friend_bedroom_01 — Engine 2.6.5 (12.80 m², 0D/0W, 4P)");
  assert.ok(!label.includes("Archived"));
  const ov = selectInformativeOverviewCandidate(manifest, { k: 3, minSepM: 0.55 });
  assert.ok(ov.length >= 1);
  assert.equal(ov[0].role, "informative_overview");
  assert.ok(ov[0].visible_props >= 2);
});

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { Project, prop, transform, calibrate, duplicate, remove, snapWall, measure,
         area, references, openings, doorAngle, replaceFromRoom, StudioValidationError } from "../viewer/project.mjs";

const load = path => JSON.parse(readFileSync(path, "utf8"));
const sample = load("schemas/sample_manifest.json");
const roundTrip = (base, doc) => {
  const fresh = new Project(base);
  fresh.restore(JSON.parse(JSON.stringify(doc)));
  return fresh;
};

for (const path of ["schemas/sample_manifest.json", "outputs/phase0/scene_manifest.json",
                   "outputs/room_02/scene_manifest.json"]) {
  test("edit, recalibrate, restore and undo " + path, t => {
    let base;
    try { base = load(path); }
    catch (e) { if (e.code === "ENOENT") return t.skip("Local capture unavailable"); throw e; }
    const before = structuredClone(base);
    const project = new Project(base);
    const id = base.props[0].id;
    const clone = project.edit(m => duplicate(m,id));
    project.edit(m => transform(m,clone,{x:1,z:2,elevation:.25,size:[1,1,1],yaw:195}));
    project.edit(m => {
      openings(m).find(o => o.type === "door").initial_state = "open";
      m.studio.hidden.push(id);
    });
    const wall = base.walls[0], door = references(base).find(o => o.type === "door");
    project.edit(m => calibrate(m,wall.id,measure(wall)*1.1));
    project.edit(m => calibrate(m,door.id,door.height_m*1.3));
    const fresh = roundTrip(base,project.scene);
    const result = fresh.scene;
    assert.ok(Math.abs(fresh.factor-1.3)<1e-10);
    assert.ok(Math.abs(area(result.floor.polygon_xz)/area(base.floor.polygon_xz)-1.69)<1e-10);
    assert.equal(Math.abs(doorAngle(result,door.id)),90);
    assert.deepEqual(result.studio.hidden,[id]);
    assert.equal(prop(result,clone).yaw_deg,195);
    assert.ok(Math.abs(prop(result,clone).center_xyz[1]-.975)<1e-10);
    assert.deepEqual(result.reconstruction_meta.texture_projection_geometry.props,base.props);
    assert.deepEqual(base,before);
    fresh.edit(m => remove(m,id));
    assert.equal(prop(fresh.scene,id),undefined);
    roundTrip(base,fresh.scene);
    fresh.undo();
    assert.ok(prop(fresh.scene,id));
    fresh.redo();
    assert.equal(prop(fresh.scene,id),undefined);
    fresh.edit(m => remove(m,clone));
    assert.equal(fresh.future.length,0);
    roundTrip(base,fresh.scene);
  });
}

test("an original template can be added after deletion and calibration", () => {
  const project = new Project(sample);
  const source = sample.props[0];
  project.edit(m => remove(m,source.id));
  project.edit(m => calibrate(m,m.walls[0].id,measure(m.walls[0])*2));
  const id = project.edit(m => duplicate(m,source.id,sample));
  const restored = roundTrip(sample,project.scene);
  assert.deepEqual(prop(restored.scene,id).size_whd,source.size_whd.map(v => v*2));
});

test("snap uses the rotated footprint and the wall face", () => {
  const p = structuredClone(sample.props[0]);
  p.center_xyz = [0,0,1.75];
  p.yaw_deg = 90;
  const [x,z] = snapWall(sample,p);
  assert.equal(x,0);
  assert.ok(Math.abs(z-(1.85-.07-p.size_whd[0]/2)) < 1e-9);
});

test("a duplicate keeps the crop needed to verify its mesh after deleting the template", () => {
  const base = structuredClone(sample);
  const source = base.props[0].id;
  base.realistic_textures = {triposr_crops: {[source]:"crop.png"}};
  const project = new Project(base);
  const id = project.edit(m => duplicate(m,source));
  project.edit(m => remove(m,source));
  const fresh = roundTrip(base,project.scene);
  assert.deepEqual(fresh.scene.realistic_textures.triposr_crops,{[id]:"crop.png"});
});

test("room replacement has its own asset ID, pose, undo and reload", async () => {
  const {replaceFromRoom} = await import("../viewer/project.mjs");
  const project = new Project(sample);
  const [first,second] = sample.props;
  const id = project.edit(m => replaceFromRoom(m,first.id,sample,second.id));
  const restored = roundTrip(sample,project.scene);
  assert.equal(prop(restored.scene,id).category,second.category);
  assert.equal(prop(restored.scene,id).center_xyz[0],first.center_xyz[0]);
  assert.equal(prop(restored.scene,first.id),undefined);
  project.undo();
  assert.ok(prop(project.scene,first.id));
});

test("bad edits and imports leave history and current state intact", () => {
  const project = new Project(sample);
  const before = structuredClone(project.scene);
  for (const change of [
    m => { m.room_id = "elsewhere"; },
    m => { m.props[0].size_whd[1] = -1; },
    m => { m.props.push(m.props[0]); },
    m => { m.props[0].realistic_mesh = "../wrong.glb"; },
    m => { m.walls[0].end_xz[0] += .1; }
  ]) {
    const invalid = structuredClone(before);
    change(invalid);
    assert.throws(() => project.restore(invalid));
  }
  assert.throws(() => project.edit(m => calibrate(m,m.walls[0].id,NaN)));
  assert.deepEqual(project.scene,before);
  assert.equal(project.past.length,0);
});


test("missing calibration and replacement entities preserve scene and history", () => {
  const project = new Project(sample);
  project.edit(m => duplicate(m, m.props[0].id));
  project.undo(); // Keep redo history present when an edit fails.
  for (const edit of [
    m => calibrate(m, "missing", 2),
    m => replaceFromRoom(m, "missing", sample, sample.props[0].id),
    m => replaceFromRoom(m, m.props[0].id, sample, "missing"),
    m => replaceFromRoom(m, m.props[0].id, null, "missing"),
  ]) {
    const before = structuredClone(project);
    assert.throws(() => project.edit(edit), e => e instanceof StudioValidationError && e.code === "INVALID_ENTITY");
    assert.deepEqual(project.scene, before.scene);
    assert.deepEqual(project.past, before.past);
    assert.deepEqual(project.future, before.future);
    const direct = structuredClone(project.scene);
    assert.throws(() => edit(direct), StudioValidationError);
    assert.deepEqual(direct, before.scene);
  }
});

test("diagnostics module: quality gates, door sweeps, multi-ref calibration, manual openings and parent-child", async () => {
  const {
    evaluateQualityGates,
    analyseDoorSweeps,
    calibrateMultiReference,
    addManualOpening,
    attachParent,
    moveWithChildren,
  } = await import("../viewer/diagnostics.mjs");

  const m = structuredClone(sample);
  // Quality gates run live without hiding inferred scale
  const q = evaluateQualityGates(m);
  assert.equal(q.overall_status, "manual_review_required");
  assert.equal(q.gates.find(g => g.gate === "metric_scale").status, "manual_review_required");

  // Full-range door sweep
  const sw = analyseDoorSweeps(m);
  assert.ok(sw.Door_01);
  assert.equal(typeof sw.Door_01.min_clearance_m, "number");

  // Multi-reference weighted-median calibration
  const cal = calibrateMultiReference([
    { id: "door_h", base_m: 2.0, measured_m: 2.04, weight: 1 },
    { id: "wall_w", base_m: 4.0, measured_m: 4.08, weight: 1 },
  ]);
  assert.equal(cal.conflict, false);
  assert.ok(Math.abs(cal.factor - 1.02) < 1e-6);

  // Manual window opening with provenance & validation
  const added = addManualOpening(m, {
    wall_id: m.walls[0].id, type: "window",
    offset_m: 2.2, width_m: 0.8, height_m: 0.9, sill_m: 1.0,
    provenance: "manual_created",
  });
  assert.equal(added.source, "manual_created");
  assert.throws(() => addManualOpening(m, {
    wall_id: m.walls[0].id, type: "window",
    offset_m: 2.3, width_m: 0.8, height_m: 0.9, sill_m: 1.0,
  }));

  // Parent-child attach, cycle prevention, and propagated move
  const [pA, pB] = m.props;
  attachParent(m, pB.id, pA.id);
  assert.throws(() => attachParent(m, pA.id, pB.id));
  const bBefore = [...pB.center_xyz];
  moveWithChildren(m, pA.id, 0.5, -0.25, 0);
  assert.ok(Math.abs(pB.center_xyz[0] - (bBefore[0] + 0.5)) < 1e-9);
  assert.ok(Math.abs(pB.center_xyz[2] - (bBefore[2] - 0.25)) < 1e-9);
});

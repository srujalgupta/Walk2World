import test from "node:test";
import assert from "node:assert/strict";
import {
  parseHouseManifest,
  getHouseBounds,
  findRoomAtPosition,
  canMoveInHouse,
  jumpToRoomTarget,
  worldToLocalCoords,
  editGlobalObject,
  createHouseEditorHistory,
  serializeHouseProject,
  restoreHouseProject,
  summarizeHouseDiagnostics,
} from "../viewer/house.mjs";

function makeHouseFixture() {
  return {
    schema_version: "walk2world_house_v3_alpha",
    engine_version: "3.0.0-alpha.1",
    experimental: true,
    house_id: "test_house_js",
    coordinate_system: "right_handed_y_up_meters",
    units: "meters",
    global_scale: { scale_meters_per_unit: 1.0, mode: "mode_a_automatic", confidence: "medium" },
    rooms: [
      {
        room_id: "living",
        room_type: "living_room",
        room_type_confidence: 0.85,
        local_to_global: { scale: 1, rotation_3x3: [[1, 0, 0], [0, 1, 0], [0, 0, 1]], translation_xyz: [0, 0, 0] },
        floor_polygon_world_xz: [[0, 0], [4, 0], [4, 4], [0, 4]],
        floor_elevation_m: 0,
        area_m2: 16,
        ceiling_height_m: 2.7,
        component_id: "comp_0",
      },
      {
        room_id: "bedroom",
        room_type: "bedroom",
        room_type_confidence: 0.85,
        local_to_global: { scale: 1, rotation_3x3: [[1, 0, 0], [0, 1, 0], [0, 0, 1]], translation_xyz: [4, 0, 0] },
        floor_polygon_world_xz: [[4, 0], [8, 0], [8, 4], [4, 4]],
        floor_elevation_m: 0,
        area_m2: 16,
        ceiling_height_m: 2.7,
        component_id: "comp_0",
      },
    ],
    adjacency: [{ room_a: "living", room_b: "bedroom", portal_id: "p1", connection_type: "doorway", status: "confirmed", confidence: 0.9 }],
    shared_walls: [{ shared_wall_id: "sw1", room_a: "living", wall_a_id: "W_E", room_b: "bedroom", wall_b_id: "W_W", start_xz: [4, 0], end_xz: [4, 4], thickness_m: 0.14 }],
    shared_openings: [
      { portal_id: "p1", opening_kind: "hinged_door", room_a: "living", room_b: "bedroom", status: "confirmed_shared", center_xz: [4, 2], normal_xz: [1, 0], width_m: 0.95, height_m: 2.05, traversable: true },
    ],
    global_objects: [
      {
        global_id: "obj_sofa_1",
        category: "sofa",
        owner_room_id: "living",
        visible_from_rooms: ["living", "bedroom"],
        center_xyz: [1.5, 0.45, 2.0],
        size_whd: [1.8, 0.9, 0.9],
        yaw_deg: 0,
        elevation_m: 0,
        ownership_kind: "cross_room_shared",
        alternative_labels: [],
        source_observations: [{ room_id: "living", local_entity_id: "Sofa_1", confidence: 0.9 }],
        merge_confidence: 0.9,
        merge_history: [],
      },
    ],
    connected_components: [{ component_id: "comp_0", room_ids: ["living", "bedroom"], anchored: true }],
    navigation_status: { status: "navigable", is_fully_connected: true, component_count: 1, reachable_ratio: 0.98 },
    provenance: { reconstruction_mode: "mode_a_automatic", is_synthetic: true, source_type: "js_test", created_at_stage: "test" },
  };
}

test("parseHouseManifest, bounds, room lookup & coordinate conversion", () => {
  const h = parseHouseManifest(makeHouseFixture());
  const b = getHouseBounds(h);
  assert.equal(b.spanX, 8);
  assert.equal(b.spanZ, 4);
  assert.equal(findRoomAtPosition(h, 2, 2).room_id, "living");
  assert.equal(findRoomAtPosition(h, 6, 2).room_id, "bedroom");
  assert.equal(findRoomAtPosition(h, 20, 20), null);
  const loc = worldToLocalCoords(h, "bedroom", [5.5, 1.0, 2.0]);
  assert.deepEqual(loc, [1.5, 1.0, 2.0]);
  const j = jumpToRoomTarget(h, "bedroom");
  assert.equal(j.room_id, "bedroom");
  assert.ok(j.target[0] >= 4 && j.target[0] <= 8, `expected bedroom target inside [4, 8], got ${j.target[0]}`);
  assert.ok(j.position[0] >= 4 && j.position[0] <= 8, `expected bedroom camera inside [4, 8], got ${j.position[0]}`);
});

test("canMoveInHouse allows confirmed portal crossing and blocks solid walls & furniture", () => {
  const h = parseHouseManifest(makeHouseFixture());
  // Inside sofa collider -> blocked
  assert.equal(canMoveInHouse(h, 1.5, 2.0).allowed, false);
  assert.equal(canMoveInHouse(h, 1.5, 2.0).reason, "furniture_collision");
  // Outside house -> blocked
  assert.equal(canMoveInHouse(h, -2, 2).allowed, false);
  // Through confirmed doorway at (4, 2) -> allowed
  assert.equal(canMoveInHouse(h, 4.3, 2.0, { fromX: 3.7, fromZ: 2.0 }).allowed, true);
  // Through solid wall away from doorway at (4, 0.4) -> blocked
  assert.equal(canMoveInHouse(h, 4.3, 0.4, { fromX: 3.7, fromZ: 0.4 }).allowed, false);
  assert.equal(canMoveInHouse(h, 4.3, 0.4, { fromX: 3.7, fromZ: 0.4 }).reason, "solid_wall_or_unconfirmed_connection");
});

test("cross-room object editing, undo/redo, save/reload & diagnostics summary", () => {
  const h = parseHouseManifest(makeHouseFixture());
  const hist = createHouseEditorHistory(h);
  const edited = editGlobalObject(h, "obj_sofa_1", { center_xyz: [2.1, 0.45, 2.4], yaw_deg: 45, category: "couch" });
  hist.push(edited);
  assert.equal(hist.current.global_objects[0].center_xyz[0], 2.1);
  assert.equal(hist.current.global_objects[0].owner_room_id, "living");
  assert.deepEqual(hist.current.global_objects[0].alternative_labels, ["sofa"]);
  assert.equal(hist.undo().global_objects[0].center_xyz[0], 1.5);
  assert.equal(hist.redo().global_objects[0].yaw_deg, 45);

  const saved = serializeHouseProject(hist.current, { style: "textured" });
  const restored = restoreHouseProject(saved, "test_house_js");
  assert.equal(restored.global_objects[0].center_xyz[0], 2.1);
  assert.throws(() => restoreHouseProject(saved, "wrong_house"));

  const diag = summarizeHouseDiagnostics(restored);
  assert.equal(diag.room_count, 2);
  assert.equal(diag.cross_room_shared_objects, 1);
  assert.equal(diag.warnings.length, 0);
});

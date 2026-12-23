using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

namespace Walk2World
{
    public static class Walk2WorldImporter
    {
        [MenuItem("Assets/Walk2World/Import selected room GLB")]
        public static void Import()
        {
            try
            {
                Selection.activeGameObject = ImportPath(AssetDatabase.GetAssetPath(Selection.activeObject));
            }
            catch (Exception ex)
            {
                Debug.LogException(ex);
                EditorUtility.DisplayDialog("Walk2World import failed", ex.Message, "Close");
            }
        }

        public static GameObject ImportPath(string path)
        {
            GameObject root = null;
            try
            {
                if (!path.EndsWith(".glb", StringComparison.OrdinalIgnoreCase))
                    throw new ArgumentException("Select a room GLB in the Project panel");
                var scenePath = Path.Combine(Path.GetDirectoryName(path), "scene_manifest.json");
                var room = SceneManifestLoader.Parse(File.ReadAllText(scenePath));
                var modes = new[] {room.modes.greybox, room.modes.realistic, room.modes.stylized};
                if (!modes.Contains(Path.GetFileName(path)))
                    throw new FormatException("Selected GLB does not match the sibling manifest");
                var scene = UnityEngine.SceneManagement.SceneManager.GetActiveScene();
                var existing = scene.GetRootGameObjects()
                    .SelectMany(r => r.GetComponentsInChildren<ImportedRoom>(true))
                    .FirstOrDefault(r => r.roomId == room.room_id);
                if (existing)
                {
                    Debug.LogWarning("Room already present. Keeping existing instance and edits. Use an empty scene for a different export.");
                    return existing.gameObject;
                }
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (!prefab) throw new FormatException("Check glTFast import settings");
                root = new GameObject("Walk2World " + room.room_id);
                root.AddComponent<ImportedRoom>().roomId = room.room_id;
                var model = (GameObject)PrefabUtility.InstantiatePrefab(prefab, root.transform);
                var nodes = model.GetComponentsInChildren<Transform>(true).ToLookup(t => t.name);
                Transform Find(string id)
                {
                    if (nodes[id].Count() != 1) throw new FormatException("Missing or ambiguous GLB node " + id);
                    return nodes[id].Single();
                }
                var seen = new HashSet<string>();
                foreach (var spec in room.gameplay.colliders)
                {
                    if (!seen.Add(spec.entity_id)) throw new FormatException("Duplicate collider " + spec.entity_id);
                    var target = Find(spec.entity_id).gameObject;
                    if (spec.kind == "mesh")
                    {
                        var mesh = target.GetComponent<MeshFilter>();
                        if (!mesh || !mesh.sharedMesh) throw new FormatException("No mesh on " + spec.entity_id);
                        target.AddComponent<MeshCollider>().sharedMesh = mesh.sharedMesh;
                    }
                    else if (spec.kind == "box")
                    {
                        var box = target.AddComponent<BoxCollider>();
                        box.center = SceneManifestLoader.Vector(spec.center);
                        box.size = SceneManifestLoader.Vector(spec.size, true);
                    }
                    else throw new FormatException("Unsupported collider type " + spec.kind);
                }
                foreach (var wall in room.walls)
                    foreach (var door in wall.openings ?? Array.Empty<Opening>())
                        if (door.type == "door")
                        {
                            var obj = Find(door.id).gameObject;
                            obj.AddComponent<Rigidbody>().isKinematic = true;
                            obj.AddComponent<DoorInteractable>().Configure(door);
                        }
                var g = room.gameplay;
                Vector3 spawn = SceneManifestLoader.Vector(g.spawn_xyz);
                Physics.SyncTransforms();
                if (Physics.CheckCapsule(spawn + Vector3.up * g.radius_m,
                    spawn + Vector3.up * (g.height_m - g.radius_m), g.radius_m))
                    throw new InvalidOperationException("Spawn intersects geometry. Check for another room at the origin.");
                var player = new GameObject("Player");
                player.transform.SetParent(root.transform, false);
                player.transform.position = spawn;
                var motor = player.AddComponent<CharacterController>();
                motor.height = g.height_m;
                motor.radius = g.radius_m;
                motor.center = Vector3.up * (g.height_m * .5f);
                motor.skinWidth = .025f;
                var eyes = new GameObject("Walkthrough Camera", typeof(Camera));
                eyes.transform.SetParent(player.transform, false);
                eyes.transform.localPosition = Vector3.up * (g.height_m - .12f);
                eyes.GetComponent<Camera>().nearClipPlane = .035f;
                eyes.GetComponent<Camera>().depth = 10;
                player.AddComponent<PlayerController>().eyes = eyes.transform;
                var light = new GameObject("Room Light").AddComponent<Light>();
                light.transform.SetParent(root.transform, false);
                light.transform.position = spawn + Vector3.up * g.height_m;
                light.type = LightType.Point;
                light.range = 9;
                light.intensity = 1.5f;
                foreach (var warning in g.warnings ?? Array.Empty<string>()) Debug.LogWarning(warning);
                Undo.RegisterCreatedObjectUndo(root, "Import Walk2World room");
                return root;
            }
            catch
            {
                if (root) UnityEngine.Object.DestroyImmediate(root);
                throw;
            }
        }
    }
}

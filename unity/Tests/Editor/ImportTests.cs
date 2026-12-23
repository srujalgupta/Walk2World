using System;
using System.IO;
using NUnit.Framework;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Walk2World.Tests
{
    public class ImportTests
    {
        [Test]
        public void ReflectPositionButNotExtent()
        {
            float[] v = { 1, 2, 3 };
            Assert.AreEqual(new Vector3(-1,2,3), SceneManifestLoader.Vector(v));
            Assert.AreEqual(new Vector3(1,2,3), SceneManifestLoader.Vector(v,true));
            Assert.Throws<FormatException>(() => SceneManifestLoader.Parse("{}"));
        }

        [TestCase("room_scene.glb")]
        [TestCase("room_realistic.glb")]
        [TestCase("room_stylized.glb")]
        public void SampleImportIsIdempotent(string name)
        {
            const string folder = "Assets/Walk2WorldFixture/";
            if (!File.Exists(folder+name)) Assert.Ignore("Generate the fixture in UNITY_TESTING_GUIDE.md first");
            var previous = SceneManager.GetActiveScene();
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Additive);
            SceneManager.SetActiveScene(scene);
            try
            {
                var room = SceneManifestLoader.Parse(File.ReadAllText(folder+"scene_manifest.json"));
                var root = Walk2WorldImporter.ImportPath(folder+name);
                Assert.AreSame(root,Walk2WorldImporter.ImportPath(folder+name));
                Assert.AreEqual(1,scene.rootCount);
                var player = root.GetComponentInChildren<CharacterController>();
                Assert.AreEqual(SceneManifestLoader.Vector(room.gameplay.spawn_xyz),player.transform.position);
                Assert.AreEqual(room.gameplay.radius_m,player.radius,.001f);
                Assert.AreEqual(room.gameplay.height_m,player.height,.001f);
                Assert.IsNotEmpty(root.GetComponentsInChildren<MeshCollider>());
                Assert.IsNotEmpty(root.GetComponentsInChildren<BoxCollider>());
                Assert.IsNotEmpty(root.GetComponentsInChildren<DoorInteractable>());
                foreach (var r in root.GetComponentsInChildren<MeshRenderer>())
                    Assert.IsNotNull(r.sharedMaterial,r.name);
            }
            finally
            {
                SceneManager.SetActiveScene(previous);
                EditorSceneManager.CloseScene(scene,true);
            }
        }
    }
}

using System;
using UnityEngine;

namespace Walk2World
{
    [Serializable] public class Room
    {
        public string schema_version, room_id;
        public Wall[] walls;
        public Gameplay gameplay;
        public Modes modes;
    }

    [Serializable] public class Modes { public string realistic, greybox, stylized; }
    [Serializable] public class Wall { public Opening[] openings; }
    [Serializable] public class Opening
    {
        public string id, type, mechanism, initial_state;
        public bool interactable, locked;
        public float signed_angle_deg, width_m;
    }
    [Serializable] public class Gameplay
    {
        public string version;
        public float[] spawn_xyz;
        public float radius_m, height_m;
        public ColliderSpec[] colliders;
        public string[] warnings;
    }
    [Serializable] public class ColliderSpec
    {
        public string entity_id, kind;
        public float[] center, size;
    }

    public static class SceneManifestLoader
    {
        // glTFast reflects X when converting the right-handed GLB to Unity.
        public static Vector3 Vector(float[] a, bool size = false)
        {
            if (a == null || a.Length != 3 || Array.Exists(a, x =>
                float.IsNaN(x) || float.IsInfinity(x) || (size && x <= 0)))
                throw new FormatException("Expected three finite components and positive sizes");
            return new Vector3(size ? a[0] : -a[0], a[1], a[2]);
        }

        public static Room Parse(string json)
        {
            var room = JsonUtility.FromJson<Room>(json);
            var game = room?.gameplay;
            if (room?.schema_version != "1.0" || string.IsNullOrWhiteSpace(room.room_id) ||
                game?.version != "1.0" || float.IsInfinity(game.height_m) ||
                game.colliders == null || game.colliders.Length == 0 || room.walls == null ||
                room.modes == null || !(game.radius_m > 0 && game.height_m > 2 * game.radius_m))
                throw new FormatException("Generate a V1 scene with --playable before importing");
            Vector(game.spawn_xyz);
            return room;
        }
    }
}

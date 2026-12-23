# Walk2World Unity package

Targets Unity 6.0 with Input System and [Unity glTFast 6.12.1 editor import](https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.12/manual/ImportEditor.html).
The six generated GLBs were checked in Python. The package still needs compilation
and Play Mode testing in Unity.

1. Run `python -m src.pipeline_runner outputs/phase0 --playable` from the repo.
2. In Unity Package Manager install a package from disk and select this package.json.
   Enable Input System or Both in Active Input Handling.
3. Use an empty scene. Copy scene_manifest.json and the desired room GLB from the
   same run into a new folder under Assets. Allow glTFast to import the prefab.
4. Right click the GLB and choose **Walk2World / Import selected room GLB**.
   One Undo removes the generated hierarchy. Keep the prefab and files together.
5. Press Play. Use WASD and mouse, E to operate an unlocked door, Escape to release
   the cursor and click to recapture it. Exiting the floor returns you to spawn.

Verify each mode separately. Compare a known wall length and the handedness of
an asymmetric room. Check the spawn for intersections, wall openings, moving
door collision, lock state, sliding doors, glass, lighting, and ceiling. GLBs use
closed door poses. Runtime applies initial state. The importer reflects X for
positions and reverses yaw for glTFast. Validate these assumptions in engine.
No navmesh is generated. Clearance warnings require manual traversal checks.

# Unity validation
## 24 December availability check

Unity was not found on PATH or under the standard Program Files Unity Hub Editor
directory. No Editor compilation or gameplay execution was performed; a custom
installation location remains possible. The existing separate-project procedure
below remains the next engine validation step.


No compatible Unity Editor or C# compiler was found. All engine results are pending.
Use a disposable Unity 6.0 project with Unity Test Framework. Follow
[the package README](unity/README.md) to add unity/package.json from disk.
Check Package Manager resolved glTFast 6.12.1 and Input System 1.11.2.
Enable Input System or Both and use an empty scene without a default camera.

After the fixture and testables setup below, set `$Editor` to the Unity
executable and `$Project` to the disposable project. Close its editor first.
Run both suites from PowerShell and inspect test counts and failures in the XML.

```powershell
$Evidence = New-Item -ItemType Directory -Path (Join-Path $Project ([guid]::NewGuid().ToString()))
foreach ($Mode in 'EditMode','PlayMode') {
  $Xml = Join-Path $Evidence.FullName "$Mode.xml"
  $Log = Join-Path $Evidence.FullName "$Mode.log"
  & $Editor -batchmode -projectPath $Project -runTests -testPlatform $Mode -testResults $Xml -logFile $Log | Out-Host
  if ($LASTEXITCODE -ne 0 -or !(Test-Path $Xml)) { throw "Inspect $Log" }
}
```

ImportTests.cs and DoorTests.cs still await actual Editor execution.

1. Run `python -m scripts.unity_fixture` from the repository root. Copy only
   scene_manifest.json, room_scene.glb, room_realistic.glb and room_stylized.glb
   from the printed directory into a new Assets/Walk2WorldFixture folder.
   Keep any previous fixture in a separate project. The generator uses the
   sample manifest and synthesized fallback materials. It checks exported
   geometry and does not download weights.
2. Add `"testables": ["com.walk2world.importer"]` at the top level of
   Packages/manifest.json, retaining other entries. In Window → General →
   Test Runner run Walk2World.Editor.Tests in Edit Mode and Walk2World.Play.Tests
   in Play Mode. Verify no fixture tests are ignored. Record console, XML results
   and package versions. Use an empty project so other colliders cannot affect checks.
3. In the Project panel right click a fixture GLB and choose Walk2World →
   Import selected room GLB. Check room scale with a known distance, reflected
   X, semantic transforms, floor and ceiling meshes, glass, material assignments
   and wall cutouts. Import it again. The existing root should be selected.
   Identity is the manifest room_id in the active scene, including inactive objects.
   A different export with the same ID also keeps the existing root. Use a new
   scene for mode comparisons. Older unmarked imports need separate review.
4. Press Play and check the player at the indicated spawn. Verify WASD, mouse,
   E, cursor release and recapture, open/closed states, hinge side and direction,
   sliding distance, lock behavior, wall collision, furniture clearance, ceilings
   and recovery after a fall. Check doors throughout motion for penetration.
   Test reimport and Undo in Edit Mode.
5. Repeat for the two captured rooms using their separate playable outputs.
   Pay particular attention to the bedroom Door_02 approach and the kitchen
   Cabinet_01 swing conflict. Record map scale, traversal failures, frame rate
   and memory. CPU plan paths are approximations of the projected collision
   volumes. They cannot prove CharacterController behavior.

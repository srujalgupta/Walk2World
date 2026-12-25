# Manifest validation (V1)

The scene manifest remains the shared contract. `schemas/scene_manifest.schema.json`
defines its supported JSON shape. `src/manifest_validation.py` adds finite-number,
geometry, cross-reference and filesystem checks without mutating or repairing data.
Schema `1.0` is required; unknown extension fields are preserved. No migration of
the sample or saved room manifests was required.

When gameplay is present, validation requires its version, capsule dimensions,
interior spawn and collider definitions. The expected targets include mesh
colliders for structure and window glass and box colliders for doors and solid
props. Missing, duplicate or unexpected targets are fatal. Regenerate derived
gameplay after structural edits. The playability and quality passes separately
test clearance, actual exported transforms and sampled wall holes.

```powershell
python -m src.manifest_validation schemas/sample_manifest.json
python -m src.manifest_validation outputs/phase0/scene_manifest.json
python -m src.manifest_validation outputs/room_02/scene_manifest.json
python -m pytest tests/test_manifest_validation.py tests/test_room_builder.py -q -p no:cacheprovider
```

The CLI prints JSON and exits 1 for fatal errors, 0 otherwise. It reads files only;
it does not run inference, regenerate outputs or download assets. `--assets-dir`
selects the library root. The manifest's parent is its texture/hero asset root.

Python callers can use `inspect_manifest(manifest, base_dir=..., assets_dir=...)`
to obtain `errors`, `warnings`, `quality_concerns`, `valid`, and `to_dict()`.
`src.room_builder.validate_manifest` remains import-compatible: it returns `None`
on success, raises `ValueError` for fatal issues and emits `ManifestWarning` for
nonfatal findings. Use `inspect_manifest` when findings need structured display.
Full scene construction/export validates before reading referenced assets. Phase 2
validates both the input and enriched manifest before saving it.

| Severity | Examples | Behavior |
| --- | --- | --- |
| Fatal | Unsupported version, NaN/infinity, booleans/strings instead of numbers, malformed vectors, nonpositive sizes/thickness/scale, invalid polygon, repeated IDs, unsupported openings, opening overlap/bounds, broken or cyclic relationships, escaping asset paths | Reject build/export. |
| Warning | Missing optional textures/hero mesh, unknown explicit library asset, unavailable catalog, orphan texture metadata, file checks without a root | Continue with visible diagnostics; existing fallback behavior remains. |
| Quality concern | Rotated furniture footprint outside floor, mismatched center Y, above-ceiling extents, incomplete enclosure or wall/floor mismatch | Continue; an intentional edit, overhang or internal wall can be valid. |

IDs are unique across `Floor`, walls, openings and props; `world` is reserved for
the exporter. Ceiling is reserved for playable geometry. V1 supports doors,
windows and archways. Relationships (`parent_id`,
`supported_by`, `attached_to`) must target existing entities and their combined
graph must be acyclic; `belongs_to_room` must match the room. Relationship metadata
is validated but does not yet implement movement propagation or runtime physics.

Boundary tolerance is 2 cm. Openings retain the existing 1 cm horizontal / 2 cm
vertical bounds tolerance; overlap is checked in both horizontal and vertical
dimensions, so a transom above a door is allowed. The original floor area minimum
of >0.05 m2 and ceiling >0.5 m remain. Prop elevation retains the existing limits
(-0.05 m through ceiling +0.05 m); unusual placements otherwise remain reviewable.
Prop footprint yaw follows the exporter's Y-axis convention. Its center Y is
checked against floor + elevation + half-height because rendering ignores center Y.

Asset references must stay under their supplied root, including after symlink
resolution. Absolute, drive-relative, UNC, URL, parent traversal, control-character
and alternate-stream references fail. No fallback silently bypasses unsafe paths.
The schema validator checks file existence. The separate asset lifecycle module
checks referenced hero mesh integrity, bounds and available provenance at use.
The December 23 offline audit decoded referenced images and compared library
mesh dimensions and triangle counts. Full image decoding remains outside the
routine schema check. Use trusted projects.

The schema dependency is `jsonschema==4.26.0`, already present in the verification
environment and listed in requirements-local.txt, which the Colab worker also
installs. See [run instructions](runs.md) for separate CPU, development and
inference requirements. GPU installation and inference checks remain pending.

Studio V1 saves visibility and manual measurement metadata in `studio`.
The source geometry snapshot accepts the original ceiling height and metric
scale so calibration does not change the camera projection used for extraction.

Quality and schema-adjacent geometry diagnostics now share
`src/geometry_tolerances.py`: floor containment uses a 0.02 m distance buffer,
while reported outside area remains the raw unbuffered area in square metres.
Wall-gap floating-point noise uses 1e-6 m of uncovered boundary length. These
are diagnostic tolerances; they do not expand physical player clearance.

### Reconstruction camera consistency

Quality diagnostics 2.3 compare the recorded pre-resize floor with the recorded
camera poses in the same source coordinate space. `camera_floor_disagreement`
is a review warning, not a manifest failure or permission to extend the perimeter.
See [camera/perimeter consistency](reconstruction_camera_coverage.md) for missing
data behavior, interpolation limits and the verified captured-room results.

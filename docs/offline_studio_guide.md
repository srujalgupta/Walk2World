# Offline Studio Guide (Phase 11)

Walk2World Studio (`viewer/index.html`) loads **pinned `three@0.169.0`** runtime
ES modules locally from `viewer/vendor/three/` with zero external CDN requests.

## Vendored Files (907 kB total)

- `viewer/vendor/three/LICENSE.txt` (MIT License)
- `viewer/vendor/three/build/three.module.min.js` (687 kB)
- `viewer/vendor/three/examples/jsm/controls/OrbitControls.js`
- `viewer/vendor/three/examples/jsm/controls/TransformControls.js`
- `viewer/vendor/three/examples/jsm/environments/RoomEnvironment.js`
- `viewer/vendor/three/examples/jsm/loaders/GLTFLoader.js`
- `viewer/vendor/three/examples/jsm/utils/BufferGeometryUtils.js`

## Running the Offline Playwright Browser Test

```powershell
python -m scripts.verify_studio --sample --headless --channel bundled --offline
```

What `--offline` enforces:
- Intercepts every browser request (`page.route("**/*", ...)`) and aborts all
  non-localhost / non-`data:` / non-`blob:` URLs.
- Asserts `blocked_external_requests == []` and `errors == []`.
- Exercises Greybox, Realistic PBR, and Stylized CC0 GLBs, object selection,
  door swing, undo/redo, 2D plan drag, calibration, Studio v2 download & reload,
  invalid JSON/GLB rejection, and backend `pipeline_runner --studio-manifest`
  export.
- Verifies rendered canvas pixels are non-blank (`stddev > 2`) and captures
  screenshots for visual inspection.

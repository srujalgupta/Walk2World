# Walk2World: Deep Engineering & Operations Playbook

> [!NOTE]
> This document collects every granular technical, operational, and planning detail needed before writing code—verified for free **Google Colab T4 (16 GB)** / **Kaggle Dual T4** cloud execution, **100% commercial-safe licensing**, and **beginner-friendly team handoffs**.

---

## 1. Exact Cloud Environment & Storage Strategy (No Local SSD Bloat)

| Feature | Google Colab (Free Tier) — **Primary** | Kaggle Notebooks (Free Tier) — **Backup** |
| :--- | :--- | :--- |
| **GPU Allocation** | 1× **NVIDIA Tesla T4** (~15–16 GB VRAM), dynamic availability | **T4 x2** (Dual 16 GB T4s = 32 GB total VRAM, 4 CPUs, 29 GB RAM) *(P100 retired)* |
| **Usage Quota** | Dynamic (unthrottled bursts; temporary cooldowns on heavy use) | **~30 GPU hours / week** (resets Saturdays 00:00 UTC; 1 wall-clock hr = 1 quota hr) |
| **Session / Idle Limits** | Max **12 hrs** session; disconnects after **~90 min** idle | Max **12 hrs** per interactive/background run; occasional queue at peak hours |
| **Persistent Storage** | **Native Google Drive mount** (`drive.mount('/content/drive')`) | `/kaggle/working` (~20 GB scratch) + Kaggle Datasets (no Drive mount) |
| **Recommended Role** | Daily team development, caching 5+ GB weights & test `.mp4` videos in shared Drive | Backup runner when Colab limits hit or when testing multi-GPU parallel steps |

### Persistent Model Weight Cache (Save ~7–8 GB Once in Google Drive)
Instead of downloading 7–8 GB of model checkpoints every time Colab disconnects:
```text
Google Drive/Walk2World_Shared/
├── weights/                  # Download once, reuse across sessions
│   ├── vggt_1b_commercial/   # ~5.03 GB (model.safetensors)
│   ├── grounding_dino_tiny/  # ~690 MB
│   ├── sam2_1_hiera_small/   # ~185 MB
│   └── triposr/              # ~1.6 GB
├── assets_cc0/               # Kenney, Quaternius, Poly Haven textures
├── test_videos/              # 4 standardized team benchmark .mp4 clips
└── outputs/                  # Intermediate pointclouds, masks, and .glb builds
```

---

## 2. Exact Model Specs, Installation Fixes & Gotchas

### A. 3D Reconstruction: `facebook/VGGT-1B-Commercial`
* **Checkpoint Size:** ~1.0B parameters, **5.03 GB** (`model.safetensors` / `vggt_1B_commercial.pt`).
* **License:** VGGT Commercial License *(permits commercial use excluding military; requires accepting checkpoint terms on Hugging Face—do NOT accidentally pull the non-commercial base checkpoint)*.
* **Input Format:** Tensor `[S, 3, H, W]` or `[B, S, 3, H, W]` RGB normalized `[0, 1]`, resized/padded up to **518 px** (DINOv2 patch-compatible multiples of 14).
* **Exact Output Dictionary Keys:**
  * `world_points` / `pts3d`: `[S, H, W, 3]` dense 3D coordinates per pixel
  * `world_points_conf` / `conf`: `[S, H, W]` per-pixel confidence (filter out `< 1.2` or bottom 20% noisy points!)
  * `depth`: `[S, H, W, 1]`
  * `extrinsic`: `[S, 3, 4]` or `[S, 4, 4]` camera poses
  * `intrinsics`: `[S, 3, 3]` focal lengths & principal points
* **Colab T4 (`sm_75`) Critical Fix:** Tesla T4 (Turing) **cannot run `flash-attn`**. Force PyTorch's native SDPA backend before calling `model(images)`:
  ```python
  import torch
  torch.backends.cuda.enable_flash_sdp(False)
  torch.backends.cuda.enable_math_sdp(True)
  torch.backends.cuda.enable_mem_efficient_sdp(True)
  ```
* **VRAM Control:** Keep `S` (number of keyframes per pass) around **12–24 frames** and process DPT heads chunked (`frames_chunk_size=1` if needed) so peak VRAM stays around **~6–12 GB** on T4.

### B. Detection & Segmentation: `IDEA-Research/grounding-dino-tiny` + `facebook/sam2.1-hiera-small`
* **License:** Both **Apache 2.0** (100% commercial-safe).
* **Zero-Compile Colab Tip:** Load `Grounding DINO` natively via Hugging Face `transformers` (`AutoProcessor` + `AutoModelForZeroShotObjectDetection`) instead of cloning the standalone repo—this completely avoids C++ CUDA compilation errors (`MultiScaleDeformableAttention`) on Colab!
* **Prompt Formatting Trap:** Grounding DINO **strictly requires lowercase class names separated by periods**:
  `text_prompt = "floor. wall. ceiling. door. window. bed. chair. sofa. desk. table. cabinet. tv."`
* **SAM 2.1 Execution:** Use `facebook/sam2.1-hiera-small` via `transformers` (`pipeline("mask-generation")`) or box-prompted `SAM2ImagePredictor` / `SAM2VideoPredictor` from `sam2` using Grounding DINO's boxes as exact prompts.

### C. Realistic Hero Props: `VAST-AI-Research/TripoSR` *(or `TRELLIS.2` on 24GB+ L4)*
* **License:** **MIT** (100% commercial-safe); ~5–6 GB VRAM, runs in <1 second per prop on T4.
* **Two Colab Tricks:**
  1. **Skip `rembg`:** TripoSR normally loads `rembg` to cut out backgrounds, eating extra VRAM and dependencies. Because **SAM 2 already generates crisp object masks**, apply the SAM 2 alpha mask directly to the cleanest prop crop on a neutral white/gray background before feeding TripoSR!
  2. **`torchmcubes` Compile Fix:** `torchmcubes` often fails compiling from source on Colab. Either install a matching prebuilt Colab wheel (`cp310`/`cp311` matching runtime Python) OR fall back cleanly to CPU `skimage.measure.marching_cubes(volume_np, level=0.0)` via `scikit-image`.

### D. Sequential VRAM Cleanup Rule (Never Keep All Models Loaded!)
On a 16 GB T4, run stages sequentially, saving outputs to disk between steps:
1. Run `VGGT` → save `vggt_out.npz` → `del model; gc.collect(); torch.cuda.empty_cache()`
2. Run `Grounding DINO + SAM 2` → save `masks/` + `detections.json` → `del dino, sam; gc.collect(); torch.cuda.empty_cache()`
3. Run `TripoSR` (only on top 3–5 hero props in Realistic Mode) → save `props/*.glb` → `del triposr; torch.cuda.empty_cache()`
4. Run `Open3D` + `Shapely` + `trimesh` on CPU → assemble final `room_scene.glb`.

---

## 3. Coordinate Systems, UV Unwrapping & Texture De-Lighting

### A. Coordinate Transform Trap (VGGT → glTF → Unity)
Getting axes wrong causes rooms to import **upside down, mirrored, or inside-out**:
1. **OpenCV / VGGT Space:** Right-handed (`+X Right, +Y Down, +Z Forward`).
2. **Floor Alignment Step (`Open3D`):** Fit RANSAC plane to `floor` points → compute rotation matrix $R$ aligning floor normal to `(0, +1, 0)` and shift `min_y(floor) = 0`.
3. **glTF 2.0 (`.glb`):** Right-handed (`+X Left, +Y Up, +Z Forward`, CCW triangle winding).
4. **Unity Engine (`glTFast`):** Left-handed (`+X Right, +Y Up, +Z Forward`). `glTFast` automatically negates `X` (`x -> -x`) during import so meshes and `MeshCollider` align automatically! *(Never double-flip X manually in Python if exporting standard right-handed Y-up `.glb`!)*.

### B. Clean Wall/Floor Textures & De-Lighting (`xatlas` + `OpenCV`)
Raw room photos contain lamp hotspots and corner shadows. To prevent broken lighting inside Unity:
1. **Wall/Floor Patch Extraction:** Pick the keyframe where the camera faces each wall/floor most orthogonally (`dot(cam_forward, wall_normal) ≈ -1`), mask out furniture occlusions, and crop the cleanest rectangular patch.
2. **De-lighting / Shadow Removal (`OpenCV`):** Split RGB channels → morphological `cv2.dilate` + `cv2.medianBlur` to estimate smooth ambient illumination gradient → subtract/normalize background lighting (`cv2.absdiff` + `cv2.normalize`) to flatten harsh shadows into even albedo.
3. **UV Unwrapping & Packing (`xatlas` + `trimesh`):** Use `xatlas.parametrize(mesh.vertices, mesh.faces)` on generated/hero meshes, rasterize colors into a `1024×1024` or `2048×2048` texture, fill seams with `cv2.inpaint(..., cv2.INPAINT_TELEA)`, and pack inside `.glb` via `trimesh.visual.TextureVisuals`.
4. **Procedural / CC0 Fallback:** In Stylized Mode (or when a wall is heavily occluded), assign **Poly Haven CC0** PBR textures fetched cleanly from `https://api.polyhaven.com/assets?type=textures` with metric UV tiling (1 UV unit = 1 meter).

---

## 4. Unity Integration Rules (`com.unity.cloud.gltfast`)

> [!IMPORTANT]
> **Critical Discovery:** Unity does **NOT** import `.glb` files out of the box without installing the official **glTFast** package (`com.unity.cloud.gltfast`) via *Window → Package Manager → + → Add package by name...*.

### What `MapStudioImporter.cs` Must Automate on Import
Because `glTFast` imports `.glb` files as visual-only prefabs **without physics colliders**:
1. **Static Architecture Colliders:** Loop over `Architecture/Floor` and `Architecture/Walls` children → add non-convex `MeshCollider`.
2. **Movable Prop Colliders:** Loop over `Props/*` children → add `BoxCollider` (fast, zero physics bugs) or `MeshCollider` with `convex = true` so props can be moved or given `Rigidbody` physics.
3. **Openable Hinged Doors:** For any node named `Door_*`, create a parent hinge empty `GameObject` placed at the door's vertical edge (`min_x` or `max_x` edge), reparent the door mesh under the hinge, and attach a simple `DoorInteractable.cs` toggle (`E` key rotates `0° ↔ 90°` smoothly).
4. **Playtest Rig:** Auto-place a simple First-Person Capsule Player (`CharacterController` + camera) inside the clear floor center (`y = 1.0`) so hitting **Play** works immediately.

---

## 5. Exact Team Data Contract (`scene_manifest.json`)

Defining this single JSON contract on Day 1 lets Member 3 (Geometry), Member 4 (Unity), and Member 5 (Three.js Web UI) work in parallel from Day 2 using a sample mock file:

```json
{
  "schema_version": "1.0",
  "room_id": "sample_bedroom_01",
  "scale_meters_per_unit": 1.0,
  "calibration_source": "door_height_2.05m",
  "floor": {
    "polygon_xz": [[-2.1, -1.8], [2.1, -1.8], [2.1, 1.9], [-2.1, 1.9]],
    "y": 0.0,
    "material_hint": "wood_plank"
  },
  "ceiling_height_m": 2.65,
  "walls": [
    {
      "id": "Wall_North",
      "start_xz": [-2.1, 1.9],
      "end_xz": [2.1, 1.9],
      "thickness_m": 0.12,
      "material_hint": "painted_plaster",
      "openings": [
        { "type": "door", "id": "Door_01", "offset_m": 0.45, "width_m": 0.88, "sill_m": 0.0, "height_m": 2.05 }
      ]
    }
  ],
  "props": [
    {
      "id": "Bed_01",
      "category": "bed",
      "center_xyz": [0.95, 0.32, 0.85],
      "size_whd": [1.45, 0.64, 2.0],
      "yaw_deg": 90.0,
      "confidence": 0.89,
      "realistic_mesh": "props/Bed_01_triposr.glb",
      "stylized_asset_id": "quaternius/bed_double"
    }
  ]
}
```

---

## 6. Smartphone Video Capture SOP & Pre-Flight Quality Gate

### Camera Settings (Give to Every User / Tester)
* **Resolution & FPS:** **1080p @ 30 fps** *(Do NOT shoot 4K 60fps—it triples upload size while VGGT downscales frames to ~518 px anyway)*.
* **Lens:** Use the **1x main wide lens only**. **Turn OFF `0.5x` ultra-wide** (heavy lens distortion warps straight walls) and **turn OFF cinematic/action stabilization** if possible.
* **Exposure & Lighting:** Turn ON all ceiling/room lights. Tap & hold to lock exposure if the room has a bright window so walls don't swing from white to pitch black.
* **Walking Path (25–40 seconds):** Walk slowly around the inner perimeter, smoothly panning from floor-wall corners up to mid-wall, maintaining ~30–40% overlap between turns. Avoid fast whip-pans.

### Automatic Pre-Flight Checker (Runs on CPU in <2 Seconds)
Reject bad uploads **before** wasting GPU compute if:
1. Video is `< 10s` or `> 90s`.
2. More than **50% of sampled frames** fail sharpness (`cv2.Laplacian(gray, cv2.CV_64F).var() < 60.0` — blurry motion).
3. Mean frame brightness `< 35 / 255` (too dark) or `> 235 / 255` (blown-out exposure).

---

## 7. Benchmark Dataset & Quantitative Quality Scorecard

### 4 Standard Test Videos (Record on Day 1)
1. **Room 01 (Golden Happy Path):** Bright tidy bedroom (bed, desk, chair, 1 door, 1 window).
2. **Room 02 (Living Room):** Sofa, coffee table, TV stand, rug, multiple chairs.
3. **Room 03 (Compact Study/Dorm):** Tight space, cluttered desk, tricky camera angles.
4. **Room 04 (Stress Test):** Plain white walls + glossy/mirror edge + uneven natural window light.

### Definition of Done (Acceptance Metrics)
| Metric | Milestone 1 Target | Milestone 2–3 Target |
| :--- | :--- | :--- |
| **Floor Flatness** | Floor normal within `≤ 2.0°` of `(0, 1, 0)` | `≤ 1.0°` |
| **Metric Scale Accuracy** | Room dimensions within `±15%` of tape measure | Within `±8%` (or exact via 1-edge calibration) |
| **Object Separation** | `Floor`, `Walls`, `Doors`, and top 3+ props selectable separately | All major detected props (`≥ 80%`) separated cleanly |
| **Mesh Budget (Game-Ready)** | Greybox `< 5,000` triangles | Stylized `< 50,000` tris; Realistic `< 150,000` tris |
| **Pipeline Runtime (Colab T4)** | `< 4 minutes` per 30s room video | `< 6 minutes` including Realistic hero props |
| **Unity Import-to-Play** | Manual drag + inspect in `< 2 minutes` | `< 60 seconds` via `MapStudioImporter.cs` |

---

## 8. Failure & Fallback Playbook (No Dead Ends)

| What Can Go Wrong | Early Detection Signal | Practical Fallback / Fix |
| :--- | :--- | :--- |
| **`VGGT` bends straight walls** | Wall points curve or split in `pointcloud.ply` | Apply **Manhattan Angle Snapping** (bin horizontal wall normals to dominant `0° / 90°` axes) + drop low-confidence pixels (`conf < 1.2`). |
| **Wrong room scale (giant/tiny)** | Room width is 0.6m or 18m in Unity | Default scale from detected `door` height (`2.05m`) or `ceiling` (`2.65m`), plus a **1-click "Enter 1 Real Wall/Door Length" slider** in UI. |
| **Door missed by Grounding DINO** | Solid wall blocks doorway | Lower `box_threshold` to `0.25` for `"door. doorway."` or let user place a **2-click Door Box** on the wall in the Three.js preview UI. |
| **`TripoSR` melts thin chair legs** | Blobby prop mesh or disconnected shards | Keep `TripoSR` for bulky hero items (armchairs, lamps, unique decor) and default to **CC0 Asset Match** for thin/complex items—plus 1-click **"Swap with Stylized Asset"** toggle. |
| **Mirror / glass window warps depth** | Fake sunken points behind mirror | Automatically filter points behind dominant wall planes (`signed_distance < -0.15m`) before meshing walls/props. |
| **Colab disconnects mid-run** | Runtime reset / T4 quota cooldown | Checkpoint each stage (`vggt_out.npz`, `masks/`, `scene_manifest.json`) straight to Google Drive so resume skips completed steps; switch to Kaggle `T4 x2` backup. |

---

## 9. Starter Asset Library Mapping (CC0 Commercial-Safe)

Member 2/3 should pre-normalize **15 core indoor prefabs** from **Kenney Furniture Kit** and **Quaternius Ultimate House Interior** so every model shares:
* **Scale:** `1 unit = 1 meter`
* **Pivot:** Bottom-center (`y = 0` sits flat on the floor!)
* **Forward Facing:** `+Z` faces the front of the sofa/desk/bed/chair

| Category Label (`Grounding DINO`) | Default Fallback Dimensions `(W × H × D)` | Primary CC0 Asset Target |
| :--- | :--- | :--- |
| `bed` | `1.50 × 0.65 × 2.00 m` | `bed_double` / `bed_single` (auto-pick by width) |
| `sofa` / `couch` | `1.90 × 0.85 × 0.90 m` | `sofa_3seat` / `armchair` |
| `chair` | `0.55 × 0.85 × 0.55 m` | `chair_wooden` / `office_chair` |
| `desk` / `table` | `1.40 × 0.75 × 0.75 m` | `desk_modern` / `dining_table` |
| `cabinet` / `wardrobe` | `1.00 × 1.90 × 0.55 m` | `wardrobe` / `bookshelf` |
| `tv` / `monitor` | `1.10 × 0.65 × 0.12 m` | `tv_flatscreen` |
| `door` | `0.90 × 2.05 × 0.08 m` | `door_hinged` (pivot on vertical edge!) |
| `lamp` | `0.35 × 1.50 × 0.35 m` | `floor_lamp` / `desk_lamp` |

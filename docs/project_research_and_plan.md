# Deep Research & Project Master Plan: Video → Editable 3D Game Map Studio

> [!IMPORTANT]
> **Core Thesis:** Don't build "another AI 3D scanner." Existing scanners produce static, uneditable 3D blobs or Gaussian splats. Your winning wedge is turning a regular smartphone walkthrough video into a **clean, separated, editable 3D scene hierarchy** (walls, floors, openable doors, individual movable props, colliders, and dual **Realistic PBR + Stylized** modes) ready to drop straight into **Unity, Unreal, or Godot**.

---

## 1. Is This a Good Project? (The Honest Verdict)

### Why YES (Strong Potential)
1. **The "Cleanup Debt" is the #1 real-world bottleneck:** Game developers and creators don't fail because they lack 3D scanners—they fail because raw scans and AI meshes require hours of manual cleanup (retopology, UV unwrapping, separating fused furniture, adding colliders, and removing baked shadows) before a player can actually walk inside them.
2. **Focus on Interiors = Solvable Geometry:** Modeling a real house or building room-by-room takes massive time and 3D artist skill. Because indoor architecture follows predictable rules (flat walls, horizontal floors, vertical doorways, standard furniture classes), an AI + procedural pipeline can reconstruct clean, modular geometry far more reliably than open outdoor terrain.
3. **High Portfolio, B.Tech & Startup Value:** Even before launching a full SaaS, building a working end-to-end pipeline (Video → Semantic 3D Layout → Unity Playable Map) demonstrates strong mastery of Computer Vision, Spatial AI, 3D geometry processing, cloud GPU engineering, and game engine tooling.

### Why NO / Major Risks to Respect
1. **Crowded Surface-Level Competition:** Well-funded platforms already turn videos into pretty 3D visuals. If your output looks *worse* visually than a Luma splat *and* isn't meaningfully more editable, users won't switch.
2. **Expectation vs. Reality Gap:** Users recording a fast, dark, blurry 15-second phone video will miss behind furniture and expect AAA perfection. Without guided capture tips and smart procedural completion, messy inputs create melted outputs.
3. **VFX vs. Game Dev Conflict:** Hollywood/VFX pipelines want millimeter-accurate dense quad topology and strict copyright-cleared training data; indie game devs want lightweight, low-poly, fast-loading, collider-ready modular scenes. Trying to please both in V1 will scatter your engineering.
4. **Multi-Room Drift:** Walking through narrow doorways, hallways, and staircases causes video-only tracking to drift or bend walls. **V1 must nail 1 room cleanly** before attempting an entire multi-story house.
5. **Cloud GPU Unit Economics (For Startup Stage):** Running 3D vision + segmentation + mesh generation models per video takes real GPU seconds. Free tiers are easy to abuse unless gated cleanly with credits or lightweight fast-preview passes.

---

## 2. Market Analysis: Who Will Actually Use This?

| Target Segment | Why They Want It | Willingness to Pay / Adoption Friction | V1 Fit |
| :--- | :--- | :--- | :--- |
| **1. Indie Game Developers** *(Unity, Unreal, Godot)* | Need realistic or stylized rooms (horror, simulator, escape-room, VR games) without hiring a 3D environment artist or spending weeks modeling walls/props. | **High pain, moderate budget.** Hate "cleanup debt." Will adopt fast if exported `.glb`/Unity prefabs actually save hours. | **Best V1 Primary Target** |
| **2. UGC Map Creators** *(Roblox, UEFN / Fortnite, VRChat)* | Huge creator base wanting to turn real homes, schools, or hangouts into playable hangout/horror maps with minimal 3D modeling experience. | **High volume, low individual spend.** Great for viral demos and freemium growth. | **Strong V1.5 / Viral Wedge** |
| **3. Interior Design, Real Estate & XR Walkthroughs** | Turn a quick walkthrough video into an interactive 3D room where users can move/swap furniture or change wall/floor styles. | **High B2B budgets**, but expects clean metric accuracy and polished browser UX. | **Strong Pivot / Secondary Market** |
| **4. VFX & Virtual Production** *(Pre-Vis / Set Scouting)* | Rapidly turn on-location walkthroughs into rough 3D blockouts for camera blocking and lighting pre-vis before full Unreal Engine set builds. | **Very strict quality bar** for final renders (quad flow, zero baked lighting, IP safety). | **Good for Pre-Vis Only in V1** |

---

## 3. Competitor Research & "What's the Catch?"

Every major player in 2025–2026 excels at **visual capture** or **single props**, leaving **editable multi-object room maps from regular video** surprisingly underserved.

| Platform | What It Does Well | The Catch (Why It Fails Your Use Case) |
| :--- | :--- | :--- |
| **Polycam** | LiDAR (iOS), photogrammetry, and 3D Gaussian Splats for rooms & objects. | **Mesh bloat & fused geometry:** Dense meshes have millions of triangles and giant messy texture atlases; furniture is fused to floors/walls; splats lack native physics/dynamic lighting. |
| **Luma AI** | Ultra-realistic 3D Gaussian Splats from video. | **Black-box visuals:** Splats have no solid surfaces, bake real-world shadows directly into the points, don't react to Unity flashlights/dynamic lights, and mesh exports have messy non-manifold topology full of holes. |
| **RealityScan** *(Epic Games)* | High-fidelity smartphone photogrammetry with Unreal/Sketchfab ecosystem links. | **Strict photogrammetry limits:** Breaks on plain white walls, mirrors, glass, and dark corners (common in houses!); requires heavy manual Blender cleanup, hole-filling, and LOD tuning. |
| **Kiri Engine** | Photogrammetry, splats, object masking, and quad-mesh retopology. | **Asset-centric & tier-gated:** Strong for single objects/small scans, but multi-room scenes suffer alignment drift, and auto-retopologized scans still weld props and architecture together. |
| **World Labs** *(Marble / Atlas)* | Frontier world model generating explorable 3D scenes from text, images, video, or layouts. *(Note: Marble/API announced discontinuation in Jan 2027 in favor of Atlas).* | **Monolithic output & cost:** Exports either Gaussian splats or unified high-triangle meshes (~600k–1M tris) that take up to an hour offline, gated behind paid tiers ($20–$95+/mo), and **do not separate individual movable game props** out-of-the-box. |
| **Apple RoomPlan** | Fast parametric room scanning outputting walls, doors, windows, and furniture boxes (USDZ). | **Hardware locked & bare:** Requires iPhone/iPad Pro with LiDAR (excludes Android & standard `.mp4` videos) and outputs blank bounding boxes without game-ready PBR/stylized assets or textures. |
| **Meshy / Tripo** | Text/Image-to-3D prop generators with clean topology & PBR textures. | **Single objects only:** Great for making *one* chair or barrel, but cannot reconstruct a full room layout with accurate scale, doorways, and object placement from a walkthrough video. |

---

## 4. Exact Problems Your Product Solves

If you deliver these four things reliably, you solve the exact gap competitors leave open:

1. **Fused Blob → Separated Scene Hierarchy:** Output separate named objects (`Floor`, `Walls`, `Ceiling`, `Door_01`, `Sofa_01`, `Desk_01`) so the developer can delete, move, scale, or animate any piece in Unity/Unreal/Godot.
2. **Walkable Physics Out of the Box:** True metric scale (`1 unit = 1 meter`), automatic `BoxCollider` / `MeshCollider` setup, and separate door pivots so characters can walk through doorways and open doors immediately.
3. **Baked Shadows → Relightable + Dual Style ("Both"):** Strip harsh capture lighting or reconstruct clean modular surfaces so Unity lights work properly—plus allow one-click switching between **Realistic PBR** and **Stylized Game Art** (Low-Poly, PS1/Horror, Cel-Shaded).
4. **No Expensive Hardware Required:** Works from a regular phone `.mp4` video instead of requiring an iPhone LiDAR sensor.

---

## 5. Option B: Open-Source Tech Architecture (Free Cloud GPU Ready)

### Hardware Strategy: Why Free Cloud Beats Your Local PC Right Now
- **Your RTX 5050** has **8 GB VRAM**—great for running Unity, Blender, or a web UI locally later, *but* tight for running multiple 3D foundation models simultaneously, and downloading weights would eat 40–80 GB of your local SSD.
- **Google Colab (Free Tier):** Provides an **NVIDIA T4 (16 GB VRAM)**—double your local VRAM, zero SSD usage.
- **Kaggle Notebooks (Free Tier):** Provides **P100 (16 GB)** or **Dual T4 (`T4 x2` = 32 GB total VRAM)** for ~30 hours/week free—ideal if you run heavier multi-model pipelines!

### End-to-End Pipeline Architecture

```mermaid
flowchart LR
    V["Phone Walkthrough Video (.mp4)"] --> K["1. Keyframe & Blur Filter (OpenCV)"]
    K --> R["2. 3D Point Cloud & Poses (VGGT or MASt3R-SLAM)"]
    R --> L["3. Semantic Room Layout (SpatialLM)"]
    K --> S["4. Object Crop & Masking (Grounded-SAM-2)"]
    L --> A["5. Dual-Mode Scene Builder"]
    S --> A
    A --> M1["Realistic Mode: Wall/Floor Patch Textures + TripoSR Props"]
    A --> M2["Stylized Mode: Stylized Materials + CC0 Modular Assets"]
    M1 --> E["6. Clean .GLB Exporter (trimesh / Blender)"]
    M2 --> E
    E --> U["7. Unity C# Importer + Three.js Web Preview"]
```

### Exact Open-Source Stack & Free Cloud VRAM Budget

| Stage | Open-Source Tool / Model | Role in Your App | Fits Free Colab T4 (16GB)? |
| :--- | :--- | :--- | :--- |
| **1. Frame Extraction** | `OpenCV` + sharpness scoring (Laplacian variance) | Extracts 15–35 sharp, evenly spaced frames from a 20–45s video; drops blurry frames. | CPU only (0 GB VRAM) |
| **2. Video → 3D Geometry** | **VGGT** *(chunked mode)* or **MASt3R-SLAM** *(moderate resolution)* | Estimates camera poses + dense metric 3D point cloud directly from raw video without fragile COLMAP setups. | **Yes:** VGGT uses ~4–12 GB VRAM on chunked short clips; MASt3R-SLAM fits ~8–14 GB tightly on short/downscaled sequences. |
| **3. Point Cloud → Editable Layout** | **SpatialLM** (`SpatialLM1.1-Qwen-0.5B` or `Llama-1B`) | Predicts clean **Walls, Doors, Windows, and oriented 3D Bounding Boxes** with semantic labels (`bed`, `chair`, `table`, `sofa`) as structured scripts! | **Yes:** ~6–10 GB VRAM—runs comfortably on a T4. |
| **4. 2D Object Cropping** | **Grounded-SAM-2** (`grounding-dino-tiny` + `sam2.1_hiera_small/base`) | Finds and cleanly cuts out hero furniture from the clearest video frames for texture/3D prop extraction. | **Yes:** Fits well inside 16 GB VRAM. |
| **5a. Realistic Hero Props** | **TripoSR** *(or HuggingFace Space API for Hunyuan3D 2.1)* | Generates textured 3D meshes from cropped hero prop photos. *(Note: TRELLIS.2 needs 24GB+ VRAM, so avoid on single T4; TripoSR only needs ~5–6 GB!).* | **Yes:** TripoSR uses ~5–6 GB VRAM in <1s per object. |
| **5b. Stylized / Clean Props** | **CC0 Stylized Asset Library** *(Kenney, Quaternius, Poly Pizza)* + Procedural Materials | Replaces detected SpatialLM bounding boxes with guaranteed clean, low-poly, game-ready stylized assets matched to real size & rotation. | **Yes:** 0 GB VRAM—fast, clean topology, zero mesh glitches. |
| **6. Clean Scene Assembly** | Python (`trimesh`, `pygltflib`, `numpy`) or headless `Blender (bpy)` | Builds flat wall/floor meshes with doorway cutouts, places props into the exact SpatialLM coordinates, generates UVs & exports clean `.glb`. | CPU only |
| **7. Engine & Web Output** | **Three.js** *(Web Preview)* + **Unity C# Editor Script** | Browser preview lets users inspect/toggle styles; Unity C# script auto-adds colliders, hinged door scripts, lighting, and a playable FPS controller. | Runs lightly on local PC / browser |

> [!TIP]
> **Smart Memory Tip for Free Colab:** Never keep VGGT, SpatialLM, Grounded-SAM-2, and TripoSR loaded in GPU memory all at the same time. Run **one stage → save intermediate JSON/point-cloud to disk → `del model; torch.cuda.empty_cache()` → load the next stage**. That keeps peak VRAM under ~12 GB reliably on a free T4!

---

## 6. Proper Execution Plan (From Zero to Working Startup MVP)

Since nothing is installed on your PC yet and you want to avoid cluttering your local SSD, we can keep **all heavy AI execution on Google Colab / Kaggle**, and only keep tiny lightweight code/configs locally.

### Phase 0: Workspace & Free Cloud Setup *(1–2 Days)*
- Create our clean project structure in your scratch directory + GitHub repo (for syncing notebooks & scripts between your PC and Colab/Kaggle).
- Verify one sample 20-second room walkthrough `.mp4` video runs through `OpenCV` + `VGGT` + `SpatialLM` inside a free Colab T4 notebook.

### Phase 1: Milestone 1 — Video → Clean Editable Greybox `.glb` *(Week 1–2)*
- **Goal:** Upload a video of **1 room** → get a downloadable `.glb` containing separated `Floor`, `Walls` (with doorway gap), `Doors`, and labeled prop boxes (`Bed_01`, `Desk_01`, `Chair_01`) at real-world scale.
- **Verification:** Open the `.glb` in a lightweight browser Three.js viewer (zero local software install required!) or Blender/Unity and verify every object can be selected and moved independently.

### Phase 2: Milestone 2 — Dual Mode ("Realistic PBR" + "Stylized") *(Week 3–4)*
- **Realistic Path:** Project dominant wall/floor colors & clean tileable patches from keyframes + run `TripoSR` on top 3–5 cropped hero props (using `Grounded-SAM-2`) and auto-scale them into SpatialLM's 3D bounding boxes.
- **Stylized Path:** Build a small curated mapping of 15–20 common indoor CC0 stylized models (`bed`, `chair`, `sofa`, `table`, `tv`, `lamp`, `cabinet`, `door`) + stylized material presets (Low-Poly, PS1 Retro, Horror).

### Phase 3: Milestone 3 — Direct Unity "1-Click Playable" Importer *(Week 5)*
- Write a single `MapStudioImporter.cs` Unity Editor script that users drop into `Assets/Editor/`.
- On import of your `.glb`, it automatically assigns `BoxCollider` / `MeshCollider`, attaches a `DoorInteractable` hinge script to any node named `Door_*`, sets lighting mood, and spawns a playable First-Person Controller.

### Phase 4: Milestone 4 — Web Studio Frontend (SaaS / Demo Polish) *(Week 6+)*
- Build a sleek web dashboard (Next.js / React + React Three Fiber) connected to your Colab/Kaggle/Modal GPU API:
  - Upload `.mp4` → Watch pipeline progress → Preview 3D room in browser → Toggle **Realistic vs. Stylized** → Click/nudge props → Export `.glb` + Unity Importer Package.

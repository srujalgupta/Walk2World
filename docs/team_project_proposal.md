# Project Proposal: Walk2World
**Turn Any Real-World Room Video into a Clean, Editable, Dual-Style 3D Game Map**

---

## 1. Executive Summary (The Pitch)
Creating believable 3D interiors (like a real house, classroom, or office) for games and interactive 3D apps currently takes weeks of manual modeling, texturing, and scene setup. While smartphone 3D scanners exist, they produce **uneditable, fused 3D blobs** or **Gaussian splats** with baked shadows and zero game physics.

**Walk2World** solves this gap: a creator records a **20–45 second walkthrough video** of any real indoor space on a normal phone, and our AI + 3D geometry pipeline automatically builds a **clean, separated, editable 3D scene** (`Floor`, `Walls` with doorway cutouts, hinged `Doors`, and individual movable `Props`) with ready-to-play colliders—exportable in **both Realistic PBR and Stylized Game Art modes** directly into **Unity, Unreal Engine, or Godot**.

---

## 2. The Problem We Are Solving
1. **The Time & Skill Barrier:** Solo/indie developers and small teams know how to write gameplay code, but lack the weeks or 3D artist expertise needed to model a real house room-by-room.
2. **Why Current 3D Scanners Fail Game Devs ("Cleanup Debt"):**
   - **Fused Meshes (`Polycam`, `RealityScan`, `Kiri Engine`):** Walls, floors, couches, and lamps are merged into one massive, heavy triangle soup (often hundreds of thousands of messy polygons). You cannot move a chair, delete a table, or animate a door without manually cutting meshes in Blender.
   - **Gaussian Splats (`Luma AI`, `World Labs Marble`):** Look photorealistic as flythroughs, *but* act as volumetric black boxes in game engines—characters fall through without proxy colliders, real-world lighting is baked in (flashlights/dynamic lights don't work naturally), and individual props aren't separated.
   - **Hardware Lock-in (`Apple RoomPlan`):** Generates clean parametric walls/boxes, *but* only runs on iPhone/iPad Pro LiDAR hardware and outputs bare bounding geometry without game-ready PBR or stylized assets.

---

## 3. Our Solution & Core Features
Given a single standard `.mp4` room walkthrough video, our pipeline outputs a **clean `.glb` scene hierarchy** + **Unity 1-Click Importer**:

```text
MyRoom_Export.glb
├── Architecture/
│   ├── Floor            (Horizontal Y=0, auto MeshCollider)
│   ├── Walls            (Clean flat geometry with real Door/Window cutouts)
│   └── Doors/
│       └── Door_01      (Separated with hinge pivot -> openable in-game!)
└── Props/               (Every item movable, scaled, and collider-ready)
    ├── Bed_01
    ├── Desk_01
    └── Chair_01
```

### Key Capabilities
- **Any Phone Video Input:** No LiDAR or special camera required—just a standard smartphone `.mp4` video.
- **Separated & Editable Architecture:** Doors aren't welded to walls; furniture isn't welded to the floor.
- **Dual Visual Modes ("Both"):**
  - **Realistic PBR Mode:** Extracts clean wall/floor material patches from sharpest video frames + generates realistic 3D hero props.
  - **Stylized Game Mode:** Swaps detected props with clean, low-poly game-ready CC0 furniture assets and applies selectable game themes (Low-Poly, Indie Horror / PS1, Stylized PBR).
- **1-Click Unity Playable Setup:** A lightweight Unity C# importer automatically attaches colliders, sets up openable doors, and drops in a First-Person Controller so you can walk inside your real house seconds after import.

---

## 4. Target Market & Use Cases

| Priority | Segment | Specific Use Case |
| :--- | :--- | :--- |
| **V1 Primary Target** | **Indie Game Developers** *(Unity, Unreal, Godot)* | Quickly turning real houses/rooms into playable levels for horror, simulator, escape-room, and VR games without 3D modeling bottlenecks. |
| **V1.5 Expansion** | **UGC Map Creators** *(Roblox, UEFN, VRChat)* | Turning real-life schools, bedrooms, and hangouts into playable multiplayer maps. |
| **Secondary B2B** | **Interior Design / Real Estate / XR** | Interactive walkthroughs where users can rearrange furniture or toggle room styles in browser. |
| **Future Pro Tier** | **VFX & Virtual Production Pre-Vis** | Rapid on-location set blockouts for camera blocking and lighting tests before final hero asset builds. |

---

## 5. System Architecture & Tech Stack

### Core Design Decisions
- **Primary Language:** **Python** (~90% of project: AI inference + 3D geometry processing). Supported by lightweight **C#** (Unity Editor script) and **TypeScript/Three.js** (Web preview UI in Milestone 4).
- **Free Cloud GPU First:** Heavy AI models run on **Google Colab (free T4, 16 GB VRAM)** or **Kaggle Notebooks (free Dual T4)**—keeping team laptops/SSDs clean and avoiding local 8 GB VRAM bottlenecks during prototyping.
- **100% Commercial-Safe Stack:** Avoids popular non-commercial (`CC-BY-NC`) models like `MASt3R`, `SpatialLM` weights, `Depth Pro`, and `UniDepth` so the project stays legally safe if turned into a real startup.

### Pipeline Diagram

```mermaid
flowchart LR
    V["Phone Video (.mp4)"] --> PF["Pre-Flight Check (Blur & Brightness)"]
    PF --> KF["Keyframe Sampler (OpenCV)"]
    KF --> VGGT["3D Point Cloud & Poses (VGGT-1B-Commercial via SDPA)"]
    KF --> GSAM["2D Detection & Masks (Grounding DINO + SAM 2)"]
    VGGT --> LIFT["2D-to-3D Mask Lifting + Floor Alignment (Open3D RANSAC)"]
    GSAM --> LIFT
    LIFT --> ARCH["Parametric Walls & Door Cutouts (Shapely + trimesh)"]
    LIFT --> OBJ["Prop Clustering & Orientation (DBSCAN + OBB)"]
    OBJ --> MODE{"Visual Style"}
    MODE -->|Realistic| R["TripoSR Props (MIT) + Video Texture Patches"]
    MODE -->|Stylized| S["CC0 Asset Pack (Kenney/Quaternius) + Poly Haven Materials"]
    ARCH --> GLB["Separated .GLB Scene"]
    R --> GLB
    S --> GLB
    GLB --> OUT["Unity C# Auto-Importer + Three.js Web Viewer"]
```

### Verified Technology Stack
| Layer | Tools / Models | License |
| :--- | :--- | :--- |
| **Video Preprocessing** | `Python`, `OpenCV` (sharpness & coverage checks) | BSD / Apache |
| **3D Geometry Reconstruction** | `VGGT-1B-Commercial` *(PyTorch SDPA on T4)* | VGGT Commercial License |
| **Object & Surface Masking** | `Grounding DINO` + `SAM 2` | Apache 2.0 |
| **Room Layout & Mesh Cleanup** | `Open3D` (RANSAC, DBSCAN), `Shapely`, `trimesh`, `NumPy` | MIT / BSD |
| **Realistic Hero Props** | `TripoSR` *(upgradeable to `TRELLIS.2` on 24GB+ L4 cloud)* | MIT |
| **Stylized Assets & Materials** | `Kenney`, `Quaternius`, `Poly Haven` | CC0 (Public Domain) |
| **Engine & Web Output** | Unity `C#` Editor Script + `Three.js` / `Next.js` | Standard Engine / MIT |

---

## 6. Phased Development Roadmap (V1 Scope: 1 Room)

> [!NOTE]
> **Smart V1 Rule:** Multi-room houses with staircases cause severe camera tracking drift in video-only pipelines. **V1 focuses 100% on nailing a single room cleanly** before chaining rooms together in V2.

| Phase | Goal & Deliverable | Target Window |
| :--- | :--- | :--- |
| **Phase 0: Setup & Smoke Test** | GitHub repo + working Colab/Kaggle notebook running `OpenCV` → `VGGT` → `SAM 2` on one test room video. | Days 1–3 |
| **Milestone 1: Greybox `.GLB`** | Separated `Floor`, `Walls` (with doorway cutout), and oriented prop bounding boxes (`Bed_01`, `Chair_01`) aligned to `Y=0` floor plane. | Weeks 1–2 |
| **Milestone 2: Dual Visual Modes** | Add **Realistic Mode** (wall/floor texture projection + `TripoSR` hero props) AND **Stylized Mode** (CC0 asset replacement + themed lighting/materials). | Weeks 3–4 |
| **Milestone 3: Unity 1-Click Importer** | Write `MapStudioImporter.cs` (auto-colliders, hinged openable doors, FPS player prefab). Record real-room-to-Unity demo video & test with indie devs. | Week 5 |
| **Milestone 4: Web Studio UI** | Browser upload + interactive Three.js 3D preview + Realistic/Stylized toggle + `.glb` download connected to serverless GPU backend. | Weeks 6–8 |

---

## 7. Team Roles & Responsibilities (Beginner-Friendly: 3 to 5 Members)

> [!IMPORTANT]
> **Built for Total Beginners:** Nobody on the team needs prior AI, 3D modeling, or Unity experience. We are **not** training AI models or writing complex 3D math from scratch—we connect pretrained open-source tools in Python with guided code templates, while splitting testing, assets, Unity setup, and web preview cleanly across teammates.

### Option A: If Your Team Has 3 Members
| Member | Role Title | What You Actually Do (Plain English) | What You Learn in Weekend 0 |
| :--- | :--- | :--- | :--- |
| **Member 1** | **AI & Cloud Runner** | Film/collect room videos, run the Google Colab/Kaggle Python notebook, tune video frame extraction, `VGGT`, and `SAM 2` masks so outputs stay clean without crashing T4 memory. | Basic Python + running Google Colab notebooks. |
| **Member 2** | **3D Room Builder & Assets** | Take the point cloud + masks and run the room-builder Python script (flat floor, walls with door holes, prop placement + `TripoSR` / CC0 furniture packs) to export clean `.glb` files. | Basic `.glb` 3D coordinates + inspecting models in browser/Blender. |
| **Member 3 (Team Lead)** | **Unity, Web Preview & Product** | Drop exported `.glb` files into Unity (add colliders, doors, player walk-around via guided C# script), build the simple browser `.glb` previewer, track weekly tasks, and lead demos/user testing. | Unity Hub basics (import `.glb`, press Play) + basic GitHub/web preview. |

### Option B: If Your Team Has 4 or 5 Members
If you have **4–5 people**, keep everyone productive without stepping on each other by splitting into focused lanes:

1. **Member 1 — Video & AI Vision Owner:**
   - Owns test video collection, the `OpenCV` video quality checker (blur/brightness), and running `VGGT-1B-Commercial` on Colab/Kaggle to output `pointcloud.ply` + camera data.
2. **Member 2 — Object Detection & Prop Assets Owner:**
   - Owns `Grounding DINO` + `SAM 2` (detecting doors, walls, chairs, beds, tables), running `TripoSR` for Realistic props, and building the clean **CC0 Stylized Furniture Pack** (`Kenney` / `Quaternius` / `Poly Haven`) for Stylized mode.
3. **Member 3 — 3D Room Geometry Builder:**
   - Owns turning points + masks into clean separated architecture (`Open3D` floor flattening, `Shapely` doorway cutouts, `trimesh` `.glb` export) so every wall, door, and prop moves independently.
4. **Member 4 — Unity Engine & Playtest Owner:**
   - Owns installing Unity, testing every exported `.glb` in real gameplay, building the 1-click `MapStudioImporter.cs` script (colliders, openable doors, First-Person walking), and recording demo videos.
5. **Member 5 (You / Lead) — Coordinator, Web Studio & Testing:**
   - Owns GitHub repo, weekly task coordination, building the simple browser upload + Three.js 3D preview page (`Next.js` / `Three.js`), running user feedback tests, and preparing college/startup pitch slides. *(If 4 members total, combine Member 4 + Member 5 until Milestone 4).*

---

## 8. Team Handoff Rules (Zero Blocker Workflow)
1. **Simple File Handoffs:** Member 1/2 saves `pointcloud.ply + masks/` → Member 3 turns it into `room_scene.glb` → Member 4 opens `room_scene.glb` in Unity & Member 5 previews it in the browser.
2. **Work in Parallel From Day 2:** Even before the AI runs, Member 4 & 5 can test Unity and the browser viewer using 1 sample dummy `.glb` room file so nobody sits waiting!
3. **Test on 3 Standard Videos:** Everyone tests against the exact same 3 sample videos (1 bright bedroom, 1 living room, 1 cluttered room) to measure weekly progress clearly.
4. **Weekly Proof Rule:** Every week must end with something visual you can click and view in 3D (Point Cloud → Greybox Room → Textured/Stylized Room → Walkable Unity Map).

---

## 9. Tomorrow's Day-1 Kickoff & Weekend-0 Prep
**Day-1 Meeting (30 Minutes):**
- [ ] **Pick your team size (3–5)** and assign lanes above based on interest (not current skill!).
- [ ] **Create 1 shared GitHub repo (`Walk2World`) + 1 shared Google Drive folder** (for `.mp4` test videos).
- [ ] **Record 2 test room videos** (25–35 sec each, lights ON, slow pan covering floor edges and furniture).

**Weekend-0 Starter Tasks (2–3 Hours Per Person, Zero Experience Needed):**
- **AI / Geometry Track:** Open Google Colab, turn on **T4 GPU**, and run a 10-line Python test script we'll generate tomorrow.
- **Unity Track (1 person):** Install Unity Hub + create an empty 3D (URP) project and drag any sample `.glb` file into it.
- **Assets / Web Track (1 person):** Browse `kenney.nl`, `quaternius.com`, and `polyhaven.com` and bookmark 10 indoor furniture models + wall/floor textures.

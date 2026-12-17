# Deep Planning (Part 2): Licensing Audit, Hardware Traps, Edge Cases & Validation

> [!WARNING]
> **Critical Research Finding:** Several popular 3D vision models (`MASt3R`, `SpatialLM` weights, `Depth Pro`, `UniDepth`, and `Depth Anything V2` Base/Large/Giant) carry **Non-Commercial (`CC-BY-NC`)** licenses, and `flash-attn` / `torchsparse` cause major failures on free **Colab T4** GPUs. Checking this now prevents building a startup on models you cannot legally monetize or easily run.

---

## 1. Open-Source License Audit (Startup / Commercial Safety)

If you want this to eventually become a commercial SaaS/startup (not only a college project), every component in your production pipeline must allow commercial use.

| Model / Asset | Purpose | Verified License | Commercial Startup Safe? | Notes & Action |
| :--- | :--- | :--- | :--- | :--- |
| **`VGGT-1B-Commercial`** *(Meta)* | Video → 3D pointmap & camera poses | **VGGT Commercial License** *(permits commercial use; excludes military)* | **Yes** *(use commercial checkpoint)* | Avoid original non-commercial weights; verify commercial checkpoint agreement. |
| **`MASt3R` / `MASt3R-SLAM`** *(Naver)* | Video → dense 3D matching/SLAM | **CC BY-NC-SA 4.0** | **No (NC)** | Do **not** ship in a commercial product. |
| **`SpatialLM` weights** *(Manycore)* | Point cloud → Walls/Doors/Boxes | **CC BY-NC 4.0** *(code is Apache 2.0, weights/dataset are NC)* | **No (NC)** | Fine for B.Tech research benchmarking; replace with **Semantic Lifting + Open3D RANSAC** for commercial builds! |
| **`Grounding DINO`** *(IDEA)* | Text-prompted 2D object detection | **Apache 2.0** | **Yes** | Fully commercial-friendly. |
| **`SAM 2`** *(Meta)* | Video/Image segmentation & tracking | **Apache 2.0** | **Yes** | Fully commercial-friendly. |
| **`TripoSR`** *(Stability / Tripo)* | Single image → 3D textured mesh | **MIT License** | **Yes** | Fully commercial-friendly; ~5–6 GB VRAM. |
| **`TRELLIS.2`** *(Microsoft)* | Image → clean PBR `.glb` asset | **MIT License** | **Yes** | Commercial-friendly, needs **24 GB+ VRAM** (save for paid cloud L4/A100 later). |
| **`Depth Pro` / `UniDepth`** | Monocular metric depth | **Non-Commercial / CC-BY-NC-4.0** | **No (NC)** | Do not use for commercial scale calibration. |
| **`Depth Anything V2`** | Monocular depth | **Split:** `Small` = **Apache 2.0**; `Base/Large/Giant` = **CC-BY-NC** | **Only `Small` variant** | Only use `Small` if needed commercially. |
| **`Kenney` / `Quaternius` / `Poly Haven`** | Stylized furniture & PBR textures | **CC0 (Public Domain)** | **Yes** | Zero royalties, zero attribution required; ideal for clean game assets. *(Verify individual badges on Poly Pizza since some community uploads are CC-BY).* |

---

## 2. Commercial-Safe & Colab-T4-Ready Architecture

Replacing `MASt3R` and `SpatialLM` with **Commercial-Safe Semantic Lifting + Geometric Plane Fitting** solves **three problems at once**:
1. **100% Commercial-Legal** (no `CC-BY-NC` weights).
2. **Avoids `torchsparse` / `spconv` C++ compilation crashes** on Colab.
3. **Runs natively on free Colab T4 (`sm_75`)** using PyTorch's built-in **SDPA** instead of `flash-attn` (since `flash-attn` requires Ampere `sm_80+` and fails on T4!).

```mermaid
flowchart TD
    V["1. Input Video (.mp4)"] --> PF["Pre-Flight Check (CPU: Blur, Brightness, Frame Count)"]
    PF --> K["Keyframe Sampling (20-35 sharp frames via OpenCV)"]
    K --> VGGT["VGGT-1B-Commercial (T4 via PyTorch SDPA, chunked)"]
    K --> GSAM["Grounding DINO + SAM 2 (Apache 2.0: floor, wall, door, furniture masks)"]
    VGGT --> LIFT["2D-to-3D Mask Lifting + Floor Plane Alignment (Open3D RANSAC)"]
    GSAM --> LIFT
    LIFT --> WALL["Parametric Walls + Door/Window Cutouts (Shapely + trimesh)"]
    LIFT --> PROPS["3D Prop Clustering (DBSCAN -> OBB Position, Size, Facing Angle)"]
    PROPS --> MODE{"Visual Mode Toggle"}
    MODE -->|Realistic| REAL["TripoSR Hero Props (MIT) + Delit Video Wall/Floor Patches"]
    MODE -->|Stylized| STYLE["CC0 Stylized Furniture Pack + Poly Haven/Procedural Materials"]
    WALL --> GLB["Clean Separated .GLB Export (Unity/Unreal/Godot)"]
    REAL --> GLB
    STYLE --> GLB
```

---

## 3. Solving the 6 Hardest 3D Geometry Edge Cases

Most hobby projects fail not on the AI models, but on the **geometry cleanup glue** between them:

| Edge Case | Why It Breaks in Raw AI Outputs | Exact Engineering Fix |
| :--- | :--- | :--- |
| **1. Arbitrary Scale** *(room looks tiny or 10x too big)* | Monocular video models estimate relative depth, not exact real-world meters. | Auto-scale using detected **door height (~2.05m)** or **ceiling height (~2.65m)**, plus a **1-click "Calibrate 1 Edge" input** in the editor so devs can lock exact Unity meters. |
| **2. Tilted Room ("Drunk Floor")** | The 3D coordinate system follows the tilted angle of the phone's very first video frame. | Fit a RANSAC plane (`Open3D`) strictly to points inside the **`floor` SAM 2 mask**, then rotate the entire scene so Floor Normal = `(0, 1, 0)` and `Y = 0`. |
| **3. Crooked Walls** | Noisy point clouds create 86° or 94° corners that look ugly in modular level editors. | Compute dominant horizontal wall angles from wall-mask normals and offer a **Manhattan Snap toggle** (snaps walls within ±10° to crisp 90° angles). |
| **4. Solid Walls Blocking Doorways** | A flat plane fitted over a wall closes off doorways and windows. | Project `door` and `window` 3D bounding boxes onto the wall plane, subtract them as 2D holes with **`shapely`**, and extrude clean wall meshes with **`trimesh`**! |
| **5. Backwards Furniture** | A 3D bounding box gives position and size, *not* which direction a sofa or chair faces. | **2-Rule Orientation Heuristic:** (a) the back faces the nearest wall plane within 0.5m; (b) otherwise, the open/front side faces the camera viewpoint that saw it best. Plus 1-click `Rotate 90°` in preview. |
| **6. Floating or Clipping Props** | Point cloud outliers make chairs float 10 cm above the floor or sink into walls. | Snap `min_y` of floor props (`chair`, `bed`, `sofa`, `desk`) to `y = 0` and push bounding boxes clear of wall thickness planes. |

---

## 4. Cloud GPU Unit Economics & SaaS Pricing Reality

When moving beyond free Colab/Kaggle into a real hosted app using serverless GPUs (**Modal** or **RunPod**):

* **Verified Serverless Rates (2025–2026):**
  * **NVIDIA L4 (24 GB VRAM):** **~$0.75 – $0.80 / hr** (`~$0.00021 – $0.00022 / sec`)
  * **NVIDIA A100 (80 GB VRAM):** **~$2.09 – $2.72 / hr** (`~$0.00058 – $0.00075 / sec`)
* **Estimated Cost per 1-Room Conversion (on L4 24 GB):**
  * ~60–120 seconds total GPU compute (VGGT + Grounded-SAM-2 + TripoSR/TRELLIS.2) = **~$0.015 to $0.03 per room** *(or ~$0.05–$0.08 including cold starts & retries)*.
* **Viable SaaS Pricing Math:**
  * **Free / Trial:** 2 greybox/preview exports (prevents GPU bill abuse).
  * **Indie Plan ($15–$19/month):** ~30 full room exports/month (Realistic + Stylized + Unity Importer). Even if a user uses all 30 credits, compute cost is roughly **$1.50–$2.50**, leaving **~80–85%+ gross margin**.

---

## 5. Pre-Code Market Validation Plan (Don't Build in a Vacuum!)

Before building user auth, payments, or a fancy web dashboard, validate real developer demand in 3 short loops:

1. **Loop 1 — The "1-Room Proof" Video (After Milestone 1–2):**
   - Film a normal 25-second smartphone walkthrough of your own bedroom/living room.
   - Export the separated `.glb`, drop it into Unity with colliders + hinged door + First-Person controller, and record a **30-second raw demo video** (*Left: real phone video | Right: moving furniture & walking inside Unity*).
2. **Loop 2 — Brutally Honest Developer Feedback:**
   - Share the 30-second video (and downloadable sample `.glb`!) in Unity/Godot/IndieDev communities (Reddit `r/Unity3D`, `r/IndieDev`, `r/gamedev`, Discord servers).
   - Ask specifically: *"If you dropped this into your project today, what is still broken or annoying?"*
3. **Loop 3 — "Concierge Test" on 5 Real Users' Videos:**
   - Ask 5 developers to send you a 25-second `.mp4` of their own room/office and process it through your Colab pipeline manually.
   - Seeing **5 strangers' messy real-world rooms** (low light, mirrors, weird clutter, fast camera pans) will teach you more in 3 days than 3 months of guessing!

---

## 6. Capture Rules (To Enforce in Our Pre-Flight Checker)
To avoid garbage-in-garbage-out failures, every user video must follow 4 simple rules:
1. **Duration:** 20–45 seconds for 1 room (slow walking speed, minimal whip-pans).
2. **Lighting:** Turn on room lights so walls/corners aren't pitch black.
3. **Coverage:** Walk an inner loop panning walls, corners, and floor edges (don't stand in one corner zooming in/out).
4. **No Heavy Mirrors/Glass:** Warn users that large wall-sized mirrors distort depth estimation.

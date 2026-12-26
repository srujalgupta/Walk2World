# Intelligent 3D Frustum Camera Composition (Engine V2.6.3)

Module: `viewer/editor.mjs::scoreCameraFrustumComposition`

Replaces single-ray clearance scoring with a **`5×4` (20-ray) 3D frustum grid** spanning horizontal FOV (`72°`) and lower-half vertical angles (`-32° .. +10°`) so beds, laptops, desks, counters, and floors are all sampled directly against walls, openings, and oriented prop boxes.

## Scoring Terms
- **`foreground_occlusion_fraction`**: rays hitting a wall or prop closer than `1.75 m` (penalized `× 3.4`).
- **`blank_wall_penalty`**: penalizes `wall_fraction > 0.55`.
- **`assembly_id` deduplication**: co-walled stacked/companion cabinet panels count as ONE landmark so crowded storage walls cannot artificially outscore open furniture-rich views.
- **Measured Pass #2 results**:
  - `room_01`: `sightline = 2.52 m`, `wall = 0.55`, `floor = 0.05`, `vis = 4` (`Bed_01`, `Cabinet_01`, `Desk_01`, `Tv_01`), `score = 5.949`.
  - `room_02`: `sightline = 4.56 m`, `wall = 0.35`, `floor = 0.10`, `vis = 6`, `score = 8.469`.
  - `friend_bedroom_01`: `sightline = 2.52 m` (`2.1×` deeper than V2.6.2's `1.2 m`!), `wall = 0.55`, `floor = 0.15`, `vis = 3` (`Bed_01`, `Cabinet_04`, `Cabinet_05`), `score = 4.076`.

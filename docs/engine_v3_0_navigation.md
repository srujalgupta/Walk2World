# Walk2World Engine V3.0 Alpha — Connected House Navigation

**Module**: `src/house_navigation.py`  
**Schema**: `w2w_house_navigation_v3_alpha`

## 1. Navigation Rules

- Configurable `agent_radius_m` (default `0.24 m`), `head_clearance_m` (default `1.75 m`), `cell_m`, and `allow_closed_doors`.
- Solid walls and large floor-contact furniture ALWAYS block traversal.
- **Furniture is never deleted** to artificially increase walkable ratio (verified in `S24`).
- Crossing between two distinct rooms is permitted **only** through a confirmed, passable portal bridge (width >= `2 * radius + 0.08 m`, height >= `head_clearance_m`).
- Closed doors (unless explicitly allowed), ambiguous openings (e.g., wardrobe doors), and solid walls strictly block transitions.

## 2. Explicit Reachability Metrics

- `reachable_ratio_largest` (largest connected walkable component)
- `reachable_ratio_from_entrance`
- `camera_reachable_component_count`
- `component_count` & `disconnected_area_m2`
- Per-room `walkable_area_m2`, `connected_regions`, `reachable_ratio`
- `query_navigation_path()` BFS shortest collision-free XZ path between points.

## 3. V2.8.2 Single-Room Baseline Reachability Context

| Room | Connected Regions | Reachable Ratio | Notes |
| --- | ---: | ---: | --- |
| `room_01` | `2` | `0.9745` | Minor disconnected pocket (`0.259 m²`) |
| `room_02` | `1` | `1.0000` | Fully connected (`15.422 m²`) |
| `friend_bedroom_01` | `2` | `0.7755` | Separate pocket (`1.426 m²`) |
| `friend_bedroom_02` | `3` | `0.4795` | `Desk_02` corridor pinch (`2.884 m²` disconnected) |

On synthetic `connected_4room`, V3.0 Alpha achieves `status="navigable"`, **`1` component**, **`100.0%` reachability** across all 4 rooms via confirmed portals. On `disconnected_2comp`, it honestly reports `2` components (`status="partially_navigable"`).

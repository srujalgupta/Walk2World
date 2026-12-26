# Physical Relationship & Collision Engine (Engine V2.6.3)

Module: `src/physical_relationships.py::audit_physical_relationships_v263`

Strictly separates:
1. **Raw observed-extent overlap** (`observed_extent_whd_m` when present).
2. **Physical collider / oriented footprint overlap** (using thin-surface `size_whd` for mirrors/screens).
3. **Hierarchical relationship classes**: `attached_thin_component`, `embedded_sink_in_counter`, `resting_on_counter`, `assembly_member_panel_review`, `chair_adjacent_review`, `grazing_contact_review`, `partially_embedded_appliance_review`, and `physical_collision_unresolved`.

## Measured V2.6.3 Results

- **`room_01`**: `raw=0.01695 m³`, `phys=0.01695 m³`, `grazing=1` (`Bed_01 × Cabinet_01`), `unresolved=1` (`Appliance_01 × Wardrobe_01`, `0.01531 m³` — kept honestly visible!).
- **`room_02`**: `raw=0.00991 m³`, `phys=0.00991 m³`, `intentional=2` (`Sink_01 × Counter_01`, `Appliance_03 × Counter_02`), `review=1` (`Counter_01 × Appliance_02`), **`unresolved=0`**.
- **`friend_bedroom_01`**: `phys_vol` dropped **`0.51781 (V2.6.2) → 0.27485 m³ (V2.6.3)` (`−46.9%`)**; `Cabinet_01 × Tv_01` dropped **`0.24308 → 0.00000 m³`** via front-mounted thin mirror (`0.045 m`); `intentional=2`, `assembly_member=2`, `grazing=1`, **`unresolved=0`**.

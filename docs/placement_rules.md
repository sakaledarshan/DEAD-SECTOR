# DEAD SECTOR — Logical Prop Placement Rules

Enforced automatically by `placement_system.py` (`SurfaceMap` + `PLACEMENT_RULES`) and checked by `python main.py --layout-report`.

| Prop Type | Allowed Surfaces | Forbidden Surfaces | Story Rule |
|---|---|---|---|
| `city_bus_wreck` | `road`, `lane_marking` | `sidewalk`, `wall` | Crashed bus across lane with skid marks & glass |
| `city_dumpster` | `sidewalk` | `road`, `crosswalk`, `lane_marking`, `wall` | Dumpsters strictly on sidewalks/storefronts |
| `city_sandbag` / `city_jersey` | `road`, `sidewalk` | `crosswalk`, `wall` | Roadblocks clear of crosswalk stripes |
| `biolab_chamber` / `biolab_tank` | `floor` | `wall`, `acid` | Grounded pedestal glass tanks & breach ooze |
| `biolab_server` / `biolab_bench` | `floor` | `acid`, `wall` | Servers aligned against top bulkhead walls |
| `bayou_shack` / `bayou_crate_pallet` | `pier` | `water`, `wall` | Structures & crates strictly on pier planks |
| `bayou_stump` / `bayou_log` / `bayou_ruin` | `water`, `mud` | `pier`, `wall` | Natural debris strictly in swamp water/mud |
| `smeltery_coal` / `smeltery_anvil` | `floor` | `grating`, `lava`, `wall` | Coal beside furnaces; anvils on concrete work aprons |
| `smeltery_ibeam` / `smeltery_crucible` | `floor`, `grating` | `lava`, `wall` | Crucible hub & girders flanking loading edge |
| `frost_heli` / `frost_ice_boulder` | `snow`, `ice` | `wall` | Crash site trench & rim ice boulders |
| `frost_sledge` / `frost_drift` | `snow` | `ice`, `wall` | Sledges banked in snow drifts |
| `carnival_carousel` / `carnival_stall` / `carnival_hay` | `floor` | `wall` | Raised wooden carousel deck + sawdust stalls |
| `canyon_mine` / `canyon_boulder` | `sand`, `rock` | `wall` | Mine shaft carved into rock + wheel-rut camp |
| `canyon_wagon` / `canyon_cart` | `sand` | `rock`, `wall` | Abandoned wagon camp & ore carts on dirt trail |
| `subway_kiosk` / `subway_bench` / `subway_pillar` | `platform` | `track_pit`, `wall` | Furniture & kiosk on platform; trains strictly in track pit |

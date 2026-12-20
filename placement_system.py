"""Data-driven SurfaceMap & logical prop placement validator (0-violation enforcement)."""

from __future__ import annotations

from dataclasses import dataclass, field

from settings import TILE, WORLD_H, WORLD_W


@dataclass(frozen=True)
class PlacementRule:
    prop_type: str
    allowed_surfaces: frozenset[str]
    forbidden_surfaces: frozenset[str] = frozenset()
    note: str = ""


@dataclass
class PlacementRecord:
    prop_type: str
    x: int
    y: int
    w: int
    h: int
    surface: str
    ok: bool
    reason: str


PLACEMENT_RULES: dict[str, PlacementRule] = {
    # City
    "city_bus_wreck": PlacementRule("city_bus_wreck", frozenset({"road", "lane_marking"}), frozenset({"sidewalk", "wall"}), "Crashed bus sits across road with skid trail"),
    "city_sandbag": PlacementRule("city_sandbag", frozenset({"road", "sidewalk"}), frozenset({"crosswalk", "wall"}), "Evacuation barricade flanking intersection"),
    "city_dumpster": PlacementRule("city_dumpster", frozenset({"sidewalk"}), frozenset({"road", "crosswalk", "lane_marking", "wall"}), "Dumpsters strictly on sidewalk/alley edges"),
    "city_jersey": PlacementRule("city_jersey", frozenset({"road", "sidewalk"}), frozenset({"crosswalk", "wall"}), "Roadblock barrier clear of crosswalks"),
    # Bio-Lab
    "biolab_chamber": PlacementRule("biolab_chamber", frozenset({"floor"}), frozenset({"wall", "acid"}), "Containment breach hub with steel pedestal"),
    "biolab_tank": PlacementRule("biolab_tank", frozenset({"floor"}), frozenset({"wall", "acid"}), "Glass specimen cylinder anchored on base"),
    "biolab_server": PlacementRule("biolab_server", frozenset({"floor"}), frozenset({"acid", "wall"}), "Server rack aligned against lab bulkhead"),
    "biolab_bench": PlacementRule("biolab_bench", frozenset({"floor"}), frozenset({"acid", "wall"}), "Equipment bench near work zone"),
    # Bayou
    "bayou_shack": PlacementRule("bayou_shack", frozenset({"pier", "mud"}), frozenset({"water", "wall"}), "Tin shack anchored on pier deck"),
    "bayou_crate_pallet": PlacementRule("bayou_crate_pallet", frozenset({"pier"}), frozenset({"water", "wall"}), "Supply crates stacked on pier planks"),
    "bayou_crab_trap": PlacementRule("bayou_crab_trap", frozenset({"pier", "mud"}), frozenset({"wall"}), "Fishing trap near pier edge"),
    "bayou_stump": PlacementRule("bayou_stump", frozenset({"water", "mud"}), frozenset({"pier", "wall"}), "Cypress stump strictly in water/mud"),
    "bayou_log": PlacementRule("bayou_log", frozenset({"water", "mud"}), frozenset({"pier", "wall"}), "Mossy log in swamp water/shore"),
    "bayou_ruin": PlacementRule("bayou_ruin", frozenset({"water", "mud"}), frozenset({"pier", "wall"}), "Sunken stone ruin off the planks"),
    # Smeltery
    "smeltery_crucible": PlacementRule("smeltery_crucible", frozenset({"floor", "grating"}), frozenset({"lava", "wall"}), "Central foundry crucible with slag rim"),
    "smeltery_coal": PlacementRule("smeltery_coal", frozenset({"floor"}), frozenset({"grating", "lava", "wall"}), "Coal heap beside top blast furnaces"),
    "smeltery_anvil": PlacementRule("smeltery_anvil", frozenset({"floor"}), frozenset({"grating", "lava", "wall"}), "Anvil bolted to concrete work cell"),
    "smeltery_ibeam": PlacementRule("smeltery_ibeam", frozenset({"floor", "grating"}), frozenset({"lava", "wall"}), "Stacked girders on loading edge"),
    # Frost
    "frost_heli": PlacementRule("frost_heli", frozenset({"snow", "ice"}), frozenset({"wall"}), "Crash site with scorch trench & debris"),
    "frost_sledge": PlacementRule("frost_sledge", frozenset({"snow"}), frozenset({"ice", "wall"}), "Supply sledge banked with snow drift"),
    "frost_ice_boulder": PlacementRule("frost_ice_boulder", frozenset({"snow", "ice"}), frozenset({"wall"}), "Ice boulder anchored along frozen rim"),
    "frost_drift": PlacementRule("frost_drift", frozenset({"snow"}), frozenset({"wall"}), "Wind-swept snow wall bank"),
    # Carnival
    "carnival_carousel": PlacementRule("carnival_carousel", frozenset({"floor"}), frozenset({"wall"}), "Raised wooden carousel platform"),
    "carnival_stall": PlacementRule("carnival_stall", frozenset({"floor"}), frozenset({"wall"}), "Striped wooden midway stall"),
    "carnival_hay": PlacementRule("carnival_hay", frozenset({"floor"}), frozenset({"wall"}), "Sawdust-ringed hay bale barrier"),
    # Canyon
    "canyon_mine": PlacementRule("canyon_mine", frozenset({"sand", "rock"}), frozenset({"wall"}), "Mine entrance carved into red-rock wall"),
    "canyon_wagon": PlacementRule("canyon_wagon", frozenset({"sand"}), frozenset({"rock", "wall"}), "Abandoned wagon camp on packed trail"),
    "canyon_boulder": PlacementRule("canyon_boulder", frozenset({"sand", "rock"}), frozenset({"wall"}), "Red-rock boulder with gravel contact"),
    "canyon_cart": PlacementRule("canyon_cart", frozenset({"sand"}), frozenset({"wall"}), "Iron ore cart flanking mine trail"),
    # Subway
    "subway_kiosk": PlacementRule("subway_kiosk", frozenset({"platform"}), frozenset({"track_pit", "wall"}), "Tiled transit booth (trains stay on tracks!)"),
    "subway_bench": PlacementRule("subway_bench", frozenset({"platform"}), frozenset({"track_pit", "wall"}), "Platform bench aligned along wall/edge"),
    "subway_pillar": PlacementRule("subway_pillar", frozenset({"platform"}), frozenset({"track_pit", "wall"}), "Load-bearing tiled station pillar"),
    "subway_turnstile": PlacementRule("subway_turnstile", frozenset({"platform"}), frozenset({"track_pit", "wall"}), "Turnstile gate row on concourse"),
}


class SurfaceMap:
    """Grid labelling every 16x16 world cell with its semantic ground material."""

    def __init__(self, default: str = "floor", cell: int = TILE) -> None:
        self.cell = cell
        self.cols = max(1, WORLD_W // cell)
        self.rows = max(1, WORLD_H // cell)
        self._grid: list[str] = [default] * (self.cols * self.rows)

    def paint_rect(self, x: int, y: int, w: int, h: int, surface: str) -> None:
        c = self.cell
        x0 = max(0, x // c)
        y0 = max(0, y // c)
        x1 = min(self.cols - 1, (x + w - 1) // c)
        y1 = min(self.rows - 1, (y + h - 1) // c)
        for gy in range(y0, y1 + 1):
            base = gy * self.cols
            for gx in range(x0, x1 + 1):
                self._grid[base + gx] = surface

    def sample(self, world_x: float, world_y: float) -> str:
        gx = max(0, min(self.cols - 1, int(world_x // self.cell)))
        gy = max(0, min(self.rows - 1, int(world_y // self.cell)))
        return self._grid[gy * self.cols + gx]


def build_surface_map(biome_id: str) -> SurfaceMap:
    """Builds the semantic SurfaceMap matching each biome's painted floor geometry."""
    sm = SurfaceMap(default="floor")
    if biome_id == "city":
        sm.paint_rect(0, 0, WORLD_W, WORLD_H, "road")
        # Sidewalk corners
        for rx, ry, rw, rh in ((0, 0, 156, 102), (320, 0, WORLD_W - 320, 102), (0, 252, 156, WORLD_H - 252), (320, 252, WORLD_W - 320, WORLD_H - 252)):
            sm.paint_rect(rx, ry, rw, rh, "sidewalk")
        # Crosswalk stripes
        sm.paint_rect(168, 92, 140, 16, "crosswalk")
        sm.paint_rect(168, 248, 140, 16, "crosswalk")
        sm.paint_rect(146, 112, 18, 130, "crosswalk")
        sm.paint_rect(314, 112, 18, 130, "crosswalk")
    elif biome_id == "biolab":
        sm.paint_rect(0, 0, WORLD_W, WORLD_H, "floor")
        sm.paint_rect(0, 0, WORLD_W, 38, "wall")
    elif biome_id == "bayou":
        sm.paint_rect(0, 0, WORLD_W, WORLD_H, "water")
        # Piers match _build_bayou decks
        sm.paint_rect(0, 112, 168, 138, "pier")
        sm.paint_rect(168, 0, 144, WORLD_H, "pier")
        sm.paint_rect(392, 74, WORLD_W - 392, 212, "pier")
    elif biome_id == "smeltery":
        sm.paint_rect(0, 0, WORLD_W, WORLD_H, "floor")
        sm.paint_rect(0, 0, WORLD_W, 38, "wall")
        sm.paint_rect(112, 92, 344, 172, "grating")
        sm.paint_rect(468, 92, 20, 152, "lava")
        sm.paint_rect(0, 266, 168, 20, "lava")
    elif biome_id == "frost":
        sm.paint_rect(0, 0, WORLD_W, WORLD_H, "snow")
        sm.paint_rect(338, 149, 60, 34, "ice")
        sm.paint_rect(268, 245, 52, 30, "ice")
        sm.paint_rect(0, 0, 118, 56, "wall")
        sm.paint_rect(228, 0, 186, 56, "wall")
    elif biome_id == "carnival":
        sm.paint_rect(0, 0, WORLD_W, WORLD_H, "floor")
        sm.paint_rect(0, WORLD_H - 108, 152, 108, "wall")
    elif biome_id == "canyon":
        sm.paint_rect(0, 0, WORLD_W, WORLD_H, "sand")
        sm.paint_rect(332, 0, WORLD_W - 332, 58, "rock")
        sm.paint_rect(556, 0, WORLD_W - 556, 138, "rock")
        sm.paint_rect(492, WORLD_H - 54, WORLD_W - 492, 54, "rock")
    elif biome_id == "subway":
        sm.paint_rect(0, 0, WORLD_W, WORLD_H, "platform")
        sm.paint_rect(0, 0, WORLD_W, 88, "track_pit")
        sm.paint_rect(0, 276, WORLD_W, WORLD_H - 276, "track_pit")
    return sm


def check_placement(sm: SurfaceMap, prop_type: str, x: int, y: int, w: int, h: int) -> PlacementRecord:
    """Validates a prop footprint center against its PlacementRule on the SurfaceMap."""
    cx, cy = x + w * 0.5, y + h * 0.5
    surf = sm.sample(cx, cy)
    rule = PLACEMENT_RULES.get(prop_type)
    if rule is None:
        return PlacementRecord(prop_type, x, y, w, h, surf, True, "no specific restriction")
    if surf in rule.forbidden_surfaces:
        return PlacementRecord(prop_type, x, y, w, h, surf, False, f"forbidden surface '{surf}'")
    if rule.allowed_surfaces and surf not in rule.allowed_surfaces:
        return PlacementRecord(prop_type, x, y, w, h, surf, False, f"requires {sorted(rule.allowed_surfaces)}, got '{surf}'")
    return PlacementRecord(prop_type, x, y, w, h, surf, True, rule.note)

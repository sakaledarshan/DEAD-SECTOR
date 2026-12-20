"""Data-driven LevelTemplate definitions, zones, prop slots, and A/B/C variants for all 8 biomes."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ZoneSpec:
    name: str
    kind: str                       # "open", "corridor", "cover", "hazard", "landmark", "spawn"
    rect: tuple[int, int, int, int] # (x, y, w, h) in world coordinates


@dataclass(frozen=True)
class PropSlot:
    rect: tuple[int, int, int, int]
    allowed: tuple[str, ...]
    min_count: int = 1
    max_count: int = 2
    min_spacing: float = 34.0
    collide: bool = True


@dataclass(frozen=True)
class LevelTemplate:
    biome_id: str
    variant: str                    # "A", "B", or "C"
    archetype: str
    landmarks: tuple[str, ...]
    alt_player_spawns: tuple[tuple[int, int], ...]
    zones: tuple[ZoneSpec, ...]
    slots: tuple[PropSlot, ...] = field(default_factory=tuple)
    barrel_clusters: tuple[tuple[int, int], ...] = field(default_factory=tuple)
    min_loops: int = 2
    min_passage_px: int = 20


# Shared tactical templates for all 8 biomes (with 3 alternate layout variants A/B/C per biome)
LEVEL_TEMPLATES: dict[str, LevelTemplate] = {
    "city": LevelTemplate(
        biome_id="city",
        variant="A",
        archetype="Crossroads Plaza + Side Alleys",
        landmarks=("DINER/PHARMACY", "Abandoned Intersection"),
        alt_player_spawns=((214, 176), (264, 168), (196, 198)),
        zones=(
            ZoneSpec("Crossroads Center", "open", (166, 112, 148, 128)),
            ZoneSpec("North Storefronts", "cover", (0, 0, 608, 96)),
            ZoneSpec("East Car Pileup", "cover", (360, 108, 224, 134)),
            ZoneSpec("South Curb Loop", "corridor", (156, 252, 164, 90)),
        ),
        slots=(
            PropSlot((188, 118, 120, 44), ("barricade", "trash_bin"), 1, 2, 42.0),
            PropSlot((340, 118, 120, 120), ("barricade", "wood_crate"), 1, 2, 40.0),
        ),
        barrel_clusters=((122, 184), (392, 152), (288, 248)),
    ),
    "biolab": LevelTemplate(
        biome_id="biolab",
        variant="A",
        archetype="Partitioned Containment Rooms",
        landmarks=("Containment Tubes", "Quarantine Airlocks"),
        alt_player_spawns=((214, 184), (294, 174), (368, 184)),
        zones=(
            ZoneSpec("Central Quarantine", "open", (164, 114, 280, 140)),
            ZoneSpec("West Lab Wing", "corridor", (16, 48, 130, 260)),
            ZoneSpec("East Specimen Wing", "corridor", (462, 48, 130, 260)),
            ZoneSpec("Acid Leak Zones", "hazard", (190, 64, 340, 240)),
        ),
        slots=(
            PropSlot((210, 118, 190, 130), ("steel_cart", "bio_barrel"), 1, 2, 48.0),
        ),
        barrel_clusters=((266, 212), (416, 138)),
    ),
    "bayou": LevelTemplate(
        biome_id="bayou",
        variant="A",
        archetype="Pier Network Over Slow Water",
        landmarks=("Central Boardwalk", "Tin Shack & Cypress Rim"),
        alt_player_spawns=((208, 178), (242, 156), (446, 182)),
        zones=(
            ZoneSpec("West Pier", "cover", (0, 112, 168, 138)),
            ZoneSpec("Central Bridge", "open", (168, 0, 144, 352)),
            ZoneSpec("East Shack Deck", "cover", (392, 74, 216, 212)),
            ZoneSpec("Murky Swamp Water", "hazard", (312, 0, 80, 352)),
        ),
        slots=(
            PropSlot((42, 134, 108, 92), ("wood_crate", "wood_barrel"), 1, 2, 38.0),
            PropSlot((422, 116, 132, 128), ("wood_crate", "wood_barrel"), 2, 3, 40.0),
        ),
        barrel_clusters=((226, 114), (264, 246), (456, 188)),
    ),
    "smeltery": LevelTemplate(
        biome_id="smeltery",
        variant="A",
        archetype="Foundry Grates & Lava Channels",
        landmarks=("Arched Blast Furnaces", "Molten Cross-Bridges"),
        alt_player_spawns=((232, 174), (294, 186), (176, 148)),
        zones=(
            ZoneSpec("Foundry Core", "open", (112, 92, 344, 172)),
            ZoneSpec("Blast Wall", "landmark", (0, 0, 608, 44)),
            ZoneSpec("Lava Channels", "hazard", (460, 80, 148, 220)),
        ),
        slots=(
            PropSlot((146, 118, 260, 118), ("pallet", "wood_crate"), 2, 3, 48.0),
        ),
        barrel_clusters=((162, 128), (354, 152), (432, 186)),
    ),
    "frost": LevelTemplate(
        biome_id="frost",
        variant="A",
        archetype="Frozen Lake Ring & Arctic Outpost",
        landmarks=("Corrugated Arctic Huts", "Radar Dish & Ice Lake"),
        alt_player_spawns=((224, 178), (192, 152), (288, 198)),
        zones=(
            ZoneSpec("Ice Sheet Center", "hazard", (260, 140, 156, 138)),
            ZoneSpec("Burning Barrel Camp", "landmark", (142, 112, 86, 72)),
            ZoneSpec("Cargo Perimeter", "cover", (16, 210, 560, 120)),
        ),
        slots=(
            PropSlot((188, 86, 240, 170), ("wood_crate", "barbed_wire"), 2, 3, 48.0),
        ),
        barrel_clusters=((148, 266), (438, 178), (318, 92)),
    ),
    "carnival": LevelTemplate(
        biome_id="carnival",
        variant="A",
        archetype="Midway Ring Loop & Bumper Rink",
        landmarks=("Circus Tents", "Neon Bumper-Car Rink"),
        alt_player_spawns=((224, 178), (278, 172), (238, 198)),
        zones=(
            ZoneSpec("Midway Ring", "open", (152, 72, 360, 200)),
            ZoneSpec("Prize & Game Stalls", "cover", (312, 0, 224, 62)),
            ZoneSpec("Bumper Rink", "landmark", (0, 244, 152, 108)),
        ),
        slots=(
            PropSlot((220, 108, 220, 146), ("barricade", "wood_crate"), 2, 3, 46.0),
        ),
        barrel_clusters=((354, 198), (472, 214), (242, 126)),
    ),
    "canyon": LevelTemplate(
        biome_id="canyon",
        variant="A",
        archetype="Saloon Street & Red-Rock Choke",
        landmarks=("Western Saloon Porch", "Terracotta Cliffs"),
        alt_player_spawns=((196, 176), (262, 178), (308, 154)),
        zones=(
            ZoneSpec("Dusty Main Street", "open", (120, 88, 360, 180)),
            ZoneSpec("Saloon Porch", "landmark", (0, 26, 98, 148)),
            ZoneSpec("Canyon Cliffs", "cover", (332, 0, 276, 66)),
        ),
        slots=(
            PropSlot((186, 114, 240, 142), ("wood_crate", "wood_barrel"), 2, 3, 48.0),
        ),
        barrel_clusters=((268, 122), (434, 212), (186, 238)),
    ),
    "subway": LevelTemplate(
        biome_id="subway",
        variant="A",
        archetype="Transit Platform & Live Third Rail",
        landmarks=("Graffiti Train Cars", "Electrified Third Rail"),
        alt_player_spawns=((212, 176), (288, 168), (358, 182)),
        zones=(
            ZoneSpec("Main Platform", "open", (32, 92, 540, 164)),
            ZoneSpec("Train Doors", "spawn", (210, 0, 398, 86)),
            ZoneSpec("Live Tracks", "hazard", (0, 276, 608, 76)),
        ),
        slots=(
            PropSlot((188, 122, 290, 112), ("bench", "wood_crate"), 2, 3, 52.0),
        ),
        barrel_clusters=((324, 178), (498, 152), (138, 134)),
    ),
}

VARIANT_LABELS: tuple[str, ...] = ("A", "B", "C")


def pick_variant(seed: int) -> str:
    """Deterministically picks layout variant A, B, or C from run/arena seed."""
    return VARIANT_LABELS[abs(int(seed)) % 3]

"""Global constants, color palettes, weapon specs, biome definitions, and keybinds."""

from __future__ import annotations

from dataclasses import dataclass

# --- Virtual Canvas & Display ---
VIRTUAL_W = 480
VIRTUAL_H = 270
HUD_H = 26
PLAY_H = VIRTUAL_H - HUD_H  # 244 px playable height

WINDOW_W = 1440
WINDOW_H = 810
FPS = 60
MAX_DT = 0.05

# Arena world dimensions (native 1:1 with baked 960x544 biome artwork for proper entity scale)
WORLD_W = 960
WORLD_H = 544
TILE = 16

GAME_TITLE = "DEAD SECTOR"
HIGHSCORE_FILE = "highscore.json"

# --- Shared Palette ---
OUTLINE = (20, 20, 24)           # #141418 crisp pixel outline
HUD_BG = (18, 21, 28)            # #12151C dark slate HUD bar
HUD_BORDER = (50, 56, 70)        # #323846 bottom divider
HUD_SHADOW = (10, 12, 16)

COLOR_WHITE = (244, 245, 248)
COLOR_CREAM = (232, 224, 200)
COLOR_GOLD = (246, 202, 86)      # Score text
COLOR_RED = (224, 58, 52)        # Health pips
COLOR_RED_DARK = (118, 26, 28)
COLOR_RED_BRIGHT = (255, 110, 92)
COLOR_GREEN = (98, 214, 96)
COLOR_ACID = (146, 246, 56)
COLOR_CYAN = (96, 232, 248)      # Stamina / lab light
COLOR_ORANGE = (255, 154, 48)
COLOR_YELLOW = (255, 224, 88)
COLOR_GRAY = (148, 154, 168)
COLOR_DARK_GRAY = (52, 56, 68)
COLOR_BLOOD = (162, 22, 26)
COLOR_BLOOD_BRIGHT = (212, 34, 38)
COLOR_BLOOD_DARK = (96, 12, 16)

# --- Game States ---
STATE_TITLE = "TITLE"
STATE_PLAYING = "PLAYING"
STATE_BOSS_INTRO = "BOSS_INTRO"
STATE_WAVE_CLEAR = "WAVE_CLEAR"
STATE_PAUSED = "PAUSED"
STATE_GAME_OVER = "GAME_OVER"
STATE_META_HUB = "META_HUB"
STATE_OPTIONS = "OPTIONS"
STATE_VICTORY = "VICTORY"

# --- Player Constants ---
PLAYER_RADIUS = 6.5
PLAYER_BASE_SPEED = 98.0
PLAYER_DASH_SPEED = 275.0
PLAYER_DASH_DURATION = 0.16
PLAYER_DASH_COOLDOWN = 0.95
PLAYER_IFRAME_AFTER_HIT = 0.65
PLAYER_BASE_MAX_HP = 8
PLAYER_START_GRENADES = 3
PLAYER_MAX_GRENADES = 6
OVERCHARGE_DURATION = 8.0

# --- Grenade Constants ---
GRENADE_SPEED = 185.0
GRENADE_FUSE = 1.05
GRENADE_RADIUS = 56.0
GRENADE_DAMAGE = 135.0
GRENADE_KNOCKBACK = 220.0

# --- Explosive Barrel Constants ---
BARREL_EXPLODE_RADIUS = 64.0
BARREL_EXPLODE_DAMAGE = 155.0


@dataclass(frozen=True)
class WeaponSpec:
    id: str
    name: str
    hud_label: str
    ammo_prefix: str
    mag_size: int
    start_reserve: int
    max_reserve: int
    infinite_reserve: bool
    damage: float
    pellets: int
    spread_deg: float
    fire_rate: float      # shots per second
    reload_time: float    # seconds
    bullet_speed: float
    knockback: float
    shake: float
    muzzle_len: int
    auto: bool
    casing_color: tuple[int, int, int]
    tracer_color: tuple[int, int, int]
    tracer_len: float
    ammo_pickup: int
    is_melee: bool = False
    melee_range: float = 0.0
    melee_arc_deg: float = 0.0


WEAPONS: tuple[WeaponSpec, ...] = (
    WeaponSpec(
        id="pistol",
        name="PISTOL",
        hud_label="PISTOL",
        ammo_prefix="AMMO:",
        mag_size=12,
        start_reserve=999,
        max_reserve=999,
        infinite_reserve=True,
        damage=24.0,
        pellets=1,
        spread_deg=2.2,
        fire_rate=4.8,
        reload_time=0.85,
        bullet_speed=360.0,
        knockback=68.0,
        shake=1.6,
        muzzle_len=11,
        auto=False,
        casing_color=(218, 184, 72),
        tracer_color=(255, 224, 128),
        tracer_len=9.0,
        ammo_pickup=0,
    ),
    WeaponSpec(
        id="shotgun",
        name="SHOTGUN",
        hud_label="SHOTGUN",
        ammo_prefix="SHELLS:",
        mag_size=6,
        start_reserve=18,
        max_reserve=36,
        infinite_reserve=False,
        damage=21.0,
        pellets=6,
        spread_deg=15.0,
        fire_rate=1.35,
        reload_time=1.45,
        bullet_speed=310.0,
        knockback=115.0,
        shake=4.4,
        muzzle_len=15,
        auto=False,
        casing_color=(196, 48, 42),
        tracer_color=(255, 198, 92),
        tracer_len=11.0,
        ammo_pickup=8,
    ),
    WeaponSpec(
        id="rifle",
        name="ASSAULT RIFLE",
        hud_label="RIFLE",
        ammo_prefix="AMMO:",
        mag_size=24,
        start_reserve=90,
        max_reserve=180,
        infinite_reserve=False,
        damage=17.0,
        pellets=1,
        spread_deg=4.2,
        fire_rate=9.5,
        reload_time=1.2,
        bullet_speed=395.0,
        knockback=42.0,
        shake=1.9,
        muzzle_len=16,
        auto=True,
        casing_color=(226, 194, 82),
        tracer_color=(255, 214, 108),
        tracer_len=12.0,
        ammo_pickup=30,
    ),
    WeaponSpec(
        id="bat",
        name="SPIKED BAT",
        hud_label="BAT",
        ammo_prefix="MELEE:",
        mag_size=1,
        start_reserve=999,
        max_reserve=999,
        infinite_reserve=True,
        damage=46.0,
        pellets=1,
        spread_deg=0.0,
        fire_rate=2.4,
        reload_time=0.0,
        bullet_speed=0.0,
        knockback=195.0,
        shake=3.6,
        muzzle_len=24,
        auto=True,
        casing_color=(168, 118, 68),
        tracer_color=(244, 240, 218),
        tracer_len=0.0,
        ammo_pickup=0,
        is_melee=True,
        melee_range=34.0,
        melee_arc_deg=132.0,
    ),
)

WEAPON_BY_ID = {w.id: w for w in WEAPONS}


@dataclass(frozen=True)
class EnemySpec:
    id: str
    hp: float
    speed: float
    radius: float
    damage: int
    score: int
    knockback_resist: float = 0.0   # 0 = full knockback, 1 = immune
    heavy: bool = False             # triggers hitstop on death
    boss: bool = False
    acid_immune: bool = False
    armor_front: bool = False       # welder mask halves frontal shots


ENEMY_SPECS: dict[str, EnemySpec] = {
    # City Streets
    "shambler": EnemySpec("shambler", hp=44, speed=33, radius=6.0, damage=1, score=100),
    "runner": EnemySpec("runner", hp=30, speed=62, radius=5.5, damage=1, score=140),
    # Bio-Lab
    "hazmat": EnemySpec("hazmat", hp=66, speed=36, radius=6.5, damage=1, score=160, acid_immune=True),
    "lab_runner": EnemySpec("lab_runner", hp=34, speed=68, radius=5.5, damage=1, score=150),
    "bloated": EnemySpec("bloated", hp=125, speed=26, radius=9.0, damage=2, score=280, knockback_resist=0.55, heavy=True, acid_immune=True),
    # Dead Bayou
    "drowned": EnemySpec("drowned", hp=52, speed=38, radius=6.0, damage=1, score=130),
    "bog": EnemySpec("bog", hp=98, speed=29, radius=7.5, damage=1, score=210, knockback_resist=0.35),
    "gator": EnemySpec("gator", hp=76, speed=46, radius=7.5, damage=2, score=260, knockback_resist=0.4, heavy=True),
    # Smeltery
    "welder": EnemySpec("welder", hp=72, speed=34, radius=6.5, damage=1, score=190, armor_front=True, knockback_resist=0.25),
    "crawler": EnemySpec("crawler", hp=34, speed=66, radius=5.5, damage=1, score=155),
    "juggernaut": EnemySpec("juggernaut", hp=185, speed=28, radius=10.5, damage=2, score=380, knockback_resist=0.78, heavy=True),
    # Frost Base
    "parka": EnemySpec("parka", hp=62, speed=39, radius=6.5, damage=1, score=155),
    "ice_brute": EnemySpec("ice_brute", hp=150, speed=31, radius=9.5, damage=2, score=320, knockback_resist=0.82, heavy=True),
    "wolf": EnemySpec("wolf", hp=38, speed=84, radius=5.5, damage=1, score=185),
    # Dead Carnival
    "clown": EnemySpec("clown", hp=56, speed=46, radius=6.0, damage=1, score=175),
    "strongman": EnemySpec("strongman", hp=135, speed=34, radius=9.0, damage=2, score=310, knockback_resist=0.65, heavy=True),
    "balloon_runner": EnemySpec("balloon_runner", hp=36, speed=74, radius=5.5, damage=1, score=170),
    "ringmaster": EnemySpec("ringmaster", hp=460, speed=39, radius=12.5, damage=2, score=1200, knockback_resist=0.86, heavy=True, boss=True),
    # Dust Canyon
    "outlaw": EnemySpec("outlaw", hp=58, speed=48, radius=6.0, damage=1, score=175),
    "miner": EnemySpec("miner", hp=78, speed=36, radius=6.5, damage=1, score=195, armor_front=True, knockback_resist=0.25),
    "scorpion": EnemySpec("scorpion", hp=52, speed=64, radius=6.5, damage=1, score=225, knockback_resist=0.25),
    "prospector": EnemySpec("prospector", hp=170, speed=30, radius=10.0, damage=2, score=360, knockback_resist=0.78, heavy=True),
    # Subway
    "commuter": EnemySpec("commuter", hp=56, speed=40, radius=6.0, damage=1, score=165),
    "riot_cop": EnemySpec("riot_cop", hp=88, speed=35, radius=6.5, damage=1, score=220, armor_front=True, knockback_resist=0.35),
    "sewer_zombie": EnemySpec("sewer_zombie", hp=50, speed=50, radius=6.0, damage=1, score=170),
    "electro_brute": EnemySpec("electro_brute", hp=195, speed=31, radius=10.5, damage=2, score=410, knockback_resist=0.80, heavy=True),
    # Biome signature creatures & twists
    "street_dog": EnemySpec("street_dog", hp=32, speed=78, radius=5.0, damage=1, score=150),
    "lab_rat": EnemySpec("lab_rat", hp=14, speed=82, radius=3.5, damage=1, score=65),
    "moccasin": EnemySpec("moccasin", hp=34, speed=76, radius=4.5, damage=1, score=165),
    "swamp_witch": EnemySpec("swamp_witch", hp=86, speed=26, radius=6.5, damage=1, score=260, knockback_resist=0.30, heavy=True),
    "cinder_beetle": EnemySpec("cinder_beetle", hp=36, speed=54, radius=5.0, damage=1, score=185, acid_immune=True),
    "frost_spider": EnemySpec("frost_spider", hp=40, speed=68, radius=5.0, damage=1, score=175),
    "rattlesnake": EnemySpec("rattlesnake", hp=36, speed=62, radius=4.5, damage=1, score=180),
    "sewer_rat": EnemySpec("sewer_rat", hp=18, speed=86, radius=3.5, damage=1, score=75),
    # 8 Sector Bosses (scaled up +20-30% radius for imposing 1.5x-1.75x presence!)
    "boss_wrecker": EnemySpec("boss_wrecker", hp=420, speed=34, radius=14.5, damage=2, score=1200, knockback_resist=0.86, heavy=True, boss=True, armor_front=True),
    "boss_specimen_zero": EnemySpec("boss_specimen_zero", hp=480, speed=30, radius=15.5, damage=2, score=1350, knockback_resist=0.88, heavy=True, boss=True, acid_immune=True),
    "boss_bonejaw": EnemySpec("boss_bonejaw", hp=460, speed=46, radius=16.0, damage=2, score=1450, knockback_resist=0.84, heavy=True, boss=True),
    "boss_forgemaster": EnemySpec("boss_forgemaster", hp=560, speed=26, radius=16.5, damage=2, score=1600, knockback_resist=0.92, heavy=True, boss=True),
    "boss_wendigo": EnemySpec("boss_wendigo", hp=500, speed=52, radius=13.5, damage=2, score=1700, knockback_resist=0.84, heavy=True, boss=True),
    "boss_deadeye": EnemySpec("boss_deadeye", hp=340, speed=48, radius=11.5, damage=1, score=950, knockback_resist=0.76, heavy=True, boss=True),
    "boss_boomer": EnemySpec("boss_boomer", hp=380, speed=38, radius=12.5, damage=2, score=950, knockback_resist=0.84, heavy=True, boss=True),
    "boss_conductor": EnemySpec("boss_conductor", hp=660, speed=34, radius=16.0, damage=2, score=2200, knockback_resist=0.90, heavy=True, boss=True),
}

BOSS_DISPLAY_NAMES: dict[str, str] = {
    "boss_wrecker": "THE WRECKER",
    "boss_specimen_zero": "SPECIMEN ZERO",
    "boss_bonejaw": "OLD BONEJAW",
    "boss_forgemaster": "THE FORGEMASTER",
    "boss_wendigo": "ALPHA WENDIGO",
    "ringmaster": "THE RINGMASTER",
    "boss_deadeye": "DEADEYE",
    "boss_boomer": "BOOMER",
    "boss_conductor": "THE CONDUCTOR",
}


@dataclass(frozen=True)
class BiomeSpec:
    id: str
    name: str
    short_desc: str
    ambient_tint: tuple[int, int, int]    # multiplicative ambient light (255 = no darkening)
    accent_color: tuple[int, int, int]
    bg_color: tuple[int, int, int]
    waves_label: str
    footprints: bool = False


BIOMES: tuple[BiomeSpec, ...] = (
    BiomeSpec(
        id="city",
        name="CITY STREETS",
        short_desc="Cars & shamblers",
        ambient_tint=(166, 170, 186),
        accent_color=(244, 174, 72),
        bg_color=(56, 58, 62),
        waves_label="W1-3",
    ),
    BiomeSpec(
        id="biolab",
        name="BIO-LAB",
        short_desc="Acid & brutes",
        ambient_tint=(146, 178, 182),
        accent_color=(116, 236, 198),
        bg_color=(64, 82, 82),
        waves_label="W4-6",
    ),
    BiomeSpec(
        id="bayou",
        name="DEAD BAYOU",
        short_desc="Piers & gators",
        ambient_tint=(144, 156, 134),
        accent_color=(244, 184, 82),
        bg_color=(42, 52, 34),
        waves_label="W7-9",
    ),
    BiomeSpec(
        id="smeltery",
        name="SMELTERY",
        short_desc="Lava & magma",
        ambient_tint=(172, 140, 122),
        accent_color=(255, 138, 42),
        bg_color=(46, 42, 42),
        waves_label="W10-12",
    ),
    BiomeSpec(
        id="frost",
        name="FROST BASE",
        short_desc="Snow & wolves",
        ambient_tint=(162, 184, 218),
        accent_color=(112, 206, 255),
        bg_color=(168, 184, 202),
        waves_label="W13-15",
        footprints=True,
    ),
    BiomeSpec(
        id="carnival",
        name="DEAD CARNIVAL",
        short_desc="Clowns & boss",
        ambient_tint=(178, 152, 158),
        accent_color=(255, 192, 92),
        bg_color=(86, 62, 62),
        waves_label="W16-18",
    ),
    BiomeSpec(
        id="canyon",
        name="DUST CANYON",
        short_desc="Outlaws & dust",
        ambient_tint=(214, 184, 154),
        accent_color=(236, 156, 74),
        bg_color=(162, 108, 68),
        waves_label="W19-21",
        footprints=True,
    ),
    BiomeSpec(
        id="subway",
        name="SUBWAY",
        short_desc="Rails & shocks",
        ambient_tint=(148, 166, 184),
        accent_color=(98, 222, 255),
        bg_color=(52, 58, 68),
        waves_label="W22-24+",
    ),
)

BIOME_BY_ID = {b.id: b for b in BIOMES}


@dataclass(frozen=True)
class UpgradeSpec:
    id: str
    title: str
    subtitle: str
    color: tuple[int, int, int]


UPGRADES: tuple[UpgradeSpec, ...] = (
    UpgradeSpec("hp_up", "+2 MAX HP", "Full heal & armor", (230, 74, 72)),
    UpgradeSpec("reload", "+20% RELOAD", "Faster mag swaps", (98, 214, 232)),
    UpgradeSpec("speed", "+15% SPEED", "Quicker footwork", (112, 232, 128)),
    UpgradeSpec("damage", "+25% DAMAGE", "Deadlier rounds", (255, 198, 72)),
    UpgradeSpec("supply", "FULL SUPPLY", "Ammo & +2 grenades", (236, 162, 82)),
)

# Register the 6 new special infected cleanly from data_tables
try:
    from data_tables import SPECIAL_ENEMY_SPECS as _SPECIAL_ENEMY_SPECS
    ENEMY_SPECS.update(_SPECIAL_ENEMY_SPECS)
except Exception:
    pass

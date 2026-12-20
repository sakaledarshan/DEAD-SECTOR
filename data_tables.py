"""Data-driven tables for weapons, perks, synergies, specials, survivors, difficulties, and achievements."""

from __future__ import annotations

from dataclasses import dataclass
import datetime
import hashlib

from settings import EnemySpec, WeaponSpec


# ---------------------------------------------------------------------------
# Expanded Arsenal (12 Total Weapons) + Rarity Tiers + Evolutions
# ---------------------------------------------------------------------------

RARITY_TIERS: tuple[tuple[str, float, float, tuple[int, int, int]], ...] = (
    # (name, weight, dmg_mult, color)
    ("COMMON", 0.55, 1.00, (196, 202, 212)),
    ("UNCOMMON", 0.25, 1.15, (108, 224, 118)),
    ("RARE", 0.13, 1.32, (88, 178, 248)),
    ("EPIC", 0.05, 1.50, (196, 112, 252)),
    ("LEGENDARY", 0.02, 1.78, (255, 198, 66)),
)

EXTRA_WEAPONS: tuple[WeaponSpec, ...] = (
    WeaponSpec("smg", "SMG", "SMG", "AMMO:", mag_size=32, start_reserve=128, max_reserve=256,
               infinite_reserve=False, damage=12.0, pellets=1, spread_deg=6.5, fire_rate=13.5,
               reload_time=1.05, bullet_speed=360.0, knockback=24.0, shake=1.2, muzzle_len=13,
               auto=True, casing_color=(224, 192, 84), tracer_color=(255, 224, 128), tracer_len=9.0, ammo_pickup=40),
    WeaponSpec("revolver", "REVOLVER", "REVOLVER", "AMMO:", mag_size=6, start_reserve=36, max_reserve=72,
               infinite_reserve=False, damage=52.0, pellets=1, spread_deg=1.4, fire_rate=2.5,
               reload_time=1.15, bullet_speed=440.0, knockback=118.0, shake=3.2, muzzle_len=13,
               auto=False, casing_color=(232, 186, 62), tracer_color=(255, 240, 168), tracer_len=14.0, ammo_pickup=12),
    WeaponSpec("double_barrel", "DOUBLE-BARREL", "DB SHOTTY", "SHELLS:", mag_size=2, start_reserve=18, max_reserve=40,
               infinite_reserve=False, damage=24.0, pellets=9, spread_deg=20.0, fire_rate=1.8,
               reload_time=1.25, bullet_speed=300.0, knockback=158.0, shake=6.2, muzzle_len=15,
               auto=False, casing_color=(196, 48, 42), tracer_color=(255, 178, 72), tracer_len=10.0, ammo_pickup=8),
    WeaponSpec("crossbow", "CROSSBOW", "XBOW", "BOLTS:", mag_size=5, start_reserve=25, max_reserve=55,
               infinite_reserve=False, damage=68.0, pellets=1, spread_deg=0.8, fire_rate=1.6,
               reload_time=1.35, bullet_speed=420.0, knockback=82.0, shake=2.0, muzzle_len=15,
               auto=False, casing_color=(132, 92, 54), tracer_color=(192, 224, 242), tracer_len=15.0, ammo_pickup=8),
    WeaponSpec("flamethrower", "FLAMETHROWER", "FLAMER", "FUEL:", mag_size=40, start_reserve=120, max_reserve=240,
               infinite_reserve=False, damage=11.0, pellets=1, spread_deg=11.0, fire_rate=14.0,
               reload_time=1.8, bullet_speed=205.0, knockback=12.0, shake=0.9, muzzle_len=16,
               auto=True, casing_color=(255, 118, 32), tracer_color=(255, 148, 36), tracer_len=8.0, ammo_pickup=40),
    WeaponSpec("minigun", "MINIGUN", "MINIGUN", "AMMO:", mag_size=80, start_reserve=160, max_reserve=320,
               infinite_reserve=False, damage=13.5, pellets=1, spread_deg=8.2, fire_rate=18.0,
               reload_time=2.4, bullet_speed=390.0, knockback=36.0, shake=2.1, muzzle_len=18,
               auto=True, casing_color=(232, 198, 78), tracer_color=(255, 224, 112), tracer_len=13.0, ammo_pickup=60),
    WeaponSpec("railgun", "RAILGUN", "RAILGUN", "CELLS:", mag_size=4, start_reserve=16, max_reserve=36,
               infinite_reserve=False, damage=145.0, pellets=1, spread_deg=0.0, fire_rate=0.9,
               reload_time=1.75, bullet_speed=640.0, knockback=175.0, shake=6.5, muzzle_len=18,
               auto=False, casing_color=(88, 224, 248), tracer_color=(124, 244, 255), tracer_len=24.0, ammo_pickup=4),
    WeaponSpec("arc_gun", "ARC GUN", "ARC GUN", "CELLS:", mag_size=14, start_reserve=56, max_reserve=112,
               infinite_reserve=False, damage=28.0, pellets=1, spread_deg=3.0, fire_rate=4.2,
               reload_time=1.35, bullet_speed=420.0, knockback=44.0, shake=1.8, muzzle_len=15,
               auto=True, casing_color=(98, 232, 255), tracer_color=(148, 248, 255), tracer_len=16.0, ammo_pickup=14),
)

# Evolution map: (weapon_id, required_perk_tag) -> (evolved_name, dmg_mult, bonus_desc)
WEAPON_EVOLUTIONS: dict[tuple[str, str], tuple[str, float, str]] = {
    ("pistol", "CRIT"): ("DEADMAN'S HAND", 1.85, "High-crit piercing rounds"),
    ("shotgun", "EXPLOSIVE"): ("HELLFIRE BREAKER", 1.65, "Explosive flechette blast"),
    ("rifle", "SHOCK"): ("TESLA CARBINE", 1.60, "Chain-lightning bursts"),
    ("bat", "FIRE"): ("INFERNO SLUGGER", 1.75, "Ignites & blasts foes"),
    ("smg", "SPEED"): ("BULLET STORM", 1.55, "Zero-drag rapid volley"),
    ("flamethrower", "EXPLOSIVE"): ("NAPALM ENGINE", 1.65, "Burning corpses explode"),
    ("arc_gun", "SHOCK"): ("STORM COIL", 1.75, "4-target chain lightning"),
}


# ---------------------------------------------------------------------------
# 6 New Special Infected Definitions
# ---------------------------------------------------------------------------

SPECIAL_ENEMY_SPECS: dict[str, EnemySpec] = {
    "spitter": EnemySpec("spitter", hp=58, speed=36, radius=6.0, damage=1, score=220, acid_immune=True),
    "lurker": EnemySpec("lurker", hp=52, speed=74, radius=5.5, damage=1, score=240),
    "exploder": EnemySpec("exploder", hp=46, speed=50, radius=7.0, damage=2, score=250, acid_immune=True),
    "shielded": EnemySpec("shielded", hp=110, speed=32, radius=7.5, damage=1, score=260, armor_front=True, knockback_resist=0.45),
    "summoner": EnemySpec("summoner", hp=84, speed=26, radius=6.5, damage=1, score=310, heavy=True),
    "screamer": EnemySpec("screamer", hp=42, speed=42, radius=5.5, damage=1, score=230),
}


# ---------------------------------------------------------------------------
# 42+ Data-Driven Perks (6 Categories + Rarity Weights + Synergy Tags)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PerkSpec:
    id: str
    title: str
    subtitle: str
    category: str                  # OFFENSE, DEFENSE, MOBILITY, EXPLOSIVE, ELEMENTAL, UTILITY
    rarity: str                    # COMMON, UNCOMMON, RARE, EPIC
    tags: tuple[str, ...]
    color: tuple[int, int, int]
    stat_key: str
    stat_val: float
    max_stacks: int = 5


RARITY_WEIGHTS: dict[str, float] = {
    "COMMON": 1.0,
    "UNCOMMON": 0.62,
    "RARE": 0.34,
    "EPIC": 0.14,
}

PERKS: tuple[PerkSpec, ...] = (
    # OFFENSE (10)
    PerkSpec("hp_up", "+2 MAX HP", "Full heal & vitals", "DEFENSE", "COMMON", ("HP",), (230, 74, 72), "max_hp", 2, 6),
    PerkSpec("damage", "+25% DAMAGE", "Heavy rounds", "OFFENSE", "COMMON", ("DMG",), (255, 168, 66), "damage_mult", 0.25, 6),
    PerkSpec("crit_chance", "+12% CRIT", "Vital hits x2", "OFFENSE", "UNCOMMON", ("CRIT", "DMG"), (255, 224, 88), "crit_chance", 0.12, 5),
    PerkSpec("crit_dmg", "+40% CRIT DMG", "Lethal precision", "OFFENSE", "RARE", ("CRIT",), (255, 198, 66), "crit_mult", 0.40, 4),
    PerkSpec("fire_rate", "+18% FIRE RATE", "Hair trigger", "OFFENSE", "UNCOMMON", ("SPEED", "DMG"), (246, 202, 86), "fire_rate_mult", 0.18, 5),
    PerkSpec("pierce", "+1 PIERCE", "Shots penetrate", "OFFENSE", "RARE", ("CRIT",), (146, 224, 248), "pierce", 1, 3),
    PerkSpec("knockback", "+35% KNOCKBACK", "Heavy impact", "OFFENSE", "COMMON", ("DMG",), (196, 178, 138), "knockback_mult", 0.35, 4),
    PerkSpec("melee_cleave", "+35% MELEE DMG", "Wider bat arc", "OFFENSE", "UNCOMMON", ("MELEE",), (218, 128, 72), "melee_mult", 0.35, 4),
    PerkSpec("boss_slayer", "+30% BOSS DMG", "Heavy caliber", "OFFENSE", "RARE", ("DMG", "CRIT"), (255, 96, 78), "boss_mult", 0.30, 4),
    PerkSpec("executioner", "+40% LOW-HP DMG", "Finish wounded", "OFFENSE", "EPIC", ("CRIT", "DMG"), (236, 62, 68), "exec_mult", 0.40, 2),
    # DEFENSE (7)
    PerkSpec("armor_plate", "+2 ARMOR", "Blocks 1 hit each", "DEFENSE", "UNCOMMON", ("HP", "ARMOR"), (138, 168, 212), "armor", 2, 5),
    PerkSpec("regen_kill", "VAMPIRIC", "Heal every 25 kills", "DEFENSE", "RARE", ("LEECH", "HP"), (218, 52, 74), "leech_kills", 1, 3),
    PerkSpec("thorns", "THORNS", "Hurt attackers back", "DEFENSE", "UNCOMMON", ("ARMOR",), (178, 118, 146), "thorns", 25, 4),
    PerkSpec("iframe_up", "+0.35s I-FRAMES", "Safer recovery", "DEFENSE", "COMMON", ("SPEED",), (112, 206, 238), "iframe_bonus", 0.35, 3),
    PerkSpec("haz_resist", "HAZARD SUIT", "-50% acid/lava dmg", "DEFENSE", "UNCOMMON", ("ARMOR",), (132, 216, 118), "hazard_resist", 0.50, 2),
    PerkSpec("second_wind", "SECOND WIND", "Survive lethal once", "DEFENSE", "EPIC", ("HP",), (255, 224, 138), "revives", 1, 2),
    PerkSpec("supply", "FULL SUPPLY", "Ammo & +2 grenades", "UTILITY", "COMMON", ("EXPLOSIVE",), (246, 202, 86), "supply", 1, 9),
    # MOBILITY (6)
    PerkSpec("speed", "+15% SPEED", "Quicker footwork", "MOBILITY", "COMMON", ("SPEED",), (112, 232, 128), "speed_mult", 0.15, 5),
    PerkSpec("reload", "+20% RELOAD", "Faster mag swaps", "MOBILITY", "COMMON", ("SPEED",), (98, 214, 232), "reload_mult", 0.20, 5),
    PerkSpec("dash_cd", "-25% DASH CD", "Frequent dodge", "MOBILITY", "UNCOMMON", ("SPEED",), (96, 232, 248), "dash_cd_mult", 0.25, 3),
    PerkSpec("dash_trail", "FLAME DASH", "Dash leaves fire", "MOBILITY", "RARE", ("FIRE", "SPEED"), (255, 132, 38), "flame_dash", 1, 2),
    PerkSpec("fleet_reload", "SLIDE RELOAD", "Dash reloads 50%", "MOBILITY", "RARE", ("SPEED",), (118, 244, 188), "dash_reload", 1, 1),
    PerkSpec("ghost_step", "PHANTOM STEP", "Longer dash i-frame", "MOBILITY", "UNCOMMON", ("SPEED",), (176, 224, 255), "dash_iframe", 0.12, 3),
    # EXPLOSIVE (6)
    PerkSpec("blast_rad", "+28% BLAST RAD", "Bigger booms", "EXPLOSIVE", "UNCOMMON", ("EXPLOSIVE",), (255, 154, 48), "blast_mult", 0.28, 4),
    PerkSpec("blast_dmg", "+35% BLAST DMG", "Heavy ordnance", "EXPLOSIVE", "UNCOMMON", ("EXPLOSIVE",), (255, 118, 42), "blast_dmg_mult", 0.35, 4),
    PerkSpec("frag_cap", "+2 MAX GRENADES", "Refill frag belt", "EXPLOSIVE", "COMMON", ("EXPLOSIVE",), (124, 186, 98), "max_grenades", 2, 3),
    PerkSpec("pyro_boom", "PYRO BLAST", "Burning foes explode", "EXPLOSIVE", "EPIC", ("FIRE", "EXPLOSIVE"), (255, 96, 28), "pyro_boom", 1, 1),
    PerkSpec("cluster_nade", "CLUSTER FRAG", "Grenades split x3", "EXPLOSIVE", "RARE", ("EXPLOSIVE",), (255, 198, 62), "cluster_nade", 1, 2),
    PerkSpec("barrel_luck", "FUEL RICH", "Extra boom barrels", "EXPLOSIVE", "COMMON", ("EXPLOSIVE",), (224, 82, 54), "barrel_bonus", 1, 3),
    # ELEMENTAL (8)
    PerkSpec("incendiary", "INCENDIARY", "Shots ignite foes", "ELEMENTAL", "UNCOMMON", ("FIRE",), (255, 128, 36), "burn_chance", 0.30, 3),
    PerkSpec("frost_ammo", "CRYO ROUNDS", "Shots chill & slow", "ELEMENTAL", "UNCOMMON", ("FROST",), (112, 214, 255), "freeze_chance", 0.28, 3),
    PerkSpec("toxic_tips", "TOXIC ROUNDS", "Shots poison foes", "ELEMENTAL", "UNCOMMON", ("TOXIC",), (146, 246, 56), "poison_chance", 0.32, 3),
    PerkSpec("shock_ammo", "VOLT ROUNDS", "Shots chain spark", "ELEMENTAL", "RARE", ("SHOCK",), (96, 232, 255), "shock_chance", 0.26, 3),
    PerkSpec("crit_volt", "ARC CRIT", "Crits chain lightning", "ELEMENTAL", "EPIC", ("CRIT", "SHOCK"), (148, 248, 255), "crit_chain", 1, 1),
    PerkSpec("wet_shock", "CONDUCTOR", "Wet+Shock 2x dmg", "ELEMENTAL", "RARE", ("SHOCK",), (88, 206, 255), "wet_shock", 1, 1),
    PerkSpec("frostbite", "SHATTER", "Frozen foes take +40%", "ELEMENTAL", "RARE", ("FROST", "CRIT"), (186, 238, 255), "shatter_mult", 0.40, 2),
    PerkSpec("plague_cloud", "PLAGUE SPREAD", "Poison jumps on death", "ELEMENTAL", "EPIC", ("TOXIC",), (128, 255, 84), "plague_spread", 1, 1),
    # UTILITY (6)
    PerkSpec("magnet", "SCAVENGER", "+50% pickup magnet", "UTILITY", "COMMON", ("UTILITY",), (196, 218, 244), "magnet_mult", 0.50, 4),
    PerkSpec("cash_up", "BOUNTY HUNTER", "+35% cash & scrap", "UTILITY", "UNCOMMON", ("UTILITY",), (255, 214, 72), "cash_mult", 0.35, 4),
    PerkSpec("xp_up", "FAST LEARNER", "+30% XP gain", "UTILITY", "COMMON", ("UTILITY",), (132, 236, 178), "xp_mult", 0.30, 4),
    PerkSpec("turret_drop", "AUTO-TURRET", "Deploy sentry gun", "UTILITY", "RARE", ("SHOCK", "UTILITY"), (178, 198, 224), "turret_charge", 1, 4),
    PerkSpec("mine_pack", "MINE BELT", "+3 proximity mines", "UTILITY", "UNCOMMON", ("EXPLOSIVE", "UTILITY"), (238, 146, 56), "mine_charge", 3, 4),
    PerkSpec("lucky_drop", "LUCKY CHARM", "+35% drop chance", "UTILITY", "UNCOMMON", ("UTILITY",), (255, 238, 118), "luck_mult", 0.35, 4),
)

PERK_BY_ID: dict[str, PerkSpec] = {p.id: p for p in PERKS}


# ---------------------------------------------------------------------------
# Playable Survivors, Difficulties, Modifiers & Achievements
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SurvivorSpec:
    id: str
    name: str
    start_weapon: str
    hp_bonus: int
    speed_mult: float
    passive: str
    unlock_cost: int


SURVIVORS: tuple[SurvivorSpec, ...] = (
    SurvivorSpec("survivor", "RANGER", "pistol", 0, 1.00, "Balanced survivor", 0),
    SurvivorSpec("breacher", "BREACHER", "shotgun", 2, 0.94, "+2 HP, heavy knockback", 150),
    SurvivorSpec("scout", "SCOUT", "smg", -1, 1.15, "+15% speed, fast dash", 200),
    SurvivorSpec("pyro", "PYRO", "flamethrower", 1, 1.02, "Starts with incendiary", 320),
)


@dataclass(frozen=True)
class DifficultySpec:
    id: str
    name: str
    hp_mult: float
    speed_mult: float
    count_mult: float
    scrap_mult: float


DIFFICULTIES: tuple[DifficultySpec, ...] = (
    DifficultySpec("easy", "EASY", 0.78, 0.90, 0.85, 0.80),
    DifficultySpec("normal", "NORMAL", 1.00, 1.00, 1.00, 1.00),
    DifficultySpec("hard", "HARD", 1.28, 1.08, 1.18, 1.35),
    DifficultySpec("nightmare", "NIGHTMARE", 1.65, 1.16, 1.35, 1.85),
)


@dataclass(frozen=True)
class AchievementSpec:
    id: str
    title: str
    desc: str
    reward_scrap: int


ACHIEVEMENTS: tuple[AchievementSpec, ...] = (
    AchievementSpec("first_blood", "FIRST BLOOD", "Eliminate your first zombie", 15),
    AchievementSpec("slayer_100", "EXTERMINATOR", "Kill 100 zombies total", 40),
    AchievementSpec("slayer_500", "DEAD ZONE CLEANER", "Kill 500 zombies total", 120),
    AchievementSpec("barrel_50", "PYROMANIAC", "Kill 50 zombies with barrels", 80),
    AchievementSpec("boss_first", "BOSS BREAKER", "Defeat any sector boss", 75),
    AchievementSpec("boss_flawless", "UNTOUCHABLE", "Defeat a boss hitless", 150),
    AchievementSpec("combo_8", "UNSTOPPABLE", "Reach x8 kill combo", 35),
    AchievementSpec("wave_6", "BIO SURVIVOR", "Reach Wave 6", 45),
    AchievementSpec("wave_12", "FORGE TESTED", "Reach Wave 12", 90),
    AchievementSpec("wave_24", "END OF LINE", "Clear Wave 24", 220),
    AchievementSpec("perk_master", "SYNERGIST", "Take 8 perks in one run", 60),
    AchievementSpec("high_roller", "HIGH ROLLER", "Score 100,000 in a run", 100),
)


def daily_seed_info() -> tuple[str, int, str]:
    """Returns deterministic (YYYY-MM-DD, int_seed, daily_modifier_label)."""
    today = datetime.date.today().isoformat()
    h = int(hashlib.sha256(today.encode("utf-8")).hexdigest()[:8], 16)
    mods = ("DOUBLE HORDES", "FAST RUNNERS", "INSTANT RELOAD", "EXPLOSIVE DAY", "CRIT FRENZY")
    return today, h, mods[h % len(mods)]

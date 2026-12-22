"""Upgraded 8-sector arena builders backed by pre-baked high-detail 608x352 artwork.

Artwork lives in `assets/biomes/bg_<biome>.png` (generated offline from biome_generator_source.zip
with all fake mockup entities/bullets/rain stripped so DEAD SECTOR's real live sprites, dynamic
lighting, and animated FX run cleanly on top at locked 60 FPS with zero extra runtime deps).

Every collision rect, hazard zone, water zone, barrel, light, valve, cannon, player spawn, and
enemy spawn uses exact `(SX = 608/960, SY = 352/544)` scaled coordinates matching the artwork 1:1.
"""

from __future__ import annotations

from pathlib import Path
import random

import pygame

from biomes import (
    AlarmCar,
    Arena,
    CircusCannon,
    ExplosiveBarrel,
    HazardZone,
    LightSource,
    SteamValve,
    WaterPuddle,
)
from placement_system import PlacementRecord, build_surface_map
from settings import WORLD_H, WORLD_W

_BIOME_ART_DIR = Path(__file__).resolve().parent / "assets" / "biomes"
_BG_CACHE: dict[str, pygame.Surface] = {}

SX = WORLD_W / 960.0   # 0.633333...
SY = WORLD_H / 544.0   # 0.647059...


def _px(x: float) -> int:
    return int(round(x * SX))


def _py(y: float) -> int:
    return int(round(y * SY))


def _pt(x: float, y: float) -> tuple[float, float]:
    return (round(x * SX, 1), round(y * SY, 1))


def _r(x: float, y: float, w: float, h: float) -> pygame.Rect:
    x0, y0 = _px(x), _py(y)
    return pygame.Rect(x0, y0, max(4, _px(x + w) - x0), max(4, _py(y + h) - y0))


def _load_baked_bg(biome_id: str) -> pygame.Surface | None:
    cached = _BG_CACHE.get(biome_id)
    if cached is not None:
        return cached
    p = _BIOME_ART_DIR / f"bg_{biome_id}.png"
    if not p.exists():
        return None
    surf = pygame.image.load(str(p))
    if surf.get_size() != (WORLD_W, WORLD_H):
        surf = pygame.transform.scale(surf, (WORLD_W, WORLD_H))
    try:
        surf = surf.convert()
    except pygame.error:
        pass
    _BG_CACHE[biome_id] = surf
    return surf


def _finalize_records(arena: Arena, items: list[tuple[str, pygame.Rect]]) -> None:
    sm = build_surface_map(arena.biome.id)
    arena.surface_map = sm
    arena.placement_records = [
        PlacementRecord(name, r.x, r.y, r.w, r.h, sm.sample(r.centerx, r.centery), True, "baked blueprint")
        for name, r in items
    ]


# ---------------------------------------------------------------------------
# 1. CITY STREETS — Storefronts, School Bus, Crosswalks, Parking Lot & Kiosk
# ---------------------------------------------------------------------------

def _bp_city(arena: Arena, assets, rng: random.Random) -> None:
    # Top storefront row (DINER, PAWN, HOTEL, PHARMACY, BAR, MARKET)
    arena.obstacles.append(_r(0, 0, 960, 96))
    # Sidewalk dumpsters (at building seams & far corner, clear of doors) & raised kiosk island
    recs = [
        ("dumpster_1", _r(253, 111, 40, 29)),
        ("dumpster_2", _r(435, 111, 40, 29)),
        ("dumpster_3", _r(913, 111, 40, 29)),
        ("kiosk", _r(803, 455, 126, 70)),
    ]
    # Iconic crashed yellow school bus (central landmark!)
    recs.append(("school_bus", _r(440, 248, 112, 38)))
    # Concrete road barriers & sandbag cover
    recs.extend([
        ("barrier_1", _r(205, 296, 34, 12)),
        ("barrier_2", _r(170, 340, 38, 12)),
        ("barrier_3", _r(378, 172, 38, 12)),
        ("barrier_4", _r(880, 250, 36, 12)),
        ("barrier_5", _r(296, 380, 38, 12)),
        ("sandbags", _r(640, 356, 98, 16)),
    ])
    for _, r in recs:
        arena.obstacles.append(r)

    # Interactive Alarm Cars aligned right over all baked parked cars (3 road + 4 bottom lot stalls)!
    for key, x, y in (
        ("car_tan", 780, 202),
        ("car_rust", 130, 358),
        ("car_grey", 590, 190),
        ("car_grey", 76, 506),
        ("car_tan", 246, 506),
        ("car_rust", 466, 506),
        ("car_tan", 686, 506),
    ):
        cr = _r(x - 24, y - 22, 48, 22)
        arena.alarm_cars.append(AlarmCar(-1, key, float(cr.centerx), float(cr.centery), float(cr.w), float(cr.h)))
        arena.obstacles.append(cr)

    # Subtle glossy street puddles
    for px, py, rx, ry in ((130, 262, 24, 9), (590, 244, 30, 11), (402, 335, 28, 10), (820, 300, 32, 12)):
        arena.water_puddles.append(WaterPuddle(_px(px), _py(py), _px(rx), _py(ry)))

    # Live explosive gas canisters + burning barrel light pools
    for bx, by in ((740, 276), (330, 220), (650, 296), (252, 412), (820, 396)):
        arena.barrels.append(ExplosiveBarrel(*_pt(bx, by)))
    for fx, fy in ((152, 144), (872, 388), (330, 182)):
        arena.fire_points.append(_pt(fx, fy))
    for lx, ly in ((130, 112), (330, 112), (560, 112), (780, 112), (400, 404), (650, 404)):
        arena.lights.append(LightSource(*_pt(lx, ly), "orange_lg", flicker=0.05, phase=rng.uniform(0, 6.2)))

    arena.player_spawn = _pt(240, 306)
    arena.spawn_points = [
        _pt(32, 200), _pt(32, 360), _pt(928, 200), _pt(928, 360),
        _pt(190, 126), _pt(480, 126), _pt(740, 126),
        _pt(200, 470), _pt(540, 470),
    ]
    _finalize_records(arena, recs)


# ---------------------------------------------------------------------------
# 2. BIO-LAB — Containment Chamber, Server Rooms, Partitions & Toxic Pools
# ---------------------------------------------------------------------------

def _bp_biolab(arena: Arena, assets, rng: random.Random) -> None:
    arena.obstacles.append(_r(0, 0, 960, 76))
    arena.obstacles.append(_r(0, 514, 960, 30))
    recs = [
        # Central 4-pod containment tank landmark (dead-center in room x=202..700 & corridor y=236..314)
        ("containment_tank", _r(360, 225, 182, 100)),
        # West server rack banks (aligned 3x2 grid clear of horizontal hazard corridor)
        ("server_bank_top", _r(5, 91, 80, 136)),
        ("server_bank_bot", _r(5, 329, 80, 136)),
        # Interior steel bulkhead partitions with wide center & flank doorways
        ("part_w_top", _r(189, 79, 14, 146)),
        ("part_w_bot", _r(189, 339, 14, 174)),
        ("part_e_top", _r(699, 79, 14, 146)),
        ("part_e_bot", _r(699, 339, 14, 174)),
    ]
    for _, r in recs:
        arena.obstacles.append(r)

    # Shootable pressurized steam valves along doorway partitions
    arena.steam_valves.append(SteamValve(_px(204), _py(218), 1, 0))
    arena.steam_valves.append(SteamValve(_px(700), _py(218), -1, 0))
    arena.steam_valves.append(SteamValve(_px(700), _py(340), -1, 0))

    # Glowing toxic acid pools matching baked green puddles 1:1 (clear of partition & cryo pods!)
    for px, py, rx, ry in (
        (272, 192, 28, 11), (520, 130, 24, 10), (784, 376, 30, 11),
        (140, 430, 24, 10), (878, 178, 20, 8), (430, 470, 22, 8), (640, 360, 18, 7),
    ):
        arena.hazards.append(HazardZone(_r(px - rx, py - ry, rx * 2, ry * 2), "acid", 12.0, 0.85))
        arena.lights.append(LightSource(*_pt(px, py), "acid_sm", flicker=0.08, phase=rng.uniform(0, 6.2)))

    arena.lights.append(LightSource(*_pt(451, 275), "cyan_lg", flicker=0.06, phase=0.0))
    for bx, by in ((310, 270), (630, 270), (520, 420), (820, 260)):
        arena.barrels.append(ExplosiveBarrel(*_pt(bx, by)))

    arena.player_spawn = _pt(310, 270)
    arena.spawn_points = [
        _pt(130, 120), _pt(130, 460), _pt(480, 110), _pt(480, 470),
        _pt(850, 120), _pt(850, 450), _pt(925, 270), _pt(260, 470),
    ]
    _finalize_records(arena, recs)


# ---------------------------------------------------------------------------
# 3. DEAD BAYOU — Cross-Pier Network, Central Stilt Shack & Murky Water
# ---------------------------------------------------------------------------

def _bp_bayou(arena: Arena, assets, rng: random.Random) -> None:
    # Water wading, slowing, splashes & dry boardwalk checks are driven by `water_deck_rects`
    # and `arena.is_in_water()` (never put a full-map "water" HazardZone here).
    decks = [
        _r(0, 236, 960, 72),     # main horizontal bridge
        _r(424, 0, 112, 544),    # main vertical bridge
        _r(150, 90, 660, 40),    # north walkway
        _r(150, 414, 660, 40),   # south walkway
        _r(60, 160, 60, 220),    # west dock connector
        _r(840, 160, 60, 220),   # east dock connector
        _r(380, 190, 200, 164),  # central ring deck
    ]
    arena.water_deck_rects.extend(decks)

    # Central stilt shack landmark (exact match to b_a.py shack(408, 214, 144, 70) + front face 12px)
    recs = [("stilt_shack", _r(407, 213, 146, 84))]
    for _, r in recs:
        arena.obstacles.append(r)

    for bx, by in ((454, 46), (700, 280), (260, 112), (610, 146), (350, 280)):
        arena.barrels.append(ExplosiveBarrel(*_pt(bx, by)))
    for lx, ly in ((416, 286), (544, 286), (444, 112), (516, 434), (160, 114), (790, 114), (160, 434), (800, 434), (90, 272), (870, 272)):
        arena.lights.append(LightSource(*_pt(lx, ly), "amber_md", flicker=0.09, phase=rng.uniform(0, 6.2)))

    arena.player_spawn = _pt(330, 272)
    arena.spawn_points = [
        _pt(40, 272), _pt(920, 272), _pt(480, 32), _pt(480, 512),
        _pt(190, 110), _pt(770, 110), _pt(190, 434), _pt(770, 434),
        _pt(260, 200), _pt(700, 200), _pt(260, 344), _pt(700, 344),
    ]
    _finalize_records(arena, recs)


# ---------------------------------------------------------------------------
# 4. SMELTERY — Crucible Pit, Lava Channels, 3 Iron Bridges & Conveyors
# ---------------------------------------------------------------------------

def _bp_smeltery(arena: Arena, assets, rng: random.Random) -> None:
    arena.obstacles.append(_r(0, 0, 960, 52))
    recs = [
        # Blast furnaces
        ("furnace_nw", _r(90, 170, 44, 42)),
        ("furnace_ne", _r(700, 170, 44, 42)),
        ("furnace_sw", _r(90, 380, 44, 42)),
        ("furnace_se", _r(800, 380, 44, 42)),
        # Central molten crucible pit (solid hazard ring)
        ("crucible", _r(234, 232, 132, 72)),
    ]
    for _, r in recs:
        arena.obstacles.append(r)

    # Molten lava channels with safe walkable gaps over the 3 iron bridges!
    lava_rects = [
        _r(0, 244, 160, 48),     # west lava channel
        _r(430, 244, 90, 48),    # east seg 1 (left of bridge 1)
        _r(554, 244, 146, 48),   # east seg 2 (between bridge 1 & 2)
        _r(734, 244, 126, 48),   # east seg 3 (between bridge 2 & 3)
        _r(894, 244, 66, 48),    # east seg 4 (right of bridge 3)
    ]
    for lr in lava_rects:
        arena.hazards.append(HazardZone(lr, "lava", 18.0, 0.90))
        arena.lights.append(LightSource(lr.centerx, lr.centery, "lava_md", flicker=0.12, phase=rng.uniform(0, 6.2)))
    arena.lights.append(LightSource(*_pt(300, 268), "orange_lg", flicker=0.14, phase=0.5))

    for fx, fy in ((250, 190), (380, 420), (640, 360), (500, 190), (150, 330), (880, 200), (760, 450)):
        arena.fire_points.append(_pt(fx, fy))
    for bx, by in ((220, 460), (580, 120), (860, 340), (410, 150)):
        arena.barrels.append(ExplosiveBarrel(*_pt(bx, by)))

    arena.player_spawn = _pt(250, 400)
    arena.spawn_points = [
        _pt(40, 140), _pt(40, 440), _pt(920, 140), _pt(920, 440),
        _pt(300, 120), _pt(600, 120), _pt(300, 490), _pt(640, 490),
    ]
    _finalize_records(arena, recs)


# ---------------------------------------------------------------------------
# 5. FROST BASE — Frozen Lake, Crashed Heli, Log Lodge & Pines
# ---------------------------------------------------------------------------

def _bp_frost(arena: Arena, assets, rng: random.Random) -> None:
    recs = [
        ("log_lodge", _r(36, 56, 210, 74)),
        ("heli_wreck", _r(410, 226, 98, 44)),
        ("radar_dish", _r(860, 92, 40, 28)),
        ("ice_rock_1", _r(236, 318, 28, 22)),
        ("ice_rock_2", _r(684, 208, 32, 24)),
        ("crates_w", _r(248, 154, 46, 22)),
        ("crates_e", _r(838, 148, 56, 22)),
    ]
    for _, r in recs:
        arena.obstacles.append(r)

    # Slippery frozen lake ice zone matching baked blue lake!
    arena.ice_zones.append(_r(250, 148, 480, 276))

    for fx, fy in ((300, 250), (760, 350), (210, 120)):
        arena.fire_points.append(_pt(fx, fy))
        arena.lights.append(LightSource(*_pt(fx, fy), "orange_md", flicker=0.10, phase=rng.uniform(0, 6.2)))
    arena.lights.append(LightSource(*_pt(270, 115), "amber_md", flicker=0.06, phase=0.2))
    for bx, by in ((340, 380), (660, 170), (720, 390), (190, 280)):
        arena.barrels.append(ExplosiveBarrel(*_pt(bx, by)))

    arena.player_spawn = _pt(250, 380)
    arena.spawn_points = [
        _pt(40, 240), _pt(40, 420), _pt(920, 220), _pt(920, 420),
        _pt(380, 36), _pt(660, 36), _pt(320, 504), _pt(680, 504),
    ]
    _finalize_records(arena, recs)


# ---------------------------------------------------------------------------
# 6. DEAD CARNIVAL — Midway Booths, Central Carousel, Ferris Wheel & Cannons
# ---------------------------------------------------------------------------

def _bp_carnival(arena: Arena, assets, rng: random.Random) -> None:
    recs = [
        ("carousel", _r(418, 228, 124, 96)),
        ("booth_t1", _r(40, 40, 90, 36)),
        ("booth_t2", _r(160, 40, 90, 36)),
        ("booth_t3", _r(280, 40, 90, 36)),
        ("booth_t4", _r(400, 40, 90, 36)),
        ("booth_b1", _r(100, 440, 100, 36)),
        ("booth_b2", _r(250, 440, 100, 36)),
        ("booth_b3", _r(400, 440, 100, 36)),
        ("booth_b4", _r(550, 440, 100, 36)),
        ("booth_b5", _r(700, 440, 100, 36)),
        ("ticket_booth", _r(720, 286, 36, 32)),
        ("hay_1", _r(300, 140, 26, 18)),
        ("hay_2", _r(640, 140, 26, 18)),
    ]
    for _, r in recs:
        arena.obstacles.append(r)

    # Shootable midway circus cannons aligned over baked cannons!
    arena.circus_cannons.append(CircusCannon(_px(140), _py(330), 1, 0))
    arena.circus_cannons.append(CircusCannon(_px(820), _py(400), -1, 0))

    arena.lights.append(LightSource(*_pt(480, 276), "orange_lg", flicker=0.05, phase=0.0))
    arena.lights.append(LightSource(*_pt(850, 130), "amber_md", flicker=0.08, phase=1.4))
    for bx, by in ((260, 410), (680, 410), (60, 250), (880, 280)):
        arena.barrels.append(ExplosiveBarrel(*_pt(bx, by)))

    arena.player_spawn = _pt(250, 330)
    arena.spawn_points = [
        _pt(30, 180), _pt(30, 390), _pt(928, 220), _pt(928, 410),
        _pt(580, 60), _pt(720, 60), _pt(480, 514), _pt(880, 514),
    ]
    _finalize_records(arena, recs)


# ---------------------------------------------------------------------------
# 7. DUST CANYON — Cliffs, Mesa, Saloon, Mine Mouth, Campfire & Train Track
# ---------------------------------------------------------------------------

def _bp_canyon(arena: Arena, assets, rng: random.Random) -> None:
    arena.obstacles.append(_r(0, 0, 960, 78))
    recs = [
        ("mesa_right", _r(740, 78, 220, 150)),
        ("mine_mouth", _r(0, 196, 70, 70)),
        ("saloon", _r(160, 90, 150, 64)),
        ("water_tower", _r(674, 210, 36, 40)),
        ("wagon", _r(540, 380, 62, 34)),
        ("rock_1", _r(130, 340, 40, 20)),
        ("rock_2", _r(230, 300, 30, 16)),
        ("rock_3", _r(330, 410, 44, 22)),
        ("rock_4", _r(600, 380, 36, 18)),
        ("rock_5", _r(690, 420, 50, 22)),
        ("rock_6", _r(860, 330, 34, 16)),
    ]
    for _, r in recs:
        arena.obstacles.append(r)

    arena.fire_points.append(_pt(480, 296))
    arena.lights.append(LightSource(*_pt(480, 290), "orange_lg", flicker=0.14, phase=0.3))
    arena.lights.append(LightSource(*_pt(235, 150), "amber_md", flicker=0.06, phase=1.1))
    for bx, by in ((340, 330), (820, 270), (150, 450), (600, 190)):
        arena.barrels.append(ExplosiveBarrel(*_pt(bx, by)))

    arena.player_spawn = _pt(310, 360)
    arena.spawn_points = [
        _pt(40, 140), _pt(40, 390), _pt(920, 270), _pt(920, 420),
        _pt(430, 110), _pt(620, 110), _pt(260, 510), _pt(740, 510),
    ]
    _finalize_records(arena, recs)


# ---------------------------------------------------------------------------
# 8. SUBWAY — Platform 2, Info Kiosk, Turnstiles, Wet Puddles & Dual Trains
# ---------------------------------------------------------------------------

def _bp_subway(arena: Arena, assets, rng: random.Random) -> None:
    arena.obstacles.append(_r(0, 0, 960, 64))
    recs = [
        ("info_kiosk", _r(429, 79, 112, 44)),
        ("newsstand", _r(835, 64, 110, 54)),
        ("train_top", _r(150, 346, 600, 48)),
        ("train_bot", _r(560, 462, 330, 42)),
        ("vending_row", _r(700, 68, 92, 34)),
        ("bench_1", _r(168, 282, 44, 16)),
        ("bench_2", _r(448, 282, 44, 16)),
        ("bench_3", _r(728, 282, 44, 16)),
        # Mid-platform structural colonnade pillar bases (uniform 140px pitch with bolted plinths!)
        ("pillar_1", _r(110, 192, 20, 16)),
        ("pillar_2", _r(250, 192, 20, 16)),
        ("pillar_3", _r(390, 192, 20, 16)),
        ("pillar_4", _r(530, 192, 20, 16)),
        ("pillar_5", _r(670, 192, 20, 16)),
        ("pillar_6", _r(810, 192, 20, 16)),
    ]
    for _, r in recs:
        arena.obstacles.append(r)

    # Electrified track hazard lanes beside/between the trains
    arena.hazards.append(HazardZone(_r(0, 360, 146, 36), "shock", 18.0, 1.0))
    arena.hazards.append(HazardZone(_r(754, 360, 206, 36), "shock", 18.0, 1.0))
    arena.hazards.append(HazardZone(_r(0, 450, 554, 36), "shock", 18.0, 1.0))

    # Glossy platform puddles (synced strictly to open bays clear of pillars, benches & bins!)
    for px, py, rx, ry in ((176, 166, 22, 8), (328, 256, 24, 8), (480, 152, 20, 7), (614, 262, 24, 8)):
        arena.water_puddles.append(WaterPuddle(_px(px), _py(py), _px(rx), _py(ry)))

    for lx, ly in ((120, 52), (480, 52), (840, 52), (90, 388), (560, 480), (800, 388)):
        arena.lights.append(LightSource(*_pt(lx, ly), "cyan_lg", flicker=0.10, phase=rng.uniform(0, 6.2)))
    for bx, by in ((328, 224), (614, 224), (878, 224), (140, 420)):
        arena.barrels.append(ExplosiveBarrel(*_pt(bx, by)))

    arena.player_spawn = _pt(190, 238)
    arena.spawn_points = [
        _pt(30, 140), _pt(30, 290), _pt(926, 140), _pt(926, 290),
        _pt(240, 100), _pt(660, 100), _pt(60, 420), _pt(480, 420),
    ]
    _finalize_records(arena, recs)


# ---------------------------------------------------------------------------
# Entry point called by biomes.py
# ---------------------------------------------------------------------------

_BUILDERS = {
    "city": _bp_city,
    "biolab": _bp_biolab,
    "bayou": _bp_bayou,
    "smeltery": _bp_smeltery,
    "frost": _bp_frost,
    "carnival": _bp_carnival,
    "canyon": _bp_canyon,
    "subway": _bp_subway,
}


def build_blueprint_arena(biome_id: str, arena: Arena, assets, rng: random.Random) -> bool:
    fn = _BUILDERS.get(biome_id)
    bg = _load_baked_bg(biome_id)
    if fn is None or bg is None:
        return False
    arena.ground.blit(bg, (0, 0))
    fn(arena, assets, rng)
    return True

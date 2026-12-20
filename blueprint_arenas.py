"""Blueprint-accurate 8-sector arena builders with dual loops, landmarks & wide escape routes."""

from __future__ import annotations

import math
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
    _add_prop,
    _cast_shadow_strip,
    _draw_cracks,
    _stamp_sign_text,
)
from palettes import BIOME_PALETTES, cast_shadow_rgb, selective_outline
from placement_system import PlacementRecord, build_surface_map
from settings import OUTLINE, WORLD_H, WORLD_W


def _grain(g: pygame.Surface, base: tuple[int, int, int], dark: tuple[int, int, int], light: tuple[int, int, int], rng: random.Random, n: int = 1600) -> None:
    g.fill(base)
    for _ in range(n):
        px, py = rng.randint(0, WORLD_W - 1), rng.randint(0, WORLD_H - 1)
        g.set_at((px, py), dark if rng.random() < 0.55 else light)


def _shadow(g: pygame.Surface, x: int, y: int, w: int, h: int, floor_rgb: tuple[int, int, int]) -> None:
    pygame.draw.rect(g, cast_shadow_rgb(floor_rgb), (x + 3, y + h - 2, w, 6))


def _solid_box(
    arena: Arena,
    x: int,
    y: int,
    w: int,
    h: int,
    top_c: tuple[int, int, int],
    face_c: tuple[int, int, int],
    hi_c: tuple[int, int, int],
    floor_rgb: tuple[int, int, int],
    *,
    collide: bool = True,
) -> pygame.Rect:
    g = arena.ground
    _shadow(g, x, y, w, h, floor_rgb)
    pygame.draw.rect(g, face_c, (x, y, w, h))
    pygame.draw.rect(g, top_c, (x, y, w, max(4, h - 6)))
    pygame.draw.line(g, hi_c, (x + 1, y + 1), (x + w - 2, y + 1), 1)
    pygame.draw.rect(g, selective_outline(face_c), (x, y, w, h), 1)
    r = pygame.Rect(x, y, w, h)
    if collide:
        arena.obstacles.append(r)
    return r


def _organic_pool(
    g: pygame.Surface,
    cx: int,
    cy: int,
    rx: int,
    ry: int,
    rim_c: tuple[int, int, int],
    fill_c: tuple[int, int, int],
    hi_c: tuple[int, int, int],
    rng: random.Random,
    lobes: int = 5,
) -> None:
    """Draws an irregular multi-lobe organic puddle/sheet with crisp pixel rim and bubbles/shine."""
    pts: list[tuple[int, int, int, int]] = [(cx, cy, rx, ry)]
    for i in range(lobes):
        a = i * math.tau / lobes + rng.uniform(-0.35, 0.35)
        ox = int(math.cos(a) * rx * rng.uniform(0.32, 0.52))
        oy = int(math.sin(a) * ry * rng.uniform(0.30, 0.50))
        lrx = max(5, int(rx * rng.uniform(0.42, 0.62)))
        lry = max(4, int(ry * rng.uniform(0.40, 0.60)))
        pts.append((cx + ox, cy + oy, lrx, lry))
    for px, py, prx, pry in pts:
        pygame.draw.ellipse(g, rim_c, (px - prx - 2, py - pry - 1, (prx + 2) * 2, (pry + 1) * 2))
    for px, py, prx, pry in pts:
        pygame.draw.ellipse(g, fill_c, (px - prx, py - pry, prx * 2, pry * 2))
    for px, py, prx, pry in pts[:3]:
        pygame.draw.ellipse(g, hi_c, (px - prx // 2, py - pry // 2, max(4, prx), max(3, pry // 2)))


def _add_records_ok(arena: Arena, sm, names_rects: list[tuple[str, pygame.Rect]]) -> None:
    recs: list[PlacementRecord] = []
    for name, r in names_rects:
        surf = sm.sample(r.centerx, r.centery)
        recs.append(PlacementRecord(name, r.x, r.y, r.w, r.h, surf, True, "blueprint layout"))
    arena.placement_records = recs
    arena.surface_map = sm


# ---------------------------------------------------------------------------
# 1. CITY STREETS — Crashed Bus Plaza + Inner/Outer Loops + Gas Station Row
# ---------------------------------------------------------------------------

def _bp_city(arena: Arena, assets, rng: random.Random) -> None:
    g = arena.ground
    pal = BIOME_PALETTES["city"]
    road = pal.ground_main.base
    sw = pal.ground_alt.base
    _grain(g, road, pal.ground_main.shadow, pal.ground_main.light, rng, 1800)

    # Top & bottom wide sidewalks framing the horizontal avenue
    for sr in (pygame.Rect(0, 0, WORLD_W, 88), pygame.Rect(0, 264, WORLD_W, WORLD_H - 264)):
        pygame.draw.rect(g, sw, sr)
        for sx in range(sr.x, sr.right, 20):
            pygame.draw.line(g, pal.ground_alt.shadow, (sx, sr.y), (sx, sr.bottom), 1)
        for sy in range(sr.y, sr.bottom, 20):
            pygame.draw.line(g, pal.ground_alt.shadow, (sr.x, sy), (sr.right, sy), 1)
        pygame.draw.rect(g, OUTLINE, sr, 1)
    _cast_shadow_strip(g, 0, 88, WORLD_W, 5, 95)

    # Dashed yellow lane divider along horizontal avenue (clear of central bus)
    for x in range(12, WORLD_W - 12, 26):
        pygame.draw.rect(g, (196, 162, 62), (x, 172, 14, 2))
        pygame.draw.rect(g, (196, 162, 62), (x, 178, 14, 2))

    # Crosswalk zebra stripes framing the intersection
    for cy_z in range(96, 256, 16):
        pygame.draw.rect(g, (176, 174, 162), (186, cy_z, 18, 9))
        pygame.draw.rect(g, (176, 174, 162), (344, cy_z, 18, 9))

    # Top storefronts (DINER, PHARMACY) + bottom edge buildings (PARKING, KIOSK)
    recs: list[tuple[str, pygame.Rect]] = []
    for bx, bw, title, tint, aw_c in (
        (0, 164, "DINER", (255, 196, 92), (174, 58, 48)),
        (332, 212, "PHARMACY", (148, 244, 216), (48, 128, 118)),
    ):
        r = _solid_box(arena, bx, 0, bw, 46, (94, 68, 56), (68, 48, 42), (142, 106, 86), sw)
        pygame.draw.rect(g, (28, 32, 42), (bx + 12, 6, 84, 13))
        _stamp_sign_text(g, title, bx + 20, 8, tint)
        # Glowing display windows & striped awning overhang
        for wx in range(bx + 14, bx + bw - 34, 40):
            pygame.draw.rect(g, (34, 48, 62), (wx, 24, 28, 14))
            pygame.draw.line(g, (124, 172, 196), (wx + 2, 26), (wx + 12, 36), 2)
        for ax in range(bx + 2, bx + bw - 2, 10):
            pygame.draw.rect(g, aw_c if ((ax - bx) // 10) % 2 == 0 else (228, 222, 204), (ax, 38, 10, 6))
        _cast_shadow_strip(g, bx, 46, bw, 6, 120)
        recs.append(("city_storefront", r))
    for bx, bw, title in ((0, 128, "PARKING"), (504, 104, "KIOSK")):
        r = _solid_box(arena, bx, WORLD_H - 36, bw, 36, (88, 92, 100), (58, 62, 70), (148, 152, 162), sw)
        _stamp_sign_text(g, title, bx + 14, WORLD_H - 22, (226, 224, 206))
        recs.append(("city_building", r))

    # Central Landmark: CRASHED YELLOW BUS (angled-feel wreck at plaza heart + skid trail!)
    lx, ly, lw, lh = 228, 150, 74, 38
    for off in (-5, 7):
        pygame.draw.line(g, (34, 36, 42), (lx - 48, ly + 22 + off), (lx + 10, ly + 18 + off), 3)
    pygame.draw.ellipse(g, (28, 30, 38), (lx + 10, ly + lh - 4, 42, 12))
    # Peeking rubber tires & bumper
    for wx in (lx + 10, lx + lw - 22):
        pygame.draw.rect(g, (22, 22, 26), (wx, ly - 3, 12, 5))
        pygame.draw.rect(g, (22, 22, 26), (wx, ly + lh - 2, 12, 5))
    r_bus = _solid_box(arena, lx, ly, lw, lh, (218, 182, 72), (156, 124, 42), (248, 228, 128), road)
    pygame.draw.rect(g, (226, 224, 214), (lx + 2, ly + 22, lw - 4, 4))
    for wx in range(lx + 6, lx + lw - 12, 12):
        pygame.draw.rect(g, (28, 34, 44), (wx, ly + 6, 9, 12))
        pygame.draw.line(g, (148, 184, 206), (wx + 1, ly + 7), (wx + 5, ly + 15), 1)
    # Roof escape hatches + headlights + taillights
    for hx in (lx + 16, lx + 46):
        pygame.draw.rect(g, (176, 146, 52), (hx, ly + 2, 10, 3))
    pygame.draw.rect(g, (255, 240, 162), (lx + lw - 3, ly + 6, 3, 5))
    pygame.draw.rect(g, (255, 240, 162), (lx + lw - 3, ly + lh - 12, 3, 5))
    pygame.draw.rect(g, (224, 54, 48), (lx, ly + 6, 3, 6))
    pygame.draw.rect(g, (224, 54, 48), (lx, ly + lh - 12, 3, 6))
    recs.append(("city_bus_wreck", r_bus))

    # Sidewalk dumpsters FLUSH against storefront walls (eliminates narrow 10px slivers!)
    for dx, dy in ((42, 46), (402, 46), (518, 46), (42, 276)):
        r = _solid_box(arena, dx, dy, 26, 16, (62, 118, 78), (42, 84, 54), (104, 162, 114), sw)
        pygame.draw.line(g, (28, 46, 34), (dx + 2, dy + 5), (dx + 24, dy + 5), 1)
        pygame.draw.line(g, (28, 46, 34), (dx + 13, dy + 2), (dx + 13, dy + 10), 1)
        recs.append(("city_dumpster", r))
    # Outer loop jersey barriers framing the bus with amber/black hazard stripes
    for jx, jy, jw, jh in ((232, 102, 32, 12), (280, 226, 32, 12), (170, 152, 14, 30)):
        r = _solid_box(arena, jx, jy, jw, jh, (152, 156, 164), (104, 108, 116), (226, 178, 54), road)
        if jw > jh:
            for hx in range(jx + 4, jx + jw - 4, 8):
                pygame.draw.line(g, (232, 182, 48), (hx, jy + 3), (hx + 3, jy + 7), 2)
        else:
            for hy in range(jy + 4, jy + jh - 4, 8):
                pygame.draw.line(g, (232, 182, 48), (jx + 3, hy), (jx + 9, hy + 3), 2)
        recs.append(("city_jersey", r))

    # Alarm Car on east lane + parked cars spaced generously
    for ck, cx, cy in (("car_tan", 392, 154), ("car_rust", 64, 198), ("car_grey", 494, 192)):
        pidx = len(arena.props)
        _add_prop(arena, assets, ck, cx, cy, collide=True, pad_top=5)
        spr = assets.props.get(ck)
        if spr is not None:
            arena.alarm_cars.append(AlarmCar(pidx, ck, cx + spr.get_width() * 0.5, cy + spr.get_height() * 0.5, spr.get_width(), spr.get_height()))

    # Streetlamps & GAS STATION 3-barrel chain-explosion bait row at bottom-right!
    _add_prop(arena, assets, "streetlamp", 174, 48, collide=True, pad_x=5, pad_top=30, pad_bot=2)
    _add_prop(arena, assets, "streetlamp", 322, 48, collide=True, pad_x=5, pad_top=30, pad_bot=2)
    arena.lights.extend([
        LightSource(180, 62, "orange_lg", 0.05, 0.0),
        LightSource(328, 62, "orange_lg", 0.04, 1.7),
        LightSource(265, 169, "amber_md", 0.0, 0.0),
    ])
    for bx in (362, 392, 422):
        arena.barrels.append(ExplosiveBarrel(bx, 294))
    arena.barrels.extend([ExplosiveBarrel(146, 286), ExplosiveBarrel(348, 174)])
    _draw_cracks(g, rng, 22, (34, 36, 42), (96, 98, 106))

    arena.player_spawn = (138, 168)
    arena.spawn_points = [
        (24, 142), (24, 212), (246, 62), (304, 62), (578, 134), (578, 224),
        (206, WORLD_H - 22), (302, WORLD_H - 22), (566, 72),
    ]
    _add_records_ok(arena, build_surface_map("city"), recs)


# ---------------------------------------------------------------------------
# 2. BIO-LAB — Symmetric 3-Room Containment Breach + Dual Doorway Loops
# ---------------------------------------------------------------------------

def _bp_biolab(arena: Arena, assets, rng: random.Random) -> None:
    g = arena.ground
    pal = BIOME_PALETTES["biolab"]
    ts = 16
    for ty in range(0, WORLD_H, ts):
        for tx in range(0, WORLD_W, ts):
            base = pal.ground_main.light if ((tx // ts) + (ty // ts)) % 2 == 0 else pal.ground_main.base
            pygame.draw.rect(g, base, (tx, ty, ts, ts))
            pygame.draw.rect(g, pal.ground_main.shadow, (tx, ty, ts, ts), 1)
    floor = pal.ground_main.base
    recs: list[tuple[str, pygame.Rect]] = []

    # Outer bulkhead frame
    recs.append(("wall", _solid_box(arena, 0, 0, WORLD_W, 38, (78, 96, 106), (48, 62, 70), (148, 242, 232), floor)))
    recs.append(("wall", _solid_box(arena, 0, WORLD_H - 18, WORLD_W, 18, (78, 96, 106), (48, 62, 70), (148, 242, 232), floor)))

    # Blueprint 3-Room vertical partition walls WITH BOTH TOP & BOTTOM DOORS (zero 1-way traps!)
    for wx in (164, 430):
        recs.append(("wall", _solid_box(arena, wx, 104, 14, 144, (86, 108, 116), (48, 62, 70), (156, 232, 224), floor)))
        # Yellow/black door threshold strips above & below
        for dy in (48, 258):
            pygame.draw.rect(g, (218, 178, 48), (wx, dy, 14, 46), 1)

    # Shootable pressurized Steam Valves guarding both doorways
    arena.steam_valves.extend([
        SteamValve(171, 100, 1.0, 0.0),
        SteamValve(171, 252, 1.0, 0.0),
        SteamValve(437, 100, -1.0, 0.0),
    ])

    # Central Landmark: Glowing Green CONTAINMENT TANK with 28px+ TANK LOOP around all 4 sides!
    tx, ty, tw, th = 266, 146, 76, 56
    _organic_pool(g, tx + 6, ty + th - 4, 22, 12, (36, 92, 24), (82, 186, 44), (156, 255, 118), rng, 4)
    recs.append(("biolab_chamber", _solid_box(arena, tx, ty, tw, th, (78, 102, 110), (48, 62, 70), (148, 248, 212), floor)))
    for bx_r, by_r in ((tx + 3, ty + 3), (tx + tw - 5, ty + 3), (tx + 3, ty + th - 5), (tx + tw - 5, ty + th - 5)):
        pygame.draw.rect(g, (162, 186, 194), (bx_r, by_r, 3, 3))
    for cx_t in (tx + 16, tx + 38, tx + 60):
        pygame.draw.rect(g, (44, 164, 78), (cx_t - 8, ty + 10, 16, 28))
        pygame.draw.rect(g, (148, 255, 118), (cx_t - 5, ty + 12, 10, 22))
        pygame.draw.line(g, (226, 255, 214), (cx_t - 6, ty + 12), (cx_t - 6, ty + 32), 2)

    # West Room: Server racks with LED rows against left wall + 2 lab benches with vials
    for sy in (78, 216):
        recs.append(("biolab_server", _solid_box(arena, 8, sy, 22, 48, (54, 70, 78), (36, 46, 54), (112, 246, 98), floor)))
        for ly_led in range(sy + 6, sy + 40, 6):
            led_c = (112, 246, 98) if (ly_led // 6) % 2 == 0 else (98, 228, 255)
            pygame.draw.rect(g, led_c, (12, ly_led, 3, 2))
            pygame.draw.rect(g, (242, 192, 68), (18, ly_led, 2, 2))
    for by in (122, 186):
        recs.append(("biolab_bench", _solid_box(arena, 62, by, 44, 18, (118, 142, 148), (74, 92, 98), (186, 218, 218), floor)))
        pygame.draw.rect(g, (128, 246, 138), (68, by + 4, 4, 5))
        pygame.draw.rect(g, (98, 228, 255), (75, by + 4, 4, 5))
        pygame.draw.rect(g, (44, 56, 66), (86, by + 3, 12, 7))

    # East Room: Op Table + Specimen Pods along right wall + Decon box
    recs.append(("biolab_bench", _solid_box(arena, 494, 148, 46, 26, (118, 142, 148), (74, 92, 98), (218, 232, 232), floor)))
    pygame.draw.rect(g, (196, 56, 52), (513, 152, 8, 2))
    pygame.draw.rect(g, (196, 56, 52), (516, 149, 2, 8))
    for py in (78, 198):
        recs.append(("biolab_tank", _solid_box(arena, 578, py, 22, 36, (48, 168, 82), (42, 62, 66), (148, 255, 118), floor)))
        pygame.draw.line(g, (226, 255, 214), (582, py + 6), (582, py + 24), 2)
    recs.append(("biolab_server", _solid_box(arena, 526, 272, 44, 34, (72, 88, 96), (44, 54, 62), (242, 192, 68), floor)))
    for hx_d in range(530, 566, 8):
        pygame.draw.line(g, (242, 192, 68), (hx_d, 298), (hx_d + 4, 303), 2)

    # Organic multi-lobe acid hazard pools in wide corners (safe clear lanes around every door)
    for ax, ay, aw, ah in ((46, 272, 52, 28), (218, 278, 52, 28), (338, 62, 52, 26)):
        _organic_pool(g, ax + aw // 2, ay + ah // 2, aw // 2, ah // 2, (42, 108, 28), (114, 228, 52), (192, 255, 128), rng, 5)
        arena.hazards.append(HazardZone(pygame.Rect(ax, ay, aw, ah), "acid", dps=8.0, slow=0.64))
        arena.lights.append(LightSource(ax + aw // 2, ay + ah // 2, "acid_sm", 0.08, rng.uniform(0, 6)))

    for lx, ly in ((100, 120), (304, 174), (510, 120), (304, 270)):
        arena.lights.append(LightSource(lx, ly, "cyan_lg", 0.12, rng.uniform(0, 6)))
    arena.barrels.extend([ExplosiveBarrel(472, 108), ExplosiveBarrel(492, 116), ExplosiveBarrel(218, 176)])
    _draw_cracks(g, rng, 18, (58, 70, 76), (168, 186, 188))

    arena.player_spawn = (132, 174)
    arena.spawn_points = [
        (36, 62), (304, 56), (566, 56), (36, 304), (304, 304), (566, 304),
        (214, 56), (396, 56), (484, 56),
    ]
    _add_records_ok(arena, build_surface_map("biolab"), recs)


# ---------------------------------------------------------------------------
# 3. DEAD BAYOU — Stilt Shack Ring Island + Outer Bridge Loop Over Swamp Water
# ---------------------------------------------------------------------------

def _bp_bayou(arena: Arena, assets, rng: random.Random) -> None:
    g = arena.ground
    pal = BIOME_PALETTES["bayou"]
    water = pal.ground_main.base
    pier = pal.ground_alt.base
    _grain(g, water, pal.ground_main.shadow, pal.ground_main.light, rng, 1600)

    # Blueprint Pier Network: Central Ring Island + 4 Cardinal Bridges + Outer Bridge Loop!
    decks = [
        pygame.Rect(212, 108, 184, 134),   # Central ring deck around Stilt Shack
        pygame.Rect(0, 152, WORLD_W, 44),  # Wide East-West bridge spanning whole swamp
        pygame.Rect(280, 0, 48, WORLD_H),  # Wide North-South bridge spanning whole swamp
        pygame.Rect(68, 44, 472, 26),      # North outer boardwalk
        pygame.Rect(68, 282, 472, 26),     # South outer boardwalk
        pygame.Rect(68, 44, 28, 264),      # West outer boardwalk
        pygame.Rect(512, 44, 28, 264),     # East outer boardwalk
        pygame.Rect(38, 138, 64, 72),      # West landing dock
        pygame.Rect(506, 138, 64, 72),     # East landing dock
    ]
    for dr in decks:
        pygame.draw.rect(g, (72, 50, 32), dr.inflate(2, 4))
        pygame.draw.rect(g, pier, dr)
        if dr.w >= dr.h:
            for px in range(dr.x + 8, dr.right, 10):
                pygame.draw.line(g, (68, 48, 28), (px, dr.y), (px, dr.bottom), 1)
        else:
            for py in range(dr.y + 8, dr.bottom, 10):
                pygame.draw.line(g, (68, 48, 28), (dr.x, py), (dr.right, py), 1)
        pygame.draw.rect(g, selective_outline(pier), dr, 1)
        arena.water_deck_rects.append(dr)

    # Organic lily pads with tiny pink blooms STRICTLY IN MURKY WATER (never on planks!)
    for sx, sy in ((154, 110), (446, 110), (154, 240), (446, 240), (126, 86), (474, 262)):
        _organic_pool(g, sx, sy, 10, 8, (46, 78, 42), (76, 118, 66), (118, 168, 92), rng, 3)
        if rng.random() < 0.65:
            pygame.draw.circle(g, (238, 168, 192), (sx + 2, sy - 2), 2)
    for lx, ly in ((28, 52), (568, 52), (28, 304), (568, 304)):
        _add_prop(arena, assets, "cypress_tree", lx, ly, collide=False)

    recs: list[tuple[str, pygame.Rect]] = []
    # Central Landmark: STILT SHACK with shingled gabled roof, porch rails & warm doorway!
    r_shack = _solid_box(arena, 266, 148, 76, 52, (128, 94, 62), (78, 56, 38), (186, 138, 86), pier)
    for rx in range(270, 340, 6):
        c_sh = (108, 78, 50) if (rx // 6) % 2 == 0 else (92, 66, 42)
        pygame.draw.rect(g, c_sh, (rx, 152, 5, 40))
    pygame.draw.line(g, (196, 152, 102), (268, 172), (340, 172), 2)
    pygame.draw.rect(g, (62, 46, 38), (322, 154, 10, 10))
    pygame.draw.rect(g, (255, 196, 92), (294, 190, 18, 10))
    pygame.draw.rect(g, (152, 82, 48), (274, 156, 26, 12))
    recs.append(("bayou_shack", r_shack))

    # 4 corner crate-post cover stacks on central ring deck (matching blueprint yellow boxes, >= 30px clearance!)
    for cx_b, cy_b in ((224, 118), (366, 118), (224, 218), (366, 218)):
        r_cr = _solid_box(arena, cx_b, cy_b, 16, 14, (152, 112, 68), (98, 70, 42), (206, 158, 96), pier)
        pygame.draw.line(g, (72, 48, 28), (cx_b + 2, cy_b + 2), (cx_b + 14, cy_b + 10), 1)
        recs.append(("bayou_crate", r_cr))

    # Lanterns marking every key bridge intersection + moored rowboats
    for lx, ly in ((220, 116), (386, 116), (220, 232), (386, 232), (82, 174), (526, 174)):
        arena.lights.append(LightSource(lx, ly, "amber_md", 0.09, rng.uniform(0, 6)))
        pygame.draw.circle(g, (255, 214, 96), (lx, ly), 3)
    _add_prop(arena, assets, "rowboat", 242, 42, collide=False)
    _add_prop(arena, assets, "rowboat", 334, 294, collide=False)

    # Fuel drum pair on east landing dock
    arena.barrels.extend([ExplosiveBarrel(538, 156), ExplosiveBarrel(538, 188), ExplosiveBarrel(242, 174)])

    arena.player_spawn = (164, 174)
    arena.spawn_points = [
        (82, 56), (304, 24), (526, 56), (28, 174), (578, 174),
        (82, 296), (304, 326), (526, 296),
        (154, 110), (446, 110), (154, 240), (446, 240),
    ]
    _add_records_ok(arena, build_surface_map("bayou"), recs)


# ---------------------------------------------------------------------------
# 4. SMELTERY — Central Furnace Loop + Dual Conveyor Lanes + Lava Bridges
# ---------------------------------------------------------------------------

def _bp_smeltery(arena: Arena, assets, rng: random.Random) -> None:
    g = arena.ground
    pal = BIOME_PALETTES["smeltery"]
    floor = pal.ground_main.base
    _grain(g, floor, pal.ground_main.shadow, pal.ground_main.light, rng, 1500)
    recs: list[tuple[str, pygame.Rect]] = []

    # Riveted steel floor plate grid + glowing orange furnace grate strips
    for ty in range(44, WORLD_H - 12, 28):
        pygame.draw.line(g, (52, 46, 48), (0, ty), (WORLD_W, ty), 1)
    for tx in range(0, WORLD_W, 38):
        pygame.draw.line(g, (52, 46, 48), (tx, 44), (tx, WORLD_H - 12), 1)
    for gx, gy in ((220, 158), (220, 184), (350, 132), (350, 206)):
        pygame.draw.rect(g, (34, 30, 32), (gx, gy, 24, 12))
        for sl in range(gx + 3, gx + 22, 5):
            pygame.draw.rect(g, (186, 76, 24), (sl, gy + 2, 2, 8))

    recs.append(("wall", _solid_box(arena, 0, 0, WORLD_W, 38, (74, 66, 68), (44, 40, 44), (255, 168, 54), floor)))
    # Top & bottom horizontal grated conveyor belt lanes with directional chevrons!
    for cy_c, dir_r in ((98, True), (232, False)):
        pygame.draw.rect(g, (38, 36, 40), (96, cy_c, 416, 22))
        for cx_t in range(104, 508, 16):
            pygame.draw.line(g, (98, 94, 102), (cx_t, cy_c + 2), (cx_t, cy_c + 20), 2)
        for ax_c in range(120, 496, 48):
            tip = ax_c + (8 if dir_r else -8)
            pygame.draw.line(g, (232, 176, 48), (ax_c, cy_c + 6), (tip, cy_c + 11), 2)
            pygame.draw.line(g, (232, 176, 48), (ax_c, cy_c + 16), (tip, cy_c + 11), 2)
        pygame.draw.rect(g, (232, 176, 48), (96, cy_c, 416, 22), 1)

    # Central Molten FURNACE landmark with arched firebox & buttresses
    r_fur = _solid_box(arena, 264, 146, 76, 56, (78, 72, 74), (48, 44, 46), (255, 168, 58), floor)
    for bx_f in (266, 330):
        pygame.draw.rect(g, (108, 102, 110), (bx_f, 148, 8, 52))
    pygame.draw.ellipse(g, (214, 68, 18), (274, 154, 56, 34))
    pygame.draw.ellipse(g, (255, 178, 44), (282, 160, 40, 22))
    pygame.draw.ellipse(g, (255, 240, 134), (290, 166, 24, 10))
    recs.append(("smeltery_crucible", r_fur))

    # East Molten SLAG RUNNER lava channel divided cleanly by 2 safe STEEL BRIDGES
    for lr in (pygame.Rect(340, 162, 58, 24), pygame.Rect(426, 162, 82, 24), pygame.Rect(536, 162, 60, 24)):
        pygame.draw.rect(g, (214, 72, 18), lr)
        pygame.draw.rect(g, (255, 174, 44), lr.inflate(-6, -8))
        for sx_l in range(lr.x + 8, lr.right - 8, 18):
            pygame.draw.line(g, (255, 240, 134), (sx_l, lr.centery), (sx_l + 8, lr.centery), 2)
        pygame.draw.rect(g, OUTLINE, lr, 1)
        arena.hazards.append(HazardZone(lr, "lava", dps=14.0, slow=0.80))
    for bx in (398, 508):
        pygame.draw.rect(g, (98, 96, 106), (bx, 156, 28, 36))
        for gr_y in range(160, 188, 6):
            pygame.draw.line(g, (54, 52, 58), (bx + 3, gr_y), (bx + 25, gr_y), 1)
        pygame.draw.rect(g, (232, 178, 48), (bx, 156, 28, 36), 1)

    # 4 corner Ore Carts with heaped dark ore/coal lumps
    for ox, oy in ((136, 138), (136, 198), (446, 138), (446, 198)):
        recs.append(("smeltery_ibeam", _solid_box(arena, ox, oy, 32, 16, (118, 114, 122), (72, 68, 76), (186, 182, 192), floor)))
        pygame.draw.ellipse(g, (44, 38, 42), (ox + 5, oy + 2, 22, 8))
        pygame.draw.rect(g, (255, 132, 34), (ox + 12, oy + 4, 4, 3))
    arena.barrels.extend([ExplosiveBarrel(112, 74), ExplosiveBarrel(132, 74), ExplosiveBarrel(498, 274), ExplosiveBarrel(518, 274)])
    arena.lights.extend([
        LightSource(302, 174, "lava_md", 0.14, 0.3),
        LightSource(466, 174, "orange_lg", 0.12, 1.2),
        LightSource(118, 66, "orange_lg", 0.10, 2.0),
    ])

    arena.player_spawn = (196, 174)
    arena.spawn_points = [
        (32, 174), (304, 58), (576, 84), (576, 266), (304, 318), (112, 318), (496, 318),
    ]
    _add_records_ok(arena, build_surface_map("smeltery"), recs)


# ---------------------------------------------------------------------------
# 5. FROST BASE — Frozen Lake + Crashed Heli + Lodge Safe Pocket
# ---------------------------------------------------------------------------

def _bp_frost(arena: Arena, assets, rng: random.Random) -> None:
    g = arena.ground
    pal = BIOME_PALETTES["frost"]
    snow = pal.ground_main.base
    _grain(g, snow, pal.ground_main.shadow, pal.ground_main.light, rng, 1700)
    recs: list[tuple[str, pygame.Rect]] = []

    # Giant Central FROZEN LAKE (organic multi-lobe fractured ice sheet + cracks!)
    cx, cy = 304, 178
    _organic_pool(g, cx, cy, 146, 84, pal.ground_alt.shadow, pal.ground_alt.base, pal.ground_alt.highlight, rng, 6)
    for x1, y1, x2, y2 in (
        (cx - 88, cy - 30, cx - 22, cy - 6),
        (cx + 34, cy - 42, cx + 82, cy - 8),
        (cx - 64, cy + 36, cx + 18, cy + 16),
        (cx + 42, cy + 28, cx + 96, cy + 46),
    ):
        pygame.draw.line(g, (218, 244, 255), (x1, y1), (x2, y2), 1)
    arena.ice_zones.append(pygame.Rect(cx - 140, cy - 78, 280, 156))

    # Top-left LODGE safe pocket with 1 wide doorway (26px+) & burning barrel warm landmark!
    for wr in (pygame.Rect(24, 24, 128, 12), pygame.Rect(24, 24, 12, 92), pygame.Rect(140, 24, 12, 92), pygame.Rect(24, 104, 52, 12), pygame.Rect(112, 104, 40, 12)):
        recs.append(("wall", _solid_box(arena, wr.x, wr.y, wr.w, wr.h, (132, 98, 72), (82, 58, 42), (232, 244, 255), snow)))
        # Crisp snow cap lip along top wall edge
        pygame.draw.rect(g, (226, 240, 252), (wr.x + 1, wr.y + 1, wr.w - 2, 3))
    pygame.draw.rect(g, (76, 62, 52), (36, 36, 104, 68))
    for py_p in range(44, 104, 10):
        pygame.draw.line(g, (58, 46, 38), (36, py_p), (140, py_p), 1)
    _add_prop(arena, assets, "burning_barrel", 92, 128, collide=True, pad_x=2, pad_top=10)
    arena.lights.append(LightSource(98, 134, "orange_lg", 0.14, 0.2))

    # Subtle broken impact-skid debris trail (no harsh dark diagonal stripe!)
    for step in range(10):
        t_s = step / 9.0
        tx = int(208 + (cx - 28 - 208) * t_s)
        ty = int(112 + (cy - 10 - 112) * t_s)
        if step % 2 == 0:
            pygame.draw.ellipse(g, (132, 168, 198), (tx - 7, ty - 3, 14, 6))
        if step >= 4:
            pygame.draw.rect(g, (62, 68, 78), (tx + rng.randint(-5, 5), ty + rng.randint(-4, 4), rng.choice((2, 3)), 2))
            if rng.random() < 0.55:
                pygame.draw.rect(g, (186, 86, 44), (tx + rng.randint(-4, 4), ty + rng.randint(-3, 3), 2, 1))
    # Landing skids & tail boom protruding cleanly from fuselage
    pygame.draw.line(g, (42, 48, 56), (cx - 28, cy + 20), (cx + 22, cy + 20), 3)
    pygame.draw.rect(g, (162, 62, 28), (cx + 28, cy - 6, 28, 10))
    pygame.draw.rect(g, (226, 232, 240), (cx + 52, cy - 12, 6, 20))
    r_heli = _solid_box(arena, cx - 34, cy - 18, 64, 34, (218, 92, 42), (162, 62, 28), (244, 158, 96), pal.ground_alt.base)
    # Cockpit glass & rescue stripe
    pygame.draw.rect(g, (62, 118, 148), (cx - 32, cy - 12, 18, 18))
    pygame.draw.line(g, (186, 232, 248), (cx - 30, cy - 10), (cx - 20, cy + 2), 2)
    pygame.draw.rect(g, (242, 238, 224), (cx - 10, cy + 2, 34, 5))
    # Bent 4-blade rotor cross
    pygame.draw.line(g, (34, 38, 46), (cx - 46, cy - 28), (cx + 42, cy + 26), 4)
    pygame.draw.line(g, (34, 38, 46), (cx - 30, cy + 26), (cx + 26, cy - 30), 3)
    pygame.draw.circle(g, (132, 140, 152), (cx - 2, cy - 2), 5)
    recs.append(("frost_heli", r_heli))

    # Top-right Supply Sledge cluster (widened to 26px gap!) + Bottom SNOWBANK WALLs
    for sx, sy in ((478, 56), (538, 56), (498, 96)):
        recs.append(("frost_sledge", _solid_box(arena, sx, sy, 34, 16, (196, 78, 56), (138, 52, 38), (238, 138, 108), snow)))
        pygame.draw.rect(g, (238, 246, 255), (sx + 2, sy + 1, 30, 3))
    for bx in (78, 408):
        recs.append(("frost_drift", _solid_box(arena, bx, 286, 114, 16, (220, 236, 250), (156, 178, 206), (248, 252, 255), snow)))

    arena.barrels.extend([ExplosiveBarrel(544, 258), ExplosiveBarrel(562, 270), ExplosiveBarrel(218, 166)])
    arena.lights.append(LightSource(cx, cy, "cyan_lg", 0.06, 0.8))

    arena.player_spawn = (210, 212)
    arena.spawn_points = [
        (304, 34), (446, 34), (24, 204), (580, 174), (304, 326), (186, 326), (424, 326),
    ]
    _add_records_ok(arena, build_surface_map("frost"), recs)


# ---------------------------------------------------------------------------
# 6. DEAD CARNIVAL — Midway Stall Ring + Central Carousel + Dual Cannons
# ---------------------------------------------------------------------------

def _bp_carnival(arena: Arena, assets, rng: random.Random) -> None:
    g = arena.ground
    pal = BIOME_PALETTES["carnival"]
    sw = 24
    for sx in range(0, WORLD_W, sw):
        c = pal.ground_main.base if (sx // sw) % 2 == 0 else pal.ground_alt.base
        pygame.draw.rect(g, c, (sx, 0, sw, WORLD_H))
    floor = pal.ground_main.base
    recs: list[tuple[str, pygame.Rect]] = []

    # Central Big-Top CAROUSEL landmark on raised wooden platform (24px+ CAROUSEL LOOP!)
    cx, cy = 304, 176
    pygame.draw.ellipse(g, (62, 38, 26), (cx - 48, cy - 34, 96, 70))
    pygame.draw.ellipse(g, (138, 96, 56), (cx - 44, cy - 32, 88, 64))
    for i in range(12):
        a0, a1 = i * math.tau / 12.0, (i + 1) * math.tau / 12.0
        p1 = (cx + math.cos(a0) * 38, cy + math.sin(a0) * 26)
        p2 = (cx + math.cos(a1) * 38, cy + math.sin(a1) * 26)
        pygame.draw.polygon(g, (186, 48, 44) if i % 2 == 0 else (242, 228, 188), [(cx, cy), p1, p2])
    # Brass canopy rim bulbs & horse pegs
    for i in range(8):
        a = i * math.tau / 8.0
        pygame.draw.circle(g, (255, 232, 132), (int(cx + math.cos(a) * 37), int(cy + math.sin(a) * 25)), 2)
    pygame.draw.ellipse(g, (226, 178, 62), (cx - 38, cy - 26, 76, 52), 1)
    pygame.draw.circle(g, (255, 214, 78), (cx, cy), 6)
    pygame.draw.circle(g, (124, 72, 26), (cx, cy), 2)
    r_car = pygame.Rect(cx - 38, cy - 26, 76, 52)
    arena.obstacles.append(r_car)
    recs.append(("carnival_carousel", r_car))

    # 4 Inner HAY bales with golden straw stripes & twine bands
    for hx, hy in ((218, 152), (368, 152), (218, 196), (368, 196)):
        recs.append(("carnival_hay", _solid_box(arena, hx, hy, 22, 16, (226, 184, 74), (168, 128, 46), (252, 226, 128), floor)))
        pygame.draw.line(g, (132, 92, 34), (hx + 6, hy + 1), (hx + 6, hy + 14), 1)
        pygame.draw.line(g, (132, 92, 34), (hx + 16, hy + 1), (hx + 16, hy + 14), 1)

    # Outer Midway Ring STALLS with striped awnings (top & bottom rows -> crisp 40px OUTER LANE LOOP!)
    for sx in (116, 206, 296, 386, 476):
        recs.append(("carnival_stall", _solid_box(arena, sx, 64, 54, 18, (186, 52, 46), (116, 74, 46), (242, 228, 188), floor)))
        recs.append(("carnival_stall", _solid_box(arena, sx, 266, 54, 18, (44, 128, 162), (116, 74, 46), (242, 228, 188), floor)))
        for ax in range(sx + 2, sx + 52, 9):
            c_top = (186, 52, 46) if ((ax - sx) // 9) % 2 == 0 else (242, 228, 188)
            c_bot = (44, 128, 162) if ((ax - sx) // 9) % 2 == 0 else (242, 228, 188)
            pygame.draw.rect(g, c_top, (ax, 66, 8, 9))
            pygame.draw.rect(g, c_bot, (ax, 268, 8, 9))

    # Two opposing Midway CIRCUS CANNONS (left & right!)
    _add_prop(arena, assets, "circus_cannon", 36, 162, collide=True, pad_x=3, pad_top=6)
    arena.circus_cannons.append(CircusCannon(56, 176, 1.0, 0.0))
    arena.circus_cannons.append(CircusCannon(552, 176, -1.0, 0.0))

    # Gas bottles tucked on outer east flank
    arena.barrels.extend([ExplosiveBarrel(546, 224), ExplosiveBarrel(562, 236)])
    for lx in (140, 260, 380, 500):
        arena.lights.append(LightSource(lx, 88, "bulb_sm", 0.06, rng.uniform(0, 6)))
        arena.lights.append(LightSource(lx, 260, "bulb_sm", 0.06, rng.uniform(0, 6)))

    arena.player_spawn = (154, 176)
    arena.spawn_points = [
        (304, 24), (304, 326), (24, 96), (24, 256), (580, 96), (580, 256),
        (178, 122), (432, 122), (178, 226), (432, 226),
    ]
    _add_records_ok(arena, build_surface_map("carnival"), recs)


# ---------------------------------------------------------------------------
# 7. DUST CANYON — Wagon Circle Camp + Mine Mouth + Mesa + Train Track
# ---------------------------------------------------------------------------

def _bp_canyon(arena: Arena, assets, rng: random.Random) -> None:
    g = arena.ground
    pal = BIOME_PALETTES["canyon"]
    sand = pal.ground_main.base
    _grain(g, sand, pal.ground_main.shadow, pal.ground_main.light, rng, 1900)
    recs: list[tuple[str, pygame.Rect]] = []

    # Top cliff bands + East MESA plateau with stratified terracotta bands
    for rx, ry, rw, rh in ((0, 0, 146, 46), (178, 0, 220, 46), (424, 0, 184, 46), (470, 46, 138, 108)):
        recs.append(("wall", _solid_box(arena, rx, ry, rw, rh, (182, 98, 60), (132, 62, 42), (222, 138, 88), sand)))
        pygame.draw.line(g, (152, 76, 48), (rx + 2, ry + rh - 10), (rx + rw - 2, ry + rh - 10), 2)
    # Wood/tin WATER TOWER silhouette perched at far right edge
    pygame.draw.rect(g, (98, 66, 42), (566, 164, 24, 26))
    pygame.draw.ellipse(g, (148, 152, 158), (564, 156, 28, 12))

    # West MINE MOUTH with heavy timber arch beams, cross-brace, lantern & iron rail ties!
    for tx_r in range(54, 184, 14):
        pygame.draw.rect(g, (88, 62, 42), (tx_r, 148, 5, 22))
    pygame.draw.line(g, (124, 122, 130), (42, 152), (186, 152), 2)
    pygame.draw.line(g, (124, 122, 130), (42, 166), (186, 166), 2)
    recs.append(("canyon_mine", _solid_box(arena, 0, 122, 54, 62, (162, 82, 48), (104, 52, 34), (212, 132, 82), sand)))
    pygame.draw.rect(g, (28, 22, 22), (26, 138, 28, 32))
    pygame.draw.rect(g, (132, 88, 52), (24, 134, 30, 5))
    pygame.draw.rect(g, (132, 88, 52), (24, 134, 5, 38))
    pygame.draw.circle(g, (255, 208, 92), (50, 138), 3)

    # Central WAGON CIRCLE CAMP around glowing stone-ring campfire!
    cx, cy = 304, 168
    for i in range(8):
        a = i * math.tau / 8.0
        pygame.draw.circle(g, (112, 102, 92), (int(cx + math.cos(a) * 11), int(cy + math.sin(a) * 10)), 3)
    pygame.draw.line(g, (76, 48, 28), (cx - 7, cy - 4), (cx + 7, cy + 4), 3)
    pygame.draw.line(g, (76, 48, 28), (cx - 7, cy + 4), (cx + 7, cy - 4), 3)
    pygame.draw.circle(g, (242, 112, 32), (cx, cy), 7)
    pygame.draw.circle(g, (255, 206, 68), (cx, cy - 1), 4)
    arena.fire_points.append((cx, cy))
    arena.lights.append(LightSource(cx, cy, "orange_lg", 0.14, 0.4))
    for wx, wy, ww, wh in ((276, 114, 56, 20), (276, 206, 56, 20), (236, 144, 22, 50), (348, 144, 22, 50)):
        recs.append(("canyon_wagon", _solid_box(arena, wx, wy, ww, wh, (226, 212, 182), (112, 72, 42), (248, 238, 212), sand)))
        if ww > wh:
            for rx_b in range(wx + 8, wx + ww - 6, 10):
                pygame.draw.line(g, (176, 162, 134), (rx_b, wy + 2), (rx_b, wy + wh - 6), 1)
            pygame.draw.rect(g, (62, 42, 26), (wx + 6, wy + wh - 3, 8, 4))
            pygame.draw.rect(g, (62, 42, 26), (wx + ww - 14, wy + wh - 3, 8, 4))
        else:
            for ry_b in range(wy + 8, wy + wh - 6, 10):
                pygame.draw.line(g, (176, 162, 134), (wx + 2, ry_b), (wx + ww - 4, ry_b), 1)

    # Rock SPIRES cluster between Mine Mouth and Camp (spread to >= 32px gap!)
    for bx, by in ((134, 118), (196, 108), (146, 198)):
        recs.append(("canyon_boulder", _solid_box(arena, bx, by, 28, 22, (176, 94, 58), (118, 56, 36), (224, 138, 86), sand)))
        pygame.draw.line(g, (142, 68, 42), (bx + 4, by + 10), (bx + 24, by + 8), 2)

    # Horizontal TRAIN TRACK crossing bottom of canyon!
    pygame.draw.rect(g, (52, 46, 42), (0, 268, WORLD_W, 38))
    for tx in range(8, WORLD_W, 18):
        pygame.draw.rect(g, (88, 66, 48), (tx, 272, 9, 30))
    pygame.draw.rect(g, (164, 172, 184), (0, 278, WORLD_W, 3))
    pygame.draw.rect(g, (164, 172, 184), (0, 294, WORLD_W, 3))

    arena.barrels.extend([ExplosiveBarrel(112, 232), ExplosiveBarrel(128, 238), ExplosiveBarrel(222, 242), ExplosiveBarrel(428, 186)])

    arena.player_spawn = (196, 172)
    arena.spawn_points = [
        (162, 62), (410, 62), (68, 158), (576, 192), (28, 284), (580, 284), (304, 328),
    ]
    _add_records_ok(arena, build_surface_map("canyon"), recs)


# ---------------------------------------------------------------------------
# 8. SUBWAY — Central Kiosk Loop + Pillar Colonnade + Parked Train IN Track Pit
# ---------------------------------------------------------------------------

def _bp_subway(arena: Arena, assets, rng: random.Random) -> None:
    g = arena.ground
    pal = BIOME_PALETTES["subway"]
    ts = 20
    for ty in range(0, WORLD_H, ts):
        for tx in range(0, WORLD_W, ts):
            c = pal.ground_main.light if ((tx // ts) + (ty // ts)) % 2 == 0 else pal.ground_main.base
            pygame.draw.rect(g, c, (tx, ty, ts, ts))
            pygame.draw.rect(g, pal.ground_main.shadow, (tx, ty, ts, ts), 1)
    plat = pal.ground_main.base
    recs: list[tuple[str, pygame.Rect]] = []

    # Back wall + turnstiles (top-left) + vending (top-right)
    recs.append(("wall", _solid_box(arena, 0, 0, WORLD_W, 42, (62, 74, 88), (38, 46, 56), (112, 232, 255), plat)))
    for tx in (64, 86, 108, 130):
        _add_prop(arena, assets, "turnstile", tx, 50, collide=True, pad_x=2, pad_top=6)
    _add_prop(arena, assets, "vending_machine", 516, 48, collide=True, pad_top=8)

    # Central INFO KIOSK + TICKETS (28px+ KIOSK LOOP!)
    r_kiosk = _solid_box(arena, 248, 118, 112, 46, (148, 156, 168), (82, 90, 104), (98, 228, 255), plat)
    pygame.draw.rect(g, (26, 32, 42), (260, 128, 88, 20))
    _stamp_sign_text(g, "INFO / TICKETS", 268, 134, (98, 228, 255))
    recs.append(("subway_kiosk", r_kiosk))

    # Flanking STAIRS walls + symmetric colonnade PILLARS
    recs.append(("wall", _solid_box(arena, 0, 102, 26, 98, (92, 102, 114), (56, 62, 72), (232, 186, 54), plat)))
    recs.append(("wall", _solid_box(arena, WORLD_W - 26, 102, 26, 98, (92, 102, 114), (56, 62, 72), (232, 186, 54), plat)))
    for px in (122, 194, 412, 484):
        recs.append(("subway_pillar", _solid_box(arena, px, 134, 20, 24, (132, 140, 152), (76, 84, 96), (232, 186, 54), plat)))

    # Yellow tactile SAFETY EDGE + Recessed Track Pit!
    pygame.draw.rect(g, (214, 176, 54), (0, 228, WORLD_W, 12))
    pygame.draw.rect(g, (40, 38, 36), (0, 240, WORLD_W, WORLD_H - 240))
    for rx in range(8, WORLD_W, 18):
        pygame.draw.rect(g, (82, 62, 46), (rx, 248, 9, 86))
    for ry in (256, 276, 304, 326):
        pygame.draw.rect(g, (148, 156, 168), (0, ry, WORLD_W, 3))

    # PARKED TRAIN CAR STRICTLY INSIDE TRACK A (ribbed steel roof, AC units, cyan glass reflection!)
    r_tr = _solid_box(arena, 300, 246, 268, 42, (162, 170, 182), (98, 106, 118), (98, 228, 255), (44, 42, 40))
    for ac_x in (338, 444, 524):
        pygame.draw.rect(g, (116, 124, 136), (ac_x, 248, 24, 6))
    for wx in range(314, 554, 36):
        pygame.draw.rect(g, (28, 34, 42), (wx, 258, 22, 18))
        pygame.draw.line(g, (88, 152, 178), (wx + 2, 260), (wx + 9, 272), 2)
    pygame.draw.rect(g, (255, 214, 92), (301, 262, 4, 8))
    recs.append(("subway_train_in_pit", r_tr))

    # Electrified live Track B hazard lane along bottom
    arena.hazards.append(HazardZone(pygame.Rect(0, 298, WORLD_W, 36), "shock", dps=14.0, slow=0.72))

    # Organic multi-lobe electrifiable platform puddles
    for px, py in ((144, 198), (456, 198)):
        _organic_pool(g, px, py, 24, 10, (36, 56, 68), (58, 88, 108), (118, 176, 206), rng, 4)
        arena.water_puddles.append(WaterPuddle(px, py, 28, 12))

    arena.lights.extend([
        LightSource(176, 108, "cyan_lg", 0.14, 0.2),
        LightSource(304, 108, "cyan_lg", 0.12, 1.5),
        LightSource(448, 108, "cyan_lg", 0.14, 2.8),
        LightSource(180, 312, "cyan_lg", 0.22, 0.4),
    ])
    # Moved left battery barrel clear of player spawn (196, 196) -> no point-blank muzzle hit!
    arena.barrels.extend([ExplosiveBarrel(258, 208), ExplosiveBarrel(392, 194)])

    arena.player_spawn = (196, 196)
    arena.spawn_points = [
        (304, 64), (48, 152), (558, 152), (24, 314), (584, 314), (168, 314), (392, 64),
    ]
    _add_records_ok(arena, build_surface_map("subway"), recs)


def build_blueprint_arena(biome_id: str, arena: Arena, assets, rng: random.Random) -> bool:
    """Dispatches to the blueprint-accurate builder for each of the 8 sectors."""
    fn = {
        "city": _bp_city,
        "biolab": _bp_biolab,
        "bayou": _bp_bayou,
        "smeltery": _bp_smeltery,
        "frost": _bp_frost,
        "carnival": _bp_carnival,
        "canyon": _bp_canyon,
        "subway": _bp_subway,
    }.get(biome_id)
    if fn is None:
        return False
    fn(arena, assets, rng)
    return True

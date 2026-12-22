"""Procedural arena tilemaps, props, hazards, explosive barrels, lights, and wave spawners for all 6 biomes."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import pygame

from assets_gen import AssetBank
from settings import BIOME_BY_ID, BIOMES, BiomeSpec, OUTLINE, WORLD_H, WORLD_W


@dataclass
class HazardZone:
    rect: pygame.Rect
    kind: str   # "acid", "lava"
    dps: float
    slow: float # speed multiplier (e.g. 0.55)


@dataclass
class LightSource:
    x: float
    y: float
    glow_key: str
    flicker: float = 0.0
    phase: float = 0.0


@dataclass
class ExplosiveBarrel:
    x: float
    y: float
    radius: float = 7.5
    hp: float = 28.0
    alive: bool = True
    flash: float = 0.0


@dataclass
class PlacedProp:
    key: str
    x: float
    y: float
    depth_y: float


@dataclass
class AlarmCar:
    prop_idx: int
    key: str
    x: float
    y: float
    w: float
    h: float
    hp: float = 55.0
    alarm_timer: float = 0.0
    alarm_active: bool = False
    exploded: bool = False


@dataclass
class SteamValve:
    x: float
    y: float
    dir_x: float
    dir_y: float
    active_timer: float = 0.0
    cooldown: float = 0.0


@dataclass
class CircusCannon:
    x: float
    y: float
    dir_x: float
    dir_y: float
    cooldown: float = 0.0
    recoil: float = 0.0


@dataclass
class WaterPuddle:
    cx: float
    cy: float
    rx: float
    ry: float
    electrified_timer: float = 0.0
    tick_timer: float = 0.0


@dataclass
class Arena:
    biome: BiomeSpec
    ground: pygame.Surface
    decals: pygame.Surface
    obstacles: list[pygame.Rect] = field(default_factory=list)
    hazards: list[HazardZone] = field(default_factory=list)
    lights: list[LightSource] = field(default_factory=list)
    barrels: list[ExplosiveBarrel] = field(default_factory=list)
    props: list[PlacedProp] = field(default_factory=list)
    spawn_points: list[tuple[float, float]] = field(default_factory=list)
    fire_points: list[tuple[float, float]] = field(default_factory=list)   # burning oil barrels / furnaces
    string_lights: list[tuple[tuple[float, float], tuple[float, float]]] = field(default_factory=list)
    water_deck_rects: list[pygame.Rect] = field(default_factory=list)     # non-empty for water biomes (e.g. bayou piers)
    alarm_cars: list[AlarmCar] = field(default_factory=list)
    steam_valves: list[SteamValve] = field(default_factory=list)
    ice_zones: list[pygame.Rect] = field(default_factory=list)
    circus_cannons: list[CircusCannon] = field(default_factory=list)
    water_puddles: list[WaterPuddle] = field(default_factory=list)
    player_spawn: tuple[float, float] = (WORLD_W * 0.42, WORLD_H * 0.52)
    variant: str = "A"
    layout_report: object = None

    def is_in_water(self, x: float, y: float) -> bool:
        """Returns True when (x, y) is over murky swamp water rather than a boardwalk pier."""
        if not self.water_deck_rects:
            return False
        ix, iy = int(x), int(y)
        for deck in self.water_deck_rects:
            if deck.collidepoint(ix, iy):
                return False
        return True

    def is_walkable(self, x: float, y: float, r: float = 6.0) -> bool:
        if x - r < 14 or x + r > WORLD_W - 14 or y - r < 18 or y + r > WORLD_H - 14:
            return False
        test = pygame.Rect(int(x - r), int(y - r), int(r * 2), int(r * 2))
        for obs in self.obstacles:
            if test.colliderect(obs):
                return False
        return True


def _draw_cracks(
    surf: pygame.Surface,
    rng: random.Random,
    count: int,
    color: tuple[int, int, int],
    hi_color: tuple[int, int, int] | None = None,
) -> None:
    """Draws compact, recessed ground fractures (dark core + subtle 1px offset highlight)."""
    if hi_color is None:
        hi_color = (min(255, color[0] + 46), min(255, color[1] + 46), min(255, color[2] + 46))
    for _ in range(count):
        x = rng.randint(20, WORLD_W - 20)
        y = rng.randint(26, WORLD_H - 20)
        segs = rng.randint(2, 4)
        ang = rng.uniform(0, math.tau)
        pts: list[tuple[int, int]] = [(int(x), int(y))]
        branches: list[tuple[tuple[int, int], tuple[int, int]]] = []
        for _ in range(segs):
            ln = rng.randint(3, 8)
            nx = x + math.cos(ang) * ln
            ny = y + math.sin(ang) * ln
            pts.append((int(nx), int(ny)))
            if rng.random() < 0.38:
                bang = ang + rng.choice((-0.95, 0.95))
                bln = rng.randint(2, 5)
                branches.append(((int(nx), int(ny)), (int(nx + math.cos(bang) * bln), int(ny + math.sin(bang) * bln))))
            x, y = nx, ny
            ang += rng.uniform(-0.8, 0.8)
        # Subtle recessed rim highlight offset 1px down-right (opposite top-left sun)
        hi_pts = [(px + 1, py + 1) for px, py in pts]
        pygame.draw.lines(surf, hi_color, False, hi_pts, 1)
        for p0, p1 in branches:
            pygame.draw.line(surf, hi_color, (p0[0] + 1, p0[1] + 1), (p1[0] + 1, p1[1] + 1), 1)
        # Tight dark fracture core
        pygame.draw.lines(surf, color, False, pts, 1)
        for p0, p1 in branches:
            pygame.draw.line(surf, color, p0, p1, 1)


def _draw_pothole(surf: pygame.Surface, x: int, y: int, rx: int, ry: int) -> None:
    pygame.draw.ellipse(surf, (24, 24, 28), (x - rx, y - ry, rx * 2, ry * 2))
    pygame.draw.ellipse(surf, (58, 52, 46), (x - rx + 2, y - ry + 2, rx * 2 - 4, ry * 2 - 4))
    pygame.draw.ellipse(surf, (36, 34, 34), (x - rx + 4, y - ry + 3, max(4, rx * 2 - 8), max(3, ry * 2 - 6)))


def _add_prop(arena: Arena, assets: AssetBank, key: str, x: int, y: int, collide: bool = True, pad_x: int = 3, pad_top: int = 6, pad_bot: int = 2) -> None:
    spr = assets.props.get(key)
    if spr is None:
        return
    w, h = spr.get_size()
    arena.props.append(PlacedProp(key=key, x=x, y=y, depth_y=y + h - 2))
    if collide:
        rw = max(6, w - pad_x * 2)
        rh = max(6, h - pad_top - pad_bot)
        arena.obstacles.append(pygame.Rect(x + pad_x, y + pad_top, rw, rh))


def _hazard_stripes(surf: pygame.Surface, rect: pygame.Rect, horiz: bool = True) -> None:
    tmp = pygame.Surface((rect.w, rect.h))
    tmp.fill((224, 184, 52))
    if horiz:
        for sx in range(-rect.h, rect.w + rect.h, 10):
            pts = [(sx, rect.h), (sx + 5, rect.h), (sx + 5 + rect.h, 0), (sx + rect.h, 0)]
            pygame.draw.polygon(tmp, (32, 32, 36), pts)
    else:
        for sy in range(-rect.w, rect.h + rect.w, 10):
            pts = [(0, sy), (rect.w, sy + rect.w), (rect.w, sy + rect.w + 5), (0, sy + 5)]
            pygame.draw.polygon(tmp, (32, 32, 36), pts)
    pygame.draw.rect(tmp, OUTLINE, (0, 0, rect.w, rect.h), 1)
    surf.blit(tmp, rect.topleft)


def _cast_shadow_strip(surf: pygame.Surface, x: int, y: int, w: int, h: int = 5, alpha: int = 110) -> None:
    """Universal 2.5D grounding drop-shadow beneath walls, curbs, piers, trains & heavy props."""
    if w <= 0 or h <= 0:
        return
    sh = pygame.Surface((w, h), pygame.SRCALPHA)
    sh.fill((10, 12, 18, alpha))
    surf.blit(sh, (x, y))


def _draw_awning(surf: pygame.Surface, x: int, y: int, w: int, h: int, c1: tuple[int, int, int], c2: tuple[int, int, int]) -> None:
    pygame.draw.rect(surf, OUTLINE, (x - 1, y - 1, w + 2, h + 2))
    stripe = 6
    for sx in range(0, w, stripe):
        col = c1 if (sx // stripe) % 2 == 0 else c2
        pygame.draw.rect(surf, col, (x + sx, y, min(stripe, w - sx), h))
    pygame.draw.rect(surf, (0, 0, 0), (x, y + h - 2, w, 2))
    _cast_shadow_strip(surf, x, y + h + 1, w, 4, 96)


def _stamp_sign_text(surf: pygame.Surface, text: str, x: int, y: int, col: tuple[int, int, int]) -> None:
    """Compact pixel storefront sign text (DINER, PHARMACY, SALOON)."""
    try:
        f = pygame.font.SysFont("consolas", 9, bold=True)
    except Exception:
        f = pygame.font.Font(None, 10)
    sh = f.render(text, False, OUTLINE)
    im = f.render(text, False, col)
    surf.blit(sh, (x + 1, y + 1))
    surf.blit(im, (x, y))


# ---------------------------------------------------------------------------
# 1. CITY STREETS
# ---------------------------------------------------------------------------

def _build_city(arena: Arena, assets: AssetBank, rng: random.Random) -> None:
    g = arena.ground
    g.fill((66, 68, 72))

    # Subtle asphalt noise speckles
    for _ in range(1800):
        px = rng.randint(0, WORLD_W - 1)
        py = rng.randint(0, WORLD_H - 1)
        d = rng.randint(-12, 12)
        g.set_at((px, py), (max(0, 66 + d), max(0, 68 + d), max(0, 72 + d)))

    # Vertical & horizontal roads
    road_v = pygame.Rect(164, 0, 148, WORLD_H)
    road_h = pygame.Rect(0, 108, WORLD_W, 138)
    pygame.draw.rect(g, (74, 76, 82), road_v)
    pygame.draw.rect(g, (74, 76, 82), road_h)

    # Double yellow lane lines
    for y in range(0, 96, 18):
        pygame.draw.rect(g, (176, 148, 62), (235, y, 2, 12))
        pygame.draw.rect(g, (176, 148, 62), (240, y, 2, 12))
    for y in range(258, WORLD_H, 18):
        pygame.draw.rect(g, (176, 148, 62), (235, y, 2, 12))
        pygame.draw.rect(g, (176, 148, 62), (240, y, 2, 12))
    for x in range(0, 152, 22):
        pygame.draw.rect(g, (176, 148, 62), (x, 174, 14, 2))
        pygame.draw.rect(g, (176, 148, 62), (x, 179, 14, 2))
    for x in range(324, WORLD_W, 22):
        pygame.draw.rect(g, (176, 148, 62), (x, 174, 14, 2))
        pygame.draw.rect(g, (176, 148, 62), (x, 179, 14, 2))

    # Crisp white crosswalk stripes
    for cx in range(172, 304, 16):
        pygame.draw.rect(g, (196, 198, 202), (cx, 92, 10, 14))
        pygame.draw.rect(g, (196, 198, 202), (cx, 248, 10, 14))
    for cy in range(114, 240, 16):
        pygame.draw.rect(g, (196, 198, 202), (146, cy, 16, 10))
        pygame.draw.rect(g, (196, 198, 202), (314, cy, 16, 10))

    # Sidewalk corners with concrete slab grid & curbs
    corners = [
        pygame.Rect(0, 0, 156, 102),
        pygame.Rect(320, 0, WORLD_W - 320, 102),
        pygame.Rect(0, 252, 156, WORLD_H - 252),
        pygame.Rect(320, 252, WORLD_W - 320, WORLD_H - 252),
    ]
    for cr in corners:
        pygame.draw.rect(g, (118, 118, 122), cr)
        for sx in range(cr.x, cr.right, 20):
            pygame.draw.line(g, (88, 88, 92), (sx, cr.y), (sx, cr.bottom), 1)
        for sy in range(cr.y, cr.bottom, 20):
            pygame.draw.line(g, (88, 88, 92), (cr.x, sy), (cr.right, sy), 1)
        pygame.draw.rect(g, (148, 146, 144), cr, 2)
        pygame.draw.rect(g, OUTLINE, cr, 1)

    # Storefront facades along top corners (DINER & PHARMACY with neon signs, awnings & cast shadows!)
    pygame.draw.rect(g, (88, 64, 54), (0, 0, 146, 48))
    for by in range(0, 48, 8):
        pygame.draw.line(g, (68, 48, 42), (0, by), (146, by), 1)
    pygame.draw.rect(g, OUTLINE, (0, 0, 146, 48), 2)
    pygame.draw.rect(g, (28, 32, 42), (8, 4, 62, 13))
    pygame.draw.rect(g, (226, 72, 68), (8, 4, 62, 13), 1)
    _stamp_sign_text(g, "DINER", 20, 6, (255, 198, 92))
    pygame.draw.rect(g, (26, 32, 40), (16, 25, 34, 20))
    pygame.draw.rect(g, (26, 32, 40), (66, 25, 34, 20))
    pygame.draw.line(g, (132, 152, 168), (22, 27), (36, 42), 1)
    pygame.draw.line(g, (132, 152, 168), (74, 28), (90, 40), 1)
    _draw_awning(g, 8, 17, 62, 8, (176, 48, 44), (232, 222, 198))
    _cast_shadow_strip(g, 0, 48, 146, 6, 120)
    arena.obstacles.append(pygame.Rect(0, 0, 146, 46))

    pygame.draw.rect(g, (94, 72, 62), (344, 0, 214, 48))
    for by in range(0, 48, 8):
        pygame.draw.line(g, (72, 54, 46), (344, by), (558, by), 1)
    pygame.draw.rect(g, OUTLINE, (344, 0, 214, 48), 2)
    pygame.draw.rect(g, (24, 38, 44), (356, 4, 88, 13))
    pygame.draw.rect(g, (92, 218, 196), (356, 4, 88, 13), 1)
    _stamp_sign_text(g, "PHARMACY", 364, 6, (148, 244, 216))
    for wx in (362, 412, 468):
        pygame.draw.rect(g, (28, 34, 42), (wx, 25, 36, 20))
        pygame.draw.line(g, (148, 162, 174), (wx + 6, 27), (wx + 24, 41), 1)
        pygame.draw.line(g, (148, 162, 174), (wx + 28, 29), (wx + 12, 43), 1)
    _draw_awning(g, 356, 17, 88, 8, (52, 112, 78), (218, 214, 198))
    _cast_shadow_strip(g, 344, 48, 214, 6, 120)
    arena.obstacles.append(pygame.Rect(344, 0, 214, 46))

    # Wet asphalt puddles reflecting warm amber streetlight pools!
    for px, py, pw, ph in ((116, 86, 44, 18), (332, 198, 52, 22)):
        pygame.draw.ellipse(g, (44, 48, 58), (px, py, pw, ph))
        pygame.draw.ellipse(g, (62, 68, 78), (px + 4, py + 3, pw - 8, ph - 6))
        pygame.draw.line(g, (218, 168, 86), (px + 10, py + 6), (px + pw - 14, py + 6), 1)

    # Bottom rooftop edges + drop shadows beneath sidewalk curbs
    for cr in corners:
        _cast_shadow_strip(g, cr.x, cr.bottom, cr.w, 4, 85)
    pygame.draw.rect(g, (84, 78, 76), (0, WORLD_H - 28, 118, 28))
    pygame.draw.rect(g, OUTLINE, (0, WORLD_H - 28, 118, 28), 2)
    arena.obstacles.append(pygame.Rect(0, WORLD_H - 28, 118, 28))
    pygame.draw.rect(g, (78, 82, 86), (366, WORLD_H - 28, 166, 28))
    pygame.draw.rect(g, OUTLINE, (366, WORLD_H - 28, 166, 28), 2)
    arena.obstacles.append(pygame.Rect(366, WORLD_H - 28, 166, 28))

    # Manhole covers, tire skids (strictly on asphalt road!), potholes, cracks & debris
    for mx, my in ((276, 84), (72, 76), (558, 272)):
        pygame.draw.circle(g, (54, 52, 52), (mx, my), 9)
        pygame.draw.circle(g, (82, 78, 74), (mx, my), 7, 1)
    # Keep curved skid mark cleanly inside the road intersection (away from top-left sidewalk curb!)
    pygame.draw.arc(g, (42, 42, 46), (178, 92, 134, 118), 2.35, 3.85, 2)
    pygame.draw.arc(g, (48, 48, 52), (186, 98, 134, 118), 2.35, 3.85, 2)
    _draw_pothole(g, 252, 214, 16, 9)
    _draw_pothole(g, 52, 192, 13, 8)
    _draw_cracks(g, rng, 28, (30, 30, 34), (92, 92, 98))

    # Scattered debris papers & rubble
    for _ in range(38):
        dx = rng.randint(24, WORLD_W - 24)
        dy = rng.randint(52, WORLD_H - 36)
        col = rng.choice(((186, 182, 170), (124, 112, 98), (92, 84, 76)))
        pygame.draw.rect(g, col, (dx, dy, rng.randint(3, 6), rng.randint(2, 4)))

    # Props (parked City cars support interactive shoot-to-alarm + detonation!)
    for ck, cx, cy in (("car_rust", 44, 206), ("car_tan", 412, 132), ("car_grey", 522, 146), ("car_rust", 422, 202)):
        pidx = len(arena.props)
        _add_prop(arena, assets, ck, cx, cy, collide=True, pad_top=5)
        spr = assets.props.get(ck)
        if spr is not None:
            arena.alarm_cars.append(AlarmCar(pidx, ck, cx + spr.get_width() * 0.5, cy + spr.get_height() * 0.5, spr.get_width(), spr.get_height()))
    _add_prop(arena, assets, "car_flipped", 142, 284, collide=True, pad_top=5)
    _add_prop(arena, assets, "barricade", 94, 126, collide=True)
    _add_prop(arena, assets, "barricade", 360, 96, collide=True)
    _add_prop(arena, assets, "barricade", 358, 198, collide=True)
    _add_prop(arena, assets, "hydrant", 316, 256, collide=True, pad_x=1, pad_top=4)
    _add_prop(arena, assets, "trash_bin", 122, 246, collide=True, pad_x=1, pad_top=4)
    _add_prop(arena, assets, "streetlamp", 310, 52, collide=True, pad_x=5, pad_top=30, pad_bot=2)
    _add_prop(arena, assets, "streetlamp", 136, 52, collide=True, pad_x=5, pad_top=30, pad_bot=2)

    # Warm orange streetlight glows
    arena.lights.append(LightSource(316, 62, "orange_lg", flicker=0.05, phase=0.0))
    arena.lights.append(LightSource(142, 62, "orange_lg", flicker=0.04, phase=1.7))
    arena.lights.append(LightSource(235, 174, "amber_md", flicker=0.0, phase=0.0))

    # Blood stains stamped early for gritty reference look
    for bx, by in ((162, 166), (344, 158), (392, 178)):
        for _ in range(6):
            pygame.draw.circle(arena.decals, (128, 18, 22), (bx + rng.randint(-12, 12), by + rng.randint(-8, 8)), rng.randint(2, 5))

    arena.player_spawn = (214, 176)
    arena.spawn_points = [
        (24, 148), (24, 182), (210, 26), (268, 26),
        (584, 128), (584, 182), (584, 232),
        (216, WORLD_H - 22), (274, WORLD_H - 22),
        (560, 74), (566, 286),
    ]


# ---------------------------------------------------------------------------
# 2. BIO-LAB
# ---------------------------------------------------------------------------

def _build_biolab(arena: Arena, assets: AssetBank, rng: random.Random) -> None:
    g = arena.ground
    # Checkered cracked teal / off-white tiles (18% tile variation: chips, grime, embedded grates!)
    ts = 16
    for ty in range(0, WORLD_H, ts):
        for tx in range(0, WORLD_W, ts):
            alt = ((tx // ts) + (ty // ts)) % 2 == 0
            base = (146, 164, 166) if alt else (112, 134, 138)
            d = rng.randint(-7, 7)
            col = (base[0] + d, base[1] + d, base[2] + d)
            pygame.draw.rect(g, col, (tx, ty, ts, ts))
            pygame.draw.rect(g, (84, 102, 108), (tx, ty, ts, ts), 1)
            vr = rng.random()
            if vr < 0.06:
                # Embedded recessed metal floor grate
                pygame.draw.rect(g, (52, 62, 68), (tx + 2, ty + 2, ts - 4, ts - 4))
                for gx in range(tx + 4, tx + ts - 3, 3):
                    pygame.draw.line(g, (88, 102, 108), (gx, ty + 3), (gx, ty + ts - 3), 1)
            elif vr < 0.14:
                # Chipped tile corner / chemical grime stain
                pygame.draw.polygon(g, (78, 92, 98), [(tx + 1, ty + 1), (tx + 6, ty + 1), (tx + 1, ty + 6)])
            elif vr < 0.20:
                pygame.draw.ellipse(g, (84, 96, 94), (tx + 3, ty + 4, 8, 6))

    # Snaking dark floor power cables across Bio-Lab
    pygame.draw.lines(g, OUTLINE, False, [(162, 232), (206, 238), (242, 224), (298, 226), (344, 244)], 3)
    pygame.draw.lines(g, (58, 64, 72), False, [(162, 232), (206, 238), (242, 224), (298, 226), (344, 244)], 1)
    pygame.draw.lines(g, OUTLINE, False, [(446, 152), (412, 148), (376, 162), (342, 158)], 3)
    pygame.draw.lines(g, (168, 118, 42), False, [(446, 152), (412, 148), (376, 162), (342, 158)], 1)

    _draw_cracks(g, rng, 26, (58, 70, 76), (168, 186, 188))

    # Top and bottom riveted steel bulkhead walls + drop shadows
    wall_rects = [
        pygame.Rect(0, 0, WORLD_W, 38),
        pygame.Rect(0, WORLD_H - 18, WORLD_W, 18),
        # Quarantine partition walls creating doorways & chokepoints
        pygame.Rect(148, 38, 16, 84),
        pygame.Rect(148, 206, 16, 128),
        pygame.Rect(444, 38, 16, 84),
        pygame.Rect(444, 206, 16, 128),
        pygame.Rect(240, 120, 68, 16),
    ]
    for wr in wall_rects:
        pygame.draw.rect(g, (54, 66, 74), wr)
        pygame.draw.rect(g, (92, 108, 116), (wr.x + 2, wr.y + 2, max(2, wr.w - 4), max(2, wr.h // 2)))
        # Steel rivets
        for rx in range(wr.x + 4, wr.right - 3, 12):
            g.set_at((rx, wr.y + 3), (138, 156, 166))
        if wr.w >= 14 and wr.h > 40:
            for wy in range(wr.y + 16, wr.bottom - 16, 28):
                pygame.draw.rect(g, (112, 158, 168), (wr.x + 4, wy, 7, 16))
        pygame.draw.rect(g, OUTLINE, wr, 1)
        _cast_shadow_strip(g, wr.x, wr.bottom, wr.w, 5, 118)
        arena.obstacles.append(wr)

    # Glowing / shattered green specimen containment tubes & computer consoles along top wall!
    for tx, intact in ((24, True), (96, False), (206, True), (398, True), (484, False)):
        pygame.draw.rect(g, OUTLINE, (tx - 1, 2, 22, 34))
        pygame.draw.rect(g, (62, 74, 82), (tx, 3, 20, 5))
        pygame.draw.rect(g, (62, 74, 82), (tx, 30, 20, 5))
        pygame.draw.rect(g, (44, 156, 68) if intact else (28, 52, 42), (tx + 2, 8, 16, 22))
        if intact:
            pygame.draw.rect(g, (124, 242, 108), (tx + 4, 10, 12, 18))
            pygame.draw.line(g, (214, 255, 198), (tx + 6, 11), (tx + 6, 26), 1)
        else:
            pygame.draw.line(g, (186, 228, 222), (tx + 4, 10), (tx + 14, 24), 1)
            pygame.draw.line(g, (186, 228, 222), (tx + 14, 12), (tx + 6, 26), 1)
    for cx_b in (54, 308):
        pygame.draw.rect(g, OUTLINE, (cx_b, 14, 28, 20))
        pygame.draw.rect(g, (48, 58, 66), (cx_b + 1, 15, 26, 18))
        pygame.draw.rect(g, (62, 212, 186), (cx_b + 3, 17, 14, 9))
        g.set_at((cx_b + 20, 19), (242, 72, 68))
        g.set_at((cx_b + 23, 19), (112, 246, 98))

    # Doorway yellow-black hazard strips
    _hazard_stripes(g, pygame.Rect(148, 122, 14, 84), horiz=False)
    _hazard_stripes(g, pygame.Rect(446, 122, 14, 84), horiz=False)

    # Shootable pressurized Steam Valves guarding interior partition doorways!
    arena.steam_valves.extend([
        SteamValve(155, 118, 1.0, 0.0),
        SteamValve(453, 118, -1.0, 0.0),
        SteamValve(274, 132, 0.0, 1.0),
    ])

    # Overhead cyan fluorescent fixtures painted in clean gaps along top wall
    for lx in (134, 244, 344, 524):
        pygame.draw.rect(g, OUTLINE, (lx - 2, 16, 48, 8))
        pygame.draw.rect(g, (176, 248, 248), (lx, 18, 44, 4))
        arena.lights.append(LightSource(lx + 22, 72, "cyan_lg", flicker=0.14, phase=rng.uniform(0, 6.2)))

    # Organic multi-lobe green acid puddles with pixel-dithered rims & bubbles!
    puddles = [
        (198, 72, 46, 30),
        (508, 224, 52, 34),
        (52, 244, 48, 30),
        (338, 272, 54, 28),
    ]
    for px, py, pw, ph in puddles:
        cx_p, cy_p = px + pw // 2, py + ph // 2
        lobes = [
            (px, py + 2, pw, ph - 4),
            (px + pw // 5, py, int(pw * 0.65), ph),
            (px - 3, py + ph // 4, int(pw * 0.55), int(ph * 0.65)),
            (px + pw // 2, py + ph // 5, int(pw * 0.52), int(ph * 0.72)),
        ]
        for lx, ly, lw, lh in lobes:
            pygame.draw.ellipse(g, (54, 122, 34), (lx - 1, ly - 1, lw + 2, lh + 2))
        for lx, ly, lw, lh in lobes:
            pygame.draw.ellipse(g, (112, 212, 48), (lx, ly, lw, lh))
        pygame.draw.ellipse(g, (162, 246, 86), (px + 8, py + 6, max(10, pw - 18), max(8, ph - 14)))
        # Subtle pixel-dithered acid speckles & bubbling highlights
        for _ in range(18):
            bx = rng.randint(px + 4, px + pw - 4)
            by = rng.randint(py + 4, py + ph - 4)
            col = rng.choice(((218, 255, 152), (82, 168, 38), (186, 252, 112)))
            g.set_at((bx, by), col)
        for _ in range(3):
            pygame.draw.circle(g, (222, 255, 168), (cx_p + rng.randint(-12, 12), cy_p + rng.randint(-6, 6)), rng.choice((1, 2)))
        arena.hazards.append(HazardZone(pygame.Rect(px + 2, py + 2, pw - 4, ph - 4), "acid", dps=8.0, slow=0.62))
        arena.lights.append(LightSource(cx_p, cy_p, "acid_sm", flicker=0.08, phase=rng.uniform(0, 6.2)))

    # Micro-debris storytelling (broken glass shards, scattered notes, oil spots)
    for _ in range(28):
        dx = rng.randint(24, WORLD_W - 24)
        dy = rng.randint(44, WORLD_H - 26)
        col = rng.choice(((182, 218, 224), (218, 222, 226), (82, 92, 96)))
        pygame.draw.rect(g, col, (dx, dy, rng.randint(2, 4), rng.randint(1, 3)))

    # Props
    _add_prop(arena, assets, "lab_desk", 34, 46, collide=True)
    _add_prop(arena, assets, "lab_desk", 494, 46, collide=True)
    _add_prop(arena, assets, "gurney", 322, 46, collide=True)
    _add_prop(arena, assets, "gurney", 224, 294, collide=True)
    _add_prop(arena, assets, "steel_cart", 206, 152, collide=True)
    _add_prop(arena, assets, "steel_cart", 392, 248, collide=True)
    _add_prop(arena, assets, "bio_barrel_tip", 204, 56, collide=True)
    _add_prop(arena, assets, "bio_barrel", 374, 52, collide=True)
    _add_prop(arena, assets, "bio_barrel_tip", 488, 216, collide=True)
    _add_prop(arena, assets, "bio_barrel", 96, 252, collide=True)

    # Explosive yellow barrels for fun bio-lab pops!
    arena.barrels.append(ExplosiveBarrel(318, 178))
    arena.barrels.append(ExplosiveBarrel(408, 134))

    for bx, by in ((246, 178), (346, 198), (94, 184)):
        for _ in range(5):
            pygame.draw.circle(arena.decals, (132, 20, 24), (bx + rng.randint(-12, 12), by + rng.randint(-8, 8)), rng.randint(2, 4))

    arena.player_spawn = (214, 184)
    arena.spawn_points = [
        (56, 138), (56, 194), (546, 136), (546, 192),
        (520, 286), (92, 296), (396, 298),
        (268, 56), (412, 74), (576, 168), (28, 168),
    ]


# ---------------------------------------------------------------------------
# 3. DEAD BAYOU
# ---------------------------------------------------------------------------

def _build_bayou(arena: Arena, assets: AssetBank, rng: random.Random) -> None:
    g = arena.ground
    # Murky olive-green swamp water background
    g.fill((48, 62, 42))
    for _ in range(1400):
        px = rng.randint(0, WORLD_W - 1)
        py = rng.randint(0, WORLD_H - 1)
        c = rng.choice(((38, 52, 34), (58, 72, 48), (44, 58, 38)))
        g.set_at((px, py), c)

    # Lily pads with tiny pink blooms + floating mossy logs in swamp water!
    for _ in range(32):
        lx = rng.randint(18, WORLD_W - 18)
        ly = rng.randint(24, WORLD_H - 24)
        rw, rh = rng.randint(8, 15), rng.randint(5, 9)
        pygame.draw.ellipse(g, (44, 68, 38), (lx + 1, ly + 1, rw, rh))
        pygame.draw.ellipse(g, (68, 102, 56), (lx, ly, rw, rh))
        if rng.random() < 0.32:
            pygame.draw.circle(g, (238, 168, 192), (lx + rw // 2, ly + rh // 2), 2)
            g.set_at((lx + rw // 2, ly + rh // 2), (255, 232, 132))
    for log_x, log_y, lw in ((52, 62, 34), (308, 288, 38), (472, 286, 32)):
        pygame.draw.rect(g, OUTLINE, (log_x - 1, log_y - 1, lw + 2, 10))
        pygame.draw.rect(g, (84, 60, 38), (log_x, log_y, lw, 8))
        pygame.draw.rect(g, (64, 96, 48), (log_x + 4, log_y, 8, 3))

    # Wooden boardwalk pier rectangles (staggered plank lengths, nail heads, moss & cast shadows!)
    piers = [
        pygame.Rect(42, 114, WORLD_W - 84, 128),   # Wide main horizontal pier
        pygame.Rect(156, 22, 124, WORLD_H - 44),   # Vertical cross pier
        pygame.Rect(354, 78, 192, 186),            # Right shack deck
    ]
    for pr in piers:
        _cast_shadow_strip(g, pr.x, pr.bottom, pr.w, 6, 128)
        pygame.draw.rect(g, (82, 60, 38), pr)
        if pr.w > pr.h:
            for px in range(pr.x, pr.right, 10):
                shade = rng.randint(-12, 12)
                col = (max(0, 104 + shade), max(0, 78 + shade), max(0, 52 + shade))
                miss = rng.random() < 0.06
                if not miss:
                    pygame.draw.rect(g, col, (px, pr.y + 2, 9, pr.h - 4))
                    # Visible nail heads & occasional mossy plank edges
                    g.set_at((px + 3, pr.y + 6), (42, 34, 28))
                    g.set_at((px + 3, pr.bottom - 7), (42, 34, 28))
                    if rng.random() < 0.20:
                        pygame.draw.rect(g, (62, 96, 48), (px + 1, pr.y + 2, 7, 5))
                pygame.draw.line(g, (48, 34, 22), (px, pr.y), (px, pr.bottom), 1)
        else:
            for py in range(pr.y, pr.bottom, 10):
                shade = rng.randint(-12, 12)
                col = (max(0, 104 + shade), max(0, 78 + shade), max(0, 52 + shade))
                pygame.draw.rect(g, col, (pr.x + 2, py, pr.w - 4, 9))
                g.set_at((pr.x + 6, py + 3), (42, 34, 28))
                g.set_at((pr.right - 7, py + 3), (42, 34, 28))
                if rng.random() < 0.18:
                    pygame.draw.rect(g, (62, 96, 48), (pr.x + 2, py + 1, 6, 7))
                pygame.draw.line(g, (48, 34, 22), (pr.x, py), (pr.right, py), 1)
        pygame.draw.rect(g, OUTLINE, pr, 2)
    arena.water_deck_rects = list(piers)

    # Rope fence pilings along water edges
    for rx in range(56, WORLD_W - 56, 46):
        if not (150 <= rx <= 284):
            pygame.draw.rect(g, OUTLINE, (rx - 4, 110, 9, 10))
            pygame.draw.rect(g, (116, 86, 56), (rx - 3, 111, 7, 8))
            pygame.draw.rect(g, OUTLINE, (rx - 4, 236, 9, 10))
            pygame.draw.rect(g, (116, 86, 56), (rx - 3, 237, 7, 8))

    # Tin shack roof edge at top-right (signature Dead Bayou landmark!)
    shack = pygame.Rect(356, 0, 184, 72)
    pygame.draw.rect(g, (98, 92, 88), shack)
    for rx in range(shack.x, shack.right, 12):
        col = (128, 76, 56) if (rx // 12) % 3 == 0 else (106, 108, 112)
        pygame.draw.rect(g, col, (rx, shack.y, 11, shack.h - 4))
    pygame.draw.rect(g, OUTLINE, shack, 2)
    arena.obstacles.append(pygame.Rect(356, 0, 184, 72))

    # All swamp lagoons around the boardwalk piers are freely wadeable (no invisible water walls!).
    # Decorative props in swamp water & on piers
    _add_prop(arena, assets, "cypress_tree", 12, 14, collide=False)
    _add_prop(arena, assets, "cypress_tree", 16, 258, collide=False)
    _add_prop(arena, assets, "cypress_tree", 548, 22, collide=False)
    _add_prop(arena, assets, "rowboat", 296, 68, collide=False)
    _add_prop(arena, assets, "rowboat", 98, 276, collide=False)
    _add_prop(arena, assets, "rowboat", 546, 282, collide=False)
    _add_prop(arena, assets, "wood_crate", 312, 206, collide=True, pad_x=2, pad_top=4)
    _add_prop(arena, assets, "lantern_post", 112, 92, collide=True, pad_x=3, pad_top=14)
    _add_prop(arena, assets, "lantern_post", 358, 92, collide=True, pad_x=3, pad_top=14)
    _add_prop(arena, assets, "lantern_post", 358, 218, collide=True, pad_x=3, pad_top=14)

    arena.lights.append(LightSource(118, 102, "amber_md", flicker=0.09, phase=0.4))
    arena.lights.append(LightSource(364, 102, "amber_md", flicker=0.08, phase=1.9))
    arena.lights.append(LightSource(364, 228, "amber_md", flicker=0.07, phase=3.1))

    arena.player_spawn = (212, 174)
    # Every Dead Bayou spawn point sits out in murky swamp water so zombies & gators emerge from the lagoons!
    arena.spawn_points = [
        (78, 72), (118, 60),             # Top-left lagoon
        (316, 56), (322, 92),            # Top-center rowboat lagoon
        (72, 294), (118, 304),           # Bottom-left lagoon
        (318, 294), (326, 314),          # Bottom-center lagoon
        (408, 304), (492, 302),          # South shack lagoon
        (574, 152), (574, 208),          # Far-right deep swamp edge
        (572, 86), (572, 286),           # Right lagoon corners
        (26, 152), (26, 208),            # Far-left deep swamp edge
    ]


# ---------------------------------------------------------------------------
# 4. SMELTERY
# ---------------------------------------------------------------------------

def _build_smeltery(arena: Arena, assets: AssetBank, rng: random.Random) -> None:
    g = arena.ground
    g.fill((64, 62, 62))
    # Riveted iron concrete floor tiles
    for ty in range(0, WORLD_H, 24):
        for tx in range(0, WORLD_W, 24):
            d = rng.randint(-6, 6)
            pygame.draw.rect(g, (74 + d, 72 + d, 70 + d), (tx, ty, 24, 24))
            pygame.draw.rect(g, (48, 46, 48), (tx, ty, 24, 24), 1)
            if (tx + ty) % 48 == 0:
                g.set_at((tx + 3, ty + 3), (96, 94, 96))
                g.set_at((tx + 20, ty + 20), (96, 94, 96))

    # Central elevated riveted steel plates alternating with lava-lit dark iron grates!
    center = pygame.Rect(140, 88, 304, 184)
    _cast_shadow_strip(g, center.x, center.bottom, center.w, 6, 125)
    for ty in range(center.y, center.bottom, 24):
        for tx in range(center.x, center.right, 24):
            w_t = min(24, center.right - tx)
            h_t = min(24, center.bottom - ty)
            if ((tx // 24) + (ty // 24)) % 3 == 0:
                # Iron grate with warm molten orange glow peeking underneath!
                pygame.draw.rect(g, (168, 56, 16), (tx, ty, w_t, h_t))
                pygame.draw.rect(g, (238, 128, 34), (tx + 4, ty + 4, max(2, w_t - 8), max(2, h_t - 8)))
                for gx in range(tx + 2, tx + w_t - 1, 5):
                    pygame.draw.rect(g, (44, 42, 46), (gx, ty, 3, h_t))
                for gy in range(ty + 2, ty + h_t - 1, 6):
                    pygame.draw.line(g, (36, 34, 38), (tx, gy), (tx + w_t, gy), 1)
            else:
                d = rng.randint(-6, 6)
                pygame.draw.rect(g, (88 + d, 84 + d, 84 + d), (tx, ty, w_t, h_t))
                pygame.draw.rect(g, (52, 48, 50), (tx, ty, w_t, h_t), 1)
                g.set_at((tx + 3, ty + 3), (124, 118, 118))
                g.set_at((tx + w_t - 4, ty + 3), (124, 118, 118))
    _hazard_stripes(g, pygame.Rect(center.x - 6, center.y - 6, center.w + 12, 8), horiz=True)
    _hazard_stripes(g, pygame.Rect(center.x - 6, center.bottom - 2, center.w + 12, 8), horiz=True)
    _hazard_stripes(g, pygame.Rect(center.x - 6, center.y, 8, center.h), horiz=False)
    _hazard_stripes(g, pygame.Rect(center.right - 2, center.y, 8, center.h), horiz=False)

    # Stacked steel I-beams & hazard-striped bollards as cover!
    for bx, by in ((164, 118), (412, 118), (164, 244)):
        pygame.draw.rect(g, OUTLINE, (bx - 4, by - 4, 9, 12))
        pygame.draw.rect(g, (232, 192, 48), (bx - 3, by - 3, 7, 10))
        pygame.draw.rect(g, (36, 36, 40), (bx - 3, by, 7, 3))
    pygame.draw.rect(g, OUTLINE, (192, 136, 34, 10))
    pygame.draw.rect(g, (112, 118, 128), (193, 137, 32, 8))
    pygame.draw.line(g, (164, 172, 184), (194, 138), (222, 138), 1)
    _cast_shadow_strip(g, 192, 146, 34, 4, 105)

    # Dark riveted iron grates
    for gx, gy, gw, gh in ((238, 12, 84, 72), (238, 276, 84, 72), (26, 134, 108, 86)):
        pygame.draw.rect(g, (36, 36, 40), (gx, gy, gw, gh))
        for lx in range(gx + 4, gx + gw - 2, 8):
            pygame.draw.rect(g, (72, 72, 78), (lx, gy + 2, 4, gh - 4))
        pygame.draw.rect(g, OUTLINE, (gx, gy, gw, gh), 2)

    # Molten orange lava channels (hazard zones!)
    lavas = [
        pygame.Rect(326, 48, 22, 62),
        pygame.Rect(326, 92, 162, 18),
        pygame.Rect(468, 92, 20, 152),
        pygame.Rect(0, 266, 168, 20),
        pygame.Rect(468, 226, 140, 18),
    ]
    for lr in lavas:
        pygame.draw.rect(g, OUTLINE, lr.inflate(4, 4))
        pygame.draw.rect(g, (214, 76, 18), lr)
        inner = lr.inflate(-6, -6)
        if inner.w > 2 and inner.h > 2:
            pygame.draw.rect(g, (255, 164, 38), inner)
        core = lr.inflate(-10, -10)
        if core.w > 2 and core.h > 2:
            pygame.draw.rect(g, (255, 228, 108), core)
        arena.hazards.append(HazardZone(lr, "lava", dps=16.0, slow=0.82))
        arena.lights.append(LightSource(lr.centerx, lr.centery, "lava_md", flicker=0.12, phase=rng.uniform(0, 6.2)))

    _draw_cracks(g, rng, 28, (30, 28, 30), (92, 86, 86))

    # Top heavy steel wall, roaring arched blast furnaces & hanging chains
    pygame.draw.rect(g, (52, 48, 50), (0, 0, WORLD_W, 38))
    for rx in range(8, WORLD_W, 24):
        pygame.draw.line(g, (38, 34, 38), (rx, 2), (rx, 36), 1)
        pygame.draw.rect(g, (86, 80, 82), (rx + 4, 6, 2, 2))
        pygame.draw.rect(g, (86, 80, 82), (rx + 4, 30, 2, 2))
    # Two roaring arched foundry openings built right into the back wall
    for fx in (198, 366):
        pygame.draw.rect(g, (34, 30, 32), (fx, 6, 46, 32))
        pygame.draw.circle(g, (34, 30, 32), (fx + 23, 18), 23)
        pygame.draw.rect(g, (214, 78, 20), (fx + 6, 16, 34, 22))
        pygame.draw.circle(g, (214, 78, 20), (fx + 23, 20), 17)
        pygame.draw.rect(g, (255, 168, 44), (fx + 11, 20, 24, 18))
        pygame.draw.rect(g, (255, 228, 122), (fx + 15, 24, 16, 14))
        for bx in range(fx + 9, fx + 38, 7):
            pygame.draw.line(g, (44, 38, 38), (bx, 12), (bx, 38), 2)
        arena.lights.append(LightSource(fx + 23, 44, "orange_lg", flicker=0.14, phase=rng.uniform(0, 6.2)))
    # Hanging iron chains along the top wall
    for cx in (148, 276, 322, 442):
        clen = rng.randint(18, 28)
        for cy in range(2, clen, 5):
            pygame.draw.ellipse(g, (28, 26, 30), (cx - 2, cy, 5, 6), 1)
            pygame.draw.ellipse(g, (118, 114, 120), (cx - 1, cy, 3, 5), 1)
    pygame.draw.rect(g, OUTLINE, (0, 0, WORLD_W, 38), 2)
    _cast_shadow_strip(g, 0, 38, WORLD_W, h=6, alpha=125)
    arena.obstacles.append(pygame.Rect(0, 0, WORLD_W, 34))

    _add_prop(arena, assets, "furnace", 52, 28, collide=True, pad_top=10)
    _add_prop(arena, assets, "furnace", 482, 28, collide=True, pad_top=10)
    _add_prop(arena, assets, "pallet", 24, 96, collide=True)
    _add_prop(arena, assets, "pallet", 104, 52, collide=True)
    _add_prop(arena, assets, "pallet", 524, 284, collide=True)
    arena.fire_points.extend([(71, 52), (501, 52)])
    arena.lights.append(LightSource(71, 56, "orange_lg", flicker=0.11, phase=0.5))
    arena.lights.append(LightSource(501, 56, "orange_lg", flicker=0.13, phase=2.1))

    # Red explosive gas canisters (chain-detonate!)
    arena.barrels.extend([
        ExplosiveBarrel(354, 152),
        ExplosiveBarrel(372, 166),
        ExplosiveBarrel(198, 212),
        ExplosiveBarrel(432, 186),
        ExplosiveBarrel(522, 158),
    ])

    arena.player_spawn = (232, 174)
    arena.spawn_points = [
        (36, 172), (576, 148), (576, 198), (576, 278),
        (282, 54), (282, WORLD_H - 28), (398, WORLD_H - 28),
        (194, WORLD_H - 28), (546, 98), (112, 232),
    ]


# ---------------------------------------------------------------------------
# 5. FROST BASE
# ---------------------------------------------------------------------------

def _build_frost(arena: Arena, assets: AssetBank, rng: random.Random) -> None:
    g = arena.ground
    # Crisp snow courtyard
    g.fill((176, 190, 208))
    for _ in range(1500):
        px = rng.randint(0, WORLD_W - 1)
        py = rng.randint(0, WORLD_H - 1)
        c = rng.choice(((198, 210, 224), (156, 172, 194), (218, 226, 236)))
        g.set_at((px, py), c)

    # Curved snowmobile / truck tire tracks in snow
    pygame.draw.arc(g, (132, 148, 172), (34, -20, 260, 220), 3.4, 5.4, 4)
    pygame.draw.arc(g, (132, 148, 172), (46, -12, 260, 220), 3.4, 5.4, 4)
    pygame.draw.line(g, (138, 152, 174), (218, 340), (294, 152), 5)
    pygame.draw.line(g, (138, 152, 174), (234, 344), (310, 156), 5)

    # Corrugated metal Arctic huts along top edge with icicles
    for hx, hw in ((0, 118), (228, 186)):
        pygame.draw.rect(g, (108, 118, 128), (hx, 0, hw, 56))
        for cx in range(hx, hx + hw, 10):
            pygame.draw.line(g, (78, 88, 98), (cx, 0), (cx, 56), 1)
        # Snow roof cap & icicles
        pygame.draw.rect(g, (222, 232, 242), (hx, 0, hw, 16))
        for ix in range(hx + 8, hx + hw - 4, 12):
            pygame.draw.polygon(g, (186, 228, 248), [(ix, 16), (ix + 4, 16), (ix + 2, 24)])
        # Door & warm amber porch light
        pygame.draw.rect(g, (74, 82, 92), (hx + hw // 2 - 12, 26, 24, 28))
        pygame.draw.rect(g, (255, 206, 108), (hx + hw // 2 - 4, 19, 8, 4))
        pygame.draw.rect(g, OUTLINE, (hx, 0, hw, 56), 2)
        _cast_shadow_strip(g, hx, 56, hw, h=6, alpha=105)
        arena.obstacles.append(pygame.Rect(hx, 0, hw, 54))
        arena.lights.append(LightSource(hx + hw // 2, 34, "amber_md", flicker=0.05, phase=rng.uniform(0, 6)))

    # Chain-link perimeter fencing linking the huts & right edge
    for fx0, fx1 in ((118, 228), (414, 540)):
        pygame.draw.line(g, (148, 160, 174), (fx0, 22), (fx1, 22), 2)
        pygame.draw.line(g, (112, 124, 138), (fx0, 44), (fx1, 44), 1)
        for mx in range(fx0, fx1, 8):
            pygame.draw.line(g, (132, 146, 162), (mx, 22), (min(fx1, mx + 8), 44), 1)
            pygame.draw.line(g, (132, 146, 162), (min(fx1, mx + 8), 22), (mx, 44), 1)
        for px in range(fx0, fx1 + 1, 28):
            pygame.draw.rect(g, (78, 88, 98), (px - 1, 18, 3, 28))
        _cast_shadow_strip(g, fx0, 44, fx1 - fx0, h=4, alpha=70)

    # Radar platform on right edge
    plat = pygame.Rect(508, 82, 96, 86)
    pygame.draw.rect(g, (92, 104, 116), plat)
    pygame.draw.rect(g, OUTLINE, plat, 2)
    _cast_shadow_strip(g, plat.x, plat.bottom, plat.w, h=5, alpha=95)
    _add_prop(arena, assets, "radar_dish", 536, 98, collide=True, pad_top=12)

    # Cargo containers, snowmobiles, barbed wire, burning oil barrel!
    _add_prop(arena, assets, "cargo_red", 18, 232, collide=True, pad_top=6)
    _add_prop(arena, assets, "cargo_blue", 514, 228, collide=True, pad_top=6)
    _add_prop(arena, assets, "snowmobile", 128, 74, collide=True)
    _add_prop(arena, assets, "barbed_wire", 112, 204, collide=True)
    _add_prop(arena, assets, "barbed_wire", 242, 86, collide=True)
    _add_prop(arena, assets, "burning_barrel", 174, 134, collide=True, pad_x=2, pad_top=10)
    arena.fire_points.append((181, 138))
    arena.lights.append(LightSource(181, 138, "orange_lg", flicker=0.14, phase=0.2))

    # Organic multi-lobe / dithered wind-swept snow banks (no smooth ovals!)
    def _draw_snowbank(cx: int, cy: int, rx: int, ry: int, seed_n: int) -> None:
        srng = random.Random(seed_n)
        pts = []
        for i in range(12):
            a = i * math.tau / 12.0
            m = srng.uniform(0.72, 1.18)
            pts.append((int(cx + math.cos(a) * rx * m), int(cy + math.sin(a) * ry * m)))
        shadow_pts = [(px + 2, py + 3) for px, py in pts]
        pygame.draw.polygon(g, (118, 138, 168), shadow_pts)
        pygame.draw.polygon(g, (194, 208, 224), pts)
        # Wind-swept bright top ridge
        ridge = [(int(cx + (px - cx) * 0.72), int(cy - 2 + (py - cy) * 0.48)) for px, py in pts if py <= cy + ry // 4]
        if len(ridge) >= 3:
            pygame.draw.polygon(g, (220, 232, 242), ridge)
        # Dithered outer snow-edge pixels so banks blend naturally into courtyard
        for _ in range(34):
            px, py = srng.choice(pts)
            ox, oy = srng.randint(-5, 5), srng.randint(-3, 3)
            gx, gy = px + ox, py + oy
            if 0 <= gx < WORLD_W and 0 <= gy < WORLD_H and (gx + gy) % 2 == 0:
                g.set_at((gx, gy), srng.choice(((208, 220, 234), (164, 180, 200))))

    for b_idx, (sx, sy, rx, ry) in enumerate((
        (308, 108, 42, 12), (216, 230, 48, 13), (434, 216, 46, 11), (382, 136, 36, 9), (98, 162, 34, 10)
    )):
        _draw_snowbank(sx, sy, rx, ry, 750 + b_idx)
    for _ in range(28):
        wx = rng.randint(24, WORLD_W - 64)
        wy = rng.randint(60, WORLD_H - 28)
        wlen = rng.randint(14, 34)
        pygame.draw.line(g, (226, 236, 246), (wx, wy), (wx + wlen, wy + rng.randint(-1, 2)), 1)

    # Extra cover props (crates / snow-dusted barricades) breaking up empty snowfield
    _add_prop(arena, assets, "wood_crate", 316, 114, collide=True)
    _add_prop(arena, assets, "wood_crate", 398, 238, collide=True)
    _add_prop(arena, assets, "barbed_wire", 362, 188, collide=True)

    # Explosive red drums for fun frost-base blasts
    arena.barrels.append(ExplosiveBarrel(148, 266))
    arena.barrels.append(ExplosiveBarrel(438, 178))

    # Jagged polygonal / multi-lobe frozen ice sheets (pale-cyan rim + dithered snow edge + fractures!)
    def _draw_ice_sheet(cx: int, cy: int, rx: int, ry: int, seed_n: int) -> None:
        irng = random.Random(seed_n)
        pts = []
        for i in range(11):
            a = i * math.tau / 11.0
            rad_mul = irng.uniform(0.76, 1.14)
            pts.append((int(cx + math.cos(a) * rx * rad_mul), int(cy + math.sin(a) * ry * rad_mul)))
        # Dithered snow lip
        for px, py in pts:
            pygame.draw.circle(g, (214, 228, 240), (px, py), 4)
        pygame.draw.polygon(g, (108, 152, 188), pts)
        inner = [(int(cx + (px - cx) * 0.84), int(cy + (py - cy) * 0.84)) for px, py in pts]
        pygame.draw.polygon(g, (138, 188, 222), inner)
        pygame.draw.polygon(g, (210, 240, 255), pts, 1)
        # Fractured shine lines & dither speckles
        pygame.draw.line(g, (230, 246, 255), (cx - rx // 2, cy - ry // 3), (cx + rx // 4, cy + ry // 2), 1)
        pygame.draw.line(g, (230, 246, 255), (cx - rx // 6, cy + ry // 5), (cx + rx // 2, cy - ry // 4), 1)
        pygame.draw.line(g, (88, 128, 162), (cx - rx // 3, cy + ry // 4), (cx + rx // 5, cy - ry // 3), 1)
        for _ in range(20):
            dx = cx + irng.randint(-rx // 2, rx // 2)
            dy = cy + irng.randint(-ry // 2, ry // 2)
            if (dx + dy) % 2 == 0:
                g.set_at((dx, dy), (192, 224, 246))

    _draw_ice_sheet(368, 166, 30, 17, 701)
    _draw_ice_sheet(294, 260, 26, 15, 702)
    arena.ice_zones.extend([
        pygame.Rect(338, 149, 60, 34),
        pygame.Rect(268, 245, 52, 30),
    ])

    arena.player_spawn = (224, 178)
    arena.spawn_points = [
        (38, 134), (38, 192), (574, 186), (574, 294),
        (178, 324), (312, 324), (446, 324),
        (456, 72), (174, 62), (484, 128),
    ]


# ---------------------------------------------------------------------------
# 6. DEAD CARNIVAL
# ---------------------------------------------------------------------------

def _build_carnival(arena: Arena, assets: AssetBank, rng: random.Random) -> None:
    g = arena.ground
    # Faded striped red-and-cream carnival midway asphalt
    stripe_w = 24
    for sx in range(0, WORLD_W, stripe_w):
        col = (146, 78, 72) if (sx // stripe_w) % 2 == 0 else (164, 138, 114)
        pygame.draw.rect(g, col, (sx, 0, stripe_w, WORLD_H))
    # Grime & asphalt wear over stripes
    for _ in range(1800):
        px = rng.randint(0, WORLD_W - 1)
        py = rng.randint(0, WORLD_H - 1)
        d = rng.randint(-14, 10)
        base = g.get_at((px, py))
        g.set_at((px, py), (max(0, min(255, base[0] + d)), max(0, min(255, base[1] + d)), max(0, min(255, base[2] + d))))

    _draw_cracks(g, rng, 24, (48, 36, 36), (176, 148, 128))
    _draw_pothole(g, 256, 224, 15, 8)

    # Littered colorful carnival confetti
    conf_cols = ((232, 68, 72), (248, 206, 68), (78, 168, 232), (112, 218, 128), (242, 236, 222))
    for _ in range(95):
        cx = rng.randint(24, WORLD_W - 24)
        cy = rng.randint(52, WORLD_H - 24)
        pygame.draw.rect(g, rng.choice(conf_cols), (cx, cy, 3, 2))

    # Torn red-and-cream circus tent corners
    def draw_tent(tx: int, ty: int, rad: int) -> None:
        segs = 10
        for i in range(segs):
            a0 = i * math.tau / segs
            a1 = (i + 1) * math.tau / segs
            p1 = (tx + math.cos(a0) * rad, ty + math.sin(a0) * rad)
            p2 = (tx + math.cos(a1) * rad, ty + math.sin(a1) * rad)
            col = (168, 46, 42) if i % 2 == 0 else (228, 214, 182)
            pygame.draw.polygon(g, col, [(tx, ty), p1, p2])
            pygame.draw.line(g, OUTLINE, (tx, ty), p1, 1)
        pygame.draw.circle(g, OUTLINE, (tx, ty), rad, 2)
        pygame.draw.circle(g, (238, 198, 72), (tx, ty), 5)

    draw_tent(38, 28, 66)
    _cast_shadow_strip(g, 0, 82, 92, h=6, alpha=105)
    arena.obstacles.append(pygame.Rect(0, 0, 92, 82))
    draw_tent(WORLD_W - 44, WORLD_H - 24, 62)
    arena.obstacles.append(pygame.Rect(WORLD_W - 96, WORLD_H - 74, 96, 74))

    # Carnival game booths & prize stall along top edge
    for b_idx, bx in enumerate((322, 424)):
        pygame.draw.rect(g, (112, 76, 48), (bx, 0, 84, 52))
        if b_idx == 0:
            _draw_awning(g, bx, 0, 84, 16, (176, 52, 46), (236, 222, 186))
            pygame.draw.rect(g, (44, 34, 36), (bx + 8, 18, 68, 22))
            # Hanging stuffed prize silhouettes inside the prize stall
            for px, pcol in ((bx + 18, (238, 108, 148)), (bx + 36, (108, 208, 232)), (bx + 54, (244, 202, 78))):
                pygame.draw.rect(g, pcol, (px, 22, 9, 10))
                pygame.draw.circle(g, pcol, (px + 4, 21), 4)
            _stamp_sign_text(g, "PRIZES", bx + 20, 42, (255, 224, 118))
        else:
            _draw_awning(g, bx, 0, 84, 16, (44, 128, 162), (236, 222, 186))
            pygame.draw.rect(g, (44, 34, 36), (bx + 8, 18, 68, 22))
            # Ring-toss bottles
            for px in range(bx + 18, bx + 68, 12):
                pygame.draw.rect(g, (186, 232, 152), (px, 28, 4, 10))
            _stamp_sign_text(g, "GAMES", bx + 22, 42, (124, 242, 255))
        pygame.draw.rect(g, OUTLINE, (bx, 0, 84, 52), 2)
        _cast_shadow_strip(g, bx, 52, 84, h=6, alpha=110)
        arena.obstacles.append(pygame.Rect(bx, 0, 84, 48))

    # Snaking ground power cables across midway asphalt
    for c_pts in (
        [(108, 68), (138, 92), (176, 86), (222, 108), (274, 96)],
        [(308, 70), (336, 98), (382, 118), (446, 108)],
        [(148, WORLD_H - 96), (178, WORLD_H - 86), (218, WORLD_H - 92), (262, WORLD_H - 72)],
    ):
        pygame.draw.lines(g, OUTLINE, False, c_pts, 4)
        pygame.draw.lines(g, (48, 52, 62), False, c_pts, 2)
        pygame.draw.lines(g, (238, 188, 62), False, c_pts[:2], 1)

    # Bumper-car rink corner at bottom-left (checkered metal floor + pink/cyan neon trim + visible cars!)
    rink = pygame.Rect(0, WORLD_H - 108, 152, 108)
    pygame.draw.rect(g, (44, 48, 58), rink)
    tile = 16
    for ty in range(rink.y, rink.bottom, tile):
        for tx in range(rink.x, rink.right, tile):
            alt = ((tx // tile) + (ty // tile)) % 2 == 0
            c = (74, 80, 94) if alt else (52, 56, 68)
            pygame.draw.rect(g, c, (tx, ty, min(tile, rink.right - tx), min(tile, rink.bottom - ty)))
            if alt:
                pygame.draw.line(g, (92, 98, 114), (tx + 2, ty + 2), (tx + tile - 4, ty + 2), 1)
    # Brushed steel bumper curb + glowing pink & cyan neon trim visible in the gameplay frame
    pygame.draw.rect(g, (132, 138, 152), rink, 5)
    pygame.draw.rect(g, (255, 86, 182), (rink.x + 2, rink.y + 2, rink.w - 4, rink.h - 4), 2)
    pygame.draw.rect(g, (76, 232, 255), (rink.x + 6, rink.y + 6, rink.w - 12, rink.h - 12), 1)
    pygame.draw.rect(g, OUTLINE, rink, 1)
    arena.obstacles.append(pygame.Rect(0, WORLD_H - 108, 146, 108))
    arena.lights.append(LightSource(76, WORLD_H - 54, "cyan_lg", flicker=0.06, phase=1.4))
    arena.lights.append(LightSource(134, WORLD_H - 86, "amber_md", flicker=0.09, phase=0.2))

    # Carnival props
    _add_prop(arena, assets, "ticket_booth", 132, 56, collide=True, pad_top=10)
    _add_prop(arena, assets, "ticket_booth", 514, 72, collide=True, pad_top=10)
    _add_prop(arena, assets, "popcorn_cart", 162, 118, collide=True, pad_top=6)
    _add_prop(arena, assets, "popcorn_cart", 184, 242, collide=True, pad_top=6)
    _add_prop(arena, assets, "bumper_blue", 22, WORLD_H - 90, collide=False)
    _add_prop(arena, assets, "bumper_red", 88, WORLD_H - 76, collide=False)
    _add_prop(arena, assets, "bumper_gold", 48, WORLD_H - 48, collide=False)
    _add_prop(arena, assets, "barricade", 412, 152, collide=True)
    _add_prop(arena, assets, "string_pole", 104, 62, collide=False)
    _add_prop(arena, assets, "string_pole", 304, 62, collide=False)
    _add_prop(arena, assets, "string_pole", 512, 56, collide=False)

    # Shootable Midway Circus Cannon (fires heavy iron cannonball across arena!)
    _add_prop(arena, assets, "circus_cannon", 122, 162, collide=True, pad_x=3, pad_top=6)
    arena.circus_cannons.append(CircusCannon(140, 176, 1.0, 0.0))

    # Overhead warm glowing string lights
    arena.string_lights = [
        ((108, 64), (308, 64)),
        ((308, 64), (516, 58)),
    ]
    for lx in (152, 224, 296, 368, 444, 512):
        arena.lights.append(LightSource(lx, 68, "bulb_sm", flicker=0.05, phase=rng.uniform(0, 6.2)))

    arena.barrels.append(ExplosiveBarrel(354, 198))
    arena.barrels.append(ExplosiveBarrel(472, 214))

    arena.player_spawn = (224, 178)
    arena.spawn_points = [
        (28, 146), (28, 206), (234, 34), (272, 34),
        (574, 148), (574, 214), (256, WORLD_H - 26),
        (348, WORLD_H - 26), (446, WORLD_H - 26),
    ]


# ---------------------------------------------------------------------------
# 7. DUST CANYON (Desert Western Ghost Town)
# ---------------------------------------------------------------------------

def _build_canyon(arena: Arena, assets: AssetBank, rng: random.Random) -> None:
    g = arena.ground
    # Warm sunlit terracotta / ochre desert floor
    g.fill((174, 118, 74))
    for _ in range(2200):
        px = rng.randint(0, WORLD_W - 1)
        py = rng.randint(0, WORLD_H - 1)
        c = rng.choice(((192, 136, 88), (154, 102, 62), (184, 126, 78), (138, 88, 54)))
        g.set_at((px, py), c)

    # Irregular multi-lobe sun-baked clay/gravel patches with scattered edge pebbles (no plain ovals!)
    for p_idx in range(14):
        cx = rng.randint(108, WORLD_W - 44)
        cy = rng.randint(58, WORLD_H - 36)
        rx = rng.randint(14, 30)
        ry = rng.randint(7, 15)
        pts = []
        for i in range(10):
            a = i * math.tau / 10.0
            m = rng.uniform(0.68, 1.24)
            pts.append((int(cx + math.cos(a) * rx * m), int(cy + math.sin(a) * ry * m)))
        pcol = rng.choice(((154, 100, 60), (188, 132, 84), (140, 88, 52)))
        edge_col = (max(0, pcol[0] - 18), max(0, pcol[1] - 14), max(0, pcol[2] - 10))
        pygame.draw.polygon(g, edge_col, [(px + 1, py + 1) for px, py in pts])
        pygame.draw.polygon(g, pcol, pts)
        # Pixel-dither blend + small pebbles scattered along patch rim
        for _ in range(18):
            px, py = rng.choice(pts)
            gx, gy = px + rng.randint(-4, 4), py + rng.randint(-3, 3)
            if 0 <= gx < WORLD_W and 0 <= gy < WORLD_H:
                if rng.random() < 0.35:
                    pygame.draw.rect(g, (116, 70, 42), (gx, gy, 2, 2))
                elif (gx + gy) % 2 == 0:
                    g.set_at((gx, gy), pcol)

    # Broken dusty two-tone tire ruts with scattered pebbles (soft, natural!)
    def _draw_dust_rut(p0: tuple[int, int], p1: tuple[int, int]) -> None:
        dist = max(1, int(math.hypot(p1[0] - p0[0], p1[1] - p0[1])))
        steps = dist // 5
        for i in range(steps):
            if rng.random() < 0.24:
                continue  # organic gaps in dusty ruts
            t0 = i / max(1, steps)
            t1 = min(1.0, (i + 0.85) / max(1, steps))
            ax = int(p0[0] + (p1[0] - p0[0]) * t0 + rng.randint(-1, 1))
            ay = int(p0[1] + (p1[1] - p0[1]) * t0 + rng.randint(-1, 1))
            bx = int(p0[0] + (p1[0] - p0[0]) * t1)
            by = int(p0[1] + (p1[1] - p0[1]) * t1)
            pygame.draw.line(g, (138, 88, 52), (ax, ay), (bx, by), 3)
            pygame.draw.line(g, (192, 140, 92), (ax, ay + 2), (bx, by + 2), 1)
            if rng.random() < 0.35:
                g.set_at((ax + rng.randint(-3, 3), ay + rng.randint(-3, 3)), (116, 72, 42))

    _draw_dust_rut((118, 224), (356, 206))
    _draw_dust_rut((122, 238), (360, 220))
    _draw_dust_rut((196, 234), (492, 152))
    _draw_dust_rut((204, 248), (500, 166))
    _draw_cracks(g, rng, 34, (96, 60, 36), (206, 148, 102))

    # Red-rock pebble clusters & desert grass tufts
    for _ in range(18):
        cx = rng.randint(104, WORLD_W - 32)
        cy = rng.randint(58, WORLD_H - 28)
        for _ in range(rng.randint(2, 4)):
            ox, oy = rng.randint(-6, 6), rng.randint(-4, 4)
            col = rng.choice(((126, 68, 42), (146, 82, 52), (108, 58, 38)))
            pygame.draw.rect(g, col, (cx + ox, cy + oy, rng.randint(2, 4), rng.randint(2, 3)))
    for _ in range(44):
        tx = rng.randint(96, WORLD_W - 24)
        ty = rng.randint(52, WORLD_H - 24)
        if rng.random() < 0.45:
            pygame.draw.rect(g, (132, 86, 54), (tx, ty, rng.randint(2, 3), 2))
        else:
            pygame.draw.line(g, (108, 116, 62), (tx, ty), (tx - 3, ty - 4), 1)
            pygame.draw.line(g, (108, 116, 62), (tx, ty), (tx + 3, ty - 4), 1)

    # Stratified red-rock canyon cliffs along top-right & right edge
    cliffs = [
        (332, 0, WORLD_W - 332, 58),
        (556, 0, WORLD_W - 556, 138),
        (492, WORLD_H - 54, WORLD_W - 492, 54),
    ]
    for cx, cy, cw, ch in cliffs:
        pygame.draw.rect(g, (148, 72, 44), (cx, cy, cw, ch))
        for sy in range(cy, cy + ch, 12):
            band = (182, 98, 60) if (sy // 12) % 2 == 0 else (126, 58, 36)
            pygame.draw.rect(g, band, (cx + 2, sy, cw - 4, 8))
        pygame.draw.rect(g, OUTLINE, (cx, cy, cw, ch), 2)
        _cast_shadow_strip(g, cx, cy + ch, cw, h=6, alpha=110)
        arena.obstacles.append(pygame.Rect(cx, cy, cw, ch))

    # Wooden western saloon porch along left edge
    saloon = pygame.Rect(0, 26, 98, 148)
    pygame.draw.rect(g, (106, 72, 44), saloon)
    for py in range(saloon.y, saloon.bottom, 10):
        pygame.draw.line(g, (68, 44, 28), (saloon.x, py), (saloon.right, py), 1)
    # Swinging doors & porch roof overhang
    pygame.draw.rect(g, (76, 48, 30), (6, 86, 18, 34))
    pygame.draw.rect(g, (132, 92, 58), (0, 26, 72, 148))
    # Weathered wooden SALOON sign mounted above overhang edge
    pygame.draw.rect(g, (58, 38, 24), (10, 42, 52, 14))
    pygame.draw.rect(g, (176, 134, 84), (10, 42, 52, 14), 1)
    _stamp_sign_text(g, "SALOON", 15, 46, (252, 224, 138))
    # Cast drop shadow beneath saloon overhang & bottom porch deck
    _cast_shadow_strip(g, 0, 174, 98, h=6, alpha=115)
    _cast_shadow_strip(g, 72, 26, 6, h=148, alpha=95)
    pygame.draw.rect(g, OUTLINE, (0, 26, 72, 148), 2)
    pygame.draw.rect(g, OUTLINE, saloon, 2)
    # Wooden hitching rail along the right edge of the saloon porch
    for ry in (52, 102):
        pygame.draw.rect(g, OUTLINE, (104, ry, 5, 36))
        pygame.draw.rect(g, (124, 86, 54), (105, ry + 1, 3, 34))
        for py in (ry, ry + 31):
            pygame.draw.rect(g, (88, 58, 34), (103, py, 7, 5))
    # Hanging amber saloon porch lantern
    pygame.draw.circle(g, (255, 206, 102), (82, 62), 4)
    arena.lights.append(LightSource(84, 66, "amber_md", flicker=0.08, phase=0.4))
    arena.obstacles.append(pygame.Rect(0, 26, 76, 148))

    # Wooden corner shack edge at bottom-left
    shack = pygame.Rect(0, WORLD_H - 64, 118, 64)
    pygame.draw.rect(g, (98, 72, 50), shack)
    pygame.draw.rect(g, (124, 94, 64), (4, shack.y + 4, shack.w - 8, 22))
    pygame.draw.rect(g, OUTLINE, shack, 2)
    arena.obstacles.append(shack)

    # Barbed-wire ranch fences
    for fx0, fy0, fx1, fy1 in ((128, 268, 232, 248), (464, 186, 566, 204), (186, 46, 294, 34)):
        pygame.draw.line(g, (66, 48, 34), (fx0, fy0), (fx1, fy1), 2)
        pygame.draw.line(g, (132, 134, 142), (fx0, fy0 - 4), (fx1, fy1 - 4), 1)
        for px in range(min(fx0, fx1), max(fx0, fx1) + 1, 26):
            t = (px - fx0) / max(1, (fx1 - fx0))
            py = int(fy0 + (fy1 - fy0) * t)
            pygame.draw.rect(g, OUTLINE, (px - 2, py - 8, 5, 11))
            pygame.draw.rect(g, (118, 84, 54), (px - 1, py - 7, 3, 9))

    # Iconic desert props
    _add_prop(arena, assets, "canyon_pickup", 156, 62, collide=True, pad_top=10)
    _add_prop(arena, assets, "water_trough", 104, 128, collide=True, pad_top=4)
    _add_prop(arena, assets, "wood_barrel", 100, 152, collide=True, pad_x=1, pad_top=4)
    _add_prop(arena, assets, "cactus", 364, 72, collide=True, pad_x=6, pad_top=16)
    _add_prop(arena, assets, "cactus", 514, 108, collide=True, pad_x=6, pad_top=16)
    _add_prop(arena, assets, "tumbleweed", 292, 276, collide=False)
    _add_prop(arena, assets, "tumbleweed", 446, 98, collide=False)
    _add_prop(arena, assets, "barricade", 322, 178, collide=True)

    # Explosive red canisters tucked near canyon ambush!
    arena.barrels.append(ExplosiveBarrel(268, 122))
    arena.barrels.append(ExplosiveBarrel(434, 212))

    # Warm desert sunlight pool
    arena.lights.append(LightSource(260, 176, "orange_lg", flicker=0.0, phase=0.0))

    arena.player_spawn = (196, 176)
    arena.spawn_points = [
        (566, 158), (566, 224), (566, 276),
        (264, 34), (312, 34), (446, 72),
        (252, WORLD_H - 26), (368, WORLD_H - 26), (458, WORLD_H - 26),
        (146, 224),
    ]


# ---------------------------------------------------------------------------
# 8. SUBWAY (Flooded Underground Metro Station + Live Third Rail!)
# ---------------------------------------------------------------------------

def _build_subway(arena: Arena, assets: AssetBank, rng: random.Random) -> None:
    g = arena.ground
    # Concrete platform base with ~18% tile variation (chipped corners, grime, drain grates)
    g.fill((98, 104, 114))
    ts = 20
    for ty in range(0, WORLD_H, ts):
        for tx in range(0, WORLD_W, ts):
            d = rng.randint(-8, 8)
            col = (max(0, 108 + d), max(0, 114 + d), max(0, 124 + d))
            pygame.draw.rect(g, col, (tx, ty, ts, ts))
            pygame.draw.rect(g, (74, 78, 88), (tx, ty, ts, ts), 1)
            roll = rng.random()
            if 92 <= ty <= 240 and roll < 0.035:
                # Recessed cast-iron floor drain grate
                pygame.draw.rect(g, (54, 58, 66), (tx + 3, ty + 3, 14, 14))
                for gx in range(tx + 5, tx + 16, 3):
                    pygame.draw.line(g, (28, 32, 38), (gx, ty + 5), (gx, ty + 15), 1)
            elif roll < 0.14:
                # Chipped tile corner
                pygame.draw.polygon(g, (62, 66, 76), [(tx + 1, ty + 1), (tx + 7, ty + 1), (tx + 1, ty + 7)])
            elif roll < 0.20:
                # Dark oil / water-mineral grime blotch
                pygame.draw.ellipse(g, (82, 86, 96), (tx + 4, ty + 5, 11, 8))

    _draw_cracks(g, rng, 28, (46, 50, 58), (138, 144, 156))

    # Snaking insulated floor power cables across platform
    for c_pts in (
        [(18, 108), (52, 126), (94, 120), (146, 138)],
        [(398, 104), (428, 132), (476, 126), (528, 154)],
    ):
        pygame.draw.lines(g, OUTLINE, False, c_pts, 4)
        pygame.draw.lines(g, (44, 48, 56), False, c_pts, 2)
        pygame.draw.lines(g, (72, 188, 212), False, c_pts[1:3], 1)

    # Non-blocking loose newspapers & flattened cardboard boxes on platform
    for _ in range(12):
        nx = rng.randint(24, WORLD_W - 36)
        ny = rng.randint(98, 246)
        if rng.random() < 0.45:
            pygame.draw.rect(g, (138, 108, 72), (nx, ny, 9, 6))
            pygame.draw.line(g, (98, 74, 48), (nx + 4, ny), (nx + 4, ny + 6), 1)
        else:
            pygame.draw.rect(g, (196, 194, 182), (nx, ny, 7, 5))
            pygame.draw.line(g, (124, 122, 114), (nx + 1, ny + 2), (nx + 5, ny + 2), 1)

    # Upper recessed track bed & detailed abandoned graffiti subway train!
    pygame.draw.rect(g, (36, 38, 44), (0, 0, WORLD_W, 88))
    for car_x, car_w in ((210, 210), (424, 184)):
        car = pygame.Rect(car_x, 12, car_w, 68)
        pygame.draw.rect(g, (124, 130, 140), car)
        # Roof bevel + AC vents & rivet seam
        pygame.draw.rect(g, (168, 174, 184), (car.x + 2, car.y + 2, car.w - 4, 15))
        pygame.draw.line(g, (92, 98, 108), (car.x + 2, car.y + 17), (car.right - 2, car.y + 17), 1)
        for vx in range(car.x + 28, car.right - 40, 62):
            pygame.draw.rect(g, (92, 96, 106), (vx, car.y + 5, 28, 9))
            pygame.draw.rect(g, (54, 58, 66), (vx + 3, car.y + 7, 22, 5))
            for gx in range(vx + 5, vx + 24, 4):
                pygame.draw.line(g, (118, 124, 134), (gx, car.y + 7), (gx, car.y + 11), 1)
        # Lower skirt & weathered rust/grime streaks
        pygame.draw.rect(g, (92, 98, 108), (car.x + 2, car.y + 50, car.w - 4, 16))
        for _ in range(14):
            sx = rng.randint(car.x + 6, car.right - 8)
            slen = rng.randint(10, 28)
            scol = rng.choice(((74, 72, 70), (96, 78, 64), (62, 66, 74)))
            pygame.draw.line(g, scol, (sx, car.y + 18), (sx, car.y + 18 + slen), 1)
        # Broken dark windows with vertical steel dividers & cracked glass shards
        for wx in range(car.x + 14, car.right - 30, 44):
            pygame.draw.rect(g, (52, 58, 66), (wx - 2, car.y + 20, 32, 24))
            pygame.draw.rect(g, (26, 32, 40), (wx, car.y + 22, 28, 20))
            pygame.draw.line(g, (112, 118, 128), (wx + 14, car.y + 22), (wx + 14, car.y + 42), 2)
            pygame.draw.line(g, (148, 174, 188), (wx + 3, car.y + 24), (wx + 11, car.y + 34), 1)
            pygame.draw.line(g, (124, 152, 168), (wx + 18, car.y + 26), (wx + 25, car.y + 38), 1)
        # Recessed double sliding doors with dark frame & rubber seam
        for dx in (car.x + 66, car.x + 146):
            if dx + 28 < car.right:
                pygame.draw.rect(g, (70, 76, 86), (dx - 3, car.y + 16, 34, 52))
                pygame.draw.rect(g, (20, 24, 30), (dx, car.y + 19, 28, 49))
                pygame.draw.line(g, (54, 62, 72), (dx, car.y + 19), (dx, car.y + 68), 1)
                pygame.draw.line(g, (54, 62, 72), (dx + 27, car.y + 19), (dx + 27, car.y + 68), 1)
        # Natural spray-paint graffiti tags (angled overlapping strokes, diagonal wildstyle & paint drips!)
        def _draw_spray_tag(tx: int, ty: int, seed_n: int, cols: tuple[tuple[int, int, int], ...]) -> None:
            trng = random.Random(seed_n)
            # Dark shadow back-splash
            for k in range(4):
                ox = tx + k * 9
                oy = ty + trng.randint(-3, 3)
                ang = trng.uniform(-0.55, 0.55)
                dx = int(math.cos(ang) * trng.randint(8, 13))
                dy = int(math.sin(ang) * trng.randint(5, 9))
                pygame.draw.line(g, OUTLINE, (ox, oy), (ox + dx, oy - dy), 7)
                pygame.draw.line(g, cols[k % len(cols)], (ox, oy), (ox + dx, oy - dy), 4)
                # Diagonal flare slashes & overlapping highlights
                pygame.draw.line(g, cols[(k + 1) % len(cols)], (ox + 2, oy - 3), (ox + dx - 2, oy + 4), 2)
                pygame.draw.line(g, (248, 246, 236), (ox + 1, oy - 1), (ox + dx // 2, oy - dy // 2), 1)
                # Paint drips trickling down lower car skirt
                for _ in range(trng.randint(1, 3)):
                    rx = ox + trng.randint(-1, max(1, abs(dx)))
                    rlen = trng.randint(3, 8)
                    pygame.draw.line(g, cols[k % len(cols)], (rx, oy + 2), (rx, oy + 2 + rlen), 1)
            # Subtle spray mist speckles
            for _ in range(18):
                mx = tx + trng.randint(-4, 42)
                my = ty + trng.randint(-6, 9)
                if 0 <= mx < WORLD_W and 0 <= my < WORLD_H:
                    g.set_at((mx, my), trng.choice(cols))

        _draw_spray_tag(car.x + 14, car.y + 52, car.x + 11, ((56, 198, 224), (242, 132, 42), (222, 68, 128)))
        _draw_spray_tag(car.x + 100, car.y + 53, car.x + 29, ((248, 208, 66), (92, 222, 126), (236, 78, 72)))
        # Extra weathered grime / soot streaks along lower skirt
        for _ in range(10):
            gx = rng.randint(car.x + 4, car.right - 6)
            pygame.draw.line(g, (54, 56, 62), (gx, car.y + 56), (gx + rng.randint(-1, 1), car.y + 66), 1)
        pygame.draw.rect(g, OUTLINE, car, 2)
    _cast_shadow_strip(g, 0, 82, WORLD_W, h=7, alpha=125)
    arena.obstacles.append(pygame.Rect(0, 0, WORLD_W, 82))

    # Yellow bumpy tactile warning strip above the bottom railway tracks
    warn = pygame.Rect(0, 262, WORLD_W, 14)
    pygame.draw.rect(g, (214, 176, 54), warn)
    for bx in range(4, WORLD_W, 8):
        pygame.draw.circle(g, (164, 128, 32), (bx, 267), 2)
        pygame.draw.circle(g, (164, 128, 32), (bx, 272), 2)
    pygame.draw.rect(g, OUTLINE, warn, 1)

    # Recessed gravel railway track bed at bottom with wooden ties & steel rails!
    track = pygame.Rect(0, 276, WORLD_W, WORLD_H - 276)
    pygame.draw.rect(g, (44, 42, 40), track)
    for tx in range(8, WORLD_W, 18):
        pygame.draw.rect(g, (84, 64, 48), (tx, 286, 9, 52))
    pygame.draw.rect(g, (132, 138, 148), (0, 294, WORLD_W, 4))
    pygame.draw.rect(g, (186, 196, 206), (0, 294, WORLD_W, 1))
    pygame.draw.rect(g, (132, 138, 148), (0, 322, WORLD_W, 4))
    pygame.draw.rect(g, (186, 196, 206), (0, 322, WORLD_W, 1))

    # Electrified third-rail hazard strip (animated crackling cyan lightning drawn in main.py!)
    rail_hz = pygame.Rect(0, 292, WORLD_W, 38)
    arena.hazards.append(HazardZone(rail_hz, "shock", dps=14.0, slow=0.72))
    arena.lights.append(LightSource(180, 308, "cyan_lg", flicker=0.22, phase=0.3))
    arena.lights.append(LightSource(420, 308, "cyan_lg", flicker=0.22, phase=2.4))

    # Irregular organic multi-lobe pixel-dithered wet pools (zero geometric ellipses!)
    def _draw_wet_puddle(cx: int, cy: int, rx: int, ry: int, seed_n: int) -> None:
        prng = random.Random(seed_n)
        def _blob(scx: float, scy: float, lrx: float, lry: float, n: int = 10) -> list[tuple[int, int]]:
            pts = []
            for i in range(n):
                a = i * math.tau / n
                m = prng.uniform(0.66, 1.24)
                pts.append((int(scx + math.cos(a) * lrx * m), int(scy + math.sin(a) * lry * m)))
            return pts

        outer = _blob(cx, cy, rx, ry, 14)
        lobe_a = _blob(cx - rx * 0.56, cy + prng.randint(-4, 5), rx * 0.52, ry * 0.62, 9)
        lobe_b = _blob(cx + rx * 0.52, cy + prng.randint(-5, 4), rx * 0.48, ry * 0.58, 9)
        lobe_c = _blob(cx + prng.randint(-8, 8), cy + ry * 0.42, rx * 0.42, ry * 0.46, 8)
        all_polys = (outer, lobe_a, lobe_b, lobe_c)

        # Dark damp wet rim around irregular lobes
        for poly in all_polys:
            rim = [(int(px + (1 if px >= cx else -1)), int(py + (1 if py >= cy else -1))) for px, py in poly]
            pygame.draw.polygon(g, (48, 60, 72), rim)
        # Deep slate water body
        for poly in all_polys:
            pygame.draw.polygon(g, (62, 90, 108), poly)
        # Inner sheen polygon
        inner = [(int(cx + (px - cx) * 0.68), int(cy + (py - cy) * 0.64)) for px, py in outer]
        pygame.draw.polygon(g, (84, 122, 144), inner)
        # Broken cyan overhead fluorescent reflection glints
        for ox, oy, ln in ((-rx // 2, -ry // 3, 12), (-rx // 8, -ry // 3, 8), (rx // 5, -ry // 4, 6), (-rx // 3, ry // 4, 10)):
            pygame.draw.line(g, (146, 218, 238), (cx + ox, cy + oy), (cx + ox + ln, cy + oy), 1)
        pygame.draw.line(g, (186, 244, 255), (cx - rx // 2 + 2, cy - ry // 3 - 1), (cx - rx // 2 + 9, cy - ry // 3 - 1), 1)
        # Pixel-dithered edges & ripple specks
        for poly in all_polys:
            for _ in range(10):
                px, py = prng.choice(poly)
                gx, gy = px + prng.randint(-3, 3), py + prng.randint(-2, 2)
                if 0 <= gx < WORLD_W and 0 <= gy < WORLD_H and (gx + gy) % 2 == 0:
                    g.set_at((gx, gy), prng.choice(((54, 74, 88), (74, 108, 128))))

    _draw_wet_puddle(134, 172, 34, 15, 801)
    _draw_wet_puddle(468, 224, 38, 16, 802)
    _draw_wet_puddle(248, 236, 24, 11, 803)
    arena.water_puddles.extend([
        WaterPuddle(134, 172, 36, 17),
        WaterPuddle(468, 224, 40, 18),
        WaterPuddle(248, 236, 26, 13),
    ])

    # Subway props (turnstiles, vending machine, bench, tipped trash bins, concrete pillars)
    for tx in (64, 86, 108, 130):
        _add_prop(arena, assets, "turnstile", tx, 94, collide=True, pad_x=2, pad_top=6)
    _add_prop(arena, assets, "vending_machine", 28, 162, collide=True, pad_top=8)
    _add_prop(arena, assets, "bench", 84, 198, collide=True, pad_top=6)
    _add_prop(arena, assets, "trash_tipped", 164, 214, collide=False)
    _add_prop(arena, assets, "trash_tipped", 522, 206, collide=False)
    _add_prop(arena, assets, "subway_pillar", 174, 82, collide=True, pad_x=3, pad_top=28)
    _add_prop(arena, assets, "subway_pillar", 408, 82, collide=True, pad_x=3, pad_top=28)

    # Overhead cyan fluorescent lights + warm amber pillar lanterns
    for lx in (96, 290, 488):
        pygame.draw.rect(g, OUTLINE, (lx - 2, 74, 56, 8))
        pygame.draw.rect(g, (176, 248, 255), (lx, 76, 52, 4))
        arena.lights.append(LightSource(lx + 26, 106, "cyan_lg", flicker=0.14, phase=rng.uniform(0, 6.2)))
    arena.lights.append(LightSource(182, 98, "amber_md", flicker=0.06, phase=0.8))
    arena.lights.append(LightSource(416, 98, "amber_md", flicker=0.06, phase=2.3))

    arena.barrels.append(ExplosiveBarrel(324, 178))
    arena.barrels.append(ExplosiveBarrel(498, 152))

    arena.player_spawn = (212, 176)
    arena.spawn_points = [
        (288, 92), (366, 92), (502, 92),      # Out of open train doors!
        (574, 146), (574, 212),               # Right end of platform
        (28, 126),                            # Behind turnstiles
        (182, 318), (344, 318), (478, 318),   # Climbing up from electrified tracks!
    ]


# ---------------------------------------------------------------------------
# Public arena builder & wave planner
# ---------------------------------------------------------------------------

def build_arena(
    biome_id: str,
    assets: AssetBank,
    seed: int | None = None,
    variant: str | None = None,
) -> Arena:
    from level_structures import apply_variant_cover
    from level_templates import LEVEL_TEMPLATES, pick_variant
    from level_validator import validate_arena

    biome = BIOME_BY_ID.get(biome_id, BIOMES[0])
    base_seed = seed if seed is not None else random.randint(1, 99999)
    chosen_var = variant if variant in ("A", "B", "C") else pick_variant(base_seed)

    def _construct(use_seed: int, with_variant: bool) -> Arena:
        from blueprint_arenas import build_blueprint_arena

        rng = random.Random(use_seed)
        ground = pygame.Surface((WORLD_W, WORLD_H))
        decals = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
        ar = Arena(biome=biome, ground=ground, decals=decals, variant=chosen_var)

        used_bp = build_blueprint_arena(biome.id, ar, assets, rng)
        if not used_bp:
            if biome.id == "city":
                _build_city(ar, assets, rng)
            elif biome.id == "biolab":
                _build_biolab(ar, assets, rng)
            elif biome.id == "bayou":
                _build_bayou(ar, assets, rng)
            elif biome.id == "smeltery":
                _build_smeltery(ar, assets, rng)
            elif biome.id == "frost":
                _build_frost(ar, assets, rng)
            elif biome.id == "carnival":
                _build_carnival(ar, assets, rng)
            elif biome.id == "canyon":
                _build_canyon(ar, assets, rng)
            elif biome.id == "subway":
                _build_subway(ar, assets, rng)
            else:
                _build_city(ar, assets, rng)

            tpl = LEVEL_TEMPLATES.get(biome.id)
            if tpl and tpl.alt_player_spawns and with_variant:
                cand = rng.choice(tpl.alt_player_spawns)
                bar_ok = all(((b.x - cand[0]) ** 2 + (b.y - cand[1]) ** 2) > 36.0 ** 2 for b in ar.barrels)
                if bar_ok and not any(ob.collidepoint(cand[0], cand[1]) for ob in ar.obstacles):
                    ar.player_spawn = cand

            if with_variant:
                apply_variant_cover(ar, assets, _add_prop, ExplosiveBarrel, biome.id, chosen_var, rng)
        # Apply live LDtk entity edits / custom cover / hazards / secret stashes if present!
        from ldtk_loader import apply_ldtk_overrides
        apply_ldtk_overrides(
            biome.id,
            ar,
            ExplosiveBarrel_cls=ExplosiveBarrel,
            LightSource_cls=LightSource,
            HazardZone_cls=HazardZone,
        )
        return ar

    # Re-roll up to 20 seeds if validation ever catches a blocked spawn or pocket
    for attempt in range(20):
        arena = _construct(base_seed + attempt * 17, with_variant=True)
        rep = validate_arena(arena, variant=chosen_var)
        arena.layout_report = rep
        if rep.valid:
            return arena

    # Safe guaranteed fallback to base template
    fallback = _construct(base_seed, with_variant=False)
    fallback.layout_report = validate_arena(fallback, variant=chosen_var)
    return fallback


def biome_for_wave(wave_num: int, start_biome_idx: int = 0) -> BiomeSpec:
    """Auto-rotates biome every 3 waves starting from the player's chosen biome."""
    step = (max(1, wave_num) - 1) // 3
    idx = (start_biome_idx + step) % len(BIOMES)
    return BIOMES[idx]


def build_wave_queue(biome_id: str, wave_num: int, rng: random.Random) -> list[str]:
    """Generates a balanced escalating enemy spawn list for the current wave."""
    total = 8 + wave_num * 3
    if wave_num > 12:
        total = min(56, total)

    pools: dict[str, list[tuple[str, float]]] = {
        "city": [("shambler", 0.56), ("runner", 0.24), ("street_dog", 0.20)],
        "biolab": [("hazmat", 0.34), ("lab_runner", 0.28), ("bloated", 0.16), ("lab_rat", 0.22)],
        "bayou": [("drowned", 0.34), ("bog", 0.22), ("gator", 0.18), ("moccasin", 0.16), ("swamp_witch", 0.10)],
        "smeltery": [("welder", 0.32), ("crawler", 0.26), ("juggernaut", 0.20), ("cinder_beetle", 0.22)],
        "frost": [("parka", 0.34), ("wolf", 0.24), ("ice_brute", 0.20), ("frost_spider", 0.22)],
        "carnival": [("clown", 0.42), ("balloon_runner", 0.34), ("strongman", 0.24)],
        "canyon": [("outlaw", 0.32), ("miner", 0.20), ("scorpion", 0.18), ("prospector", 0.12), ("rattlesnake", 0.18)],
        "subway": [("commuter", 0.30), ("riot_cop", 0.20), ("sewer_zombie", 0.18), ("electro_brute", 0.12), ("sewer_rat", 0.20)],
    }
    weights = pools.get(biome_id, pools["city"])
    names = [w[0] for w in weights]
    probs = [w[1] for w in weights]

    queue = rng.choices(names, weights=probs, k=total)

    # Guarantee signature elites & Spawn Sector Boss on every 3rd wave!
    is_boss_wave = (wave_num % 3 == 0)
    if biome_id == "carnival" and is_boss_wave:
        queue.append("ringmaster")
    elif biome_id == "city":
        if "street_dog" not in queue:
            queue.append("street_dog")
        if is_boss_wave:
            queue.append("boss_wrecker")
    elif biome_id == "biolab":
        if "bloated" not in queue:
            queue.append("bloated")
        queue.extend(["lab_rat"] * 3)
        if is_boss_wave:
            queue.append("boss_specimen_zero")
    elif biome_id == "bayou":
        if "gator" not in queue:
            queue.append("gator")
        if "swamp_witch" not in queue:
            queue.append("swamp_witch")
        if is_boss_wave:
            queue.append("boss_bonejaw")
    elif biome_id == "smeltery":
        if "juggernaut" not in queue:
            queue.append("juggernaut")
        if "cinder_beetle" not in queue:
            queue.append("cinder_beetle")
        if is_boss_wave:
            queue.append("boss_forgemaster")
    elif biome_id == "frost":
        if "ice_brute" not in queue:
            queue.append("ice_brute")
        if "frost_spider" not in queue:
            queue.append("frost_spider")
        if is_boss_wave:
            queue.append("boss_wendigo")
    elif biome_id == "canyon":
        if "prospector" not in queue:
            queue.append("prospector")
        if "rattlesnake" not in queue:
            queue.append("rattlesnake")
        if is_boss_wave:
            queue.extend(["boss_deadeye", "boss_boomer"])
    elif biome_id == "subway":
        if "electro_brute" not in queue:
            queue.append("electro_brute")
        queue.extend(["sewer_rat"] * 2)
        if is_boss_wave:
            queue.append("boss_conductor")

    # After wave 24, toss in occasional surprise cross-biome specials
    if wave_num >= 25:
        queue.extend(rng.choices(["gator", "juggernaut", "ice_brute", "bloated", "strongman", "prospector", "electro_brute"], k=2))

    rng.shuffle(queue)
    return queue

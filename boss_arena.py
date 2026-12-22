"""8 bounded, detailed Boss Arenas built from each biome's locked palette and logical cover."""

from __future__ import annotations

import random

import pygame

from biomes import Arena, CircusCannon, ExplosiveBarrel, HazardZone, LightSource, WaterPuddle
from palettes import BIOME_PALETTES, cast_shadow_rgb, selective_outline
from settings import BIOME_BY_ID, BIOMES, WORLD_H, WORLD_W


def _bounded_wall(g: pygame.Surface, rect: pygame.Rect, top_c: tuple[int, int, int], face_c: tuple[int, int, int], trim_c: tuple[int, int, int]) -> None:
    pygame.draw.rect(g, face_c, rect)
    pygame.draw.rect(g, top_c, (rect.x, rect.y, rect.w, max(4, rect.h // 2)))
    pygame.draw.line(g, trim_c, (rect.x + 1, rect.y + 1), (rect.right - 2, rect.y + 1), 1)
    pygame.draw.rect(g, selective_outline(face_c), rect, 1)


def _floor_grain(g: pygame.Surface, base: tuple[int, int, int], dark: tuple[int, int, int], light: tuple[int, int, int], rng: random.Random, count: int = 1600) -> None:
    gw, gh = g.get_size()
    g.fill(base)
    for _ in range(count):
        px, py = rng.randint(0, gw - 1), rng.randint(0, gh - 1)
        g.set_at((px, py), dark if rng.random() < 0.55 else light)


def build_boss_arena(biome_id: str, assets, seed: int | None = None) -> Arena:
    """Builds a bounded, biome-authentic Boss Arena with zero black-void edges."""
    from level_validator import validate_arena

    biome = BIOME_BY_ID.get(biome_id, BIOMES[0])
    pal = BIOME_PALETTES.get(biome.id, BIOME_PALETTES["city"])
    rng = random.Random(seed if seed is not None else 9001)
    room_w, room_h = 608, 352
    ox = (WORLD_W - room_w) // 2
    oy = (WORLD_H - room_h) // 2
    full_g = pygame.Surface((WORLD_W, WORLD_H))
    full_g.fill(pal.wall.shadow)
    g = pygame.Surface((room_w, room_h))
    decals = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
    arena = Arena(biome=biome, ground=g, decals=decals, variant="BOSS")
    cx, cy = room_w // 2, room_h // 2

    # 4 perimeter bounded walls (matching biome material, NO black void edges!)
    bt = 22
    gates = [
        pygame.Rect(0, 0, room_w, bt + 14),
        pygame.Rect(0, room_h - bt, room_w, bt),
        pygame.Rect(0, 0, bt, room_h),
        pygame.Rect(room_w - bt, 0, bt, room_h),
    ]

    if biome.id == "city":
        # THE WRECKER: Asphalt intersection plaza framed by concrete sidewalk curbs & jersey barriers
        _floor_grain(g, pal.ground_main.base, pal.ground_main.shadow, pal.ground_main.light, rng)
        for x in range(24, WORLD_W - 24, 30):
            pygame.draw.rect(g, (198, 166, 62), (x, cy - 3, 14, 2))
            pygame.draw.rect(g, (198, 166, 62), (x, cy + 3, 14, 2))
        for bx, by, bw, bh in ((168, 92, 52, 20), (388, 92, 52, 20), (168, 240, 52, 20), (388, 240, 52, 20)):
            pygame.draw.ellipse(g, cast_shadow_rgb(pal.ground_main.base), (bx + 3, by + bh - 4, bw, 10))
            pts = [(bx, by + bh), (bx + 4, by + 4), (bx + bw - 4, by + 4), (bx + bw, by + bh)]
            pygame.draw.polygon(g, (148, 152, 160), pts)
            pygame.draw.line(g, (226, 176, 52), (bx + 4, by + 10), (bx + bw - 4, by + 10), 2)
            pygame.draw.polygon(g, selective_outline((122, 126, 134)), pts, 1)
            arena.obstacles.append(pygame.Rect(bx, by, bw, bh))
        for lx, ly in ((108, 108), (500, 108), (108, 244), (500, 244)):
            arena.barrels.append(ExplosiveBarrel(lx, ly))
        arena.lights.append(LightSource(cx, cy, "orange_lg", 0.05, 0.0))

    elif biome.id == "biolab":
        # SPECIMEN ZERO: Checkered quarantine chamber + pedestal tanks + acid spill vats
        ts = 20
        for ty in range(0, WORLD_H, ts):
            for tx in range(0, WORLD_W, ts):
                c = pal.ground_main.light if ((tx // ts) + (ty // ts)) % 2 == 0 else pal.ground_main.base
                pygame.draw.rect(g, c, (tx, ty, ts, ts))
                pygame.draw.rect(g, pal.ground_main.shadow, (tx, ty, ts, ts), 1)
        for hx, hy in ((74, 86), (478, 86), (74, 232), (478, 232)):
            pygame.draw.ellipse(g, (54, 126, 36), (hx - 4, hy - 4, 62, 42))
            pygame.draw.ellipse(g, (124, 238, 56), (hx, hy, 54, 34))
            arena.hazards.append(HazardZone(pygame.Rect(hx, hy, 54, 34), "acid", dps=10.0, slow=0.66))
        for px, py in ((236, 114), (344, 114), (236, 218), (344, 218)):
            pygame.draw.rect(g, (52, 66, 74), (px, py + 12, 26, 12))
            pygame.draw.rect(g, (44, 168, 82), (px + 4, py + 2, 18, 14))
            pygame.draw.rect(g, (148, 255, 118), (px + 7, py + 4, 12, 9))
            pygame.draw.line(g, (226, 255, 214), (px + 5, py + 3), (px + 5, py + 13), 1)
            pygame.draw.rect(g, selective_outline((58, 92, 98)), (px, py + 12, 26, 12), 1)
            arena.obstacles.append(pygame.Rect(px, py + 2, 26, 22))
        for bx, by in ((190, 174), (418, 174), (304, 78), (304, 274)):
            arena.barrels.append(ExplosiveBarrel(bx, by))
        arena.lights.append(LightSource(cx, cy, "cyan_lg", 0.08, 0.2))

    elif biome.id == "bayou":
        # OLD BONEJAW: Half-sunk wooden riverboat pier island ringed by murky swamp water moat!
        _floor_grain(g, pal.ground_main.base, pal.ground_main.shadow, pal.ground_main.light, rng, 1200)
        deck_main = pygame.Rect(92, 68, WORLD_W - 184, WORLD_H - 136)
        pygame.draw.rect(g, (108, 78, 48), deck_main)
        for py in range(deck_main.y, deck_main.bottom, 10):
            pygame.draw.line(g, (68, 48, 28), (deck_main.x, py), (deck_main.right, py), 1)
        pygame.draw.rect(g, selective_outline((68, 48, 28)), deck_main, 2)
        arena.water_deck_rects.append(deck_main)
        # Crate pallets on deck (stumps strictly outside in the swamp water!)
        for sx, sy in ((208, 112), (402, 112), (304, 242)):
            pygame.draw.rect(g, (88, 62, 38), (sx - 12, sy - 4, 24, 14))
            pygame.draw.rect(g, (148, 108, 66), (sx - 10, sy - 10, 20, 14))
            pygame.draw.rect(g, selective_outline((82, 56, 36)), (sx - 10, sy - 10, 20, 14), 1)
            arena.obstacles.append(pygame.Rect(sx - 12, sy - 10, 24, 20))
        for lx, ly in ((132, 104), (476, 104), (132, 248), (476, 248)):
            arena.barrels.append(ExplosiveBarrel(lx, ly))
            arena.lights.append(LightSource(lx, ly, "amber_md", 0.10, rng.uniform(0, 6)))

    elif biome.id == "smeltery":
        # THE FORGEMASTER: Cross-shaped steel forge deck over glowing molten lava channels
        g.fill((214, 76, 18))
        for x in range(0, WORLD_W, 48):
            pygame.draw.rect(g, (255, 164, 38), (x + 6, 48, 28, WORLD_H - 96))
        for sr in (pygame.Rect(68, 110, WORLD_W - 136, 132), pygame.Rect(184, 54, 240, WORLD_H - 108)):
            pygame.draw.rect(g, pal.ground_main.base, sr)
            pygame.draw.rect(g, (232, 178, 48), sr, 2)
        for lr in (pygame.Rect(24, 42, 160, 68), pygame.Rect(424, 42, 160, 68), pygame.Rect(24, 242, 160, 86), pygame.Rect(424, 242, 160, 86)):
            arena.hazards.append(HazardZone(lr, "lava", dps=14.0, slow=0.80))
        for px, py in ((214, 128), (370, 128), (214, 206), (370, 206)):
            pygame.draw.rect(g, (98, 68, 44), (px + 4, py + 12, 18, 10))
            pygame.draw.polygon(g, (118, 122, 132), [(px, py + 8), (px + 6, py + 2), (px + 24, py + 2), (px + 20, py + 12), (px + 6, py + 12)])
            pygame.draw.polygon(g, selective_outline((68, 72, 82)), [(px, py + 8), (px + 6, py + 2), (px + 24, py + 2), (px + 20, py + 12), (px + 6, py + 12)], 1)
            arena.obstacles.append(pygame.Rect(px, py + 2, 24, 20))
        for bx, by in ((112, 176), (496, 176), (304, 82), (304, 270)):
            arena.barrels.append(ExplosiveBarrel(bx, by))
        arena.lights.append(LightSource(cx, cy, "lava_md", 0.14, 0.3))

    elif biome.id == "frost":
        # ALPHA WENDIGO: Frozen lake framed by snowbanks & faceted cyan ice boulders
        _floor_grain(g, pal.ground_main.base, pal.ground_main.shadow, pal.ground_main.light, rng)
        pygame.draw.ellipse(g, pal.ground_alt.base, (cx - 175, cy - 98, 350, 196))
        pygame.draw.ellipse(g, pal.ground_alt.highlight, (cx - 175, cy - 98, 350, 196), 2)
        arena.ice_zones.append(pygame.Rect(cx - 165, cy - 90, 330, 180))
        for ix, iy in ((144, 118), (442, 118), (144, 228), (442, 228)):
            pts = [(ix, iy + 22), (ix + 4, iy + 4), (ix + 16, iy), (ix + 28, iy + 8), (ix + 26, iy + 22)]
            pygame.draw.polygon(g, (98, 178, 224), pts)
            pygame.draw.polygon(g, (206, 244, 255), [(ix + 4, iy + 8), (ix + 12, iy + 2), (ix + 19, iy + 8)])
            pygame.draw.polygon(g, selective_outline((62, 118, 158)), pts, 1)
            arena.obstacles.append(pygame.Rect(ix, iy + 2, 28, 20))
        for bx, by in ((256, 118), (352, 236), (118, 176), (490, 176)):
            arena.barrels.append(ExplosiveBarrel(bx, by))
        arena.lights.append(LightSource(118, 176, "orange_lg", 0.12, 0.1))
        arena.lights.append(LightSource(490, 176, "orange_lg", 0.12, 1.4))

    elif biome.id == "carnival":
        # THE RINGMASTER: Striped red/cream Big-Top Circus Ring + wood plank apron + 2 Cannons!
        sw = 24
        for sx in range(0, WORLD_W, sw):
            pygame.draw.rect(g, pal.ground_main.base if (sx // sw) % 2 == 0 else pal.ground_alt.base, (sx, 0, sw, WORLD_H))
        pygame.draw.ellipse(g, (118, 42, 42), (cx - 178, cy - 108, 356, 216))
        pygame.draw.ellipse(g, (255, 212, 84), (cx - 178, cy - 108, 356, 216), 4)
        arena.circus_cannons.append(CircusCannon(94, cy, 1.0, 0.0))
        arena.circus_cannons.append(CircusCannon(WORLD_W - 94, cy, -1.0, 0.0))
        for bx, by in ((184, 108), (424, 108), (184, 244), (424, 244)):
            arena.barrels.append(ExplosiveBarrel(bx, by))
        for lx, ly in ((140, 88), (468, 88), (140, 264), (468, 264)):
            arena.lights.append(LightSource(lx, ly, "bulb_sm", 0.08, rng.uniform(0, 6)))

    elif biome.id == "canyon":
        # DEADEYE & BOOMER: Textured sand showdown ring with red-rock pillars & wooden wagons!
        _floor_grain(g, pal.ground_main.base, pal.ground_main.shadow, pal.ground_main.light, rng)
        for rx, ry, rw, rh in ((194, 108, 30, 36), (384, 108, 30, 36), (194, 206, 30, 36), (384, 206, 30, 36)):
            pts = [(rx, ry + rh), (rx + 4, ry + 6), (rx + rw // 2, ry), (rx + rw - 3, ry + 6), (rx + rw, ry + rh)]
            pygame.draw.polygon(g, (152, 74, 44), pts)
            pygame.draw.polygon(g, (198, 114, 68), [(rx + 5, ry + 7), (rx + rw // 2, ry + 2), (rx + rw - 5, ry + 9)])
            pygame.draw.polygon(g, selective_outline((104, 48, 32)), pts, 1)
            arena.obstacles.append(pygame.Rect(rx, ry, rw, rh))
        pygame.draw.line(g, pal.ground_main.shadow, (48, cy), (WORLD_W - 48, cy), 2)
        for bx, by in ((244, 176), (364, 176), (304, 108), (304, 244)):
            arena.barrels.append(ExplosiveBarrel(bx, by))
        arena.lights.append(LightSource(cx, cy, "orange_lg", 0.03, 0.0))

    else:
        # THE CONDUCTOR: Flooded Subway platform with live bottom third rail & tiled pillars!
        ts = 20
        for ty in range(0, WORLD_H, ts):
            for tx in range(0, WORLD_W, ts):
                c = pal.ground_main.light if ((tx // ts) + (ty // ts)) % 2 == 0 else pal.ground_main.base
                pygame.draw.rect(g, c, (tx, ty, ts, ts))
                pygame.draw.rect(g, pal.ground_main.shadow, (tx, ty, ts, ts), 1)
        pygame.draw.rect(g, (214, 176, 54), (0, 260, WORLD_W, 12))
        pygame.draw.rect(g, (40, 38, 36), (0, 272, WORLD_W, WORLD_H - 272))
        pygame.draw.rect(g, (148, 156, 168), (0, 288, WORLD_W, 4))
        pygame.draw.rect(g, (148, 156, 168), (0, 314, WORLD_W, 4))
        arena.hazards.append(HazardZone(pygame.Rect(0, 284, WORLD_W, 38), "shock", dps=14.0, slow=0.72))
        for px, py in ((168, 128), (304, 198), (442, 128)):
            pygame.draw.ellipse(g, (58, 86, 104), (px - 34, py - 16, 68, 32))
            arena.water_puddles.append(WaterPuddle(px, py, 34, 16))
        for px, py in ((144, 114), (290, 104), (438, 114)):
            pygame.draw.rect(g, (124, 130, 142), (px, py, 24, 48))
            pygame.draw.rect(g, (255, 206, 98), (px + 7, py + 10, 10, 12))
            pygame.draw.rect(g, selective_outline((68, 74, 84)), (px, py, 24, 48), 1)
            arena.obstacles.append(pygame.Rect(px, py, 24, 48))
        for bx, by in ((220, 184), (388, 184)):
            arena.barrels.append(ExplosiveBarrel(bx, by))
        arena.lights.append(LightSource(cx, 120, "cyan_lg", 0.14, 0.2))

    # Paint biome-themed bounded perimeter walls (no black void edges!)
    for gr in gates:
        _bounded_wall(g, gr, pal.wall.light, pal.wall.base, pal.wall.highlight)

    # Frame the tight 608x352 boss chamber centered inside WORLD_W x WORLD_H
    full_g.blit(g, (ox, oy))
    # Subtle bevel border separating the chamber frame from the thick outer walls
    pygame.draw.rect(full_g, pal.wall.base, (0, 0, WORLD_W, oy))
    pygame.draw.rect(full_g, pal.wall.base, (0, oy + room_h, WORLD_W, WORLD_H - (oy + room_h)))
    pygame.draw.rect(full_g, pal.wall.base, (0, oy, ox, room_h))
    pygame.draw.rect(full_g, pal.wall.base, (ox + room_w, oy, WORLD_W - (ox + room_w), room_h))
    pygame.draw.rect(full_g, pal.wall.highlight, (ox, oy, room_w, room_h), 1)
    arena.ground = full_g

    # Shift all interior coordinates into WORLD_W x WORLD_H space
    arena.obstacles = [r.move(ox, oy) for r in arena.obstacles]
    for hz in arena.hazards:
        hz.rect = hz.rect.move(ox, oy)
    for br in arena.barrels:
        br.x += ox
        br.y += oy
    for lt in arena.lights:
        lt.x += ox
        lt.y += oy
    arena.water_deck_rects = [r.move(ox, oy) for r in arena.water_deck_rects]
    arena.ice_zones = [r.move(ox, oy) for r in arena.ice_zones]
    for cc in arena.circus_cannons:
        cc.x += ox
        cc.y += oy
    for wp in arena.water_puddles:
        wp.cx += ox
        wp.cy += oy

    # Solid outer containment walls extending all the way to WORLD_W x WORLD_H edges
    arena.obstacles.extend([
        pygame.Rect(0, 0, WORLD_W, oy + bt + 14),
        pygame.Rect(0, oy + room_h - bt, WORLD_W, WORLD_H - (oy + room_h - bt)),
        pygame.Rect(0, 0, ox + bt, WORLD_H),
        pygame.Rect(ox + room_w - bt, 0, WORLD_W - (ox + room_w - bt), WORLD_H),
    ])

    arena.player_spawn = (196 + ox, 178 + oy)
    arena.spawn_points = [
        (376 + ox, 178 + oy), (304 + ox, 88 + oy), (304 + ox, 260 + oy), (470 + ox, 178 + oy),
        (246 + ox, 92 + oy), (246 + ox, 256 + oy), (392 + ox, 92 + oy), (392 + ox, 256 + oy),
    ]
    arena.layout_report = validate_arena(arena, variant="BOSS")
    return arena

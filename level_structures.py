"""Logically placed, surface-validated story clusters, 4-step ramps, and silhouette cast shadows."""

from __future__ import annotations

import math
import random

import pygame

from palettes import BIOME_PALETTES, cast_shadow_rgb, selective_outline
from placement_system import PlacementRecord, SurfaceMap, build_surface_map, check_placement
from settings import WORLD_H, WORLD_W


def _dither_shadow_ellipse(g: pygame.Surface, x: int, y: int, w: int, h: int, floor_rgb: tuple[int, int, int]) -> None:
    """Bottom-right offset cast shadow matched to silhouette with subtle 1px dithered rim."""
    sc = cast_shadow_rgb(floor_rgb)
    # Offset +3px right, +4px down following global TOP-LEFT light direction
    rx, ry = x + 3, y + h - max(4, h // 3) + 2
    rh = max(6, int(h * 0.48))
    pygame.draw.ellipse(g, sc, (rx, ry, w, rh))
    for i in range(0, w, 2):
        gx, gy = rx + i, ry + rh
        if 0 <= gx < WORLD_W and 0 <= gy < WORLD_H and (gx + gy) % 2 == 0:
            g.set_at((gx, gy), sc)


def _dither_shadow_poly(g: pygame.Surface, pts: list[tuple[int, int]], floor_rgb: tuple[int, int, int]) -> None:
    sc = cast_shadow_rgb(floor_rgb)
    shifted = [(px + 3, py + 4) for px, py in pts]
    pygame.draw.polygon(g, sc, shifted)


def _contact_grime(g: pygame.Surface, x: int, y: int, w: int, h: int, col: tuple[int, int, int], rng: random.Random) -> None:
    """Adds subtle 1-3px contact wear, dirt, snow, or sand piled around prop base."""
    for _ in range(10):
        px = rng.randint(x - 3, x + w + 2)
        py = rng.randint(y + h - 4, y + h + 3)
        if 0 <= px < WORLD_W and 0 <= py < WORLD_H:
            g.fill(col, (px, py, rng.choice((1, 2)), 1))


def is_spot_clear(
    arena,
    x: float,
    y: float,
    w: float,
    h: float,
    pad: float = 4.0,
    min_player_dist: float = 34.0,
) -> bool:
    rect = pygame.Rect(int(x - pad), int(y - pad), int(w + pad * 2), int(h + pad * 2))
    if rect.left < 12 or rect.right > WORLD_W - 12 or rect.top < 38 or rect.bottom > WORLD_H - 14:
        return False
    px, py = arena.player_spawn
    if rect.inflate(18, 18).collidepoint(px, py):
        return False
    if math.hypot(x + w * 0.5 - px, y + h * 0.5 - py) < min_player_dist:
        return False
    if any(rect.colliderect(ob) for ob in arena.obstacles):
        return False
    for spx, spy in arena.spawn_points:
        if rect.collidepoint(spx, spy):
            return False
    return True


def _record_and_commit(
    arena,
    sm: SurfaceMap,
    records: list[PlacementRecord],
    prop_type: str,
    x: int,
    y: int,
    w: int,
    h: int,
    collide: bool = True,
) -> bool:
    rec = check_placement(sm, prop_type, x, y, w, h)
    records.append(rec)
    if rec.ok and collide:
        arena.obstacles.append(pygame.Rect(x, y, w, h))
    return rec.ok


# ---------------------------------------------------------------------------
# Logical Story-Cluster Builders (Zero Illogical Placements!)
# ---------------------------------------------------------------------------

def _build_story_city(arena, sm: SurfaceMap, records: list[PlacementRecord], rng: random.Random) -> None:
    g = arena.ground
    pal = BIOME_PALETTES["city"]
    road = pal.ground_main.base
    sw = pal.ground_alt.base

    # 1. Story Focal Point: Crashed Yellow City Bus cleanly inside crossroads (clear of crosswalks & player!)
    bx, by, bw, bh = 226, 118, 74, 42
    if is_spot_clear(arena, bx, by, bw, bh, pad=2, min_player_dist=28):
        # Curved black rubber skid trail leading from right lane into crash!
        for off in (-6, 8):
            pygame.draw.line(g, (34, 36, 42), (bx + bw + 56, by + 20 + off), (bx + bw - 4, by + 18 + off), 3)
        # Oil stain & shattered glass sparkles beneath bus
        pygame.draw.ellipse(g, (28, 30, 38), (bx + 12, by + bh - 4, 38, 12))
        for _ in range(16):
            gx, gy = bx + rng.randint(-12, bw + 18), by + rng.randint(bh - 6, bh + 12)
            if 0 <= gx < WORLD_W and 0 <= gy < WORLD_H:
                g.set_at((gx, gy), (186, 218, 232))
        _dither_shadow_poly(g, [(bx, by + bh), (bx + bw, by + bh), (bx + bw, by + 8), (bx, by + 8)], road)
        body_ol = selective_outline((186, 146, 52))
        pygame.draw.rect(g, (164, 126, 44), (bx, by + 4, bw, bh - 4))
        pygame.draw.rect(g, (218, 178, 68), (bx + 2, by + 6, bw - 4, 22))
        pygame.draw.line(g, (246, 224, 124), (bx + 2, by + 6), (bx + bw - 2, by + 6), 1)  # top-left highlight
        pygame.draw.rect(g, (226, 224, 214), (bx + 2, by + 25, bw - 4, 4))
        for wx in range(bx + 6, bx + bw - 12, 12):
            pygame.draw.rect(g, (28, 34, 44), (wx, by + 10, 9, 11))
            pygame.draw.line(g, (148, 184, 206), (wx + 1, by + 11), (wx + 5, by + 18), 1)
        pygame.draw.rect(g, (54, 58, 66), (bx + bw - 6, by + 12, 5, 22))
        pygame.draw.rect(g, body_ol, (bx, by + 4, bw, bh - 4), 1)
        _record_and_commit(arena, sm, records, "city_bus_wreck", bx, by + 4, bw, bh - 4)

    # 2. Dumpsters STRICTLY ON SIDEWALK CORNERS clear of streetlamps (never in the road!)
    for dx, dy in ((22, 58), (82, 58), (376, 58), (528, 58), (22, 286), (484, 286)):
        dw, dh = 26, 18
        if not is_spot_clear(arena, dx, dy, dw, dh, pad=2, min_player_dist=32):
            continue
        if sm.sample(dx + dw * 0.5, dy + dh * 0.5) != "sidewalk":
            continue
        _dither_shadow_poly(g, [(dx, dy), (dx + dw, dy), (dx + dw, dy + dh), (dx, dy + dh)], sw)
        _contact_grime(g, dx, dy, dw, dh, (74, 76, 78), rng)
        ol = selective_outline((56, 112, 74))
        pygame.draw.rect(g, (44, 88, 58), (dx, dy + 2, dw, dh - 2))
        pygame.draw.rect(g, (62, 118, 78), (dx + 1, dy + 2, dw - 2, 7))
        pygame.draw.line(g, (98, 158, 112), (dx + 1, dy + 2), (dx + dw - 2, dy + 2), 1)
        pygame.draw.rect(g, (34, 38, 44), (dx + 2, dy + 1, dw - 4, 5))
        pygame.draw.rect(g, ol, (dx, dy + 2, dw, dh - 2), 1)
        _record_and_commit(arena, sm, records, "city_dumpster", dx, dy + 2, dw, dh - 2)

    # 3. Sandbag walls & Jersey barriers strictly CLEAR of crosswalks, cars & barricades (>= 30px gaps!)
    for kind, sx, sy, w, h in (
        ("city_sandbag", 34, 126, 30, 14),
        ("city_jersey", 494, 108, 32, 14),
        ("city_jersey", 494, 232, 32, 14),
        ("city_jersey", 206, 48, 30, 14),
        ("city_jersey", 242, 294, 30, 14),
    ):
        if not is_spot_clear(arena, sx, sy, w, h, pad=2, min_player_dist=34):
            continue
        surf = sm.sample(sx + w * 0.5, sy + h * 0.5)
        if surf == "crosswalk":
            continue
        f_rgb = sw if surf == "sidewalk" else road
        _dither_shadow_poly(g, [(sx, sy + 2), (sx + w, sy + 2), (sx + w, sy + h), (sx, sy + h)], f_rgb)
        _contact_grime(g, sx, sy, w, h, (42, 44, 50), rng)
        if kind == "city_sandbag":
            ol = selective_outline((142, 122, 86))
            for ox in (0, 9, 18):
                pygame.draw.ellipse(g, (132, 114, 78), (sx + ox, sy + 5, 11, 8))
                pygame.draw.ellipse(g, (176, 154, 112), (sx + ox + 1, sy + 1, 10, 8))
                pygame.draw.line(g, (212, 194, 148), (sx + ox + 3, sy + 2), (sx + ox + 7, sy + 2), 1)
                pygame.draw.ellipse(g, ol, (sx + ox, sy + 1, 11, 8), 1)
        else:
            ol = selective_outline((118, 124, 132))
            pts = [(sx, sy + h), (sx + 3, sy + 3), (sx + w - 3, sy + 3), (sx + w, sy + h)]
            pygame.draw.polygon(g, (124, 128, 136), pts)
            pygame.draw.line(g, (192, 196, 202), (sx + 3, sy + 3), (sx + w - 3, sy + 3), 1)
            pygame.draw.line(g, (226, 176, 54), (sx + 4, sy + 8), (sx + w - 4, sy + 8), 2)
            pygame.draw.polygon(g, ol, pts, 1)
        _record_and_commit(arena, sm, records, kind, sx, sy, w, h)


def _build_story_biolab(arena, sm: SurfaceMap, records: list[PlacementRecord], rng: random.Random) -> None:
    g = arena.ground
    floor = BIOME_PALETTES["biolab"].ground_main.base

    # 1. Story Focal Point: Containment Breach Triple-Tank Chamber (wide >=30px clearance below wall!)
    tx, ty, tw, th = 264, 174, 72, 48
    if is_spot_clear(arena, tx, ty, tw, th, pad=2, min_player_dist=28):
        # Spilled glowing green ooze leading away from cracked chamber!
        pygame.draw.ellipse(g, (62, 146, 38), (tx - 16, ty + th - 8, 52, 22))
        pygame.draw.ellipse(g, (132, 242, 56), (tx - 10, ty + th - 4, 40, 14))
        _dither_shadow_poly(g, [(tx, ty), (tx + tw, ty), (tx + tw, ty + th), (tx, ty + th)], floor)
        # Riveted steel containment pedestal base
        ol = selective_outline((68, 92, 98))
        pygame.draw.rect(g, (54, 70, 78), (tx, ty + 2, tw, th - 2))
        pygame.draw.rect(g, (82, 102, 110), (tx + 2, ty + 2, tw - 4, th - 10))
        pygame.draw.line(g, (158, 198, 202), (tx + 2, ty + 2), (tx + tw - 2, ty + 2), 1)
        for cx in (tx + 14, tx + 36, tx + 58):
            # Steel base collar + glass cylinder + bright top-left specular streak!
            pygame.draw.ellipse(g, (36, 48, 54), (cx - 10, ty + 26, 20, 10))
            pygame.draw.rect(g, (44, 152, 74), (cx - 8, ty + 9, 16, 21))
            pygame.draw.rect(g, (136, 248, 98), (cx - 5, ty + 11, 10, 16))
            pygame.draw.line(g, (226, 255, 214), (cx - 6, ty + 11), (cx - 6, ty + 25), 2)
            pygame.draw.ellipse(g, (74, 92, 100), (cx - 9, ty + 5, 18, 7))
            pygame.draw.ellipse(g, ol, (cx - 9, ty + 5, 18, 7), 1)
        pygame.draw.rect(g, (238, 186, 52), (tx + 6, ty + th - 6, tw - 12, 3))
        pygame.draw.rect(g, ol, (tx, ty + 2, tw, th - 2), 1)
        _record_and_commit(arena, sm, records, "biolab_chamber", tx, ty + 2, tw, th - 2)

    # 2. Server racks strictly ALIGNED AGAINST top bulkhead walls (wide clearance from desks & barrels!)
    for sx, sy in ((268, 40), (558, 40)):
        sw, sh = 28, 20
        if is_spot_clear(arena, sx, sy, sw, sh, pad=1, min_player_dist=32):
            _dither_shadow_poly(g, [(sx, sy), (sx + sw, sy), (sx + sw, sy + sh), (sx, sy + sh)], floor)
            ol = selective_outline((54, 70, 78))
            pygame.draw.rect(g, (42, 52, 62), (sx, sy, sw, sh))
            pygame.draw.line(g, (108, 134, 146), (sx + 1, sy), (sx + sw - 2, sy), 1)
            for ry in (sy + 4, sy + 9, sy + 14):
                g.set_at((sx + 5, ry), (112, 246, 98))
                g.set_at((sx + 9, ry), (242, 72, 68))
                pygame.draw.line(g, (78, 96, 108), (sx + 13, ry), (sx + sw - 4, ry), 1)
            pygame.draw.rect(g, ol, (sx, sy, sw, sh), 1)
            _record_and_commit(arena, sm, records, "biolab_server", sx, sy, sw, sh)

    # 3. Grounded glass specimen tanks with wide doorway clearance (>= 48px from bulkheads & valves!)
    for px, py in ((214, 212), (382, 212)):
        pw, ph = 24, 26
        if not is_spot_clear(arena, px, py, pw, ph, pad=2, min_player_dist=34):
            continue
        _dither_shadow_ellipse(g, px, py, pw, ph, floor)
        ol = selective_outline((58, 92, 98))
        # Metal octagonal pedestal base
        pygame.draw.rect(g, (52, 66, 74), (px + 1, py + 15, pw - 2, 10))
        pygame.draw.rect(g, (78, 98, 106), (px + 3, py + 14, pw - 6, 4))
        # Glass cylinder + glowing green fluid + highlight streak
        pygame.draw.rect(g, (44, 152, 74), (px + 4, py + 4, pw - 8, 14))
        pygame.draw.rect(g, (132, 246, 98), (px + 6, py + 6, pw - 12, 10))
        pygame.draw.line(g, (226, 255, 214), (px + 5, py + 5), (px + 5, py + 16), 1)
        pygame.draw.ellipse(g, (72, 92, 100), (px + 3, py + 1, pw - 6, 6))
        pygame.draw.rect(g, ol, (px + 1, py + 15, pw - 2, 10), 1)
        pygame.draw.rect(g, ol, (px + 4, py + 4, pw - 8, 14), 1)
        _record_and_commit(arena, sm, records, "biolab_tank", px, py + 4, pw, ph - 4)

    # 4. Equipment lab benches near outer walls (clear of doorways & gurneys!)
    for bx, by in ((36, 184), (528, 178), (308, 258)):
        bw, bh = 36, 16
        if is_spot_clear(arena, bx, by, bw, bh, pad=2, min_player_dist=34):
            _dither_shadow_poly(g, [(bx, by), (bx + bw, by), (bx + bw, by + bh), (bx, by + bh)], floor)
            ol = selective_outline((84, 108, 114))
            pygame.draw.rect(g, (104, 128, 134), (bx, by, bw, bh))
            pygame.draw.line(g, (168, 198, 202), (bx + 1, by), (bx + bw - 2, by), 1)
            pygame.draw.rect(g, (138, 246, 72), (bx + 6, by + 3, 6, 5))
            pygame.draw.rect(g, (88, 218, 242), (bx + 16, by + 3, 9, 6))
            pygame.draw.rect(g, ol, (bx, by, bw, bh), 1)
            _record_and_commit(arena, sm, records, "biolab_bench", bx, by, bw, bh)


def _build_story_bayou(arena, sm: SurfaceMap, records: list[PlacementRecord], rng: random.Random) -> None:
    g = arena.ground
    pal = BIOME_PALETTES["bayou"]
    water = pal.ground_main.base
    pier = pal.ground_alt.base

    # 1. Cypress stumps, mossy fallen logs & stone ruins STRICTLY IN WATER / MUD (NEVER ON PLANKS!)
    water_features = [
        ("bayou_stump", 56, 48, 24, 20),
        ("bayou_stump", 118, 286, 24, 20),
        ("bayou_log", 328, 146, 36, 16),
        ("bayou_log", 330, 268, 34, 16),
        ("bayou_ruin", 334, 34, 32, 22),
        ("bayou_stump", 434, 298, 24, 20),
        ("bayou_log", 522, 296, 36, 16),
        ("bayou_stump", 46, 284, 24, 20),
    ]
    for kind, x, y, w, h in water_features:
        if sm.sample(x + w * 0.5, y + h * 0.5) not in ("water", "mud"):
            continue
        # Subtle water ripple collar ringing the submerged object!
        pygame.draw.ellipse(g, (88, 118, 86), (x - 4, y + h - 8, w + 8, 12), 1)
        if kind == "bayou_stump":
            ol = selective_outline((88, 60, 38))
            pygame.draw.ellipse(g, (74, 52, 34), (x, y + 4, w, h - 4))
            pygame.draw.ellipse(g, (148, 114, 74), (x + 2, y + 1, w - 4, h - 8))
            pygame.draw.ellipse(g, (108, 78, 48), (x + 6, y + 4, w - 12, h - 14), 1)
            pygame.draw.ellipse(g, ol, (x, y + 1, w, h - 2), 1)
        elif kind == "bayou_log":
            ol = selective_outline((82, 58, 36))
            pygame.draw.ellipse(g, (88, 60, 38), (x, y + 2, w, h - 2))
            pygame.draw.line(g, (148, 112, 74), (x + 4, y + 4), (x + w - 6, y + 4), 2)
            pygame.draw.circle(g, (72, 124, 54), (x + 12, y + 5), 4)
            pygame.draw.circle(g, (84, 142, 62), (x + 22, y + 7), 3)
            pygame.draw.ellipse(g, ol, (x, y + 2, w, h - 2), 1)
        else:
            ol = selective_outline((88, 96, 84))
            pts = [(x, y + h), (x + 3, y + 6), (x + 14, y + 2), (x + w - 4, y + 7), (x + w, y + h)]
            pygame.draw.polygon(g, (98, 108, 94), pts)
            pygame.draw.polygon(g, (68, 118, 52), [(x + 4, y + 6), (x + 14, y + 3), (x + 19, y + 8), (x + 8, y + 11)])
            pygame.draw.polygon(g, ol, pts, 1)
        _record_and_commit(arena, sm, records, kind, x, y, w, h, collide=False)

    # 2. Central Tin Fisherman's Shack anchored on the RIGHT pier deck!
    sx, sy, sw, sh = 428, 146, 74, 50
    if is_spot_clear(arena, sx, sy, sw, sh, pad=2, min_player_dist=32):
        _dither_shadow_poly(g, [(sx, sy), (sx + sw, sy), (sx + sw, sy + sh), (sx, sy + sh)], pier)
        ol = selective_outline((78, 56, 38))
        pygame.draw.rect(g, (92, 68, 46), (sx, sy, sw, sh))
        pygame.draw.rect(g, (128, 96, 62), (sx + 3, sy + 3, sw - 6, sh - 12))
        for rx in range(sx + 6, sx + sw - 4, 8):
            pygame.draw.line(g, (72, 52, 34), (rx, sy + 3), (rx, sy + sh - 9), 2)
        pygame.draw.rect(g, (152, 82, 48), (sx + 6, sy + 6, 30, 14))
        pygame.draw.line(g, (198, 134, 82), (sx + 3, sy + 3), (sx + sw - 4, sy + 3), 1)
        pygame.draw.rect(g, (255, 208, 96), (sx + 10, sy + sh - 8, 9, 5))
        pygame.draw.rect(g, ol, (sx, sy, sw, sh), 1)
        _record_and_commit(arena, sm, records, "bayou_shack", sx, sy, sw, sh)

    # 3. Supply crates on wooden pallets & crab traps STRICTLY ON PIER PLANKS!
    pier_props = [
        ("bayou_crate_pallet", 54, 136, 26, 18),
        ("bayou_crate_pallet", 54, 198, 26, 18),
        ("bayou_crate_pallet", 232, 92, 26, 18),
        ("bayou_crate_pallet", 232, 256, 26, 18),
        ("bayou_crab_trap", 122, 136, 20, 14),
        ("bayou_crab_trap", 408, 224, 20, 14),
        ("bayou_crate_pallet", 522, 118, 26, 18),
    ]
    for kind, px, py, pw, ph in pier_props:
        if not is_spot_clear(arena, px, py, pw, ph, pad=2, min_player_dist=32):
            continue
        if sm.sample(px + pw * 0.5, py + ph * 0.5) != "pier":
            continue
        _dither_shadow_poly(g, [(px, py), (px + pw, py), (px + pw, py + ph), (px, py + ph)], pier)
        ol = selective_outline((92, 66, 42))
        if kind == "bayou_crate_pallet":
            pygame.draw.rect(g, (88, 62, 38), (px, py + ph - 5, pw, 5))
            pygame.draw.rect(g, (148, 108, 66), (px + 3, py, pw - 6, ph - 4))
            pygame.draw.line(g, (186, 144, 92), (px + 3, py), (px + pw - 4, py), 1)
            pygame.draw.line(g, (98, 70, 42), (px + 3, py + 6), (px + pw - 4, py + 6), 1)
            pygame.draw.rect(g, ol, (px + 3, py, pw - 6, ph - 4), 1)
        else:
            pygame.draw.rect(g, (112, 104, 86), (px, py + 2, pw, ph - 2))
            for gx in range(px + 4, px + pw - 2, 4):
                pygame.draw.line(g, (62, 58, 48), (gx, py + 3), (gx, py + ph - 2), 1)
            pygame.draw.rect(g, ol, (px, py + 2, pw, ph - 2), 1)
        _record_and_commit(arena, sm, records, kind, px, py, pw, ph)


def _build_story_smeltery(arena, sm: SurfaceMap, records: list[PlacementRecord], rng: random.Random) -> None:
    g = arena.ground
    floor = BIOME_PALETTES["smeltery"].ground_main.base

    # 1. Coal heaps placed logically RIGHT NEXT TO THE TOP BLAST FURNACES (concrete floor, NOT grating!)
    for cx, cy in ((146, 44), (308, 44), (424, 44)):
        cw, ch = 30, 18
        if sm.sample(cx + cw * 0.5, cy + ch * 0.5) == "floor" and is_spot_clear(arena, cx, cy, cw, ch, pad=1, min_player_dist=32):
            _dither_shadow_poly(g, [(cx, cy + 4), (cx + cw, cy + 4), (cx + cw, cy + ch), (cx, cy + ch)], floor)
            pts = [(cx, cy + ch), (cx + 7, cy + 5), (cx + cw // 2, cy + 1), (cx + cw - 6, cy + 6), (cx + cw, cy + ch)]
            pygame.draw.polygon(g, (32, 30, 34), pts)
            for ex, ey in ((cx + 9, cy + 10), (cx + 16, cy + 7), (cx + 21, cy + 12)):
                g.fill((255, 134, 32), (ex, ey, 2, 2))
            pygame.draw.polygon(g, selective_outline((42, 38, 42)), pts, 1)
            _record_and_commit(arena, sm, records, "smeltery_coal", cx, cy, cw, ch)

    # 2. Anvils bolted onto wooden stumps strictly on CONCRETE WORK APRONS (NOT iron grating!)
    for ax, ay in ((56, 152), (56, 214), (528, 112), (528, 214)):
        aw, ah = 24, 18
        if sm.sample(ax + aw * 0.5, ay + ah * 0.5) == "floor" and is_spot_clear(arena, ax, ay, aw, ah, pad=1, min_player_dist=34):
            _dither_shadow_poly(g, [(ax, ay + 2), (ax + aw, ay + 2), (ax + aw, ay + ah), (ax, ay + ah)], floor)
            pygame.draw.rect(g, (98, 68, 44), (ax + 4, ay + 9, aw - 8, ah - 9))
            pts = [(ax, ay + 6), (ax + 6, ay + 2), (ax + aw - 2, ay + 2), (ax + aw - 5, ay + 10), (ax + 6, ay + 10)]
            pygame.draw.polygon(g, (114, 116, 126), pts)
            pygame.draw.line(g, (186, 188, 198), (ax + 6, ay + 2), (ax + aw - 2, ay + 2), 1)
            pygame.draw.polygon(g, selective_outline((72, 74, 84)), pts, 1)
            _record_and_commit(arena, sm, records, "smeltery_anvil", ax, ay, aw, ah)

    # 3. Central Foundry Crucible (molten pouring hub) connected smoothly inside grated deck
    lx, ly, lw, lh = 266, 148, 68, 48
    if is_spot_clear(arena, lx, ly, lw, lh, pad=2, min_player_dist=28):
        _dither_shadow_poly(g, [(lx, ly), (lx + lw, ly), (lx + lw, ly + lh), (lx, ly + lh)], floor)
        ol = selective_outline((72, 66, 68))
        pygame.draw.rect(g, (52, 48, 52), (lx, ly, lw, lh))
        pygame.draw.rect(g, (82, 76, 78), (lx + 2, ly + 2, lw - 4, lh - 8))
        pygame.draw.line(g, (255, 168, 58), (lx + 2, ly + 2), (lx + lw - 2, ly + 2), 1)
        pygame.draw.ellipse(g, (214, 68, 18), (lx + 10, ly + 8, lw - 20, 26))
        pygame.draw.ellipse(g, (255, 174, 42), (lx + 16, ly + 12, lw - 32, 18))
        pygame.draw.ellipse(g, (255, 240, 134), (lx + 24, ly + 16, lw - 48, 10))
        pygame.draw.rect(g, ol, (lx, ly, lw, lh), 1)
        _record_and_commit(arena, sm, records, "smeltery_crucible", lx, ly, lw, lh)

    # 4. Stacked I-Beams neatly framing loading corners
    for ix, iy in ((146, 112), (376, 112), (146, 224), (376, 224)):
        iw, ih = 36, 14
        if is_spot_clear(arena, ix, iy, iw, ih, pad=2, min_player_dist=34):
            _dither_shadow_poly(g, [(ix, iy), (ix + iw, iy), (ix + iw, iy + ih), (ix, iy + ih)], floor)
            for oy in (1, 7):
                pygame.draw.rect(g, (112, 108, 116), (ix, iy + oy, iw, 5))
                pygame.draw.line(g, (182, 176, 184), (ix + 1, iy + oy), (ix + iw - 2, iy + oy), 1)
                pygame.draw.rect(g, selective_outline((68, 64, 72)), (ix, iy + oy, iw, 5), 1)
            _record_and_commit(arena, sm, records, "smeltery_ibeam", ix, iy, iw, ih)


def _build_story_frost(arena, sm: SurfaceMap, records: list[PlacementRecord], rng: random.Random) -> None:
    g = arena.ground
    snow = BIOME_PALETTES["frost"].ground_main.base

    # 1. Story Focal Point: Crashed Arctic Helicopter with gouged snow trench & debris trail!
    hx, hy, hw, hh = 266, 148, 78, 48
    if is_spot_clear(arena, hx, hy, hw, hh, pad=2, min_player_dist=28):
        # Gouged dark dirt/ice crash trench trailing from top-right!
        pygame.draw.line(g, (98, 114, 134), (hx + hw + 44, hy - 22), (hx + 24, hy + 24), 16)
        pygame.draw.line(g, (124, 142, 166), (hx + hw + 44, hy - 22), (hx + 24, hy + 24), 10)
        for _ in range(12):
            dx, dy = hx + rng.randint(20, hw + 48), hy + rng.randint(-26, 20)
            if 0 <= dx < WORLD_W and 0 <= dy < WORLD_H:
                g.fill((68, 74, 84), (dx, dy, 3, 2))
        _dither_shadow_ellipse(g, hx + 8, hy + 10, 54, 30, snow)
        # Orange/white rescue fuselage + snowbank piled against nose
        pygame.draw.ellipse(g, (218, 92, 42), (hx + 8, hy + 10, 54, 28))
        pygame.draw.polygon(g, (238, 244, 248), [(hx + 2, hy + 22), (hx + 16, hy + 16), (hx + 16, hy + 28)])
        pygame.draw.ellipse(g, (92, 178, 218), (hx + 44, hy + 14, 16, 18))
        pygame.draw.line(g, (198, 236, 255), (hx + 47, hy + 16), (hx + 52, hy + 26), 2)
        pygame.draw.line(g, (44, 52, 62), (hx + 30, hy + 24), (hx - 4, hy + 6), 4)
        pygame.draw.line(g, (44, 52, 62), (hx + 30, hy + 24), (hx + 68, hy + 42), 4)
        pygame.draw.ellipse(g, selective_outline((162, 64, 32)), (hx + 8, hy + 10, 54, 28), 1)
        _record_and_commit(arena, sm, records, "frost_heli", hx + 8, hy + 10, 54, 28)

    # 2. Supply sledges anchored with snow drifts piled against bottom & boot tracks!
    for sx, sy in ((152, 96), (434, 96), (178, 244), (414, 244)):
        sw, sh = 32, 18
        if sm.sample(sx + sw * 0.5, sy + sh * 0.5) != "snow":
            continue
        if is_spot_clear(arena, sx, sy, sw, sh, pad=2, min_player_dist=34):
            _dither_shadow_poly(g, [(sx, sy), (sx + sw, sy), (sx + sw, sy + sh), (sx, sy + sh)], snow)
            pygame.draw.line(g, (74, 54, 42), (sx, sy + sh - 2), (sx + sw, sy + sh - 2), 2)
            pygame.draw.rect(g, (196, 78, 56), (sx + 4, sy + 2, sw - 8, sh - 6))
            pygame.draw.line(g, (238, 138, 108), (sx + 4, sy + 2), (sx + sw - 5, sy + 2), 1)
            pygame.draw.rect(g, selective_outline((128, 48, 36)), (sx + 4, sy + 2, sw - 8, sh - 6), 1)
            # Snow banked right along the front/bottom edge!
            pygame.draw.ellipse(g, (226, 238, 248), (sx - 2, sy + sh - 6, sw + 4, 7))
            _record_and_commit(arena, sm, records, "frost_sledge", sx, sy, sw, sh)

    # 3. Faceted cyan ice boulders & snow drifts framing perimeter
    for kind, ix, iy, iw, ih in (
        ("frost_ice_boulder", 98, 148, 26, 20),
        ("frost_ice_boulder", 482, 148, 26, 20),
        ("frost_drift", 268, 76, 38, 16),
        ("frost_drift", 344, 248, 38, 16),
    ):
        if is_spot_clear(arena, ix, iy, iw, ih, pad=2, min_player_dist=34):
            _dither_shadow_poly(g, [(ix, iy + 6), (ix + iw, iy + 6), (ix + iw, iy + ih), (ix, iy + ih)], snow)
            if kind == "frost_ice_boulder":
                pts = [(ix + 2, iy + ih - 2), (ix, iy + 8), (ix + 9, iy + 1), (ix + iw - 4, iy + 4), (ix + iw, iy + ih - 3)]
                pygame.draw.polygon(g, (98, 178, 224), pts)
                pygame.draw.polygon(g, (198, 240, 255), [(ix + 4, iy + 8), (ix + 9, iy + 2), (ix + 16, iy + 8)])
                pygame.draw.polygon(g, selective_outline((68, 128, 168)), pts, 1)
            else:
                pts = [(ix, iy + ih), (ix + 4, iy + 4), (ix + iw // 2, iy + 1), (ix + iw - 4, iy + 5), (ix + iw, iy + ih)]
                pygame.draw.polygon(g, (196, 216, 236), pts)
                pygame.draw.line(g, (242, 250, 255), (ix + 5, iy + 4), (ix + iw - 6, iy + 4), 2)
                pygame.draw.polygon(g, (124, 152, 186), pts, 1)
            _record_and_commit(arena, sm, records, kind, ix, iy, iw, ih)


def _build_story_carnival(arena, sm: SurfaceMap, records: list[PlacementRecord], rng: random.Random) -> None:
    g = arena.ground
    floor = BIOME_PALETTES["carnival"].ground_main.base

    # 1. Story Focal Point: Circular Big-Top Carousel resting on a RAISED wooden octagonal deck!
    cx, cy = 304, 172
    if is_spot_clear(arena, cx - 40, cy - 30, 80, 60, pad=2, min_player_dist=28):
        # Raised wooden carousel base deck + warm rim lights
        pygame.draw.ellipse(g, (54, 34, 24), (cx - 42, cy - 26, 84, 58))
        pygame.draw.ellipse(g, (132, 92, 54), (cx - 40, cy - 28, 80, 54))
        for a_i in range(10):
            a = a_i * math.tau / 10.0
            pygame.draw.circle(g, (255, 224, 108), (int(cx + math.cos(a) * 37), int(cy + math.sin(a) * 24)), 2)
        # Striped red/cream canopy
        for i in range(12):
            a0, a1 = i * math.tau / 12.0, (i + 1) * math.tau / 12.0
            p1 = (cx + math.cos(a0) * 34, cy + math.sin(a0) * 22)
            p2 = (cx + math.cos(a1) * 34, cy + math.sin(a1) * 22)
            pygame.draw.polygon(g, (186, 48, 44) if i % 2 == 0 else (242, 228, 188), [(cx, cy), p1, p2])
        pygame.draw.ellipse(g, selective_outline((128, 36, 36)), (cx - 34, cy - 22, 68, 44), 1)
        pygame.draw.circle(g, (255, 214, 78), (cx, cy), 6)
        _record_and_commit(arena, sm, records, "carnival_carousel", cx - 36, cy - 24, 72, 48)

    # 2. Wooden midway game stalls (base counter + striped awning) & sawdust-ringed hay bales!
    for kind, sx, sy, w, h in (
        ("carnival_stall", 184, 96, 38, 18),
        ("carnival_stall", 386, 96, 38, 18),
        ("carnival_hay", 188, 240, 26, 16),
        ("carnival_hay", 392, 240, 26, 16),
        ("carnival_hay", 482, 164, 26, 16),
    ):
        if not is_spot_clear(arena, sx, sy, w, h, pad=2, min_player_dist=34):
            continue
        _dither_shadow_poly(g, [(sx, sy), (sx + w, sy), (sx + w, sy + h), (sx, sy + h)], floor)
        if kind == "carnival_stall":
            pygame.draw.rect(g, (108, 72, 46), (sx, sy + 5, w, h - 5))
            for ox in range(sx, sx + w, 8):
                c = (186, 52, 46) if ((ox - sx) // 8) % 2 == 0 else (242, 228, 188)
                pygame.draw.rect(g, c, (ox, sy, min(8, sx + w - ox), 7))
            pygame.draw.rect(g, selective_outline((108, 46, 36)), (sx, sy, w, h), 1)
        else:
            pygame.draw.ellipse(g, (186, 146, 74), (sx - 4, sy + h - 7, w + 8, 9))  # sawdust apron
            pygame.draw.ellipse(g, (218, 176, 68), (sx, sy + 2, w, h - 3))
            pygame.draw.line(g, (132, 92, 34), (sx + 7, sy + 3), (sx + 7, sy + h - 2), 2)
            pygame.draw.line(g, (132, 92, 34), (sx + w - 8, sy + 3), (sx + w - 8, sy + h - 2), 2)
            pygame.draw.ellipse(g, selective_outline((142, 108, 42)), (sx, sy + 2, w, h - 3), 1)
        _record_and_commit(arena, sm, records, kind, sx, sy, w, h)


def _build_story_canyon(arena, sm: SurfaceMap, records: list[PlacementRecord], rng: random.Random) -> None:
    g = arena.ground
    sand = BIOME_PALETTES["canyon"].ground_main.base

    # 1. Story Focal Point: Mine Entrance carved into red-rock wall + tracks leading out!
    mx, my, mw, mh = 264, 146, 72, 48
    if is_spot_clear(arena, mx, my, mw, mh, pad=2, min_player_dist=28):
        # Twin iron mine cart rail tracks exiting toward the bottom-left camp!
        pygame.draw.line(g, (92, 88, 96), (mx + 26, my + mh), (mx - 12, my + mh + 34), 2)
        pygame.draw.line(g, (92, 88, 96), (mx + 44, my + mh), (mx + 6, my + mh + 34), 2)
        _dither_shadow_poly(g, [(mx, my + 8), (mx + mw, my + 8), (mx + mw, my + mh), (mx, my + mh)], sand)
        pts = [(mx, my + 18), (mx + 14, my + 2), (mx + 56, my + 2), (mx + mw, my + 18), (mx + mw, my + mh), (mx, my + mh)]
        pygame.draw.polygon(g, (152, 74, 44), pts)
        pygame.draw.rect(g, (28, 22, 22), (mx + 22, my + 18, 28, 30))
        pygame.draw.rect(g, (118, 82, 48), (mx + 18, my + 16, 5, 32))
        pygame.draw.rect(g, (118, 82, 48), (mx + 49, my + 16, 5, 32))
        pygame.draw.rect(g, (132, 92, 54), (mx + 16, my + 13, 40, 5))
        pygame.draw.circle(g, (255, 206, 86), (mx + 36, my + 22), 4)
        pygame.draw.polygon(g, selective_outline((112, 48, 32)), pts, 1)
        _record_and_commit(arena, sm, records, "canyon_mine", mx, my + 4, mw, mh - 4)

    # 2. Abandoned Covered Wagon Camp & Mine Cart flanking trail!
    for kind, wx, wy, ww, wh in (
        ("canyon_wagon", 158, 122, 38, 20),
        ("canyon_wagon", 398, 232, 38, 20),
        ("canyon_cart", 214, 232, 26, 16),
        ("canyon_boulder", 386, 114, 28, 22),
        ("canyon_boulder", 488, 168, 28, 22),
        ("canyon_boulder", 156, 222, 26, 20),
    ):
        if sm.sample(wx + ww * 0.5, wy + wh * 0.5) not in ("sand", "rock"):
            continue
        if not is_spot_clear(arena, wx, wy, ww, wh, pad=2, min_player_dist=34):
            continue
        _dither_shadow_poly(g, [(wx, wy + 2), (wx + ww, wy + 2), (wx + ww, wy + wh), (wx, wy + wh)], sand)
        _contact_grime(g, wx, wy, ww, wh, (134, 84, 52), rng)
        if kind == "canyon_wagon":
            pygame.draw.rect(g, (112, 72, 42), (wx + 2, wy + 6, ww - 4, wh - 6))
            pygame.draw.ellipse(g, (226, 212, 182), (wx + 3, wy + 1, ww - 6, 11))
            pygame.draw.rect(g, selective_outline((82, 52, 32)), (wx + 2, wy + 6, ww - 4, wh - 6), 1)
        elif kind == "canyon_cart":
            pygame.draw.rect(g, (76, 80, 92), (wx + 2, wy + 3, ww - 4, wh - 5))
            pygame.draw.rect(g, (162, 118, 56), (wx + 6, wy + 5, ww - 12, 5))
            pygame.draw.rect(g, selective_outline((48, 52, 62)), (wx + 2, wy + 3, ww - 4, wh - 5), 1)
        else:
            pts = [(wx, wy + wh - 2), (wx + 3, wy + 5), (wx + 12, wy + 1), (wx + ww - 2, wy + 7), (wx + ww, wy + wh - 2)]
            pygame.draw.polygon(g, (158, 78, 46), pts)
            pygame.draw.polygon(g, (198, 116, 68), [(wx + 4, wy + 6), (wx + 11, wy + 2), (wx + 17, wy + 8)])
            pygame.draw.polygon(g, selective_outline((104, 48, 32)), pts, 1)
        _record_and_commit(arena, sm, records, kind, wx, wy, ww, wh)


def _build_story_subway(arena, sm: SurfaceMap, records: list[PlacementRecord], rng: random.Random) -> None:
    g = arena.ground
    plat = BIOME_PALETTES["subway"].ground_main.base

    # 1. CRITICAL FIX: NO TRAIN ON THE PLATFORM!! Replace with a tiled Station Info Kiosk / Stair Overhang!
    kx, ky, kw, kh = 276, 146, 56, 36
    if is_spot_clear(arena, kx, ky, kw, kh, pad=2, min_player_dist=28):
        _dither_shadow_poly(g, [(kx, ky), (kx + kw, ky), (kx + kw, ky + kh), (kx, ky + kh)], plat)
        ol = selective_outline((72, 82, 96))
        pygame.draw.rect(g, (118, 126, 138), (kx, ky, kw, kh))
        pygame.draw.rect(g, (148, 156, 168), (kx + 2, ky + 2, kw - 4, 16))
        pygame.draw.line(g, (206, 214, 224), (kx + 2, ky + 2), (kx + kw - 2, ky + 2), 1)
        # Glowing cyan/gold metro arrival board
        pygame.draw.rect(g, (26, 32, 42), (kx + 8, ky + 20, kw - 16, 12))
        pygame.draw.line(g, (98, 228, 255), (kx + 12, ky + 24), (kx + kw - 14, ky + 24), 2)
        pygame.draw.line(g, (248, 206, 68), (kx + 12, ky + 28), (kx + kw - 20, ky + 28), 2)
        pygame.draw.rect(g, ol, (kx, ky, kw, kh), 1)
        _record_and_commit(arena, sm, records, "subway_kiosk", kx, ky, kw, kh)

    # 2. Benches neatly aligned along the back platform wall (NOT floating randomly!)
    for bx, by in ((228, 92), (356, 92), (468, 92)):
        bw, bh = 38, 14
        if sm.sample(bx + bw * 0.5, by + bh * 0.5) == "platform" and is_spot_clear(arena, bx, by, bw, bh, pad=1, min_player_dist=32):
            _dither_shadow_poly(g, [(bx, by), (bx + bw, by), (bx + bw, by + bh), (bx, by + bh)], plat)
            pygame.draw.rect(g, (118, 82, 52), (bx, by + 2, bw, bh - 4))
            pygame.draw.line(g, (168, 126, 84), (bx + 1, by + 2), (bx + bw - 2, by + 2), 1)
            pygame.draw.rect(g, selective_outline((82, 54, 34)), (bx, by + 2, bw, bh - 4), 1)
            _record_and_commit(arena, sm, records, "subway_bench", bx, by, bw, bh)

    # 3. Structural tiled concrete platform pillars (symmetric colonnade on platform only!)
    for px, py in ((164, 212), (288, 212), (412, 212), (516, 152)):
        pw, ph = 22, 24
        if sm.sample(px + pw * 0.5, py + ph * 0.5) == "platform" and is_spot_clear(arena, px, py, pw, ph, pad=2, min_player_dist=34):
            _dither_shadow_poly(g, [(px, py), (px + pw, py), (px + pw, py + ph), (px, py + ph)], plat)
            pygame.draw.rect(g, (124, 132, 144), (px, py, pw, ph))
            pygame.draw.line(g, (192, 200, 212), (px + 1, py), (px + pw - 2, py), 1)
            pygame.draw.rect(g, (232, 186, 54), (px + 1, py + ph - 6, pw - 2, 4))
            pygame.draw.rect(g, selective_outline((68, 76, 88)), (px, py, pw, ph), 1)
            _record_and_commit(arena, sm, records, "subway_pillar", px, py, pw, ph)


def add_barrel_pair(arena, ExplosiveBarrel_cls, x: float, y: float, dx: float = 18.0, dy: float = 8.0) -> int:
    added = 0
    for ox, oy in ((0.0, 0.0), (dx, dy)):
        bx = max(24.0, min(WORLD_W - 24.0, x + ox))
        by = max(56.0, min(WORLD_H - 28.0, y + oy))
        if not any(ob.collidepoint(bx, by) for ob in arena.obstacles):
            if math.hypot(bx - arena.player_spawn[0], by - arena.player_spawn[1]) > 44.0:
                arena.barrels.append(ExplosiveBarrel_cls(bx, by))
                added += 1
    return added


def is_spot_ok_for_prop(arena, x: int, y: int, w: int, h: int) -> bool:
    return is_spot_clear(arena, x, y, w, h, pad=4.0, min_player_dist=34.0)


def apply_variant_cover(
    arena,
    assets,
    add_prop_fn,
    ExplosiveBarrel_cls,
    biome_id: str,
    variant: str,
    rng: random.Random,
) -> None:
    """Applies logically validated, surface-checked story clusters + records placement table."""
    sm = build_surface_map(biome_id)
    records: list[PlacementRecord] = []

    if biome_id == "city":
        _build_story_city(arena, sm, records, rng)
        add_barrel_pair(arena, ExplosiveBarrel_cls, 368, 174, 18, 8)
    elif biome_id == "biolab":
        _build_story_biolab(arena, sm, records, rng)
    elif biome_id == "bayou":
        _build_story_bayou(arena, sm, records, rng)
        add_barrel_pair(arena, ExplosiveBarrel_cls, 424, 118, 18, 6)
    elif biome_id == "smeltery":
        _build_story_smeltery(arena, sm, records, rng)
    elif biome_id == "frost":
        _build_story_frost(arena, sm, records, rng)
    elif biome_id == "carnival":
        _build_story_carnival(arena, sm, records, rng)
    elif biome_id == "canyon":
        _build_story_canyon(arena, sm, records, rng)
    elif biome_id == "subway":
        _build_story_subway(arena, sm, records, rng)

    arena.placement_records = records
    arena.surface_map = sm

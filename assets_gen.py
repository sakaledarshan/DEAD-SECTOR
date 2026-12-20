"""Procedural 16-bit top-down pixel-art sprite, prop, icon, and light generator."""

from __future__ import annotations

from pathlib import Path
import math
import random
from dataclasses import dataclass, field

import pygame

from settings import OUTLINE


# ---------------------------------------------------------------------------
# Core pixel-art helpers
# ---------------------------------------------------------------------------

def _new_surf(w: int, h: int) -> pygame.Surface:
    return pygame.Surface((w, h), pygame.SRCALPHA)


def _rect(s: pygame.Surface, color: tuple[int, ...], x: int, y: int, w: int, h: int) -> None:
    if w > 0 and h > 0:
        pygame.draw.rect(s, color, (int(x), int(y), int(w), int(h)))


def _ellipse(s: pygame.Surface, color: tuple[int, ...], x: int, y: int, w: int, h: int) -> None:
    if w > 0 and h > 0:
        pygame.draw.ellipse(s, color, (int(x), int(y), int(w), int(h)))


def _px(s: pygame.Surface, color: tuple[int, ...], x: int, y: int) -> None:
    ix, iy = int(x), int(y)
    if 0 <= ix < s.get_width() and 0 <= iy < s.get_height():
        s.set_at((ix, iy), color)


def _line(s: pygame.Surface, color: tuple[int, ...], x0: int, y0: int, x1: int, y1: int, width: int = 1) -> None:
    pygame.draw.line(s, color, (int(x0), int(y0)), (int(x1), int(y1)), width)


def add_outline(surf: pygame.Surface, color: tuple[int, int, int] = OUTLINE, pad: int = 1) -> pygame.Surface:
    """Returns a copy padded by `pad` px with a crisp 4-neighbor dark pixel outline."""
    w, h = surf.get_size()
    out = _new_surf(w + pad * 2, h + pad * 2)
    mask = pygame.mask.from_surface(surf, threshold=20)
    outline_surf = mask.to_surface(setcolor=(color[0], color[1], color[2], 255), unsetcolor=(0, 0, 0, 0))
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        out.blit(outline_surf, (pad + dx, pad + dy))
    out.blit(surf, (pad, pad))
    return out


def _from_grid(
    grid: list[str],
    palette: dict[str, tuple[int, int, int]],
    ox: int = 0,
    oy: int = 0,
    surf: pygame.Surface | None = None,
) -> pygame.Surface:
    """Blits an ASCII pixel-art grid onto a surface using a color palette."""
    h = len(grid)
    w = max(len(row) for row in grid) if h else 0
    s = surf if surf is not None else _new_surf(w + ox, h + oy)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            col = palette.get(ch)
            if col is not None:
                _px(s, (*col, 255), ox + x, oy + y)
    return s


def add_tinted_outline(
    surf: pygame.Surface,
    factor: float = 0.34,
    blue_shift: int = 16,
    pad: int = 1,
) -> pygame.Surface:
    """4-neighbor selective outline tinted by the adjacent pixel (hue-shifted cool)."""
    w, h = surf.get_size()
    out = _new_surf(w + pad * 2, h + pad * 2)
    for y in range(h):
        for x in range(w):
            r, g, b, a = surf.get_at((x, y))
            if a <= 20:
                continue
            oc = (
                max(10, int(r * factor)),
                max(10, int(g * factor)),
                min(255, max(16, int(b * factor) + blue_shift)),
                255,
            )
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < w and 0 <= ny < h) or surf.get_at((nx, ny))[3] <= 20:
                    out.set_at((nx + pad, ny + pad), oc)
    out.blit(surf, (pad, pad))
    return out


def add_grit(surf: pygame.Surface, seed: int, strength: int = 10) -> pygame.Surface:
    """Deterministic checkerboard pixel-art texture pass for weathered surfaces."""
    rng = random.Random(seed)
    out = surf.copy()
    w, h = out.get_size()
    for y in range(h):
        for x in range(w):
            r, g, b, a = out.get_at((x, y))
            if a > 20 and (x + y) % 2 == 0 and rng.random() < 0.38:
                d = rng.randint(-strength, strength)
                out.set_at(
                    (x, y),
                    (
                        max(0, min(255, r + d)),
                        max(0, min(255, g + d)),
                        max(0, min(255, b + d)),
                        a,
                    ),
                )
    return out


def make_flash(surf: pygame.Surface) -> pygame.Surface:
    """Returns a solid bright-white silhouette for 2-frame hit flashes."""
    mask = pygame.mask.from_surface(surf, threshold=20)
    return mask.to_surface(setcolor=(255, 250, 240, 255), unsetcolor=(0, 0, 0, 0))


def make_shadow(w: int, h: int, alpha: int = 105) -> pygame.Surface:
    s = _new_surf(w, h)
    pygame.draw.ellipse(s, (10, 12, 16, alpha), (0, 0, w, h))
    return s


def make_glow(radius: int, color: tuple[int, int, int], strength: float = 1.0) -> pygame.Surface:
    """Pre-baked soft radial light sprite for BLEND_RGB_ADD."""
    size = radius * 2
    s = pygame.Surface((size, size))
    s.fill((0, 0, 0))
    cx, cy = radius, radius
    steps = max(12, min(28, radius // 2))
    for i in range(steps, 0, -1):
        t = i / steps
        r = max(1, int(radius * t))
        falloff = (1.0 - t) ** 1.75 * strength
        c = (
            min(255, int(color[0] * falloff)),
            min(255, int(color[1] * falloff)),
            min(255, int(color[2] * falloff)),
        )
        pygame.draw.circle(s, c, (cx, cy), r)
    return s


# ---------------------------------------------------------------------------
# Character / humanoid pixel builder
# ---------------------------------------------------------------------------

def _draw_humanoid(
    s: pygame.Surface,
    ox: int,
    oy: int,
    *,
    frame: int = 0,
    skin: tuple[int, int, int] = (128, 158, 92),
    skin_hi: tuple[int, int, int] = (158, 188, 116),
    skin_dk: tuple[int, int, int] = (86, 110, 62),
    shirt: tuple[int, int, int] = (112, 102, 78),
    shirt_hi: tuple[int, int, int] = (142, 130, 102),
    shirt_dk: tuple[int, int, int] = (74, 66, 52),
    pants: tuple[int, int, int] = (64, 72, 86),
    boots: tuple[int, int, int] = (46, 40, 38),
    eye: tuple[int, int, int] = (232, 232, 198),
    arms_forward: bool = True,
    lean: int = 0,
    bulky: int = 0,
    tall: int = 0,
) -> None:
    """Draws a crisp 16-bit side-3/4 top-down humanoid facing right."""
    step = -1 if frame % 2 == 0 else 1
    bob = 0 if frame % 2 == 0 else -1
    y0 = oy + bob
    bw = 8 + bulky * 2
    bx = ox - bw // 2

    # Boots & legs
    leg_y = y0 + 13 + tall
    _rect(s, pants, ox - 3 + step, leg_y, 3, 4)
    _rect(s, boots, ox - 3 + step, leg_y + 3, 4, 2)
    _rect(s, pants, ox + 1 - step, leg_y, 3, 4)
    _rect(s, boots, ox + 1 - step, leg_y + 3, 4, 2)

    # Torso
    ty = y0 + 7
    th = 7 + tall
    _rect(s, shirt_dk, bx + lean, ty, bw, th)
    _rect(s, shirt, bx + lean, ty, bw - 1, th - 1)
    _rect(s, shirt_hi, bx + lean + 1, ty, max(2, bw - 4), 2)

    # Head
    hx = ox - 3 + lean - bulky // 2
    hw = 7 + bulky
    hy = y0 + 1
    _rect(s, skin_dk, hx, hy, hw, 6)
    _rect(s, skin, hx, hy, hw - 1, 5)
    _rect(s, skin_hi, hx + 1, hy, hw - 3, 2)
    # Eyes (facing right)
    _px(s, eye, hx + hw - 2, hy + 2)
    _px(s, (22, 22, 26), hx + hw - 2, hy + 4)

    # Arms
    if arms_forward:
        arm_y1 = ty + 1 + (1 if frame % 2 == 1 else 0)
        arm_y2 = ty + 3 - (1 if frame % 2 == 1 else 0)
        _rect(s, shirt_dk, bx + bw + lean - 1, arm_y1, 4, 2)
        _rect(s, skin, bx + bw + lean + 2, arm_y1, 3, 2)
        _rect(s, shirt, bx + bw + lean - 1, arm_y2, 4, 2)
        _rect(s, skin_hi, bx + bw + lean + 2, arm_y2, 3, 2)


# ---------------------------------------------------------------------------
# Player survivor sprites
# ---------------------------------------------------------------------------

def _build_player_frames() -> tuple[list[pygame.Surface], pygame.Surface]:
    pal = {
        "c": (76, 52, 38),    # cap shadow (cool brown)
        "C": (122, 86, 54),   # cap mid
        "h": (162, 122, 76),  # cap highlight
        "s": (176, 128, 98),  # skin shadow
        "S": (222, 178, 140), # skin mid
        "f": (244, 206, 168), # skin highlight
        "e": (28, 24, 30),    # eye / dark detail
        "k": (58, 44, 34),    # leather / belt / strap
        "b": (236, 198, 84),  # brass shells & buckle
        "j": (104, 76, 48),   # jacket shadow
        "J": (152, 114, 68),  # jacket mid
        "L": (188, 148, 92),  # jacket highlight
        "p": (78, 86, 62),    # backpack olive
        "P": (106, 116, 82),  # backpack highlight
        "d": (38, 60, 98),    # jeans shadow
        "D": (62, 92, 138),   # jeans mid
        "B": (68, 44, 32),    # boot leather
        "T": (96, 66, 46),    # boot highlight
    }

    upper = [
        ".....chhhC........",
        "....cCCCCCh.......",
        "....cCCCCCCcC.....",
        ".....eSSffS.......",
        ".....sSSSeS.......",
        "......sssS........",
        "...PpjLLJLj.......",
        "...PpkbJJJLL......",
        "...ppjkbJJJL......",
        "...ppjJkbJJj......",
        "....pjJJkbJj......",
        ".....kkkkbkk......",
    ]

    legs_by_frame = [
        # Frame 0: left forward, right back
        [
            "....dDD..dDD......",
            "...dDD....dDD.....",
            "...dD......dD.....",
            "..BTTB....BTTB....",
        ],
        # Frame 1: passing
        [
            ".....dDDdDD.......",
            ".....dDDdDD.......",
            ".....dD..dD.......",
            ".....BTB.BTB......",
        ],
        # Frame 2: right forward, left back
        [
            ".....dDDdDD.......",
            "....dDD..dDD......",
            "....dD....dD......",
            "...BTTB...BTTB....",
        ],
        # Frame 3: passing
        [
            ".....dDDdDD.......",
            ".....dDDdDD.......",
            ".....dD..dD.......",
            ".....BTB.BTB......",
        ],
    ]

    frames: list[pygame.Surface] = []
    for f in range(4):
        s = _new_surf(18, 18)
        bob = (0, -1, 0, -1)[f]
        _from_grid(upper, pal, ox=0, oy=1 + bob, surf=s)
        _from_grid(legs_by_frame[f], pal, ox=0, oy=13, surf=s)
        frames.append(add_tinted_outline(s))

    # Curled combat roll / dash frame
    roll_grid = [
        "......cChhC.......",
        "....cCCJJJCC......",
        "...pJLLJJJJLJ.....",
        "..ppJkbJJJJLLj....",
        "..ppJJkbJJJLLj....",
        "...dDDkkkkJJj.....",
        "...dDDDddDDj......",
        "....BTT..BTT......",
    ]
    roll = _new_surf(18, 18)
    _from_grid(roll_grid, pal, ox=0, oy=5, surf=roll)
    return frames, add_tinted_outline(roll)


def _build_world_weapons() -> dict[str, pygame.Surface]:
    weapons: dict[str, pygame.Surface] = {}

    # Pistol (right-facing, centered vertically)
    p = _new_surf(14, 8)
    _rect(p, (88, 94, 108), 3, 2, 7, 2)
    _rect(p, (152, 160, 176), 4, 2, 5, 1)
    _rect(p, (68, 54, 44), 3, 4, 2, 3)
    weapons["pistol"] = add_outline(p)

    # Shotgun (wood stock + steel barrel + pump)
    sg = _new_surf(22, 9)
    _rect(sg, (132, 78, 42), 1, 3, 6, 3)      # stock
    _rect(sg, (164, 100, 56), 2, 3, 4, 1)
    _rect(sg, (76, 82, 92), 6, 2, 13, 2)      # barrel
    _rect(sg, (152, 162, 176), 7, 2, 11, 1)
    _rect(sg, (128, 76, 40), 11, 4, 5, 2)     # pump
    _rect(sg, (52, 56, 64), 18, 2, 2, 2)      # muzzle
    weapons["shotgun"] = add_outline(sg)

    # Assault rifle
    ar = _new_surf(24, 10)
    _rect(ar, (108, 66, 38), 1, 3, 5, 3)      # stock
    _rect(ar, (62, 68, 78), 5, 3, 10, 3)      # receiver
    _rect(ar, (138, 146, 160), 6, 3, 8, 1)
    _rect(ar, (52, 56, 66), 14, 3, 7, 2)      # barrel
    _rect(ar, (84, 90, 102), 14, 3, 5, 1)
    _rect(ar, (66, 72, 82), 9, 6, 2, 3)       # mag
    _rect(ar, (112, 72, 42), 6, 6, 2, 2)      # grip
    _rect(ar, (48, 52, 62), 7, 1, 5, 2)       # sight rail
    weapons["rifle"] = add_outline(ar)

    # Spiked baseball bat (right-facing, leather wrap + wood barrel + gleaming steel spikes)
    bat = _new_surf(26, 12)
    _rect(bat, (54, 40, 34), 1, 5, 6, 2)       # leather handle grip
    _rect(bat, (132, 86, 46), 7, 5, 5, 2)      # tapered neck
    _rect(bat, (166, 114, 62), 12, 4, 10, 4)   # thick wooden barrel
    _rect(bat, (206, 154, 92), 13, 4, 8, 1)    # wood highlight
    _rect(bat, (124, 78, 42), 21, 5, 2, 2)     # rounded tip
    # Dark steel bands / blood stains
    _rect(bat, (148, 36, 36), 19, 5, 2, 2)
    # Gleaming metal nails / spikes protruding from barrel
    for sx in (14, 17, 20):
        _line(bat, (196, 206, 218), sx, 4, sx + 1, 1, 1)
        _px(bat, (242, 248, 255), sx + 1, 1)
        _line(bat, (196, 206, 218), sx, 7, sx + 1, 10, 1)
        _px(bat, (242, 248, 255), sx + 1, 10)
    weapons["bat"] = add_outline(bat)

    return weapons


def _build_hud_weapon_icons() -> dict[str, pygame.Surface]:
    """Larger crisp retro icons matching the top-right HUD of the reference images."""
    icons: dict[str, pygame.Surface] = {}

    # Pistol HUD icon
    p = _new_surf(28, 16)
    _rect(p, (84, 92, 106), 6, 3, 16, 4)
    _rect(p, (166, 178, 194), 7, 3, 14, 1)
    _rect(p, (56, 62, 72), 6, 7, 11, 2)
    _rect(p, (98, 64, 40), 7, 7, 5, 7)
    _rect(p, (136, 92, 58), 8, 8, 2, 5)
    icons["pistol"] = add_outline(p)

    # Shotgun HUD icon
    sg = _new_surf(44, 16)
    _rect(sg, (118, 68, 34), 1, 7, 12, 5)
    _rect(sg, (162, 98, 52), 2, 7, 10, 2)
    _rect(sg, (74, 80, 92), 11, 4, 29, 3)
    _rect(sg, (164, 176, 192), 12, 4, 27, 1)
    _rect(sg, (52, 56, 66), 11, 7, 11, 3)
    _rect(sg, (124, 72, 36), 21, 7, 11, 3)
    _rect(sg, (164, 98, 52), 22, 7, 9, 1)
    _rect(sg, (90, 96, 108), 32, 7, 8, 2)
    icons["shotgun"] = add_outline(sg)

    # Rifle HUD icon
    ar = _new_surf(44, 16)
    _rect(ar, (108, 64, 34), 1, 5, 10, 5)
    _rect(ar, (148, 88, 48), 2, 5, 8, 2)
    _rect(ar, (58, 64, 74), 10, 5, 20, 4)
    _rect(ar, (144, 154, 170), 11, 5, 18, 1)
    _rect(ar, (50, 54, 64), 29, 5, 13, 2)
    _rect(ar, (112, 118, 132), 29, 5, 10, 1)
    _rect(ar, (124, 78, 42), 22, 6, 7, 3)  # handguard
    _rect(ar, (72, 78, 90), 18, 9, 3, 5)   # mag
    _rect(ar, (86, 92, 104), 17, 10, 2, 3)
    _rect(ar, (108, 64, 34), 12, 9, 3, 4)  # grip
    _rect(ar, (48, 52, 62), 14, 2, 9, 3)   # carry handle
    _px(ar, (128, 136, 152), 15, 2)
    _px(ar, (128, 136, 152), 21, 2)
    icons["rifle"] = add_outline(ar)

    # Tiny grenade icon for HUD counter
    gr = _new_surf(8, 10)
    _ellipse(gr, (74, 96, 56), 1, 3, 6, 6)
    _rect(gr, (116, 146, 84), 2, 4, 3, 2)
    _rect(gr, (168, 172, 182), 3, 1, 2, 2)
    _px(gr, (226, 208, 102), 5, 2)
    icons["grenade"] = add_outline(gr)

    # Spiked baseball bat HUD icon
    bh = _new_surf(44, 16)
    _rect(bh, (62, 44, 36), 2, 7, 11, 3)       # taped handle
    _rect(bh, (124, 78, 42), 13, 6, 9, 4)      # shaft
    _rect(bh, (168, 116, 64), 22, 5, 17, 6)    # thick barrel
    _rect(bh, (212, 162, 98), 23, 5, 15, 2)    # wood grain highlight
    _rect(bh, (158, 36, 36), 34, 6, 3, 3)      # grit/blood smear
    # Sharp steel spikes jutting out both sides
    for sx in (25, 30, 35):
        _line(bh, (196, 206, 220), sx, 5, sx + 1, 1, 1)
        _px(bh, (244, 250, 255), sx + 1, 1)
        _line(bh, (196, 206, 220), sx + 1, 10, sx + 2, 14, 1)
        _px(bh, (244, 250, 255), sx + 2, 14)
    icons["bat"] = add_outline(bh)

    # SMG (compact frame + long stick mag)
    smg = _new_surf(36, 16)
    _rect(smg, (72, 78, 92), 6, 4, 20, 4)
    _rect(smg, (164, 174, 190), 7, 4, 18, 1)
    _rect(smg, (52, 58, 68), 26, 5, 6, 2)
    _rect(smg, (88, 96, 110), 17, 8, 3, 6)  # stick mag
    _rect(smg, (62, 66, 76), 10, 8, 3, 5)   # grip
    icons["smg"] = add_outline(smg)

    # Revolver (long barrel + brass cylinder + curved grip)
    rev = _new_surf(32, 16)
    _rect(rev, (112, 118, 132), 11, 3, 18, 3)
    _rect(rev, (206, 214, 226), 12, 3, 16, 1)
    _rect(rev, (198, 158, 66), 8, 4, 5, 5)   # brass cylinder
    _rect(rev, (118, 72, 38), 4, 7, 5, 6)    # wood grip
    _rect(rev, (158, 102, 56), 5, 8, 2, 4)
    icons["revolver"] = add_outline(rev)

    # Double-Barrel Shotgun (wide wood stock + twin parallel barrels)
    db = _new_surf(44, 16)
    _rect(db, (124, 68, 32), 1, 7, 13, 5)
    _rect(db, (176, 104, 52), 2, 7, 10, 2)
    _rect(db, (64, 70, 80), 13, 4, 28, 3)
    _rect(db, (186, 196, 212), 14, 4, 26, 1)
    _rect(db, (48, 52, 62), 13, 7, 28, 2)
    _rect(db, (124, 72, 34), 19, 8, 11, 2)
    icons["double_barrel"] = add_outline(db)

    # Crossbow (wood stock + wide steel bow limbs + bolt tip)
    xb = _new_surf(44, 16)
    _rect(xb, (122, 78, 42), 2, 6, 30, 3)
    _rect(xb, (168, 114, 62), 3, 6, 26, 1)
    _line(xb, (148, 164, 182), 28, 2, 34, 7, 2)
    _line(xb, (148, 164, 182), 28, 13, 34, 8, 2)
    _rect(xb, (218, 232, 246), 31, 7, 10, 2)  # loaded bolt
    _px(xb, (244, 250, 255), 41, 7)
    icons["crossbow"] = add_outline(xb)

    # Flamethrower (orange fuel canister + nozzle + pilot flame)
    fl = _new_surf(44, 16)
    _rect(fl, (232, 104, 28), 3, 7, 14, 6)    # orange fuel tank
    _rect(fl, (255, 168, 62), 5, 8, 10, 2)
    _rect(fl, (74, 78, 88), 10, 4, 26, 4)
    _rect(fl, (146, 154, 168), 12, 4, 22, 1)
    _rect(fl, (255, 138, 36), 36, 4, 5, 4)    # pilot flame
    _rect(fl, (255, 236, 118), 37, 5, 3, 2)
    icons["flamethrower"] = add_outline(fl)

    # Minigun (heavy chassis + 3 rotary barrels + ammo drum)
    mg = _new_surf(44, 16)
    _rect(mg, (58, 64, 74), 2, 4, 16, 8)
    _rect(mg, (108, 116, 128), 4, 4, 12, 2)
    _rect(mg, (162, 132, 54), 8, 10, 8, 5)    # brass ammo drum
    for by in (4, 7, 10):
        _rect(mg, (88, 96, 110), 18, by, 24, 2)
        _rect(mg, (168, 178, 194), 19, by, 20, 1)
    _rect(mg, (44, 48, 58), 32, 4, 3, 8)
    icons["minigun"] = add_outline(mg)

    # Railgun (long sleek hull + bright cyan magnetic coils)
    rg = _new_surf(44, 16)
    _rect(rg, (52, 62, 76), 2, 4, 20, 7)
    _rect(rg, (92, 106, 124), 4, 4, 16, 2)
    _rect(rg, (64, 76, 92), 22, 3, 20, 3)     # upper rail
    _rect(rg, (64, 76, 92), 22, 9, 20, 3)     # lower rail
    _rect(rg, (98, 232, 255), 14, 6, 26, 3)   # glowing cyan core
    _rect(rg, (218, 252, 255), 18, 7, 22, 1)
    icons["railgun"] = add_outline(rg)

    # Arc Gun (tesla prongs + electric cyan coil rings)
    ag = _new_surf(44, 16)
    _rect(ag, (62, 70, 86), 2, 5, 19, 6)
    _rect(ag, (124, 138, 158), 4, 5, 15, 2)
    for cx_c in (22, 28, 34):
        _rect(ag, (82, 212, 248), cx_c, 3, 3, 10)
        _px(ag, (226, 252, 255), cx_c + 1, 7)
    _rect(ag, (182, 246, 255), 37, 6, 5, 3)
    icons["arc_gun"] = add_outline(ag)

    return icons


# ---------------------------------------------------------------------------
# All 18 enemy sprite builders
# ---------------------------------------------------------------------------

def _build_enemies() -> tuple[dict[str, list[pygame.Surface]], dict[str, list[pygame.Surface]], dict[str, pygame.Surface]]:
    anims: dict[str, list[pygame.Surface]] = {}
    flashes: dict[str, list[pygame.Surface]] = {}
    extras: dict[str, pygame.Surface] = {}

    def register(name: str, frames: list[pygame.Surface]) -> None:
        anims[name] = frames
        flashes[name] = [make_flash(fr) for fr in frames]

    # 1. Shambler (4-frame asymmetrical dragging walk, torn shirt & exposed ribs)
    shambler_pal = {
        "k": (62, 86, 52),    # rotting skin shadow (cool tint)
        "g": (114, 152, 84),  # rotting skin mid
        "G": (156, 194, 114), # rotting skin highlight
        "e": (244, 242, 188), # pale glowing eye
        "m": (42, 24, 28),    # hollow mouth / socket
        "r": (146, 36, 38),   # blood stain / rib wound
        "s": (68, 60, 50),    # tattered shirt shadow
        "S": (108, 98, 76),   # tattered shirt mid
        "H": (142, 130, 100), # tattered shirt highlight
        "p": (48, 56, 70),    # pants shadow
        "P": (72, 82, 98),    # pants mid
        "b": (40, 34, 34),    # worn boots
    }
    shambler_upper = [
        "......kGGg........",
        ".....kGGGGk.......",
        ".....kggmeG.......",
        ".....kggmmg.......",
        "....sHHSSsk.......",
        "...sHSSSrSSggG....",
        "...sSSSrSSs..gg...",
        "...sSSssSSSggg....",
        "....ss..ssS.......",
    ]
    shambler_legs = [
        ["....pP...pP.......", "...pP....pP.......", "...bb....bb......."],
        ["....pP..pP........", "....pP..pP........", "....bb..bb........"],
        [".....pP.pP........", "....pP...pP.......", "....bb...bb......."],
        ["....pP..pP........", "....pP..pP........", "....bb..bb........"],
    ]
    fr = []
    for i in range(4):
        s = _new_surf(18, 16)
        bob = 0 if i % 2 == 0 else -1
        arm_shift = 1 if i in (1, 2) else 0
        _from_grid(shambler_upper, shambler_pal, ox=0, oy=2 + bob, surf=s)
        if arm_shift:
            _px(s, (*shambler_pal["G"], 255), 14, 7 + bob)
        _from_grid(shambler_legs[i], shambler_pal, ox=0, oy=11, surf=s)
        fr.append(add_tinted_outline(s))
    register("shambler", fr)

    # 2. Street Runner (City Streets)
    fr = []
    for i in range(2):
        s = _new_surf(20, 22)
        _draw_humanoid(
            s, 8, 3, frame=i, lean=2,
            skin=(134, 162, 92), skin_hi=(168, 196, 122), skin_dk=(86, 112, 62),
            shirt=(148, 62, 54), shirt_hi=(184, 88, 76), shirt_dk=(96, 36, 32),
            pants=(54, 58, 68), eye=(255, 226, 98),
        )
        fr.append(add_outline(s))
    register("runner", fr)

    # 3. Hazmat Zombie (Bio-Lab)
    fr = []
    for i in range(2):
        s = _new_surf(22, 24)
        _draw_humanoid(
            s, 10, 3, frame=i,
            skin=(214, 182, 52), skin_hi=(246, 218, 92), skin_dk=(146, 118, 28),
            shirt=(208, 174, 46), shirt_hi=(242, 210, 82), shirt_dk=(138, 112, 26),
            pants=(172, 142, 36), boots=(52, 52, 56), eye=(78, 214, 232),
        )
        # Gas mask visor & filter canister
        _rect(s, (38, 46, 56), 11, 5 + (0 if i == 0 else -1), 3, 2)
        _px(s, (108, 238, 248), 12, 5 + (0 if i == 0 else -1))
        _rect(s, (62, 68, 76), 12, 7 + (0 if i == 0 else -1), 2, 2)
        fr.append(add_outline(s))
    register("hazmat", fr)

    # 4. Lab-Coat Runner (Bio-Lab)
    fr = []
    for i in range(2):
        s = _new_surf(20, 22)
        _draw_humanoid(
            s, 8, 3, frame=i, lean=2,
            skin=(138, 168, 118), skin_hi=(174, 204, 148), skin_dk=(92, 118, 78),
            shirt=(210, 218, 222), shirt_hi=(238, 244, 248), shirt_dk=(146, 158, 166),
            pants=(64, 86, 98), eye=(244, 102, 82),
        )
        # Blood splatter on lab coat
        _px(s, (168, 28, 32), 10, 12)
        _px(s, (168, 28, 32), 11, 13)
        fr.append(add_outline(s))
    register("lab_runner", fr)

    # 5. Bloated Toxic Zombie (4-frame wide bulbous silhouette + pulsing acid boils)
    bloat_pal_base = {
        "k": (46, 84, 38),    # deep shadow skin
        "g": (88, 148, 60),   # mid skin
        "G": (132, 198, 84),  # highlight skin
        "e": (224, 255, 118), # toxic eye
        "m": (34, 48, 28),    # jaw
        "r": (46, 56, 48),    # shredded rags
        "R": (72, 86, 72),    # rag highlight
        "a": (132, 234, 48),  # acid boil mid
        "A": (208, 255, 118), # acid boil core
        "p": (38, 52, 46),    # pants
        "b": (32, 34, 36),    # boots
    }
    bloat_body = [
        "........kGGg..........",
        ".......kGGGGk.........",
        "......kggmeGg.........",
        ".....kRRgggggk........",
        "...kGGggRggGGgg.......",
        "..kGGaAgGGgggGGgk.....",
        "..kgGAAgGGaAggggGG....",
        ".kgggaagGGAAgGgggG....",
        ".kgGGggGGaagGGggrr....",
        ".kgggaagGGGGggrRr.....",
        "..kggGGgGGaAgggg......",
        "...krrrggggggrr.......",
        "....krrrrrrrrk........",
    ]
    bloat_legs = [
        ["....ppP....ppP........", "...ppP.....ppP........", "...bbb.....bbb........"],
        [".....ppP..ppP.........", ".....ppP..ppP.........", ".....bbb..bbb........."],
        [".....ppP...ppP........", "....ppP.....ppP.......", "....bbb.....bbb......."],
        [".....ppP..ppP.........", ".....ppP..ppP.........", ".....bbb..bbb........."],
    ]
    fr = []
    for i in range(4):
        pal = dict(bloat_pal_base)
        if i in (1, 2):
            pal["a"] = (158, 252, 62)
            pal["A"] = (242, 255, 192)
        s = _new_surf(22, 20)
        bob = 0 if i % 2 == 0 else -1
        _from_grid(bloat_body, pal, ox=0, oy=2 + bob, surf=s)
        _from_grid(bloat_legs[i], pal, ox=0, oy=15, surf=s)
        fr.append(add_tinted_outline(add_grit(s, seed=500 + i, strength=7)))
    register("bloated", fr)

    # 6. Drowned Zombie (Dead Bayou)
    fr = []
    for i in range(2):
        s = _new_surf(20, 22)
        _draw_humanoid(
            s, 9, 2, frame=i,
            skin=(112, 142, 118), skin_hi=(146, 178, 152), skin_dk=(68, 92, 74),
            shirt=(78, 94, 72), shirt_hi=(104, 124, 96), shirt_dk=(48, 62, 46),
            pants=(48, 62, 76), eye=(218, 242, 186),
        )
        fr.append(add_outline(s))
    register("drowned", fr)

    # 7. Bog Zombie (Dead Bayou)
    fr = []
    for i in range(2):
        s = _new_surf(24, 24)
        _draw_humanoid(
            s, 11, 2, frame=i, bulky=2, tall=1,
            skin=(118, 144, 76), skin_hi=(158, 186, 102), skin_dk=(66, 86, 42),
            shirt=(76, 98, 52), shirt_hi=(112, 138, 74), shirt_dk=(48, 64, 32),
            pants=(56, 66, 44), eye=(252, 206, 86),
        )
        # Hanging swamp moss
        _px(s, (88, 146, 64), 8, 8)
        _px(s, (88, 146, 64), 8, 9)
        _px(s, (108, 166, 78), 14, 9)
        fr.append(add_outline(s))
    register("bog", fr)

    # 8. Mutant Swamp Alligator (Dead Bayou) — long horizontal sprite facing right!
    fr = []
    for i in range(2):
        s = _new_surf(38, 18)
        tail_y = 7 + (1 if i == 0 else -1)
        # Tail
        _rect(s, (68, 86, 56), 1, tail_y, 9, 4)
        _rect(s, (98, 118, 78), 2, tail_y, 7, 2)
        # Back ridges
        for rx in (4, 8, 12, 16, 20, 24):
            _px(s, (52, 66, 44), rx, 5)
            _px(s, (118, 136, 92), rx, 6)
        # Body
        _ellipse(s, (74, 92, 60), 9, 6, 18, 7)
        _ellipse(s, (104, 124, 82), 11, 6, 14, 4)
        # Stubby legs
        leg_off = 1 if i == 0 else -1
        _rect(s, (62, 78, 50), 12 + leg_off, 12, 3, 3)
        _rect(s, (62, 78, 50), 21 - leg_off, 12, 3, 3)
        # Snout & jaws (second frame opens wide!)
        jaw_open = 2 if i == 1 else 0
        _rect(s, (84, 102, 68), 24, 6 - jaw_open // 2, 12, 4)
        _rect(s, (118, 138, 92), 25, 6 - jaw_open // 2, 10, 2)
        _rect(s, (68, 84, 56), 25, 10 + jaw_open, 10, 2)
        # Teeth & glowing red eye
        for tx in (28, 31, 34):
            _px(s, (242, 238, 224), tx, 10)
            if jaw_open:
                _px(s, (242, 238, 224), tx - 1, 11)
        if jaw_open:
            _rect(s, (166, 52, 54), 26, 9, 7, 2)
        _px(s, (255, 68, 42), 26, 7 - jaw_open // 2)
        fr.append(add_outline(s))
    register("gator", fr)

    # 9. Welder Zombie (Smeltery) + unmasked extra frame
    fr = []
    for i in range(2):
        s = _new_surf(22, 24)
        _draw_humanoid(
            s, 10, 3, frame=i,
            skin=(124, 146, 88), skin_hi=(152, 176, 112), skin_dk=(78, 96, 58),
            shirt=(136, 96, 68), shirt_hi=(168, 124, 92), shirt_dk=(88, 60, 42),
            pants=(62, 68, 78),
        )
        bob = 0 if i == 0 else -1
        # Iron welding mask covering face
        _rect(s, (64, 68, 78), 8, 3 + bob, 7, 6)
        _rect(s, (108, 116, 128), 9, 3 + bob, 5, 2)
        _rect(s, (24, 28, 36), 11, 5 + bob, 3, 2)
        _px(s, (255, 174, 68), 12, 5 + bob)
        fr.append(add_outline(s))
    register("welder", fr)

    # Unmasked welder variant
    unmasked = _new_surf(22, 24)
    _draw_humanoid(
        unmasked, 10, 3, frame=0,
        skin=(124, 146, 88), skin_hi=(152, 176, 112), skin_dk=(78, 96, 58),
        shirt=(136, 96, 68), shirt_hi=(168, 124, 92), shirt_dk=(88, 60, 42),
        pants=(62, 68, 78), eye=(255, 198, 92),
    )
    extras["welder_unmasked"] = add_outline(unmasked)

    # 10. Scrap Crawler (Smeltery) — hunched low fast undead
    fr = []
    for i in range(2):
        s = _new_surf(22, 16)
        off = 1 if i == 0 else -1
        _ellipse(s, (88, 76, 68), 4, 6, 10, 6)
        _ellipse(s, (124, 108, 96), 5, 6, 7, 4)
        # Head forward
        _rect(s, (118, 146, 86), 12, 5, 5, 5)
        _px(s, (255, 198, 88), 15, 7)
        # Rebar / scrap claw arms
        _line(s, (148, 152, 164), 13, 9, 19, 11 + off, 2)
        _line(s, (148, 152, 164), 6, 10, 2, 12 - off, 2)
        fr.append(add_outline(s))
    register("crawler", fr)

    # 11. Molten-Core Juggernaut (Smeltery) — huge dark magma brute
    fr = []
    for i in range(2):
        s = _new_surf(30, 32)
        _draw_humanoid(
            s, 14, 3, frame=i, bulky=4, tall=4,
            skin=(72, 62, 60), skin_hi=(104, 88, 84), skin_dk=(42, 36, 36),
            shirt=(62, 54, 54), shirt_hi=(96, 80, 76), shirt_dk=(38, 32, 34),
            pants=(48, 42, 42), eye=(255, 206, 64),
        )
        bob = 0 if i == 0 else -1
        # Glowing molten lava cracks on torso & shoulders
        _line(s, (255, 112, 24), 11, 11 + bob, 16, 17 + bob, 2)
        _line(s, (255, 214, 68), 12, 12 + bob, 15, 16 + bob, 1)
        _line(s, (255, 124, 28), 18, 11 + bob, 14, 15 + bob, 1)
        _px(s, (255, 232, 102), 14, 14 + bob)
        _px(s, (255, 142, 38), 9, 15 + bob)
        _px(s, (255, 142, 38), 19, 15 + bob)
        fr.append(add_outline(s))
    register("juggernaut", fr)

    # 12. Parka Explorer (Frost Base)
    fr = []
    for i in range(2):
        s = _new_surf(22, 24)
        _draw_humanoid(
            s, 10, 3, frame=i,
            skin=(136, 162, 168), skin_hi=(174, 202, 208), skin_dk=(88, 112, 118),
            shirt=(212, 112, 46), shirt_hi=(242, 148, 78), shirt_dk=(142, 68, 26),
            pants=(56, 72, 98), boots=(68, 52, 40),
        )
        bob = 0 if i == 0 else -1
        # Fur-lined hood rim & snow goggles
        _rect(s, (218, 224, 232), 7, 4 + bob, 2, 5)
        _rect(s, (88, 196, 232), 11, 5 + bob, 3, 2)
        _px(s, (186, 242, 255), 12, 5 + bob)
        fr.append(add_outline(s))
    register("parka", fr)

    # 13. Ice-Crystal Brute (Frost Base)
    fr = []
    for i in range(2):
        s = _new_surf(28, 30)
        _draw_humanoid(
            s, 13, 5, frame=i, bulky=3, tall=3,
            skin=(152, 184, 204), skin_hi=(198, 228, 244), skin_dk=(96, 126, 148),
            shirt=(136, 168, 192), shirt_hi=(184, 216, 238), shirt_dk=(84, 112, 136),
            pants=(82, 104, 128), eye=(92, 232, 255),
        )
        bob = 0 if i == 0 else -1
        # Jagged glowing blue ice crystals protruding from back & shoulders
        pygame.draw.polygon(s, (108, 214, 252), [(7, 9 + bob), (9, 2 + bob), (12, 8 + bob)])
        pygame.draw.polygon(s, (192, 244, 255), [(9, 8 + bob), (9, 3 + bob), (11, 7 + bob)])
        pygame.draw.polygon(s, (92, 198, 244), [(13, 7 + bob), (15, 1 + bob), (17, 7 + bob)])
        pygame.draw.polygon(s, (118, 224, 255), [(5, 13 + bob), (4, 8 + bob), (8, 12 + bob)])
        fr.append(add_outline(s))
    register("ice_brute", fr)

    # 14. Infected White Sled Wolf (Frost Base) — fast horizontal quadruped!
    fr = []
    for i in range(2):
        s = _new_surf(28, 16)
        leg_a = 1 if i == 0 else -2
        leg_b = -2 if i == 0 else 1
        # Bushy tail
        _rect(s, (186, 198, 210), 1, 5 + (0 if i == 0 else 1), 6, 3)
        # Body
        _ellipse(s, (206, 214, 224), 6, 5, 14, 6)
        _ellipse(s, (238, 242, 248), 7, 5, 11, 3)
        # Sled harness strap
        _line(s, (112, 74, 48), 11, 5, 14, 11, 2)
        # Legs
        _rect(s, (168, 178, 192), 8 + leg_a, 10, 2, 4)
        _rect(s, (168, 178, 192), 16 + leg_b, 10, 2, 4)
        # Head, ears, bloody snout & red eye
        _rect(s, (216, 224, 232), 18, 3, 6, 5)
        _rect(s, (192, 198, 210), 19, 1, 2, 2)
        _rect(s, (196, 48, 48), 23, 6, 3, 2)
        _px(s, (255, 72, 54), 21, 4)
        fr.append(add_outline(s))
    register("wolf", fr)

    # 15. Zombie Clown (Dead Carnival)
    fr = []
    for i in range(2):
        s = _new_surf(22, 24)
        _draw_humanoid(
            s, 10, 3, frame=i,
            skin=(224, 220, 212), skin_hi=(246, 244, 238), skin_dk=(172, 166, 158),
            shirt=(220, 214, 198), shirt_hi=(244, 240, 228), shirt_dk=(158, 148, 134),
            pants=(76, 106, 158), boots=(186, 48, 44), eye=(242, 48, 48),
        )
        bob = 0 if i == 0 else -1
        # Red hair tufts & clown nose + polka dots
        _rect(s, (214, 46, 44), 5, 4 + bob, 2, 3)
        _rect(s, (214, 46, 44), 12, 3 + bob, 2, 2)
        _px(s, (242, 38, 38), 14, 6 + bob)
        _px(s, (218, 46, 46), 8, 11 + bob)
        _px(s, (62, 118, 212), 11, 13 + bob)
        _px(s, (242, 202, 62), 9, 14 + bob)
        fr.append(add_outline(s))
    register("clown", fr)

    # 16. Barbell Strongman (Dead Carnival)
    fr = []
    for i in range(2):
        s = _new_surf(34, 26)
        _draw_humanoid(
            s, 16, 3, frame=i, bulky=3, tall=2,
            skin=(124, 152, 92), skin_hi=(158, 188, 118), skin_dk=(78, 102, 58),
            shirt=(222, 212, 192), shirt_hi=(244, 236, 222), shirt_dk=(158, 148, 132),
            pants=(78, 48, 48), eye=(255, 224, 88),
        )
        bob = 0 if i == 0 else -1
        # Red stripes on singlet
        for sx in (12, 15, 18):
            _rect(s, (192, 44, 42), sx, 10 + bob, 1, 6)
        # Massive iron barbell held across front!
        _line(s, (168, 176, 192), 2, 14 + bob, 31, 14 + bob, 2)
        _rect(s, (58, 62, 72), 1, 10 + bob, 4, 9)
        _rect(s, (108, 116, 132), 2, 11 + bob, 2, 7)
        _rect(s, (58, 62, 72), 29, 10 + bob, 4, 9)
        _rect(s, (108, 116, 132), 30, 11 + bob, 2, 7)
        fr.append(add_outline(s))
    register("strongman", fr)

    # 17. Balloon Runner (Dead Carnival)
    fr = []
    for i in range(2):
        s = _new_surf(24, 30)
        bob = 0 if i == 0 else -1
        # Balloon strings & colorful floating balloons above runner
        _line(s, (192, 192, 198), 8, 15, 5, 5 + bob, 1)
        _line(s, (192, 192, 198), 8, 15, 11, 3 + bob, 1)
        _ellipse(s, (232, 68, 72), 2, 2 + bob, 5, 6)
        _ellipse(s, (255, 152, 152), 3, 3 + bob, 2, 2)
        _ellipse(s, (248, 206, 68), 8, 0 + bob, 5, 6)
        _ellipse(s, (255, 240, 168), 9, 1 + bob, 2, 2)
        _draw_humanoid(
            s, 11, 9, frame=i, lean=2,
            skin=(136, 162, 96), skin_hi=(168, 196, 124), skin_dk=(86, 108, 62),
            shirt=(168, 112, 68), shirt_hi=(204, 142, 92), shirt_dk=(108, 72, 42),
            pants=(64, 72, 86), eye=(255, 232, 98),
        )
        fr.append(add_outline(s))
    register("balloon_runner", fr)

    # 18. Stilt-Walker Ringmaster (Boss — Dead Carnival!)
    fr = []
    for i in range(2):
        s = _new_surf(30, 42)
        step = -1 if i == 0 else 1
        bob = 0 if i == 0 else -1
        # Long wooden stilts!
        _rect(s, (132, 92, 48), 10 + step, 25, 3, 15)
        _rect(s, (168, 122, 66), 11 + step, 25, 1, 14)
        _rect(s, (132, 92, 48), 17 - step, 25, 3, 15)
        _rect(s, (168, 122, 66), 18 - step, 25, 1, 14)
        # Tattered dark pants & red tailcoat
        _rect(s, (42, 42, 50), 10, 21 + bob, 10, 6)
        _rect(s, (148, 32, 34), 8, 12 + bob, 14, 10)
        _rect(s, (198, 48, 46), 9, 12 + bob, 11, 7)
        # Gold trim & vest
        _rect(s, (226, 188, 68), 12, 13 + bob, 6, 7)
        _rect(s, (36, 36, 44), 13, 13 + bob, 4, 6)
        _px(s, (244, 214, 96), 14, 14 + bob)
        _px(s, (244, 214, 96), 14, 17 + bob)
        # Outstretched clawed arms
        _rect(s, (168, 38, 38), 20, 14 + bob, 6, 3)
        _rect(s, (124, 152, 92), 25, 14 + bob, 4, 3)
        _rect(s, (168, 38, 38), 4, 15 - bob, 5, 3)
        _rect(s, (124, 152, 92), 2, 15 - bob, 4, 3)
        # Undead face
        _rect(s, (124, 156, 94), 11, 6 + bob, 8, 6)
        _rect(s, (158, 192, 124), 12, 6 + bob, 6, 3)
        _px(s, (255, 224, 68), 16, 8 + bob)
        _px(s, (255, 68, 52), 14, 10 + bob)
        # Tall black top hat with red ribbon
        _rect(s, (36, 34, 40), 9, 5 + bob, 12, 2)
        _rect(s, (38, 36, 44), 11, 0 + bob, 8, 6)
        _rect(s, (192, 42, 40), 11, 4 + bob, 8, 1)
        fr.append(add_outline(s))
    register("ringmaster", fr)

    # 19. Outlaw Zombie (Dust Canyon) — cowboy hat, red bandana, dusty poncho
    fr = []
    for i in range(2):
        s = _new_surf(22, 24)
        bob = 0 if i == 0 else -1
        _draw_humanoid(
            s, 10, 4, frame=i,
            skin=(132, 158, 92), skin_hi=(168, 194, 122), skin_dk=(84, 104, 58),
            shirt=(148, 98, 62), shirt_hi=(184, 128, 84), shirt_dk=(96, 62, 38),
            pants=(68, 84, 112), boots=(78, 52, 32), eye=(255, 224, 96),
        )
        # Red bandit bandana
        _rect(s, (176, 42, 38), 8, 9 + bob, 7, 3)
        _px(s, (224, 72, 62), 11, 10 + bob)
        # Wide brown cowboy hat
        _rect(s, (78, 52, 32), 4, 3 + bob, 13, 2)
        _rect(s, (108, 72, 44), 7, 0 + bob, 7, 4)
        _rect(s, (138, 94, 58), 8, 1 + bob, 5, 2)
        fr.append(add_outline(s))
    register("outlaw", fr)

    # 20. Miner Zombie (Dust Canyon) — yellow hard hat + overalls + pickaxe
    fr = []
    for i in range(2):
        s = _new_surf(24, 24)
        bob = 0 if i == 0 else -1
        _draw_humanoid(
            s, 10, 4, frame=i,
            skin=(124, 152, 88), skin_hi=(158, 188, 116), skin_dk=(78, 102, 56),
            shirt=(106, 102, 92), shirt_hi=(136, 132, 118), shirt_dk=(72, 68, 62),
            pants=(56, 86, 124), boots=(66, 48, 34),
        )
        # Denim overalls straps
        _rect(s, (62, 96, 138), 8, 11 + bob, 5, 5)
        # Yellow hard hat with brim & headlamp
        _rect(s, (226, 188, 48), 7, 2 + bob, 7, 4)
        _rect(s, (252, 224, 98), 8, 2 + bob, 5, 2)
        _rect(s, (186, 146, 32), 6, 5 + bob, 10, 1)
        _px(s, (255, 250, 200), 13, 3 + bob)
        # Small pickaxe raised in front hand
        _line(s, (124, 86, 52), 16, 13 + bob, 20, 7 + bob, 2)
        _line(s, (158, 168, 182), 17, 6 + bob, 22, 9 + bob, 2)
        fr.append(add_outline(s))
    register("miner", fr)

    miner_unmasked = _new_surf(24, 24)
    _draw_humanoid(
        miner_unmasked, 10, 4, frame=0,
        skin=(124, 152, 88), skin_hi=(158, 188, 116), skin_dk=(78, 102, 56),
        shirt=(106, 102, 92), shirt_hi=(136, 132, 118), shirt_dk=(72, 68, 62),
        pants=(56, 86, 124), boots=(66, 48, 34), eye=(255, 214, 92),
    )
    _rect(miner_unmasked, (62, 96, 138), 8, 11, 5, 5)
    _line(miner_unmasked, (124, 86, 52), 16, 13, 20, 7, 2)
    _line(miner_unmasked, (158, 168, 182), 17, 6, 22, 9, 2)
    extras["miner_unmasked"] = add_outline(miner_unmasked)

    # 21. Giant Desert Scorpion (Dust Canyon) — armored arachnid with pincers & tail stinger
    fr = []
    for i in range(2):
        s = _new_surf(30, 20)
        sk = 1 if i == 0 else -1
        # Curving segmented tail arching over back!
        _rect(s, (124, 52, 36), 3, 9, 6, 4)
        _rect(s, (152, 64, 42), 1, 5 + sk, 5, 5)
        _rect(s, (168, 72, 48), 4, 2 + sk, 6, 4)
        _px(s, (255, 218, 78), 10, 3 + sk)  # glowing venom stinger tip!
        _px(s, (218, 48, 38), 9, 2 + sk)
        # Segmented body carapace
        _ellipse(s, (112, 46, 32), 7, 8, 14, 7)
        _ellipse(s, (166, 72, 48), 9, 8, 10, 4)
        # Skittering legs
        for lx in (9, 13, 17):
            _line(s, (92, 38, 28), lx, 14, lx + sk, 18, 1)
            _line(s, (92, 38, 28), lx, 8, lx - sk, 5, 1)
        # Heavy front pincers facing right
        _rect(s, (148, 58, 38), 19, 6 + sk, 6, 3)
        _rect(s, (192, 86, 56), 24, 5 + sk, 4, 2)
        _rect(s, (192, 86, 56), 24, 8 + sk, 4, 2)
        _rect(s, (148, 58, 38), 19, 12 - sk, 6, 3)
        _rect(s, (192, 86, 56), 24, 11 - sk, 4, 2)
        _rect(s, (192, 86, 56), 24, 14 - sk, 4, 2)
        _px(s, (255, 212, 82), 20, 10)
        fr.append(add_outline(s))
    register("scorpion", fr)

    # 22. Prospector Brute (Dust Canyon) — massive bearded western brute with shovel
    fr = []
    for i in range(2):
        s = _new_surf(30, 32)
        bob = 0 if i == 0 else -1
        _draw_humanoid(
            s, 13, 4, frame=i, bulky=4, tall=3,
            skin=(124, 148, 88), skin_hi=(158, 184, 116), skin_dk=(76, 98, 54),
            shirt=(168, 152, 128), shirt_hi=(204, 188, 162), shirt_dk=(108, 94, 76),
            pants=(68, 82, 104), boots=(72, 48, 32), eye=(255, 218, 86),
        )
        # Bushy beard & suspenders
        _rect(s, (96, 72, 48), 11, 8 + bob, 8, 5)
        _rect(s, (146, 54, 42), 10, 12 + bob, 2, 7)
        _rect(s, (146, 54, 42), 16, 12 + bob, 2, 7)
        # Wide battered frontier hat
        _rect(s, (78, 56, 36), 6, 3 + bob, 16, 2)
        _rect(s, (112, 82, 52), 9, 0 + bob, 10, 4)
        # Heavy shovel held across side
        _line(s, (138, 96, 56), 21, 10 + bob, 26, 25 + bob, 2)
        _rect(s, (148, 158, 172), 24, 24 + bob, 5, 5)
        fr.append(add_outline(s))
    register("prospector", fr)

    # 23. Commuter Zombie (Subway) — tattered business suit & red tie
    fr = []
    for i in range(2):
        s = _new_surf(20, 22)
        bob = 0 if i == 0 else -1
        _draw_humanoid(
            s, 9, 2, frame=i,
            skin=(128, 152, 118), skin_hi=(162, 188, 148), skin_dk=(78, 98, 72),
            shirt=(96, 84, 78), shirt_hi=(128, 114, 106), shirt_dk=(58, 50, 48),
            pants=(62, 58, 58), eye=(242, 232, 198),
        )
        # Crisp white collar & red tie
        _px(s, (226, 228, 232), 10, 10 + bob)
        _rect(s, (186, 44, 42), 10, 11 + bob, 2, 4)
        fr.append(add_outline(s))
    register("commuter", fr)

    # 24. Riot-Cop Zombie (Subway) — tactical vest + armored riot helmet
    fr = []
    for i in range(2):
        s = _new_surf(22, 24)
        bob = 0 if i == 0 else -1
        _draw_humanoid(
            s, 10, 3, frame=i,
            skin=(118, 144, 98), skin_hi=(152, 178, 126), skin_dk=(72, 92, 60),
            shirt=(56, 66, 82), shirt_hi=(88, 102, 122), shirt_dk=(34, 40, 52),
            pants=(44, 50, 62), boots=(32, 34, 40),
        )
        # Armor chest plate straps
        _rect(s, (78, 88, 104), 7, 10 + bob, 7, 5)
        # Riot helmet & blue reflective visor
        _rect(s, (42, 48, 60), 7, 2 + bob, 8, 6)
        _rect(s, (86, 98, 118), 8, 2 + bob, 6, 2)
        _rect(s, (92, 188, 228), 11, 5 + bob, 4, 2)
        _px(s, (206, 246, 255), 12, 5 + bob)
        fr.append(add_outline(s))
    register("riot_cop", fr)

    riot_unmasked = _new_surf(22, 24)
    _draw_humanoid(
        riot_unmasked, 10, 3, frame=0,
        skin=(118, 144, 98), skin_hi=(152, 178, 126), skin_dk=(72, 92, 60),
        shirt=(56, 66, 82), shirt_hi=(88, 102, 122), shirt_dk=(34, 40, 52),
        pants=(44, 50, 62), boots=(32, 34, 40), eye=(255, 226, 98),
    )
    _rect(riot_unmasked, (78, 88, 104), 7, 10, 7, 5)
    extras["riot_cop_unmasked"] = add_outline(riot_unmasked)

    # 25. Sewer Slime Zombie (Subway) — dripping wet track undead
    fr = []
    for i in range(2):
        s = _new_surf(20, 22)
        _draw_humanoid(
            s, 9, 2, frame=i, lean=1,
            skin=(118, 138, 88), skin_hi=(152, 174, 112), skin_dk=(68, 86, 52),
            shirt=(84, 102, 66), shirt_hi=(116, 138, 88), shirt_dk=(48, 62, 38),
            pants=(54, 68, 48), eye=(196, 255, 118),
        )
        # Dripping slime streaks
        _px(s, (158, 212, 108), 8, 12)
        _px(s, (132, 186, 86), 8, 13 + (i % 2))
        _px(s, (158, 212, 108), 12, 14)
        fr.append(add_outline(s))
    register("sewer_zombie", fr)

    # 26. Electro-Brute (Subway) — massive pale-purple hulk crackling with cyan lightning!
    fr = []
    for i in range(2):
        s = _new_surf(30, 32)
        bob = 0 if i == 0 else -1
        _draw_humanoid(
            s, 14, 3, frame=i, bulky=4, tall=4,
            skin=(166, 142, 162), skin_hi=(206, 182, 198), skin_dk=(106, 86, 108),
            shirt=(148, 124, 146), shirt_hi=(188, 162, 182), shirt_dk=(96, 76, 98),
            pants=(64, 62, 74), eye=(122, 244, 255),
        )
        # Crackling bright cyan-white electric arcs across shoulders & chest
        j = 1 if i == 0 else -1
        _line(s, (92, 224, 255), 5, 9 + bob, 9 + j, 13 + bob, 2)
        _line(s, (232, 252, 255), 6, 10 + bob, 9 + j, 12 + bob, 1)
        _line(s, (92, 224, 255), 22, 8 + bob, 18 - j, 14 + bob, 2)
        _line(s, (232, 252, 255), 21, 9 + bob, 19 - j, 13 + bob, 1)
        _line(s, (108, 238, 255), 11, 15 + bob, 16 + j, 18 + bob, 1)
        fr.append(add_outline(s))
    register("electro_brute", fr)

    # --- Signature Biome Creatures & Twists (procedural fallbacks) ---
    # 27. Street Dog (City Streets)
    fr = []
    for i in range(2):
        s = _new_surf(26, 18)
        st = 1 if i == 0 else -1
        _rect(s, (124, 82, 54), 5, 7, 13, 6)
        _rect(s, (176, 122, 84), 6, 7, 11, 2)
        _rect(s, (192, 46, 42), 16, 7, 2, 6)
        _rect(s, (124, 82, 54), 17, 4, 6, 6)
        _px(s, (255, 74, 56), 21, 6)
        _rect(s, (78, 52, 34), 6 + st, 12, 2, 4)
        _rect(s, (78, 52, 34), 15 - st, 12, 2, 4)
        _line(s, (124, 82, 54), 5, 8, 2, 5, 2)
        fr.append(add_outline(s))
    register("street_dog", fr)

    # 28 & 29. Lab Rat & Sewer Rat
    for rkey, fur in (("lab_rat", (118, 156, 138)), ("sewer_rat", (104, 102, 114))):
        fr = []
        for i in range(2):
            s = _new_surf(18, 12)
            _ellipse(s, fur, 5, 4, 9, 5)
            _px(s, (218, 136, 146), 11, 3)
            _px(s, (148, 246, 56) if rkey == "lab_rat" else (255, 86, 72), 13, 5)
            _line(s, (218, 136, 146), 5, 7, 1, 6 + (1 if i else -1), 1)
            fr.append(add_outline(s))
        register(rkey, fr)

    # 30. Water Moccasin (Dead Bayou)
    fr = []
    for i in range(2):
        s = _new_surf(28, 14)
        wob = 2 if i == 0 else -2
        pts = [(2, 7 + wob), (8, 5 - wob), (14, 8 + wob), (20, 6), (24, 6)]
        pygame.draw.lines(s, (62, 86, 58), False, pts, 3)
        _rect(s, (92, 118, 82), 21, 4, 5, 4)
        _px(s, (255, 206, 78), 24, 5)
        fr.append(add_outline(s))
    register("moccasin", fr)

    # 31. Swamp Witch (Dead Bayou)
    fr = []
    for i in range(2):
        s = _new_surf(24, 28)
        _draw_humanoid(
            s, 11, 4, frame=i,
            skin=(108, 148, 124), skin_hi=(146, 186, 158), skin_dk=(62, 92, 78),
            shirt=(68, 48, 92), shirt_hi=(104, 78, 132), shirt_dk=(42, 30, 58),
            pants=(44, 34, 56), eye=(122, 255, 118),
        )
        pygame.draw.polygon(s, (56, 38, 76), [(6, 7), (18, 7), (12, 1)])
        _line(s, (92, 62, 38), 19, 8, 19, 25, 2)
        _ellipse(s, (108, 255, 108), 17, 5, 5, 5)
        fr.append(add_outline(s))
    register("swamp_witch", fr)

    # 32. Cinder Beetle (Smeltery)
    fr = []
    for i in range(2):
        s = _new_surf(22, 18)
        _ellipse(s, (78, 38, 34), 4, 4, 14, 10)
        _line(s, (255, 112, 28), 6, 9, 16, 9, 2)
        _line(s, (255, 224, 96), 8, 9, 14, 9, 1)
        _px(s, (255, 186, 56), 19, 7 if i == 0 else 6)
        fr.append(add_outline(s))
    register("cinder_beetle", fr)

    # 33. Frost Spider (Frost Base)
    fr = []
    for i in range(2):
        s = _new_surf(24, 20)
        j = 1 if i == 0 else -1
        for lx in (6, 10, 14, 17):
            _line(s, (72, 118, 146), lx, 10, lx - 2 + j, 3, 1)
            _line(s, (72, 118, 146), lx, 10, lx + 2 - j, 16, 1)
        _ellipse(s, (124, 196, 232), 6, 6, 10, 8)
        _ellipse(s, (78, 224, 255), 8, 7, 5, 5)
        _px(s, (224, 252, 255), 16, 9)
        fr.append(add_outline(s))
    register("frost_spider", fr)

    # 34. Rattlesnake (Dust Canyon)
    fr = []
    for i in range(2):
        s = _new_surf(24, 18)
        _ellipse(s, (158, 120, 72), 4, 8, 14, 7)
        _ellipse(s, (112, 82, 48), 6, 10, 10, 4)
        _rect(s, (158, 120, 72), 14, 4, 4, 6)
        _px(s, (255, 76, 56), 18, 5)
        _px(s, (238, 196, 78), 3, 7 + (1 if i else -1))
        fr.append(add_outline(s))
    register("rattlesnake", fr)

    # --- 8 Sector Boss Procedural Fallbacks ---
    boss_defs = (
        ("boss_wrecker", (58, 74, 102), (124, 84, 52), (255, 196, 72)),
        ("boss_specimen_zero", (68, 152, 78), (156, 246, 76), (146, 246, 56)),
        ("boss_forgemaster", (48, 44, 48), (255, 118, 28), (255, 224, 96)),
        ("boss_wendigo", (166, 196, 220), (88, 206, 246), (132, 232, 255)),
        ("boss_deadeye", (82, 62, 46), (192, 174, 152), (255, 192, 68)),
        ("boss_boomer", (118, 78, 54), (206, 48, 42), (255, 214, 72)),
        ("boss_conductor", (48, 62, 86), (92, 218, 255), (168, 244, 255)),
    )
    for bkey, body, accent, eye in boss_defs:
        fr = []
        for i in range(2):
            s = _new_surf(34, 38)
            _draw_humanoid(
                s, 15, 4, frame=i, bulky=5, tall=5,
                skin=body, skin_hi=(min(255, body[0] + 40), min(255, body[1] + 40), min(255, body[2] + 40)),
                skin_dk=(max(0, body[0] - 28), max(0, body[1] - 28), max(0, body[2] - 28)),
                shirt=body, shirt_hi=(min(255, body[0] + 34), min(255, body[1] + 34), min(255, body[2] + 34)),
                shirt_dk=(max(0, body[0] - 24), max(0, body[1] - 24), max(0, body[2] - 24)),
                pants=(42, 44, 52), eye=eye,
            )
            _rect(s, accent, 8, 12, 6, 12)
            fr.append(add_outline(s))
        register(bkey, fr)

    # Albino Bonejaw fallback
    fr = []
    for i in range(2):
        s = _new_surf(48, 22)
        _ellipse(s, (224, 218, 202), 6, 6, 30, 11)
        _rect(s, (206, 198, 180), 30, 8, 14, 7)
        _px(s, (255, 68, 52), 34, 9)
        _rect(s, (82, 124, 62), 14, 4 + (i % 2), 12, 3)
        fr.append(add_outline(s))
    register("boss_bonejaw", fr)

    return anims, flashes, extras


# ---------------------------------------------------------------------------
# Rich Biome Props (outlined, shaded, grounded)
# ---------------------------------------------------------------------------

def _build_car(
    body: tuple[int, int, int],
    hi: tuple[int, int, int],
    rust: tuple[int, int, int],
    flipped: bool = False,
) -> pygame.Surface:
    s = _new_surf(48, 26)
    dk = (max(0, body[0] - 34), max(0, body[1] - 32), max(0, body[2] - 24))
    rust_hi = (min(255, rust[0] + 32), min(255, rust[1] + 22), min(255, rust[2] + 12))

    if flipped:
        # Undercarriage chassis + axles + exhaust pipe + exposed wheels
        _rect(s, (54, 48, 44), 3, 4, 42, 18)
        _rect(s, (38, 34, 34), 5, 6, 38, 14)
        _rect(s, (78, 72, 68), 11, 5, 3, 16)
        _rect(s, (78, 72, 68), 34, 5, 3, 16)
        _line(s, (104, 96, 88), 12, 13, 35, 13, 2)
        _rect(s, (92, 76, 64), 18, 8, 8, 3)
        _line(s, (86, 80, 76), 6, 9, 18, 9, 1)
        for wx in (8, 31):
            for wy in (2, 20):
                _rect(s, (26, 26, 32), wx, wy, 9, 4)
                _px(s, (54, 56, 64), wx + 2, wy + 1)
                _px(s, (54, 56, 64), wx + 6, wy + 1)
        return add_tinted_outline(add_grit(s, seed=body[0] * 7 + 99, strength=9))

    # Tires peeking out of wheel wells
    for wx in (8, 31):
        _rect(s, (26, 26, 32), wx, 2, 9, 3)
        _rect(s, (26, 26, 32), wx, 21, 9, 3)

    # Rounded chassis (sculpted fender silhouette)
    _rect(s, dk, 3, 4, 42, 18)
    _rect(s, dk, 2, 6, 44, 14)
    _rect(s, body, 3, 4, 41, 16)
    _rect(s, body, 2, 6, 43, 12)

    # Sun highlight along fender & hood + body seams
    _rect(s, hi, 4, 5, 38, 3)
    _line(s, dk, 32, 5, 32, 20, 1)
    _line(s, dk, 11, 5, 11, 20, 1)

    # Side mirrors
    _rect(s, dk, 28, 2, 3, 2)
    _rect(s, dk, 28, 22, 3, 2)

    # Cabin glass & roof
    _rect(s, (44, 54, 64), 13, 6, 19, 14)
    _rect(s, (78, 96, 110), 25, 7, 6, 12)
    _rect(s, (66, 82, 96), 14, 7, 4, 12)
    _rect(s, body, 18, 7, 8, 12)
    _rect(s, hi, 19, 7, 6, 3)

    # Cracked front windshield specular lines
    _line(s, (186, 208, 222), 26, 8, 29, 12, 1)
    _line(s, (222, 236, 244), 28, 11, 30, 10, 1)
    _line(s, (164, 188, 204), 27, 13, 29, 17, 1)

    # Two-tone organic rust patches
    _ellipse(s, rust, 4, 13, 7, 6)
    _px(s, rust_hi, 6, 15)
    _ellipse(s, rust, 34, 7, 7, 5)
    _px(s, rust_hi, 36, 8)
    _rect(s, rust, 19, 15, 5, 3)

    # Chrome bumpers, headlights & taillights
    _rect(s, (158, 164, 174), 45, 7, 2, 12)
    _rect(s, (124, 130, 142), 1, 7, 2, 12)
    _rect(s, (244, 228, 172), 43, 6, 2, 4)
    _rect(s, (244, 228, 172), 43, 16, 2, 4)
    _rect(s, (192, 46, 42), 3, 6, 2, 4)
    _rect(s, (192, 46, 42), 3, 16, 2, 4)

    return add_tinted_outline(add_grit(s, seed=body[0] * 13 + body[1], strength=8))


def _build_props() -> dict[str, pygame.Surface]:
    p: dict[str, pygame.Surface] = {}

    # --- CITY STREETS ---
    p["car_rust"] = _build_car((122, 92, 64), (156, 120, 82), (96, 52, 34))
    p["car_tan"] = _build_car((148, 134, 102), (182, 166, 128), (108, 68, 42))
    p["car_grey"] = _build_car((118, 124, 134), (154, 162, 174), (96, 62, 44))
    p["car_flipped"] = _build_car((92, 82, 68), (118, 106, 88), (82, 48, 32), flipped=True)

    # Barricade (orange & white stripes)
    bar = _new_surf(26, 14)
    _rect(bar, (108, 108, 116), 2, 8, 3, 5)
    _rect(bar, (108, 108, 116), 21, 8, 3, 5)
    _rect(bar, (226, 224, 218), 1, 2, 24, 7)
    for sx in (1, 9, 17):
        pygame.draw.polygon(bar, (218, 92, 42), [(sx, 2), (sx + 4, 2), (sx + 2, 9), (sx - 2, 9)])
    p["barricade"] = add_outline(bar)

    # Fire hydrant
    hy = _new_surf(10, 14)
    _rect(hy, (186, 42, 38), 2, 3, 6, 9)
    _rect(hy, (224, 76, 64), 3, 2, 4, 3)
    _rect(hy, (152, 32, 28), 0, 5, 10, 3)
    _px(hy, (242, 228, 198), 4, 6)
    p["hydrant"] = add_outline(hy)

    # Streetlamp (post + warm glowing bulb head)
    sl = _new_surf(18, 42)
    _rect(sl, (72, 78, 86), 7, 8, 3, 33)
    _rect(sl, (104, 112, 124), 7, 8, 1, 32)
    _rect(sl, (64, 70, 78), 5, 38, 7, 3)
    _rect(sl, (72, 78, 86), 2, 4, 10, 3)
    _rect(sl, (255, 224, 132), 2, 6, 6, 3)
    p["streetlamp"] = add_outline(sl)

    # Trash bin
    tb = _new_surf(12, 14)
    _rect(tb, (78, 84, 92), 1, 3, 10, 10)
    _rect(tb, (112, 120, 132), 2, 3, 4, 9)
    _rect(tb, (62, 68, 76), 0, 1, 12, 3)
    p["trash_bin"] = add_outline(tb)

    # --- BIO-LAB ---
    gurn = _new_surf(34, 18)
    _rect(gurn, (116, 128, 136), 1, 1, 32, 16)
    _rect(gurn, (212, 220, 224), 2, 2, 30, 14)
    _rect(gurn, (186, 198, 206), 2, 2, 8, 14)  # pillow
    # Blood smears on sheet
    _ellipse(gurn, (166, 28, 32), 13, 5, 8, 6)
    _ellipse(gurn, (198, 42, 44), 15, 6, 4, 3)
    _px(gurn, (152, 22, 26), 23, 9)
    p["gurney"] = add_outline(gurn)

    cart = _new_surf(20, 16)
    _rect(cart, (96, 112, 120), 1, 2, 18, 12)
    _rect(cart, (156, 174, 182), 2, 3, 16, 9)
    _rect(cart, (108, 212, 206), 4, 5, 4, 5)
    _rect(cart, (206, 214, 218), 10, 4, 6, 3)
    _px(cart, (176, 42, 42), 13, 9)
    p["steel_cart"] = add_outline(cart)

    desk = _new_surf(36, 18)
    _rect(desk, (88, 102, 112), 1, 1, 34, 16)
    _rect(desk, (134, 152, 162), 2, 2, 32, 12)
    _rect(desk, (68, 212, 206), 5, 4, 8, 7)    # microscope glow / tank
    _rect(desk, (168, 246, 232), 6, 5, 6, 3)
    _rect(desk, (218, 222, 226), 19, 5, 7, 5)  # notes
    _rect(desk, (166, 238, 92), 28, 4, 4, 6)   # beaker
    p["lab_desk"] = add_outline(desk)

    bbar = _new_surf(14, 18)
    _ellipse(bbar, (198, 162, 36), 1, 1, 12, 5)
    _rect(bbar, (186, 148, 32), 1, 3, 12, 13)
    _rect(bbar, (226, 192, 56), 2, 4, 5, 11)
    _rect(bbar, (42, 42, 44), 1, 9, 12, 2)
    _px(bbar, (242, 222, 68), 6, 12)
    p["bio_barrel"] = add_outline(bbar)

    bbar_tip = _new_surf(20, 14)
    _rect(bbar_tip, (186, 148, 32), 2, 2, 14, 10)
    _rect(bbar_tip, (228, 196, 62), 3, 3, 12, 4)
    _ellipse(bbar_tip, (124, 232, 58), 14, 3, 5, 8)
    p["bio_barrel_tip"] = add_outline(bbar_tip)

    # --- DEAD BAYOU ---
    cyp = _new_surf(38, 40)
    # Gnarled trunk base
    _rect(cyp, (84, 68, 52), 15, 22, 8, 15)
    _rect(cyp, (112, 92, 68), 16, 22, 4, 14)
    _ellipse(cyp, (62, 50, 38), 11, 32, 16, 7)
    # Mossy canopy blobs
    _ellipse(cyp, (52, 76, 44), 3, 6, 32, 20)
    _ellipse(cyp, (74, 104, 58), 6, 4, 26, 16)
    _ellipse(cyp, (98, 132, 72), 10, 5, 18, 10)
    # Hanging Spanish moss tendrils
    for mx in (6, 11, 17, 23, 28, 32):
        _line(s := cyp, (124, 136, 102), mx, 20, mx, 26 + (mx % 4), 1)
    p["cypress_tree"] = add_outline(cyp)

    boat = _new_surf(34, 18)
    pygame.draw.polygon(boat, (108, 78, 52), [(2, 9), (8, 2), (28, 2), (32, 9), (28, 16), (8, 16)])
    pygame.draw.polygon(boat, (74, 52, 36), [(6, 9), (10, 4), (26, 4), (29, 9), (26, 14), (10, 14)])
    _rect(boat, (132, 96, 64), 14, 4, 3, 10)
    _rect(boat, (132, 96, 64), 22, 4, 3, 10)
    p["rowboat"] = add_outline(boat)

    lant = _new_surf(12, 24)
    _rect(lant, (92, 68, 44), 4, 6, 3, 17)
    _rect(lant, (74, 56, 38), 2, 3, 8, 3)
    _rect(lant, (255, 204, 96), 4, 6, 4, 5)
    _px(lant, (255, 244, 198), 5, 7)
    p["lantern_post"] = add_outline(lant)

    crate = _new_surf(18, 18)
    _rect(crate, (128, 92, 54), 1, 1, 16, 16)
    _rect(crate, (158, 118, 72), 2, 2, 14, 3)
    _line(crate, (86, 60, 34), 2, 2, 15, 15, 2)
    _rect(crate, (92, 64, 38), 1, 1, 16, 2)
    _rect(crate, (92, 64, 38), 1, 15, 16, 2)
    p["wood_crate"] = add_outline(crate)

    # --- SMELTERY ---
    furn = _new_surf(38, 34)
    _rect(furn, (72, 66, 68), 3, 2, 32, 30)
    _rect(furn, (108, 98, 96), 5, 4, 28, 12)
    _rect(furn, (52, 48, 50), 2, 10, 34, 4)
    # Blazing furnace mouth
    _ellipse(furn, (255, 104, 24), 11, 18, 16, 12)
    _ellipse(furn, (255, 198, 58), 14, 20, 10, 8)
    _ellipse(furn, (255, 244, 178), 16, 22, 6, 4)
    p["furnace"] = add_outline(furn)

    can = _new_surf(12, 18)  # Red explosive gas canister
    _ellipse(can, (192, 44, 38), 1, 2, 10, 6)
    _rect(can, (186, 38, 34), 1, 4, 10, 12)
    _rect(can, (232, 82, 66), 2, 5, 4, 10)
    _rect(can, (244, 206, 86), 1, 10, 10, 2)  # warning band
    _rect(can, (108, 112, 122), 4, 0, 4, 3)   # valve
    p["gas_canister"] = add_outline(can)

    pal = _new_surf(24, 16)
    for py in (2, 7, 12):
        _rect(pal, (132, 96, 56), 1, py, 22, 3)
        _rect(pal, (164, 122, 72), 2, py, 20, 1)
    p["pallet"] = add_outline(pal)

    # --- FROST BASE ---
    for name, c1, c2 in (("cargo_red", (152, 54, 46), (192, 78, 66)), ("cargo_blue", (54, 82, 118), (78, 116, 158))):
        cg = _new_surf(44, 26)
        _rect(cg, c1, 1, 2, 42, 22)
        for rx in range(4, 40, 4):
            _rect(cg, c2, rx, 3, 2, 20)
        # Snow cap resting on top
        _rect(cg, (224, 234, 244), 1, 1, 42, 5)
        _rect(cg, (244, 248, 252), 2, 1, 34, 3)
        p[name] = add_outline(cg)

    sm = _new_surf(30, 16)  # Snowmobile
    _rect(sm, (148, 158, 168), 4, 4, 22, 8)
    _rect(sm, (68, 86, 112), 14, 2, 10, 7)
    _rect(sm, (42, 46, 54), 1, 10, 10, 4)
    _rect(sm, (226, 234, 244), 8, 3, 10, 2)
    p["snowmobile"] = add_outline(sm)

    bw = _new_surf(30, 14)  # Barbed-wire barricade
    _line(bw, (108, 78, 48), 2, 12, 8, 2, 2)
    _line(bw, (108, 78, 48), 22, 12, 28, 2, 2)
    for wx in range(3, 27, 5):
        pygame.draw.arc(bw, (168, 178, 188), (wx, 2, 7, 9), 0, math.pi * 2, 1)
    p["barbed_wire"] = add_outline(bw)

    fb = _new_surf(14, 22)  # Burning oil barrel (animated flame drawn over it!)
    _ellipse(fb, (108, 66, 38), 1, 7, 12, 5)
    _rect(fb, (132, 62, 36), 1, 9, 12, 12)
    _rect(fb, (172, 86, 48), 2, 10, 5, 10)
    _rect(fb, (42, 38, 36), 1, 14, 12, 2)
    p["burning_barrel"] = add_outline(fb)

    rad = _new_surf(34, 34)  # Radar dish
    _rect(rad, (84, 92, 104), 12, 20, 10, 12)
    _ellipse(rad, (176, 188, 202), 2, 2, 30, 24)
    _ellipse(rad, (124, 138, 152), 5, 5, 24, 18)
    _ellipse(rad, (222, 232, 242), 13, 10, 8, 7)
    _line(rad, (64, 72, 84), 17, 13, 28, 6, 2)
    p["radar_dish"] = add_outline(rad)

    # --- DEAD CARNIVAL ---
    tbth = _new_surf(28, 32)  # Ticket booth
    _rect(tbth, (162, 54, 46), 2, 2, 24, 6)
    for sx in range(2, 26, 6):
        _rect(tbth, (232, 218, 186), sx, 2, 3, 6)
    _rect(tbth, (138, 96, 56), 3, 8, 22, 22)
    _rect(tbth, (48, 42, 48), 7, 12, 14, 10)
    _rect(tbth, (238, 198, 96), 6, 9, 16, 3)  # TICKETS sign
    _rect(tbth, (186, 134, 78), 5, 22, 18, 2)
    p["ticket_booth"] = add_outline(tbth)

    pop = _new_surf(24, 22)  # Spilled popcorn cart
    _rect(pop, (178, 48, 42), 3, 5, 16, 12)
    _rect(pop, (226, 184, 78), 4, 3, 14, 3)
    _rect(pop, (242, 236, 218), 5, 6, 12, 5)
    _ellipse(pop, (52, 48, 52), 2, 15, 6, 6)
    _ellipse(pop, (52, 48, 52), 14, 15, 6, 6)
    # Spilled popcorn mound
    _ellipse(pop, (238, 218, 148), 16, 13, 7, 6)
    _px(pop, (252, 244, 202), 18, 14)
    _px(pop, (252, 244, 202), 20, 16)
    p["popcorn_cart"] = add_outline(pop)

    for cname, bcol, bhi in (
        ("bumper_red", (176, 52, 48), (222, 86, 78)),
        ("bumper_blue", (58, 98, 148), (94, 142, 198)),
        ("bumper_gold", (184, 148, 52), (232, 196, 86)),
    ):
        bc = _new_surf(24, 16)
        _ellipse(bc, (52, 48, 54), 1, 1, 22, 14)
        _ellipse(bc, bcol, 3, 2, 18, 11)
        _ellipse(bc, bhi, 5, 3, 12, 5)
        _rect(bc, (42, 38, 44), 9, 6, 6, 5)
        _px(bc, (214, 218, 224), 4, 2)
        p[cname] = add_outline(bc)

    sp = _new_surf(10, 26)
    _rect(sp, (84, 62, 46), 3, 2, 3, 23)
    _px(sp, (255, 224, 122), 4, 2)
    p["string_pole"] = add_outline(sp)

    # --- DUST CANYON ---
    # Rusted vintage rounded pickup truck
    trk = _new_surf(54, 28)
    _rect(trk, (28, 26, 28), 8, 22, 10, 5)
    _rect(trk, (28, 26, 28), 36, 22, 10, 5)
    _rect(trk, (124, 72, 48), 2, 11, 50, 12)     # lower body
    _rect(trk, (162, 98, 66), 4, 12, 46, 4)      # sun highlight
    _rect(trk, (112, 64, 42), 20, 3, 18, 10)     # cab
    _rect(trk, (152, 90, 58), 22, 4, 14, 3)
    _rect(trk, (76, 92, 104), 22, 6, 6, 6)       # windshield
    _rect(trk, (76, 92, 104), 30, 6, 6, 6)
    _rect(trk, (88, 56, 38), 3, 14, 17, 5)       # flatbed
    _rect(trk, (186, 176, 162), 49, 13, 4, 8)    # chrome grille
    _rect(trk, (238, 222, 172), 51, 14, 2, 3)
    p["canyon_pickup"] = add_outline(trk)

    cac = _new_surf(20, 28)
    _rect(cac, (68, 116, 56), 7, 3, 6, 24)
    _rect(cac, (98, 152, 74), 8, 4, 3, 22)
    _rect(cac, (68, 116, 56), 2, 11, 6, 4)
    _rect(cac, (68, 116, 56), 2, 7, 4, 6)
    _rect(cac, (68, 116, 56), 12, 13, 6, 4)
    _rect(cac, (68, 116, 56), 14, 8, 4, 7)
    _px(cac, (124, 176, 92), 9, 4)
    p["cactus"] = add_outline(cac)

    # Ragged, windswept spiky twig tumbleweed (not a solid round button!)
    tw = _new_surf(18, 16)
    tw_dark = (96, 62, 34)
    tw_mid = (146, 102, 58)
    tw_hi = (196, 148, 92)
    # Crossed curved/angular dry branches radiating organically
    _line(tw, tw_dark, 2, 11, 15, 5, 1)
    _line(tw, tw_dark, 3, 4, 14, 13, 1)
    _line(tw, tw_mid, 1, 7, 16, 8, 1)
    _line(tw, tw_mid, 6, 1, 11, 14, 1)
    _line(tw, tw_mid, 12, 2, 5, 14, 1)
    _line(tw, tw_mid, 4, 2, 15, 9, 1)
    _line(tw, tw_hi, 3, 6, 10, 3, 1)
    _line(tw, tw_hi, 7, 12, 15, 10, 1)
    _line(tw, tw_hi, 5, 9, 12, 5, 1)
    # Tiny broken outer twig tips for windswept silhouette
    for tx, ty in ((2, 3), (15, 3), (1, 11), (16, 12), (8, 0), (9, 15)):
        _px(tw, tw_dark, tx, ty)
    p["tumbleweed"] = tw

    wbar = _new_surf(14, 18)
    _ellipse(wbar, (124, 84, 48), 1, 1, 12, 5)
    _rect(wbar, (108, 72, 40), 1, 3, 12, 13)
    _rect(wbar, (146, 98, 56), 2, 4, 5, 11)
    _rect(wbar, (62, 64, 70), 1, 6, 12, 2)
    _rect(wbar, (62, 64, 70), 1, 12, 12, 2)
    p["wood_barrel"] = add_outline(wbar)

    tr = _new_surf(26, 14)  # water trough
    _rect(tr, (116, 82, 50), 1, 2, 24, 10)
    _rect(tr, (152, 112, 72), 2, 2, 22, 2)
    _rect(tr, (68, 122, 146), 3, 4, 20, 5)
    _line(tr, (152, 204, 224), 5, 6, 16, 6, 1)
    p["water_trough"] = add_outline(tr)

    # Midway Circus Cannon fallback
    cn = _new_surf(30, 22)
    _rect(cn, (168, 46, 42), 5, 11, 16, 6)
    _rect(cn, (58, 62, 74), 8, 5, 18, 8)
    _rect(cn, (238, 196, 72), 10, 4, 2, 10)
    _rect(cn, (238, 196, 72), 24, 4, 2, 10)
    _ellipse(cn, (124, 84, 48), 7, 13, 7, 7)
    _ellipse(cn, (124, 84, 48), 16, 13, 7, 7)
    p["circus_cannon"] = add_outline(cn)

    # --- SUBWAY ---
    ts = _new_surf(16, 22)  # Stainless steel turnstile
    _rect(ts, (118, 126, 136), 2, 3, 10, 17)
    _rect(ts, (176, 184, 194), 3, 4, 4, 15)
    _rect(ts, (192, 52, 46), 5, 5, 4, 2)  # red stop indicator
    _line(ts, (196, 204, 212), 11, 11, 15, 11, 2)
    p["turnstile"] = add_outline(ts)

    bnc = _new_surf(38, 16)  # Wooden subway bench
    _rect(bnc, (72, 76, 84), 4, 10, 3, 5)
    _rect(bnc, (72, 76, 84), 31, 10, 3, 5)
    _rect(bnc, (124, 92, 58), 1, 3, 36, 4)
    _rect(bnc, (156, 118, 76), 2, 3, 34, 2)
    _rect(bnc, (112, 82, 52), 1, 8, 36, 3)
    p["bench"] = add_outline(bnc)

    vm = _new_surf(22, 30)  # Smashed vending machine
    _rect(vm, (98, 114, 128), 1, 1, 20, 28)
    _rect(vm, (148, 164, 178), 2, 2, 18, 3)
    _rect(vm, (34, 44, 56), 4, 6, 12, 14)   # shattered glass
    _line(vm, (168, 212, 224), 5, 7, 13, 18, 1)
    _line(vm, (168, 212, 224), 14, 8, 7, 17, 1)
    _rect(vm, (22, 24, 30), 4, 22, 14, 5)
    _px(vm, (92, 226, 122), 17, 11)
    p["vending_machine"] = add_outline(vm)

    tt = _new_surf(20, 14)  # Tipped trash bin spilling paper
    _ellipse(tt, (78, 84, 92), 1, 2, 12, 10)
    _rect(tt, (112, 120, 132), 3, 3, 8, 8)
    _rect(tt, (42, 46, 52), 11, 4, 3, 6)
    _rect(tt, (218, 214, 198), 14, 7, 4, 3)
    _rect(tt, (168, 148, 118), 15, 4, 3, 3)
    p["trash_tipped"] = add_outline(tt)

    pil = _new_surf(16, 42)  # Subway concrete pillar + hanging amber lantern
    _rect(pil, (86, 92, 102), 3, 0, 10, 41)
    _rect(pil, (124, 130, 142), 4, 0, 4, 40)
    _rect(pil, (255, 196, 88), 6, 14, 4, 6)
    _px(pil, (255, 244, 192), 7, 16)
    p["subway_pillar"] = add_outline(pil)

    # Apply deterministic 16-bit checkerboard weathering across major biome props
    skip_grit = {"car_rust", "car_tan", "car_grey", "car_flipped", "string_pole", "lantern_post", "streetlamp"}
    for idx_k, (pkey, psurf) in enumerate(list(p.items())):
        if pkey not in skip_grit:
            p[pkey] = add_grit(psurf, seed=700 + idx_k * 17, strength=7)

    return p


# ---------------------------------------------------------------------------
# Pickups
# ---------------------------------------------------------------------------

def _build_pickups() -> dict[str, pygame.Surface]:
    out: dict[str, pygame.Surface] = {}

    ammo = _new_surf(12, 10)
    _rect(ammo, (82, 116, 64), 1, 1, 10, 8)
    _rect(ammo, (118, 162, 88), 2, 2, 8, 3)
    _rect(ammo, (238, 198, 72), 4, 4, 4, 3)
    out["ammo"] = add_outline(ammo)

    med = _new_surf(12, 10)
    _rect(med, (236, 238, 242), 1, 1, 10, 8)
    _rect(med, (218, 42, 42), 5, 2, 2, 6)
    _rect(med, (218, 42, 42), 3, 4, 6, 2)
    out["medkit"] = add_outline(med)

    gr = _new_surf(10, 12)
    _ellipse(gr, (78, 104, 58), 1, 3, 8, 8)
    _rect(gr, (124, 158, 92), 2, 4, 4, 3)
    _rect(gr, (176, 182, 194), 3, 1, 4, 2)
    _px(gr, (255, 214, 72), 6, 2)
    out["grenade"] = add_outline(gr)

    ov = _new_surf(12, 12)
    _ellipse(ov, (255, 192, 42), 0, 0, 12, 12)
    pygame.draw.polygon(ov, (255, 252, 214), [(7, 1), (3, 7), (6, 7), (5, 11), (9, 5), (6, 5)])
    out["overcharge"] = add_outline(ov)

    # Distinct visible weapon crate sprite (steel case + glowing cyan band + gold clasp)
    wc = _new_surf(14, 11)
    _rect(wc, (58, 70, 88), 1, 1, 12, 9)
    _rect(wc, (112, 128, 152), 2, 2, 10, 3)
    _rect(wc, (98, 228, 255), 1, 5, 12, 2)
    _rect(wc, (255, 212, 72), 6, 4, 2, 4)
    _px(wc, (226, 252, 255), 3, 5)
    _px(wc, (226, 252, 255), 10, 5)
    out["weapon_crate"] = add_outline(wc)

    return out


# ---------------------------------------------------------------------------
# Main AssetBank container
# ---------------------------------------------------------------------------

@dataclass
class AssetBank:
    player_frames: list[pygame.Surface] = field(default_factory=list)
    player_back_frames: list[pygame.Surface] = field(default_factory=list)
    player_normals: list[pygame.Surface] = field(default_factory=list)
    player_back_normals: list[pygame.Surface] = field(default_factory=list)
    player_roll: pygame.Surface | None = None
    world_weapons: dict[str, pygame.Surface] = field(default_factory=dict)
    hud_weapons: dict[str, pygame.Surface] = field(default_factory=dict)
    enemy_anims: dict[str, list[pygame.Surface]] = field(default_factory=dict)
    enemy_flashes: dict[str, list[pygame.Surface]] = field(default_factory=dict)
    enemy_glows: dict[str, list[pygame.Surface]] = field(default_factory=dict)
    enemy_normals: dict[str, list[pygame.Surface]] = field(default_factory=dict)
    enemy_extras: dict[str, pygame.Surface] = field(default_factory=dict)
    enemy_foot_pad: dict[str, int] = field(default_factory=dict)
    player_foot_pad: int = 2
    props: dict[str, pygame.Surface] = field(default_factory=dict)
    prop_glows: dict[str, pygame.Surface] = field(default_factory=dict)
    pickups: dict[str, pygame.Surface] = field(default_factory=dict)
    shadows: dict[str, pygame.Surface] = field(default_factory=dict)
    glows: dict[str, pygame.Surface] = field(default_factory=dict)
    fonts: dict[int, pygame.font.Font] = field(default_factory=dict)

    def get_font(self, size: int) -> pygame.font.Font:
        f = self.fonts.get(size)
        if f is None:
            try:
                f = pygame.font.SysFont("consolas", size, bold=True)
            except Exception:
                f = pygame.font.Font(None, size)
            self.fonts[size] = f
        return f


def clean_alpha_islands(surf: pygame.Surface) -> pygame.Surface:
    """Strips stray isolated 1-pixel specks left by 3D-to-pixel down-sampling."""
    w, h = surf.get_size()
    out = surf.copy()
    for y in range(h):
        for x in range(w):
            if out.get_at((x, y))[3] <= 20:
                continue
            neighbors = 0
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and surf.get_at((nx, ny))[3] > 20:
                    neighbors += 1
            if neighbors == 0:
                out.set_at((x, y), (0, 0, 0, 0))
    return out


def add_top_rim(surf: pygame.Surface, boost: int = 24) -> pygame.Surface:
    """Subtle 1-pixel top-edge highlight on player/hero sprites for instant Gungeon-style readability."""
    w, h = surf.get_size()
    out = surf.copy()
    for y in range(1, h):
        for x in range(w):
            r, g, b, a = surf.get_at((x, y))
            if a > 20 and surf.get_at((x, y - 1))[3] <= 20:
                out.set_at(
                    (x, y),
                    (min(255, r + boost), min(255, g + boost), min(255, b + int(boost * 0.65)), a),
                )
    return out


def load_strip(path: Path, frame_w: int, *, outline: bool = True, hero: bool = False) -> list[pygame.Surface]:
    """Loads a horizontal RGBA PNG sprite strip exported from Blender with cleanup & tinted outlines."""
    sheet = pygame.image.load(str(path))
    if pygame.display.get_surface() is not None:
        sheet = sheet.convert_alpha()
    fh = sheet.get_height()
    count = max(1, sheet.get_width() // frame_w)
    frames: list[pygame.Surface] = []
    for i in range(count):
        fr = sheet.subsurface((i * frame_w, 0, frame_w, fh)).copy()
        fr = clean_alpha_islands(fr)
        if hero:
            fr = add_top_rim(fr, boost=26)
        frames.append(add_tinted_outline(fr, factor=0.28, blue_shift=14) if outline else fr)
    return frames


def _to_premult_glow(img: pygame.Surface, pad: int = 1, intensity: float = 1.0) -> pygame.Surface:
    """Premultiplies RGB by alpha onto black so BLEND_RGB_ADD emits clean soft halos with zero box edges."""
    gw, gh = img.get_size()
    padded = pygame.Surface((gw + pad * 2, gh + pad * 2))
    padded.fill((0, 0, 0))
    for gy in range(gh):
        for gx in range(gw):
            r, g, b, a = img.get_at((gx, gy))
            if a > 0:
                af = (a / 255.0) * intensity
                padded.set_at((gx + pad, gy + pad), (min(255, int(r * af)), min(255, int(g * af)), min(255, int(b * af))))
    return padded


def _measure_bottom_pad(frames: list[pygame.Surface]) -> int:
    """Finds transparent pixels beneath the lowest opaque foot pixel so shadows hug boots accurately."""
    if not frames:
        return 2
    min_pad = 999
    for s in frames:
        w, h = s.get_size()
        bot = 0
        for y in range(h - 1, -1, -1):
            found = False
            for x in range(w):
                if s.get_at((x, y))[3] > 20:
                    bot = y
                    found = True
                    break
            if found:
                break
        pad = (h - 1) - bot
        if pad < min_pad:
            min_pad = pad
    return max(0, min_pad if min_pad < 999 else 2)


def load_glow_strip(path: Path, frame_w: int, pad: int = 1, intensity: float = 0.58) -> list[pygame.Surface]:
    """Loads an emissive-only horizontal RGBA PNG strip into premultiplied RGB glow frames."""
    sheet = pygame.image.load(str(path))
    if pygame.display.get_surface() is not None:
        sheet = sheet.convert_alpha()
    fh = sheet.get_height()
    count = max(1, sheet.get_width() // frame_w)
    frames: list[pygame.Surface] = []
    for i in range(count):
        fr = sheet.subsurface((i * frame_w, 0, frame_w, fh)).copy()
        frames.append(_to_premult_glow(fr, pad=pad, intensity=intensity))
    return frames


def _apply_blender_overrides(bank: AssetBank) -> int:
    """Loads Blender 5.0.1 3D-to-pixel-art sprite sheets from ./assets/ when present."""
    adir = Path(__file__).resolve().parent / "assets"
    if not adir.exists():
        return 0
    loaded_count = 0

    def _try_strip(fname: str, fw: int, hero: bool = False) -> list[pygame.Surface] | None:
        nonlocal loaded_count
        p = adir / f"{fname}.png"
        if p.exists():
            loaded_count += 1
            return load_strip(p, fw, outline=True, hero=hero)
        return None

    # Player (32x36 low-tilt 3/4 front & back views + hero rim highlight + normal maps!)
    pf = _try_strip("player_strip", 32, hero=True)
    if pf:
        bank.player_frames = pf
    pbf = _try_strip("player_back_strip", 32, hero=True)
    if pbf:
        bank.player_back_frames = pbf
    pn = adir / "player_normal.png"
    if pn.exists():
        bank.player_normals = load_strip(pn, 32, outline=False)
    pbn = adir / "player_back_normal.png"
    if pbn.exists():
        bank.player_back_normals = load_strip(pbn, 32, outline=False)
    pr = _try_strip("player_roll", 32, hero=True)
    if pr:
        bank.player_roll = pr[0]

    # All 26 Enemies (updated 32x36+ canvases for crisp low-tilt faces, visors & distinct silhouettes)
    enemy_strips = {
        "shambler": 32, "runner": 32, "hazmat": 32, "lab_runner": 32,
        "bloated": 38, "drowned": 32, "bog": 34, "welder": 32,
        "miner": 32, "riot_cop": 32, "crawler": 32, "parka": 32,
        "clown": 32, "balloon_runner": 34, "outlaw": 32, "commuter": 32,
        "sewer_zombie": 32, "juggernaut": 42, "ice_brute": 42,
        "strongman": 48, "prospector": 42, "electro_brute": 42,
        "ringmaster": 40, "gator": 48, "scorpion": 38, "wolf": 36,
        "street_dog": 32, "lab_rat": 20, "sewer_rat": 20,
        "moccasin": 34, "rattlesnake": 30, "swamp_witch": 32,
        "cinder_beetle": 28, "frost_spider": 30,
        "boss_wrecker": 48, "boss_specimen_zero": 48, "boss_bonejaw": 68,
        "boss_forgemaster": 48, "boss_wendigo": 48,
        "boss_deadeye": 38, "boss_boomer": 38, "boss_conductor": 48,
    }
    for key, fw in enemy_strips.items():
        frames = _try_strip(f"{key}_strip", fw)
        if frames:
            bank.enemy_anims[key] = frames
            bank.enemy_flashes[key] = [make_flash(fr) for fr in frames]
        gp = adir / f"{key}_glow.png"
        if gp.exists():
            # Keep glowing enemy hues saturated instead of clipping bright bases to white
            g_int = 0.48 if key in ("ice_brute", "juggernaut", "gator", "riot_cop") else 0.58
            bank.enemy_glows[key] = load_glow_strip(gp, fw, pad=1, intensity=g_int)
        np_path = adir / f"{key}_normal.png"
        if np_path.exists():
            bank.enemy_normals[key] = load_strip(np_path, fw, outline=False)

    # Unmasked armored enemy variants
    for key in ("welder_unmasked", "miner_unmasked", "riot_cop_unmasked"):
        frames = _try_strip(key, 32)
        if frames:
            bank.enemy_extras[key] = frames[0]

    # Hero 3D / Godot HD-2D Biome Props (single PNGs, auto-sized!)
    godot_props = (
        "car_rust", "car_tan", "car_grey", "car_flipped",
        "canyon_pickup", "cargo_red", "cargo_blue",
        "bio_barrel", "bio_barrel_tip", "gas_canister",
        "burning_barrel", "wood_crate", "furnace",
        "radar_dish", "cypress_tree", "rowboat",
        "ticket_booth", "popcorn_cart", "vending_machine",
        "streetlamp", "lantern_post", "lab_desk",
        "gurney", "subway_pillar", "turnstile", "bench", "circus_cannon",
    )
    for key in godot_props:
        p = adir / f"{key}.png"
        if p.exists():
            img = pygame.image.load(str(p))
            if pygame.display.get_surface() is not None:
                img = img.convert_alpha()
            loaded_count += 1
            bank.props[key] = add_tinted_outline(clean_alpha_islands(img), factor=0.28, blue_shift=14)
        gp = adir / f"{key}_glow.png"
        if gp.exists():
            gimg = pygame.image.load(str(gp))
            if pygame.display.get_surface() is not None:
                gimg = gimg.convert_alpha()
            bank.prop_glows[key] = _to_premult_glow(gimg, pad=1)

    return loaded_count


def build_assets() -> AssetBank:
    bank = AssetBank()
    bank.player_frames, bank.player_roll = _build_player_frames()
    bank.world_weapons = _build_world_weapons()
    bank.hud_weapons = _build_hud_weapon_icons()
    bank.enemy_anims, bank.enemy_flashes, bank.enemy_extras = _build_enemies()
    bank.props = _build_props()
    bank.pickups = _build_pickups()
    _apply_blender_overrides(bank)

    # Procedural pixel-art silhouettes for the 6 new Special Infected
    _special_palettes = {
        "spitter":  ((102, 214, 76), (62, 124, 52), (44, 62, 48), (218, 255, 92), False),
        "lurker":   ((96, 86, 118), (52, 46, 68), (38, 34, 46), (255, 92, 168), False),
        "exploder": ((236, 124, 42), (168, 62, 28), (64, 40, 34), (255, 232, 92), False),
        "shielded": ((92, 126, 152), (54, 72, 92), (38, 44, 54), (168, 224, 255), True),
        "summoner": ((132, 68, 178), (68, 36, 98), (34, 24, 48), (112, 255, 196), False),
        "screamer": ((214, 82, 98), (146, 46, 58), (56, 36, 42), (255, 240, 148), False),
    }
    for sp_id, (skin, coat, pants, eye, has_shield) in _special_palettes.items():
        if sp_id in bank.enemy_anims:
            continue
        frames: list[pygame.Surface] = []
        for fi in range(4):
            s = _new_surf(24, 26)
            bob = -1 if fi % 2 == 1 else 0
            # Legs with 4-frame stride
            lx = 7 if fi in (0, 1) else 9
            rx = 13 if fi in (0, 1) else 11
            _rect(s, pants, lx, 19, 4, 6)
            _rect(s, pants, rx, 19, 4, 6)
            # Torso silhouette tailored per special
            if sp_id == "exploder":
                pygame.draw.ellipse(s, coat, (5, 9 + bob, 14, 12))
                pygame.draw.ellipse(s, eye, (8, 11 + bob, 8, 6))
            elif sp_id == "summoner":
                pygame.draw.polygon(s, coat, [(12, 6 + bob), (5, 21 + bob), (19, 21 + bob)])
                _rect(s, eye, 18, 8 + bob, 3, 12)
            else:
                _rect(s, coat, 7, 11 + bob, 10, 9)
            # Head
            _rect(s, skin, 8, 4 + bob, 8, 7)
            if sp_id == "screamer":
                # Open screaming jaw!
                _rect(s, (24, 14, 18), 10, 8 + bob, 5, 3)
            _rect(s, eye, 13, 6 + bob, 2, 2)
            if has_shield:
                _rect(s, (162, 178, 196), 16, 7 + bob, 5, 14)
                _rect(s, eye, 17, 9 + bob, 3, 3)
            out_f = add_outline(s)
            frames.append(out_f)
        bank.enemy_anims[sp_id] = frames
        bank.enemy_flashes[sp_id] = [make_flash(fr) for fr in frames]

    # Biome-unique explosive/hazard object sprites (zero cross-biome red canister reuse!)
    def _mk_explosive(fn) -> pygame.Surface:
        s = _new_surf(14, 16)
        fn(s)
        return add_outline(s)

    def _draw_city_can(s):
        _rect(s, (186, 42, 38), 2, 3, 10, 11)
        _rect(s, (226, 68, 56), 3, 4, 4, 9)
        _rect(s, (248, 206, 68), 2, 7, 10, 3)
        _rect(s, (92, 96, 106), 5, 1, 4, 2)

    def _draw_bio_drum(s):
        _rect(s, (188, 174, 42), 2, 3, 10, 11)
        _rect(s, (238, 224, 68), 3, 4, 4, 9)
        _rect(s, (28, 32, 24), 2, 6, 10, 3)
        _rect(s, (146, 246, 56), 5, 6, 4, 3)

    def _draw_bayou_fuel(s):
        _rect(s, (112, 74, 46), 2, 3, 10, 11)
        _rect(s, (148, 98, 62), 3, 4, 4, 9)
        _rect(s, (68, 48, 34), 2, 6, 10, 2)
        _rect(s, (228, 146, 52), 5, 9, 4, 3)

    def _draw_smeltery_oil(s):
        _rect(s, (46, 48, 54), 2, 3, 10, 11)
        _rect(s, (78, 82, 92), 3, 4, 4, 9)
        _rect(s, (242, 116, 28), 2, 7, 10, 3)
        _rect(s, (255, 206, 68), 4, 8, 6, 1)

    def _draw_frost_tank(s):
        _rect(s, (78, 152, 198), 3, 2, 8, 12)
        _rect(s, (152, 218, 248), 4, 3, 3, 10)
        _rect(s, (236, 248, 255), 3, 7, 8, 2)
        _rect(s, (196, 68, 58), 5, 1, 4, 2)

    def _draw_carnival_gas(s):
        _rect(s, (218, 54, 62), 3, 2, 8, 12)
        _rect(s, (242, 228, 192), 3, 5, 8, 2)
        _rect(s, (242, 228, 192), 3, 9, 8, 2)
        _rect(s, (238, 196, 68), 5, 1, 4, 2)

    def _draw_canyon_tnt(s):
        _rect(s, (128, 84, 48), 1, 4, 12, 10)
        _rect(s, (162, 112, 68), 2, 5, 10, 3)
        _rect(s, (196, 44, 38), 3, 8, 8, 4)
        _rect(s, (255, 228, 92), 5, 9, 4, 2)

    def _draw_subway_cell(s):
        _rect(s, (56, 64, 76), 2, 3, 10, 11)
        _rect(s, (246, 206, 56), 2, 6, 10, 4)
        _rect(s, (88, 232, 255), 4, 7, 6, 2)
        _rect(s, (198, 212, 224), 4, 1, 2, 2)
        _rect(s, (198, 212, 224), 8, 1, 2, 2)

    bank.props["explosive_city"] = _mk_explosive(_draw_city_can)
    bank.props["explosive_biolab"] = _mk_explosive(_draw_bio_drum)
    bank.props["explosive_bayou"] = _mk_explosive(_draw_bayou_fuel)
    bank.props["explosive_smeltery"] = _mk_explosive(_draw_smeltery_oil)
    bank.props["explosive_frost"] = _mk_explosive(_draw_frost_tank)
    bank.props["explosive_carnival"] = _mk_explosive(_draw_carnival_gas)
    bank.props["explosive_canyon"] = _mk_explosive(_draw_canyon_tnt)
    bank.props["explosive_subway"] = _mk_explosive(_draw_subway_cell)

    bank.player_foot_pad = _measure_bottom_pad(bank.player_frames)
    bank.enemy_foot_pad = {k: _measure_bottom_pad(v) for k, v in bank.enemy_anims.items()}

    bank.shadows = {
        "small": make_shadow(14, 6, 105),
        "med": make_shadow(18, 8, 110),
        "large": make_shadow(24, 10, 120),
        "gator": make_shadow(34, 9, 105),
    }

    bank.glows = {
        "orange_lg": make_glow(88, (255, 162, 64), 0.72),
        "orange_md": make_glow(52, (255, 148, 48), 0.85),
        "muzzle": make_glow(44, (255, 184, 72), 1.0),
        "cyan_lg": make_glow(80, (82, 232, 248), 0.58),
        "acid_sm": make_glow(34, (132, 248, 52), 0.65),
        "lava_md": make_glow(58, (255, 108, 28), 0.72),
        "amber_md": make_glow(58, (255, 192, 82), 0.75),
        "bulb_sm": make_glow(28, (255, 206, 108), 0.72),
        "blast": make_glow(96, (255, 174, 62), 1.0),
        "overcharge": make_glow(26, (255, 212, 64), 0.75),
    }

    # Pre-warm common crisp pixel fonts
    for sz in (7, 8, 9, 10, 11, 12, 14, 18, 22):
        bank.get_font(sz)

    return bank

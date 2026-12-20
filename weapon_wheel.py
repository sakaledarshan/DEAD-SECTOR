"""Radial Weapon Wheel selector (GTA V / DOOM Eternal style, matched to DEAD SECTOR's 480x270 pixel art)."""

from __future__ import annotations

import math

import pygame

from hud import _draw_px_text, _draw_text, _px_text_width
from settings import (
    COLOR_CYAN,
    COLOR_GOLD,
    COLOR_GREEN,
    COLOR_RED_BRIGHT,
    COLOR_WHITE,
    OUTLINE,
    VIRTUAL_H,
    VIRTUAL_W,
)

# Geometry tuned cleanly for 480x270 virtual canvas (clears 26px top HUD & fits up to 12 weapons!)
WHEEL_CX = VIRTUAL_W // 2
WHEEL_CY = 148
OUTER_R = 112
INNER_R = 34


def wheel_slice_index(mouse_vx: float, mouse_vy: float, count: int, deadzone: float = 16.0) -> int:
    """Returns selected weapon index for mouse position relative to wheel center, or -1 inside deadzone."""
    if count <= 0:
        return -1
    dx = mouse_vx - WHEEL_CX
    dy = mouse_vy - WHEEL_CY
    if dx * dx + dy * dy < deadzone * deadzone:
        return -1
    # Slot 0 sits cleanly at 12 o'clock (-pi/2), proceeding clockwise!
    ang = math.atan2(dy, dx) + math.pi * 0.5
    ang %= math.tau
    step = math.tau / count
    return int(((ang + step * 0.5) % math.tau) / step) % count


def draw_weapon_wheel(
    surf: pygame.Surface,
    assets,
    player,
    hover_idx: int,
    t: float = 0.0,
) -> None:
    """Draws the crisp translucent radial weapon wheel inspired by the reference image."""
    weapons = player.loadout
    count = len(weapons)
    if count == 0:
        return
    selected_idx = hover_idx if 0 <= hover_idx < count else player.weapon_idx

    # Subtle fullscreen dim behind the wheel for instant combat readability
    veil = pygame.Surface((VIRTUAL_W, VIRTUAL_H), pygame.SRCALPHA)
    veil.fill((8, 10, 16, 130))
    surf.blit(veil, (0, 0))

    # Translucent dark slate outer wheel disc (matches reference ring silhouette!)
    disc = pygame.Surface((OUTER_R * 2 + 8, OUTER_R * 2 + 8), pygame.SRCALPHA)
    dcx, dcy = OUTER_R + 4, OUTER_R + 4
    pygame.draw.circle(disc, (18, 22, 32, 210), (dcx, dcy), OUTER_R)
    pygame.draw.circle(disc, (78, 92, 114, 185), (dcx, dcy), OUTER_R, 2)

    # Radial divider spokes cleanly separating every slice
    step = math.tau / count
    for i in range(count):
        div_ang = -math.pi * 0.5 + (i - 0.5) * step
        x0 = dcx + int(math.cos(div_ang) * INNER_R)
        y0 = dcy + int(math.sin(div_ang) * INNER_R)
        x1 = dcx + int(math.cos(div_ang) * OUTER_R)
        y1 = dcy + int(math.sin(div_ang) * OUTER_R)
        pygame.draw.line(disc, (162, 178, 202, 150), (x0, y0), (x1, y1), 1)

    # Active slice highlight wedge & outer cyan arc
    sel_ang = -math.pi * 0.5 + selected_idx * step
    slice_pts: list[tuple[int, int]] = []
    for k in range(13):
        a = sel_ang - step * 0.5 + step * (k / 12.0)
        slice_pts.append((dcx + int(math.cos(a) * (OUTER_R - 2)), dcy + int(math.sin(a) * (OUTER_R - 2))))
    inner_pts: list[tuple[int, int]] = []
    for k in range(12, -1, -1):
        a = sel_ang - step * 0.5 + step * (k / 12.0)
        inner_pts.append((dcx + int(math.cos(a) * INNER_R), dcy + int(math.sin(a) * INNER_R)))
    pygame.draw.polygon(disc, (58, 168, 210, 48), slice_pts + inner_pts)
    if len(slice_pts) >= 2:
        pygame.draw.lines(disc, (98, 228, 255, 235), False, slice_pts, 3)

    surf.blit(disc, (WHEEL_CX - dcx, WHEEL_CY - dcy))

    # Adaptive node sizing so 4, 6, 8, 10, and 12 weapons all breathe cleanly with zero overlap
    if count <= 6:
        node_r, ring_r = 18, 76
    elif count <= 9:
        node_r, ring_r = 15, 79
    else:
        node_r, ring_r = 13, 80
    slot_r = ring_r + node_r + 7

    # Center hub circle first so badges, pointer wedge, and ammo pills never clip behind it
    pygame.draw.circle(surf, OUTLINE, (WHEEL_CX, WHEEL_CY), INNER_R + 2)
    pygame.draw.circle(surf, (22, 26, 38), (WHEEL_CX, WHEEL_CY), INNER_R)
    pygame.draw.circle(surf, COLOR_CYAN, (WHEEL_CX, WHEEL_CY), INNER_R, 1)

    # Crisp directional wedge pointer on the hub rim pointing outward toward selected weapon
    p_tip = (WHEEL_CX + int(round(math.cos(sel_ang) * (INNER_R + 7))), WHEEL_CY + int(round(math.sin(sel_ang) * (INNER_R + 7))))
    p_l = (WHEEL_CX + int(round(math.cos(sel_ang - 0.24) * (INNER_R - 1))), WHEEL_CY + int(round(math.sin(sel_ang - 0.24) * (INNER_R - 1))))
    p_r = (WHEEL_CX + int(round(math.cos(sel_ang + 0.24) * (INNER_R - 1))), WHEEL_CY + int(round(math.sin(sel_ang + 0.24) * (INNER_R - 1))))
    pygame.draw.polygon(surf, OUTLINE, [p_tip, p_l, p_r], 2)
    pygame.draw.polygon(surf, COLOR_CYAN, [p_tip, p_l, p_r])

    # Pass 1: draw circular weapon badges, silhouettes, and outer slot numbers
    ammo_items: list[tuple[int, int, str, tuple[int, int, int], bool, tuple[int, int, int]]] = []
    for i, w in enumerate(weapons):
        ang = -math.pi * 0.5 + i * step
        nx = WHEEL_CX + int(round(math.cos(ang) * ring_r))
        ny = WHEEL_CY + int(round(math.sin(ang) * ring_r))
        is_sel = i == selected_idx
        is_eq = i == player.weapon_idx
        evolved = w.id in getattr(player, "evolved_weapons", {})

        # Bright circular badge (inspired directly by reference image!)
        bg_col = (244, 248, 255) if is_sel else (214, 222, 232)
        rim_col = COLOR_GOLD if evolved else (COLOR_CYAN if is_sel else (COLOR_GREEN if is_eq else OUTLINE))
        pygame.draw.circle(surf, OUTLINE, (nx, ny), node_r + 2)
        pygame.draw.circle(surf, bg_col, (nx, ny), node_r)
        pygame.draw.circle(surf, rim_col, (nx, ny), node_r, 2 if (is_sel or is_eq or evolved) else 1)

        # Distinct procedural weapon silhouette icon centered inside circle
        icon = assets.hud_weapons.get(w.id) or assets.hud_weapons.get("rifle")
        if icon is not None:
            max_iw = node_r * 2 - 6
            if icon.get_width() > max_iw:
                sc = max_iw / icon.get_width()
                icon = pygame.transform.scale(icon, (max(4, int(icon.get_width() * sc)), max(4, int(icon.get_height() * sc))))
            surf.blit(icon, (nx - icon.get_width() // 2, ny - icon.get_height() // 2))

        # Slot index placed radially outside in upper half and inside in lower half so it never hits ammo pills
        slot_r_i = (ring_r - node_r - 7) if math.sin(ang) > 0.45 else slot_r
        sx = WHEEL_CX + int(round(math.cos(ang) * slot_r_i))
        sy = WHEEL_CY + int(round(math.sin(ang) * slot_r_i)) - 2
        _draw_px_text(surf, str(i + 1), sx, sy, COLOR_GOLD if is_sel else COLOR_WHITE, align="center")

        # Queue compact ammo pill directly beneath each weapon circle for crisp zero-overlap reading
        mag = player.mags[i]
        res = player.reserves[i]
        if w.is_melee:
            ammo_lbl = "MELEE"
            ammo_col = COLOR_GOLD
        elif w.infinite_reserve:
            ammo_lbl = f"{mag}/INF"
            ammo_col = COLOR_WHITE if mag > 0 else COLOR_RED_BRIGHT
        else:
            ammo_lbl = f"{mag}/{res}"
            ammo_col = COLOR_WHITE if (mag + res) > 0 else COLOR_RED_BRIGHT
        ammo_items.append((nx, ny + node_r + 4, ammo_lbl, ammo_col, is_sel, rim_col))

    # Pass 2: draw ammo pills on top so text is always 100% legible and never clipped
    for lx, ly, ammo_lbl, ammo_col, is_sel, rim_col in ammo_items:
        tw = _px_text_width(ammo_lbl) + 4
        rx = lx - tw // 2
        ry = ly - 3
        pygame.draw.rect(surf, (14, 18, 26), (rx, ry, tw, 9))
        pygame.draw.rect(surf, rim_col if is_sel else (86, 98, 118), (rx, ry, tw, 9), 1)
        _draw_px_text(surf, ammo_lbl, lx, ly - 1, ammo_col, align="center", shadow=False)

    # Hub text: selected weapon name + quick stat + gun count + hint
    sel_w = weapons[selected_idx]
    ev_info = getattr(player, "evolved_weapons", {}).get(sel_w.id)
    title = ev_info[0] if ev_info is not None else sel_w.hud_label
    if len(title) > 12:
        title = title[:12]
    _draw_px_text(surf, title, WHEEL_CX, WHEEL_CY - 12, COLOR_GOLD if ev_info else COLOR_WHITE, align="center")
    if sel_w.is_melee:
        stat = f"DMG {int(sel_w.damage)} ARC"
    elif sel_w.pellets > 1:
        stat = f"DMG {int(sel_w.damage)}X{sel_w.pellets}"
    else:
        stat = f"DMG {int(sel_w.damage)}"
    _draw_px_text(surf, stat, WHEEL_CX, WHEEL_CY - 2, COLOR_CYAN, align="center")
    _draw_px_text(surf, f"{count}/12 GUNS", WHEEL_CX, WHEEL_CY + 8, (196, 206, 222), align="center")
    _draw_px_text(surf, "RELEASE Q", WHEEL_CX, WHEEL_CY + 18, COLOR_GOLD, align="center")

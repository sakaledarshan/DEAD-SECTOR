"""Retro 16-bit arcade HUD bar, Title Screen + Biome Selector, Wave-Clear perks, Pause & Game Over."""

from __future__ import annotations

import math

import pygame

from assets_gen import AssetBank
from entities import Player
from settings import (
    BIOMES,
    BOSS_DISPLAY_NAMES,
    COLOR_CYAN,
    COLOR_DARK_GRAY,
    COLOR_GOLD,
    COLOR_GRAY,
    COLOR_GREEN,
    COLOR_ORANGE,
    COLOR_RED,
    COLOR_RED_BRIGHT,
    COLOR_RED_DARK,
    COLOR_WHITE,
    COLOR_YELLOW,
    HUD_BG,
    HUD_BORDER,
    HUD_H,
    OUTLINE,
    PLAYER_DASH_COOLDOWN,
    UpgradeSpec,
    VIRTUAL_H,
    VIRTUAL_W,
)


def _draw_text(
    surf: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    x: int,
    y: int,
    color: tuple[int, int, int],
    *,
    align: str = "left",
    shadow: bool = True,
) -> pygame.Rect:
    if shadow:
        sh = font.render(text, False, (10, 10, 14))
        r_sh = sh.get_rect()
        if align == "center":
            r_sh.midtop = (x + 1, y + 1)
        elif align == "right":
            r_sh.topright = (x + 1, y + 1)
        else:
            r_sh.topleft = (x + 1, y + 1)
        surf.blit(sh, r_sh)
    img = font.render(text, False, color)
    r = img.get_rect()
    if align == "center":
        r.midtop = (x, y)
    elif align == "right":
        r.topright = (x, y)
    else:
        r.topleft = (x, y)
    surf.blit(img, r)
    return r


# ---------------------------------------------------------------------------
# Crisp Built-In 3x5 / 4x5 Pixel Bitmap Font (Zero Distortion at 480x270!)
# ---------------------------------------------------------------------------

_PX_FONT: dict[str, tuple[str, ...]] = {
    "A": ("0110", "1001", "1111", "1001", "1001"),
    "B": ("1110", "1001", "1110", "1001", "1110"),
    "C": ("0111", "1000", "1000", "1000", "0111"),
    "D": ("1110", "1001", "1001", "1001", "1110"),
    "E": ("1111", "1000", "1110", "1000", "1111"),
    "F": ("1111", "1000", "1110", "1000", "1000"),
    "G": ("0111", "1000", "1011", "1001", "0111"),
    "H": ("1001", "1001", "1111", "1001", "1001"),
    "I": ("111", "010", "010", "010", "111"),
    "J": ("0011", "0001", "0001", "1001", "0110"),
    "K": ("1001", "1010", "1100", "1010", "1001"),
    "L": ("1000", "1000", "1000", "1000", "1111"),
    "M": ("10001", "11011", "10101", "10001", "10001"),
    "N": ("1001", "1101", "1011", "1001", "1001"),
    "O": ("0110", "1001", "1001", "1001", "0110"),
    "P": ("1110", "1001", "1110", "1000", "1000"),
    "Q": ("0110", "1001", "1011", "0110", "0001"),
    "R": ("1110", "1001", "1110", "1010", "1001"),
    "S": ("0111", "1000", "0110", "0001", "1110"),
    "T": ("111", "010", "010", "010", "010"),
    "U": ("1001", "1001", "1001", "1001", "0110"),
    "V": ("1001", "1001", "1001", "0110", "0110"),
    "W": ("10001", "10001", "10101", "11011", "10001"),
    "X": ("1001", "0110", "0110", "0110", "1001"),
    "Y": ("101", "101", "010", "010", "010"),
    "Z": ("1111", "0010", "0100", "1000", "1111"),
    "0": ("0110", "1011", "1101", "1001", "0110"),
    "1": ("010", "110", "010", "010", "111"),
    "2": ("1110", "0001", "0110", "1000", "1111"),
    "3": ("1110", "0001", "0110", "0001", "1110"),
    "4": ("1001", "1001", "1111", "0001", "0001"),
    "5": ("1111", "1000", "1110", "0001", "1110"),
    "6": ("0111", "1000", "1110", "1001", "0110"),
    "7": ("1111", "0001", "0010", "0100", "0100"),
    "8": ("0110", "1001", "0110", "1001", "0110"),
    "9": ("0110", "1001", "0111", "0001", "1110"),
    ".": ("0", "0", "0", "0", "1"),
    ",": ("00", "00", "00", "01", "10"),
    ":": ("0", "1", "0", "1", "0"),
    "-": ("000", "000", "111", "000", "000"),
    "+": ("000", "010", "111", "010", "000"),
    "/": ("001", "001", "010", "100", "100"),
    "%": ("1001", "0010", "0100", "1001", "0000"),
    "$": ("010", "111", "110", "011", "111"),
    "?": ("110", "001", "010", "000", "010"),
    "*": ("000", "101", "010", "101", "000"),
    "|": ("1", "1", "1", "1", "1"),
    "&": ("0110", "1001", "0110", "1010", "0101"),
    "!": ("1", "1", "1", "0", "1"),
    "[": ("11", "10", "10", "10", "11"),
    "]": ("11", "01", "01", "01", "11"),
    "(": ("01", "10", "10", "10", "01"),
    ")": ("10", "01", "01", "01", "10"),
    " ": ("00", "00", "00", "00", "00"),
}


def _px_text_width(text: str) -> int:
    if not text:
        return 0
    total = 0
    for ch in text.upper():
        g = _PX_FONT.get(ch, _PX_FONT[" "])
        total += len(g[0]) + 1
    return max(0, total - 1)


def _draw_px_text(
    surf: pygame.Surface,
    text: str,
    x: int,
    y: int,
    color: tuple[int, int, int],
    align: str = "left",
    shadow: bool = True,
) -> pygame.Rect:
    """Renders crisp integer-aligned 5px-tall bitmap pixel text with zero aliasing blur."""
    txt = text.upper()
    tw = _px_text_width(txt)
    if align == "center":
        sx = x - tw // 2
    elif align == "right":
        sx = x - tw
    else:
        sx = x

    sw, sh = surf.get_size()
    if shadow:
        cx = sx
        for ch in txt:
            g = _PX_FONT.get(ch, _PX_FONT[" "])
            for ry, row in enumerate(g):
                for rx, bit in enumerate(row):
                    if bit == "1":
                        px, py = cx + rx + 1, y + ry + 1
                        if 0 <= px < sw and 0 <= py < sh:
                            surf.set_at((px, py), OUTLINE)
            cx += len(g[0]) + 1

    cx = sx
    for ch in txt:
        g = _PX_FONT.get(ch, _PX_FONT[" "])
        for ry, row in enumerate(g):
            for rx, bit in enumerate(row):
                if bit == "1":
                    px, py = cx + rx, y + ry
                    if 0 <= px < sw and 0 <= py < sh:
                        surf.set_at((px, py), color)
        cx += len(g[0]) + 1
    return pygame.Rect(sx, y, tw, 5)


def draw_hud(
    surf: pygame.Surface,
    assets: AssetBank,
    player: Player,
    score: int,
    wave_num: int,
    biome_name: str,
    enemies_left: int,
    muted: bool,
    auto_fire: bool = False,
    combo: int = 0,
    mine_charges: int = 0,
    turret_charges: int = 0,
    xp_ratio: float = 0.0,
    level: int = 1,
) -> None:
    """Draws the iconic 26 px dark slate top arcade HUD bar."""
    pygame.draw.rect(surf, HUD_BG, (0, 0, VIRTUAL_W, HUD_H))
    pygame.draw.line(surf, HUD_BORDER, (0, HUD_H - 1), (VIRTUAL_W, HUD_H - 1), 1)
    pygame.draw.line(surf, OUTLINE, (0, HUD_H), (VIRTUAL_W, HUD_H), 1)

    f_hud = assets.get_font(9)
    f_sm = assets.get_font(8)

    # --- Left: 1P + segmented red health pips + compact dash-stamina strip ---
    _draw_text(surf, f_hud, "1P", 6, 4, COLOR_WHITE)
    bar_x = 22
    bar_y = 4
    pips = player.max_hp
    pip_w = max(3, min(7, 68 // max(1, pips) - 1))
    bar_w = min(76, pips * (pip_w + 1) + 3)
    pygame.draw.rect(surf, OUTLINE, (bar_x - 1, bar_y - 1, bar_w + 2, 10))
    pygame.draw.rect(surf, (44, 48, 58), (bar_x, bar_y, bar_w, 8))
    for i in range(pips):
        px = bar_x + 2 + i * (pip_w + 1)
        if i < player.hp:
            pygame.draw.rect(surf, COLOR_RED_DARK, (px, bar_y + 1, pip_w, 6))
            pygame.draw.rect(surf, COLOR_RED, (px, bar_y + 1, pip_w, 4))
            pygame.draw.rect(surf, COLOR_RED_BRIGHT, (px, bar_y + 1, pip_w, 2))
        else:
            pygame.draw.rect(surf, (26, 28, 36), (px, bar_y + 1, pip_w, 6))

    # Dash stamina strip underneath HP bar
    dash_ratio = 1.0 - max(0.0, min(1.0, player.dash_cd / PLAYER_DASH_COOLDOWN))
    st_w = bar_w
    pygame.draw.rect(surf, (28, 32, 42), (bar_x, 16, st_w, 4))
    fill_w = int((st_w - 2) * dash_ratio)
    if fill_w > 0:
        col = COLOR_CYAN if dash_ratio >= 0.99 else (72, 152, 186)
        pygame.draw.rect(surf, col, (bar_x + 1, 17, fill_w, 2))
    if player.armor > 0:
        for ai in range(min(6, player.armor)):
            ax = bar_x + bar_w + 3 + ai * 5
            pygame.draw.rect(surf, OUTLINE, (ax, bar_y + 1, 4, 7))
            pygame.draw.rect(surf, COLOR_CYAN, (ax + 1, bar_y + 2, 2, 5))
    if player.overcharge_timer > 0:
        _draw_px_text(surf, "2X!", bar_x + st_w + 4, 15, COLOR_YELLOW)
    # Thin XP progress strip along bottom border of top HUD bar
    if xp_ratio > 0.0:
        xw = int(VIRTUAL_W * max(0.0, min(1.0, xp_ratio)))
        pygame.draw.rect(surf, (88, 224, 156), (0, HUD_H - 2, xw, 1))

    # --- Center-Left: SCORE ---
    _draw_text(surf, f_hud, f"SCORE: {score:06,d}", 104, 4, COLOR_GOLD)

    # --- Center: WAVE / BIOME ---
    _draw_text(surf, f_hud, f"WAVE {wave_num:02d} / {biome_name}", 256, 3, COLOR_WHITE, align="center")
    if enemies_left > 0:
        _draw_px_text(surf, f"HOSTILES: {enemies_left}", 256, 16, COLOR_GRAY, align="center")
    if muted:
        _draw_px_text(surf, "[MUTED]", 104, 16, (186, 102, 102))
    elif combo >= 2:
        _draw_px_text(surf, f"COMBO X{min(8, combo)}!", 104, 16, COLOR_YELLOW if combo >= 4 else COLOR_ORANGE)
    elif auto_fire:
        _draw_px_text(surf, "[AUTO-FIRE]", 104, 16, COLOR_CYAN)

    # --- Right: AMMO + pixel weapon icon + grenades ---
    w = player.weapon
    icon = assets.hud_weapons.get(w.id) or assets.hud_weapons.get("rifle")
    icon_x = VIRTUAL_W - (icon.get_width() + 5 if icon else 42)
    if icon:
        surf.blit(icon, (icon_x, 2))

    if player.in_water:
        ammo_txt = "NO WEAPON [WATER]"
        ammo_col = (126, 212, 232)
    elif w.is_melee:
        ammo_txt = "MELEE: READY"
        ammo_col = COLOR_GOLD
    elif player.reloading:
        ammo_txt = "RELOADING..."
        ammo_col = COLOR_YELLOW
    elif w.infinite_reserve:
        ammo_txt = f"{w.ammo_prefix} {player.mag:02d}/INF"
        ammo_col = COLOR_WHITE if player.mag > 0 else COLOR_RED_BRIGHT
    else:
        ammo_txt = f"{w.ammo_prefix} {player.mag:02d}/{player.reserve:02d}"
        ammo_col = COLOR_WHITE if player.mag > 0 else COLOR_RED_BRIGHT
    _draw_text(surf, f_hud, ammo_txt, icon_x - 5, 3, ammo_col, align="right")

    # Grenade icons & active weapon indicator + optional mine/turret charges + evolved label
    gr_icon = assets.hud_weapons.get("grenade")
    gx = VIRTUAL_W - 8
    for i in range(player.grenades):
        if gr_icon:
            surf.blit(gr_icon, (gx - gr_icon.get_width(), 13))
        gx -= 8
    ev_info = getattr(player, "evolved_weapons", {}).get(w.id)
    w_lbl = ev_info[0] if ev_info is not None else w.hud_label
    dep_bits = []
    if mine_charges > 0:
        dep_bits.append(f"[E]M:{mine_charges}")
    if turret_charges > 0:
        dep_bits.append(f"[T]T:{turret_charges}")
    dep_txt = ("  " + " ".join(dep_bits)) if dep_bits else ""
    _draw_px_text(surf, f"[{player.weapon_idx + 1}] {w_lbl}{dep_txt}", min(icon_x - 5, gx - 4), 16, COLOR_CYAN if ev_info else COLOR_GRAY, align="right")


def draw_crosshair(
    surf: pygame.Surface,
    x: int,
    y: int,
    reloading: bool = False,
    in_water: bool = False,
    reload_prog: float = 0.0,
) -> None:
    if in_water:
        # Dim water-locked crosshair with small diagonal slash so player knows weapons can't fire
        pygame.draw.circle(surf, OUTLINE, (x, y), 6, 2)
        pygame.draw.circle(surf, (112, 198, 214), (x, y), 5, 1)
        pygame.draw.line(surf, OUTLINE, (x - 4, y + 4), (x + 4, y - 4), 3)
        pygame.draw.line(surf, (218, 92, 82), (x - 4, y + 4), (x + 4, y - 4), 1)
        return
    if reloading:
        # Diegetic radial reload progress arc right around the crosshair (12 o'clock clockwise!)
        r = 9
        pygame.draw.circle(surf, (18, 22, 30), (x, y), r, 1)
        prog = max(0.0, min(1.0, reload_prog))
        end_ang = math.pi * 0.5 - prog * math.tau
        if prog > 0.02:
            pts = []
            steps = max(3, int(prog * 20))
            for k in range(steps + 1):
                a = -math.pi * 0.5 + (prog * math.tau) * (k / steps)
                pts.append((x + int(round(math.cos(a) * r)), y + int(round(math.sin(a) * r))))
            pygame.draw.lines(surf, COLOR_YELLOW, False, pts, 2)
            tip_x, tip_y = pts[-1]
            pygame.draw.rect(surf, COLOR_WHITE, (tip_x - 1, tip_y - 1, 2, 2))
    col = COLOR_YELLOW if reloading else (255, 244, 192)
    # Dark outline cross
    for dx, dy in ((-5, 0), (-4, 0), (-3, 0), (3, 0), (4, 0), (5, 0), (0, -5), (0, -4), (0, -3), (0, 3), (0, 4), (0, 5)):
        pygame.draw.rect(surf, OUTLINE, (x + dx - 1, y + dy - 1, 3, 3))
    pygame.draw.line(surf, col, (x - 5, y), (x - 2, y), 1)
    pygame.draw.line(surf, col, (x + 2, y), (x + 5, y), 1)
    pygame.draw.line(surf, col, (x, y - 5), (x, y - 2), 1)
    pygame.draw.line(surf, col, (x, y + 2), (x, y + 5), 1)
    pygame.draw.rect(surf, COLOR_RED_BRIGHT if not reloading else COLOR_YELLOW, (x, y, 1, 1))


def draw_hurt_vignette(surf: pygame.Surface, hurt_t: float) -> None:
    """Subtle red edge pulse when player takes damage so low-HP hits read instantly."""
    if hurt_t <= 0.01:
        return
    a = min(115, int(hurt_t * 320))
    w, h = surf.get_size()
    edge = pygame.Surface((w, h), pygame.SRCALPHA)
    thick = 14
    pygame.draw.rect(edge, (220, 28, 28, a), (0, 0, w, thick))
    pygame.draw.rect(edge, (220, 28, 28, a), (0, h - thick, w, thick))
    pygame.draw.rect(edge, (220, 28, 28, a), (0, 0, thick, h))
    pygame.draw.rect(edge, (220, 28, 28, a), (w - thick, 0, thick, h))
    surf.blit(edge, (0, 0))


def draw_enemy_status_pips(surf: pygame.Surface, e, sx: int, sy: int, t: float) -> None:
    """Crisp 5x5 diegetic status badges above afflicted enemies (burn/freeze/poison/shock/stun)."""
    icons: list[tuple[tuple[int, int, int], str]] = []
    if e.burn_timer > 0:
        icons.append(((255, 132, 34), "F"))
    if e.freeze_timer > 0:
        icons.append(((96, 224, 255), "*"))
    if e.poison_timer > 0:
        icons.append(((118, 238, 74), "P"))
    if e.shock_timer > 0:
        icons.append(((132, 248, 255), "Z"))
    if getattr(e, "stun_timer", 0.0) > 0:
        icons.append(((255, 222, 72), "!"))
    if not icons:
        return
    total_w = len(icons) * 7 - 2
    ox = sx - total_w // 2
    y_lift = 28 if getattr(e.spec, "boss", False) else (24 if getattr(e.spec, "heavy", False) else 19)
    oy = sy - y_lift + int(math.sin(t * 7.0 + sx * 0.1) * 1.0)
    for idx, (col, ch) in enumerate(icons):
        px = ox + idx * 7
        pygame.draw.rect(surf, OUTLINE, (px - 1, oy - 1, 7, 7))
        pygame.draw.rect(surf, (20, 24, 34), (px, oy, 5, 5))
        _draw_px_text(surf, ch, px + 2, oy, col, align="center", shadow=False)


def draw_title_screen(
    surf: pygame.Surface,
    assets: AssetBank,
    selected_biome: int,
    high_score: int,
    t: float,
) -> tuple[list[pygame.Rect], pygame.Rect]:
    """Draws the animated arcade title overlay with interactive Biome Selector."""
    # Darker veil so menus & text have crisp >7:1 contrast over the live animated arena
    veil = pygame.Surface((VIRTUAL_W, VIRTUAL_H), pygame.SRCALPHA)
    veil.fill((8, 10, 16, 168))
    surf.blit(veil, (0, 0))

    f_title = assets.get_font(22)
    f_sub = assets.get_font(9)
    f_med = assets.get_font(10)
    f_sm = assets.get_font(8)

    # Animated logo: subtle arcade flicker + crimson blood drips beneath letters
    flick = COLOR_GOLD if (math.sin(t * 23.0) > -0.92) else (238, 148, 52)
    _draw_text(surf, f_title, "DEAD SECTOR", VIRTUAL_W // 2 + 1, 28, (112, 18, 22), align="center", shadow=False)
    _draw_text(surf, f_title, "DEAD SECTOR", VIRTUAL_W // 2, 26, flick, align="center")
    for dx_d, phase in ((-54, 0.0), (-22, 1.3), (12, 2.7), (46, 0.8), (62, 2.1)):
        drip_len = 2 + int(((t * 6.0 + phase * 3.0) % 7.0))
        bx = VIRTUAL_W // 2 + dx_d
        pygame.draw.rect(surf, (176, 26, 32), (bx, 47, 2, drip_len))
        pygame.draw.rect(surf, (226, 48, 52), (bx, 47 + drip_len, 2, 2))
    _draw_text(surf, f_sub, "16-BIT TOP-DOWN ZOMBIE ARCADE", VIRTUAL_W // 2, 55, COLOR_WHITE, align="center")

    if high_score > 0:
        _draw_text(surf, f_sm, f"BEST SCORE: {high_score:06,d}", VIRTUAL_W // 2, 68, (255, 224, 132), align="center")

    # Biome Selector cards (4x2 grid for all 8 sectors!)
    _draw_text(surf, f_sm, "SELECT STARTING SECTOR  (CLICK OR 1-8 / ARROWS)", VIRTUAL_W // 2, 84, (212, 220, 232), align="center")
    card_rects: list[pygame.Rect] = []
    cw, ch = 108, 40
    gap_x, gap_y = 6, 8
    cols = 4
    total_w = cw * cols + gap_x * (cols - 1)
    start_x = (VIRTUAL_W - total_w) // 2
    start_y = 98

    for i, b in enumerate(BIOMES):
        col = i % cols
        row = i // cols
        rx = start_x + col * (cw + gap_x)
        ry = start_y + row * (ch + gap_y)
        rect = pygame.Rect(rx, ry, cw, ch)
        card_rects.append(rect)
        selected = i == selected_biome

        bg = (28, 34, 46) if selected else (18, 22, 30)
        border = b.accent_color if selected else HUD_BORDER
        pygame.draw.rect(surf, bg, rect)
        pygame.draw.rect(surf, border, rect, 2 if selected else 1)
        # Small color accent bar on left
        pygame.draw.rect(surf, b.accent_color, (rx + 2, ry + 2, 4, ch - 4))
        short_name = b.name.replace("DEAD ", "") if len(b.name) > 12 else b.name
        _draw_px_text(surf, f"{i + 1}.{short_name}", rx + 9, ry + 7, COLOR_WHITE if selected else (218, 224, 236))
        _draw_px_text(surf, b.waves_label, rx + cw - 5, ry + 18, b.accent_color, align="right")
        _draw_px_text(surf, b.short_desc[:18], rx + 9, ry + 28, (202, 212, 226))

    # Pulsing START button
    pulse = 0.5 + 0.5 * (1.0 if int(t * 2.5) % 2 == 0 else 0.0)
    play_rect = pygame.Rect(VIRTUAL_W // 2 - 76, 198, 152, 26)
    pygame.draw.rect(surf, (176, 46, 38) if pulse else (148, 38, 32), play_rect)
    pygame.draw.rect(surf, COLOR_GOLD, play_rect, 2)
    _draw_text(surf, f_med, "PLAY  [ENTER]", VIRTUAL_W // 2, 205, COLOR_WHITE, align="center")

    # Crisp 2-line bitmap controls footer (100% legible at 480x270!)
    _draw_px_text(
        surf,
        "WASD MOVE | MOUSE AIM | LMB/SPACE/F/J FIRE",
        VIRTUAL_W // 2,
        238,
        (214, 222, 234),
        align="center",
    )
    _draw_px_text(
        surf,
        "TAB AUTO-FIRE | R RELOAD | SHIFT DASH | G/RMB GRENADE",
        VIRTUAL_W // 2,
        248,
        (178, 188, 204),
        align="center",
    )
    _draw_px_text(
        surf,
        "Q WEAPON WHEEL | B BOSS RUSH | H META HUB | O OPTIONS",
        VIRTUAL_W // 2,
        258,
        COLOR_GOLD,
        align="center",
    )
    return card_rects, play_rect


_RARITY_COLORS: dict[str, tuple[int, int, int]] = {
    "COMMON": (196, 202, 212),
    "UNCOMMON": (108, 224, 118),
    "RARE": (88, 178, 248),
    "EPIC": (196, 112, 252),
    "LEGENDARY": (255, 198, 66),
}

_CATEGORY_TAG: dict[str, str] = {
    "OFFENSE": "OFF",
    "DEFENSE": "DEF",
    "MOBILITY": "MOB",
    "EXPLOSIVE": "EXP",
    "ELEMENTAL": "ELM",
    "UTILITY": "UTL",
}


def _draw_perk_icon(surf: pygame.Surface, cx: int, cy: int, cat: str, color: tuple[int, int, int]) -> None:
    """Crisp procedural 14x14 pixel-art icon badge for each perk category."""
    pygame.draw.rect(surf, OUTLINE, (cx - 8, cy - 8, 16, 16))
    pygame.draw.rect(surf, (24, 28, 40), (cx - 7, cy - 7, 14, 14))
    pygame.draw.rect(surf, color, (cx - 7, cy - 7, 14, 14), 1)
    if cat == "OFFENSE":
        pygame.draw.line(surf, color, (cx - 4, cy + 4), (cx + 4, cy - 4), 2)
        pygame.draw.circle(surf, COLOR_WHITE, (cx + 3, cy - 3), 2)
    elif cat == "DEFENSE":
        pygame.draw.polygon(surf, color, [(cx, cy - 5), (cx + 4, cy - 3), (cx + 3, cy + 2), (cx, cy + 5), (cx - 3, cy + 2), (cx - 4, cy - 3)])
    elif cat == "MOBILITY":
        pygame.draw.polygon(surf, color, [(cx - 5, cy + 2), (cx, cy - 4), (cx + 5, cy + 2), (cx + 1, cy + 2), (cx + 1, cy + 5), (cx - 1, cy + 5), (cx - 1, cy + 2)])
    elif cat == "EXPLOSIVE":
        pygame.draw.circle(surf, color, (cx, cy + 1), 4)
        pygame.draw.line(surf, COLOR_YELLOW, (cx + 2, cy - 3), (cx + 4, cy - 5), 2)
    elif cat == "ELEMENTAL":
        pygame.draw.polygon(surf, color, [(cx, cy - 5), (cx + 4, cy + 1), (cx, cy + 5), (cx - 4, cy + 1)])
        pygame.draw.circle(surf, COLOR_WHITE, (cx, cy), 1)
    else:
        pygame.draw.circle(surf, color, (cx, cy), 4, 2)
        pygame.draw.rect(surf, COLOR_WHITE, (cx - 1, cy - 1, 2, 2))


def draw_wave_clear(
    surf: pygame.Surface,
    assets: AssetBank,
    wave_num: int,
    next_biome_name: str,
    switching_biome: bool,
    choices: list,
    hover_idx: int,
    perks=None,
    banish_mode: bool = False,
) -> list[pygame.Rect]:
    veil = pygame.Surface((VIRTUAL_W, VIRTUAL_H), pygame.SRCALPHA)
    veil.fill((10, 12, 18, 182))
    surf.blit(veil, (0, 0))

    f_big = assets.get_font(16)
    f_med = assets.get_font(10)
    f_sm = assets.get_font(8)

    _draw_text(surf, f_big, f"WAVE {wave_num:02d} CLEARED!", VIRTUAL_W // 2, 24, COLOR_GOLD, align="center")
    boss_next = (wave_num % 3 == 2)
    sub = "!! BOSS INCOMING NEXT WAVE !!" if boss_next else (f"NEXT SECTOR: {next_biome_name}" if switching_biome else f"PREPARE FOR WAVE {wave_num + 1:02d}")
    _draw_text(surf, f_sm, sub, VIRTUAL_W // 2, 44, COLOR_RED_BRIGHT if boss_next else (COLOR_CYAN if switching_biome else COLOR_WHITE), align="center")
    if banish_mode:
        _draw_px_text(surf, "BANISH MODE: PRESS 1 / 2 / 3 TO BANISH (B TO CANCEL)", VIRTUAL_W // 2, 60, COLOR_RED_BRIGHT, align="center")
    else:
        _draw_px_text(surf, "PICK PERK: CLICK OR 1 / 2 / 3", VIRTUAL_W // 2, 60, COLOR_GRAY, align="center")

    rects: list[pygame.Rect] = []
    cw, ch = 136, 108
    gap = 12
    sx = (VIRTUAL_W - (cw * 3 + gap * 2)) // 2
    sy = 76

    for i, upg in enumerate(choices):
        rect = pygame.Rect(sx + i * (cw + gap), sy, cw, ch)
        rects.append(rect)
        hovered = i == hover_idx
        rarity = getattr(upg, "rarity", "COMMON")
        rar_col = _RARITY_COLORS.get(rarity, upg.color)
        border_col = COLOR_RED_BRIGHT if banish_mode else (rar_col if hovered else (rar_col[0] // 2 + 40, rar_col[1] // 2 + 40, rar_col[2] // 2 + 40))

        # Subtle outer rarity glow on hover or rare+
        if hovered or rarity in ("RARE", "EPIC", "LEGENDARY"):
            pygame.draw.rect(surf, border_col, rect.inflate(4, 4), 1)
        pygame.draw.rect(surf, (34, 40, 56) if hovered else (18, 22, 32), rect)
        pygame.draw.rect(surf, border_col, rect, 2)
        pygame.draw.rect(surf, rar_col, (rect.x + 2, rect.y + 2, rect.w - 4, 6))

        cat = getattr(upg, "category", "")
        cat_short = _CATEGORY_TAG.get(cat, "")
        stack_txt = ""
        syn_name = None
        if perks is not None and hasattr(upg, "max_stacks"):
            cur = perks.stacks.get(upg.id, 0)
            stack_txt = f"{cur}/{upg.max_stacks}"
            syn_name = perks.would_unlock_synergy(upg)

        _draw_px_text(surf, f"[{i + 1}] {rarity}", rect.x + 6, rect.y + 13, rar_col, align="left")
        if cat_short:
            _draw_px_text(surf, cat_short, rect.right - 6, rect.y + 13, COLOR_GRAY, align="right")

        _draw_perk_icon(surf, rect.centerx, rect.y + 32, cat, rar_col)
        _draw_text(surf, f_med, upg.title, rect.centerx, rect.y + 44, COLOR_WHITE, align="center")
        _draw_px_text(surf, upg.subtitle, rect.centerx, rect.y + 62, (212, 218, 228), align="center")

        if stack_txt:
            _draw_px_text(surf, f"STACK {stack_txt}", rect.centerx, rect.y + 76, COLOR_GRAY, align="center")
        if syn_name:
            pygame.draw.rect(surf, (58, 44, 16), (rect.x + 8, rect.y + 88, rect.w - 16, 16))
            pygame.draw.rect(surf, COLOR_GOLD, (rect.x + 8, rect.y + 88, rect.w - 16, 16), 1)
            _draw_px_text(surf, f"SYN: {syn_name}", rect.centerx, rect.y + 93, COLOR_GOLD, align="center")

    rerolls = perks.rerolls_left if perks is not None else 0
    _draw_px_text(
        surf,
        f"[R] REROLL ({rerolls})    [B] BANISH {'ON' if banish_mode else 'OFF'}",
        VIRTUAL_W // 2,
        196,
        COLOR_GOLD if rerolls > 0 else COLOR_GRAY,
        align="center",
    )
    return rects


def draw_pause_overlay(surf: pygame.Surface, assets: AssetBank) -> None:
    veil = pygame.Surface((VIRTUAL_W, VIRTUAL_H), pygame.SRCALPHA)
    veil.fill((8, 10, 16, 165))
    surf.blit(veil, (0, 0))
    _draw_text(surf, assets.get_font(18), "PAUSED", VIRTUAL_W // 2, 88, COLOR_GOLD, align="center")
    _draw_text(surf, assets.get_font(9), "P / ESC : RESUME", VIRTUAL_W // 2, 128, COLOR_WHITE, align="center")
    _draw_text(surf, assets.get_font(9), "R : RESTART RUN", VIRTUAL_W // 2, 146, COLOR_WHITE, align="center")
    _draw_text(surf, assets.get_font(9), "Q : TITLE SCREEN", VIRTUAL_W // 2, 164, COLOR_GRAY, align="center")


def draw_game_over(
    surf: pygame.Surface,
    assets: AssetBank,
    score: int,
    high_score: int,
    new_best: bool,
    wave_num: int,
    kills: int,
) -> tuple[pygame.Rect, pygame.Rect]:
    veil = pygame.Surface((VIRTUAL_W, VIRTUAL_H), pygame.SRCALPHA)
    veil.fill((18, 6, 8, 185))
    surf.blit(veil, (0, 0))

    _draw_text(surf, assets.get_font(20), "GAME OVER", VIRTUAL_W // 2, 48, COLOR_RED_BRIGHT, align="center")
    if new_best:
        _draw_text(surf, assets.get_font(10), "★ NEW HIGH SCORE! ★", VIRTUAL_W // 2, 76, COLOR_GOLD, align="center")

    _draw_text(surf, assets.get_font(11), f"SCORE: {score:06,d}", VIRTUAL_W // 2, 102, COLOR_GOLD, align="center")
    _draw_text(surf, assets.get_font(9), f"BEST: {high_score:06,d}   |   WAVE {wave_num:02d}   |   KILLS: {kills}", VIRTUAL_W // 2, 124, COLOR_WHITE, align="center")

    retry_rect = pygame.Rect(VIRTUAL_W // 2 - 68, 160, 136, 26)
    pygame.draw.rect(surf, (172, 44, 38), retry_rect)
    pygame.draw.rect(surf, COLOR_GOLD, retry_rect, 2)
    _draw_text(surf, assets.get_font(10), "RETRY  [ENTER]", VIRTUAL_W // 2, 167, COLOR_WHITE, align="center")

    title_rect = pygame.Rect(VIRTUAL_W // 2 - 68, 196, 136, 22)
    pygame.draw.rect(surf, (30, 36, 48), title_rect)
    pygame.draw.rect(surf, HUD_BORDER, title_rect, 1)
    _draw_text(surf, assets.get_font(9), "TITLE SCREEN", VIRTUAL_W // 2, 202, COLOR_GRAY, align="center")

    return retry_rect, title_rect


def draw_boss_health_bar(surf: pygame.Surface, assets: AssetBank, bosses: list, fill_ratio: float = 1.0) -> None:
    """Draws crisp 16-bit bottom-screen Boss Health Bar (or dual side-by-side Twin bars!)."""
    if not bosses:
        return
    if len(bosses) >= 2:
        # Dual side-by-side bars for The Dust Devil Twins (DEADEYE & BOOMER)
        bw, bh = 148, 10
        gap = 12
        sx = (VIRTUAL_W - (bw * 2 + gap)) // 2
        by = VIRTUAL_H - 18
        for i, boss in enumerate(bosses[:2]):
            bx = sx + i * (bw + gap)
            name = BOSS_DISPLAY_NAMES.get(boss.kind, boss.kind.upper())
            if getattr(boss, "enraged", False):
                name += " [ENRAGED]"
            _draw_px_text(surf, name, bx + bw // 2, by - 8, COLOR_RED_BRIGHT if getattr(boss, "enraged", False) else COLOR_GOLD, align="center")
            _draw_single_boss_bar(surf, bx, by, bw, bh, boss, fill_ratio=fill_ratio)
    else:
        boss = bosses[0]
        bw, bh = 224, 11
        bx = (VIRTUAL_W - bw) // 2
        by = VIRTUAL_H - 19
        name = BOSS_DISPLAY_NAMES.get(boss.kind, boss.kind.upper())
        if boss.phase2 or getattr(boss, "enraged", False):
            name += "  [PHASE 2]"
        _draw_px_text(surf, name, VIRTUAL_W // 2, by - 8, COLOR_ORANGE if boss.phase2 else COLOR_GOLD, align="center")
        _draw_single_boss_bar(surf, bx, by, bw, bh, boss, fill_ratio=fill_ratio)


def _draw_single_boss_bar(surf: pygame.Surface, bx: int, by: int, bw: int, bh: int, boss, fill_ratio: float = 1.0) -> None:
    ratio = max(0.0, min(1.0, (boss.hp / max(1.0, boss.max_hp)) * max(0.0, min(1.0, fill_ratio))))
    pygame.draw.rect(surf, OUTLINE, (bx - 2, by - 2, bw + 4, bh + 4))
    pygame.draw.rect(surf, COLOR_GOLD, (bx - 1, by - 1, bw + 2, bh + 2), 1)
    pygame.draw.rect(surf, (28, 16, 20), (bx, by, bw, bh))
    fw = int(bw * ratio)
    if fw > 0:
        if boss.hit_flash > 0:
            pygame.draw.rect(surf, COLOR_WHITE, (bx, by, fw, bh))
        else:
            fill_top = (255, 118, 86) if not boss.phase2 else (255, 178, 56)
            fill_mid = COLOR_RED if not boss.phase2 else (238, 92, 24)
            pygame.draw.rect(surf, COLOR_RED_DARK, (bx, by, fw, bh))
            pygame.draw.rect(surf, fill_mid, (bx, by, fw, bh - 2))
            pygame.draw.rect(surf, fill_top, (bx, by, fw, 3))
        # Crisp arcade vertical segmentation ticks
        for tx in range(bx + 16, bx + fw, 16):
            pygame.draw.line(surf, (42, 14, 18), (tx, by), (tx, by + bh - 1), 1)
    # Bright white 50% Phase 2 threshold notch!
    mx = bx + bw // 2
    pygame.draw.line(surf, COLOR_WHITE, (mx, by - 1), (mx, by + bh), 2)


def draw_boss_intro_banner(surf: pygame.Surface, assets: AssetBank, boss_name: str, progress: float) -> None:
    """Legacy slim cinema letterbox + WARNING banner."""
    bar_h = int(26 * min(1.0, progress * 3.0))
    pygame.draw.rect(surf, (8, 8, 12), (0, 0, VIRTUAL_W, bar_h))
    pygame.draw.rect(surf, (8, 8, 12), (0, VIRTUAL_H - bar_h, VIRTUAL_W, bar_h))
    pygame.draw.line(surf, COLOR_RED_BRIGHT, (0, bar_h), (VIRTUAL_W, bar_h), 1)
    pygame.draw.line(surf, COLOR_RED_BRIGHT, (0, VIRTUAL_H - bar_h - 1), (VIRTUAL_W, VIRTUAL_H - bar_h - 1), 1)
    pulse = COLOR_GOLD if int(progress * 18) % 2 == 0 else COLOR_RED_BRIGHT
    _draw_text(surf, assets.get_font(12), f"WARNING: {boss_name}", VIRTUAL_W // 2, 7, pulse, align="center")


def _fit_boss_portrait(assets: AssetBank, boss_id: str, max_w: int = 38, max_h: int = 32) -> pygame.Surface | None:
    anim = assets.enemy_anims.get(boss_id)
    if not anim:
        return None
    base = anim[0]
    trim = base.get_bounding_rect()
    if trim.w > 0 and trim.h > 0:
        base = base.subsurface(trim).copy()
    bw, bh = base.get_size()
    if bw <= 0 or bh <= 0:
        return None
    scale = min(max_w / bw, max_h / bh)
    nw, nh = max(1, int(round(bw * scale))), max(1, int(round(bh * scale)))
    return pygame.transform.scale(base, (nw, nh))


def draw_boss_title_card(
    surf: pygame.Surface,
    assets: AssetBank,
    spec,
    letterbox_ratio: float,
    title_progress: float,
    can_skip: bool = True,
) -> None:
    """Cinema letterbox bars (30px) + slanted arcade Boss Title Card with live boss sprite portrait."""
    if spec is None:
        return
    bar_h = int(30 * max(0.0, min(1.0, letterbox_ratio)))
    if bar_h > 0:
        pygame.draw.rect(surf, (8, 8, 14), (0, 0, VIRTUAL_W, bar_h))
        pygame.draw.rect(surf, (8, 8, 14), (0, VIRTUAL_H - bar_h, VIRTUAL_W, bar_h))
        pygame.draw.line(surf, spec.accent, (0, bar_h), (VIRTUAL_W, bar_h), 1)
        pygame.draw.line(surf, spec.accent, (0, VIRTUAL_H - bar_h - 1), (VIRTUAL_W, VIRTUAL_H - bar_h - 1), 1)
        if bar_h >= 18:
            pulse = COLOR_WHITE if int(pygame.time.get_ticks() / 160) % 2 == 0 else spec.accent
            _draw_px_text(surf, f"{spec.sector_label}  //  BOSS ALERT", VIRTUAL_W // 2, bar_h - 12, pulse, align="center")
            if can_skip:
                _draw_px_text(surf, "SPACE: SKIP", VIRTUAL_W - 8, VIRTUAL_H - bar_h + 6, (176, 184, 198), align="right")

    if title_progress < 0.0 or title_progress > 1.0:
        return

    # Crisp slam-in (0..0.16), hold (0.16..0.78), horizontal split exit (0.78..1.0)
    if title_progress < 0.16:
        ease = 1.0 - (1.0 - (title_progress / 0.16)) ** 3
        slide_ox = int((1.0 - ease) * -280)
        flash = title_progress < 0.05
    elif title_progress > 0.78:
        ease = ((title_progress - 0.78) / 0.22) ** 2
        slide_ox = int(ease * 310)
        flash = False
    else:
        slide_ox = 0
        flash = False

    bh = 46
    # Anchor card cleanly in lower safe zone right above the bottom letterbox bar
    # so the boss sprite & entrance prop in center frame stay 100% unobstructed!
    by = VIRTUAL_H - 30 - bh - 8

    if spec.secondary_boss_id:
        # Dual Split Card for DEADEYE & BOOMER
        cw = 188
        gap = 12
        sx = (VIRTUAL_W - (cw * 2 + gap)) // 2
        for idx, (bid, name, ox_dir) in enumerate((
            (spec.boss_id, spec.display_name, -1),
            (spec.secondary_boss_id, spec.secondary_name, 1),
        )):
            cx = sx + idx * (cw + gap) + slide_ox * ox_dir
            col = spec.accent if idx == 0 else spec.accent_alt
            pygame.draw.rect(surf, OUTLINE, (cx - 2, by - 2, cw + 4, bh + 4))
            pygame.draw.rect(surf, COLOR_WHITE if flash else (16, 18, 26), (cx, by, cw, bh))
            pygame.draw.rect(surf, col, (cx, by, cw, 3))
            pygame.draw.rect(surf, col, (cx, by + bh - 3, cw, 3))
            pbox = pygame.Rect(cx + 6, by + 5, 42, 36)
            pygame.draw.rect(surf, (26, 30, 42), pbox)
            pygame.draw.rect(surf, col, pbox, 1)
            port = _fit_boss_portrait(assets, bid, 34, 30)
            if port is not None:
                surf.blit(port, (pbox.centerx - port.get_width() // 2, pbox.centery - port.get_height() // 2))
            _draw_text(surf, assets.get_font(12), name, cx + 56, by + 10, COLOR_WHITE if flash else col, align="left")
            _draw_px_text(surf, spec.epithet, cx + 56, by + 29, (226, 224, 212), align="left")
    else:
        # Single Iconic Slanted Arcade Card
        cw = 312
        cx = (VIRTUAL_W - cw) // 2 + slide_ox
        slant = 12
        pts = [(cx + slant, by), (cx + cw, by), (cx + cw - slant, by + bh), (cx, by + bh)]
        outer_pts = [(cx + slant - 2, by - 2), (cx + cw + 3, by - 2), (cx + cw - slant + 2, by + bh + 2), (cx - 3, by + bh + 2)]
        pygame.draw.polygon(surf, OUTLINE, outer_pts)
        pygame.draw.polygon(surf, COLOR_WHITE if flash else (16, 18, 26), pts)
        pygame.draw.line(surf, spec.accent, (cx + slant, by + 1), (cx + cw - 1, by + 1), 3)
        pygame.draw.line(surf, spec.accent_alt, (cx + 1, by + bh - 2), (cx + cw - slant, by + bh - 2), 3)
        # Live scaled boss sprite portrait inside framed badge
        pbox = pygame.Rect(cx + 18, by + 5, 46, 36)
        pygame.draw.rect(surf, (26, 30, 42), pbox)
        pygame.draw.rect(surf, spec.accent, pbox, 1)
        port = _fit_boss_portrait(assets, spec.boss_id, 38, 30)
        if port is not None:
            surf.blit(port, (pbox.centerx - port.get_width() // 2, pbox.centery - port.get_height() // 2))
        _draw_text(surf, assets.get_font(12), spec.display_name, cx + 74, by + 9, COLOR_WHITE if flash else spec.accent, align="left")
        _draw_px_text(surf, f'"{spec.epithet}"', cx + 74, by + 29, (236, 232, 214), align="left")


def draw_wave_start_banner(
    surf: pygame.Surface,
    assets: AssetBank,
    wave_num: int,
    biome_name: str,
    progress: float,
) -> None:
    """Crisp arcade slide-in banner announcing a new wave (0.0 -> 1.0 over ~1.9s)."""
    if progress < 0.0 or progress >= 1.0:
        return
    # Ease-in from left, hold, ease-out to right
    if progress < 0.16:
        t = progress / 0.16
        ease = 1.0 - (1.0 - t) ** 3
        cx = int(-160 + (VIRTUAL_W // 2 + 160) * ease)
    elif progress > 0.80:
        t = (progress - 0.80) / 0.20
        ease = t ** 2
        cx = int(VIRTUAL_W // 2 + (VIRTUAL_W // 2 + 180) * ease)
    else:
        cx = VIRTUAL_W // 2
    bw, bh = 216, 28
    by = HUD_H + 14
    pygame.draw.rect(surf, OUTLINE, (cx - bw // 2 - 2, by - 2, bw + 4, bh + 4))
    pygame.draw.rect(surf, (22, 26, 36), (cx - bw // 2, by, bw, bh))
    pygame.draw.rect(surf, COLOR_GOLD, (cx - bw // 2, by, bw, 2))
    pygame.draw.rect(surf, COLOR_GOLD, (cx - bw // 2, by + bh - 2, bw, 2))
    _draw_text(surf, assets.get_font(11), f"WAVE {wave_num:02d}", cx, by + 4, COLOR_GOLD, align="center")
    _draw_px_text(surf, biome_name, cx, by + 18, COLOR_WHITE, align="center")


def draw_fps_counter(surf: pygame.Surface, fps: float, backend: str = "SW") -> None:
    """Crisp always-visible FPS counter tucked cleanly at the top-left below the HUD bar."""
    val = int(round(fps))
    col = COLOR_GREEN if val >= 55 else (COLOR_GOLD if val >= 40 else COLOR_RED_BRIGHT)
    label = f"FPS:{val:02d}"
    bg = pygame.Surface((42, 9), pygame.SRCALPHA)
    bg.fill((12, 14, 20, 175))
    surf.blit(bg, (3, HUD_H + 3))
    pygame.draw.rect(surf, OUTLINE, (3, HUD_H + 3, 42, 9), 1)
    _draw_px_text(surf, label, 6, HUD_H + 5, col, align="left")


def draw_boss_edge_indicators(surf: pygame.Surface, bosses: list, cam_x: float, cam_y: float) -> None:
    """Draws pulsing directional red/gold chevrons pointing to any off-screen boss."""
    pulse = COLOR_GOLD if int(pygame.time.get_ticks() / 180) % 2 == 0 else COLOR_RED_BRIGHT
    for b in bosses:
        sx = b.x - cam_x
        sy = (b.y - cam_y) + HUD_H
        if 8 <= sx <= VIRTUAL_W - 8 and HUD_H + 8 <= sy <= VIRTUAL_H - 8:
            continue
        ax = max(12.0, min(VIRTUAL_W - 12.0, sx))
        ay = max(HUD_H + 12.0, min(VIRTUAL_H - 12.0, sy))
        ang = math.atan2(sy - VIRTUAL_H * 0.5, sx - VIRTUAL_W * 0.5)
        tip = (int(ax + math.cos(ang) * 7), int(ay + math.sin(ang) * 7))
        lpt = (int(ax + math.cos(ang + 2.4) * 6), int(ay + math.sin(ang + 2.4) * 6))
        rpt = (int(ax + math.cos(ang - 2.4) * 6), int(ay + math.sin(ang - 2.4) * 6))
        pygame.draw.polygon(surf, OUTLINE, [tip, lpt, rpt], 2)
        pygame.draw.polygon(surf, pulse, [tip, lpt, rpt])


def draw_tutorial_hint(surf: pygame.Surface, text: str) -> None:
    """Compact bottom-edge first-run tutorial hint strip."""
    bg = pygame.Surface((VIRTUAL_W - 24, 12), pygame.SRCALPHA)
    bg.fill((12, 14, 22, 185))
    surf.blit(bg, (12, VIRTUAL_H - 16))
    pygame.draw.rect(surf, HUD_BORDER, (12, VIRTUAL_H - 16, VIRTUAL_W - 24, 12), 1)
    _draw_px_text(surf, text, VIRTUAL_W // 2, VIRTUAL_H - 12, COLOR_GOLD, align="center")

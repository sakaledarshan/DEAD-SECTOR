"""Shared dark-slate pixel-art menus: Meta Hub, Supply Shop, Run Summary, Options & Victory."""

from __future__ import annotations

import pygame

from data_tables import EXTRA_WEAPONS, SURVIVORS
from hud import _draw_px_text, _draw_text
from settings import (
    COLOR_CYAN,
    COLOR_GOLD,
    COLOR_GREEN,
    COLOR_ORANGE,
    COLOR_RED_BRIGHT,
    COLOR_WHITE,
    HUD_BORDER,
    OUTLINE,
    VIRTUAL_H,
    VIRTUAL_W,
)

COLOR_MUTED = (146, 156, 174)
PANEL_BG = (16, 20, 30)
PANEL_HOVER = (28, 36, 52)


def _draw_panel(surf: pygame.Surface, rect: pygame.Rect, accent: tuple[int, int, int] = HUD_BORDER, fill: tuple[int, int, int] = PANEL_BG) -> None:
    pygame.draw.rect(surf, OUTLINE, rect.inflate(4, 4))
    pygame.draw.rect(surf, fill, rect)
    pygame.draw.rect(surf, accent, rect, 1)


def _draw_btn(surf: pygame.Surface, assets, rect: pygame.Rect, label: str, accent: tuple[int, int, int], hovered: bool = False, enabled: bool = True) -> None:
    fill = PANEL_HOVER if (hovered and enabled) else (PANEL_BG if enabled else (22, 22, 28))
    bcol = accent if (hovered or enabled) else (76, 80, 92)
    pygame.draw.rect(surf, OUTLINE, rect.inflate(2, 2))
    pygame.draw.rect(surf, fill, rect)
    pygame.draw.rect(surf, bcol, rect, 1)
    tcol = COLOR_WHITE if enabled else (106, 110, 122)
    _draw_px_text(surf, label, rect.centerx, rect.centery - 2, tcol, align="center")


# ---------------------------------------------------------------------------
# Meta Hub Data & Renderer
# ---------------------------------------------------------------------------

META_UPGRADE_DEFS: tuple[tuple[str, str, str, int, int], ...] = (
    # (key, label, desc, base_cost, max_level)
    ("max_hp", "VITALITY", "+1 MAX HP / LVL", 40, 6),
    ("start_grenades", "FRAG BELT", "+1 START FRAG", 55, 3),
    ("loot_luck", "SCAVENGER", "+12% DROP LUCK", 45, 5),
    ("xp_gain", "FAST STUDY", "+15% XP GAIN", 45, 5),
    ("start_cash", "WAR CHEST", "+$20 START CASH", 35, 5),
)

WEAPON_UNLOCK_COSTS: dict[str, int] = {
    "smg": 80,
    "revolver": 95,
    "double_barrel": 115,
    "crossbow": 130,
    "flamethrower": 150,
    "minigun": 210,
    "railgun": 240,
    "arc_gun": 190,
}


def meta_upgrade_cost(key: str, current_lvl: int) -> int:
    for k, _, _, base, _ in META_UPGRADE_DEFS:
        if k == key:
            return base + current_lvl * (base // 2)
    return 999


def draw_meta_hub(
    surf: pygame.Surface,
    assets,
    save,
    tab: int,
    hover_pos: tuple[float, float],
) -> tuple[list[pygame.Rect], list[tuple[pygame.Rect, str, str]], pygame.Rect]:
    """Draws the Meta Hub (0=UPGRADES, 1=SURVIVORS, 2=WEAPONS). Returns (tab_rects, buy_actions, back_rect)."""
    veil = pygame.Surface((VIRTUAL_W, VIRTUAL_H), pygame.SRCALPHA)
    veil.fill((8, 10, 16, 232))
    surf.blit(veil, (0, 0))

    outer = pygame.Rect(16, 12, VIRTUAL_W - 32, VIRTUAL_H - 24)
    _draw_panel(surf, outer, COLOR_GOLD)
    _draw_text(surf, assets.get_font(12), "META HUB", outer.x + 12, outer.y + 8, COLOR_GOLD, align="left")
    _draw_px_text(surf, f"SCRAP: {save.scrap}", outer.right - 12, outer.y + 11, COLOR_CYAN, align="right")

    tab_names = ("UPGRADES", "SURVIVORS", "WEAPONS")
    tab_rects: list[pygame.Rect] = []
    for i, nm in enumerate(tab_names):
        tr = pygame.Rect(outer.x + 12 + i * 94, outer.y + 28, 88, 16)
        tab_rects.append(tr)
        active = i == tab
        _draw_btn(surf, assets, tr, nm, COLOR_GOLD if active else HUD_BORDER, hovered=tr.collidepoint(*hover_pos) or active)

    buy_actions: list[tuple[pygame.Rect, str, str]] = []
    y0 = outer.y + 52

    if tab == 0:
        for i, (key, label, desc, _, max_lvl) in enumerate(META_UPGRADE_DEFS):
            lvl = save.meta_upgrades.get(key, 0)
            cost = meta_upgrade_cost(key, lvl)
            row = pygame.Rect(outer.x + 12, y0 + i * 31, outer.w - 24, 26)
            _draw_panel(surf, row, HUD_BORDER)
            _draw_px_text(surf, f"{label}  LV {lvl}/{max_lvl}", row.x + 8, row.y + 6, COLOR_WHITE, align="left")
            _draw_px_text(surf, desc, row.x + 8, row.y + 15, COLOR_MUTED, align="left")
            btn = pygame.Rect(row.right - 92, row.y + 4, 84, 18)
            can_buy = lvl < max_lvl and save.scrap >= cost
            blbl = "MAXED" if lvl >= max_lvl else f"BUY {cost}S"
            _draw_btn(surf, assets, btn, blbl, COLOR_GREEN if can_buy else HUD_BORDER, hovered=btn.collidepoint(*hover_pos), enabled=can_buy)
            if lvl < max_lvl:
                buy_actions.append((btn, "upgrade", key))

    elif tab == 1:
        for i, sv in enumerate(SURVIVORS):
            unlocked = sv.id in save.unlocked_characters
            row = pygame.Rect(outer.x + 12, y0 + i * 36, outer.w - 24, 31)
            _draw_panel(surf, row, COLOR_GREEN if unlocked else HUD_BORDER)
            _draw_px_text(surf, f"{sv.name}  [{sv.start_weapon.upper()}]", row.x + 8, row.y + 7, COLOR_GOLD if unlocked else COLOR_WHITE, align="left")
            _draw_px_text(surf, sv.passive, row.x + 8, row.y + 18, COLOR_MUTED, align="left")
            btn = pygame.Rect(row.right - 92, row.y + 6, 84, 18)
            if unlocked:
                _draw_btn(surf, assets, btn, "UNLOCKED", COLOR_GREEN, enabled=False)
            else:
                can_buy = save.scrap >= sv.unlock_cost
                _draw_btn(surf, assets, btn, f"BUY {sv.unlock_cost}S", COLOR_GOLD if can_buy else HUD_BORDER, hovered=btn.collidepoint(*hover_pos), enabled=can_buy)
                buy_actions.append((btn, "survivor", sv.id))

    else:
        for i, ws in enumerate(EXTRA_WEAPONS):
            col = i % 2
            row_i = i // 2
            cw = (outer.w - 30) // 2
            rect = pygame.Rect(outer.x + 12 + col * (cw + 6), y0 + row_i * 38, cw, 33)
            unlocked = ws.id in save.unlocked_weapons
            _draw_panel(surf, rect, COLOR_CYAN if unlocked else HUD_BORDER)
            _draw_px_text(surf, ws.hud_label, rect.x + 6, rect.y + 7, COLOR_CYAN if unlocked else COLOR_WHITE, align="left")
            _draw_px_text(surf, f"DMG {int(ws.damage)} MAG {ws.mag_size}", rect.x + 6, rect.y + 19, COLOR_MUTED, align="left")
            btn = pygame.Rect(rect.right - 68, rect.y + 7, 62, 18)
            cost = WEAPON_UNLOCK_COSTS.get(ws.id, 150)
            if unlocked:
                _draw_btn(surf, assets, btn, "OWNED", COLOR_CYAN, enabled=False)
            else:
                can_buy = save.scrap >= cost
                _draw_btn(surf, assets, btn, f"{cost}S", COLOR_GOLD if can_buy else HUD_BORDER, hovered=btn.collidepoint(*hover_pos), enabled=can_buy)
                buy_actions.append((btn, "weapon", ws.id))

    back_rect = pygame.Rect(outer.right - 88, outer.bottom - 24, 76, 16)
    _draw_btn(surf, assets, back_rect, "BACK [ESC]", COLOR_GOLD, hovered=back_rect.collidepoint(*hover_pos))
    _draw_px_text(surf, "TAB: SWITCH TAB   ESC: BACK", outer.x + 12, outer.bottom - 18, COLOR_MUTED, align="left")
    return tab_rects, buy_actions, back_rect


# ---------------------------------------------------------------------------
# Supply Shop Bar (rendered inside Wave Clear screen)
# ---------------------------------------------------------------------------

SUPPLY_SHOP_ITEMS: tuple[tuple[str, str, int, str], ...] = (
    ("ammo", "AMMO", 25, "4"),
    ("grenade", "+1 FRAG", 30, "5"),
    ("medkit", "+2 HP", 40, "6"),
    ("reroll", "+1 REROLL", 35, "7"),
)


def draw_supply_shop_bar(
    surf: pygame.Surface,
    assets,
    cash: int,
    hover_pos: tuple[float, float],
) -> list[tuple[pygame.Rect, str, int]]:
    out: list[tuple[pygame.Rect, str, int]] = []
    bw, bh = 86, 20
    gap = 6
    total_w = len(SUPPLY_SHOP_ITEMS) * bw + (len(SUPPLY_SHOP_ITEMS) - 1) * gap
    sx = (VIRTUAL_W - total_w) // 2
    sy = 232
    _draw_px_text(surf, f"SHOP  CASH: ${cash}", VIRTUAL_W // 2, sy - 9, COLOR_GOLD, align="center")
    for i, (item_id, label, cost, key_lbl) in enumerate(SUPPLY_SHOP_ITEMS):
        r = pygame.Rect(sx + i * (bw + gap), sy, bw, bh)
        can = cash >= cost
        _draw_btn(surf, assets, r, f"[{key_lbl}] {label} ${cost}", COLOR_GREEN if can else HUD_BORDER, hovered=r.collidepoint(*hover_pos), enabled=can)
        out.append((r, item_id, cost))
    return out


# ---------------------------------------------------------------------------
# Run Summary Screen (Game Over)
# ---------------------------------------------------------------------------

def draw_run_summary(
    surf: pygame.Surface,
    assets,
    score: int,
    high_score: int,
    new_best: bool,
    wave_num: int,
    stats,
    hover_pos: tuple[float, float],
) -> tuple[pygame.Rect, pygame.Rect]:
    veil = pygame.Surface((VIRTUAL_W, VIRTUAL_H), pygame.SRCALPHA)
    veil.fill((12, 6, 8, 224))
    surf.blit(veil, (0, 0))

    panel = pygame.Rect(28, 16, VIRTUAL_W - 56, VIRTUAL_H - 32)
    _draw_panel(surf, panel, COLOR_RED_BRIGHT)
    _draw_text(surf, assets.get_font(14), "GAME OVER", panel.centerx, panel.y + 8, COLOR_RED_BRIGHT, align="center")
    if new_best:
        pygame.draw.rect(surf, (66, 48, 12), (panel.right - 92, panel.y + 8, 80, 14))
        pygame.draw.rect(surf, COLOR_GOLD, (panel.right - 92, panel.y + 8, 80, 14), 1)
        _draw_px_text(surf, "NEW BEST!", panel.right - 52, panel.y + 13, COLOR_GOLD, align="center")

    # Left column: core metrics
    lx = panel.x + 14
    y = panel.y + 32
    lines = [
        (f"SCORE: {score:,}", COLOR_GOLD),
        (f"BEST:  {high_score:,}", COLOR_WHITE),
        (f"WAVE:  {wave_num:02d}  |  KILLS: {stats.kills}", COLOR_CYAN),
        (f"ACC:   {stats.accuracy_pct():.0f}%  ({stats.shots_hit}/{stats.shots_fired})", COLOR_WHITE),
        (f"DMG DEALT: {int(stats.damage_dealt):,}", COLOR_GREEN),
        (f"DMG TAKEN: {stats.damage_taken}", COLOR_ORANGE),
        (f"PERKS: {stats.perks_taken}  |  COMBO: x{stats.best_combo}", COLOR_WHITE),
        (f"SCRAP EARNED: +{stats.scrap_earned}", COLOR_GOLD),
    ]
    for txt, col in lines:
        _draw_px_text(surf, txt, lx, y, col, align="left")
        y += 14

    # Right column: top kills by type + achievements unlocked
    rx = panel.centerx + 16
    ry = panel.y + 32
    _draw_px_text(surf, "TOP KILLS:", rx, ry, COLOR_GOLD, align="left")
    ry += 12
    top_k = sorted(stats.kills_by_type.items(), key=lambda kv: -kv[1])[:5]
    if top_k:
        for k, v in top_k:
            _draw_px_text(surf, f"{k.upper()}: {v}", rx, ry, COLOR_WHITE, align="left")
            ry += 11
    else:
        _draw_px_text(surf, "(NONE)", rx, ry, COLOR_MUTED, align="left")
        ry += 11

    ry += 8
    _draw_px_text(surf, "ACHIEVEMENTS:", rx, ry, COLOR_CYAN, align="left")
    ry += 12
    if stats.unlocked_this_run:
        for title in stats.unlocked_this_run[:4]:
            _draw_px_text(surf, f"* {title}", rx, ry, COLOR_GOLD, align="left")
            ry += 11
    else:
        _draw_px_text(surf, "(NONE THIS RUN)", rx, ry, COLOR_MUTED, align="left")

    retry_rect = pygame.Rect(panel.centerx - 108, panel.bottom - 28, 98, 20)
    title_rect = pygame.Rect(panel.centerx + 10, panel.bottom - 28, 98, 20)
    _draw_btn(surf, assets, retry_rect, "RETRY [R]", COLOR_GREEN, hovered=retry_rect.collidepoint(*hover_pos))
    _draw_btn(surf, assets, title_rect, "TITLE [ESC]", COLOR_GOLD, hovered=title_rect.collidepoint(*hover_pos))
    return retry_rect, title_rect


# ---------------------------------------------------------------------------
# Options Screen (Audio, Shake, Damage Numbers, Colorblind, CRT)
# ---------------------------------------------------------------------------

def draw_options_screen(
    surf: pygame.Surface,
    assets,
    settings: dict,
    crt_enabled: bool,
    hover_pos: tuple[float, float],
) -> tuple[list[tuple[pygame.Rect, str, int]], pygame.Rect]:
    """Draws consistent dark-slate Options screen. Returns (actions, back_rect)."""
    veil = pygame.Surface((VIRTUAL_W, VIRTUAL_H), pygame.SRCALPHA)
    veil.fill((8, 10, 16, 232))
    surf.blit(veil, (0, 0))

    outer = pygame.Rect(42, 16, VIRTUAL_W - 84, VIRTUAL_H - 32)
    _draw_panel(surf, outer, COLOR_CYAN)
    _draw_text(surf, assets.get_font(12), "OPTIONS", outer.centerx, outer.y + 8, COLOR_CYAN, align="center")

    actions: list[tuple[pygame.Rect, str, int]] = []
    rows = [
        ("master_volume", "MASTER VOLUME", f"{int(round(settings.get('master_volume', 0.85) * 100))}%", True),
        ("sfx_volume", "SFX VOLUME", f"{int(round(settings.get('sfx_volume', 0.90) * 100))}%", True),
        ("music_volume", "MUSIC VOLUME", f"{int(round(settings.get('music_volume', 0.55) * 100))}%", True),
        ("screen_shake_pct", "SCREEN SHAKE", f"{int(round(settings.get('screen_shake_pct', 1.0) * 100))}%", True),
        ("damage_numbers", "DMG NUMBERS", "ON" if settings.get("damage_numbers", True) else "OFF", False),
        ("colorblind_mode", "COLORBLIND", str(settings.get("colorblind_mode", "none")).upper(), False),
        ("scaling_mode", "SCALING", "INTEGER" if settings.get("scaling_mode", "integer") == "integer" else "FIT", False),
        ("crt", "CRT / SCANLINE", "ON" if crt_enabled else "OFF", False),
    ]
    y0 = outer.y + 30
    for i, (key, label, val_str, is_step) in enumerate(rows):
        ry = y0 + i * 22
        _draw_px_text(surf, label, outer.x + 16, ry + 5, COLOR_WHITE, align="left")
        if is_step:
            minus = pygame.Rect(outer.right - 132, ry, 24, 18)
            plus = pygame.Rect(outer.right - 42, ry, 24, 18)
            _draw_btn(surf, assets, minus, "-", COLOR_GOLD, hovered=minus.collidepoint(*hover_pos))
            _draw_px_text(surf, val_str, outer.right - 75, ry + 5, COLOR_CYAN, align="center")
            _draw_btn(surf, assets, plus, "+", COLOR_GOLD, hovered=plus.collidepoint(*hover_pos))
            actions.append((minus, key, -1))
            actions.append((plus, key, 1))
        else:
            tog = pygame.Rect(outer.right - 132, ry, 114, 18)
            _draw_btn(surf, assets, tog, val_str, COLOR_GREEN if val_str not in ("OFF", "NONE") else HUD_BORDER, hovered=tog.collidepoint(*hover_pos))
            actions.append((tog, key, 1))

    back_rect = pygame.Rect(outer.centerx - 48, outer.bottom - 26, 96, 18)
    _draw_btn(surf, assets, back_rect, "DONE [ESC]", COLOR_GOLD, hovered=back_rect.collidepoint(*hover_pos))
    return actions, back_rect


# ---------------------------------------------------------------------------
# Victory Screen (after clearing Wave 24!)
# ---------------------------------------------------------------------------

def draw_victory_screen(
    surf: pygame.Surface,
    assets,
    score: int,
    wave_num: int,
    kills: int,
    hover_pos: tuple[float, float],
) -> tuple[pygame.Rect, pygame.Rect]:
    veil = pygame.Surface((VIRTUAL_W, VIRTUAL_H), pygame.SRCALPHA)
    veil.fill((10, 14, 12, 224))
    surf.blit(veil, (0, 0))

    panel = pygame.Rect(48, 36, VIRTUAL_W - 96, VIRTUAL_H - 72)
    _draw_panel(surf, panel, COLOR_GOLD)
    _draw_text(surf, assets.get_font(16), "SECTOR CLEARED!", panel.centerx, panel.y + 18, COLOR_GOLD, align="center")
    _draw_px_text(surf, f"ALL 24 WAVES SURVIVED  //  SCORE {score:,}", panel.centerx, panel.y + 52, COLOR_CYAN, align="center")
    _draw_px_text(surf, f"WAVE {wave_num:02d}   |   KILLS {kills}", panel.centerx, panel.y + 72, COLOR_WHITE, align="center")
    _draw_px_text(surf, "THE DEAD KEEP COMING... READY FOR ENDLESS?", panel.centerx, panel.y + 98, COLOR_MUTED, align="center")

    cont_rect = pygame.Rect(panel.centerx - 128, panel.bottom - 38, 120, 22)
    title_rect = pygame.Rect(panel.centerx + 8, panel.bottom - 38, 120, 22)
    _draw_btn(surf, assets, cont_rect, "CONTINUE ENDLESS", COLOR_GREEN, hovered=cont_rect.collidepoint(*hover_pos))
    _draw_btn(surf, assets, title_rect, "RETURN TO TITLE", COLOR_GOLD, hovered=title_rect.collidepoint(*hover_pos))
    return cont_rect, title_rect

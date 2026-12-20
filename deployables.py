"""Deployable tactical defenses: Auto-Turrets, Proximity Mines, and Decoys."""

from __future__ import annotations

from dataclasses import dataclass
import math

import pygame

from settings import COLOR_CYAN, COLOR_GOLD, COLOR_ORANGE, COLOR_RED_BRIGHT, COLOR_WHITE, OUTLINE


@dataclass
class AutoTurret:
    x: float
    y: float
    life: float = 24.0
    range_px: float = 135.0
    fire_cd: float = 0.0
    angle: float = 0.0


@dataclass
class ProximityMine:
    x: float
    y: float
    arm_timer: float = 0.45
    trigger_radius: float = 20.0
    blast_radius: float = 52.0
    damage: float = 135.0
    alive: bool = True


@dataclass
class DecoyBeacon:
    x: float
    y: float
    life: float = 8.0
    lure_radius: float = 140.0


def update_turrets(turrets: list[AutoTurret], enemies: list, dt: float) -> list[tuple[float, float, float, float]]:
    """Updates sentry turrets; returns list of shot requests (tx, ty, ex, ey)."""
    shots: list[tuple[float, float, float, float]] = []
    alive: list[AutoTurret] = []
    for tr in turrets:
        tr.life -= dt
        if tr.life <= 0:
            continue
        tr.fire_cd = max(0.0, tr.fire_cd - dt)
        # Find nearest living enemy inside range
        best = None
        best_d2 = tr.range_px * tr.range_px
        for e in enemies:
            if e.dead:
                continue
            d2 = (e.x - tr.x) ** 2 + (e.y - tr.y) ** 2
            if d2 < best_d2:
                best_d2 = d2
                best = e
        if best is not None:
            tr.angle = math.atan2(best.y - tr.y, best.x - tr.x)
            if tr.fire_cd <= 0:
                tr.fire_cd = 0.24
                shots.append((tr.x, tr.y, best.x, best.y))
        alive.append(tr)
    turrets[:] = alive
    return shots


def draw_deployables(
    surf: pygame.Surface,
    turrets: list[AutoTurret],
    mines: list[ProximityMine],
    decoys: list[DecoyBeacon],
    cx: int,
    cy: int,
    t: float,
) -> None:
    for m in mines:
        if not m.alive:
            continue
        mx, my = int(m.x - cx), int(m.y - cy)
        pygame.draw.ellipse(surf, OUTLINE, (mx - 5, my - 3, 10, 6))
        pygame.draw.ellipse(surf, (92, 98, 106), (mx - 4, my - 2, 8, 4))
        blink = COLOR_RED_BRIGHT if int(t * 8) % 2 == 0 else COLOR_ORANGE
        surf.fill(blink if m.arm_timer <= 0 else COLOR_GOLD, (mx - 1, my - 1, 2, 2))

    for d in decoys:
        dx, dy = int(d.x - cx), int(d.y - cy)
        r = 10 + int(math.sin(t * 8.0) * 3)
        pygame.draw.circle(surf, COLOR_CYAN, (dx, dy), r, 1)
        pygame.draw.rect(surf, OUTLINE, (dx - 3, dy - 6, 6, 8))
        pygame.draw.rect(surf, COLOR_WHITE, (dx - 2, dy - 5, 4, 6))

    for tr in turrets:
        tx, ty = int(tr.x - cx), int(tr.y - cy)
        pygame.draw.rect(surf, OUTLINE, (tx - 6, ty - 5, 12, 10))
        pygame.draw.rect(surf, (112, 122, 134), (tx - 5, ty - 4, 10, 8))
        bx = tx + int(math.cos(tr.angle) * 9)
        by = ty + int(math.sin(tr.angle) * 9)
        pygame.draw.line(surf, OUTLINE, (tx, ty - 1), (bx, by - 1), 4)
        pygame.draw.line(surf, (218, 224, 232), (tx, ty - 1), (bx, by - 1), 2)
        surf.fill(COLOR_CYAN, (tx - 1, ty - 3, 2, 2))

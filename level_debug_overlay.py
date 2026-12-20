"""F4 Level Design Debug Overlay: obstacles, spawn safe radius, sightlines, and pressure map."""

from __future__ import annotations

import pygame

from settings import COLOR_CYAN, COLOR_GOLD, COLOR_GREEN, COLOR_RED_BRIGHT, HUD_H, OUTLINE


def draw_level_debug_overlay(
    surf: pygame.Surface,
    font: pygame.font.Font,
    arena,
    player_x: float,
    player_y: float,
    pressure_points: list[tuple[float, float]],
    cx: int,
    cy: int,
    variant: str,
) -> None:
    """Draws tactical level-design diagnostics on top of the play view."""
    # Obstacle collision rects (cyan outlines)
    for ob in arena.obstacles:
        r = pygame.Rect(ob.x - cx, ob.y - cy + HUD_H, ob.w, ob.h)
        pygame.draw.rect(surf, (76, 224, 248), r, 1)

    # Player safe-spawn exclusion radius (140px dashed ring)
    px, py = int(player_x - cx), int(player_y - cy + HUD_H)
    pygame.draw.circle(surf, COLOR_GREEN, (px, py), 140, 1)

    # Spawn points (gold markers)
    for spx, spy in arena.spawn_points:
        sx, sy = int(spx - cx), int(spy - cy + HUD_H)
        pygame.draw.circle(surf, COLOR_GOLD, (sx, sy), 4, 1)
        pygame.draw.line(surf, COLOR_GOLD, (sx - 2, sy), (sx + 2, sy), 1)

    # Pressure heat-map (red dots where player took hits)
    for hx, hy in pressure_points[-40:]:
        surf.fill(COLOR_RED_BRIGHT, (int(hx - cx) - 1, int(hy - cy + HUD_H) - 1, 3, 3))

    # Compact legend panel
    bx, by = 4, HUD_H + 46
    bg = pygame.Surface((196, 26), pygame.SRCALPHA)
    bg.fill((12, 14, 20, 195))
    surf.blit(bg, (bx, by))
    pygame.draw.rect(surf, OUTLINE, (bx, by, 196, 26), 1)
    surf.blit(font.render(f"F4 LEVEL: {arena.biome.id.upper()} [{variant}]", False, COLOR_CYAN), (bx + 4, by + 3))
    surf.blit(font.render(f"OBS:{len(arena.obstacles)}  SPN:{len(arena.spawn_points)}  HITS:{len(pressure_points)}", False, COLOR_GOLD), (bx + 4, by + 13))

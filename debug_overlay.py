"""F3 Debug overlay showing FPS, director intensity, flow field, entity counts, and synergies."""

from __future__ import annotations

import pygame

from settings import COLOR_CYAN, COLOR_GOLD, COLOR_GREEN, COLOR_WHITE, HUD_H, OUTLINE


def draw_debug_overlay(
    surf: pygame.Surface,
    font: pygame.font.Font,
    *,
    fps: float,
    enemies_alive: int,
    spawn_queue: int,
    bullets: int,
    particles: int,
    director_phase: str,
    director_intensity: float,
    wave_identity: str,
    synergies: list[str],
    scrap: int,
    level: int,
) -> None:
    lines = [
        (f"FPS: {fps:4.1f}  LVL: {level}  SCRAP: {scrap}", COLOR_GREEN if fps >= 55 else COLOR_GOLD),
        (f"DIR: {wave_identity} [{director_phase}] INT:{director_intensity:.2f}", COLOR_CYAN),
        (f"ENM: {enemies_alive} (Q:{spawn_queue})  BLT:{bullets}  PRT:{particles}", COLOR_WHITE),
        (f"SYN: {', '.join(synergies) if synergies else 'NONE'}", COLOR_GOLD),
    ]
    w = 216
    h = len(lines) * 10 + 6
    x, y = 4, HUD_H + 4
    bg = pygame.Surface((w, h), pygame.SRCALPHA)
    bg.fill((12, 14, 20, 195))
    surf.blit(bg, (x, y))
    pygame.draw.rect(surf, OUTLINE, (x, y, w, h), 1)
    for i, (txt, col) in enumerate(lines):
        img = font.render(txt, False, col)
        surf.blit(img, (x + 4, y + 3 + i * 10))

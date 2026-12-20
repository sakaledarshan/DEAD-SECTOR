"""Per-biome animated weather, light shafts, water shimmer, and foreground depth overlays."""

from __future__ import annotations

import math

import pygame

from settings import PLAY_H, VIRTUAL_W


class EnvironmentFX:
    """Renders lightweight commercial-indie atmospheric layers with zero per-frame allocations."""

    def __init__(self, width: int = VIRTUAL_W, height: int = PLAY_H) -> None:
        self.width = width
        self.height = height
        self._fx_surf = pygame.Surface((width, height), pygame.SRCALPHA)

    def draw_pre_light(
        self,
        pv: pygame.Surface,
        biome_id: str,
        cx: int,
        cy: int,
        t: float,
    ) -> None:
        """Draws world-aligned environmental animation before the lighting pass."""
        if biome_id == "bayou":
            # Subtle water surface shimmer glints
            for i in range(14):
                wx = (i * 47 + int(t * 6)) % VIRTUAL_W
                wy = (i * 31 + 14) % PLAY_H
                if math.sin(t * 3.1 + i * 1.9) > 0.35:
                    pv.fill((118, 152, 102), (wx, wy, 5, 1))
        elif biome_id == "frost":
            # Crisp sparkling ice crystal glints across snow & frozen sheets
            for i in range(12):
                sx = (i * 43 + 17) % VIRTUAL_W
                sy = (i * 29 + 21) % PLAY_H
                if math.sin(t * 4.2 + i * 2.3) > 0.72:
                    pv.fill((242, 250, 255), (sx, sy, 2, 2))
        elif biome_id == "subway":
            # Periodic brief cyan electrical arc glints along bottom warning rail edge
            rail_y = 290 - cy
            if 0 <= rail_y < PLAY_H:
                if math.sin(t * 11.0) > 0.45:
                    ax = int((t * 180) % (VIRTUAL_W - 60)) + 20
                    pts = [(ax, rail_y), (ax + 8, rail_y + 3), (ax + 16, rail_y - 1), (ax + 26, rail_y + 2)]
                    pygame.draw.lines(pv, (148, 244, 255), False, pts, 1)

    def draw_post_light(
        self,
        pv: pygame.Surface,
        biome_id: str,
        t: float,
        blizzard_active: float = 0.0,
    ) -> None:
        """Draws translucent weather, volumetric light shafts, and foreground framing overlays."""
        fx = self._fx_surf
        fx.fill((0, 0, 0, 0))
        w, h = self.width, self.height

        if biome_id == "city":
            # Slanted moody night rain + subtle overhead power line silhouettes
            for i in range(32):
                rx = int((i * 23 - t * 65) % (w + 40)) - 20
                ry = int((i * 37 + t * 220) % (h + 24)) - 12
                pygame.draw.line(fx, (166, 184, 212, 62), (rx, ry), (rx - 3, ry + 9), 1)
            # Subtle puddle splash rings
            for i in range(6):
                if (t * 2.4 + i * 0.7) % 1.0 < 0.25:
                    sx = (i * 83 + 42) % (w - 24) + 12
                    sy = (i * 41 + 38) % (h - 32) + 16
                    pygame.draw.ellipse(fx, (186, 206, 224, 58), (sx - 3, sy - 1, 6, 3), 1)
            # Foreground sagging utility cable framing the top corner
            pygame.draw.lines(fx, (14, 16, 22, 130), False, [(0, 12), (96, 24), (210, 14), (w, 6)], 2)

        elif biome_id == "biolab":
            # Soft diagonal cyan overhead light shafts
            for sx in (58, 224, 386):
                pts = [(sx, 0), (sx + 46, 0), (sx + 84, h), (sx + 20, h)]
                a = int(13 + 5 * math.sin(t * 2.8 + sx * 0.05))
                pygame.draw.polygon(fx, (112, 232, 228, a), pts)

        elif biome_id == "bayou":
            # Swaying mossy cypress canopy silhouettes framing upper corners
            sway = math.sin(t * 1.1) * 3.0
            for cx, cy, rad in ((-8, -4, 48), (44, -18, 36), (w + 6, -4, 46), (w - 44, -16, 34)):
                pygame.draw.circle(fx, (18, 28, 16, 98), (int(cx + sway), cy), rad)
                pygame.draw.circle(fx, (28, 42, 22, 72), (int(cx + sway * 1.3), cy + 12), int(rad * 0.68))

        elif biome_id == "smeltery":
            # Warm pulsing furnace light shafts cutting across dark steel
            for sx in (64, 312):
                a = int(16 + 7 * math.sin(t * 4.5 + sx))
                pts = [(sx, 0), (sx + 54, 0), (sx + 102, h), (sx + 22, h)]
                pygame.draw.polygon(fx, (255, 132, 38, a), pts)
            # Gentle warm heat shimmer line rising along the bottom edge
            for i in range(6):
                hy = int((h - (t * 28 + i * 44)) % h)
                hx = (i * 89 + 20) % (w - 60)
                pygame.draw.line(fx, (255, 168, 68, 22), (hx, hy), (hx + 34, hy), 1)

        elif biome_id == "frost":
            # Continuous light wind-drifting snow flakes (denser during Blizzard Gusts)
            count = 42 if blizzard_active > 0 else 18
            spd = 135.0 if blizzard_active > 0 else 42.0
            for i in range(count):
                fx_x = int((i * 31 - t * spd) % w)
                fx_y = int((i * 19 + t * (spd * 0.45)) % h)
                alpha = 135 if blizzard_active > 0 else 95
                sz = 2 if (i % 4 == 0) else 1
                fx.fill((232, 244, 255, alpha), (fx_x, fx_y, sz, sz))

        elif biome_id == "carnival":
            # Warm golden string-light overhead shimmer
            for i in range(8):
                lx = 32 + i * 58
                a = int(14 + 7 * math.sin(t * 3.6 + i * 1.3))
                pygame.draw.circle(fx, (255, 212, 112, a), (lx, 18), 18)

        elif biome_id == "canyon":
            # Broad golden desert afternoon sunlight shafts
            for sx in (78, 286):
                pts = [(sx, 0), (sx + 68, 0), (sx + 132, h), (sx + 48, h)]
                pygame.draw.polygon(fx, (255, 206, 128, 13), pts)
            # Horizontal drifting sand haze wisps
            for i in range(10):
                dx = int((i * 57 + t * 52) % (w + 60)) - 30
                dy = (i * 27 + 18) % h
                pygame.draw.line(fx, (228, 184, 132, 34), (dx, dy), (dx + 26, dy), 1)

        elif biome_id == "subway":
            # Overhead fluorescent cyan shafts & subtle framing steel beam shadow
            for sx in (72, 246, 404):
                a = int(12 + 6 * math.sin(t * 7.2 + sx * 0.1))
                pts = [(sx, 0), (sx + 38, 0), (sx + 62, h), (sx + 10, h)]
                pygame.draw.polygon(fx, (108, 224, 255, a), pts)
            pygame.draw.rect(fx, (10, 12, 18, 70), (0, 0, w, 4))

        pv.blit(fx, (0, 0))

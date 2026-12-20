"""Rendering utilities: dynamic lighting with flashlight cone, vignette, and integer/nearest scaling."""

from __future__ import annotations

import math

import pygame

from assets_gen import AssetBank
from settings import PLAY_H, VIRTUAL_H, VIRTUAL_W


class LightingRenderer:
    """High-FPS pixel-art lighting pass (ambient multiply + additive glows + flashlight cone + vignette)."""

    def __init__(self, width: int = VIRTUAL_W, height: int = PLAY_H) -> None:
        self.width = width
        self.height = height
        self.light_surf = pygame.Surface((width, height))
        self._cone_surf = pygame.Surface((width, height))
        self.vignette_surf = self._build_vignette(width, height)
        self.pulse_surf = self._build_low_hp_pulse(width, height)
        self.max_lights: int = 16
        self.active_light_count: int = 0

    @staticmethod
    def _build_vignette(w: int, h: int) -> pygame.Surface:
        """Pre-bakes a subtle dark retro-arcade edge vignette (one-time cost)."""
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        cx, cy = w * 0.5, h * 0.5
        max_r = math.hypot(cx, cy)
        for y in range(0, h, 2):
            for x in range(0, w, 2):
                d = math.hypot(x - cx, y - cy) / max_r
                if d > 0.60:
                    a = int(min(82, ((d - 0.60) / 0.40) ** 1.7 * 82))
                    if a > 0:
                        surf.fill((8, 10, 16, a), (x, y, 2, 2))
        return surf

    @staticmethod
    def _build_low_hp_pulse(w: int, h: int) -> pygame.Surface:
        """Pre-bakes a crimson corner danger frame blended when player HP is critical."""
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        cx, cy = w * 0.5, h * 0.5
        max_r = math.hypot(cx, cy)
        for y in range(0, h, 3):
            for x in range(0, w, 3):
                d = math.hypot(x - cx, y - cy) / max_r
                if d > 0.54:
                    a = int(min(130, ((d - 0.54) / 0.46) ** 1.8 * 130))
                    if a > 0:
                        surf.fill((215, 28, 32, a), (x, y, 3, 3))
        return surf

    def draw_flashlight_cone(
        self,
        ls: pygame.Surface,
        px: float,
        py: float,
        aim_angle: float,
        intensity: float = 1.0,
    ) -> None:
        """Adds a crisp layered pixel-friendly directional flashlight beam onto the lightmap."""
        if intensity <= 0.01:
            return
        # Outer warm soft cone + tighter bright core cone
        for reach, half_deg, col in (
            (132.0, 26.0, (int(44 * intensity), int(42 * intensity), int(34 * intensity))),
            (88.0, 15.0, (int(56 * intensity), int(52 * intensity), int(38 * intensity))),
        ):
            half = math.radians(half_deg)
            pts = [(int(px), int(py))]
            for step in range(-2, 3):
                a = aim_angle + half * (step / 2.0)
                pts.append((int(px + math.cos(a) * reach), int(py + math.sin(a) * reach)))
            self._cone_surf.fill((0, 0, 0))
            pygame.draw.polygon(self._cone_surf, col, pts)
            ls.blit(self._cone_surf, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    def apply(
        self,
        pv: pygame.Surface,
        assets: AssetBank,
        ambient_tint: tuple[int, int, int],
        boss_blackout: bool,
        lights: list,
        player_x: float,
        player_y: float,
        aim_angle: float,
        muzzle_pos: tuple[float, float],
        muzzle_world_light: float,
        blast_flashes: list[tuple[float, float, float]],
        cx: int,
        cy: int,
        time_s: float,
        *,
        hp_ratio: float = 1.0,
        enable_flashlight: bool = True,
    ) -> None:
        ls = self.light_surf
        if boss_blackout:
            ls.fill((36, 44, 58))
        else:
            ls.fill(ambient_tint)

        # Static + flickering arena light sources (culled off-screen & capped at max_lights)
        drawn = 0
        for lt in lights:
            if drawn >= self.max_lights:
                break
            glow = assets.glows.get(lt.glow_key)
            if glow is None:
                continue
            gx = int(lt.x - cx - glow.get_width() // 2)
            gy = int(lt.y - cy - glow.get_height() // 2)
            if gx > self.width or gy > self.height or gx + glow.get_width() < 0 or gy + glow.get_height() < 0:
                continue
            fl = 1.0 + (math.sin(time_s * 9.5 + lt.phase) * lt.flicker if lt.flicker > 0 else 0.0)
            if fl > 0.85:
                ls.blit(glow, (gx, gy), special_flags=pygame.BLEND_RGB_ADD)
                drawn += 1
        self.active_light_count = drawn

        # Player subtle visibility lantern glow
        pg = assets.glows["amber_md"]
        ls.blit(
            pg,
            (int(player_x - cx - pg.get_width() // 2), int(player_y - cy - pg.get_height() // 2)),
            special_flags=pygame.BLEND_RGB_ADD,
        )

        # Directional flashlight cone (brighter in darker biomes / boss blackout!)
        if enable_flashlight:
            avg_amb = (ambient_tint[0] + ambient_tint[1] + ambient_tint[2]) / 3.0
            if boss_blackout or avg_amb < 195:
                strength = 1.25 if boss_blackout else max(0.35, min(0.95, (210.0 - avg_amb) / 70.0))
                self.draw_flashlight_cone(ls, player_x - cx, player_y - cy, aim_angle, intensity=strength)

        # Dynamic orange muzzle flash light
        if muzzle_world_light > 0:
            mg = assets.glows["muzzle"]
            mx, my = muzzle_pos
            ls.blit(
                mg,
                (int(mx - cx - mg.get_width() // 2), int(my - cy - mg.get_height() // 2)),
                special_flags=pygame.BLEND_RGB_ADD,
            )

        # Explosive blast flashes
        for bx, by, _ in blast_flashes:
            bg = assets.glows["blast"]
            ls.blit(
                bg,
                (int(bx - cx - bg.get_width() // 2), int(by - cy - bg.get_height() // 2)),
                special_flags=pygame.BLEND_RGB_ADD,
            )

        pv.blit(ls, (0, 0), special_flags=pygame.BLEND_RGB_MULT)

        # Crisp retro vignette framing the play area
        pv.blit(self.vignette_surf, (0, 0))

        # Pulsing crimson low-health danger vignette
        if 0.0 < hp_ratio <= 0.30:
            pulse = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(time_s * 7.5))
            self.pulse_surf.set_alpha(int(200 * pulse))
            pv.blit(self.pulse_surf, (0, 0))

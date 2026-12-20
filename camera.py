"""Camera controller: aim-lead tracking, screen shake, recoil kick, and letterbox transforms."""

from __future__ import annotations

import math
import random

from settings import HUD_H, PLAY_H, VIRTUAL_H, VIRTUAL_W, WORLD_H, WORLD_W


class Camera:
    """Manages viewport scaling, world clamping, aim-lead smoothing, and juice offsets."""

    def __init__(self, world_w: int = WORLD_W, world_h: int = WORLD_H) -> None:
        self.world_w = world_w
        self.world_h = world_h
        self.x: float = 0.0
        self.y: float = 0.0
        self.shake: float = 0.0
        self.trauma: float = 0.0
        self.recoil_ox: float = 0.0
        self.recoil_oy: float = 0.0

        # Cached letterbox transform for exact screen <-> virtual <-> world conversion
        self.integer_scaling: bool = True
        self.view_scale: float = 1.0
        self.view_offset_x: int = 0
        self.view_offset_y: int = 0

        # Aim-lead offset smoothed separately so camera never snaps abruptly
        self._lead_x: float = 0.0
        self._lead_y: float = 0.0

    def update_letterbox(self, screen_w: int, screen_h: int, integer_scaling: bool | None = None) -> tuple[int, int]:
        """Recomputes nearest-neighbor letterbox scale and offset; returns (dest_w, dest_h)."""
        use_int = self.integer_scaling if integer_scaling is None else integer_scaling
        if use_int and screen_w >= VIRTUAL_W and screen_h >= VIRTUAL_H:
            scale = float(max(1, min(screen_w // VIRTUAL_W, screen_h // VIRTUAL_H)))
        else:
            scale = min(screen_w / VIRTUAL_W, screen_h / VIRTUAL_H)
            if scale <= 0.0:
                scale = 1.0
        dw = max(1, int(round(VIRTUAL_W * scale)))
        dh = max(1, int(round(VIRTUAL_H * scale)))
        self.view_scale = scale
        self.view_offset_x = (screen_w - dw) // 2
        self.view_offset_y = (screen_h - dh) // 2
        return dw, dh

    def screen_to_virtual(self, sx: int, sy: int, screen_w: int, screen_h: int) -> tuple[float, float]:
        self.update_letterbox(screen_w, screen_h)
        vx = (sx - self.view_offset_x) / self.view_scale
        vy = (sy - self.view_offset_y) / self.view_scale
        vx = max(0.0, min(VIRTUAL_W - 1.0, vx))
        vy = max(0.0, min(VIRTUAL_H - 1.0, vy))
        return vx, vy

    def virtual_to_world(self, vx: float, vy: float) -> tuple[float, float]:
        return vx + self.x, (vy - HUD_H) + self.y

    def add_shake(self, amount: float, max_shake: float = 9.0) -> None:
        self.shake = min(max_shake, max(self.shake, amount))
        self.add_trauma(min(1.0, amount / max(1.0, max_shake)))

    def add_trauma(self, amount: float) -> None:
        """Accumulates trauma in [0, 1]; rendered shake scales quadratically (trauma^2)."""
        self.trauma = min(1.0, self.trauma + max(0.0, amount))

    def add_recoil(self, angle: float, strength: float) -> None:
        self.recoil_ox -= math.cos(angle) * strength
        self.recoil_oy -= math.sin(angle) * strength

    def snap_to(self, target_x: float, target_y: float) -> None:
        self.x = max(0.0, min(float(self.world_w - VIRTUAL_W), target_x - VIRTUAL_W * 0.5))
        self.y = max(0.0, min(float(self.world_h - PLAY_H), target_y - PLAY_H * 0.5))
        self._lead_x = 0.0
        self._lead_y = 0.0

    def update(
        self,
        dt: float,
        player_x: float,
        player_y: float,
        aim_vx: float,
        aim_vy: float,
        *,
        focus_override: tuple[float, float] | None = None,
        lead_strength: float = 22.0,
    ) -> None:
        """Smoothly tracks the player with subtle aim-lead, decaying recoil and shake."""
        if focus_override is not None:
            tx = focus_override[0]
            ty = focus_override[1]
            self._lead_x *= math.exp(-8.0 * dt)
            self._lead_y *= math.exp(-8.0 * dt)
        else:
            # Normalize crosshair offset from viewport center (-1..1) for smooth aim look-ahead
            nx = max(-1.0, min(1.0, (aim_vx - VIRTUAL_W * 0.5) / (VIRTUAL_W * 0.5)))
            ny = max(-1.0, min(1.0, (aim_vy - (HUD_H + PLAY_H * 0.5)) / (PLAY_H * 0.5)))
            lead_k = 1.0 - math.exp(-5.5 * dt)
            self._lead_x += (nx * lead_strength - self._lead_x) * lead_k
            self._lead_y += (ny * lead_strength * 0.65 - self._lead_y) * lead_k
            tx = player_x + self._lead_x
            ty = player_y + self._lead_y

        target_cx = max(0.0, min(float(self.world_w - VIRTUAL_W), tx - VIRTUAL_W * 0.5))
        target_cy = max(0.0, min(float(self.world_h - PLAY_H), ty - PLAY_H * 0.5))
        follow_k = 1.0 - math.exp(-8.5 * dt)
        self.x += (target_cx - self.x) * follow_k
        self.y += (target_cy - self.y) * follow_k

        decay_recoil = math.exp(-16.0 * dt)
        self.recoil_ox *= decay_recoil
        self.recoil_oy *= decay_recoil

        if self.shake > 0.0:
            self.shake = max(0.0, self.shake - 18.0 * dt)
        if self.trauma > 0.0:
            self.trauma = max(0.0, self.trauma - 1.9 * dt)

    def render_origin(self, rng: random.Random) -> tuple[int, int]:
        """Returns integer camera offset including trauma-squared shake and weapon recoil."""
        eff_shake = max(self.shake, (self.trauma ** 2) * 8.5)
        sh_x = rng.uniform(-eff_shake, eff_shake) if eff_shake > 0.1 else 0.0
        sh_y = rng.uniform(-eff_shake, eff_shake) if eff_shake > 0.1 else 0.0
        return int(round(self.x + self.recoil_ox + sh_x)), int(round(self.y + self.recoil_oy + sh_y))

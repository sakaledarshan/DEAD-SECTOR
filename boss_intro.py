"""Diegetic boss introduction choreography, camera cues & world prop animations for all 8 sectors."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

from settings import OUTLINE, PLAY_H, VIRTUAL_W, WORLD_H, WORLD_W

# Offset centering the 608x352 boss chamber inside WORLD_W x WORLD_H
_BOX = (WORLD_W - 608) // 2
_BOY = (WORLD_H - 352) // 2


def _bp(x: float, y: float) -> tuple[float, float]:
    return (x + _BOX, y + _BOY)


def _ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def _ease_out_quart(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 4


def _ease_in_out_sine(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return -(math.cos(math.pi * t) - 1.0) * 0.5


@dataclass(frozen=True)
class BossIntroSpec:
    boss_id: str
    display_name: str
    epithet: str
    sector_label: str
    accent: tuple[int, int, int]
    accent_alt: tuple[int, int, int]
    duration: float
    anchor: tuple[float, float]
    final_pos: tuple[float, float]
    reveal_time: float
    title_start: float
    title_end: float
    hitstop_at: float | None
    sfx_cues: tuple[tuple[float, str, float], ...]
    secondary_boss_id: str | None = None
    secondary_name: str = ""
    secondary_final_pos: tuple[float, float] | None = None


BOSS_INTRO_SPECS: dict[str, BossIntroSpec] = {
    "boss_wrecker": BossIntroSpec(
        boss_id="boss_wrecker",
        display_name="THE WRECKER",
        epithet="RIOT-SWAT JUGGERNAUT",
        sector_label="SECTOR 01",
        accent=(244, 182, 58),
        accent_alt=(224, 62, 58),
        duration=3.4,
        anchor=(304.0, 108.0),
        final_pos=(304.0, 126.0),
        reveal_time=1.32,
        title_start=1.95,
        title_end=2.82,
        hitstop_at=1.36,
        sfx_cues=(
            (0.18, "alarm", 0.52),
            (0.68, "stomp", 0.72),
            (1.02, "stomp", 0.85),
            (1.34, "explosion", 0.86),
            (1.92, "boss_horn", 0.90),
        ),
    ),
    "boss_specimen_zero": BossIntroSpec(
        boss_id="boss_specimen_zero",
        display_name="SPECIMEN ZERO",
        epithet="CONTAINMENT BREACH",
        sector_label="SECTOR 02",
        accent=(126, 232, 56),
        accent_alt=(92, 224, 212),
        duration=3.5,
        anchor=(304.0, 126.0),
        final_pos=(304.0, 150.0),
        reveal_time=1.60,
        title_start=2.08,
        title_end=2.92,
        hitstop_at=1.62,
        sfx_cues=(
            (0.15, "klaxon", 0.65),
            (0.95, "steam", 0.55),
            (1.60, "glass_shatter", 0.92),
            (2.05, "boss_horn", 0.88),
        ),
    ),
    "boss_bonejaw": BossIntroSpec(
        boss_id="boss_bonejaw",
        display_name="OLD BONEJAW",
        epithet="BAYOU LEVIATHAN",
        sector_label="SECTOR 03",
        accent=(106, 200, 88),
        accent_alt=(255, 72, 72),
        duration=3.6,
        anchor=(304.0, 118.0),
        final_pos=(304.0, 128.0),
        reveal_time=1.68,
        title_start=2.22,
        title_end=3.02,
        hitstop_at=1.72,
        sfx_cues=(
            (0.65, "wade", 0.72),
            (1.15, "wade", 0.82),
            (1.68, "dive_splash", 0.96),
            (2.20, "boss_horn", 0.88),
        ),
    ),
    "boss_forgemaster": BossIntroSpec(
        boss_id="boss_forgemaster",
        display_name="THE FORGEMASTER",
        epithet="FURNACE OVERSEER",
        sector_label="SECTOR 04",
        accent=(255, 114, 34),
        accent_alt=(255, 224, 100),
        duration=3.7,
        anchor=(304.0, 136.0),
        final_pos=(304.0, 158.0),
        reveal_time=0.72,
        title_start=2.34,
        title_end=3.14,
        hitstop_at=1.84,
        sfx_cues=(
            (0.14, "klaxon", 0.62),
            (0.85, "stomp", 0.45),
            (1.82, "explosion", 0.90),
            (1.86, "stomp", 0.95),
            (2.26, "steam", 0.72),
            (2.36, "boss_horn", 0.92),
        ),
    ),
    "boss_wendigo": BossIntroSpec(
        boss_id="boss_wendigo",
        display_name="ALPHA WENDIGO",
        epithet="CRYO APEX PREDATOR",
        sector_label="SECTOR 05",
        accent=(78, 218, 255),
        accent_alt=(206, 244, 255),
        duration=3.35,
        anchor=(304.0, 148.0),
        final_pos=(304.0, 160.0),
        reveal_time=1.52,
        title_start=1.98,
        title_end=2.80,
        hitstop_at=1.56,
        sfx_cues=(
            (0.12, "wind", 0.85),
            (0.88, "boss_horn", 0.66),
            (1.52, "stomp", 0.92),
            (1.56, "zap", 0.72),
            (2.02, "wind", 0.55),
        ),
    ),
    "ringmaster": BossIntroSpec(
        boss_id="ringmaster",
        display_name="THE RINGMASTER",
        epithet="SHOWMAN OF THE DAMNED",
        sector_label="SECTOR 06",
        accent=(255, 212, 72),
        accent_alt=(224, 58, 58),
        duration=3.5,
        anchor=(304.0, 162.0),
        final_pos=(304.0, 168.0),
        reveal_time=1.42,
        title_start=2.06,
        title_end=2.90,
        hitstop_at=1.46,
        sfx_cues=(
            (0.18, "whistle", 0.78),
            (1.12, "cannon", 0.86),
            (1.24, "cannon", 0.72),
            (1.44, "stomp", 0.68),
            (2.04, "boss_horn", 0.90),
        ),
    ),
    "boss_deadeye": BossIntroSpec(
        boss_id="boss_deadeye",
        display_name="DEADEYE",
        epithet="THE DUSTLAND TWINS",
        sector_label="SECTOR 07",
        accent=(232, 122, 58),
        accent_alt=(244, 206, 82),
        duration=3.6,
        anchor=(342.0, 172.0),
        final_pos=(358.0, 126.0),
        reveal_time=0.78,
        title_start=2.16,
        title_end=2.98,
        hitstop_at=1.82,
        sfx_cues=(
            (0.12, "wind", 0.70),
            (1.06, "laser_charge", 0.76),
            (1.78, "stomp", 0.85),
            (2.14, "boss_horn", 0.88),
        ),
        secondary_boss_id="boss_boomer",
        secondary_name="BOOMER",
        secondary_final_pos=(358.0, 224.0),
    ),
    "boss_conductor": BossIntroSpec(
        boss_id="boss_conductor",
        display_name="THE CONDUCTOR",
        epithet="LAST STOP: HELL",
        sector_label="SECTOR 08",
        accent=(98, 228, 255),
        accent_alt=(232, 178, 54),
        duration=4.0,
        anchor=(304.0, 232.0),
        final_pos=(304.0, 236.0),
        reveal_time=2.22,
        title_start=2.88,
        title_end=3.54,
        hitstop_at=2.66,
        sfx_cues=(
            (0.10, "train_bell", 0.82),
            (0.62, "train_pass", 0.72),
            (0.95, "train_brake", 0.86),
            (1.86, "door_slide", 0.90),
            (1.94, "steam", 0.76),
            (2.64, "zap", 0.86),
            (2.86, "boss_horn", 0.94),
        ),
    ),
}


def get_boss_intro_spec(boss_id: str) -> BossIntroSpec | None:
    if boss_id == "boss_boomer":
        return BOSS_INTRO_SPECS.get("boss_deadeye")
    return BOSS_INTRO_SPECS.get(boss_id)


# Shift every boss intro spec into WORLD_W x WORLD_H space matching boss_arena.py
for _k, _sp in list(BOSS_INTRO_SPECS.items()):
    BOSS_INTRO_SPECS[_k] = BossIntroSpec(
        **{
            **_sp.__dict__,
            "anchor": _bp(*_sp.anchor),
            "final_pos": _bp(*_sp.final_pos),
            "secondary_final_pos": _bp(*_sp.secondary_final_pos) if _sp.secondary_final_pos is not None else None,
        }
    )


class BossIntroController:
    """Drives the 6-beat cinematic transition, world prop animation, and safe handoff."""

    def __init__(self) -> None:
        self.active: bool = False
        self.t: float = 0.0
        self.spec: BossIntroSpec | None = None
        self.boss_refs: list = []
        self.secondary_ref = None
        self.fired_cues: set[int] = set()
        self.fired_events: set[str] = set()
        self.hitstop: float = 0.0
        self.return_pos: tuple[float, float] = (196.0, 178.0)
        self.rng = random.Random(31337)
        self.sparks: list[list[float]] = []  # [x, y, vx, vy, life, max_life, r, g, b]
        self.train_linger: bool = False
        self.train_stop_x: float = 152.0  # Center car door aligns precisely with x=304!

    def start(self, spec: BossIntroSpec, boss_entity, secondary_entity=None, player_pos: tuple[float, float] = (196.0, 178.0)) -> None:
        self.active = True
        self.t = 0.0
        self.spec = spec
        self.boss_refs = [boss_entity]
        self.secondary_ref = secondary_entity
        if secondary_entity is not None:
            self.boss_refs.append(secondary_entity)
        self.fired_cues.clear()
        self.fired_events.clear()
        self.hitstop = 0.0
        self.return_pos = player_pos
        self.sparks.clear()
        self.train_linger = (spec.boss_id == "boss_conductor")
        # Position bosses at hidden/starting entry coordinates right away
        self._apply_boss_pose(boss_entity, secondary_entity)

    def reset(self) -> None:
        self.active = False
        self.t = 0.0
        self.spec = None
        self.boss_refs.clear()
        self.secondary_ref = None
        self.fired_cues.clear()
        self.fired_events.clear()
        self.hitstop = 0.0
        self.sparks.clear()
        self.train_linger = False

    def skip(self, game=None) -> bool:
        """Fast-forwards to the crisp handoff beat after the initial 0.45s fade."""
        if not self.active or self.spec is None or self.t < 0.45:
            return False
        target = max(self.t, self.spec.duration - 0.36)
        self.t = target
        self.hitstop = 0.0
        if self.boss_refs:
            primary = self.boss_refs[0]
            primary.x, primary.y = self.spec.final_pos
        if self.secondary_ref is not None and self.spec.secondary_final_pos is not None:
            self.secondary_ref.x, self.secondary_ref.y = self.spec.secondary_final_pos
        if game is not None:
            self._bake_decal_once(game)
        return True

    def is_boss_visible(self, boss_entity) -> bool:
        if not self.active or self.spec is None:
            return True
        if boss_entity is self.secondary_ref:
            return self.t >= 1.50
        if boss_entity in self.boss_refs:
            return self.t >= self.spec.reveal_time
        return True

    @property
    def letterbox_ratio(self) -> float:
        if not self.active or self.spec is None:
            return 0.0
        d = self.spec.duration
        if self.t < 0.36:
            return _ease_out_cubic(self.t / 0.36)
        if self.t > d - 0.36:
            return max(0.0, 1.0 - _ease_out_cubic((self.t - (d - 0.36)) / 0.36))
        return 1.0

    @property
    def title_progress(self) -> float:
        """Returns [0..1] while the title card is onscreen, else -1.0."""
        if not self.active or self.spec is None:
            return -1.0
        if self.t < self.spec.title_start or self.t > self.spec.title_end:
            return -1.0
        span = max(0.05, self.spec.title_end - self.spec.title_start)
        return (self.t - self.spec.title_start) / span

    @property
    def hp_fill_ratio(self) -> float:
        if not self.active or self.spec is None:
            return 1.0
        start = self.spec.duration - 0.56
        if self.t < start:
            return 0.0
        return _ease_out_cubic((self.t - start) / 0.52)

    @property
    def ambient_volume(self) -> float:
        if not self.active or self.spec is None:
            return 0.32
        d = self.spec.duration
        if self.t < 0.45:
            return 0.32 - 0.26 * (self.t / 0.45)
        if self.t > d - 0.48:
            return 0.06 + 0.32 * ((self.t - (d - 0.48)) / 0.48)
        return 0.06

    def camera_focus(self) -> tuple[float, float]:
        if not self.active or self.spec is None:
            return self.return_pos
        d = self.spec.duration
        px, py = self.return_pos
        ax, ay = self.spec.anchor
        if self.t < 0.72:
            k = _ease_in_out_sine(self.t / 0.72)
            return px + (ax - px) * k, py + (ay - py) * k
        if self.t > d - 0.46:
            k = _ease_in_out_sine((self.t - (d - 0.46)) / 0.46)
            return ax + (px - ax) * k, ay + (py - ay) * k
        return ax, ay

    def _spawn_burst(self, x: float, y: float, count: int, speed: float, color: tuple[int, int, int], life: float = 0.45, spread_up: bool = False) -> None:
        wx, wy = x + _BOX, y + _BOY
        for _ in range(count):
            ang = self.rng.uniform(-math.pi * 0.9, -math.pi * 0.1) if spread_up else self.rng.uniform(0.0, math.tau)
            spd = self.rng.uniform(speed * 0.35, speed)
            lf = self.rng.uniform(life * 0.65, life)
            self.sparks.append([wx, wy, math.cos(ang) * spd, math.sin(ang) * spd, lf, lf, float(color[0]), float(color[1]), float(color[2])])

    def _bake_decal_once(self, game) -> None:
        if self.spec is None or "decal" in self.fired_events:
            return
        self.fired_events.add("decal")
        dec = getattr(getattr(game, "arena", None), "decals", None)
        if dec is None:
            return
        bid = self.spec.boss_id
        if bid == "boss_wrecker":
            # Permanent cracked wall breach mark
            pygame.draw.rect(dec, (24, 22, 26, 230), (274 + _BOX, 14 + _BOY, 60, 24))
            for ox in range(278, 330, 8):
                pygame.draw.line(dec, (108, 112, 118, 210), (ox + _BOX, 20 + _BOY), (ox + 4 + _BOX, 34 + _BOY), 2)
        elif bid == "boss_specimen_zero":
            # Dripping green bio-splatter at shattered tank base
            pygame.draw.ellipse(dec, (92, 214, 48, 155), (272 + _BOX, 128 + _BOY, 64, 32))
            pygame.draw.ellipse(dec, (168, 255, 118, 125), (282 + _BOX, 134 + _BOY, 42, 16))
        elif bid == "boss_bonejaw":
            # Cracked plank water-slick mark on north pier
            pygame.draw.ellipse(dec, (34, 52, 42, 165), (274 + _BOX, 72 + _BOY, 60, 34))
            pygame.draw.line(dec, (28, 20, 14, 220), (284 + _BOX, 78 + _BOY), (322 + _BOX, 96 + _BOY), 2)
        elif bid == "boss_wendigo":
            # Radial ice crack fractures on frozen lake
            for ang in range(0, 360, 45):
                rad = math.radians(ang)
                pygame.draw.line(
                    dec, (212, 246, 255, 185),
                    (304 + _BOX, 160 + _BOY), (int(304 + _BOX + math.cos(rad) * 34), int(160 + _BOY + math.sin(rad) * 24)), 2,
                )

    def _apply_boss_pose(self, primary, secondary=None) -> None:
        if self.spec is None or primary is None:
            return
        bid = self.spec.boss_id
        fx, fy = self.spec.final_pos
        fx_l, fy_l = fx - _BOX, fy - _BOY
        t = self.t

        if bid == "boss_wrecker":
            p = _ease_out_cubic(max(0.0, (t - 1.32) / 0.42))
            primary.x = fx
            primary.y = _BOY + 48.0 + (fy_l - 48.0) * p
        elif bid == "boss_specimen_zero":
            p = _ease_out_cubic(max(0.0, (t - 1.60) / 0.45))
            primary.x = fx
            primary.y = _BOY + 114.0 + (fy_l - 114.0) * p
        elif bid == "boss_bonejaw":
            if t < 1.68:
                primary.x, primary.y = fx, _BOY + 56.0
            else:
                p = _ease_out_cubic(min(1.0, (t - 1.68) / 0.42))
                primary.x = fx
                primary.y = _BOY + 60.0 + (fy_l - 60.0) * p - math.sin(p * math.pi) * 26.0
        elif bid == "boss_forgemaster":
            if t < 1.84:
                p = max(0.0, (t - 0.72) / 1.12)
                primary.x = fx
                primary.y = _BOY - 32.0 + (fy_l + 32.0) * (p ** 1.45)
            else:
                primary.x, primary.y = fx, fy
        elif bid == "boss_wendigo":
            if t < 1.52:
                primary.x, primary.y = fx, _BOY - 26.0
            else:
                p = _ease_out_cubic(min(1.0, (t - 1.52) / 0.14))
                primary.x = fx
                primary.y = _BOY + 88.0 + (fy_l - 88.0) * p
        elif bid == "ringmaster":
            p = _ease_out_cubic(max(0.0, (t - 1.42) / 0.24))
            primary.x = fx
            primary.y = _BOY + 104.0 + (fy_l - 104.0) * p
        elif bid == "boss_deadeye":
            p1 = _ease_out_cubic(max(0.0, (t - 0.78) / 0.36))
            primary.x = _BOX + 396.0 + (fx_l - 396.0) * p1
            primary.y = _BOY + 122.0 + (fy_l - 122.0) * p1
            if secondary is not None and self.spec.secondary_final_pos is not None:
                sx, sy = self.spec.secondary_final_pos
                sx_l, sy_l = sx - _BOX, sy - _BOY
                p2 = _ease_out_cubic(max(0.0, (t - 1.50) / 0.34))
                secondary.x = _BOX + 396.0 + (sx_l - 396.0) * p2
                secondary.y = _BOY + 224.0 + (sy_l - 224.0) * p2
        elif bid == "boss_conductor":
            # Step cleanly out of the stopped subway train doorway (y=282 -> 236)!
            p = _ease_out_cubic(max(0.0, (t - 2.22) / 0.56))
            step_bob = abs(math.sin(p * math.pi * 2.0)) * (3.0 if p < 0.99 else 0.0)
            primary.x = fx
            primary.y = _BOY + 282.0 + (fy_l - 282.0) * p - step_bob
        else:
            primary.x, primary.y = fx, fy

    def update(self, dt: float, game) -> bool:
        """Advances intro timeline. Returns True when the intro completes and gameplay resumes."""
        if not self.active or self.spec is None:
            return True

        # Update sparks even during hitstop micro-freeze for crisp juice
        alive: list[list[float]] = []
        for s in self.sparks:
            s[4] -= dt
            if s[4] > 0:
                s[0] += s[2] * dt
                s[1] += s[3] * dt
                s[2] *= 0.94
                s[3] *= 0.94
                alive.append(s)
        self.sparks = alive

        if self.hitstop > 0.0:
            self.hitstop = max(0.0, self.hitstop - dt)
            return False

        self.t += dt
        spec = self.spec

        # Fire SFX cues once each
        for idx, (ct, sfx, vol) in enumerate(spec.sfx_cues):
            if idx not in self.fired_cues and self.t >= ct:
                self.fired_cues.add(idx)
                game.audio.play(sfx, vol)

        # Trigger one-shot impact visuals / hitstop / decals
        if spec.hitstop_at is not None and "hitstop" not in self.fired_events and self.t >= spec.hitstop_at:
            self.fired_events.add("hitstop")
            self.hitstop = 0.065  # ~4 frames of tactile impact freeze
            self._bake_decal_once(game)
            cam = getattr(game, "camera", None)
            if cam is not None:
                cam.add_shake(7.8 if spec.boss_id == "boss_forgemaster" else 6.2)
            fx, fy = spec.final_pos[0] - _BOX, spec.final_pos[1] - _BOY
            if spec.boss_id == "boss_wrecker":
                self._spawn_burst(304, 46, 28, 128, (176, 172, 162), 0.65)
            elif spec.boss_id == "boss_specimen_zero":
                self._spawn_burst(304, 126, 32, 142, (164, 248, 224), 0.65)
                self._spawn_burst(304, 134, 18, 96, (124, 238, 56), 0.55)
            elif spec.boss_id == "boss_bonejaw":
                self._spawn_burst(304, 84, 30, 124, (196, 232, 224), 0.62, spread_up=True)
            elif spec.boss_id == "boss_forgemaster":
                self._spawn_burst(fx, fy + 8, 36, 152, (255, 164, 44), 0.72)
                self._spawn_burst(fx, fy + 8, 20, 96, (255, 240, 134), 0.55)
            elif spec.boss_id == "boss_wendigo":
                self._spawn_burst(fx, fy + 6, 28, 122, (176, 238, 255), 0.60)
            elif spec.boss_id == "ringmaster":
                self._spawn_burst(fx, fy, 26, 118, (255, 212, 72), 0.65)
                self._spawn_burst(fx, fy, 16, 112, (238, 72, 72), 0.65)
            elif spec.boss_id == "boss_deadeye":
                self._spawn_burst(362, 224, 18, 92, (255, 182, 76), 0.50)
            elif spec.boss_id == "boss_conductor":
                self._spawn_burst(304, 202, 26, 132, (98, 228, 255), 0.55)

        # Continuous subway brake sparks as the express decelerates onto the platform
        if spec.boss_id == "boss_conductor" and 0.62 <= self.t <= 1.80:
            tx = self._conductor_train_x()
            if self.rng.random() < 0.75:
                for ox in (44, 148, 248, 326):
                    self._spawn_burst(tx + ox, 314, 1, 88, (255, 198, 76), 0.25)

        # Update boss animations/positions
        primary = self.boss_refs[0] if self.boss_refs else None
        self._apply_boss_pose(primary, self.secondary_ref)
        if primary is not None:
            primary.anim_time += dt * 4.5
            primary.facing_left = primary.x > self.return_pos[0]
            primary.facing_angle = math.pi if primary.facing_left else 0.0
        if self.secondary_ref is not None:
            self.secondary_ref.anim_time += dt * 4.5
            self.secondary_ref.facing_left = True
            self.secondary_ref.facing_angle = math.pi

        # Duck ambient pulse music smoothly during intro
        game.audio.set_ambient_volume(self.ambient_volume)

        if self.t >= spec.duration:
            self._bake_decal_once(game)
            if primary is not None:
                primary.x, primary.y = spec.final_pos
            if self.secondary_ref is not None and spec.secondary_final_pos is not None:
                self.secondary_ref.x, self.secondary_ref.y = spec.secondary_final_pos
            game.audio.set_ambient_volume(0.36)
            self.active = False
            return True
        return False

    def _conductor_train_x(self) -> float:
        p = max(0.0, min(1.0, (self.t - 0.62) / 1.24))
        return -360.0 + (self.train_stop_x + 360.0) * _ease_out_quart(p)

    # -----------------------------------------------------------------------
    # World Underlay / Overlay Renderers (pixel-art matched to DEAD SECTOR)
    # -----------------------------------------------------------------------

    def draw_world_underlay(self, surf: pygame.Surface, cam_ox: int, cam_oy: int) -> None:
        if not self.active or self.spec is None:
            return
        cam_ox -= _BOX
        cam_oy -= _BOY
        bid = self.spec.boss_id
        t = self.t

        if bid == "boss_wrecker":
            # Dual alternating red/blue police strobes flanking north wall breach
            red = int(t * 9) % 2 == 0
            gl = pygame.Surface((120, 62), pygame.SRCALPHA)
            pygame.draw.ellipse(gl, (255, 58, 58, 58 if red else 18), gl.get_rect())
            surf.blit(gl, (258 - 60 - cam_ox, 8 - cam_oy))
            gr = pygame.Surface((120, 62), pygame.SRCALPHA)
            pygame.draw.ellipse(gr, (68, 148, 255, 18 if red else 58), gr.get_rect())
            surf.blit(gr, (350 - 60 - cam_ox, 8 - cam_oy))
            if t >= 0.72 and t < 1.36:
                for step in range(int((t - 0.72) * 8) + 1):
                    pygame.draw.line(surf, (24, 22, 26), (304 - cam_ox, 16 - cam_oy), (304 + (step % 3 - 1) * 14 - cam_ox, 16 + step * 4 - cam_oy), 2)

        elif bid == "boss_specimen_zero":
            # Giant intact glass containment tank rising behind pedestal row
            if t < 1.62:
                tx, ty, tw, th = 276 - cam_ox, 84 - cam_oy, 56, 66
                pygame.draw.rect(surf, (42, 62, 68), (tx - 4, ty + th - 10, tw + 8, 14))
                pygame.draw.rect(surf, (48, 168, 86), (tx + 2, ty + 4, tw - 4, th - 12))
                pygame.draw.rect(surf, (132, 246, 98), (tx + 8, ty + 8, tw - 16, th - 20))
                if t >= 0.95:
                    # Three awakening pustule eyes!
                    for ox, oy in ((-10, 20), (0, 14), (10, 22)):
                        pygame.draw.circle(surf, (255, 242, 118), (tx + tw // 2 + ox, ty + oy), 4)
                        pygame.draw.circle(surf, (255, 92, 54), (tx + tw // 2 + ox, ty + oy), 2)
                if t >= 1.15:
                    pygame.draw.line(surf, (226, 255, 242), (tx + 12, ty + 14), (tx + 40, ty + 38), 2)
                if t >= 1.40:
                    pygame.draw.line(surf, (226, 255, 242), (tx + 42, ty + 12), (tx + 18, ty + 48), 2)
                pygame.draw.rect(surf, (186, 244, 242), (tx, ty, tw, th - 8), 2)
                pygame.draw.rect(surf, OUTLINE, (tx - 1, ty - 1, tw + 2, th - 6), 1)

        elif bid == "boss_bonejaw":
            # Surging V-wake + glowing red eyes beneath north swamp water!
            if 0.45 <= t < 1.70:
                p = (t - 0.45) / 1.25
                wy = int(28 + p * 44) - cam_oy
                wx = 304 - cam_ox
                pygame.draw.line(surf, (148, 198, 174), (wx, wy), (wx - int(18 + p * 12), wy - 16), 2)
                pygame.draw.line(surf, (148, 198, 174), (wx, wy), (wx + int(18 + p * 12), wy - 16), 2)
                pygame.draw.circle(surf, (255, 58, 52), (wx - 6, wy - 4), 2)
                pygame.draw.circle(surf, (255, 58, 52), (wx + 6, wy - 4), 2)
            elif t >= 1.68 and t < 2.55:
                r = int(18 + (t - 1.68) * 62)
                pygame.draw.ellipse(surf, (168, 224, 212), (304 - r - cam_ox, 74 - r // 2 - cam_oy, r * 2, r), 2)

        elif bid == "boss_forgemaster":
            # Growing drop shadow + overhead crane warning strobe
            if t < 1.86:
                p = max(0.0, (t - 0.60) / 1.26)
                rx = int(10 + p * 26)
                ry = int(5 + p * 11)
                pygame.draw.ellipse(surf, (20, 14, 14), (304 - rx - cam_ox, 162 - ry - cam_oy, rx * 2, ry * 2))
                pygame.draw.ellipse(surf, (255, 132, 34), (304 - rx - cam_ox, 162 - ry - cam_oy, rx * 2, ry * 2), 1)
                # Clanking vertical crane chains above boss
                if t >= 0.72:
                    by = int(-32 + 190 * ((max(0.0, (t - 0.72) / 1.12)) ** 1.45)) - cam_oy
                    for ox in (-14, 14):
                        pygame.draw.line(surf, (124, 128, 138), (304 + ox - cam_ox, 0), (304 + ox - cam_ox, by), 3)
            elif t < 2.35:
                r = int(20 + (t - 1.84) * 140)
                pygame.draw.ellipse(surf, (255, 184, 54), (304 - r - cam_ox, 162 - r // 2 - cam_oy, r * 2, r), 3)

        elif bid == "boss_wendigo":
            # Cyan target landing ring on frozen lake before Blizzard Leap slam
            if 0.85 <= t < 1.56:
                p = (t - 0.85) / 0.71
                r = int(46 - p * 18)
                col = (206, 248, 255) if int(t * 14) % 2 == 0 else (78, 218, 255)
                pygame.draw.ellipse(surf, col, (304 - r - cam_ox, 162 - r // 2 - cam_oy, r * 2, r), 2)
                if t < 1.38:
                    pygame.draw.circle(surf, (98, 232, 255), (298 - cam_ox, 44 - cam_oy), 2)
                    pygame.draw.circle(surf, (98, 232, 255), (310 - cam_ox, 44 - cam_oy), 2)

        elif bid == "ringmaster":
            # Twin golden circus spotlights sweeping together onto ring center!
            p = _ease_out_cubic(min(1.0, t / 1.10))
            lx = int(120 + (304 - 120) * p) - cam_ox
            rx = int(488 + (304 - 488) * p) - cam_ox
            spot = pygame.Surface((92, 62), pygame.SRCALPHA)
            pygame.draw.ellipse(spot, (255, 224, 118, 68), spot.get_rect())
            surf.blit(spot, (lx - 46, 166 - 31 - cam_oy))
            surf.blit(spot, (rx - 46, 166 - 31 - cam_oy))

        elif bid == "boss_deadeye":
            # Classic Western tumbleweed rolling across center duel line
            tw_x = int(206 + t * 44) - cam_ox
            tw_y = int(172 + abs(math.sin(t * 6.5)) * -8) - cam_oy
            pygame.draw.circle(surf, (132, 92, 52), (tw_x, tw_y), 6)
            pygame.draw.circle(surf, (186, 138, 82), (tw_x - 1, tw_y - 1), 4, 1)
            # Deadeye crimson laser glint before card slams
            if 1.00 <= t <= 2.15:
                pygame.draw.line(surf, (255, 62, 62), (358 - cam_ox, 122 - cam_oy), (206 - cam_ox, 174 - cam_oy), 1)

        elif bid == "boss_conductor":
            # Ambient amber/cyan warning glow across platform edge before train enters
            if t < 1.85:
                strobe = (255, 198, 72, 46) if int(t * 8) % 2 == 0 else (98, 228, 255, 42)
                s = pygame.Surface((WORLD_W, 44), pygame.SRCALPHA)
                s.fill(strobe)
                surf.blit(s, (-cam_ox, 232 - cam_oy))
            # Express subway train stops cleanly on track pit (y=268..330) behind stepping boss!
            self._draw_subway_train(surf, cam_ox, cam_oy, front_doors=False)

    def draw_world_overlay(self, surf: pygame.Surface, cam_ox: int, cam_oy: int) -> None:
        if not self.active or self.spec is None:
            return
        world_ox, world_oy = cam_ox, cam_oy
        cam_ox -= _BOX
        cam_oy -= _BOY
        bid = self.spec.boss_id
        t = self.t

        if bid == "boss_conductor":
            # Sliding double steel doors & steam cloud over the doorway edge!
            self._draw_subway_train(surf, cam_ox, cam_oy, front_doors=True)
            if 1.86 <= t <= 2.85:
                sp = (t - 1.86) / 0.99
                alpha = int(165 * (1.0 - sp))
                cloud = pygame.Surface((96, 44), pygame.SRCALPHA)
                pygame.draw.ellipse(cloud, (218, 238, 248, alpha), (12, 8, 72, 28))
                pygame.draw.ellipse(cloud, (255, 255, 255, alpha // 2), (24, 12, 48, 20))
                surf.blit(cloud, (304 - 48 - cam_ox, 252 - int(sp * 18) - cam_oy))
            if 2.60 <= t <= 3.15:
                # Jagged electric cyan arc across center platform puddle (304, 198)
                pts = [(274, 198), (288, 191), (302, 204), (318, 192), (334, 200)]
                pygame.draw.lines(surf, (132, 244, 255), False, [(x - cam_ox, y - cam_oy) for x, y in pts], 2)

        elif bid == "boss_wendigo" and t < 2.65:
            # Diagonal swirling blizzard whiteout streaks
            fade = 1.0 if t < 2.0 else max(0.0, 1.0 - (t - 2.0) / 0.65)
            veil = pygame.Surface((VIRTUAL_W, PLAY_H), pygame.SRCALPHA)
            veil.fill((206, 234, 248, int(46 * fade)))
            for i in range(28):
                sx = int((i * 47 + t * 280) % (VIRTUAL_W + 40)) - 20
                sy = int((i * 31 + t * 140) % PLAY_H)
                pygame.draw.line(veil, (238, 248, 255, int(135 * fade)), (sx, sy), (sx - 18, sy + 7), 1)
            surf.blit(veil, (0, 0))

        elif bid == "boss_bonejaw" and t < 2.75:
            # Thickening drifting bayou mist veil
            fade = min(1.0, t / 0.65) if t < 2.15 else max(0.0, 1.0 - (t - 2.15) / 0.60)
            fog = pygame.Surface((VIRTUAL_W, PLAY_H), pygame.SRCALPHA)
            fog.fill((46, 68, 52, int(68 * fade)))
            surf.blit(fog, (0, 0))

        elif bid == "ringmaster" and t < 1.95:
            # Dim house lights around the twin spotlights
            fade = 1.0 if t < 1.45 else max(0.0, 1.0 - (t - 1.45) / 0.50)
            dim = pygame.Surface((VIRTUAL_W, PLAY_H), pygame.SRCALPHA)
            dim.fill((14, 10, 18, int(92 * fade)))
            surf.blit(dim, (0, 0))

        elif bid == "boss_specimen_zero" and t < 1.62:
            # Pulsing crimson/lime quarantine klaxon bar glow
            if int(t * 7) % 2 == 0:
                kl = pygame.Surface((VIRTUAL_W, PLAY_H), pygame.SRCALPHA)
                kl.fill((124, 238, 56, 26))
                surf.blit(kl, (0, 0))

        # Shared particle bursts (sparks, glass shards, rubble, splash, confetti)
        for s in self.sparks:
            alpha_k = s[4] / max(0.01, s[5])
            sz = 2 if alpha_k < 0.5 else 3
            pygame.draw.rect(surf, (int(s[6]), int(s[7]), int(s[8])), (int(s[0]) - world_ox, int(s[1]) - world_oy, sz, sz))

    def _draw_subway_train(self, surf: pygame.Surface, cam_ox: int, cam_oy: int, *, front_doors: bool) -> None:
        tx = int(self._conductor_train_x()) - cam_ox
        ty = 268 - cam_oy
        car_w, car_h = 304, 62
        door_cx = tx + 152  # Stops precisely at world x=304!
        door_open = _ease_out_cubic(max(0.0, (self.t - 1.86) / 0.36))
        win_col = (108, 232, 255) if self.t >= 1.92 else (244, 198, 96)

        if not front_doors:
            # Trailing dark rear car for epic scale + main center car body
            for ox in (-312, 0):
                cx = tx + ox
                pygame.draw.rect(surf, (32, 36, 44), (cx, ty + 6, car_w, car_h - 4))
                pygame.draw.rect(surf, (92, 102, 118), (cx, ty, car_w, car_h - 8))
                pygame.draw.rect(surf, (148, 158, 174), (cx, ty, car_w, 12))
                pygame.draw.rect(surf, (98, 228, 255) if self.t >= 1.92 else (232, 178, 54), (cx, ty + 18, car_w, 4))
                pygame.draw.rect(surf, OUTLINE, (cx, ty, car_w, car_h - 6), 2)
                for wx in (20, 68, 206, 252):
                    pygame.draw.rect(surf, win_col, (cx + wx, ty + 24, 34, 18))
                    pygame.draw.rect(surf, (44, 58, 72), (cx + wx, ty + 24, 34, 18), 2)
            # Headlight cones blasting right ahead of the nose!
            if self.t >= 0.62:
                beam = pygame.Surface((120, 56), pygame.SRCALPHA)
                pygame.draw.polygon(beam, (255, 240, 178, 86), [(0, 18), (120, 0), (120, 56), (0, 38)])
                surf.blit(beam, (tx + car_w, ty + 4))
            # Dark recessed interior cabin with overhead cyan strip light & vertical steel grab-pole
            pygame.draw.rect(surf, (16, 22, 32), (door_cx - 24, ty + 14, 48, 42))
            if self.t >= 1.88:
                pygame.draw.rect(surf, (98, 228, 255), (door_cx - 18, ty + 16, 36, 4))
                pygame.draw.rect(surf, (38, 68, 86), (door_cx - 20, ty + 20, 40, 28))
                pygame.draw.line(surf, (132, 152, 168), (door_cx, ty + 20), (door_cx, ty + 48), 2)
                pygame.draw.rect(surf, (98, 228, 255), (door_cx - 24, ty + 50, 48, 2))
        else:
            # Sliding steel double doors parting left & right!
            slide = int(door_open * 20)
            pygame.draw.rect(surf, (124, 134, 148), (door_cx - 24 - slide, ty + 14, 23, 40))
            pygame.draw.rect(surf, (124, 134, 148), (door_cx + 1 + slide, ty + 14, 23, 40))
            pygame.draw.rect(surf, OUTLINE, (door_cx - 24 - slide, ty + 14, 23, 40), 1)
            pygame.draw.rect(surf, OUTLINE, (door_cx + 1 + slide, ty + 14, 23, 40), 1)

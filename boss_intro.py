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
        anchor=(304.0, 248.0),
        final_pos=(304.0, 236.0),
        reveal_time=0.62,
        title_start=2.88,
        title_end=3.54,
        hitstop_at=2.68,
        sfx_cues=(
            (0.10, "train_bell", 0.82),
            (0.62, "train_pass", 0.78),
            (0.95, "train_brake", 0.88),
            (1.90, "steam", 0.72),
            (2.24, "stomp", 0.86),
            (2.66, "zap", 0.90),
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
        self.train_stop_x: float = 304.0  # Rear tail-light bumper stops dead-center at local x=304!
        self._train_spr: pygame.Surface | None = None
        self._train_spr_loaded: bool = False
        # Dynamic target resolved from the live arena (used by Specimen Zero's real vat breakout)
        self._resolved_anchor: tuple[float, float] = (0.0, 0.0)
        self._resolved_final_pos: tuple[float, float] = (0.0, 0.0)
        self._vat_mode: str = "boss_arena"
        self._vat_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._pod_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._adj_pod_rect: pygame.Rect | None = None

    def _resolve_arena_targets(self, spec: BossIntroSpec, arena=None) -> None:
        self._resolved_anchor = spec.anchor
        self._resolved_final_pos = spec.final_pos
        self._vat_mode = "boss_arena"
        self._vat_rect = pygame.Rect(0, 0, 0, 0)
        self._pod_rect = pygame.Rect(0, 0, 0, 0)
        self._adj_pod_rect = None
        if spec.boss_id != "boss_specimen_zero":
            return

        # Case A: Real Bio-Lab blueprint arena (bg_biolab.png) — central 4-pod containment vat
        recs = getattr(arena, "placement_records", ()) if arena is not None else ()
        tank_rec = next((r for r in recs if getattr(r, "prop_type", "") == "containment_tank"), None)
        if tank_rec is not None:
            self._vat_mode = "blueprint"
            self._vat_rect = pygame.Rect(tank_rec.x, tank_rec.y, tank_rec.w, tank_rec.h)
            cx = tank_rec.x + 1
            cy = tank_rec.y + 1
            # Pod 1 (second from left): closest pod to room center & clear open floor below
            tx1 = cx + 14 + 1 * 42
            tx2 = cx + 14 + 2 * 42
            self._pod_rect = pygame.Rect(tx1, cy + 17, 32, 63)
            self._adj_pod_rect = pygame.Rect(tx2, cy + 17, 32, 63)
            pod_cx = float(self._pod_rect.centerx)
            self._resolved_anchor = (pod_cx, float(cy + 62))
            self._resolved_final_pos = (pod_cx, float(tank_rec.y + tank_rec.h + 29))
            return

        # Case B: Dedicated boss_arena.py chamber — top-right already-placed pedestal tank
        self._vat_mode = "boss_arena"
        self._vat_rect = pygame.Rect(344 + _BOX, 114 + _BOY, 26, 24)
        self._pod_rect = pygame.Rect(348 + _BOX, 116 + _BOY, 18, 14)
        self._adj_pod_rect = pygame.Rect(240 + _BOX, 116 + _BOY, 18, 14)
        self._resolved_anchor = (304.0 + _BOX, 148.0 + _BOY)
        self._resolved_final_pos = (float(self._vat_rect.centerx), float(self._vat_rect.bottom + 24))

    def start(
        self,
        spec: BossIntroSpec,
        boss_entity,
        secondary_entity=None,
        player_pos: tuple[float, float] = (196.0, 178.0),
        arena=None,
    ) -> None:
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
        self._resolve_arena_targets(spec, arena)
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
            primary.x, primary.y = self._resolved_final_pos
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
        ax, ay = self._resolved_anchor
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

    def _draw_broken_specimen_vat(self, dec: pygame.Surface) -> None:
        """Bakes a persistent wrecked-pod design directly onto the existing Bio-Lab containment vat."""
        pod = self._pod_rect
        vat = self._vat_rect
        if pod.w <= 0 or vat.w <= 0:
            return
        px, py, pw, ph = pod.x, pod.y, pod.w, pod.h

        if self._vat_mode == "blueprint":
            # 1. Dark drained chamber cavity replacing the bright green liquid inside Pod 1
            pygame.draw.rect(dec, (10, 18, 19, 255), (px, py, pw, ph))
            pygame.draw.rect(dec, (18, 30, 31, 255), (px + 2, py + 2, pw - 4, ph - 4))
            # Interior shadow back wall, recessed steel riser pipe & empty floor grate
            pygame.draw.rect(dec, (24, 38, 40, 255), (px + 6, py + 4, pw - 12, ph - 12))
            pygame.draw.rect(dec, (34, 48, 52, 255), (px + 13, py + 3, 5, ph - 12))
            pygame.draw.line(dec, (52, 72, 76, 255), (px + 14, py + 3), (px + 14, py + ph - 10), 1)
            for gy in range(py + ph - 14, py + ph - 5, 3):
                pygame.draw.line(dec, (40, 56, 58, 255), (px + 3, gy), (px + pw - 4, gy), 1)
            # Subtle ambient green spill from neighboring intact Pods 0 & 2 catching inner side walls
            pygame.draw.rect(dec, (38, 98, 62, 145), (px + 1, py + 6, 2, ph - 14))
            pygame.draw.rect(dec, (38, 98, 62, 145), (px + pw - 3, py + 6, 2, ph - 14))
            # Shallow residual toxic lime sludge pooling at the bottom sill inside the pod
            pygame.draw.rect(dec, (36, 134, 52, 255), (px + 2, py + ph - 8, pw - 4, 6))
            pygame.draw.line(dec, (124, 238, 86, 255), (px + 3, py + ph - 8), (px + pw - 4, py + ph - 8), 1)
            pygame.draw.line(dec, (196, 255, 162, 220), (px + 7, py + ph - 7), (px + 16, py + ph - 7), 1)

            # 2. Jagged broken glass teeth clinging to all four edges of the shattered window frame
            top_teeth = [
                [(px, py), (px + 11, py), (px + 8, py + 11), (px + 5, py + 6), (px + 2, py + 15), (px, py + 12)],
                [(px + 14, py), (px + pw, py), (px + pw, py + 14), (px + pw - 5, py + 9), (px + pw - 9, py + 13), (px + pw - 13, py + 4)],
            ]
            side_teeth = [
                [(px, py + 22), (px + 6, py + 26), (px + 2, py + 31), (px + 7, py + 37), (px, py + 42)],
                [(px + pw, py + 19), (px + pw - 6, py + 24), (px + pw - 3, py + 32), (px + pw - 8, py + 38), (px + pw, py + 45)],
            ]
            bot_teeth = [
                [(px, py + ph), (px, py + ph - 14), (px + 6, py + ph - 9), (px + 10, py + ph - 15), (px + 14, py + ph - 5), (px + 17, py + ph)],
                [(px + 18, py + ph), (px + 22, py + ph - 10), (px + 26, py + ph - 6), (px + pw, py + ph - 16), (px + pw, py + ph)],
            ]
            for poly in top_teeth + side_teeth + bot_teeth:
                pygame.draw.polygon(dec, (96, 178, 168, 235), poly)
                pygame.draw.polygon(dec, (214, 255, 246, 255), poly, 1)
            # Re-crisp dark outer frame seam so the pod stays structurally intact
            pygame.draw.rect(dec, (*OUTLINE, 255), (px - 1, py - 1, pw + 2, ph + 2), 1)
            # Slight bent/scuffed steel lip directly below the blown-out glass
            lip_y = py + ph + 1
            pygame.draw.rect(dec, (34, 42, 48, 255), (px + 3, lip_y, pw - 6, 4))
            pygame.draw.line(dec, (18, 24, 28, 255), (px + 5, lip_y + 1), (px + pw - 6, lip_y + 3), 1)
            pygame.draw.line(dec, (132, 164, 168, 210), (px + 4, lip_y), (px + 12, lip_y), 1)

            # 3. Dripping green bio-ooze cascading down the front bevel across the hazard stripe onto the floor
            for ox, drop_h, w_drip in ((4, 21, 3), (10, 29, 4), (17, 24, 3), (24, 18, 3)):
                dx = px + ox
                pygame.draw.rect(dec, (48, 148, 44, 235), (dx, py + ph - 1, w_drip, drop_h))
                pygame.draw.rect(dec, (118, 236, 76, 240), (dx + 1, py + ph, max(1, w_drip - 2), max(4, drop_h - 3)))
                pygame.draw.rect(dec, (192, 255, 148, 220), (dx + 1, py + ph + drop_h - 3, 1, 2))
            # Multi-lobe acid spill pooling on open floor right in front of the broken pod
            sx, sy = px + pw // 2, vat.bottom + 14
            pygame.draw.ellipse(dec, (36, 98, 34, 195), (sx - 28, sy - 11, 56, 24))
            pygame.draw.ellipse(dec, (68, 182, 48, 215), (sx - 22, sy - 8, 44, 18))
            pygame.draw.ellipse(dec, (136, 244, 82, 210), (sx - 14, sy - 5, 28, 10))
            pygame.draw.ellipse(dec, (198, 255, 152, 190), (sx - 8, sy - 3, 12, 4))
            # Irregular side lobes so it reads organically (not a smooth oval)
            pygame.draw.ellipse(dec, (62, 168, 46, 200), (sx + 16, sy - 3, 16, 10))
            pygame.draw.ellipse(dec, (62, 168, 46, 200), (sx - 30, sy + 1, 14, 9))
            pygame.draw.ellipse(dec, (118, 236, 76, 200), (sx + 28, sy + 7, 6, 4))

            # 4. Scattered pale-cyan jagged glass shards resting on the lip, hazard stripe & floor tiles
            shards = (
                (px + 2, vat.bottom + 4, 5, 3), (px + 14, vat.bottom + 6, 6, 3),
                (px + 25, vat.bottom + 3, 4, 4), (sx - 24, sy + 9, 5, 3),
                (sx - 10, sy + 15, 6, 3), (sx + 6, sy + 14, 4, 3),
                (sx + 20, sy + 11, 6, 4), (sx + 32, sy + 2, 4, 3),
                (sx - 31, sy - 5, 4, 3), (sx + 1, sy - 2, 5, 2),
                (sx - 14, vat.bottom + 10, 4, 3), (sx + 24, vat.bottom + 18, 3, 3),
            )
            for shx, shy, shw, shh in shards:
                pts = [(shx, shy + shh), (shx + shw // 2, shy), (shx + shw, shy + shh - 1)]
                pygame.draw.polygon(dec, (142, 224, 214, 240), pts)
                pygame.draw.line(dec, (238, 255, 250, 255), pts[0], pts[1], 1)

            # 5. Subtle hairline stress crack & small leak on adjacent Pod 2 (leaves Pods 0, 2, 3 intact & lit!)
            if self._adj_pod_rect is not None:
                ap = self._adj_pod_rect
                c1 = (ap.x + 2, ap.y + 18)
                c2 = (ap.x + 11, ap.y + 24)
                c3 = (ap.x + 16, ap.y + 34)
                c4 = (ap.x + 8, ap.y + 39)
                pygame.draw.lines(dec, (230, 255, 248, 225), False, [c1, c2, c3], 1)
                pygame.draw.line(dec, (230, 255, 248, 190), c2, c4, 1)
                pygame.draw.rect(dec, (112, 232, 82, 195), (ap.x + 2, ap.bottom - 1, 2, 8))
            return

        # Dedicated boss_arena.py pedestal tank (scaled down cleanly to 18x14 glass window)
        pygame.draw.rect(dec, (12, 20, 22, 255), (px, py, pw, ph))
        pygame.draw.rect(dec, (24, 38, 40, 255), (px + 2, py + 2, pw - 4, ph - 4))
        pygame.draw.rect(dec, (48, 152, 54, 255), (px + 2, py + ph - 4, pw - 4, 3))
        # Jagged cyan-white broken glass teeth
        pygame.draw.polygon(dec, (196, 250, 240, 255), [(px, py), (px + 6, py), (px + 3, py + 6), (px, py + 5)])
        pygame.draw.polygon(dec, (196, 250, 240, 255), [(px + pw, py), (px + pw - 5, py), (px + pw - 2, py + 5), (px + pw, py + 7)])
        pygame.draw.polygon(dec, (196, 250, 240, 255), [(px, py + ph), (px + 5, py + ph), (px + 2, py + ph - 5)])
        pygame.draw.polygon(dec, (196, 250, 240, 255), [(px + pw, py + ph), (px + pw - 6, py + ph), (px + pw - 2, py + ph - 4)])
        # Dripping ooze down front pedestal + irregular floor spill + shards
        pygame.draw.rect(dec, (88, 214, 62, 235), (px + 4, py + ph, 3, 12))
        pygame.draw.rect(dec, (124, 238, 76, 235), (px + 10, py + ph, 3, 15))
        sx, sy = vat.centerx, vat.bottom + 8
        pygame.draw.ellipse(dec, (42, 112, 38, 190), (sx - 18, sy - 7, 36, 16))
        pygame.draw.ellipse(dec, (112, 232, 68, 215), (sx - 13, sy - 5, 26, 11))
        pygame.draw.ellipse(dec, (186, 255, 138, 195), (sx - 7, sy - 3, 12, 5))
        for shx, shy in ((sx - 15, sy + 6), (sx - 2, sy + 8), (sx + 11, sy + 5), (sx + 16, sy - 2)):
            pygame.draw.polygon(dec, (188, 246, 238, 245), [(shx, shy + 3), (shx + 2, shy), (shx + 4, shy + 2)])
        if self._adj_pod_rect is not None:
            ap = self._adj_pod_rect
            pygame.draw.line(dec, (226, 255, 246, 210), (ap.x + 2, ap.y + 3), (ap.x + 9, ap.y + 9), 1)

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
            self._draw_broken_specimen_vat(dec)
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
            fx_z, fy_z = self._resolved_final_pos
            start_y = float(self._pod_rect.bottom + 4) if self._pod_rect.h > 0 else fy_z - 36.0
            p = _ease_out_cubic(max(0.0, (t - 1.60) / 0.45))
            arc = math.sin(p * math.pi) * 10.0
            primary.x = fx_z
            primary.y = start_y + (fy_z - start_y) * p - arc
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
            # Ride in clinging visibly to the BACK (LEFT rear tail-light bumper!) of the speeding 3-car train!
            tx = self._conductor_train_x()
            if t < 1.88:
                jolt = math.sin(t * 28.0) * (1.8 if t < 1.72 else 0.3)
                primary.x = _BOX + tx - 10.0
                primary.y = _BOY + 286.0 + jolt
            elif t < 2.24:
                # Tension crouch clinging to stopped rear bumper before leaping up onto platform!
                primary.x = _BOX + self.train_stop_x - 10.0
                primary.y = _BOY + 288.0
            else:
                # High parabolic vault off the back bumper right over the yellow tactile safety edge!
                p = _ease_out_cubic(min(1.0, (t - 2.24) / 0.44))
                arc = math.sin(p * math.pi) * 34.0
                primary.x = _BOX + (self.train_stop_x - 10.0) + (fx_l - (self.train_stop_x - 10.0)) * p
                primary.y = _BOY + 288.0 + (fy_l - 288.0) * p - arc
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
                bcx = (self._pod_rect.centerx - _BOX) if self._pod_rect.w > 0 else 304
                bcy = (self._pod_rect.centery - _BOY) if self._pod_rect.h > 0 else 126
                self._spawn_burst(bcx, bcy, 34, 148, (164, 248, 224), 0.65)
                self._spawn_burst(bcx, bcy + 8, 22, 106, (124, 238, 56), 0.58)
                self._spawn_burst(bcx, bcy + 10, 12, 82, (238, 255, 248), 0.42)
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
        if spec.boss_id == "boss_conductor" and 0.62 <= self.t <= 1.84:
            tx = self._conductor_train_x()
            if self.rng.random() < 0.85:
                # Sparks blasting off rear & mid steel bogies as the 3-car train screeches to a halt!
                for ox in (18, 184, 214, 378):
                    self._spawn_burst(tx + ox, 314, 1, 92, (255, 198, 76), 0.25)
            # Crackling cyan slipstream arcs trailing off the clinging Conductor!
            if self.rng.random() < 0.60:
                self._spawn_burst(tx - 12, 282, 1, 68, (112, 238, 255), 0.24)

        # Update boss animations/positions
        primary = self.boss_refs[0] if self.boss_refs else None
        self._apply_boss_pose(primary, self.secondary_ref)
        if primary is not None:
            primary.anim_time += dt * 4.5
            if spec.boss_id == "boss_conductor" and self.t < 2.24:
                primary.facing_left = False
                primary.facing_angle = 0.0
            else:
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
                primary.x, primary.y = self._resolved_final_pos if spec.boss_id == "boss_specimen_zero" else spec.final_pos
            if self.secondary_ref is not None and spec.secondary_final_pos is not None:
                self.secondary_ref.x, self.secondary_ref.y = spec.secondary_final_pos
            game.audio.set_ambient_volume(0.36)
            self.active = False
            return True
        return False

    def _conductor_train_x(self) -> float:
        p = max(0.0, min(1.0, (self.t - 0.62) / 1.26))
        return -340.0 + (self.train_stop_x + 340.0) * _ease_out_quart(p)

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
            # Animate awakening, pressure bubbles & cracking directly on the REAL placed vat pod!
            if t < 1.62 and self._pod_rect.w > 0:
                wx_off = cam_ox + _BOX
                wy_off = cam_oy + _BOY
                rx = self._pod_rect.x - wx_off
                ry = self._pod_rect.y - wy_off
                rw = self._pod_rect.w
                rh = self._pod_rect.h
                cx_p = rx + rw // 2
                cy_p = ry + rh // 2

                # Soft pulsing lime/cyan glow halo framing the pressurized pod
                pulse = 0.5 + 0.5 * math.sin(t * (9.0 if t < 0.95 else 18.0))
                pad = 9 if self._vat_mode == "blueprint" else 4
                stroke = 4 if self._vat_mode == "blueprint" else 2
                glow = pygame.Surface((rw + pad * 2, rh + pad * 2), pygame.SRCALPHA)
                pygame.draw.rect(glow, (124, 248, 86, int(36 + 52 * pulse)), glow.get_rect(), stroke)
                surf.blit(glow, (rx - pad, ry - pad))

                # Red quarantine lock strobe above the breached pod on blueprint vat
                if self._vat_mode == "blueprint":
                    bar_y = self._vat_rect.y + 6 - wy_off
                    bar_col = (255, 62, 54) if int(t * 10) % 2 == 0 else (255, 198, 72)
                    pygame.draw.rect(surf, bar_col, (rx + 4, bar_y, rw - 8, 3))

                # Frantic rising bubbles inside the existing green liquid
                bub_count = 7 if self._vat_mode == "blueprint" else 4
                for bi in range(bub_count):
                    speed = 26.0 + bi * 7.0 + (22.0 if t > 0.95 else 0.0)
                    bx = rx + 5 + ((bi * 9 + int(math.sin(t * 6 + bi) * 3)) % max(4, rw - 10))
                    by = ry + rh - 5 - int((t * speed + bi * 11) % max(6, rh - 10))
                    pygame.draw.rect(surf, (226, 255, 224), (bx, by, 2, 2))

                # Dark shadowy mutant silhouette + three glowing eyes/pustules pressed against the glass
                if t >= 0.85:
                    if self._vat_mode == "blueprint":
                        sil = pygame.Surface((rw - 4, rh - 10), pygame.SRCALPHA)
                        sil.fill((0, 0, 0, 0))
                        sa = int(min(185, (t - 0.85) * 260))
                        # Hunched mutant shoulders, head crown & pressed fists against the glass
                        pygame.draw.ellipse(sil, (16, 48, 28, sa), (1, 14, rw - 6, rh - 22))
                        pygame.draw.circle(sil, (14, 42, 24, sa), ((rw - 4) // 2, 16), 9)
                        pygame.draw.rect(sil, (18, 52, 30, sa), (2, 22, 6, 16))
                        pygame.draw.rect(sil, (18, 52, 30, sa), (rw - 12, 20, 6, 18))
                        surf.blit(sil, (rx + 2, ry + 5))
                        eye_pts = ((-7, -4), (0, -9), (7, -3))
                        er = 3
                    else:
                        eye_pts = ((-4, -1), (0, -3), (4, -1))
                        er = 2
                    jitter = 1 if (t > 1.25 and int(t * 28) % 2 == 0) else 0
                    for ox, oy in eye_pts:
                        pygame.draw.circle(surf, (255, 242, 118), (cx_p + ox + jitter, cy_p + oy), er)
                        pygame.draw.circle(surf, (255, 86, 48), (cx_p + ox + jitter, cy_p + oy), max(1, er - 1))

                # Progressive spiderweb glass cracks spreading directly across the real pod face
                if t >= 1.05:
                    if self._vat_mode == "blueprint":
                        pygame.draw.lines(surf, (226, 255, 246), False, [(cx_p, cy_p), (rx + 4, ry + 14), (rx + 1, ry + 8)], 1)
                        pygame.draw.lines(surf, (226, 255, 246), False, [(cx_p, cy_p), (rx + rw - 4, ry + 18), (rx + rw - 1, ry + 10)], 1)
                    else:
                        pygame.draw.line(surf, (226, 255, 246), (rx + 2, ry + 2), (rx + rw - 2, ry + rh - 2), 1)
                if t >= 1.28:
                    if self._vat_mode == "blueprint":
                        pygame.draw.lines(surf, (238, 255, 250), False, [(cx_p, cy_p), (rx + 5, ry + rh - 16), (rx + 2, ry + rh - 6)], 2)
                        pygame.draw.lines(surf, (238, 255, 250), False, [(cx_p, cy_p), (rx + rw - 5, ry + rh - 14), (rx + rw - 1, ry + rh - 4)], 2)
                        pygame.draw.line(surf, (214, 255, 242), (rx + 4, cy_p - 4), (rx + rw - 4, cy_p + 6), 1)
                    else:
                        pygame.draw.line(surf, (238, 255, 250), (rx + rw - 2, ry + 2), (rx + 2, ry + rh - 2), 1)
                if t >= 1.44 and self._adj_pod_rect is not None:
                    ap = self._adj_pod_rect
                    arx, ary = ap.x - wx_off, ap.y - wy_off
                    pygame.draw.line(surf, (226, 255, 246), (arx + 2, ary + 18), (arx + 11, ary + 24), 1)

                # Highlighted glass edge shimmer as pressure peaks right before shatter
                edge_col = (232, 255, 246) if t >= 1.32 else (172, 244, 232)
                pygame.draw.rect(surf, edge_col, (rx, ry, rw, rh), 1)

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
            # Ambient amber/cyan warning glow along the yellow tactile platform edge before train enters
            if t < 1.85:
                strobe = (255, 198, 72, 68) if int(t * 8) % 2 == 0 else (98, 228, 255, 52)
                s = pygame.Surface((WORLD_W, 14), pygame.SRCALPHA)
                s.fill(strobe)
                surf.blit(s, (-cam_ox, 258 - cam_oy))
            # Detailed 3-car commuter train screeching right along the real boss-arena track (y=264 local)!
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
            # Cyan arc charge clinging to rear bumper during tension pause & slam lightning arc on landing!
            tx = self._conductor_train_x() - cam_ox
            if 1.86 <= t <= 2.30:
                sp = (t - 1.86) / 0.44
                alpha = int(155 * (1.0 - sp * 0.5))
                cloud = pygame.Surface((56, 36), pygame.SRCALPHA)
                pygame.draw.ellipse(cloud, (168, 238, 255, alpha), (4, 6, 48, 24))
                surf.blit(cloud, (int(tx) - 28, 272 - cam_oy))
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
        if front_doors:
            return
        if not self._train_spr_loaded:
            self._train_spr_loaded = True
            from pathlib import Path
            tp = Path(__file__).resolve().parent / "assets" / "biomes" / "subway_train_top.png"
            if tp.exists():
                img = pygame.image.load(str(tp))
                try:
                    img = img.convert_alpha()
                except pygame.error:
                    pass
                self._train_spr = img
        tx = int(self._conductor_train_x()) - cam_ox
        ty = 264 - cam_oy
        if self._train_spr is not None:
            # Blit our real 3-car commuter train sprite right along the steel track!
            surf.blit(self._train_spr, (tx - 6, ty))
            # Subtle rear red brake pulse illuminating the clinging boss!
            if int(self.t * 10) % 2 == 0:
                gl = pygame.Surface((48, 34), pygame.SRCALPHA)
                pygame.draw.ellipse(gl, (255, 58, 52, 72), gl.get_rect())
                surf.blit(gl, (tx - 24, ty + 18))
            return
        # Minimal fallback if sprite missing
        pygame.draw.rect(surf, (196, 204, 214), (tx, ty + 4, 600, 44))
        pygame.draw.rect(surf, (196, 52, 54), (tx, ty + 38, 600, 10))
        pygame.draw.rect(surf, OUTLINE, (tx, ty + 4, 600, 44), 2)

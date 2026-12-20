"""Wave queue planning and safe entity spawn placement."""

from __future__ import annotations

import math
import random

import pygame

from biomes import Arena, biome_for_wave, build_wave_queue
from settings import BIOMES, BiomeSpec, ENEMY_SPECS, WORLD_H, WORLD_W


class WaveSpawner:
    """Coordinates biome rotation, wave queues, and safe player-distant spawn points."""

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.queue: list[str] = []
        self.timer: float = 0.0

    def biome_for(self, wave_num: int, start_biome_idx: int) -> BiomeSpec:
        return biome_for_wave(wave_num, start_biome_idx)

    def start_wave(self, biome_id: str, wave_num: int) -> None:
        self.queue = build_wave_queue(biome_id, wave_num, self.rng)
        self.timer = 0.35

    def remaining(self) -> int:
        return len(self.queue)

    def next_enemy_kind(self) -> str | None:
        if not self.queue:
            return None
        return self.queue.pop(0)

    def pick_spawn_point(
        self,
        arena: Arena,
        kind: str,
        player_x: float,
        player_y: float,
        min_dist: float = 95.0,
    ) -> tuple[float, float]:
        """Selects a valid spawn coordinate outside immediate player danger radius."""
        pts = arena.spawn_points
        if not pts:
            return WORLD_W * 0.5, WORLD_H * 0.5

        far_pts = [p for p in pts if math.hypot(p[0] - player_x, p[1] - player_y) >= min_dist]
        candidates = far_pts if far_pts else pts

        # In Dead Bayou, aquatic creatures prefer emerging right from swamp water edges.
        if arena.biome.id == "bayou" and kind in ("drowned", "gator", "moccasin", "boss_bonejaw"):
            water_pts = [p for p in candidates if arena.is_in_water(p[0], p[1])]
            if water_pts:
                candidates = water_pts

        spec = ENEMY_SPECS.get(kind)
        rad = spec.radius if spec is not None else 6.0
        bx, by = self.rng.choice(candidates)
        ox = self.rng.uniform(-6.0, 6.0)
        oy = self.rng.uniform(-6.0, 6.0)
        x = max(rad + 4.0, min(WORLD_W - rad - 4.0, bx + ox))
        y = max(rad + 4.0, min(WORLD_H - rad - 4.0, by + oy))
        return x, y


def all_biome_ids() -> list[str]:
    return [b.id for b in BIOMES]

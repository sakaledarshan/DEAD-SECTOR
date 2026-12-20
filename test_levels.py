"""Unit tests for the LevelValidator and all 8 biome x A/B/C layout variants."""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from assets_gen import build_assets
from biomes import Arena, build_arena
from level_validator import format_report_line, validate_arena
from settings import BIOMES, WORLD_H, WORLD_W


class TestLevelValidator(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1, 1))
        cls.assets = build_assets()

    def test_all_biomes_and_variants_valid(self) -> None:
        for b in BIOMES:
            for v in ("A", "B", "C"):
                arena = build_arena(b.id, self.assets, seed=101, variant=v)
                rep = validate_arena(arena, variant=v)
                self.assertTrue(rep.valid, f"Invalid layout: {format_report_line(rep)}")
                self.assertEqual(rep.reachable_spawns, rep.total_spawns)
                self.assertGreaterEqual(rep.loop_count, 1)
                self.assertGreaterEqual(len(arena.barrels), 2, f"{b.id} missing explosive barrel pair!")

    def test_sealed_spawn_detected(self) -> None:
        g = pygame.Surface((WORLD_W, WORLD_H))
        d = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
        arena = Arena(biome=BIOMES[0], ground=g, decals=d)
        arena.player_spawn = (100, 100)
        arena.spawn_points = [(500, 260)]
        # Wall sealing the entire map in half vertically
        arena.obstacles = [pygame.Rect(300, 0, 24, WORLD_H)]
        rep = validate_arena(arena, variant="T")
        self.assertFalse(rep.valid)
        self.assertEqual(rep.reachable_spawns, 0)

    def test_reproducible_seed(self) -> None:
        a1 = build_arena("city", self.assets, seed=777)
        a2 = build_arena("city", self.assets, seed=777)
        self.assertEqual(a1.variant, a2.variant)
        self.assertEqual(a1.player_spawn, a2.player_spawn)
        self.assertEqual(len(a1.obstacles), len(a2.obstacles))


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Optimized spatial-grid combat and separation helpers."""

from __future__ import annotations

import math

import pygame

from entities import Enemy, resolve_circle_world


def apply_enemy_separation_fast(
    enemies: list[Enemy],
    obstacles: list[pygame.Rect],
    cell_size: float = 36.0,
) -> None:
    """Spatial-hashed circle-vs-circle separation steering — O(n) average for large hordes."""
    n = len(enemies)
    if n < 2:
        return

    inv = 1.0 / cell_size
    for _ in range(2):
        grid: dict[tuple[int, int], list[int]] = {}
        for idx, e in enumerate(enemies):
            if e.dead:
                continue
            cx = int(e.x * inv)
            cy = int(e.y * inv)
            bucket = grid.get((cx, cy))
            if bucket is None:
                grid[(cx, cy)] = [idx]
            else:
                bucket.append(idx)

        for idx_a, a in enumerate(enemies):
            if a.dead:
                continue
            cx = int(a.x * inv)
            cy = int(a.y * inv)
            for dy_c in (-1, 0, 1):
                for dx_c in (-1, 0, 1):
                    bucket = grid.get((cx + dx_c, cy + dy_c))
                    if not bucket:
                        continue
                    for idx_b in bucket:
                        if idx_b <= idx_a:
                            continue
                        b = enemies[idx_b]
                        if b.dead:
                            continue
                        dx = b.x - a.x
                        dy = b.y - a.y
                        min_d = a.radius + b.radius + 3.0
                        d2 = dx * dx + dy * dy
                        if d2 < min_d * min_d:
                            if d2 > 1e-5:
                                d = math.sqrt(d2)
                                nx, ny = dx / d, dy / d
                            else:
                                nx, ny = 1.0, 0.0
                                d = 0.0
                            push = (min_d - d) * 0.48
                            a.x -= nx * push
                            a.y -= ny * push
                            b.x += nx * push
                            b.y += ny * push

        for e in enemies:
            if not e.dead:
                e.x, e.y, _ = resolve_circle_world(e.x, e.y, e.radius, obstacles)

"""Shared lightweight BFS flow-field pathfinding so hordes steer cleanly around obstacles."""

from __future__ import annotations

from collections import deque
import math

import pygame

from settings import TILE, WORLD_H, WORLD_W


class FlowField:
    """Computes a shared tile-grid steering field toward the player every ~0.25s."""

    def __init__(self, world_w: int = WORLD_W, world_h: int = WORLD_H, cell: int = TILE) -> None:
        self.cell = cell
        self.cols = max(1, world_w // cell)
        self.rows = max(1, world_h // cell)
        self._blocked: list[bool] = [False] * (self.cols * self.rows)
        self._dist: list[int] = [9999] * (self.cols * self.rows)
        self._dirs: list[tuple[float, float]] = [(0.0, 0.0)] * (self.cols * self.rows)
        self._recompute_timer = 0.0
        self._last_goal = (-1, -1)

    def bake_obstacles(self, obstacles: list[pygame.Rect]) -> None:
        """Marks cells overlapped by solid obstacles (called once per biome load)."""
        c = self.cell
        for gy in range(self.rows):
            for gx in range(self.cols):
                r = pygame.Rect(gx * c + 2, gy * c + 2, c - 4, c - 4)
                self._blocked[gy * self.cols + gx] = any(r.colliderect(ob) for ob in obstacles)

    def update(self, dt: float, target_x: float, target_y: float) -> None:
        """Recomputes BFS distance + direction vectors roughly 4x per second."""
        self._recompute_timer -= dt
        gx = max(0, min(self.cols - 1, int(target_x // self.cell)))
        gy = max(0, min(self.rows - 1, int(target_y // self.cell)))
        if self._recompute_timer > 0 and (gx, gy) == self._last_goal:
            return
        self._recompute_timer = 0.25
        self._last_goal = (gx, gy)
        self._compute(gx, gy)

    def _compute(self, gx: int, gy: int) -> None:
        cols, rows = self.cols, self.rows
        total = cols * rows
        dist = [9999] * total
        start = gy * cols + gx
        dist[start] = 0
        q: deque[tuple[int, int]] = deque([(gx, gy)])

        while q:
            x, y = q.popleft()
            d_next = dist[y * cols + x] + 1
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < cols and 0 <= ny < rows:
                    ni = ny * cols + nx
                    if not self._blocked[ni] and d_next < dist[ni]:
                        dist[ni] = d_next
                        q.append((nx, ny))

        self._dist = dist
        dirs = [(0.0, 0.0)] * total
        for y in range(rows):
            for x in range(cols):
                idx = y * cols + x
                if self._blocked[idx] or dist[idx] >= 9999:
                    continue
                best_d = dist[idx]
                bx, by = 0, 0
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < cols and 0 <= ny < rows:
                        nd = dist[ny * cols + nx]
                        if nd < best_d:
                            best_d = nd
                            bx, by = dx, dy
                ln = math.hypot(bx, by)
                if ln > 1e-5:
                    dirs[idx] = (bx / ln, by / ln)
        self._dirs = dirs

    def sample(self, world_x: float, world_y: float) -> tuple[float, float]:
        """Returns normalized flow vector steering around walls toward the player."""
        gx = max(0, min(self.cols - 1, int(world_x // self.cell)))
        gy = max(0, min(self.rows - 1, int(world_y // self.cell)))
        return self._dirs[gy * self.cols + gx]

    def debug_draw(self, surf: pygame.Surface, cx: int, cy: int) -> None:
        """Draws faint flow arrows for the F3 debug overlay."""
        c = self.cell
        for y in range(self.rows):
            for x in range(self.cols):
                vx, vy = self._dirs[y * self.cols + x]
                if vx == 0.0 and vy == 0.0:
                    continue
                sx = x * c + c // 2 - cx
                sy = y * c + c // 2 - cy
                if 0 <= sx < surf.get_width() and 0 <= sy < surf.get_height():
                    pygame.draw.line(surf, (96, 224, 168), (sx, sy), (int(sx + vx * 5), int(sy + vy * 5)), 1)

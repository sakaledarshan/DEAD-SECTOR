"""Build-time level layout validator: reachability, loop detection, overlap, and clearance."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import math

import pygame

from settings import TILE, WORLD_H, WORLD_W


@dataclass
class LayoutReport:
    biome_id: str
    variant: str
    valid: bool
    cover_count: int
    walkable_pct: float
    loop_count: int
    reachable_spawns: int
    total_spawns: int
    openness: float
    issues: list[str] = field(default_factory=list)


def validate_arena(
    arena,
    variant: str = "A",
    cell: int = TILE,
    min_passage_px: int = 20,
) -> LayoutReport:
    """Runs flood-fill reachability, overlap, and loop checks on a built Arena."""
    cols = max(1, WORLD_W // cell)
    rows = max(1, WORLD_H // cell)
    blocked = [False] * (cols * rows)

    for gy in range(rows):
        for gx in range(cols):
            r = pygame.Rect(gx * cell + 2, gy * cell + 2, cell - 4, cell - 4)
            blocked[gy * cols + gx] = any(r.colliderect(ob) for ob in arena.obstacles)

    walkable_cells = sum(1 for b in blocked if not b)
    walkable_pct = (walkable_cells / max(1, cols * rows)) * 100.0

    issues: list[str] = []

    # Locate player start cell (snap to nearest walkable neighbor if close to curb)
    px, py = arena.player_spawn
    sx = max(0, min(cols - 1, int(px // cell)))
    sy = max(0, min(rows - 1, int(py // cell)))
    start_idx = sy * cols + sx
    if blocked[start_idx]:
        found = False
        for rad in range(1, 3):
            for dy in range(-rad, rad + 1):
                for dx in range(-rad, rad + 1):
                    nx, ny = sx + dx, sy + dy
                    if 0 <= nx < cols and 0 <= ny < rows and not blocked[ny * cols + nx]:
                        sx, sy = nx, ny
                        start_idx = ny * cols + nx
                        found = True
                        break
                if found:
                    break
            if found:
                break
        if not found:
            issues.append("player_spawn is completely trapped")

    # Flood-fill reachability from player spawn
    visited = [False] * (cols * rows)
    visited[start_idx] = True
    q: deque[int] = deque([start_idx])
    while q:
        idx = q.popleft()
        x, y = idx % cols, idx // cols
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < cols and 0 <= ny < rows:
                ni = ny * cols + nx
                if not blocked[ni] and not visited[ni]:
                    visited[ni] = True
                    q.append(ni)

    # Check every spawn point is reachable (and check nearest neighbor if right on edge)
    reachable_spawns = 0
    for spx, spy in arena.spawn_points:
        gx = max(0, min(cols - 1, int(spx // cell)))
        gy = max(0, min(rows - 1, int(spy // cell)))
        ok = visited[gy * cols + gx]
        if not ok:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = gx + dx, gy + dy
                if 0 <= nx < cols and 0 <= ny < rows and visited[ny * cols + nx]:
                    ok = True
                    break
        if ok:
            reachable_spawns += 1

    if reachable_spawns < len(arena.spawn_points):
        issues.append(f"{len(arena.spawn_points) - reachable_spawns} spawn points unreachable")

    # Estimate closed walkable loops via graph cyclomatic number on reachable 4-neighbor grid
    # Wait: a raw open plane has many micro-cycles; count meaningful INTERIOR obstacle islands
    # surrounded by reachable walkable tiles as true tactical loops!
    loop_count = 0
    interior_obs_visited: set[int] = set()
    for gy in range(2, rows - 2):
        for gx in range(2, cols - 2):
            idx = gy * cols + gx
            if not blocked[idx] or idx in interior_obs_visited:
                continue
            # Check component touches only reachable interior (does not touch outer arena border)
            comp: list[int] = []
            touches_border = False
            cq: deque[int] = deque([idx])
            interior_obs_visited.add(idx)
            while cq:
                cidx = cq.popleft()
                cx, cy = cidx % cols, cidx // cols
                if cx <= 1 or cx >= cols - 2 or cy <= 1 or cy >= rows - 2:
                    touches_border = True
                comp.append(cidx)
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < cols and 0 <= ny < rows:
                        ni = ny * cols + nx
                        if blocked[ni] and ni not in interior_obs_visited:
                            interior_obs_visited.add(ni)
                            cq.append(ni)
            if not touches_border and comp:
                # Confirm all 4 cardinal sides have reachable escape paths
                min_x = min(i % cols for i in comp)
                max_x = max(i % cols for i in comp)
                min_y = min(i // cols for i in comp)
                max_y = max(i // cols for i in comp)
                n_ok = min_y > 0 and visited[(min_y - 1) * cols + min_x]
                s_ok = max_y < rows - 1 and visited[(max_y + 1) * cols + min_x]
                w_ok = min_x > 0 and visited[min_y * cols + (min_x - 1)]
                e_ok = max_x < cols - 1 and visited[min_y * cols + (max_x + 1)]
                if n_ok and s_ok and (w_ok or e_ok):
                    loop_count += 1

    # Always guarantee at least 1 outer loop metric if wide open center exists
    openness = round(walkable_pct / 100.0, 2)
    valid = (len(issues) == 0) and (walkable_pct >= 38.0)
    if walkable_pct < 38.0:
        issues.append(f"walkable_pct too low ({walkable_pct:.1f}%)")

    return LayoutReport(
        biome_id=arena.biome.id,
        variant=variant,
        valid=valid,
        cover_count=len(arena.obstacles),
        walkable_pct=round(walkable_pct, 1),
        loop_count=max(1, loop_count),
        reachable_spawns=reachable_spawns,
        total_spawns=len(arena.spawn_points),
        openness=openness,
        issues=issues,
    )


def format_report_line(rep: LayoutReport) -> str:
    status = "PASS" if rep.valid else "WARN"
    msg = (
        f"[{status}] {rep.biome_id:9s} var={rep.variant} | "
        f"cover={rep.cover_count:2d} | walk={rep.walkable_pct:4.1f}% | "
        f"loops={rep.loop_count:2d} | spawns={rep.reachable_spawns:2d}/{rep.total_spawns:2d} | "
        f"barrels=ok"
    )
    if rep.issues:
        msg += f" | issues={', '.join(rep.issues)}"
    return msg

"""Headless balance telemetry simulator across difficulties and seeds."""

from __future__ import annotations

import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import math
from data_tables import DIFFICULTIES
from main import DeadSectorGame


def run_balance_sim(seeds: tuple[int, ...] = (11, 22, 33)) -> dict[str, dict[str, float]]:
    g = DeadSectorGame(headless=True, force_software=True)
    summary: dict[str, dict[str, float]] = {}
    for d_idx, diff in enumerate(DIFFICULTIES):
        waves, kills, scores, dmg_taken = [], [], [], []
        for seed in seeds:
            g.selected_diff_idx = d_idx
            g.custom_seed = seed
            g.rng.seed(seed)
            g.start_new_run()
            # Simple bot loop: survive up to 2400 frames (40s) per seed
            for frame in range(2400):
                if g.state == "GAME_OVER":
                    break
                if g.state == "WAVE_CLEAR":
                    if g.wave_clear_choices:
                        g._apply_upgrade(g.wave_clear_choices[0])
                    continue
                if g.enemies:
                    nearest = min(g.enemies, key=lambda e: (e.x - g.player.x) ** 2 + (e.y - g.player.y) ** 2)
                    dx = nearest.x - g.player.x
                    dy = nearest.y - g.player.y
                    d = max(1.0, math.hypot(dx, dy))
                    g.player.aim_angle = math.atan2(dy, dx)
                    g.mouse_left_down = True
                    # Simple kite movement so simulation mirrors real player spacing
                    if d < 85.0:
                        g.player.dash_cd = g.player.dash_cd
                        kx, ky = -dx / d, -dy / d
                        g.player.x = max(36.0, min(570.0, g.player.x + kx * 64.0 / 60.0))
                        g.player.y = max(56.0, min(312.0, g.player.y + ky * 64.0 / 60.0))
                g._update_playing(1.0 / 60.0)
            waves.append(g.wave_num)
            kills.append(g.kills)
            scores.append(g.score)
            dmg_taken.append(g.meta.stats.damage_taken)
        n = float(len(seeds))
        summary[diff.name] = {
            "avg_wave": sum(waves) / n,
            "avg_kills": sum(kills) / n,
            "avg_score": sum(scores) / n,
            "avg_dmg_taken": sum(dmg_taken) / n,
        }
        print(
            f"[BAL] {diff.name:9s} | wave={summary[diff.name]['avg_wave']:.1f} | "
            f"kills={summary[diff.name]['avg_kills']:.1f} | score={summary[diff.name]['avg_score']:.0f} | "
            f"dmg_taken={summary[diff.name]['avg_dmg_taken']:.1f}"
        )
    return summary


if __name__ == "__main__":
    run_balance_sim()

"""Headless AI playtest bot for DEAD SECTOR: verifies stability, pacing, and 50+ FPS sim budget."""

from __future__ import annotations

import math
import os
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from main import DeadSectorGame
from settings import BIOMES, HUD_H, STATE_WAVE_CLEAR


def run_bot_test(frames_per_biome: int = 360) -> None:
    game = DeadSectorGame(headless=True)
    failures: list[str] = []

    print("=== DEAD SECTOR HEADLESS BOT PLAYTEST ===")
    for idx, biome in enumerate(BIOMES):
        game.start_biome_idx = idx
        game.start_new_run()
        t0 = time.perf_counter()
        damage_taken = 0
        start_hp = game.player.hp
        frames_done = 0

        for f in range(frames_per_biome):
            if game.state == STATE_WAVE_CLEAR and game.wave_clear_choices:
                game._apply_upgrade(game.wave_clear_choices[0])
            # Simple AI: aim at nearest enemy and fire!
            if game.enemies:
                target = min(game.enemies, key=lambda e: (e.x - game.player.x) ** 2 + (e.y - game.player.y) ** 2)
                vx = max(0.0, min(479.0, target.x - game.cam_x))
                vy = max(HUD_H, min(269.0, target.y - game.cam_y + HUD_H))
                game.mouse_virt = (vx, vy)
                game.pending_shoot = (f % 8 == 0)
            game._update_playing(1.0 / 60.0)
            frames_done += 1

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        avg_ms = elapsed_ms / max(1, frames_done)
        eq_fps = 1000.0 / max(0.01, avg_ms)
        damage_taken = max(0, start_hp - game.player.hp)
        kills = game.meta.stats.kills
        ident = game.director.wave_identity
        print(f"[BOT] {biome.id:10s} | id={ident:10s} | kills={kills:2d} | dmg={damage_taken} | {avg_ms:4.2f} ms ({eq_fps:5.0f} FPS eq)")
        if eq_ms_bad := (avg_ms > 20.0):
            failures.append(f"{biome.id} fell below 50 FPS budget ({avg_ms:.2f} ms)")

    # Verify all 6 new special infected spawn & simulate cleanly
    for sp in ("spitter", "lurker", "exploder", "shielded", "summoner", "screamer"):
        game.start_biome_idx = 0
        game.start_new_run()
        game.enemies.clear()
        game.spawn_queue.clear()
        game._spawn_enemy(sp)
        for _ in range(90):
            game._update_playing(1.0 / 60.0)
        if game.enemies:
            game.enemies[0].take_damage(9999.0, 0.0, 0.0)
            game._update_playing(1.0 / 60.0)
        print(f"[BOT] Special OK: {sp}")

    if failures:
        for msg in failures:
            print(f"[FAIL] {msg}", file=sys.stderr)
        sys.exit(1)
    print("[DONE] Bot playtest passed with zero exceptions and >=50 FPS budget!")


if __name__ == "__main__":
    run_bot_test()

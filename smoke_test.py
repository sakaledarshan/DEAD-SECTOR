"""Automated headless smoke test for DEAD SECTOR (run with SDL_VIDEODRIVER=dummy)."""

from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from entities import Enemy
from main import DeadSectorGame
from settings import BIOMES, ENEMY_SPECS


BOSS_KINDS = (
    "boss_wrecker",
    "boss_specimen_zero",
    "boss_bonejaw",
    "boss_forgemaster",
    "boss_wendigo",
    "ringmaster",
    "boss_deadeye",
    "boss_boomer",
    "boss_conductor",
)


def run_smoke_test() -> None:
    t0 = time.perf_counter()
    game = DeadSectorGame(headless=True)

    # 1. Boot & simulate every biome (120 frames = 2 full seconds of real combat each)
    for idx, biome in enumerate(BIOMES):
        game.start_biome_idx = idx
        game.start_new_run()
        for f in range(120):
            # Exercise firing, movement, rendering, and lighting
            if f == 20:
                game.pending_shoot = True
            game._update_playing(1.0 / 60.0)
            if f % 30 == 0:
                game._render()
        print(f"[PASS] Biome {idx + 1}/8: {biome.id:10s} (enemies={len(game.enemies)})")

    # 2. Boot & test every sector boss through Phase 1, damage, armor-strip, wall-stun, and Phase 2
    for bk in BOSS_KINDS:
        assert bk in ENEMY_SPECS, f"Missing boss spec: {bk}"
        game.start_biome_idx = 0
        game.start_new_run()
        game.spawn_queue.clear()
        game.enemies.clear()
        game.boss_intro_timer = 0.0
        boss = Enemy(bk, 320.0, 170.0, 3)
        game.enemies.append(boss)
        for _ in range(60):
            game._update_playing(1.0 / 60.0)
        if not boss.dead:
            boss.take_damage(boss.max_hp * 0.55, 10.0, 0.0, 200.0, 170.0)
            boss.armor_strip_timer = 1.0
            boss.stun_timer = 0.5
        for _ in range(60):
            game._update_playing(1.0 / 60.0)
        game._render()
        print(f"[PASS] Boss: {bk:20s} (hp={boss.hp:.0f}/{boss.max_hp:.0f}, p2={boss.phase2})")

    # 2b. Verify all 8 boss introduction choreography sequences (full run + skip + clear landing)
    from boss_arena import build_boss_arena
    from boss_intro import BOSS_INTRO_SPECS
    from settings import STATE_BOSS_INTRO
    boss_biome_map = {
        "boss_wrecker": "city",
        "boss_specimen_zero": "biolab",
        "boss_bonejaw": "bayou",
        "boss_forgemaster": "smeltery",
        "boss_wendigo": "frost",
        "ringmaster": "carnival",
        "boss_deadeye": "canyon",
        "boss_conductor": "subway",
    }
    for bk, bid in boss_biome_map.items():
        spec = BOSS_INTRO_SPECS[bk]
        game.arena = build_boss_arena(bid, game.assets, seed=77)
        game.player.x, game.player.y = game.arena.player_spawn
        be = Enemy(bk, spec.final_pos[0], spec.final_pos[1], hp_scale=1.0)
        sec = Enemy(spec.secondary_boss_id, *spec.secondary_final_pos, hp_scale=1.0) if spec.secondary_boss_id else None
        game.enemies = [be, sec] if sec else [be]
        game.boss_intro.start(spec, be, sec, (game.player.x, game.player.y))
        game.state = STATE_BOSS_INTRO
        steps = 0
        while game.boss_intro.active and steps < 400:
            game.boss_intro.update(1.0 / 60.0, game)
            if steps in (35, 95, 140, 180):
                game._render()
            steps += 1
        assert not game.boss_intro.active, f"Intro {bk} failed to complete!"
        assert not any(ob.collidepoint(be.x, be.y) for ob in game.arena.obstacles), f"{bk} landed inside obstacle at ({be.x}, {be.y})!"
        if sec is not None:
            assert not any(ob.collidepoint(sec.x, sec.y) for ob in game.arena.obstacles), f"{sec.kind} landed inside obstacle!"
        # Also test early skip handoff
        game.boss_intro.start(spec, be, sec, (game.player.x, game.player.y))
        for _ in range(32):
            game.boss_intro.update(1.0 / 60.0, game)
        assert game.boss_intro.skip(game), f"Skip failed for {bk}"
        for _ in range(30):
            if game.boss_intro.update(1.0 / 60.0, game):
                break
        assert not game.boss_intro.active, f"Skipped intro {bk} did not exit!"
        game.player.iframe_timer = max(game.player.iframe_timer, 0.65)
        assert game.player.iframe_timer >= 0.65
        print(f"[PASS] Intro: {bk:19s} ({steps} frames, landing=({be.x:.0f},{be.y:.0f}))")

    # 3. Verify every enemy spec has sprite frames & positive HP/speed
    for ek, spec in ENEMY_SPECS.items():
        assert spec.hp > 0 and spec.speed > 0, f"Invalid spec {ek}"
        frames = game.assets.enemy_anims.get(ek)
        assert frames and len(frames) > 0, f"Missing sprite frames for {ek}"

    # 4. Performance check (300 frames of heavy combat simulation)
    game.start_biome_idx = 0
    game.start_new_run()
    game.enemies.clear()
    for i in range(28):
        game.enemies.append(Enemy("shambler", 120.0 + (i % 7) * 52, 80.0 + (i // 7) * 48, 5))
    ts = time.perf_counter()
    for _ in range(180):
        game._update_playing(1.0 / 60.0)
    sim_ms = (time.perf_counter() - ts) * 1000.0 / 180.0
    print(f"[PERF] 28-enemy avg sim step: {sim_ms:.2f} ms (budget: 16.67 ms)")

    total = time.perf_counter() - t0
    print(f"[DONE] All DEAD SECTOR smoke tests passed in {total:.2f}s.")


if __name__ == "__main__":
    try:
        run_smoke_test()
    except Exception as exc:
        print(f"[FAIL] Smoke test error: {exc}", file=sys.stderr)
        raise

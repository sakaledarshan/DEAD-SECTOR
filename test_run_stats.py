"""Automated verification for Run Summary stats, damage accounting, kills & NEW BEST flag."""

from __future__ import annotations

import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import math
from entities import Enemy
from main import DeadSectorGame
from perks import PERK_BY_ID


def test_run_stats_accounting() -> None:
    g = DeadSectorGame(headless=True, force_software=True)
    # 1. Start with high best score -> lower run score must NOT trigger NEW BEST!
    g.high_score = 50000
    g.save.high_score = 50000
    g.start_new_run()
    g.rng.seed(42)
    g.player.x, g.player.y = 120.0, 220.0
    g.enemies = [Enemy("shambler", 168.0, 220.0, 1.0)]
    g.spawn_queue.clear()

    # Fire until shambler dies
    for _ in range(90):
        if not g.enemies:
            break
        e = g.enemies[0]
        g.player.aim_angle = math.atan2(e.y - g.player.y, e.x - g.player.x)
        g._fire_weapon()
        g._update_playing(1.0 / 60.0)

    assert g.meta.stats.damage_dealt > 0, "damage_dealt must be > 0 after hitting an enemy"
    assert g.meta.stats.kills == g.kills and g.kills >= 1, "RunStats kills must match game.kills"

    # Armor-blocked hit must count as 0 DMG TAKEN
    g._apply_perk_choice(PERK_BY_ID["armor_plate"])
    dt0 = g.meta.stats.damage_taken
    hp0 = g.player.hp
    g.player.iframe_timer = 0.0
    g._hurt_player(1)
    assert g.player.hp == hp0 and g.meta.stats.damage_taken == dt0, "Armor block counted as damage taken!"

    # Real unblocked hit increments DMG TAKEN matching HP lost
    g.player.armor = 0
    g.player.iframe_timer = 0.0
    hp_before = g.player.hp
    g._hurt_player(2)
    hp_lost = hp_before - g.player.hp
    assert hp_lost == 2 and g.meta.stats.damage_taken == dt0 + hp_lost, "DMG TAKEN must match HP lost"

    # Explosion damage must add to damage_dealt
    d_before = g.meta.stats.damage_dealt
    e_exp = Enemy("shambler", 260.0, 260.0, 1.0)
    g.enemies = [e_exp]
    g._explode(260.0, 260.0, 48.0, 90.0, 100.0)
    assert g.meta.stats.damage_dealt > d_before, "Explosion damage not added to damage_dealt!"

    # Lower score than 50000 -> new_best MUST be False
    g._emit_run_end_once()
    assert g.new_best is False, f"NEW BEST incorrectly True for score {g.score} vs 50000"

    # 2. Score strictly greater than previous best -> new_best MUST be True!
    g.high_score = 100
    g.save.high_score = 100
    g.start_new_run()
    g.score = 500
    g._emit_run_end_once()
    assert g.new_best is True, "NEW BEST should be True when score strictly beats previous best"

    print("[PASS] test_run_stats_accounting passed (DMG dealt, DMG taken, armor=0, explosions, kills, NEW BEST)")


if __name__ == "__main__":
    test_run_stats_accounting()

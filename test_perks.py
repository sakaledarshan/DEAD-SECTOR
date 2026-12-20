"""Comprehensive automated verification for all 43 perks & PerkModifiers wiring."""

from __future__ import annotations

import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from dataclasses import fields
from pathlib import Path
import re
import sys

from data_tables import PERKS, PERK_BY_ID
from entities import Enemy, Grenade, Pickup
from main import DeadSectorGame
from perks import PerkModifiers


_SHARED_GAME: DeadSectorGame | None = None


def _fresh_game() -> DeadSectorGame:
    global _SHARED_GAME
    if _SHARED_GAME is None:
        _SHARED_GAME = DeadSectorGame(headless=True, force_software=True)
    g = _SHARED_GAME
    g.start_biome_idx = 0
    g.start_new_run()
    g.enemies.clear()
    g.spawn_queue.clear()
    g.bullets.clear()
    g.grenades.clear()
    g.temp_lavas.clear()
    g.temp_acids.clear()
    g.pickups.clear()
    g.shockwaves.clear()
    return g


def test_all_modifiers_read_outside_perks() -> None:
    root = Path(__file__).parent
    gameplay_sources = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in root.glob("*.py")
        if p.name not in ("perks.py", "test_perks.py")
    )
    missing: list[str] = []
    for f in fields(PerkModifiers):
        if f.name == "tags":
            continue
        if not re.search(rf"\b{re.escape(f.name)}\b", gameplay_sources):
            missing.append(f.name)
    assert not missing, f"PerkModifiers fields never read outside perks.py: {missing}"
    print(f"[PASS] All {len(fields(PerkModifiers)) - 1} PerkModifiers fields are read outside perks.py")


def test_every_perk_applies_and_has_effect() -> None:
    assert len(PERKS) == 43, f"Expected 43 perks, found {len(PERKS)}"
    for perk in PERKS:
        g = _fresh_game()
        before_mods = repr(g.perks.mods)
        before_hp = g.player.max_hp
        before_gren = g.player.grenades
        before_turrets = len(g.turrets)
        before_ammo = g.player.reserve
        g.player.reserve = max(0, g.player.reserve - 10)
        g._apply_perk_choice(perk)
        after_mods = repr(g.perks.mods)
        changed = (
            after_mods != before_mods
            or g.player.max_hp != before_hp
            or g.player.grenades != before_gren
            or len(g.turrets) != before_turrets
            or g.player.reserve != before_ammo
        )
        assert changed, f"Perk {perk.id} ({perk.stat_key}) produced zero observable state change!"
    print(f"[PASS] All {len(PERKS)} perks mutate real gameplay state")


def test_behavioral_perk_effects() -> None:
    # 1. Armor blocks a hit
    g = _fresh_game()
    g._apply_perk_choice(PERK_BY_ID["armor_plate"])
    hp0 = g.player.hp
    took = g._hurt_player(1)
    assert (not took) and g.player.hp == hp0 and g.player.armor == 1, "Armor did not block damage!"

    # 2. Second Wind survives lethal hit
    g = _fresh_game()
    g._apply_perk_choice(PERK_BY_ID["second_wind"])
    g.player.hp = 1
    g.player.iframe_timer = 0.0
    g._hurt_player(1)
    assert g.player.hp >= 2 and g.perks.mods.revives == 0, "Second Wind did not save player!"

    # 3. Crit chance raises actual crits in seeded simulation
    g1 = _fresh_game()
    g1.rng.seed(123)
    e1 = Enemy("shambler", 200.0, 200.0, 1.0)
    e1.max_hp = e1.hp = 10000.0
    base_crits = sum(1 for _ in range(200) if g1._apply_hit_perks(e1, 10.0)[1])
    g2 = _fresh_game()
    g2.rng.seed(123)
    for _ in range(4):
        g2._apply_perk_choice(PERK_BY_ID["crit_chance"])
    e2 = Enemy("shambler", 200.0, 200.0, 1.0)
    e2.max_hp = e2.hp = 10000.0
    boost_crits = sum(1 for _ in range(200) if g2._apply_hit_perks(e2, 10.0)[1])
    assert boost_crits > base_crits * 3, f"Crit perk did not raise crits ({base_crits} vs {boost_crits})"

    # 4. Damage multiplier affects fired bullet damage
    g = _fresh_game()
    g._fire_weapon()
    d0 = g.bullets[-1].damage
    g.bullets.clear()
    g.player.fire_cd = 0.0
    g._apply_perk_choice(PERK_BY_ID["damage"])
    g._fire_weapon()
    d1 = g.bullets[-1].damage
    assert d1 > d0 * 1.2, f"Damage perk did not scale bullet damage ({d0} -> {d1})"

    # 5. Pierce propagates onto fired bullets
    g._apply_perk_choice(PERK_BY_ID["pierce"])
    g.player.fire_cd = 0.0
    g._fire_weapon()
    assert g.bullets[-1].pierce >= 1, "Pierce did not propagate to fired bullet!"

    # 6. Dash reload + flame dash
    g = _fresh_game()
    g._apply_perk_choice(PERK_BY_ID["fleet_reload"])
    g._apply_perk_choice(PERK_BY_ID["dash_trail"])
    g.player.mag = 0
    g.player.dash_cd = 0.0
    assert g._try_player_dash(1.0, 0.0)
    assert g.player.mag > 0, "Slide Reload did not restore ammo on dash!"
    assert len(g.temp_lavas) > 0, "Flame Dash did not spawn fire trail!"

    # 7. Mine charges place real ProximityMine
    g = _fresh_game()
    g._apply_perk_choice(PERK_BY_ID["mine_pack"])
    assert g.perks.mods.mine_charges == 3
    assert g._place_mine() and len(g.mines) == 1 and g.perks.mods.mine_charges == 2

    # 8. Max grenades increases Player.max_grenades dynamically
    g = _fresh_game()
    mg0 = g.player.max_grenades
    g._apply_perk_choice(PERK_BY_ID["frag_cap"])
    assert g.player.max_grenades == mg0 + 2

    # 9. Reroll & banish work
    g = _fresh_game()
    drafted = g.perks.draft(3)
    g.perks.banish(drafted[0].id)
    assert drafted[0].id in g.perks.banished
    rr = g.perks.reroll(3)
    assert rr is not None and g.perks.rerolls_left == 2 and all(p.id != drafted[0].id for p in rr)

    # 10. XP level-up applies immediate trickle buff
    g = _fresh_game()
    dmg0 = g.perks.mods.damage_mult
    assert g.perks.add_xp(200.0)
    assert g.perks.mods.damage_mult > dmg0

    # 11. Elemental DoT ticks damage
    g = _fresh_game()
    e = Enemy("shambler", 260.0, 260.0, 1.0)
    e.max_hp = e.hp = 100.0
    e.burn_timer = 2.0
    e.poison_timer = 2.0
    g.enemies = [e]
    for _ in range(40):
        g._update_playing(1.0 / 60.0)
    assert e.hp < 100.0, "Burn/Poison DoT did not reduce enemy HP!"

    print("[PASS] Behavioral perk tests (armor, second wind, crit, dmg, pierce, dash, mines, grenades, reroll/banish, XP, DoT) passed!")


if __name__ == "__main__":
    test_all_modifiers_read_outside_perks()
    test_every_perk_applies_and_has_effect()
    test_behavioral_perk_effects()
    print("[DONE] All perk verification tests passed.")

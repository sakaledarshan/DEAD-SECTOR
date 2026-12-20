# DEAD SECTOR — Systems Upgrade Changelog

## Phase 1 — Extensibility Foundation
- Added `event_bus.py` (`EventBus`) with decoupled events (`enemy_killed`, `player_hit`, `wave_started`, `wave_cleared`, `perk_taken`, `weapon_fired`, `hit_landed`, `barrel_exploded`, `boss_killed`, `cash_earned`, `xp_level_up`, `achievement_unlocked`, `run_ended`).
- Added `save_system.py` (`SaveData`, `UserSettings`) with atomic versioned JSON persistence (`save_data.json`), automatic migration from legacy `highscore.json`, and safe recovery if corrupted.
- Added `data_tables.py` centralizing 8 extra weapons (12 total), rarity tiers, weapon evolutions, 6 new special infected, 43 perks across 6 categories, 4 survivors, 4 difficulty modes, 12 achievements, and deterministic daily seed generation.

## Phase 2 — Adaptive AI Director
- Added `director.py` (`AIDirector`) tracking intensity from player HP, recent damage, kill rate, time since last hit, and alive enemy count.
- Cycles `BUILD -> PEAK -> RELAX` pacing within every wave.
- Assigns distinct wave identities (`STANDARD`, `RUSH`, `TANK`, `AMBUSH`, `SWARM`, `ELITE HUNT`) surfaced in wave banners and the F3 debug overlay.
- Enforces safe off-camera/distant spawn selection, per-type caps for specials, and endless post-Wave 24 scaling.

## Phase 3 — Pathfinding & Special Infected
- Added `flow_field.py` (`FlowField`), a shared BFS tile-grid flow field recomputed every 0.25s around arena obstacles.
- Added 6 new special infected with unique silhouettes and AI behaviors: `spitter`, `lurker`, `exploder` (on-death blast), `shielded` (frontal armor), `summoner` (revives/summons shamblers), and `screamer` (calls extra horde).
- Added elemental status timer fields (`burn_timer`, `freeze_timer`, `poison_timer`, `shock_timer`) on `Enemy`.

## Phase 4 & 5 — Arsenal, 43 Perks, Synergies, XP & Deployables
- Added `perks.py` (`PerkManager`, `PerkModifiers`) with rarity-weighted drafting (no duplicates), synergy tag tracking (`INFERNO BLAST`, `ARC CRIT`, `CRYO SHATTER`, `PLAGUE SPREAD`, `BLITZ`), reroll/banish support, cash rewards, and mid-wave XP level-ups.
- Added `deployables.py` (`AutoTurret`, `ProximityMine`, `DecoyBeacon`) wired to gameplay and perk drops.
- Wired Wave Clear perk drafting directly into `PerkManager` (43 perks replacing the flat 5-perk pool).

## Phase 6 — Meta-Progression & Achievements
- Added `meta.py` (`MetaProgressTracker`, `RunStats`) subscribed to `EventBus`, earning persistent **Scrap** every run (even defeat!), tracking run accuracy/kills/bosses/combo, and unlocking 12 achievements with Scrap payouts.

## Phase 7 & 8 — Debug Overlay, Bot Playtest & Balance Docs
- Added `debug_overlay.py` toggled with `F3` (FPS, level, Scrap, director identity/phase/intensity, entity counts, active synergies, and flow-field vector arrows).
- Added `bot_test.py` headless AI playtest bot verifying all 8 biomes, 6 special infected, and 50+ FPS simulation budget.
- Generated `docs/balance.md` documenting all weapons, specials, perks, survivors, difficulties, and achievements.


## Phases 0–6 Upgrade Summary (2026-12-20)
- **Phase 0 (Setup):** Initialized git repository with per-phase commits, added `requirements.txt`, `README.md`, `run_game.sh`, `.gitignore`, moved Blender/Godot/Blockbench tools into `tools/`, and removed legacy `highscore.json` write path while keeping load-time migration.
- **Phase 1 (Perks):** Wired all 43 perks and all 42 `PerkModifiers` fields into gameplay (`_fire_weapon`, `_swing_melee`, bullet hit + `pierce`, elemental DoT/procs, armor, `second_wind`, `thorns`, `hazard_resist`, `flame_dash`, `dash_reload`, `cluster_nade`, `pyro_boom`, `plague_spread`, `leech_kills`, `magnet_mult`, `luck_mult`, `barrel_bonus`, `max_grenades`, mines `[E]`, turrets `[T]`, decoys). Added reroll (`R`) and banish (`B`) on the perk screen plus `test_perks.py`.
- **Phase 2 (Events, Meta & Economy):** Emitted `EV_WEAPON_FIRED`, `EV_HIT_LANDED`, `EV_BARREL_EXPLODED`, `source="barrel"`, and `EV_RUN_ENDED` on every exit path (guarded once). Fixed `boss_flawless` reset at boss start. Added `screens.py` with tabbed **Meta Hub**, between-wave **Supply Shop** (`4`–`7`), and two-column **Run Summary** with `NEW BEST!`. Applied `loot_luck` and `xp_gain`.
- **Phase 3 (Content & Options):** Activated all 12 weapons (`EXTRA_WEAPONS`) with 4-slot loadout, weapon crate drops, auto-evolutions (`WEAPON_EVOLUTIONS`), procedural weapon/UI SFX, Master/SFX/Music audio scaling, difficulty/survivor/daily-run selectors on the Title Screen, Victory Screen at Wave 24 (`CONTINUE ENDLESS`), and Options Screen (`master_volume`, `sfx_volume`, `music_volume`, `screen_shake_pct`, `damage_numbers`, `colorblind_mode`, `crt_scanlines`).
- **Phase 4 (Balance):** Added partial wave-clear heal (`25%` max HP, `+1` before boss waves), `AIDirector.drop_luck_bonus` + low-HP medkit weighting, Wave 3 boss `0.85x` HP softening, `BOSS INCOMING` warning at Wave 2 clear, skill-based wave bonuses, `balance_sim.py`, and regenerated `docs/balance.md`.
- **Phase 5 (Visuals & Audio):** Added procedural 14×14 perk category icons, rarity glows, armor shield pips, XP progress strip, off-screen boss edge chevrons, elemental enemy tinting, low-HP heartbeat SFX, Wave 1 tutorial hint, `damage_numbers` filtering, and `%`/`$`/`?`/`*` 3×5 bitmap font glyphs.
- **Phase 6 (Code Health):** Verified `sys.platform == "win32"` guard in `input_handler.py`, removed shadowed duplicate `summon_minion`/`scream_horde`/`fire` branches in `main.py` (restoring Ringmaster Phase 2's boomerang!), and verified all test suites + benchmark.

# DEAD SECTOR — Balance Reference

## Weapons (12 Total)

| ID | Name | Damage | Pellets | Fire Rate | Mag | Reload | Bullet Speed |
|---|---|---:|---:|---:|---:|---:|---:|
| `pistol` | PISTOL | 24.0 | 1 | 4.8/s | 12 | 0.85s | 360 |
| `shotgun` | SHOTGUN | 21.0 | 6 | 1.4/s | 6 | 1.45s | 310 |
| `rifle` | ASSAULT RIFLE | 17.0 | 1 | 9.5/s | 24 | 1.20s | 395 |
| `bat` | SPIKED BAT | 46.0 | 1 | 2.4/s | 1 | 0.00s | 0 |
| `smg` | SMG | 12.0 | 1 | 13.5/s | 32 | 1.05s | 360 |
| `revolver` | REVOLVER | 52.0 | 1 | 2.5/s | 6 | 1.15s | 440 |
| `double_barrel` | DOUBLE-BARREL | 24.0 | 9 | 1.8/s | 2 | 1.25s | 300 |
| `crossbow` | CROSSBOW | 68.0 | 1 | 1.6/s | 5 | 1.35s | 420 |
| `flamethrower` | FLAMETHROWER | 11.0 | 1 | 14.0/s | 40 | 1.80s | 205 |
| `minigun` | MINIGUN | 13.5 | 1 | 18.0/s | 80 | 2.40s | 390 |
| `railgun` | RAILGUN | 145.0 | 1 | 0.9/s | 4 | 1.75s | 640 |
| `arc_gun` | ARC GUN | 28.0 | 1 | 4.2/s | 14 | 1.35s | 420 |

## Special Infected (6 New)

| ID | HP | Speed | Radius | Damage | Score | Traits |
|---|---:|---:|---:|---:|---:|---|
| `spitter` | 58 | 36 | 6.0 | 1 | 220 | acid_immune |
| `lurker` | 52 | 74 | 5.5 | 1 | 240 | - |
| `exploder` | 46 | 50 | 7.0 | 2 | 250 | acid_immune |
| `shielded` | 110 | 32 | 7.5 | 1 | 260 | armor_front |
| `summoner` | 84 | 26 | 6.5 | 1 | 310 | - |
| `screamer` | 42 | 42 | 5.5 | 1 | 230 | - |

## Perks (43 Total)

| ID | Title | Category | Rarity | Tags | Stat | Value | Max Stacks |
|---|---|---|---|---|---|---:|---:|
| `hp_up` | +2 MAX HP | DEFENSE | COMMON | HP | `max_hp` | +2 | 6 |
| `damage` | +25% DAMAGE | OFFENSE | COMMON | DMG | `damage_mult` | +0.25 | 6 |
| `crit_chance` | +12% CRIT | OFFENSE | UNCOMMON | CRIT, DMG | `crit_chance` | +0.12 | 5 |
| `crit_dmg` | +40% CRIT DMG | OFFENSE | RARE | CRIT | `crit_mult` | +0.4 | 4 |
| `fire_rate` | +18% FIRE RATE | OFFENSE | UNCOMMON | SPEED, DMG | `fire_rate_mult` | +0.18 | 5 |
| `pierce` | +1 PIERCE | OFFENSE | RARE | CRIT | `pierce` | +1 | 3 |
| `knockback` | +35% KNOCKBACK | OFFENSE | COMMON | DMG | `knockback_mult` | +0.35 | 4 |
| `melee_cleave` | +35% MELEE DMG | OFFENSE | UNCOMMON | MELEE | `melee_mult` | +0.35 | 4 |
| `boss_slayer` | +30% BOSS DMG | OFFENSE | RARE | DMG, CRIT | `boss_mult` | +0.3 | 4 |
| `executioner` | +40% LOW-HP DMG | OFFENSE | EPIC | CRIT, DMG | `exec_mult` | +0.4 | 2 |
| `armor_plate` | +2 ARMOR | DEFENSE | UNCOMMON | HP, ARMOR | `armor` | +2 | 5 |
| `regen_kill` | VAMPIRIC | DEFENSE | RARE | LEECH, HP | `leech_kills` | +1 | 3 |
| `thorns` | THORNS | DEFENSE | UNCOMMON | ARMOR | `thorns` | +25 | 4 |
| `iframe_up` | +0.35s I-FRAMES | DEFENSE | COMMON | SPEED | `iframe_bonus` | +0.35 | 3 |
| `haz_resist` | HAZARD SUIT | DEFENSE | UNCOMMON | ARMOR | `hazard_resist` | +0.5 | 2 |
| `second_wind` | SECOND WIND | DEFENSE | EPIC | HP | `revives` | +1 | 2 |
| `supply` | FULL SUPPLY | UTILITY | COMMON | EXPLOSIVE | `supply` | +1 | 9 |
| `speed` | +15% SPEED | MOBILITY | COMMON | SPEED | `speed_mult` | +0.15 | 5 |
| `reload` | +20% RELOAD | MOBILITY | COMMON | SPEED | `reload_mult` | +0.2 | 5 |
| `dash_cd` | -25% DASH CD | MOBILITY | UNCOMMON | SPEED | `dash_cd_mult` | +0.25 | 3 |
| `dash_trail` | FLAME DASH | MOBILITY | RARE | FIRE, SPEED | `flame_dash` | +1 | 2 |
| `fleet_reload` | SLIDE RELOAD | MOBILITY | RARE | SPEED | `dash_reload` | +1 | 1 |
| `ghost_step` | PHANTOM STEP | MOBILITY | UNCOMMON | SPEED | `dash_iframe` | +0.12 | 3 |
| `blast_rad` | +28% BLAST RAD | EXPLOSIVE | UNCOMMON | EXPLOSIVE | `blast_mult` | +0.28 | 4 |
| `blast_dmg` | +35% BLAST DMG | EXPLOSIVE | UNCOMMON | EXPLOSIVE | `blast_dmg_mult` | +0.35 | 4 |
| `frag_cap` | +2 MAX GRENADES | EXPLOSIVE | COMMON | EXPLOSIVE | `max_grenades` | +2 | 3 |
| `pyro_boom` | PYRO BLAST | EXPLOSIVE | EPIC | FIRE, EXPLOSIVE | `pyro_boom` | +1 | 1 |
| `cluster_nade` | CLUSTER FRAG | EXPLOSIVE | RARE | EXPLOSIVE | `cluster_nade` | +1 | 2 |
| `barrel_luck` | FUEL RICH | EXPLOSIVE | COMMON | EXPLOSIVE | `barrel_bonus` | +1 | 3 |
| `incendiary` | INCENDIARY | ELEMENTAL | UNCOMMON | FIRE | `burn_chance` | +0.3 | 3 |
| `frost_ammo` | CRYO ROUNDS | ELEMENTAL | UNCOMMON | FROST | `freeze_chance` | +0.28 | 3 |
| `toxic_tips` | TOXIC ROUNDS | ELEMENTAL | UNCOMMON | TOXIC | `poison_chance` | +0.32 | 3 |
| `shock_ammo` | VOLT ROUNDS | ELEMENTAL | RARE | SHOCK | `shock_chance` | +0.26 | 3 |
| `crit_volt` | ARC CRIT | ELEMENTAL | EPIC | CRIT, SHOCK | `crit_chain` | +1 | 1 |
| `wet_shock` | CONDUCTOR | ELEMENTAL | RARE | SHOCK | `wet_shock` | +1 | 1 |
| `frostbite` | SHATTER | ELEMENTAL | RARE | FROST, CRIT | `shatter_mult` | +0.4 | 2 |
| `plague_cloud` | PLAGUE SPREAD | ELEMENTAL | EPIC | TOXIC | `plague_spread` | +1 | 1 |
| `magnet` | SCAVENGER | UTILITY | COMMON | UTILITY | `magnet_mult` | +0.5 | 4 |
| `cash_up` | BOUNTY HUNTER | UTILITY | UNCOMMON | UTILITY | `cash_mult` | +0.35 | 4 |
| `xp_up` | FAST LEARNER | UTILITY | COMMON | UTILITY | `xp_mult` | +0.3 | 4 |
| `turret_drop` | AUTO-TURRET | UTILITY | RARE | SHOCK, UTILITY | `turret_charge` | +1 | 4 |
| `mine_pack` | MINE BELT | UTILITY | UNCOMMON | EXPLOSIVE, UTILITY | `mine_charge` | +3 | 4 |
| `lucky_drop` | LUCKY CHARM | UTILITY | UNCOMMON | UTILITY | `luck_mult` | +0.35 | 4 |

## Weapon Evolutions

| Weapon | Perk Tag | Evolved Name | Dmg Mult | Bonus |
|---|---|---|---:|---|
| `pistol` | CRIT | DEADMAN'S HAND | 1.85x | High-crit piercing rounds |
| `shotgun` | EXPLOSIVE | HELLFIRE BREAKER | 1.65x | Explosive flechette blast |
| `rifle` | SHOCK | TESLA CARBINE | 1.60x | Chain-lightning bursts |
| `bat` | FIRE | INFERNO SLUGGER | 1.75x | Ignites & blasts foes |
| `smg` | SPEED | BULLET STORM | 1.55x | Zero-drag rapid volley |
| `flamethrower` | EXPLOSIVE | NAPALM ENGINE | 1.65x | Burning corpses explode |
| `arc_gun` | SHOCK | STORM COIL | 1.75x | 4-target chain lightning |

## Survivors

| ID | Name | Starting Weapon | HP Bonus | Speed Mult | Passive | Scrap Cost |
|---|---|---|---:|---:|---|---:|
| `survivor` | RANGER | `pistol` | +0 | 1.00x | Balanced survivor | 0 |
| `breacher` | BREACHER | `shotgun` | +2 | 0.94x | +2 HP, heavy knockback | 150 |
| `scout` | SCOUT | `smg` | -1 | 1.15x | +15% speed, fast dash | 200 |
| `pyro` | PYRO | `flamethrower` | +1 | 1.02x | Starts with incendiary | 320 |

## Difficulty Modes

| ID | HP Mult | Speed Mult | Count Mult | Scrap Mult |
|---|---:|---:|---:|---:|
| `easy` | 0.78x | 0.90x | 0.85x | 0.80x |
| `normal` | 1.00x | 1.00x | 1.00x | 1.00x |
| `hard` | 1.28x | 1.08x | 1.18x | 1.35x |
| `nightmare` | 1.65x | 1.16x | 1.35x | 1.85x |

## Achievements (12 Total)

| ID | Title | Description | Scrap Reward |
|---|---|---|---:|
| `first_blood` | FIRST BLOOD | Eliminate your first zombie | 15 |
| `slayer_100` | EXTERMINATOR | Kill 100 zombies total | 40 |
| `slayer_500` | DEAD ZONE CLEANER | Kill 500 zombies total | 120 |
| `barrel_50` | PYROMANIAC | Kill 50 zombies with barrels | 80 |
| `boss_first` | BOSS BREAKER | Defeat any sector boss | 75 |
| `boss_flawless` | UNTOUCHABLE | Defeat a boss hitless | 150 |
| `combo_8` | UNSTOPPABLE | Reach x8 kill combo | 35 |
| `wave_6` | BIO SURVIVOR | Reach Wave 6 | 45 |
| `wave_12` | FORGE TESTED | Reach Wave 12 | 90 |
| `wave_24` | END OF LINE | Clear Wave 24 | 220 |
| `perk_master` | SYNERGIST | Take 8 perks in one run | 60 |
| `high_roller` | HIGH ROLLER | Score 100,000 in a run | 100 |

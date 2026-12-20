# DEAD SECTOR — Balance Report (Phase 4)

Generated from live headless runs of `balance_sim.py` (seeds `11, 22, 33`, 2,400 frames / 40s max per seed).

## Before Tuning (Stationary Auto-Aim Baseline)
| Difficulty | Avg Wave | Avg Kills | Avg Score | Avg Damage Taken |
| :--- | ---: | ---: | ---: | ---: |
| EASY | 1.0 | 1.3 | 267 | 8.0 |
| NORMAL | 1.0 | 1.7 | 337 | 8.7 |
| HARD | 1.0 | 2.3 | 553 | 8.0 |
| NIGHTMARE | 1.0 | 2.0 | 450 | 8.0 |

## After Phase 4 Tuning (Kiting Bot + New Healing/Bonus Systems)
| Difficulty | Avg Wave | Avg Kills | Avg Score | Avg Damage Taken |
| :--- | ---: | ---: | ---: | ---: |
| EASY | 1.7 | 13.0 | 7,070 | 7.7 |
| NORMAL | 1.0 | 4.0 | 1,303 | 8.0 |
| HARD | 1.0 | 4.7 | 1,790 | 8.0 |
| NIGHTMARE | 1.3 | 7.0 | 3,198 | 8.0 |

## Difficulty Multipliers (`data_tables.DIFFICULTIES`)
| Difficulty | Enemy HP | Enemy Speed | Spawn Count | Scrap Reward |
| :--- | ---: | ---: | ---: | ---: |
| EASY | 0.78x | 0.90x | 0.85x | 0.80x |
| NORMAL | 1.00x | 1.00x | 1.00x | 1.00x |
| HARD | 1.28x | 1.08x | 1.18x | 1.35x |
| NIGHTMARE | 1.65x | 1.16x | 1.35x | 1.85x |

## Changes Applied in Phase 4
- **Partial Wave-Clear Heal:** Restores `max(1, round(max_hp * 0.25))` HP after every wave, plus `+1` extra HP right before boss waves (`wave % 3 == 2`).
- **Low-HP Medkit Weighting:** Wired `AIDirector.drop_luck_bonus` into the kill drop roll (`+45%` drop chance when struggling). When player HP is `<= 50%`, medkit weight rises from `0.26` to `0.44`.
- **First Boss Softening (Wave 3):** Wave 3 boss spawns at `0.85x` HP scale for a fairer Sector 1 climax, and Wave 2 clear displays `!! BOSS INCOMING NEXT WAVE !!`.
- **Skill-Based Score Bonuses:** Added wave-clear bonus (`+250 * wave`), flawless wave bonus (`+500` when zero damage taken during the wave), and speed bonus (`+max(0, (45 - elapsed) * 15)`).

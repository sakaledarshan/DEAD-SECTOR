# DEAD SECTOR — Level Design & Tactical Layout Guide

World dimensions: `608 x 352` (`TILE = 16`, viewport `480 x 244`).  
Every biome supports **3 deterministic seed variants (`A` / `B` / `C`)**, verified at build time by `LevelValidator` (`python main.py --layout-report`).

## Legend
- `#` Solid wall / edge landmark
- `C` Cover / destructible crate / car / bulkhead
- `B` Explosive barrel pair
- `H` Environmental hazard (acid / lava / water / ice / live rail)
- `P` Player spawn zone (randomized across `alt_player_spawns`)
- `S` Enemy spawn zone
- `.` Open loop / dodging lane

---

## 1. City Streets — Crossroads Plaza + Side Alleys
```text
[S] ### DINER ###   [S]   ### PHARMACY ### [S]
... ... B ....... . === . ........ C ..... ...
[S] ... [C] BARRICADE  P   CAR PILEUP  B  [S]
... === CROSSROADS CENTER (OPEN LOOP) ==== ...
[S] ... [B] CURB  ... ...  [C] ALLEY  ... [S]
```
- **Landmarks:** DINER / PHARMACY storefronts, crossroads plaza.
- **Tactics:** 19–20 cover pieces, explosive barrel pairs near alleys & pileups, 13–15 loops.

## 2. Bio-Lab — Partitioned Containment Rooms
```text
### [TUBE] [CONSOLE] [TUBE] [CONSOLE] [TUBE] ###
[S]  WEST   |  AIRLOCK  |   CENTRAL   |  EAST [S]
...  WING   +---[V]-----+  QUARANTINE +--[V]- ...
...   H     |    [C]    |     P  [B]  |   H   ...
[S] [DESK]  |   ACID    |     [C]     | [CART][S]
```
- **Landmarks:** Glowing green containment tubes, riveted bulkheads, Steam Valves (`V`).
- **Tactics:** 18–20 cover pieces, doorway chokepoints, timed valve pushes clear acid pools.

## 3. Dead Bayou — Pier Network Over Slow Water
```text
[S] ~~~ SWAMP WATER (H) ~~~  [CENTRAL BRIDGE]  ~~~ [SHACK] [S]
...  [WEST PIER]             ... [B]  [C] ...      [C] [B] ...
[S]  ... [C] ...  <==LOOP==> ...  P   ... ...      [C] ... [S]
...  [LANTERN]               ... [C]  [B] ...      [LANTERN]..
```
- **Landmarks:** Central boardwalk, cypress canopy rim, tin shack edge.
- **Tactics:** Mid-range crate/barrel cover (doubled from 5 → 10), explosive fuel barrel pairs, water slows movement.

## 4. Smeltery — Foundry Grates & Lava Channels
```text
### [BLAST FURNACE]   CHAINS   [BLAST FURNACE] ###
[S] ... [B] STEEL GRATES (H glow) ... [LAVA H] [S]
... ...  [C] PALLETS & CRATES  P  ... [B] ...  ...
[S] ...  [C]     [B]           [C] ... [LAVA H][S]
```
- **Landmarks:** Arched blast furnaces, hanging chains, molten cross-bridges.
- **Tactics:** Cover expanded from 6 → 10 pieces, gas canister pairs near choke lanes.

## 5. Frost Base — Frozen Lake Ring & Arctic Outpost
```text
### [HUT 1] === FENCE === [HUT 2] === FENCE ###
[S]  (BARREL FIRE)   [C]    [ICE LAKE H]  [RADAR]
...   [CARGO]         P     [B] [C] [C]   ... [S]
[S]  ...  [SNOWDRIFT COVER] ... [CARGO]   ... [S]
```
- **Landmarks:** Snow-capped Arctic huts with icicles, radar platform, warm burning oil barrel.
- **Tactics:** Slippery low-friction center lake ringed by 13–14 cover pieces & barrel clusters.

## 6. Dead Carnival — Midway Ring Loop & Bumper Rink
```text
[TENT]  ...  [PRIZES]  [GAMES]  ...  [BOOTH] [S]
[S] [CANNON]  ... [C] [B] [C] ...     ...    ...
...   ...       MIDWAY RING (P)       [B]    [S]
[BUMPER RINK] ... [C] [C] ...        [TENT]  [S]
```
- **Landmarks:** Corner circus tents, pink/cyan neon bumper-car rink, Midway Circus Cannon.
- **Tactics:** Guaranteed outer + inner ring loop around 14 cover pieces.

## 7. Dust Canyon — Saloon Street & Red-Rock Choke
```text
[SALOON] [PICKUP]   [BARREL B]   ### CLIFFS ### [S]
[RAIL]    ...     DUSTY STREET    ... [CACTUS]  ...
[TROUGH]  [C]          P          [C]   [B]     [S]
[SHACK]   [B]      [FENCE]       [C]    ...     [S]
```
- **Landmarks:** Wooden SALOON porch & hitching rail, stratified terracotta cliffs.
- **Tactics:** 14 cover pieces, flanking ruts around mid-street crates & barrel pairs.

## 8. Subway — Transit Platform & Live Third Rail
```text
### [TRAIN CAR]  (DOORS)  [GRAFFITI TRAIN CAR] ###
[S] [TURNSTILES]  [PILLAR]  [B]  [PILLAR] [B]  [S]
... [VENDING]     [BENCH]  P  [C]  [PUDDLE H]  ...
=== YELLOW WARNING === LIVE THIRD RAIL (H) =======
```
- **Landmarks:** Graffiti train cars, tiled pillars with amber lanterns, live bottom tracks.
- **Tactics:** 11–12 cover pieces, electrified puddles, periodic passing express train.

---

## Validator Summary (`python main.py --layout-report`)
- **Total layouts checked:** `24` (`8 biomes x A/B/C`)
- **Failures:** `0`
- **Spawn reachability:** `100%` on every layout
- **Explosive barrel pairs:** Present in every biome (including City Streets and Dead Bayou)
- **Unit tests:** `python test_levels.py` (`3/3` passed)

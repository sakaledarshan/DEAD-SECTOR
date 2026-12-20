# DEAD SECTOR

A crisp 16-bit top-down zombie survival wave shooter built with Python and `pygame-ce` (480x270 virtual canvas upscaled to 1280x720). Features 8 distinct biomes, 24 waves plus endless play, 9 bosses with animated introductions, 12 weapons, 43 perks with synergies, meta-progression, and procedural pixel art & audio.

## Install

Requires Python 3.12+ (tested on Python 3.14).

### Windows (PowerShell)
```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```
*(Or install just the required runtime dependency: `.\.venv\Scripts\python.exe -m pip install pygame-ce==2.5.8`)*

### Linux / macOS
```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## Run

- **Windows:** `.\run_game.bat` or `.\.venv\Scripts\python.exe main.py`
- **Linux / macOS:** `./run_game.sh` or `.venv/bin/python main.py`

### Useful CLI Flags
- `--software` — force CPU software nearest-neighbor presentation
- `--crt` — enable CRT/scanline overlay
- `--seed N` — deterministic level/run seed
- `--layout-report` — validate all 8 biome layouts (A/B/C)
- `--snapshot <dir>` — render biome & title snapshots headlessly
- `--boss-snapshots <dir>` — render all 8 boss arenas headlessly
- `--intro-snapshots <dir>` — render all 8 boss intro title cards headlessly
- `--benchmark` — benchmark frame time across all 8 biomes

## Controls

| Action | Key / Input |
| :--- | :--- |
| Move | `WASD` / Arrow Keys / Left Stick |
| Aim | Mouse / Right Stick |
| Fire | Left Click / `Space` / `F` / `J` |
| Toggle Auto-Fire | `Tab` |
| Switch Weapon | `1`–`4` / Mouse Wheel |
| Reload | `R` |
| Dash | `Shift` |
| Throw Grenade | Right Click / `G` |
| Place Proximity Mine | `E` / `Q` (when mine charges available) |
| Deploy Auto-Turret | `T` (when turret charges available) |
| Perk Screen Reroll / Banish | `R` / `B` + `1`/`2`/`3` |
| Pause | `P` / `Esc` |
| Fullscreen | `F11` |
| Mute Audio | `M` |
| Debug Overlays | `F3` (Stats) / `F4` (Level) |

## Headless Tests

```powershell
$env:SDL_VIDEODRIVER="dummy"; $env:SDL_AUDIODRIVER="dummy"
.\.venv\Scripts\python.exe smoke_test.py
.\.venv\Scripts\python.exe bot_test.py
.\.venv\Scripts\python.exe test_perks.py
.\.venv\Scripts\python.exe test_levels.py
```

## Asset Tools

Optional Blender/Godot/Blockbench asset-generation scripts and models live under `tools/`.

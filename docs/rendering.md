# DEAD SECTOR — Rendering & Animation Pipeline Guide

## 1. Display Backends
- **Default (`GPUPresenter` in `gpu_presenter.py`):** Automatically enables **OpenGL 3.3 GLSL shaders** when `moderngl` is installed and supported. Falls back gracefully to crisp nearest-neighbor software scaling if unavailable.
- **Force software mode:** `.\.venv\Scripts\python.exe main.py --software`
- **Enable CRT scanlines:** `.\.venv\Scripts\python.exe main.py --crt`
- **Run benchmark:** `.\.venv\Scripts\python.exe main.py --benchmark`
- **Optional GPU install:** `.\.venv\Scripts\python.exe -m pip install moderngl`

## 2. Post-Processing Shaders (`ShaderSettings`)
Toggleable flags inside `gpu_presenter.py`:
- `bloom` — Emissive glow tap on bright/glow pixels
- `color_grade` — Per-biome RGB grade multiplier
- `vignette` — Soft curved arcade edge vignette
- `film_grain` — Subtle animated noise grain
- `crt_scanlines` — Retro horizontal scanline mask
- `chromatic_hit` — Brief RGB split pulse on player hits & boss kills
- `heat_shimmer` — Vertical UV shimmer in Smeltery
- `water_distortion` — Subtle horizontal ripple in Dead Bayou

## 3. Data-Driven Animations (`data/animations.json`)
Add or tweak clips without touching engine code:
```json
"my_enemy": {
  "walk": {
    "frames": [0, 1, 2, 3, 4, 5],
    "fps": 8.0,
    "loop": true,
    "events": { "2": "footstep", "5": "footstep" }
  }
}
```
Supports **4-, 6-, or 8-frame strips** automatically via `AnimationPlayer.step(dt, len(frames))`.

## 4. Adding a Light Source
Append a `LightSource(x, y, glow_key, flicker, phase)` to `arena.lights` in `biomes.py` or `boss_arena.py`.  
`LightingRenderer` culls off-screen lights automatically and caps active lights per frame at `16` to hold locked 60 FPS.

## 5. On-Screen Telemetry
- **Top-left FPS badge** (`FPS:60`, green ≥55, gold ≥40, red <40) is always visible during gameplay.
- **`F3`** opens the full debug overlay (FPS, level, Scrap, Director state, entity counts, synergies, flow field).
- **`F4`** opens the level-design debug overlay (obstacles, 140px safe radius, spawn markers, hit pressure map).

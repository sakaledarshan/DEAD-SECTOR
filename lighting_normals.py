"""Fast vectorized 2D normal-mapped dynamic lighting using Blender camera-space *_normal.png maps.

Uses NumPy when installed (gracefully no-ops if unavailable). Preserves DEAD SECTOR's crisp 16-bit
stepped pixel-art shading and untouched 1px dark outlines.
"""

from __future__ import annotations

import math
import pygame

try:
    import numpy as np  # type: ignore
    HAS_NUMPY = True
except Exception:
    np = None  # type: ignore
    HAS_NUMPY = False

# Subtle cinematic per-biome RGB color grades for the GPU shader presenter (1.0 = neutral)
BIOME_COLOR_GRADES: dict[str, tuple[float, float, float]] = {
    "city":     (0.95, 0.99, 1.06),  # cool wet asphalt & streetlight contrast
    "biolab":   (0.92, 1.05, 0.98),  # clinical fluorescent emerald
    "bayou":    (0.98, 1.03, 0.89),  # humid murky olive-amber
    "smeltery": (1.08, 0.96, 0.88),  # molten iron warmth
    "frost":    (0.90, 0.99, 1.09),  # crisp arctic cyan
    "carnival": (1.05, 0.95, 1.05),  # punchy midway magenta-gold
    "canyon":   (1.07, 0.99, 0.89),  # sun-baked ochre desert
    "subway":   (0.93, 1.00, 1.05),  # gritty sodium-teal tunnel
}

# Precomputed decoded normal float arrays keyed by (id(Surface), flipped)
_NORMAL_CACHE: dict[tuple[int, bool], tuple["np.ndarray", "np.ndarray"]] = {}
# Quantized lit-sprite cache keyed by (id(spr), flipped, dir_bin, col_bin, inten_bin) -> <0.2ms for 28 enemies!
_LIT_SPR_CACHE: dict[tuple[int, bool, int, tuple[int, int, int], int], pygame.Surface] = {}


def _get_normal_arrays(norm_surf: pygame.Surface, flipped: bool):
    key = (id(norm_surf), flipped)
    cached = _NORMAL_CACHE.get(key)
    if cached is not None:
        return cached
    arr = pygame.surfarray.array3d(norm_surf).astype(np.float32) / 127.5 - 1.0
    alpha = pygame.surfarray.array_alpha(norm_surf) > 32
    if flipped:
        arr = arr[::-1, :, :].copy()
        alpha = alpha[::-1, :].copy()
        arr[:, :, 0] = -arr[:, :, 0]
    if len(_NORMAL_CACHE) > 512:
        _NORMAL_CACHE.clear()
    _NORMAL_CACHE[key] = (arr, alpha)
    return arr, alpha


def find_dominant_light(
    wx: float,
    wy: float,
    lights: list[tuple[float, float, float, tuple[int, int, int]]],
    extra_lights: list[tuple[float, float, float, tuple[int, int, int]]] | None = None,
) -> tuple[float, float, float, tuple[int, int, int], float] | None:
    """Finds strongest nearby light -> (dx, dy, dz, (r,g,b), intensity 0..1) or None."""
    best_score = 0.08
    best = None
    all_lists = (lights, extra_lights) if extra_lights else (lights,)
    for src in all_lists:
        for lx, ly, lrad, lcol in src:
            dx = lx - wx
            dy = ly - wy
            dist_sq = dx * dx + dy * dy
            r_lim = max(48.0, lrad * 1.45)
            if dist_sq > r_lim * r_lim:
                continue
            dist = math.sqrt(dist_sq)
            att = max(0.0, 1.0 - dist / r_lim)
            score = att * att * ((lcol[0] + lcol[1] + lcol[2]) / 765.0)
            if score > best_score:
                best_score = score
                inv = 1.0 / max(10.0, math.sqrt(dist_sq + 400.0))
                # Camera-space normal: +X right, +Y up (screen Y is down -> invert dy), +Z toward camera
                best = (dx * inv, -dy * inv, 20.0 * inv, lcol, min(1.0, att * 1.15))
    return best


def shade_sprite_with_normal(
    spr: pygame.Surface,
    norm_surf: pygame.Surface | None,
    flipped: bool,
    light_info: tuple[float, float, float, tuple[int, int, int], float] | None,
    strength: float = 0.50,
) -> pygame.Surface:
    """Returns `spr` sculpted by dynamic camera-space normal lighting (cached quantized octants)."""
    if not HAS_NUMPY or norm_surf is None or light_info is None:
        return spr
    nw, nh = norm_surf.get_size()
    sw, sh = spr.get_size()
    ox = (sw - nw) // 2
    oy = (sh - nh) // 2
    if ox < 0 or oy < 0:
        return spr

    lx, ly, lz, (lr, lg, lb), intensity = light_info
    dir_bin = int(((math.atan2(ly, lx) + math.pi) / math.tau) * 8.0) & 7
    col_bin = (lr >> 5, lg >> 5, lb >> 5)
    inten_bin = max(1, min(4, int(round(intensity * 4.0))))
    cache_key = (id(spr), flipped, dir_bin, col_bin, inten_bin)
    hit = _LIT_SPR_CACHE.get(cache_key)
    if hit is not None:
        return hit

    ang = (dir_bin + 0.5) * (math.tau / 8.0) - math.pi
    qlx = math.cos(ang) * 0.88
    qly = math.sin(ang) * 0.88
    qlz = 0.47
    q_int = inten_bin * 0.25

    out = spr.copy()
    sub = out.subsurface((ox, oy, nw, nh))
    norm_arr, mask = _get_normal_arrays(norm_surf, flipped)

    ndotl = norm_arr[:, :, 0] * qlx + norm_arr[:, :, 1] * qly + norm_arr[:, :, 2] * qlz
    lit = mask & (ndotl > 0.28)
    shadow = mask & (ndotl < 0.04)

    rgb = pygame.surfarray.pixels3d(sub)
    if np.any(lit):
        k = strength * q_int
        rgb[lit, 0] = np.clip(rgb[lit, 0].astype(np.float32) + lr * (0.42 * k), 0, 255).astype(np.uint8)
        rgb[lit, 1] = np.clip(rgb[lit, 1].astype(np.float32) + lg * (0.42 * k), 0, 255).astype(np.uint8)
        rgb[lit, 2] = np.clip(rgb[lit, 2].astype(np.float32) + lb * (0.42 * k), 0, 255).astype(np.uint8)
    if np.any(shadow):
        sh_k = 1.0 - 0.14 * q_int
        rgb[shadow, 0] = (rgb[shadow, 0].astype(np.float32) * sh_k).astype(np.uint8)
        rgb[shadow, 1] = (rgb[shadow, 1].astype(np.float32) * sh_k).astype(np.uint8)
        rgb[shadow, 2] = np.clip(rgb[shadow, 2].astype(np.float32) * (sh_k + 0.04), 0, 255).astype(np.uint8)
    del rgb
    if len(_LIT_SPR_CACHE) > 2048:
        _LIT_SPR_CACHE.clear()
    _LIT_SPR_CACHE[cache_key] = out
    return out

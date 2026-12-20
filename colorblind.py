"""Fast real-time colorblind simulation/correction filter (zero overhead when mode == 'none')."""

from __future__ import annotations

import pygame

try:
    import numpy as _np
except Exception:
    _np = None

# Standard 3x3 simulation matrices (Brettel / Machado approximations)
COLORBLIND_MATRICES: dict[str, tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] = {
    "protanopia": (
        (0.567, 0.433, 0.000),
        (0.558, 0.442, 0.000),
        (0.000, 0.242, 0.758),
    ),
    "deuteranopia": (
        (0.625, 0.375, 0.000),
        (0.700, 0.300, 0.000),
        (0.000, 0.300, 0.700),
    ),
    "tritanopia": (
        (0.950, 0.050, 0.000),
        (0.000, 0.433, 0.567),
        (0.000, 0.475, 0.525),
    ),
}

# Fast C/SDL2 channel-balance fallback tints (used only if NumPy is absent; < 0.1 ms at 480x270)
_FALLBACK_TINTS: dict[str, tuple[tuple[int, int, int], tuple[int, int, int]]] = {
    # (mult_rgb, add_rgb) — shifts red/green or blue/yellow separation clearly in hardware/SDL2
    "protanopia": ((178, 224, 255), (28, 12, 0)),
    "deuteranopia": ((214, 198, 255), (14, 0, 26)),
    "tritanopia": ((255, 196, 174), (10, 18, 0)),
}

_TINT_CACHE: dict[tuple[int, int, str], tuple[pygame.Surface, pygame.Surface]] = {}


def apply_colorblind_filter(surf: pygame.Surface, mode: str) -> None:
    """Applies selected colorblind filter in-place on `surf`. No-op for 'none'."""
    m = (mode or "none").lower()
    if m == "none" or m not in COLORBLIND_MATRICES:
        return

    if _np is not None:
        arr = pygame.surfarray.pixels3d(surf)
        mat = _np.array(COLORBLIND_MATRICES[m], dtype=_np.float32)
        transformed = _np.clip(arr.astype(_np.float32) @ mat.T, 0.0, 255.0).astype(_np.uint8)
        arr[:] = transformed
        del arr
        return

    # Pure SDL2 fast C fallback (zero Python pixel loops, < 0.1 ms per frame)
    key = (surf.get_width(), surf.get_height(), m)
    pair = _TINT_CACHE.get(key)
    if pair is None:
        mult_c, add_c = _FALLBACK_TINTS[m]
        ms = pygame.Surface((surf.get_width(), surf.get_height()))
        ms.fill(mult_c)
        as_ = pygame.Surface((surf.get_width(), surf.get_height()))
        as_.fill(add_c)
        pair = (ms, as_)
        _TINT_CACHE[key] = pair
    surf.blit(pair[0], (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    surf.blit(pair[1], (0, 0), special_flags=pygame.BLEND_RGB_ADD)

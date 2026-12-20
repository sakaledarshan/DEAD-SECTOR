"""Lazy-loading, caching resource manager for PNG sprites, glow maps, and normal maps."""

from __future__ import annotations

from pathlib import Path

import pygame


class ResourceManager:
    """Caches loaded pygame surfaces and resolves optional `_glow` / `_normal` sidecar maps."""

    def __init__(self, assets_dir: str | Path = "assets") -> None:
        self.assets_dir = Path(assets_dir)
        self._surfaces: dict[str, pygame.Surface | None] = {}
        self._strips: dict[str, list[pygame.Surface]] = {}

    def get_surface(self, filename: str) -> pygame.Surface | None:
        """Lazy-loads an RGBA image from `assets/` and caches it (including misses)."""
        if filename in self._surfaces:
            return self._surfaces[filename]
        p = self.assets_dir / filename
        if not p.exists():
            self._surfaces[filename] = None
            return None
        try:
            surf = pygame.image.load(str(p))
            if pygame.display.get_surface() is not None:
                surf = surf.convert_alpha()
        except Exception:
            surf = None
        self._surfaces[filename] = surf
        return surf

    def get_strip(self, name: str, frame_w: int) -> list[pygame.Surface]:
        """Slices a horizontal sprite strip into nearest-neighbor pixel frames."""
        key = f"{name}:{frame_w}"
        if key in self._strips:
            return self._strips[key]
        sheet = self.get_surface(f"{name}_strip.png")
        if sheet is None or frame_w <= 0:
            self._strips[key] = []
            return []
        sw, sh = sheet.get_size()
        n = max(1, sw // frame_w)
        frames = [sheet.subsurface((i * frame_w, 0, min(frame_w, sw - i * frame_w), sh)).copy() for i in range(n)]
        self._strips[key] = frames
        return frames

    def get_glow(self, name: str) -> pygame.Surface | None:
        return self.get_surface(f"{name}_glow.png")

    def get_normal(self, name: str) -> pygame.Surface | None:
        return self.get_surface(f"{name}_normal.png")

    def clear(self) -> None:
        self._surfaces.clear()
        self._strips.clear()

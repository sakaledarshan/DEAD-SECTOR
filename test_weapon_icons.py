"""Verifies all 12 weapons have unique, non-fallback HUD pixel-art icons."""

from __future__ import annotations

import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
pygame.init()
pygame.display.set_mode((1, 1))

from assets_gen import build_assets
from data_tables import EXTRA_WEAPONS
from settings import WEAPONS


def test_all_weapon_icons_unique() -> None:
    assets = build_assets()
    all_ids = [w.id for w in (*WEAPONS, *EXTRA_WEAPONS)]
    seen: dict[bytes, str] = {}
    for wid in all_ids:
        surf = assets.hud_weapons.get(wid)
        assert surf is not None, f"Missing HUD icon for weapon '{wid}'!"
        raw = pygame.image.tobytes(surf, "RGBA")
        assert raw not in seen, f"Weapon '{wid}' reuses identical HUD icon of '{seen[raw]}'!"
        seen[raw] = wid
    print(f"[PASS] All {len(all_ids)} weapons have distinct procedural HUD icons!")


if __name__ == "__main__":
    test_all_weapon_icons_unique()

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

    # Verify weapon_crate pickup sprite exists (never invisible!)
    assert "weapon_crate" in assets.pickups, "Missing visible weapon_crate pickup sprite!"

    # Verify starting loadout & crate pickup never overwrites Pistol (slot 0) or auto-switches gun
    from entities import Player
    p = Player(100.0, 100.0)
    assert p.weapon_idx == 0 and p.weapon.id == "pistol", f"Player must start with pistol in slot 0, got {p.weapon_idx}:{p.weapon.id}"
    for extra in EXTRA_WEAPONS[:4]:
        slot = p.equip_weapon(extra, keep_active=True)
        assert slot in (1, 2), f"Crate overwrote protected slot {slot}!"
        assert p.loadout[0].id == "pistol", "Slot 0 pistol was overwritten or deleted!"
        assert p.loadout[3].id == "bat", "Slot 3 melee bat was overwritten or deleted!"
        assert p.weapon_idx == 0, "Crate pickup forcibly switched active weapon!"
    print("[PASS] Handgun start, slot protection (0=pistol, 3=bat), no auto-switch, and weapon_crate sprite OK!")


if __name__ == "__main__":
    test_all_weapon_icons_unique()

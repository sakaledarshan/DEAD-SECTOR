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

    # Verify starting loadout & crate pickup APPENDS to inventory without overwriting ANY weapon
    from entities import Player
    from weapon_wheel import wheel_slice_index, WHEEL_CX, WHEEL_CY
    p = Player(100.0, 100.0)
    assert p.weapon_idx == 0 and p.weapon.id == "pistol", f"Player must start with pistol in slot 0, got {p.weapon_idx}:{p.weapon.id}"
    assert len(p.loadout) == 4
    for i, extra in enumerate(EXTRA_WEAPONS):
        slot = p.equip_weapon(extra, keep_active=True)
        assert slot == 4 + i, f"Crate should append to slot {4 + i}, got {slot}!"
        assert p.loadout[0].id == "pistol", "Slot 0 pistol was overwritten or deleted!"
        assert p.loadout[3].id == "bat", "Slot 3 melee bat was overwritten or deleted!"
        assert p.weapon_idx == 0, "Crate pickup forcibly switched active weapon!"
    assert len(p.loadout) == 12, f"Expected all 12 weapons in inventory, got {len(p.loadout)}"
    # Duplicate pickup refills ammo without creating duplicates
    p.reserves[4] = 0
    dup_slot = p.equip_weapon(EXTRA_WEAPONS[0], keep_active=True)
    assert dup_slot == 4 and len(p.loadout) == 12 and p.reserves[4] > 0
    # Verify radial wheel math (12 o'clock = slot 0, deadzone = -1)
    assert wheel_slice_index(WHEEL_CX, WHEEL_CY, 6) == -1
    assert wheel_slice_index(WHEEL_CX, WHEEL_CY - 60, 6) == 0
    assert wheel_slice_index(WHEEL_CX, WHEEL_CY + 60, 6) == 3
    print("[PASS] Handgun start, growing 12-weapon inventory, radial wheel math, and weapon_crate sprite OK!")


if __name__ == "__main__":
    test_all_weapon_icons_unique()

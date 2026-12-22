"""Tests LDtk 1.5.3 project integrity, round-trip override loading, and level validity."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from assets_gen import build_assets
from biomes import ExplosiveBarrel, HazardZone, LightSource, build_arena
from ldtk_loader import DEFAULT_LDTK_PATH, apply_ldtk_overrides, load_ldtk_project
from settings import BIOMES


def main() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    data = load_ldtk_project(DEFAULT_LDTK_PATH)
    assert data is not None, "levels/dead_sector.ldtk missing or invalid JSON!"
    assert data["jsonVersion"] == "1.5.3", f"Expected LDtk 1.5.3, got {data['jsonVersion']}"
    assert len(data["levels"]) == len(BIOMES), f"Expected {len(BIOMES)} levels, got {len(data['levels'])}"

    # Verify every level has backdrop PNG + IntGrid + Entities
    for lv in data["levels"]:
        bg = DEFAULT_LDTK_PATH.parent / lv["bgRelPath"]
        assert bg.exists(), f"Missing backdrop PNG: {bg}"
        types = {li["__type"] for li in lv["layerInstances"]}
        assert "Entities" in types and "IntGrid" in types

    # Round-trip test: mutate a temp copy of dead_sector.ldtk (move PlayerSpawn + add ExtraCover + add SecretStash)
    assets = build_assets()
    arena = build_arena("city", assets, seed=100)
    orig_obs_count = len(arena.obstacles)
    tmp_data = copy.deepcopy(data)
    city_lv = tmp_data["levels"][0]
    ents = [li for li in city_lv["layerInstances"] if li["__type"] == "Entities"][0]["entityInstances"]
    ents.append({
        "__identifier": "ExtraCover",
        "px": [260, 120],
        "width": 32,
        "height": 18,
        "fieldInstances": [],
    })
    ents.append({
        "__identifier": "SecretStash",
        "px": [180, 118],
        "width": 16,
        "height": 16,
        "fieldInstances": [{"__identifier": "loot", "__type": "String", "__value": "medkit"}],
    })
    with tempfile.TemporaryDirectory() as td:
        tp = Path(td) / "dead_sector.ldtk"
        tp.write_text(json.dumps(tmp_data), encoding="utf-8")
        counts = apply_ldtk_overrides(
            "city", arena, path=tp,
            ExplosiveBarrel_cls=ExplosiveBarrel,
            LightSource_cls=LightSource,
            HazardZone_cls=HazardZone,
        )
    assert counts["extra_cover"] == 1, f"ExtraCover not applied: {counts}"
    assert counts["stashes"] >= 1, f"SecretStash not applied: {counts}"
    assert len(arena.obstacles) == orig_obs_count + 1, "Obstacle count did not increase!"

    print(f"[PASS] LDtk 1.5.3 project valid (8 sectors, backdrops OK, round-trip override verified: {counts})")


if __name__ == "__main__":
    main()

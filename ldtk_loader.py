"""Zero-dependency LDtk 1.5.3 JSON loader for DEAD SECTOR arenas.

Reads `levels/dead_sector.ldtk` (authored/edited in LDtk GUI) and applies
entity overrides + custom cover/hazard/stash placements onto an `Arena`.
If `levels/dead_sector.ldtk` is missing or malformed, gameplay falls back
cleanly to the procedural Python blueprint arena with zero crash risk.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pygame

from palettes import BIOME_PALETTES, cast_shadow_rgb, selective_outline

DEFAULT_LDTK_PATH = Path(__file__).resolve().parent / "levels" / "dead_sector.ldtk"

_LDTK_CACHE: dict[str, Any] = {"mtime": -1.0, "path": None, "data": None}


def load_ldtk_project(path: Path = DEFAULT_LDTK_PATH) -> dict[str, Any] | None:
    """Loads and mtime-caches the LDtk JSON project so edits reload cleanly."""
    if not path.exists():
        return None
    try:
        st = path.stat().st_mtime
        if _LDTK_CACHE["path"] == path and _LDTK_CACHE["mtime"] == st and _LDTK_CACHE["data"] is not None:
            return _LDTK_CACHE["data"]
        data = json.loads(path.read_text(encoding="utf-8"))
        _LDTK_CACHE["path"] = path
        _LDTK_CACHE["mtime"] = st
        _LDTK_CACHE["data"] = data
        return data
    except Exception:
        return None


def _get_field(ent: dict[str, Any], name: str, default: Any = None) -> Any:
    for fi in ent.get("fieldInstances", []):
        if fi.get("__identifier") == name:
            return fi.get("__value", default)
    return default


def find_ldtk_level(biome_id: str, path: Path = DEFAULT_LDTK_PATH) -> dict[str, Any] | None:
    data = load_ldtk_project(path)
    if not data:
        return None
    target = f"level_{biome_id}".lower()
    for lv in data.get("levels", []):
        ident = str(lv.get("identifier", "")).lower()
        if ident == biome_id.lower() or ident == target:
            return lv
    return None


def _draw_ldtk_cover(arena, x: int, y: int, w: int, h: int) -> None:
    """Renders biome-matched beveled pixel-art cover placed inside LDtk GUI."""
    pal = BIOME_PALETTES.get(arena.biome.id)
    if pal is not None:
        floor_c = pal.ground_main.base
        top_c = pal.cover.light
        face_c = pal.cover.base
        hi_c = pal.cover.highlight
    else:
        floor_c = (46, 50, 58)
        top_c = (118, 126, 138)
        face_c = (78, 84, 96)
        hi_c = (168, 178, 194)
    g = arena.ground
    pygame.draw.rect(g, cast_shadow_rgb(floor_c), (x + 3, y + h - 2, w, 6))
    pygame.draw.rect(g, face_c, (x, y, w, h))
    pygame.draw.rect(g, top_c, (x, y, w, max(4, h - 6)))
    pygame.draw.line(g, hi_c, (x + 1, y + 1), (x + w - 2, y + 1), 1)
    pygame.draw.rect(g, selective_outline(face_c), (x, y, w, h), 1)


def apply_ldtk_overrides(
    biome_id: str,
    arena,
    *,
    path: Path = DEFAULT_LDTK_PATH,
    ExplosiveBarrel_cls=None,
    LightSource_cls=None,
    HazardZone_cls=None,
) -> dict[str, int]:
    """Applies LDtk entity edits (spawns, barrels, lights, extra cover, hazards, stashes) onto `arena`.

    Returns summary counts dict for debugging/testing.
    """
    counts = {"player_spawn": 0, "spawns": 0, "barrels": 0, "lights": 0, "extra_cover": 0, "hazards": 0, "stashes": 0}
    lv = find_ldtk_level(biome_id, path)
    if lv is None:
        return counts

    entities: list[dict[str, Any]] = []
    for li in lv.get("layerInstances", []):
        if li.get("__type") == "Entities":
            entities.extend(li.get("entityInstances", []))
    if not entities:
        return counts

    # Collect editable groups; only replace a group if LDtk actually defines entries for it
    new_spawns: list[tuple[float, float]] = []
    new_barrels: list[tuple[float, float]] = []
    new_lights: list[tuple[float, float, str, float, float]] = []
    extra_covers: list[pygame.Rect] = []
    extra_hazards: list[tuple[pygame.Rect, str]] = []
    stashes: list[tuple[float, float, str]] = []

    for ent in entities:
        eid = ent.get("__identifier", "")
        px = ent.get("px", [0, 0])
        w = int(ent.get("width", 16))
        h = int(ent.get("height", 16))
        cx = float(px[0]) + w * 0.5
        cy = float(px[1]) + h * 0.5

        if eid == "PlayerSpawn":
            arena.player_spawn = (cx, cy)
            counts["player_spawn"] += 1
        elif eid == "EnemySpawn":
            new_spawns.append((cx, cy))
        elif eid == "Barrel":
            new_barrels.append((cx, cy))
        elif eid == "Light":
            gk = str(_get_field(ent, "glow_key", "amber_md"))
            flk = float(_get_field(ent, "flicker", 0.06))
            ph = float(_get_field(ent, "phase", 0.0))
            new_lights.append((cx, cy, gk, flk, ph))
        elif eid == "ExtraCover":
            extra_covers.append(pygame.Rect(int(px[0]), int(px[1]), w, h))
        elif eid == "HazardRect":
            hk = str(_get_field(ent, "kind", "acid"))
            extra_hazards.append((pygame.Rect(int(px[0]), int(px[1]), w, h), hk))
        elif eid == "SecretStash":
            sk = str(_get_field(ent, "loot", "weapon_crate"))
            stashes.append((cx, cy, sk))

    if new_spawns:
        arena.spawn_points = new_spawns
        counts["spawns"] = len(new_spawns)

    if new_barrels and ExplosiveBarrel_cls is not None:
        arena.barrels = [ExplosiveBarrel_cls(bx, by) for bx, by in new_barrels]
        counts["barrels"] = len(new_barrels)

    if new_lights and LightSource_cls is not None:
        arena.lights = [LightSource_cls(lx, ly, gk, flicker=flk, phase=ph) for lx, ly, gk, flk, ph in new_lights]
        counts["lights"] = len(new_lights)

    for r in extra_covers:
        _draw_ldtk_cover(arena, r.x, r.y, r.w, r.h)
        arena.obstacles.append(r)
        counts["extra_cover"] += 1

    if HazardZone_cls is not None:
        for r, hk in extra_hazards:
            dps = 18.0 if hk in ("lava", "shock") else (12.0 if hk == "acid" else 0.0)
            slow = 0.62 if hk == "water" else (0.85 if hk == "acid" else 1.0)
            arena.hazards.append(HazardZone_cls(r, hk, dps, slow))
            if hk == "water":
                arena.water_zones.append(r)
            counts["hazards"] += 1

    # Store optional LDtk secret stash markers on arena for main.py to spawn loot crates!
    if stashes:
        arena.secret_stashes = stashes  # type: ignore[attr-defined]
        counts["stashes"] = len(stashes)
    elif not hasattr(arena, "secret_stashes"):
        arena.secret_stashes = []  # type: ignore[attr-defined]

    return counts

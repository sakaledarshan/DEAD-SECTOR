"""Exports all 8 DEAD SECTOR blueprint arenas into an editable LDtk 1.5.3 project!

Outputs:
  - levels/dead_sector.ldtk       (open directly in LDtk 1.5.3 on Windows!)
  - levels/dead_sector_tiles.png  (16x16 color-coded IntGrid tileset)
  - levels/bg_<biome>.png         (exact rendered 608x352 pixel-art backgrounds!)

Run with:
  .\\.venv\\Scripts\\python.exe tools\\export_ldtk.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import uuid

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame

from assets_gen import build_assets
from biomes import build_arena
from settings import BIOMES, TILE, WORLD_H, WORLD_W

OUT_DIR = ROOT / "levels"
GRID_W = WORLD_W // TILE  # 38
GRID_H = WORLD_H // TILE  # 22


def _iid() -> str:
    return str(uuid.uuid4())


def _build_tileset_png(path: Path) -> None:
    """Crisp 64x16 tileset atlas matching IntGrid collision values (1=Wall, 2=Cover, 3=Water, 4=Hazard)."""
    surf = pygame.Surface((64, 16), pygame.SRCALPHA)
    tiles = [
        ((200, 62, 62, 130), (255, 118, 118, 210)),   # 1: Solid wall
        ((148, 164, 184, 115), (212, 224, 240, 195)), # 2: Cover
        ((52, 148, 198, 105), (118, 214, 248, 180)),  # 3: Water / Slow
        ((164, 214, 58, 110), (224, 255, 112, 190)),  # 4: Hazard
    ]
    for i, (fill_c, rim_c) in enumerate(tiles):
        ox = i * 16
        pygame.draw.rect(surf, fill_c, (ox + 1, 1, 14, 14))
        pygame.draw.rect(surf, rim_c, (ox + 1, 1, 14, 14), 1)
    pygame.image.save(surf, str(path))


def _field_def(uid: int, ident: str, ftype: str, default_val=None) -> dict:
    return {
        "identifier": ident,
        "doc": None,
        "__type": ftype,
        "uid": uid,
        "type": f"F_{ftype}",
        "isArray": False,
        "canBeNull": True,
        "arrayMinLength": None,
        "arrayMaxLength": None,
        "editorDisplayMode": "Hidden",
        "editorDisplayScale": 1,
        "editorDisplayPos": "Above",
        "editorLinkStyle": "StraightArrow",
        "editorDisplayColor": None,
        "editorAlwaysShow": False,
        "editorShowInWorld": False,
        "editorCutLongValues": True,
        "editorTextSuffix": None,
        "editorTextPrefix": None,
        "useForSmartColor": False,
        "min": None,
        "max": None,
        "regex": None,
        "acceptFileTypes": None,
        "defaultOverride": {"id": f"V_{ftype}", "params": [default_val]} if default_val is not None else None,
        "textLanguageMode": None,
        "symmetricalRef": False,
        "autoChainRef": True,
        "allowOutOfLevelRef": True,
        "allowedRefs": "OnlySame",
        "allowedRefsEntityUid": None,
        "allowedRefTags": [],
        "tilesetUid": None,
    }


def _entity_def(uid: int, ident: str, color: str, w: int, h: int, resizable: bool = False, fields: list[dict] | None = None) -> dict:
    return {
        "identifier": ident,
        "uid": uid,
        "tags": [],
        "exportToToc": False,
        "allowOutOfBounds": False,
        "doc": None,
        "width": w,
        "height": h,
        "resizableX": resizable,
        "resizableY": resizable,
        "minWidth": 8 if resizable else None,
        "maxWidth": None,
        "minHeight": 8 if resizable else None,
        "maxHeight": None,
        "keepAspectRatio": False,
        "tileOpacity": 1,
        "fillOpacity": 0.65,
        "lineOpacity": 1,
        "hollow": resizable,
        "color": color,
        "renderMode": "Rectangle",
        "showName": True,
        "tilesetId": None,
        "tileRenderMode": "FitInside",
        "tileRect": None,
        "uiTileRect": None,
        "nineSliceBorders": [],
        "maxCount": 0,
        "limitScope": "PerLevel",
        "limitBehavior": "MoveLastOne",
        "pivotX": 0.0,
        "pivotY": 0.0,
        "fieldDefs": fields or [],
    }


def _make_entity_inst(ident: str, uid: int, x: float, y: float, w: int, h: int, color: str, fields: list[dict] | None = None) -> dict:
    gx = max(0, min(GRID_W - 1, int(x // TILE)))
    gy = max(0, min(GRID_H - 1, int(y // TILE)))
    return {
        "__identifier": ident,
        "__grid": [gx, gy],
        "__pivot": [0.0, 0.0],
        "__tags": [],
        "__tile": None,
        "__smartColor": color,
        "iid": _iid(),
        "width": int(w),
        "height": int(h),
        "defUid": uid,
        "px": [int(round(x)), int(round(y))],
        "fieldInstances": fields or [],
        "__worldX": int(round(x)),
        "__worldY": int(round(y)),
    }


def _fi(ident: str, ftype: str, uid: int, val) -> dict:
    return {"__identifier": ident, "__type": ftype, "__value": val, "__tile": None, "defUid": uid, "realEditorValues": []}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pygame.init()
    pygame.display.set_mode((1, 1))
    assets = build_assets()

    tileset_path = OUT_DIR / "dead_sector_tiles.png"
    _build_tileset_png(tileset_path)

    # Layer & entity defs (matching LDtk 1.5.3 schema!)
    entity_defs = [
        _entity_def(10, "PlayerSpawn", "#4CE878", 16, 16),
        _entity_def(11, "EnemySpawn", "#E84848", 14, 14),
        _entity_def(12, "Barrel", "#F08C2C", 14, 14),
        _entity_def(13, "Light", "#FFE05C", 12, 12, fields=[
            _field_def(101, "glow_key", "String", "amber_md"),
            _field_def(102, "flicker", "Float", 0.06),
            _field_def(103, "phase", "Float", 0.0),
        ]),
        _entity_def(14, "ExtraCover", "#9AB0C8", 32, 18, resizable=True),
        _entity_def(15, "HazardRect", "#98E838", 32, 24, resizable=True, fields=[
            _field_def(104, "kind", "String", "acid"),
        ]),
        _entity_def(16, "SecretStash", "#FFD848", 16, 16, fields=[
            _field_def(105, "loot", "String", "weapon_crate"),
        ]),
    ]

    # Default secret risk/reward weapon stash spots per biome (tucked cleanly in flank pockets!)
    stash_defaults: dict[str, tuple[int, int, str]] = {
        "city":     (540, 122, "weapon_crate"),
        "biolab":   (532, 118, "weapon_crate"),
        "bayou":    (536, 56,  "weapon_crate"),
        "smeltery": (540, 92,  "weapon_crate"),
        "frost":    (62,  106, "weapon_crate"),
        "carnival": (544, 62,  "weapon_crate"),
        "canyon":   (540, 188, "weapon_crate"),
        "subway":   (540, 74,  "weapon_crate"),
    }

    levels: list[dict] = []
    for idx, biome in enumerate(BIOMES):
        arena = build_arena(biome.id, assets, seed=100 + idx)
        # Save exact pixel-art arena backdrop PNG so LDtk shows the REAL game visually!
        bg_name = f"bg_{biome.id}.png"
        pygame.image.save(arena.ground, str(OUT_DIR / bg_name))

        # Populate IntGrid collision map (1=Wall/Obstacle, 3=Water, 4=Hazard)
        grid_csv = [0] * (GRID_W * GRID_H)
        for gy in range(GRID_H):
            for gx in range(GRID_W):
                cx = gx * TILE + TILE // 2
                cy = gy * TILE + TILE // 2
                if any(ob.collidepoint(cx, cy) for ob in arena.obstacles):
                    grid_csv[gy * GRID_W + gx] = 1
                elif any(hz.rect.collidepoint(cx, cy) for hz in arena.hazards):
                    grid_csv[gy * GRID_W + gx] = 4
                elif arena.is_in_water(cx, cy):
                    grid_csv[gy * GRID_W + gx] = 3

        # Build editable Entities matching real live blueprint positions
        ents: list[dict] = []
        ents.append(_make_entity_inst("PlayerSpawn", 10, arena.player_spawn[0] - 8, arena.player_spawn[1] - 8, 16, 16, "#4CE878"))
        for sx, sy in arena.spawn_points:
            ents.append(_make_entity_inst("EnemySpawn", 11, sx - 7, sy - 7, 14, 14, "#E84848"))
        for bar in arena.barrels:
            ents.append(_make_entity_inst("Barrel", 12, bar.x - 7, bar.y - 7, 14, 14, "#F08C2C"))
        for ls in arena.lights:
            ents.append(_make_entity_inst("Light", 13, ls.x - 6, ls.y - 6, 12, 12, "#FFE05C", [
                _fi("glow_key", "String", 101, ls.glow_key),
                _fi("flicker", "Float", 102, round(ls.flicker, 3)),
                _fi("phase", "Float", 103, round(ls.phase, 3)),
            ]))
        if biome.id in stash_defaults:
            stx, sty, st_loot = stash_defaults[biome.id]
            ents.append(_make_entity_inst("SecretStash", 16, stx - 8, sty - 8, 16, 16, "#FFD848", [
                _fi("loot", "String", 105, st_loot),
            ]))

        col = idx % 4
        row = idx // 4
        levels.append({
            "identifier": f"level_{biome.id}",
            "iid": _iid(),
            "uid": 1000 + idx,
            "worldX": col * (WORLD_W + 64),
            "worldY": row * (WORLD_H + 80),
            "worldDepth": 0,
            "pxWid": WORLD_W,
            "pxHei": WORLD_H,
            "__bgColor": "#1A1E28",
            "bgColor": None,
            "useAutoIdentifier": False,
            "bgRelPath": bg_name,
            "bgPos": "Unscaled",
            "bgPivotX": 0.5,
            "bgPivotY": 0.5,
            "__smartColor": "#6A82A4",
            "__bgPos": {"topLeftPx": [0, 0], "scale": [1.0, 1.0], "cropRect": [0, 0, WORLD_W, WORLD_H]},
            "externalRelPath": None,
            "fieldInstances": [],
            "layerInstances": [
                {
                    "__identifier": "Entities",
                    "__type": "Entities",
                    "__cWid": GRID_W,
                    "__cHei": GRID_H,
                    "__gridSize": TILE,
                    "__opacity": 1.0,
                    "__pxTotalOffsetX": 0,
                    "__pxTotalOffsetY": 0,
                    "__tilesetDefUid": None,
                    "__tilesetRelPath": None,
                    "iid": _iid(),
                    "levelId": 1000 + idx,
                    "layerDefUid": 2,
                    "pxOffsetX": 0,
                    "pxOffsetY": 0,
                    "visible": True,
                    "optionalRules": [],
                    "intGridCsv": [],
                    "autoLayerTiles": [],
                    "seed": 100 + idx,
                    "overrideTilesetUid": None,
                    "gridTiles": [],
                    "entityInstances": ents,
                },
                {
                    "__identifier": "Collision",
                    "__type": "IntGrid",
                    "__cWid": GRID_W,
                    "__cHei": GRID_H,
                    "__gridSize": TILE,
                    "__opacity": 0.35,
                    "__pxTotalOffsetX": 0,
                    "__pxTotalOffsetY": 0,
                    "__tilesetDefUid": 1,
                    "__tilesetRelPath": "dead_sector_tiles.png",
                    "iid": _iid(),
                    "levelId": 1000 + idx,
                    "layerDefUid": 1,
                    "pxOffsetX": 0,
                    "pxOffsetY": 0,
                    "visible": True,
                    "optionalRules": [],
                    "intGridCsv": grid_csv,
                    "autoLayerTiles": [],
                    "seed": 100 + idx,
                    "overrideTilesetUid": None,
                    "gridTiles": [],
                    "entityInstances": [],
                },
            ],
            "__neighbours": [],
        })

    project = {
        "__header__": {
            "fileType": "LDtk Project JSON",
            "app": "LDtk",
            "doc": "https://ldtk.io/json",
            "schema": "https://ldtk.io/files/JSON_SCHEMA.json",
            "appAuthor": "Sebastien 'deepnight' Benard",
            "appVersion": "1.5.3",
            "url": "https://ldtk.io",
        },
        "iid": _iid(),
        "jsonVersion": "1.5.3",
        "appBuildId": 473703,
        "nextUid": 2000,
        "identifierStyle": "Capitalize",
        "toc": [],
        "worldLayout": "Free",
        "worldGridWidth": WORLD_W + 64,
        "worldGridHeight": WORLD_H + 80,
        "defaultLevelWidth": WORLD_W,
        "defaultLevelHeight": WORLD_H,
        "defaultPivotX": 0.0,
        "defaultPivotY": 0.0,
        "defaultGridSize": TILE,
        "defaultEntityWidth": 16,
        "defaultEntityHeight": 16,
        "bgColor": "#141822",
        "defaultLevelBgColor": "#1A1E28",
        "minifyJson": False,
        "externalLevels": False,
        "exportTiled": False,
        "simplifiedExport": False,
        "imageExportMode": "None",
        "exportLevelBg": True,
        "pngFilePattern": None,
        "backupOnSave": False,
        "backupLimit": 10,
        "backupRelPath": None,
        "levelNamePattern": "level_%idx",
        "tutorialDesc": "Drag PlayerSpawn, EnemySpawn, Barrel, Light, SecretStash, ExtraCover, or HazardRect on any sector!",
        "customCommands": [],
        "flags": [],
        "defs": {
            "layers": [
                {
                    "__type": "Entities",
                    "identifier": "Entities",
                    "type": "Entities",
                    "uid": 2,
                    "doc": "Editable spawns, barrels, lights, extra cover, hazards & secret weapon stashes",
                    "uiColor": "#4CE878",
                    "gridSize": TILE,
                    "guideGridWid": 0,
                    "guideGridHei": 0,
                    "displayOpacity": 1.0,
                    "inactiveOpacity": 0.6,
                    "hideInList": False,
                    "hideFieldsWhenInactive": False,
                    "canSelectWhenInactive": True,
                    "renderInWorldView": True,
                    "pxOffsetX": 0,
                    "pxOffsetY": 0,
                    "parallaxFactorX": 0.0,
                    "parallaxFactorY": 0.0,
                    "parallaxScaling": True,
                    "requiredTags": [],
                    "excludedTags": [],
                    "autoTilesKilledByOtherLayerUid": None,
                    "uiFilterTags": [],
                    "useAsyncRender": False,
                    "intGridValues": [],
                    "intGridValuesGroups": [],
                    "autoRuleGroups": [],
                    "autoSourceLayerDefUid": None,
                    "tilesetDefUid": None,
                    "tilePivotX": 0.0,
                    "tilePivotY": 0.0,
                    "biomeFieldUid": None,
                },
                {
                    "__type": "IntGrid",
                    "identifier": "Collision",
                    "type": "IntGrid",
                    "uid": 1,
                    "doc": "Reference collision & hazard overlay baked from blueprint arenas",
                    "uiColor": "#E84848",
                    "gridSize": TILE,
                    "guideGridWid": 0,
                    "guideGridHei": 0,
                    "displayOpacity": 0.35,
                    "inactiveOpacity": 0.2,
                    "hideInList": False,
                    "hideFieldsWhenInactive": True,
                    "canSelectWhenInactive": True,
                    "renderInWorldView": True,
                    "pxOffsetX": 0,
                    "pxOffsetY": 0,
                    "parallaxFactorX": 0.0,
                    "parallaxFactorY": 0.0,
                    "parallaxScaling": True,
                    "requiredTags": [],
                    "excludedTags": [],
                    "autoTilesKilledByOtherLayerUid": None,
                    "uiFilterTags": [],
                    "useAsyncRender": False,
                    "intGridValues": [
                        {"value": 1, "identifier": "Wall", "color": "#C83E3E", "tile": None, "groupUid": 0},
                        {"value": 2, "identifier": "Cover", "color": "#94A4B8", "tile": None, "groupUid": 0},
                        {"value": 3, "identifier": "Water", "color": "#3494C6", "tile": None, "groupUid": 0},
                        {"value": 4, "identifier": "Hazard", "color": "#A4D63A", "tile": None, "groupUid": 0},
                    ],
                    "intGridValuesGroups": [],
                    "autoRuleGroups": [],
                    "autoSourceLayerDefUid": None,
                    "tilesetDefUid": 1,
                    "tilePivotX": 0.0,
                    "tilePivotY": 0.0,
                    "biomeFieldUid": None,
                },
            ],
            "entities": entity_defs,
            "tilesets": [
                {
                    "__cWid": 4,
                    "__cHei": 1,
                    "uid": 1,
                    "identifier": "DeadSectorTiles",
                    "relPath": "dead_sector_tiles.png",
                    "embedAtlas": None,
                    "pxWid": 64,
                    "pxHei": 16,
                    "tileGridSize": TILE,
                    "spacing": 0,
                    "padding": 0,
                    "tags": [],
                    "tagsSourceEnumUid": None,
                    "enumTags": [],
                    "customData": [],
                    "savedSelections": [],
                    "cachedPixelData": None,
                }
            ],
            "enums": [],
            "externalEnums": [],
            "levelFields": [],
        },
        "levels": levels,
        "worlds": [],
        "dummyWorldIid": _iid(),
    }

    out_path = OUT_DIR / "dead_sector.ldtk"
    out_path.write_text(json.dumps(project, indent=2), encoding="utf-8")
    print(f"[LDTK] Exported {out_path} ({len(levels)} sectors, {sum(len(l['layerInstances'][0]['entityInstances']) for l in levels)} editable entities + 8 backdrop PNGs)")


if __name__ == "__main__":
    main()

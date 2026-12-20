"""Versioned JSON save system with automatic migration from legacy highscore.json."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
from typing import Any

SAVE_FILE = "save_data.json"
LEGACY_HIGHSCORE_FILE = "highscore.json"
SAVE_VERSION = 2


@dataclass
class UserSettings:
    master_volume: float = 0.85
    sfx_volume: float = 0.90
    music_volume: float = 0.55
    screen_shake_pct: float = 1.0
    damage_numbers: bool = True
    colorblind_mode: str = "none"   # none, protanopia, deuteranopia, tritanopia
    scaling_mode: str = "integer"   # integer (sharp whole-number), fit (fractional fill)
    autofire_mode: str = "toggle"   # toggle, hold
    aim_assist: bool = True
    show_hints: bool = True
    keybinds: dict[str, str] = field(default_factory=lambda: {
        "reload": "r",
        "dash": "shift",
        "grenade": "g",
        "pause": "p",
        "autofire": "tab",
        "debug": "f3",
    })


@dataclass
class SaveData:
    version: int = SAVE_VERSION
    high_score: int = 0
    scrap: int = 0
    total_runs: int = 0
    total_kills: int = 0
    total_barrel_kills: int = 0
    total_boss_kills: int = 0
    best_wave: int = 1
    best_combo: int = 1
    unlocked_characters: list[str] = field(default_factory=lambda: ["survivor"])
    unlocked_weapons: list[str] = field(default_factory=lambda: ["pistol", "shotgun", "rifle", "bat"])
    achievements: list[str] = field(default_factory=list)
    meta_upgrades: dict[str, int] = field(default_factory=lambda: {
        "max_hp": 0,
        "start_grenades": 0,
        "loot_luck": 0,
        "xp_gain": 0,
        "start_cash": 0,
    })
    daily_best: dict[str, int] = field(default_factory=dict)
    settings: dict[str, Any] = field(default_factory=lambda: asdict(UserSettings()))


def load_save_data(path: str | Path = SAVE_FILE) -> SaveData:
    """Safely loads versioned save JSON; migrates highscore.json if missing or recovers on corruption."""
    p = Path(path)
    data: dict[str, Any] = {}
    if p.exists():
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                data = raw
        except Exception:
            data = {}

    save = SaveData()
    # Copy known fields safely with type tolerance
    for key in (
        "high_score", "scrap", "total_runs", "total_kills",
        "total_barrel_kills", "total_boss_kills", "best_wave", "best_combo",
    ):
        if key in data:
            try:
                setattr(save, key, max(0, int(data[key])))
            except Exception:
                pass
    for list_key in ("unlocked_characters", "unlocked_weapons", "achievements"):
        val = data.get(list_key)
        if isinstance(val, list) and all(isinstance(x, str) for x in val):
            setattr(save, list_key, list(dict.fromkeys(val)))
    if isinstance(data.get("meta_upgrades"), dict):
        for k, v in data["meta_upgrades"].items():
            try:
                save.meta_upgrades[k] = max(0, int(v))
            except Exception:
                pass
    if isinstance(data.get("daily_best"), dict):
        for k, v in data["daily_best"].items():
            try:
                save.daily_best[str(k)] = max(0, int(v))
            except Exception:
                pass
    if isinstance(data.get("settings"), dict):
        save.settings.update(data["settings"])
    save.settings.setdefault("scaling_mode", "integer")
    save.version = SAVE_VERSION

    # Migrate legacy highscore.json if higher
    legacy = Path(LEGACY_HIGHSCORE_FILE)
    if legacy.exists():
        try:
            old = json.loads(legacy.read_text(encoding="utf-8"))
            save.high_score = max(save.high_score, max(0, int(old.get("high_score", 0))))
        except Exception:
            pass
    return save


def persist_save_data(save: SaveData, path: str | Path = SAVE_FILE) -> None:
    """Writes save_data.json atomically (single source of truth)."""
    try:
        p = Path(path)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(save), indent=2), encoding="utf-8")
        tmp.replace(p)
    except Exception:
        pass

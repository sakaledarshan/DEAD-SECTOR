"""Lightweight central EventBus for decoupled perks, achievements, stats, and audio."""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable

EventHandler = Callable[[dict[str, Any]], None]


class EventBus:
    """Synchronous publish/subscribe bus so gameplay systems never couple into main.py."""

    def __init__(self) -> None:
        self._listeners: dict[str, list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_name: str, handler: EventHandler) -> None:
        if handler not in self._listeners[event_name]:
            self._listeners[event_name].append(handler)

    def unsubscribe(self, event_name: str, handler: EventHandler) -> None:
        lst = self._listeners.get(event_name)
        if lst and handler in lst:
            lst.remove(handler)

    def emit(self, event_name: str, **payload: Any) -> None:
        for handler in tuple(self._listeners.get(event_name, ())):
            handler(payload)

    def clear(self) -> None:
        self._listeners.clear()


# Standard event names across DEAD SECTOR
EV_ENEMY_KILLED = "enemy_killed"
EV_PLAYER_HIT = "player_hit"
EV_WAVE_STARTED = "wave_started"
EV_WAVE_CLEARED = "wave_cleared"
EV_PERK_TAKEN = "perk_taken"
EV_WEAPON_FIRED = "weapon_fired"
EV_HIT_LANDED = "hit_landed"
EV_BARREL_EXPLODED = "barrel_exploded"
EV_BOSS_KILLED = "boss_killed"
EV_CASH_EARNED = "cash_earned"
EV_XP_LEVEL_UP = "xp_level_up"
EV_ACHIEVEMENT = "achievement_unlocked"
EV_RUN_ENDED = "run_ended"

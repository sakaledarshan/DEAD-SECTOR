"""Validated finite state machine definitions for DEAD SECTOR."""

from __future__ import annotations

from settings import (
    STATE_BOSS_INTRO,
    STATE_GAME_OVER,
    STATE_META_HUB,
    STATE_OPTIONS,
    STATE_PAUSED,
    STATE_PLAYING,
    STATE_TITLE,
    STATE_VICTORY,
    STATE_WAVE_CLEAR,
)

VALID_STATES = frozenset({
    STATE_TITLE,
    STATE_PLAYING,
    STATE_BOSS_INTRO,
    STATE_WAVE_CLEAR,
    STATE_PAUSED,
    STATE_GAME_OVER,
    STATE_META_HUB,
    STATE_OPTIONS,
    STATE_VICTORY,
})

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    STATE_TITLE: frozenset({STATE_PLAYING, STATE_META_HUB, STATE_OPTIONS, STATE_TITLE}),
    STATE_META_HUB: frozenset({STATE_TITLE, STATE_META_HUB}),
    STATE_OPTIONS: frozenset({STATE_TITLE, STATE_PAUSED, STATE_OPTIONS}),
    STATE_PLAYING: frozenset({STATE_BOSS_INTRO, STATE_PAUSED, STATE_WAVE_CLEAR, STATE_GAME_OVER, STATE_VICTORY, STATE_TITLE, STATE_PLAYING}),
    STATE_BOSS_INTRO: frozenset({STATE_PLAYING, STATE_PAUSED, STATE_TITLE, STATE_BOSS_INTRO}),
    STATE_WAVE_CLEAR: frozenset({STATE_PLAYING, STATE_VICTORY, STATE_TITLE}),
    STATE_PAUSED: frozenset({STATE_PLAYING, STATE_BOSS_INTRO, STATE_OPTIONS, STATE_TITLE}),
    STATE_GAME_OVER: frozenset({STATE_PLAYING, STATE_META_HUB, STATE_TITLE}),
    STATE_VICTORY: frozenset({STATE_PLAYING, STATE_TITLE}),
}


class GameStateMachine:
    """Tracks and validates high-level game state transitions."""

    def __init__(self, initial: str = STATE_TITLE) -> None:
        if initial not in VALID_STATES:
            raise ValueError(f"Invalid initial state: {initial}")
        self.current: str = initial
        self.previous: str = initial
        self.time_in_state: float = 0.0

    def transition(self, target: str) -> bool:
        if target not in VALID_STATES:
            raise ValueError(f"Unknown game state: {target}")
        if target not in ALLOWED_TRANSITIONS.get(self.current, frozenset()):
            return False
        if target != self.current:
            self.previous = self.current
            self.current = target
            self.time_in_state = 0.0
        return True

    def tick(self, dt: float) -> None:
        self.time_in_state += max(0.0, dt)

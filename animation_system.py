"""Data-driven JSON animation definitions, frame events, squash/stretch, and state machines."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import random


@dataclass(frozen=True)
class AnimClip:
    name: str
    frames: tuple[int, ...]
    fps: float
    loop: bool = True
    events: dict[int, str] = field(default_factory=dict)  # frame_idx -> event_name


class AnimationLibrary:
    """Loads animation clips from `data/animations.json` with safe built-in defaults."""

    def __init__(self, json_path: str | Path = "data/animations.json") -> None:
        self.clips: dict[str, dict[str, AnimClip]] = {}
        self._load(Path(json_path))

    def _load(self, p: Path) -> None:
        raw = {}
        if p.exists():
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                raw = {}
        if not isinstance(raw, dict):
            raw = {}
        for entity_key, clip_map in raw.items():
            if not isinstance(clip_map, dict):
                continue
            self.clips[entity_key] = {}
            for cname, cdata in clip_map.items():
                if not isinstance(cdata, dict):
                    continue
                frames = tuple(int(x) for x in cdata.get("frames", [0]))
                fps = max(1.0, float(cdata.get("fps", 8.0)))
                loop = bool(cdata.get("loop", True))
                events = {int(k): str(v) for k, v in cdata.get("events", {}).items()}
                self.clips[entity_key][cname] = AnimClip(cname, frames or (0,), fps, loop, events)

    def get_clip(self, entity_key: str, state: str) -> AnimClip:
        group = self.clips.get(entity_key) or self.clips.get("default") or {}
        if state in group:
            return group[state]
        if "walk" in group:
            return group["walk"]
        return AnimClip(state, (0,), 6.0, True)


class AnimationPlayer:
    """Tracks per-entity clip playback, randomized phase offset, and fired frame events."""

    def __init__(self, lib: AnimationLibrary, entity_key: str, rng: random.Random | None = None) -> None:
        self.lib = lib
        self.entity_key = entity_key
        self.state = "idle"
        self.time = rng.uniform(0.0, 0.8) if rng is not None else 0.0
        self._last_frame = -1

    def set_state(self, state: str) -> None:
        if state != self.state:
            self.state = state
            self.time = 0.0
            self._last_frame = -1

    def step(self, dt: float, num_available_frames: int) -> tuple[int, str | None]:
        """Advances animation clock; returns (clamped_frame_idx, optional_frame_event)."""
        clip = self.lib.get_clip(self.entity_key, self.state)
        self.time += dt
        raw_idx = int(self.time * clip.fps)
        n = len(clip.frames)
        if clip.loop:
            pos = raw_idx % n
        else:
            pos = min(n - 1, raw_idx)
        ev: str | None = None
        if pos != self._last_frame:
            ev = clip.events.get(pos)
            self._last_frame = pos
        frame = clip.frames[pos] % max(1, num_available_frames)
        return frame, ev


def compute_squash_stretch(hit_flash: float, velocity_mag: float) -> tuple[float, float]:
    """Returns crisp pixel-art (sx, sy) scale factor for hit impact / stride bounce."""
    if hit_flash > 0.02:
        return (1.14, 0.88)
    if velocity_mag > 120.0:
        return (1.08, 0.94)
    return (1.0, 1.0)

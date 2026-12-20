"""Meta-progression, run statistics, and EventBus-driven achievement tracker."""

from __future__ import annotations

from dataclasses import dataclass, field
import time

from data_tables import ACHIEVEMENTS, AchievementSpec
from event_bus import (
    EV_ACHIEVEMENT,
    EV_BARREL_EXPLODED,
    EV_BOSS_KILLED,
    EV_ENEMY_KILLED,
    EV_HIT_LANDED,
    EV_PERK_TAKEN,
    EV_PLAYER_HIT,
    EV_RUN_ENDED,
    EV_WAVE_CLEARED,
    EV_WEAPON_FIRED,
    EventBus,
)
from save_system import SaveData, persist_save_data


@dataclass
class RunStats:
    shots_fired: int = 0
    shots_hit: int = 0
    kills: int = 0
    kills_by_type: dict[str, int] = field(default_factory=dict)
    barrel_kills: int = 0
    bosses_killed: int = 0
    damage_dealt: float = 0.0
    damage_taken: int = 0
    best_combo: int = 1
    waves_cleared: int = 0
    perks_taken: int = 0
    scrap_earned: int = 0
    start_time: float = field(default_factory=time.time)
    boss_damaged_during_fight: bool = False
    unlocked_this_run: list[str] = field(default_factory=list)

    def accuracy_pct(self) -> float:
        return 0.0 if self.shots_fired <= 0 else min(100.0, (self.shots_hit / self.shots_fired) * 100.0)

    def elapsed_s(self) -> float:
        return max(0.0, time.time() - self.start_time)


class MetaProgressTracker:
    """Subscribes to EventBus to record stats, award Scrap, and unlock achievements cleanly."""

    def __init__(self, bus: EventBus, save: SaveData) -> None:
        self.bus = bus
        self.save = save
        self.stats = RunStats()
        self._ach_map: dict[str, AchievementSpec] = {a.id: a for a in ACHIEVEMENTS}
        self._subscribe()

    def _subscribe(self) -> None:
        self.bus.subscribe(EV_WEAPON_FIRED, self._on_shot)
        self.bus.subscribe(EV_HIT_LANDED, self._on_hit)
        self.bus.subscribe(EV_ENEMY_KILLED, self._on_kill)
        self.bus.subscribe(EV_BARREL_EXPLODED, self._on_barrel)
        self.bus.subscribe(EV_BOSS_KILLED, self._on_boss)
        self.bus.subscribe(EV_PLAYER_HIT, self._on_player_hit)
        self.bus.subscribe(EV_WAVE_CLEARED, self._on_wave_clear)
        self.bus.subscribe(EV_PERK_TAKEN, self._on_perk)
        self.bus.subscribe(EV_RUN_ENDED, self._on_run_end)

    def reset_run(self) -> None:
        self.stats = RunStats()

    def _unlock(self, ach_id: str) -> None:
        if ach_id in self.save.achievements or ach_id not in self._ach_map:
            return
        spec = self._ach_map[ach_id]
        self.save.achievements.append(ach_id)
        self.save.scrap += spec.reward_scrap
        self.stats.scrap_earned += spec.reward_scrap
        self.stats.unlocked_this_run.append(spec.title)
        self.bus.emit(EV_ACHIEVEMENT, id=ach_id, title=spec.title, reward=spec.reward_scrap)

    def _on_shot(self, payload: dict) -> None:
        self.stats.shots_fired += int(payload.get("count", 1))

    def _on_hit(self, payload: dict) -> None:
        if payload.get("count_hit", True):
            self.stats.shots_hit += 1
        self.stats.damage_dealt += float(payload.get("damage", 0.0))

    def _on_kill(self, payload: dict) -> None:
        kind = str(payload.get("kind", "unknown"))
        combo = int(payload.get("combo", 1))
        self.stats.kills += 1
        self.stats.kills_by_type[kind] = self.stats.kills_by_type.get(kind, 0) + 1
        self.save.total_kills += 1
        self.stats.best_combo = max(self.stats.best_combo, combo)
        self.save.best_combo = max(self.save.best_combo, combo)
        if payload.get("source") == "barrel":
            self.stats.barrel_kills += 1
            self.save.total_barrel_kills += 1

        self._unlock("first_blood")
        if self.save.total_kills >= 100:
            self._unlock("slayer_100")
        if self.save.total_kills >= 500:
            self._unlock("slayer_500")
        if self.save.total_barrel_kills >= 50:
            self._unlock("barrel_50")
        if combo >= 8:
            self._unlock("combo_8")

    def _on_barrel(self, payload: dict) -> None:
        pass

    def _on_boss(self, payload: dict) -> None:
        self.stats.bosses_killed += 1
        self.save.total_boss_kills += 1
        self._unlock("boss_first")
        if not self.stats.boss_damaged_during_fight:
            self._unlock("boss_flawless")
        self.stats.boss_damaged_during_fight = False

    def _on_player_hit(self, payload: dict) -> None:
        dmg = int(payload.get("damage", 1))
        self.stats.damage_taken += dmg
        self.stats.boss_damaged_during_fight = True

    def _on_wave_clear(self, payload: dict) -> None:
        wave = int(payload.get("wave", 1))
        self.stats.waves_cleared += 1
        self.save.best_wave = max(self.save.best_wave, wave)
        if wave >= 6:
            self._unlock("wave_6")
        if wave >= 12:
            self._unlock("wave_12")
        if wave >= 24:
            self._unlock("wave_24")

    def _on_perk(self, payload: dict) -> None:
        self.stats.perks_taken += 1
        if self.stats.perks_taken >= 8:
            self._unlock("perk_master")

    def _on_run_end(self, payload: dict) -> None:
        score = int(payload.get("score", 0))
        scrap_mult = float(payload.get("scrap_mult", 1.0))
        base_scrap = self.stats.kills // 2 + self.stats.waves_cleared * 12 + self.stats.bosses_killed * 35
        payout = max(5, int(base_scrap * scrap_mult))
        self.stats.scrap_earned += payout
        self.save.scrap += payout
        self.save.total_runs += 1
        if score > self.save.high_score:
            self.save.high_score = score
        if score >= 100000:
            self._unlock("high_roller")
        persist_save_data(self.save)

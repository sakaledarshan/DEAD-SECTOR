"""AI Director: adaptive intensity tracking, pacing cycles, wave identities, and fair spawning."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random

from biomes import Arena, build_wave_queue
from data_tables import DifficultySpec
from settings import WORLD_H, WORLD_W

WAVE_IDENTITIES = ("STANDARD", "RUSH", "TANK", "AMBUSH", "SWARM", "ELITE HUNT")


@dataclass
class DirectorSnapshot:
    intensity: float = 0.0
    phase: str = "BUILD"           # BUILD, PEAK, RELAX
    wave_identity: str = "STANDARD"
    drop_luck_bonus: float = 0.0
    spawn_interval: float = 0.65
    hp_scale: float = 1.0
    speed_scale: float = 1.0


class AIDirector:
    """Drives Left 4 Dead-style pacing: build-up -> peak -> relax with adaptive difficulty."""

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.intensity: float = 0.25
        self.drop_luck_bonus: float = 0.0
        self.phase: str = "BUILD"
        self.phase_timer: float = 0.0
        self.wave_identity: str = "STANDARD"
        self.recent_damage: float = 0.0
        self.recent_kills: float = 0.0
        self.time_since_hit: float = 10.0
        self.endless_mode: bool = False
        self.type_counts: dict[str, int] = {}

    def on_player_hit(self, amount: int) -> None:
        self.recent_damage += float(amount) * 0.45
        self.time_since_hit = 0.0
        self.intensity = min(1.0, self.intensity + 0.16)

    def on_enemy_killed(self, heavy: bool = False) -> None:
        self.recent_kills += 1.5 if heavy else 1.0
        self.intensity = min(1.0, self.intensity + (0.04 if heavy else 0.015))

    def choose_wave_identity(self, wave_num: int, is_boss_wave: bool) -> str:
        """Assigns an exciting wave theme so consecutive waves feel distinct."""
        if wave_num == 1:
            self.wave_identity = "STANDARD"
        elif is_boss_wave:
            self.wave_identity = "ELITE HUNT"
        else:
            choices = ("RUSH", "TANK", "AMBUSH", "SWARM", "STANDARD")
            self.wave_identity = self.rng.choice(choices)
        self.endless_mode = wave_num > 24
        self.phase = "BUILD"
        self.phase_timer = 0.0
        return self.wave_identity

    def build_queue(
        self,
        biome_id: str,
        wave_num: int,
        difficulty: DifficultySpec,
        is_boss_wave: bool,
    ) -> list[str]:
        """Builds an identity-flavored wave queue scaled smoothly by difficulty and endless mode."""
        self.choose_wave_identity(wave_num, is_boss_wave)
        base = build_wave_queue(biome_id, wave_num, self.rng)
        target_len = max(6, int(len(base) * difficulty.count_mult))

        # Apply endless scaling softly past wave 24
        if self.endless_mode:
            target_len = min(72, target_len + (wave_num - 24) * 2)

        queue = list(base)
        while len(queue) < target_len and base:
            queue.append(self.rng.choice(base))
        if len(queue) > target_len:
            bosses = [k for k in queue if k.startswith("boss_") or k == "ringmaster"]
            regulars = [k for k in queue if k not in bosses]
            queue = regulars[:max(4, target_len - len(bosses))] + bosses

        # Inject identity flavor (pairs fast threats with slow heavies)
        if self.wave_identity == "RUSH":
            fast_pick = {"city": "runner", "biolab": "lab_runner", "bayou": "moccasin",
                         "smeltery": "crawler", "frost": "wolf", "carnival": "balloon_runner",
                         "canyon": "scorpion", "subway": "sewer_rat"}.get(biome_id, "runner")
            queue.extend([fast_pick] * max(3, wave_num // 3))
        elif self.wave_identity == "TANK":
            heavy_pick = {"city": "shielded", "biolab": "bloated", "bayou": "bog",
                          "smeltery": "juggernaut", "frost": "ice_brute", "carnival": "strongman",
                          "canyon": "prospector", "subway": "electro_brute"}.get(biome_id, "bog")
            queue.extend([heavy_pick] * 2)
        elif self.wave_identity == "SWARM":
            swarm_pick = "lab_rat" if biome_id == "biolab" else ("sewer_rat" if biome_id == "subway" else "shambler")
            queue.extend([swarm_pick] * min(10, 4 + wave_num // 2))
        elif self.wave_identity == "ELITE HUNT" and wave_num >= 2:
            # Sprinkle occasional special infected for tactical priority targets!
            queue.append(self.rng.choice(("spitter", "exploder", "shielded", "screamer")))

        # Introduce special infected smoothly after wave 2 without breaking biome identity
        if wave_num >= 3 and self.rng.random() < 0.72:
            pool_sp = ("spitter", "exploder", "shielded") if wave_num < 6 else ("spitter", "exploder", "shielded", "lurker", "summoner", "screamer")
            queue.append(self.rng.choice(pool_sp))

        self.rng.shuffle(queue)
        return queue

    def update(
        self,
        dt: float,
        hp_ratio: float,
        alive_count: int,
        wave_num: int,
        difficulty: DifficultySpec,
    ) -> DirectorSnapshot:
        """Updates intensity, cycles BUILD->PEAK->RELAX, and returns current pacing directives."""
        self.phase_timer += dt
        self.time_since_hit += dt
        self.recent_damage = max(0.0, self.recent_damage - dt * 0.25)
        self.recent_kills = max(0.0, self.recent_kills - dt * 0.45)

        # Intensity reacts to HP danger, damage bursts, and horde pressure
        target_i = (1.0 - hp_ratio) * 0.45 + min(0.35, alive_count / 32.0) + min(0.25, self.recent_damage * 0.2)
        self.intensity += (min(1.0, target_i) - self.intensity) * min(1.0, dt * 1.4)

        # Cycle pacing: 8s BUILD -> 6s PEAK -> 4s RELAX breather
        if self.phase == "BUILD" and self.phase_timer >= 8.0:
            self.phase = "PEAK"
            self.phase_timer = 0.0
        elif self.phase == "PEAK" and (self.phase_timer >= 6.0 or self.intensity > 0.88):
            self.phase = "RELAX"
            self.phase_timer = 0.0
        elif self.phase == "RELAX" and self.phase_timer >= 4.0:
            self.phase = "BUILD"
            self.phase_timer = 0.0

        base_int = max(0.24, 0.90 - wave_num * 0.028)
        phase_mult = {"BUILD": 1.0, "PEAK": 0.68, "RELAX": 1.65}[self.phase]
        struggling = hp_ratio < 0.35 or self.recent_damage > 1.2
        dominating = hp_ratio > 0.85 and self.time_since_hit > 10.0 and self.recent_kills > 4.0

        adapt_spd = 0.92 if struggling else (1.06 if dominating else 1.0)
        drop_bonus = 0.45 if struggling else (0.0 if not dominating else -0.05)
        self.drop_luck_bonus = drop_bonus

        return DirectorSnapshot(
            intensity=self.intensity,
            phase=self.phase,
            wave_identity=self.wave_identity,
            drop_luck_bonus=drop_bonus,
            spawn_interval=max(0.22, base_int * phase_mult / max(0.75, difficulty.count_mult)),
            hp_scale=difficulty.hp_mult * (1.0 + max(0, wave_num - 24) * 0.05),
            speed_scale=difficulty.speed_mult * adapt_spd,
        )

    def can_spawn_type(self, kind: str, enemies: list) -> bool:
        """Caps simultaneous specials/heavies to avoid unfair stacking."""
        caps = {"spitter": 3, "lurker": 2, "exploder": 3, "shielded": 3, "summoner": 2, "screamer": 2}
        cap = caps.get(kind)
        if cap is None:
            return True
        return sum(1 for e in enemies if not e.dead and e.kind == kind) < cap

    def pick_safe_spawn(
        self,
        arena: Arena,
        kind: str,
        player_x: float,
        player_y: float,
        cam_x: float,
        cam_y: float,
        view_w: float,
        view_h: float,
    ) -> tuple[float, float]:
        """Prefers safe distant spawn points (or behind player during AMBUSH waves)."""
        pts = arena.spawn_points or [(WORLD_W * 0.5, WORLD_H * 0.5)]
        # Guarantee outside safe radius (105px)
        safe = [p for p in pts if math.hypot(p[0] - player_x, p[1] - player_y) >= 105.0]
        if not safe:
            safe = pts

        # Prefer off-camera edge spawns when possible
        off_cam = [
            p for p in safe
            if not (cam_x + 8 <= p[0] <= cam_x + view_w - 8 and cam_y + 8 <= p[1] <= cam_y + view_h - 8)
        ]
        pool = off_cam if off_cam else safe

        if arena.biome.id == "bayou" and kind in ("drowned", "gator", "moccasin", "boss_bonejaw"):
            wp = [p for p in pool if arena.is_in_water(p[0], p[1])]
            if wp:
                pool = wp

        bx, by = self.rng.choice(pool)
        x = max(14.0, min(WORLD_W - 14.0, bx + self.rng.uniform(-6.0, 6.0)))
        y = max(16.0, min(WORLD_H - 14.0, by + self.rng.uniform(-6.0, 6.0)))
        return x, y

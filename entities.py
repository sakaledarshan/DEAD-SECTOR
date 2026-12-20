"""Gameplay entities: collision helpers, Player, Enemies (18 unique types), Projectiles, FX & Pickups."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import pygame

from settings import (
    ENEMY_SPECS,
    EnemySpec,
    GRENADE_FUSE,
    GRENADE_SPEED,
    OVERCHARGE_DURATION,
    PLAYER_BASE_MAX_HP,
    PLAYER_BASE_SPEED,
    PLAYER_DASH_COOLDOWN,
    PLAYER_DASH_DURATION,
    PLAYER_DASH_SPEED,
    PLAYER_MAX_GRENADES,
    PLAYER_RADIUS,
    PLAYER_START_GRENADES,
    WEAPONS,
    WORLD_H,
    WORLD_W,
    WeaponSpec,
)


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def resolve_circle_aabb(x: float, y: float, r: float, rect: pygame.Rect) -> tuple[float, float, bool]:
    """Pushes a circle out of an axis-aligned rectangle along the shortest axis."""
    nx = _clamp(x, rect.left, rect.right)
    ny = _clamp(y, rect.top, rect.bottom)
    dx = x - nx
    dy = y - ny
    d2 = dx * dx + dy * dy
    if d2 >= r * r:
        return x, y, False
    if d2 > 1e-6:
        d = math.sqrt(d2)
        push = r - d
        return x + (dx / d) * push, y + (dy / d) * push, True
    # Center is inside rect — eject along shallowest edge
    left_d = x - rect.left
    right_d = rect.right - x
    top_d = y - rect.top
    bot_d = rect.bottom - y
    m = min(left_d, right_d, top_d, bot_d)
    if m == left_d:
        return rect.left - r, y, True
    if m == right_d:
        return rect.right + r, y, True
    if m == top_d:
        return x, rect.top - r, True
    return x, rect.bottom + r, True


def resolve_circle_world(x: float, y: float, r: float, obstacles: list[pygame.Rect]) -> tuple[float, float, bool]:
    """Sliding collision resolution against arena bounds and all obstacle AABBs."""
    hit = False
    cx = _clamp(x, 12.0 + r, WORLD_W - 12.0 - r)
    cy = _clamp(y, 16.0 + r, WORLD_H - 12.0 - r)
    if cx != x or cy != y:
        hit = True
    x, y = cx, cy
    for _ in range(2):
        for obs in obstacles:
            x, y, collided = resolve_circle_aabb(x, y, r, obs)
            if collided:
                hit = True
        cx = _clamp(x, 12.0 + r, WORLD_W - 12.0 - r)
        cy = _clamp(y, 16.0 + r, WORLD_H - 12.0 - r)
        if cx != x or cy != y:
            hit = True
        x, y = cx, cy
    return x, y, hit


# ---------------------------------------------------------------------------
# Player
# ---------------------------------------------------------------------------

class Player:
    def __init__(self, x: float, y: float) -> None:
        self.x = x
        self.y = y
        self.vx = 0.0
        self.vy = 0.0
        self.radius = PLAYER_RADIUS
        self.aim_angle = 0.0
        self.facing_left = False

        self.max_hp = PLAYER_BASE_MAX_HP
        self.hp = PLAYER_BASE_MAX_HP
        self.speed_mult = 1.0
        self.reload_mult = 1.0
        self.damage_mult = 1.0

        self.weapon_idx = 0  # Always start with the Handgun (Pistol) in slot 1!
        self.loadout: list[WeaponSpec] = list(WEAPONS)
        self._crate_slot_toggle: int = 2
        self.evolved_weapons: dict[str, tuple[str, float]] = {}
        self.mags: list[int] = [w.mag_size for w in self.loadout]
        self.reserves: list[int] = [w.start_reserve for w in self.loadout]
        self.grenades = PLAYER_START_GRENADES
        self.max_grenades = PLAYER_MAX_GRENADES
        self.armor = 0
        self.kills_since_leech = 0

        self.fire_cd = 0.0
        self.reloading = False
        self.reload_timer = 0.0
        self.recoil = 0.0
        self.muzzle_flash = 0.0
        self.muzzle_pos = (x, y)
        self.swing_timer = 0.0
        self.swing_dur = 0.18
        self.swing_dir = 1
        self.swing_angle = 0.0

        self.dash_timer = 0.0
        self.dash_cd = 0.0
        self.dash_dir = (1.0, 0.0)
        self.iframe_timer = 0.0
        self.overcharge_timer = 0.0
        self.hurt_flash = 0.0

        self.anim_time = 0.0
        self.footprint_dist = 0.0
        self.footprint_side = 1
        self.hazard_tick = 0.0

        # Water wading & transition state
        self.in_water = False
        self.water_depth = 0.0          # 0.0 dry -> 1.0 waist-deep
        self.water_trans_timer = 0.0    # plunge-in / climb-out hop timer
        self.water_trans_dir = 0        # +1 entering, -1 exiting
        self.water_ripple_timer = 0.0
        self.water_wade_sfx = 0.0
        self.wet_timer = 0.0            # leaves damp footprints briefly after exiting
        self.water_warn_cd = 0.0
        self.chill_timer = 0.0          # applied by Frost Spider bites
        self.ice_vx = 0.0               # low-friction momentum on Frost Base ice sheets
        self.ice_vy = 0.0

    @property
    def weapon(self) -> WeaponSpec:
        return self.loadout[self.weapon_idx]

    @property
    def weapons(self) -> list[WeaponSpec]:
        return self.loadout

    def equip_weapon(self, spec: WeaponSpec, slot: int | None = None, keep_active: bool = False) -> int:
        """Adds or refills a WeaponSpec in the player's persistent run inventory.

        Never overwrites existing guns (Pistol, Shotgun, Rifle, Bat, or earlier crate finds).
        When `keep_active=True`, the player keeps holding their current gun until they
        select the new weapon from the Radial Weapon Wheel (`Q` / Middle-Click) or number keys.
        """
        for i, w in enumerate(self.loadout):
            if w.id == spec.id:
                if not keep_active:
                    self.weapon_idx = i
                self.mags[i] = spec.mag_size
                self.reserves[i] = min(spec.max_reserve, self.reserves[i] + spec.ammo_pickup * 2)
                return i
        if slot is None:
            # Grow the inventory dynamically so every found crate weapon stays accessible!
            self.loadout.append(spec)
            self.mags.append(spec.mag_size)
            self.reserves.append(spec.start_reserve)
            target = len(self.loadout) - 1
        else:
            target = max(0, min(len(self.loadout) - 1, slot))
            self.loadout[target] = spec
            self.mags[target] = spec.mag_size
            self.reserves[target] = spec.start_reserve
        if not keep_active:
            self.weapon_idx = target
            self.reloading = False
            self.reload_timer = 0.0
        return target

    @property
    def mag(self) -> int:
        return self.mags[self.weapon_idx]

    @mag.setter
    def mag(self, val: int) -> None:
        self.mags[self.weapon_idx] = val

    @property
    def reserve(self) -> int:
        return self.reserves[self.weapon_idx]

    @reserve.setter
    def reserve(self, val: int) -> None:
        self.reserves[self.weapon_idx] = val

    def switch_weapon(self, idx: int) -> bool:
        idx %= len(self.loadout)
        if idx == self.weapon_idx:
            return False
        self.weapon_idx = idx
        self.reloading = False
        self.reload_timer = 0.0
        self.fire_cd = max(0.0, min(self.fire_cd, 0.08))
        return True

    def start_reload(self) -> bool:
        w = self.weapon
        if w.is_melee or self.reloading or self.mag >= w.mag_size:
            return False
        if not w.infinite_reserve and self.reserve <= 0:
            return False
        self.reloading = True
        self.reload_timer = w.reload_time / max(0.4, self.reload_mult)
        return True

    def finish_reload(self) -> None:
        w = self.weapon
        needed = w.mag_size - self.mag
        if w.infinite_reserve:
            self.mag = w.mag_size
        else:
            take = min(needed, self.reserve)
            self.mag += take
            self.reserve -= take
        self.reloading = False
        self.reload_timer = 0.0

    def try_dash(self, move_dx: float, move_dy: float, cd_mult: float = 1.0, iframe_bonus: float = 0.0) -> bool:
        if self.dash_timer > 0 or self.dash_cd > 0:
            return False
        dist = math.hypot(move_dx, move_dy)
        if dist > 1e-5:
            self.dash_dir = (move_dx / dist, move_dy / dist)
        else:
            self.dash_dir = (math.cos(self.aim_angle), math.sin(self.aim_angle))
        self.dash_timer = PLAYER_DASH_DURATION
        self.dash_cd = max(0.25, PLAYER_DASH_COOLDOWN * cd_mult)
        self.iframe_timer = max(self.iframe_timer, PLAYER_DASH_DURATION + 0.06 + iframe_bonus)
        return True

    def damage(self, amount: int, iframe_bonus: float = 0.0) -> bool:
        if self.iframe_timer > 0 or self.hp <= 0:
            return False
        if self.armor > 0:
            self.armor -= 1
            self.iframe_timer = 0.45 + iframe_bonus
            self.hurt_flash = 0.12
            return False
        self.hp = max(0, self.hp - amount)
        self.iframe_timer = 0.65 + iframe_bonus
        self.hurt_flash = 0.18
        return True

    def refill_ammo(self) -> None:
        for i, w in enumerate(self.loadout):
            if w.infinite_reserve:
                self.mags[i] = w.mag_size
            else:
                self.reserves[i] = min(w.max_reserve, self.reserves[i] + w.ammo_pickup * 2)
                if self.mags[i] == 0:
                    take = min(w.mag_size, self.reserves[i])
                    self.mags[i] = take
                    self.reserves[i] -= take

    def damage_multiplier(self) -> float:
        return self.damage_mult * (2.0 if self.overcharge_timer > 0 else 1.0)


# ---------------------------------------------------------------------------
# Projectiles, Grenades, Particles, Casings, Pickups, Hazards, Shockwaves
# ---------------------------------------------------------------------------

@dataclass
class Bullet:
    x: float
    y: float
    vx: float
    vy: float
    damage: float
    knockback: float
    color: tuple[int, int, int]
    tracer_len: float
    life: float = 0.95
    prev_x: float = 0.0
    prev_y: float = 0.0
    pierce: int = 0
    hit_ids: set[int] = field(default_factory=set)
    is_crit: bool = False


@dataclass
class Grenade:
    x: float
    y: float
    vx: float
    vy: float
    z: float = 6.0
    vz: float = 95.0
    fuse: float = GRENADE_FUSE
    bounced: bool = False
    is_cluster: bool = False


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    color: tuple[int, int, int]
    size: int
    life: float
    max_life: float
    gravity: float = 0.0
    stamp_blood: bool = False


@dataclass
class ShellCasing:
    x: float
    y: float
    vx: float
    vy: float
    z: float
    vz: float
    color: tuple[int, int, int]
    life: float = 0.55
    angle: float = 0.0


@dataclass
class FloatingText:
    x: float
    y: float
    text: str
    color: tuple[int, int, int]
    life: float = 0.72
    vy: float = -24.0


@dataclass
class Pickup:
    x: float
    y: float
    kind: str  # "ammo", "medkit", "grenade", "overcharge"
    bob: float = 0.0
    life: float = 16.0


@dataclass
class TempAcidPuddle:
    x: float
    y: float
    radius: float
    life: float = 7.5
    max_life: float = 7.5


@dataclass
class Shockwave:
    x: float
    y: float
    radius: float
    max_radius: float
    speed: float
    color: tuple[int, int, int]
    damage: int = 1
    hit_player: bool = False


@dataclass
class WaterRipple:
    x: float
    y: float
    radius: float
    max_radius: float
    life: float
    max_life: float
    color: tuple[int, int, int] = (158, 196, 166)


@dataclass
class EnemyProjectile:
    x: float
    y: float
    vx: float
    vy: float
    kind: str              # "acid", "ice", "fire", "plasma"
    radius: float
    damage: int
    color: tuple[int, int, int]
    core_color: tuple[int, int, int]
    life: float = 2.0


@dataclass
class AmbientMote:
    x: float
    y: float
    vx: float
    vy: float
    color: tuple[int, int, int]
    size: int
    phase: float
    life: float
    max_life: float
    kind: str              # "ash", "spore", "firefly", "ember", "snow", "confetti", "dust", "drip"


@dataclass
class TempLavaPuddle:
    x: float
    y: float
    radius: float
    life: float = 4.0
    max_life: float = 4.0


@dataclass
class SlagWarning:
    x: float
    y: float
    radius: float = 28.0
    timer: float = 1.6
    max_timer: float = 1.6


@dataclass
class Cannonball:
    x: float
    y: float
    vx: float
    vy: float
    radius: float = 6.5
    damage: float = 130.0
    life: float = 2.6
    hit_ids: set[int] = field(default_factory=set)


@dataclass
class DustDevil:
    x: float
    y: float
    vx: float
    vy: float
    radius: float = 22.0
    life: float = 7.0
    phase: float = 0.0


@dataclass
class DynamiteStick:
    x: float
    y: float
    vx: float
    vy: float
    z: float = 8.0
    vz: float = 90.0
    fuse: float = 1.1


@dataclass
class SteamCone:
    x: float
    y: float
    dir_x: float
    dir_y: float
    length: float = 96.0
    life: float = 2.0


@dataclass
class AcidMortar:
    x: float
    y: float
    radius: float = 22.0
    timer: float = 1.05
    max_timer: float = 1.05


@dataclass
class TopHatBoomerang:
    x: float
    y: float
    vx: float
    vy: float
    owner: object
    life: float = 1.7
    returning: bool = False
    spin: float = 0.0


@dataclass
class CryoBeam:
    x0: float
    y0: float
    ang: float
    length: float = 220.0
    telegraph: float = 0.65
    active: float = 0.32
    hit_player: bool = False


# ---------------------------------------------------------------------------
# Enemy (all 18 unique behaviors)
# ---------------------------------------------------------------------------

class Enemy:
    def __init__(self, kind: str, x: float, y: float, hp_scale: float = 1.0, rng: random.Random | None = None) -> None:
        self.spec: EnemySpec = ENEMY_SPECS[kind]
        self.kind = kind
        self.x = x
        self.y = y
        self.vx = 0.0
        self.vy = 0.0
        self.kb_vx = 0.0
        self.kb_vy = 0.0
        self.radius = self.spec.radius
        self.max_hp = self.spec.hp * hp_scale
        self.hp = self.max_hp
        self.facing_angle = 0.0
        self.facing_left = False

        r = rng or random
        self.anim_time = r.uniform(0.0, 2.0)
        self.hit_flash = 0.0
        self.hazard_tick = 0.0
        self.attack_cd = r.uniform(0.3, 0.8)
        self.dead = False

        # Water wading, emergence & transition state
        self.in_water = False
        self.water_depth = 0.0
        self.water_trans_timer = 0.0
        self.water_trans_dir = 0
        self.water_ripple_timer = r.uniform(0.0, 0.35)
        self.emerge_timer = 0.0
        self.emerge_dur = 0.92
        self.emerge_splashed = False

        # Special AI states
        self.masked = self.spec.armor_front
        self.armor_hits = 0
        self.zigzag_phase = r.uniform(0.0, math.tau)
        self.flank_sign = r.choice((-1.0, 1.0))

        # Lunge / charge / stomp telegraphs
        self.state = "chase"   # "chase", "telegraph", "lunge", "spit"
        self.state_timer = r.uniform(1.6, 3.2)
        self.lunge_dir = (1.0, 0.0)
        self.stomp_pending = False
        self.stun_timer = 0.0
        self.ring_phase = 0
        self.phase2 = False
        self.witch_boost = 1.0
        self.lure_target: tuple[float, float] | None = None
        self.dynamite_cd = r.uniform(2.6, 5.2)
        self.rolled_explode = False
        # Boss state fields
        self.enraged = False
        self.armor_strip_timer = 0.0    # Specimen Zero hit by Steam Valve
        self.boss_submerged = False     # Old Bonejaw submerged ambush
        self.boss_airborne = False      # Alpha Wendigo Blizzard Leap
        self.leap_target = (x, y)
        self.boss_pattern = 0
        self.spiral_ang = 0.0
        self.trail_timer = 0.0
        # Elemental status timers (Phase 3 combos: burn, freeze, poison, shock)
        self.burn_timer = 0.0
        self.freeze_timer = 0.0
        self.poison_timer = 0.0
        self.shock_timer = 0.0
        self.elem_tick = 0.0
        self.wet_timer = 0.0
        self.status_tick = 0.0

    def take_damage(
        self,
        amount: float,
        kb_x: float,
        kb_y: float,
        hit_from_x: float | None = None,
        hit_from_y: float | None = None,
    ) -> tuple[float, bool, bool]:
        """Applies damage & knockback. Returns (actual_dmg, armored, mask_broke)."""
        armored = False
        mask_broke = False
        if self.armor_strip_timer > 0:
            amount *= 1.35
        elif self.kind == "boss_forgemaster" and self.phase2 and self.state == "chase":
            amount *= 1.5
        if self.stun_timer > 0:
            # Stunned chargers take crisp 1.5x crit damage!
            amount *= 1.5
        elif self.masked and hit_from_x is not None and hit_from_y is not None:
            # Check if hit came from the front cone (relative to enemy facing player/direction)
            fx = math.cos(self.facing_angle)
            fy = math.sin(self.facing_angle)
            ix = hit_from_x - self.x
            iy = hit_from_y - self.y
            d = math.hypot(ix, iy)
            if d > 1e-5:
                dot = (ix / d) * fx + (iy / d) * fy
                if dot > 0.15:
                    amount *= 0.5
                    armored = True
                    self.armor_hits += 1
                    if self.armor_hits >= 3:
                        self.masked = False
                        mask_broke = True

        self.hp -= amount
        self.hit_flash = 0.065  # ~2-4 frames crisp white flash
        kb_factor = 1.0 - self.spec.knockback_resist
        self.kb_vx += kb_x * kb_factor
        self.kb_vy += kb_y * kb_factor
        if self.hp <= 0:
            self.dead = True
        return amount, armored, mask_broke

    def update(
        self,
        dt: float,
        player_x: float,
        player_y: float,
        slow_mult: float,
        obstacles: list[pygame.Rect],
    ) -> tuple[bool, str | None, bool]:
        """Updates AI movement. Returns (spawn_stomp, shoot_kind, wall_stunned)."""
        self.anim_time += dt * (1.7 if self.state == "lunge" else 1.0)
        if self.hit_flash > 0:
            self.hit_flash = max(0.0, self.hit_flash - dt)
        if self.attack_cd > 0:
            self.attack_cd = max(0.0, self.attack_cd - dt)

        # Stunned recovery state (after dodging a charger into a wall!)
        if self.stun_timer > 0:
            self.stun_timer = max(0.0, self.stun_timer - dt)
            self.vx = 0.0
            self.vy = 0.0
            decay = math.exp(-10.5 * dt)
            self.kb_vx *= decay
            self.kb_vy *= decay
            self.x, self.y, _ = resolve_circle_world(self.x + self.kb_vx * dt, self.y + self.kb_vy * dt, self.radius, obstacles)
            return False, None, False

        if self.lure_target is not None and self.kind not in ("swamp_witch", "rattlesnake"):
            dx = self.lure_target[0] - self.x
            dy = self.lure_target[1] - self.y
        else:
            dx = player_x - self.x
            dy = player_y - self.y
        dist = math.hypot(dx, dy)
        if dist > 1e-5:
            nx, ny = dx / dist, dy / dist
        else:
            nx, ny = 1.0, 0.0

        speed = self.spec.speed * slow_mult * self.witch_boost
        if self.kind == "ringmaster" and self.phase2:
            speed *= 1.45
        elif self.kind == "boss_wrecker" and self.phase2:
            speed *= 1.30
        elif self.enraged:
            speed *= 1.30
        spawn_stomp = False
        shoot_kind: str | None = None
        wall_stunned = False

        # --- Distinct AI per signature enemy ---
        if self.kind == "bloated":
            self.state_timer -= dt
            if self.state == "chase":
                self.vx = nx * speed
                self.vy = ny * speed
                self.facing_angle = math.atan2(ny, nx)
                if 52 < dist < 175 and self.state_timer <= 0:
                    self.state = "spit"
                    self.state_timer = 0.45
                    self.lunge_dir = (nx, ny)
                    self.vx = 0.0
                    self.vy = 0.0
            else:
                self.vx = 0.0
                self.vy = 0.0
                self.facing_angle = math.atan2(ny, nx)
                if self.state_timer <= 0:
                    shoot_kind = "acid"
                    self.state = "chase"
                    self.state_timer = 3.2

        elif self.kind == "ice_brute":
            self.state_timer -= dt
            if self.state == "chase":
                self.vx = nx * speed
                self.vy = ny * speed
                self.facing_angle = math.atan2(ny, nx)
                if 60 < dist < 190 and self.state_timer <= 0:
                    self.state = "spit"
                    self.state_timer = 0.44
                    self.lunge_dir = (nx, ny)
                    self.vx = 0.0
                    self.vy = 0.0
            else:
                self.vx = 0.0
                self.vy = 0.0
                if self.state_timer <= 0:
                    shoot_kind = "ice"
                    self.state = "chase"
                    self.state_timer = 3.5

        elif self.kind == "gator":
            self.state_timer -= dt
            if self.state == "chase":
                self.vx = nx * speed
                self.vy = ny * speed
                self.facing_angle = math.atan2(ny, nx)
                if dist < 135 and self.state_timer <= 0:
                    self.state = "telegraph"
                    self.state_timer = 0.48
                    self.lunge_dir = (nx, ny)
                    self.vx = 0.0
                    self.vy = 0.0
            elif self.state == "telegraph":
                self.vx = 0.0
                self.vy = 0.0
                self.facing_angle = math.atan2(self.lunge_dir[1], self.lunge_dir[0])
                if self.state_timer <= 0:
                    self.state = "lunge"
                    self.state_timer = 0.42
            else:
                self.vx = self.lunge_dir[0] * 172.0 * slow_mult
                self.vy = self.lunge_dir[1] * 172.0 * slow_mult
                if self.state_timer <= 0:
                    self.state = "chase"
                    self.state_timer = 2.4

        elif self.kind == "strongman":
            self.state_timer -= dt
            if self.state == "chase":
                self.vx = nx * speed
                self.vy = ny * speed
                self.facing_angle = math.atan2(ny, nx)
                if dist < 120 and self.state_timer <= 0:
                    self.state = "telegraph"
                    self.state_timer = 0.52
                    self.lunge_dir = (nx, ny)
                    self.vx = 0.0
                    self.vy = 0.0
            elif self.state == "telegraph":
                self.vx = 0.0
                self.vy = 0.0
                if self.state_timer <= 0:
                    self.state = "lunge"
                    self.state_timer = 0.50
            else:
                self.vx = self.lunge_dir[0] * 138.0 * slow_mult
                self.vy = self.lunge_dir[1] * 138.0 * slow_mult
                if self.state_timer <= 0:
                    self.state = "chase"
                    self.state_timer = 3.0

        elif self.kind == "ringmaster":
            self.state_timer -= dt
            if self.state == "chase":
                self.vx = nx * speed
                self.vy = ny * speed
                self.facing_angle = math.atan2(ny, nx)
                if dist < 165 and self.state_timer <= 0:
                    self.ring_phase = (self.ring_phase + 1) % 2
                    if self.ring_phase == 1 and dist > 72:
                        self.state = "spit"
                        self.state_timer = 0.48
                    else:
                        self.state = "telegraph"
                        self.state_timer = 0.65
                    self.vx = 0.0
                    self.vy = 0.0
            elif self.state == "spit":
                self.vx = 0.0
                self.vy = 0.0
                self.facing_angle = math.atan2(ny, nx)
                if self.state_timer <= 0:
                    shoot_kind = "fire"
                    self.state = "chase"
                    self.state_timer = 2.6
            elif self.state == "telegraph":
                self.vx = 0.0
                self.vy = 0.0
                if self.state_timer <= 0:
                    spawn_stomp = True
                    self.state = "chase"
                    self.state_timer = 3.0

        elif self.kind == "juggernaut":
            self.state_timer -= dt
            self.vx = nx * speed
            self.vy = ny * speed
            self.facing_angle = math.atan2(ny, nx)
            if dist < 68 and self.state_timer <= 0:
                spawn_stomp = True
                self.state_timer = 4.0

        elif self.kind == "prospector":
            self.state_timer -= dt
            self.vx = nx * speed
            self.vy = ny * speed
            self.facing_angle = math.atan2(ny, nx)
            if dist < 72 and self.state_timer <= 0:
                spawn_stomp = True
                self.state_timer = 4.4

        elif self.kind == "electro_brute":
            self.state_timer -= dt
            if self.state == "chase":
                self.vx = nx * speed
                self.vy = ny * speed
                self.facing_angle = math.atan2(ny, nx)
                if self.state_timer <= 0:
                    if dist < 78:
                        spawn_stomp = True
                        self.state_timer = 3.8
                    elif dist < 210:
                        self.state = "spit"
                        self.state_timer = 0.42
                        self.vx = 0.0
                        self.vy = 0.0
            elif self.state == "spit":
                self.vx = 0.0
                self.vy = 0.0
                self.facing_angle = math.atan2(ny, nx)
                if self.state_timer <= 0:
                    shoot_kind = "plasma"
                    self.state = "chase"
                    self.state_timer = 3.2

        elif self.kind == "scorpion":
            self.state_timer -= dt
            if self.state == "chase":
                self.zigzag_phase += dt * 7.2
                perp_x, perp_y = -ny, nx
                zig = math.sin(self.zigzag_phase) * 0.42
                dx_s, dy_s = nx + perp_x * zig, ny + perp_y * zig
                dd = math.hypot(dx_s, dy_s)
                if dd > 1e-5:
                    self.vx = (dx_s / dd) * speed
                    self.vy = (dy_s / dd) * speed
                self.facing_angle = math.atan2(ny, nx)
                if dist < 110 and self.state_timer <= 0:
                    self.state = "telegraph"
                    self.state_timer = 0.36
                    self.lunge_dir = (nx, ny)
                    self.vx = 0.0
                    self.vy = 0.0
            elif self.state == "telegraph":
                self.vx = 0.0
                self.vy = 0.0
                self.facing_angle = math.atan2(self.lunge_dir[1], self.lunge_dir[0])
                if self.state_timer <= 0:
                    self.state = "lunge"
                    self.state_timer = 0.32
            else:
                self.vx = self.lunge_dir[0] * 162.0 * slow_mult
                self.vy = self.lunge_dir[1] * 162.0 * slow_mult
                if self.state_timer <= 0:
                    self.state = "chase"
                    self.state_timer = 2.0

        elif self.kind == "clown":
            # Erratic zigzag approach!
            self.zigzag_phase += dt * 5.8
            perp_x, perp_y = -ny, nx
            zig = math.sin(self.zigzag_phase) * 0.62
            dir_x = nx + perp_x * zig
            dir_y = ny + perp_y * zig
            dd = math.hypot(dir_x, dir_y)
            if dd > 1e-5:
                self.vx = (dir_x / dd) * speed
                self.vy = (dir_y / dd) * speed
            self.facing_angle = math.atan2(ny, nx)

        elif self.kind == "wolf":
            # Fast prowler flanker that locks eyes & POUNCES!
            self.state_timer -= dt
            if self.state == "chase":
                flank = min(0.55, max(0.0, (dist - 38.0) / 140.0)) * self.flank_sign
                dir_x = nx - ny * flank
                dir_y = ny + nx * flank
                dd = math.hypot(dir_x, dir_y)
                if dd > 1e-5:
                    self.vx = (dir_x / dd) * speed
                    self.vy = (dir_y / dd) * speed
                self.facing_angle = math.atan2(self.vy, self.vx)
                if 45 < dist < 118 and self.state_timer <= 0:
                    self.state = "telegraph"
                    self.state_timer = 0.32
                    self.lunge_dir = (nx, ny)
                    self.vx = 0.0
                    self.vy = 0.0
            elif self.state == "telegraph":
                self.vx = 0.0
                self.vy = 0.0
                self.facing_angle = math.atan2(self.lunge_dir[1], self.lunge_dir[0])
                if self.state_timer <= 0:
                    self.state = "lunge"
                    self.state_timer = 0.28
            else:
                self.vx = self.lunge_dir[0] * 188.0 * slow_mult
                self.vy = self.lunge_dir[1] * 188.0 * slow_mult
                if self.state_timer <= 0:
                    self.state = "chase"
                    self.state_timer = 2.6

        elif self.kind == "street_dog":
            self.state_timer -= dt
            if self.state == "chase":
                self.zigzag_phase += dt * 7.8
                zig = math.sin(self.zigzag_phase) * 0.45
                dir_x, dir_y = nx - ny * zig, ny + nx * zig
                dd = math.hypot(dir_x, dir_y)
                if dd > 1e-5:
                    self.vx, self.vy = (dir_x / dd) * speed, (dir_y / dd) * speed
                self.facing_angle = math.atan2(self.vy, self.vx)
                if 32 < dist < 96 and self.state_timer <= 0:
                    self.state = "telegraph"
                    self.state_timer = 0.26
                    self.lunge_dir = (nx, ny)
                    self.vx = 0.0
                    self.vy = 0.0
            elif self.state == "telegraph":
                self.vx = 0.0
                self.vy = 0.0
                self.facing_angle = math.atan2(self.lunge_dir[1], self.lunge_dir[0])
                if self.state_timer <= 0:
                    self.state = "lunge"
                    self.state_timer = 0.26
            else:
                self.vx = self.lunge_dir[0] * 176.0 * slow_mult
                self.vy = self.lunge_dir[1] * 176.0 * slow_mult
                if self.state_timer <= 0:
                    self.state = "chase"
                    self.state_timer = 2.1

        elif self.kind in ("lab_rat", "sewer_rat"):
            self.zigzag_phase += dt * 11.0
            flank = math.sin(self.zigzag_phase) * 0.65
            dir_x, dir_y = nx - ny * flank, ny + nx * flank
            dd = math.hypot(dir_x, dir_y)
            if dd > 1e-5:
                self.vx, self.vy = (dir_x / dd) * speed, (dir_y / dd) * speed
            self.facing_angle = math.atan2(self.vy, self.vx)

        elif self.kind == "moccasin":
            self.state_timer -= dt
            self.zigzag_phase += dt * 8.5
            if self.state == "chase":
                zig = math.sin(self.zigzag_phase) * 0.52
                dir_x, dir_y = nx - ny * zig, ny + nx * zig
                dd = math.hypot(dir_x, dir_y)
                if dd > 1e-5:
                    self.vx, self.vy = (dir_x / dd) * speed, (dir_y / dd) * speed
                self.facing_angle = math.atan2(self.vy, self.vx)
                if dist < 92 and self.state_timer <= 0:
                    self.state = "telegraph"
                    self.state_timer = 0.24
                    self.lunge_dir = (nx, ny)
                    self.vx = 0.0
                    self.vy = 0.0
            elif self.state == "telegraph":
                self.vx = 0.0
                self.vy = 0.0
                if self.state_timer <= 0:
                    self.state = "lunge"
                    self.state_timer = 0.28
            else:
                self.vx = self.lunge_dir[0] * 170.0 * slow_mult
                self.vy = self.lunge_dir[1] * 170.0 * slow_mult
                if self.state_timer <= 0:
                    self.state = "chase"
                    self.state_timer = 2.0

        elif self.kind == "rattlesnake":
            self.state_timer -= dt
            if self.state == "chase":
                self.facing_angle = math.atan2(ny, nx)
                if dist <= 85.0 and self.state_timer <= 0:
                    self.state = "telegraph"
                    self.state_timer = 0.28
                    self.lunge_dir = (nx, ny)
                    self.vx = 0.0
                    self.vy = 0.0
                elif dist > 110.0:
                    self.vx = nx * speed * 0.45
                    self.vy = ny * speed * 0.45
                else:
                    self.vx = 0.0
                    self.vy = 0.0
            elif self.state == "telegraph":
                self.vx = 0.0
                self.vy = 0.0
                if self.state_timer <= 0:
                    self.state = "lunge"
                    self.state_timer = 0.30
            else:
                self.vx = self.lunge_dir[0] * 185.0 * slow_mult
                self.vy = self.lunge_dir[1] * 185.0 * slow_mult
                if self.state_timer <= 0:
                    self.state = "chase"
                    self.state_timer = 2.3

        elif self.kind == "swamp_witch":
            # Keeps distance near water's edge while buffing nearby Drowned/Bog zombies!
            self.facing_angle = math.atan2(ny, nx)
            if dist < 96.0:
                self.vx = -nx * speed * 0.75
                self.vy = -ny * speed * 0.75
            elif dist > 152.0:
                self.vx = nx * speed * 0.65
                self.vy = ny * speed * 0.65
            else:
                self.zigzag_phase += dt * 1.8
                s = math.sin(self.zigzag_phase)
                self.vx = -ny * speed * 0.45 * s
                self.vy = nx * speed * 0.45 * s

        elif self.kind == "cinder_beetle":
            self.state_timer -= dt
            if self.state == "chase":
                self.vx = nx * speed
                self.vy = ny * speed
                self.facing_angle = math.atan2(ny, nx)
                if dist < 130.0 and self.state_timer <= 0:
                    self.state = "telegraph"
                    self.state_timer = 0.36
                    self.lunge_dir = (nx, ny)
                    self.vx = 0.0
                    self.vy = 0.0
            elif self.state == "telegraph":
                self.vx = 0.0
                self.vy = 0.0
                if self.state_timer <= 0:
                    self.state = "lunge"
                    self.state_timer = 0.56
            else:
                self.vx = self.lunge_dir[0] * 172.0 * slow_mult
                self.vy = self.lunge_dir[1] * 172.0 * slow_mult
                if self.state_timer <= 0:
                    self.state = "chase"
                    self.state_timer = 2.2

        elif self.kind == "frost_spider":
            self.zigzag_phase += dt * 9.0
            flank = math.sin(self.zigzag_phase) * 0.40
            dir_x, dir_y = nx - ny * flank, ny + nx * flank
            dd = math.hypot(dir_x, dir_y)
            if dd > 1e-5:
                self.vx, self.vy = (dir_x / dd) * speed, (dir_y / dd) * speed
            self.facing_angle = math.atan2(self.vy, self.vx)

        elif self.kind == "outlaw":
            self.dynamite_cd -= dt
            self.vx = nx * speed
            self.vy = ny * speed
            self.facing_angle = math.atan2(ny, nx)
            if 64.0 < dist < 185.0 and self.dynamite_cd <= 0:
                shoot_kind = "dynamite"
                self.dynamite_cd = 5.4

        # --- 6 New Special Infected AI Controllers ---
        elif self.kind == "spitter":
            self.state_timer -= dt
            self.facing_angle = math.atan2(ny, nx)
            if dist < 96.0:
                self.vx, self.vy = -nx * speed * 0.7, -ny * speed * 0.7
            elif dist > 165.0:
                self.vx, self.vy = nx * speed, ny * speed
            else:
                self.vx = self.vy = 0.0
            if dist < 195.0 and self.state_timer <= 0:
                shoot_kind = "acid"
                self.state_timer = 2.9

        elif self.kind == "lurker":
            self.state_timer -= dt
            if self.state == "chase":
                self.vx, self.vy = nx * speed, ny * speed
                self.facing_angle = math.atan2(ny, nx)
                if 36.0 < dist < 110.0 and self.state_timer <= 0:
                    self.state = "telegraph"
                    self.state_timer = 0.34
                    self.lunge_dir = (nx, ny)
                    self.vx = self.vy = 0.0
            elif self.state == "telegraph":
                self.vx = self.vy = 0.0
                if self.state_timer <= 0:
                    self.state = "lunge"
                    self.state_timer = 0.32
            else:
                self.vx = self.lunge_dir[0] * 195.0 * slow_mult
                self.vy = self.lunge_dir[1] * 195.0 * slow_mult
                if self.state_timer <= 0:
                    self.state = "chase"
                    self.state_timer = 2.4

        elif self.kind == "summoner":
            self.state_timer -= dt
            self.facing_angle = math.atan2(ny, nx)
            if dist < 110.0:
                self.vx, self.vy = -nx * speed * 0.6, -ny * speed * 0.6
            elif dist > 180.0:
                self.vx, self.vy = nx * speed * 0.7, ny * speed * 0.7
            else:
                self.vx = self.vy = 0.0
            if self.state_timer <= 0:
                shoot_kind = "summon_minion"
                self.state_timer = 5.6

        elif self.kind == "screamer":
            self.state_timer -= dt
            self.facing_angle = math.atan2(ny, nx)
            self.vx, self.vy = nx * speed * 0.85, ny * speed * 0.85
            if dist < 170.0 and self.state_timer <= 0:
                shoot_kind = "scream_horde"
                self.state_timer = 7.5

        # --- 8 Unique Sector Boss AI Controllers ---
        elif self.kind == "boss_wrecker":
            self.state_timer -= dt
            if self.state == "chase":
                self.vx, self.vy = nx * speed, ny * speed
                self.facing_angle = math.atan2(ny, nx)
                if self.state_timer <= 0:
                    self.boss_pattern = (self.boss_pattern + 1) % 2
                    if self.boss_pattern == 0:
                        self.state = "telegraph"
                        self.state_timer = 0.55
                        self.lunge_dir = (nx, ny)
                    else:
                        self.state = "spit"
                        self.state_timer = 0.60
                    self.vx = self.vy = 0.0
            elif self.state == "telegraph":
                self.vx = self.vy = 0.0
                self.facing_angle = math.atan2(self.lunge_dir[1], self.lunge_dir[0])
                if self.state_timer <= 0:
                    self.state = "lunge"
                    self.state_timer = 0.65
            elif self.state == "lunge":
                self.vx = self.lunge_dir[0] * (182.0 if not self.phase2 else 210.0)
                self.vy = self.lunge_dir[1] * (182.0 if not self.phase2 else 210.0)
                if self.state_timer <= 0:
                    self.state = "chase"
                    self.state_timer = 1.9 if not self.phase2 else 1.4
            elif self.state == "spit":
                self.vx = self.vy = 0.0
                self.facing_angle = math.atan2(ny, nx)
                if self.state_timer <= 0:
                    shoot_kind = "debris"
                    self.state = "chase"
                    self.state_timer = 2.1 if not self.phase2 else 1.5

        elif self.kind == "boss_specimen_zero":
            self.state_timer -= dt
            self.vx, self.vy = nx * speed, ny * speed
            self.facing_angle = math.atan2(ny, nx)
            if self.state_timer <= 0:
                self.boss_pattern = (self.boss_pattern + 1) % 2
                shoot_kind = "mortar" if self.boss_pattern == 0 else "mitosis"
                self.state_timer = 3.2 if not self.phase2 else 2.5

        elif self.kind == "boss_bonejaw":
            self.state_timer -= dt
            if self.state == "chase":
                self.vx, self.vy = nx * speed, ny * speed
                self.facing_angle = math.atan2(ny, nx)
                if self.state_timer <= 0:
                    self.boss_pattern = (self.boss_pattern + 1) % 2
                    if self.boss_pattern == 0:
                        self.state = "submerged"
                        self.boss_submerged = True
                        self.state_timer = 1.45
                        shoot_kind = "dive_start"
                    else:
                        shoot_kind = "tail_wave"
                        self.state_timer = 2.8 if not self.phase2 else 2.2
            elif self.state == "submerged":
                self.vx, self.vy = nx * 135.0, ny * 135.0
                self.facing_angle = math.atan2(ny, nx)
                if self.state_timer <= 0 or dist < 24.0:
                    self.boss_submerged = False
                    self.state = "recover"
                    self.state_timer = 1.15
                    shoot_kind = "dive_ambush"
            elif self.state == "recover":
                self.vx = self.vy = 0.0
                if self.state_timer <= 0:
                    self.state = "chase"
                    self.state_timer = 2.2 if not self.phase2 else 1.5

        elif self.kind == "boss_forgemaster":
            self.state_timer -= dt
            self.spiral_ang += dt * 3.2
            self.vx, self.vy = nx * speed * 0.72, ny * speed * 0.72
            self.facing_angle = math.atan2(ny, nx)
            if self.state_timer <= 0:
                self.boss_pattern = (self.boss_pattern + 1) % 3
                shoot_kind = ("molten_sweep", "slag_rain", "cinder_ring")[self.boss_pattern]
                self.state_timer = 2.8 if not self.phase2 else 1.85

        elif self.kind == "boss_wendigo":
            self.state_timer -= dt
            if self.state == "chase":
                self.vx, self.vy = nx * speed, ny * speed
                self.facing_angle = math.atan2(ny, nx)
                if self.state_timer <= 0:
                    self.boss_pattern = (self.boss_pattern + 1) % 2
                    if self.boss_pattern == 0:
                        self.state = "airborne"
                        self.boss_airborne = True
                        self.leap_target = (player_x, player_y)
                        self.state_timer = 0.80
                        self.vx = self.vy = 0.0
                    else:
                        shoot_kind = "cryo_beam"
                        self.state_timer = 2.8 if not self.phase2 else 2.2
            elif self.state == "airborne":
                self.vx = self.vy = 0.0
                if self.state_timer <= 0:
                    self.boss_airborne = False
                    self.x, self.y, _ = resolve_circle_world(self.leap_target[0], self.leap_target[1], self.radius, obstacles)
                    shoot_kind = "ice_slam"
                    self.state = "chase"
                    self.state_timer = 2.4 if not self.phase2 else 1.7

        elif self.kind == "boss_deadeye":
            self.state_timer -= dt
            self.facing_angle = math.atan2(ny, nx)
            if dist < 110.0:
                self.vx, self.vy = -nx * speed * 0.65, -ny * speed * 0.65
            elif dist > 180.0:
                self.vx, self.vy = nx * speed * 0.85, ny * speed * 0.85
            else:
                self.zigzag_phase += dt * 2.2
                self.vx = -ny * speed * 0.55 * math.sin(self.zigzag_phase)
                self.vy = nx * speed * 0.55 * math.sin(self.zigzag_phase)
            if self.state_timer <= 0:
                shoot_kind = "deadeye_burst"
                self.state_timer = 2.1 if not self.enraged else 1.3

        elif self.kind == "boss_boomer":
            self.state_timer -= dt
            self.vx, self.vy = nx * speed, ny * speed
            self.facing_angle = math.atan2(ny, nx)
            if self.state_timer <= 0:
                shoot_kind = "boomer_tnt"
                self.state_timer = 3.0 if not self.enraged else 1.85

        elif self.kind == "boss_conductor":
            self.state_timer -= dt
            self.vx, self.vy = nx * speed * 0.82, ny * speed * 0.82
            self.facing_angle = math.atan2(ny, nx)
            if self.state_timer <= 0:
                self.boss_pattern = (self.boss_pattern + 1) % 3
                shoot_kind = ("rail_overload", "plasma_fan", "express_summon")[self.boss_pattern]
                self.state_timer = 3.0 if not self.phase2 else 2.2

        else:
            self.vx = nx * speed
            self.vy = ny * speed
            self.facing_angle = math.atan2(ny, nx)

        self.facing_left = math.cos(self.facing_angle) < -0.05

        # Combine steering velocity + decaying knockback
        total_vx = self.vx + self.kb_vx
        total_vy = self.vy + self.kb_vy
        decay = math.exp(-10.5 * dt)
        self.kb_vx *= decay
        self.kb_vy *= decay

        new_x = self.x + total_vx * dt
        new_y = self.y + total_vy * dt
        self.x, self.y, hit_wall = resolve_circle_world(new_x, new_y, self.radius, obstacles)
        if hit_wall and self.state == "lunge":
            # Nuclear Throne style counterplay: dodging a charger into a wall STUNS it!
            self.state = "chase"
            self.state_timer = 2.2
            self.stun_timer = 1.25
            wall_stunned = True

        return spawn_stomp, shoot_kind, wall_stunned


def apply_enemy_separation(enemies: list[Enemy], obstacles: list[pygame.Rect]) -> None:
    """Circle-vs-circle separation steering so hordes stay solid and never stack into one sprite."""
    n = len(enemies)
    for _ in range(2):
        for i in range(n):
            a = enemies[i]
            for j in range(i + 1, n):
                b = enemies[j]
                dx = b.x - a.x
                dy = b.y - a.y
                min_d = a.radius + b.radius + 1.0
                d2 = dx * dx + dy * dy
                if d2 < min_d * min_d:
                    if d2 > 1e-5:
                        d = math.sqrt(d2)
                        nx, ny = dx / d, dy / d
                    else:
                        nx, ny = 1.0, 0.0
                        d = 0.0
                    push = (min_d - d) * 0.48
                    a.x -= nx * push
                    a.y -= ny * push
                    b.x += nx * push
                    b.y += ny * push
        for e in enemies:
            e.x, e.y, _ = resolve_circle_world(e.x, e.y, e.radius, obstacles)


def resolve_player_enemy_collisions(
    player: Player,
    enemies: list[Enemy],
    obstacles: list[pygame.Rect],
) -> None:
    """Solid circle-vs-circle separation so player and enemies never phase through each other."""
    if player.dash_timer > 0 or not enemies:
        return
    for _ in range(4):
        for e in enemies:
            if e.dead or (e.emerge_timer > e.emerge_dur * 0.72):
                continue
            dx = e.x - player.x
            dy = e.y - player.y
            min_d = player.radius + e.radius + 0.5
            d2 = dx * dx + dy * dy
            if d2 < min_d * min_d:
                if d2 > 1e-5:
                    d = math.sqrt(d2)
                    nx, ny = dx / d, dy / d
                else:
                    nx, ny = 1.0, 0.0
                    d = 0.0
                overlap = min_d - d
                # Heavier enemies resist displacement slightly more than shamblers
                e_share = 0.62 * (1.0 - 0.5 * e.spec.knockback_resist)
                p_share = 1.0 - e_share
                ex, ey, e_hit = resolve_circle_world(
                    e.x + nx * overlap * e_share,
                    e.y + ny * overlap * e_share,
                    e.radius,
                    obstacles,
                )
                e.x, e.y = ex, ey
                # If enemy is pinned against a wall, push player out by the remaining overlap
                rem_dx = e.x - player.x
                rem_dy = e.y - player.y
                rem_d = math.hypot(rem_dx, rem_dy)
                if e_hit and rem_d < min_d:
                    rnx, rny = (rem_dx / rem_d, rem_dy / rem_d) if rem_d > 1e-5 else (nx, ny)
                    px, py, _ = resolve_circle_world(
                        player.x - rnx * (min_d - rem_d),
                        player.y - rny * (min_d - rem_d),
                        player.radius,
                        obstacles,
                    )
                else:
                    px, py, _ = resolve_circle_world(
                        player.x - nx * overlap * p_share,
                        player.y - ny * overlap * p_share,
                        player.radius,
                        obstacles,
                    )
                player.x, player.y = px, py


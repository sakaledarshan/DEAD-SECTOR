"""DEAD SECTOR — Native PC 16-bit top-down zombie wave-shooter (Python + pygame-ce)."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import random
import sys

import pygame

from animation_system import AnimationLibrary
from camera import Camera
from colorblind import apply_colorblind_filter
from combat import apply_enemy_separation_fast
from gpu_presenter import GPUPresenter, HAS_MODERNGL
from lighting_normals import BIOME_COLOR_GRADES, find_dominant_light, shade_sprite_with_normal
from data_tables import (
    DIFFICULTIES,
    EXTRA_WEAPONS,
    PERKS,
    PerkSpec,
    SURVIVORS,
    WEAPON_EVOLUTIONS,
    daily_seed_info,
)
from debug_overlay import draw_debug_overlay
from screens import (
    META_UPGRADE_DEFS,
    SUPPLY_SHOP_ITEMS,
    WEAPON_UNLOCK_COSTS,
    draw_meta_hub,
    draw_options_screen,
    draw_run_summary,
    draw_supply_shop_bar,
    draw_victory_screen,
    meta_upgrade_cost,
)
from level_debug_overlay import draw_level_debug_overlay
from level_validator import format_report_line
from deployables import AutoTurret, DecoyBeacon, ProximityMine, draw_deployables, update_turrets
from director import AIDirector
from environment_fx import EnvironmentFX
from event_bus import (
    EV_BARREL_EXPLODED,
    EV_BOSS_KILLED,
    EV_ENEMY_KILLED,
    EV_HIT_LANDED,
    EV_PERK_TAKEN,
    EV_PLAYER_HIT,
    EV_RUN_ENDED,
    EV_WAVE_CLEARED,
    EV_WAVE_STARTED,
    EV_WEAPON_FIRED,
    EventBus,
)
from flow_field import FlowField
from game_states import GameStateMachine
from input_handler import InputHandler, VK_LBUTTON, win_mouse_down
from meta import MetaProgressTracker
from perks import PerkManager
from pool import ObjectPool
from renderer import LightingRenderer
from resource_manager import ResourceManager
from save_system import load_save_data, persist_save_data
from spawner import WaveSpawner
from weapon_wheel import draw_weapon_wheel, wheel_slice_index

from assets_gen import AssetBank, build_assets
from audio_gen import AudioBank
from biomes import Arena, ExplosiveBarrel, biome_for_wave, build_arena, build_wave_queue
from boss_arena import build_boss_arena
from boss_intro import BOSS_INTRO_SPECS, BossIntroController, get_boss_intro_spec
from entities import (
    AcidMortar,
    AmbientMote,
    Bullet,
    Cannonball,
    CryoBeam,
    DustDevil,
    DynamiteStick,
    Enemy,
    EnemyProjectile,
    FloatingText,
    Grenade,
    Particle,
    Pickup,
    Player,
    ShellCasing,
    Shockwave,
    SlagWarning,
    SteamCone,
    TempAcidPuddle,
    TempLavaPuddle,
    TopHatBoomerang,
    WaterRipple,
    apply_enemy_separation,
    resolve_circle_world,
    resolve_player_enemy_collisions,
)
from hud import (
    draw_boss_edge_indicators,
    draw_boss_health_bar,
    draw_boss_intro_banner,
    draw_boss_title_card,
    draw_crosshair,
    draw_enemy_status_pips,
    draw_hurt_vignette,
    draw_fps_counter,
    draw_game_over,
    draw_hud,
    draw_pause_overlay,
    draw_title_screen,
    draw_tutorial_hint,
    draw_wave_clear,
    draw_wave_start_banner,
)
from settings import (
    BARREL_EXPLODE_DAMAGE,
    BARREL_EXPLODE_RADIUS,
    BIOMES,
    BOSS_DISPLAY_NAMES,
    COLOR_ACID,
    COLOR_BLOOD,
    COLOR_BLOOD_BRIGHT,
    COLOR_CYAN,
    COLOR_GOLD,
    COLOR_GRAY,
    COLOR_GREEN,
    COLOR_ORANGE,
    COLOR_RED_BRIGHT,
    COLOR_WHITE,
    COLOR_YELLOW,
    FPS,
    GAME_TITLE,
    GRENADE_DAMAGE,
    GRENADE_KNOCKBACK,
    GRENADE_RADIUS,
    GRENADE_SPEED,
    HIGHSCORE_FILE,
    HUD_H,
    MAX_DT,
    OUTLINE,
    OVERCHARGE_DURATION,
    PLAY_H,
    PLAYER_DASH_SPEED,
    PLAYER_BASE_SPEED,
    PLAYER_MAX_GRENADES,
    WEAPONS,
    STATE_BOSS_INTRO,
    STATE_GAME_OVER,
    STATE_META_HUB,
    STATE_OPTIONS,
    STATE_PAUSED,
    STATE_PLAYING,
    STATE_TITLE,
    STATE_VICTORY,
    STATE_WAVE_CLEAR,
    UPGRADES,
    UpgradeSpec,
    VIRTUAL_H,
    VIRTUAL_W,
    WINDOW_H,
    WINDOW_W,
    WORLD_H,
    WORLD_W,
)


class DeadSectorGame:
    def __init__(self, headless: bool = False, force_software: bool = False, crt: bool = False) -> None:
        self.headless = headless
        if headless:
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
            os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

        pygame.init()
        pygame.display.set_caption(GAME_TITLE)

        self.fullscreen = False
        self.window_size = (WINDOW_W, WINDOW_H)
        if headless:
            self.window_size = (VIRTUAL_W, VIRTUAL_H)
            self.screen = pygame.display.set_mode(self.window_size)
        else:
            info = pygame.display.Info()
            max_w = info.current_w - 40 if info.current_w > 480 else WINDOW_W
            max_h = info.current_h - 80 if info.current_h > 270 else WINDOW_H
            self.window_size = (min(WINDOW_W, max_w), min(WINDOW_H, max_h))
            self._use_gl_window = (not force_software) and HAS_MODERNGL
            if self._use_gl_window:
                try:
                    self.screen = pygame.display.set_mode(self.window_size, pygame.RESIZABLE | pygame.OPENGL | pygame.DOUBLEBUF)
                except Exception:
                    self._use_gl_window = False
                    self.screen = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
            else:
                self.screen = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)

        # Crisp nearest-neighbor virtual canvas & dedicated lighting surface
        self.canvas = pygame.Surface((VIRTUAL_W, VIRTUAL_H))
        self.play_view = pygame.Surface((VIRTUAL_W, PLAY_H))
        self.light_surf = pygame.Surface((VIRTUAL_W, PLAY_H))

        self.clock = pygame.time.Clock()
        self.rng = random.Random()
        self.assets: AssetBank = build_assets()
        self.resources = ResourceManager("assets")
        self.audio = AudioBank()
        self.input = InputHandler(headless=headless)
        self.camera = Camera(WORLD_W, WORLD_H)
        self.lighting = LightingRenderer(VIRTUAL_W, PLAY_H)
        self.presenter = GPUPresenter(VIRTUAL_W, VIRTUAL_H, use_gpu=(not headless and not force_software))
        if not headless and getattr(self, "_use_gl_window", False) and self.presenter.backend != "opengl":
            self._use_gl_window = False
            self.screen = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
        self.presenter.settings.crt_scanlines = crt
        self.anim_lib = AnimationLibrary("data/animations.json")
        self.chroma_pulse: float = 0.0
        self.slowmo_timer: float = 0.0
        self.env_fx = EnvironmentFX(VIRTUAL_W, PLAY_H)
        self.wave_banner_timer: float = 0.0
        self.spawner = WaveSpawner(self.rng)
        self.bus = EventBus()
        self.save = load_save_data()
        self.meta = MetaProgressTracker(self.bus, self.save)
        self.director = AIDirector(self.rng)
        self.flow = FlowField(WORLD_W, WORLD_H)
        self.perks = PerkManager(self.rng)
        self.difficulty = DIFFICULTIES[1]  # NORMAL default
        self.turrets: list[AutoTurret] = []
        self.mines: list[ProximityMine] = []
        self.decoys: list[DecoyBeacon] = []
        self.banish_mode: bool = False
        self.boss_rush: bool = False
        self.weapon_wheel_open: bool = False
        self.weapon_wheel_hover: int = -1
        self._run_ended_emitted: bool = False
        self.meta_tab: int = 0
        self.meta_tab_rects: list[pygame.Rect] = []
        self.meta_buy_actions: list[tuple[pygame.Rect, str, str]] = []
        self.meta_back_rect = pygame.Rect(0, 0, 0, 0)
        self.title_meta_rect = pygame.Rect(0, 0, 0, 0)
        self.shop_actions: list[tuple[pygame.Rect, str, int]] = []
        self.selected_diff_idx: int = 1
        self.selected_survivor_idx: int = 0
        self.daily_mode: bool = False
        self.daily_modifier: str = ""
        self.victory_shown: bool = False
        self.options_return_state: str = STATE_TITLE
        self.options_actions: list[tuple[pygame.Rect, str, int]] = []
        self.options_back_rect = pygame.Rect(0, 0, 0, 0)
        self.victory_cont_rect = pygame.Rect(0, 0, 0, 0)
        self.victory_title_rect = pygame.Rect(0, 0, 0, 0)
        self.title_diff_rect = pygame.Rect(0, 0, 0, 0)
        self.title_surv_rect = pygame.Rect(0, 0, 0, 0)
        self.title_daily_rect = pygame.Rect(0, 0, 0, 0)
        self.title_opt_rect = pygame.Rect(0, 0, 0, 0)
        self._apply_audio_settings()
        self._wave_damage_taken: int = 0
        self._wave_start_time: float = 0.0
        self.wave_clear_bonus_txt: str = ""
        self._heartbeat_cd: float = 0.0
        self.death_fx: list[list] = []  # lightweight 3-frame collapse [x, y, spr, t, max_t]
        self.show_debug: bool = False
        self.show_level_debug: bool = False
        self.pressure_points: list[tuple[float, float]] = []
        self.custom_seed: int | None = None
        self.fsm = GameStateMachine(STATE_TITLE)
        self.bullet_pool: ObjectPool[Bullet] = ObjectPool(256)
        self.particle_pool: ObjectPool[Particle] = ObjectPool(512)
        self.casing_pool: ObjectPool[ShellCasing] = ObjectPool(256)

        self.high_score = self.save.high_score
        self._run_start_best = self.high_score
        self.new_best = False
        self.running = True
        self.time = 0.0

        # Scaling / letterbox cache for exact mouse conversion
        self.view_scale = 1.0
        self.view_offset_x = 0
        self.view_offset_y = 0

        # State machine
        self.state = STATE_TITLE
        self.selected_biome_idx = 0
        self.start_biome_idx = 0
        self.wave_num = 1
        self.score = 0
        self.kills = 0

        # Simulation containers
        self.arena: Arena = build_arena(BIOMES[0].id, self.assets, seed=42)
        self.player = Player(*self.arena.player_spawn)
        self.enemies: list[Enemy] = []
        self.bullets: list[Bullet] = []
        self.grenades: list[Grenade] = []
        self.particles: list[Particle] = []
        self.casings: list[ShellCasing] = []
        self.texts: list[FloatingText] = []
        self.pickups: list[Pickup] = []
        self.temp_acids: list[TempAcidPuddle] = []
        self.shockwaves: list[Shockwave] = []
        self.ripples: list[WaterRipple] = []
        self.enemy_projectiles: list[EnemyProjectile] = []
        self.ambient_motes: list[AmbientMote] = []
        self.ambient_spawn_timer = 0.0
        self.blast_flashes: list[tuple[float, float, float]] = []
        self._enemy_glow_blits: list[tuple[pygame.Surface, int, int]] = []
        self._norm_lights: list[tuple[float, float, float, tuple[int, int, int]]] = []
        # Biome signature interactive mechanics state
        self.temp_lavas: list[TempLavaPuddle] = []
        self.slag_warnings: list[SlagWarning] = []
        self.slag_cd: float = 12.0
        self.steam_cones: list[SteamCone] = []
        self.cannonballs: list[Cannonball] = []
        self.dust_devils: list[DustDevil] = []
        self.dust_devil_cd: float = 9.0
        self.dynamites: list[DynamiteStick] = []
        self.fog_timer: float = 10.0
        self.fog_active: float = 0.0
        self.fog_x: float = -160.0
        self.blizzard_timer: float = 11.0
        self.blizzard_active: float = 0.0
        self.blizzard_dir: float = -1.0
        self.train_timer: float = 14.0
        self.train_warn: float = 0.0
        self.train_active: bool = False
        self.train_x: float = -260.0
        self._subway_train_spr: pygame.Surface | None = None
        self._subway_train_loaded: bool = False
        self.alarm_sfx_cd: float = 0.0
        # 8-Biome Boss system state
        self.boss_intro = BossIntroController()
        self.boss_intro_timer: float = 0.0
        self.boss_intro_name: str = ""
        self.boss_intro_pos: tuple[float, float] = (WORLD_W * 0.5, WORLD_H * 0.5)
        self.acid_mortars: list[AcidMortar] = []
        self.boomerangs: list[TopHatBoomerang] = []
        self.cryo_beams: list[CryoBeam] = []
        self.boss_blackout: bool = False

        self.spawn_queue: list[str] = []
        self.spawn_timer = 0.0
        self.wave_clear_choices: list[UpgradeSpec] = []
        self.title_card_rects: list[pygame.Rect] = []
        self.title_play_rect = pygame.Rect(0, 0, 0, 0)
        self.perk_rects: list[pygame.Rect] = []
        self.over_retry_rect = pygame.Rect(0, 0, 0, 0)
        self.over_title_rect = pygame.Rect(0, 0, 0, 0)

        # Camera & game feel
        self.cam_x = 0.0
        self.cam_y = 0.0
        self.shake = 0.0
        self.recoil_ox = 0.0
        self.recoil_oy = 0.0
        self.combo = 0
        self.combo_timer = 0.0
        self.hitstop = 0.0
        self.muzzle_world_light = 0.0
        self.fire_anim_t = 0.0
        self.mouse_virt = (VIRTUAL_W // 2 + 40, VIRTUAL_H // 2)
        self.mouse_left_down = False
        self.shoot_buffer = 0.0
        self.pending_shoot = False
        self.wait_mouse_release = False
        self.auto_fire = False

        self._setup_title_demo(self.selected_biome_idx)

    # ------------------------------------------------------------------
    # Coordinate mapping & display scaling
    # ------------------------------------------------------------------

    def _live_window_size(self) -> tuple[int, int]:
        if self.headless:
            return self.screen.get_size()
        try:
            w, h = pygame.display.get_window_size()
            if w > 0 and h > 0:
                return w, h
        except Exception:
            pass
        return self.screen.get_size()

    def _update_letterbox(self) -> None:
        sw, sh = self._live_window_size()
        self.camera.integer_scaling = (self.save.settings.get("scaling_mode", "integer") == "integer")
        self.camera.update_letterbox(sw, sh)
        self.view_scale = self.camera.view_scale
        self.view_offset_x = self.camera.view_offset_x
        self.view_offset_y = self.camera.view_offset_y

    def screen_to_virtual(self, sx: int, sy: int) -> tuple[float, float]:
        sw, sh = self._live_window_size()
        vx, vy = self.camera.screen_to_virtual(sx, sy, sw, sh)
        self.view_scale = self.camera.view_scale
        self.view_offset_x = self.camera.view_offset_x
        self.view_offset_y = self.camera.view_offset_y
        return vx, vy

    def virtual_to_world(self, vx: float, vy: float) -> tuple[float, float]:
        return vx + self.cam_x, (vy - HUD_H) + self.cam_y

    def toggle_fullscreen(self) -> None:
        if self.headless:
            return
        self.fullscreen = not self.fullscreen
        if getattr(self, "_use_gl_window", False):
            # Prefer SDL2's native context-preserving fullscreen toggle (no GL context loss!)
            try:
                pygame.display.toggle_fullscreen()
                self._update_letterbox()
                return
            except Exception:
                pass
            self.screen = pygame.display.set_mode(
                (0, 0) if self.fullscreen else self.window_size,
                (pygame.FULLSCREEN if self.fullscreen else pygame.RESIZABLE) | pygame.OPENGL | pygame.DOUBLEBUF,
            )
            self.presenter.reinit_gl()
            if self.presenter.backend != "opengl":
                self._use_gl_window = False
                self.screen = pygame.display.set_mode(
                    (0, 0) if self.fullscreen else self.window_size,
                    pygame.FULLSCREEN if self.fullscreen else pygame.RESIZABLE,
                )
        else:
            if self.fullscreen:
                self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            else:
                self.screen = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
        self._update_letterbox()

    # ------------------------------------------------------------------
    # Setup / Wave / Biome lifecycle
    # ------------------------------------------------------------------

    def _setup_title_demo(self, biome_idx: int) -> None:
        self.selected_biome_idx = biome_idx % len(BIOMES)
        biome = BIOMES[self.selected_biome_idx]
        self.arena = build_arena(biome.id, self.assets, seed=100 + self.selected_biome_idx)
        self.player = Player(*self.arena.player_spawn)
        self.player.aim_angle = 0.0
        self.enemies = []
        self.bullets = []
        self.grenades = []
        self.particles = []
        self.casings = []
        self.texts = []
        self.pickups = []
        self.temp_acids = []
        self.shockwaves = []
        self.ripples = []
        self.enemy_projectiles = []
        self.ambient_motes = []
        self.blast_flashes = []
        # Populate iconic zombies for the live animated title backdrop
        demo_q = build_wave_queue(biome.id, 4, random.Random(77 + biome_idx))
        for i, kind in enumerate(demo_q[:14]):
            sp = self.arena.spawn_points[i % len(self.arena.spawn_points)]
            ox = self.rng.uniform(-24, 24)
            oy = self.rng.uniform(-18, 18)
            x, y, _ = resolve_circle_world(sp[0] + ox, sp[1] + oy, 8.0, self.arena.obstacles)
            en = Enemy(kind, x, y, hp_scale=1.0, rng=self.rng)
            if self.arena.is_in_water(en.x, en.y + 3):
                en.in_water = True
                en.water_depth = 1.0
            self.enemies.append(en)
        self.cam_x = max(0.0, min(WORLD_W - VIRTUAL_W, self.player.x - VIRTUAL_W * 0.44))
        self.cam_y = max(0.0, min(WORLD_H - PLAY_H, self.player.y - PLAY_H * 0.50))

    def start_new_run(self) -> None:
        self.start_biome_idx = self.selected_biome_idx
        self.wave_num = 1
        self.score = 0
        self.kills = 0
        self._run_start_best = max(self.high_score, self.save.high_score)
        self.new_best = False
        self.shake = 0.0
        self.recoil_ox = 0.0
        self.recoil_oy = 0.0
        self.combo = 0
        self.combo_timer = 0.0
        self.hitstop = 0.0
        self.muzzle_world_light = 0.0
        self.mouse_left_down = False
        self.shoot_buffer = 0.0
        self.pending_shoot = False
        self.wait_mouse_release = True
        self.meta.reset_run()
        self.perks.reset(start_cash=self.save.meta_upgrades.get("start_cash", 0) * 20)
        self.turrets.clear()
        self.mines.clear()
        self.decoys.clear()
        self.banish_mode = False
        self.boss_rush = False
        self.weapon_wheel_open = False
        self.weapon_wheel_hover = -1
        self._run_ended_emitted = False
        self.victory_shown = False
        self.difficulty = DIFFICULTIES[self.selected_diff_idx % len(DIFFICULTIES)]
        if self.daily_mode:
            _, d_seed, d_mod = daily_seed_info()
            self.custom_seed = d_seed
            self.rng.seed(d_seed)
            self.daily_modifier = d_mod
        else:
            self.daily_modifier = ""
        self.player = Player(*self.arena.player_spawn)
        # Apply selected Survivor stats & passive
        surv = SURVIVORS[self.selected_survivor_idx % len(SURVIVORS)]
        if surv.id not in self.save.unlocked_characters:
            surv = SURVIVORS[0]
        all_w = {w.id: w for w in (*WEAPONS, *EXTRA_WEAPONS)}
        if surv.start_weapon in all_w and surv.start_weapon != "pistol":
            self.player.equip_weapon(all_w[surv.start_weapon], slot=1, keep_active=True)
        # Always start every run holding the Handgun (Pistol) in slot 1!
        self.player.weapon_idx = 0
        self.player.max_hp = max(3, self.player.max_hp + surv.hp_bonus)
        self.player.speed_mult *= surv.speed_mult
        if surv.id == "breacher":
            self.perks.mods.knockback_mult += 0.35
        elif surv.id == "scout":
            self.perks.mods.dash_cd_mult = max(0.35, self.perks.mods.dash_cd_mult * 0.80)
        elif surv.id == "pyro":
            self.perks.mods.burn_chance = min(1.0, self.perks.mods.burn_chance + 0.30)
        # Apply daily modifier
        if self.daily_modifier == "INSTANT RELOAD":
            self.perks.mods.reload_mult += 1.5
        elif self.daily_modifier == "EXPLOSIVE DAY":
            self.perks.mods.barrel_bonus += 2
            self.perks.mods.blast_dmg_mult += 0.45
        elif self.daily_modifier == "CRIT FRENZY":
            self.perks.mods.crit_chance = min(0.85, self.perks.mods.crit_chance + 0.35)
        elif self.daily_modifier == "FAST RUNNERS":
            self.perks.mods.speed_mult += 0.18
        # Apply permanent meta upgrades safely
        self.player.max_hp += min(6, self.save.meta_upgrades.get("max_hp", 0))
        self.player.hp = self.player.max_hp
        self.player.max_grenades = PLAYER_MAX_GRENADES
        self.player.grenades = min(self.player.max_grenades, self.player.grenades + self.save.meta_upgrades.get("start_grenades", 0))
        self.perks.mods.luck_mult += 0.12 * self.save.meta_upgrades.get("loot_luck", 0)
        self.perks.mods.xp_mult += 0.15 * self.save.meta_upgrades.get("xp_gain", 0)
        self._load_biome_for_wave(self.wave_num, reset_pos=True)
        self._start_wave(self.wave_num)
        self.state = STATE_PLAYING
        if not self.headless:
            self.mouse_virt = self.screen_to_virtual(*pygame.mouse.get_pos())
        self.audio.start_ambient()
        pygame.mouse.set_visible(False)

    def _load_biome_for_wave(self, wave_num: int, reset_pos: bool = True) -> None:
        biome = biome_for_wave(wave_num, self.start_biome_idx)
        use_seed = self.custom_seed if self.custom_seed is not None else (wave_num * 37 + self.start_biome_idx * 13)
        if wave_num % 3 == 0:
            self.arena = build_boss_arena(biome.id, self.assets, seed=use_seed)
        else:
            self.arena = build_arena(biome.id, self.assets, seed=use_seed)
        if reset_pos:
            self.player.x, self.player.y = self.arena.player_spawn
        self.bullets.clear()
        self.grenades.clear()
        self.particles.clear()
        self.casings.clear()
        self.temp_acids.clear()
        self.shockwaves.clear()
        self.ripples.clear()
        self.enemy_projectiles.clear()
        self.ambient_motes.clear()
        self.blast_flashes.clear()
        self.temp_lavas.clear()
        self.slag_warnings.clear()
        self.steam_cones.clear()
        self.cannonballs.clear()
        self.dust_devils.clear()
        self.dynamites.clear()
        self.slag_cd = 12.0
        self.dust_devil_cd = 9.0
        self.fog_timer = 10.0
        self.fog_active = 0.0
        self.blizzard_timer = 11.0
        self.blizzard_active = 0.0
        self.train_timer = 14.0
        self.train_warn = 0.0
        self.train_active = False
        self.train_x = -260.0
        self.alarm_sfx_cd = 0.0
        self.boss_intro.reset()
        self.boss_intro_timer = 0.0
        self.boss_intro_name = ""
        self.acid_mortars.clear()
        self.boomerangs.clear()
        self.cryo_beams.clear()
        self.boss_blackout = False
        self.pickups.clear()
        # Spawn any LDtk-placed SecretStash loot crates (risk/reward flank-pocket finds!)
        for stx, sty, st_loot in getattr(self.arena, "secret_stashes", ()):
            if not any(ob.collidepoint(stx, sty) for ob in self.arena.obstacles):
                self.pickups.append(Pickup(stx, sty, st_loot))
        self._seed_ambient(16)
        self.enemies.clear()
        self.texts.clear()
        self.flow.bake_obstacles(self.arena.obstacles)
        self.cam_x = max(0.0, min(WORLD_W - VIRTUAL_W, self.player.x - VIRTUAL_W * 0.5))
        self.cam_y = max(0.0, min(WORLD_H - PLAY_H, self.player.y - PLAY_H * 0.5))

    def _start_wave(self, wave_num: int) -> None:
        self.wave_num = wave_num
        self._wave_damage_taken = 0
        self._wave_start_time = self.time
        biome = biome_for_wave(wave_num, self.start_biome_idx)
        is_boss_wave = (wave_num % 3 == 0)
        self.spawn_queue = self.director.build_queue(biome.id, wave_num, self.difficulty, is_boss_wave)
        self.spawn_timer = 0.25
        self.wave_banner_timer = 1.9
        self.bus.emit(EV_WAVE_STARTED, wave=wave_num, biome=biome.id, identity=self.director.wave_identity)
        ident = self.director.wave_identity
        tag = f"WAVE {wave_num:02d}!" if ident == "STANDARD" else f"WAVE {wave_num:02d}: {ident}!"
        self.texts.append(FloatingText(self.player.x, self.player.y - 22, tag, COLOR_GOLD, life=1.2))
        # FUEL RICH (barrel_bonus): spawn extra explosive barrels in clear spots!
        extra_b = self.perks.mods.barrel_bonus
        for _ in range(extra_b):
            for _try in range(12):
                bx = self.rng.uniform(44.0, WORLD_W - 44.0)
                by = self.rng.uniform(56.0, WORLD_H - 44.0)
                if math.hypot(bx - self.player.x, by - self.player.y) > 48.0 and not any(ob.collidepoint(bx, by) for ob in self.arena.obstacles):
                    self.arena.barrels.append(ExplosiveBarrel(bx, by))
                    break

    def _apply_audio_settings(self) -> None:
        st = self.save.settings
        self.audio.master_volume = max(0.0, min(1.0, float(st.get("master_volume", 0.85))))
        self.audio.sfx_volume = max(0.0, min(1.0, float(st.get("sfx_volume", 0.90))))
        self.audio.music_volume = max(0.0, min(1.0, float(st.get("music_volume", 0.55))))
        self.audio.set_ambient_volume(0.32)

    def _adjust_option(self, key: str, delta: int) -> None:
        st = self.save.settings
        if key in ("master_volume", "sfx_volume", "music_volume", "screen_shake_pct"):
            cur = float(st.get(key, 1.0))
            st[key] = round(max(0.0, min(1.5 if key == "screen_shake_pct" else 1.0, cur + delta * 0.10)), 2)
            self._apply_audio_settings()
        elif key == "damage_numbers":
            st["damage_numbers"] = not bool(st.get("damage_numbers", True))
        elif key == "colorblind_mode":
            modes = ("none", "protanopia", "deuteranopia", "tritanopia")
            cur = str(st.get("colorblind_mode", "none"))
            idx = modes.index(cur) if cur in modes else 0
            st["colorblind_mode"] = modes[(idx + delta) % len(modes)]
        elif key == "scaling_mode":
            st["scaling_mode"] = "fit" if st.get("scaling_mode", "integer") == "integer" else "integer"
            self._update_letterbox()
        elif key == "crt":
            self.presenter.settings.crt_scanlines = not self.presenter.settings.crt_scanlines
        persist_save_data(self.save)
        self.audio.play("ui_hover", 0.7)

    def _check_weapon_evolutions(self) -> None:
        p = self.player
        for w in p.loadout:
            if w.id in p.evolved_weapons:
                continue
            for (wid, tag), (ev_name, dmg_m, _) in WEAPON_EVOLUTIONS.items():
                if wid == w.id and self.perks.mods.tags.get(tag, 0) >= 1:
                    p.evolved_weapons[w.id] = (ev_name, dmg_m)
                    self.audio.play("level_up", 0.85)
                    self.texts.append(FloatingText(p.x, p.y - 26, f"EVOLVED: {ev_name}!", COLOR_GOLD, life=1.6))
                    break

    def _player_damage_mult(self) -> float:
        ov = 2.0 if self.player.overcharge_timer > 0 else 1.0
        ev = self.player.evolved_weapons.get(self.player.weapon.id)
        ev_m = ev[1] if ev is not None else 1.0
        return self.player.damage_mult * self.perks.mods.damage_mult * ov * ev_m

    def _player_speed_mult(self) -> float:
        return min(2.2, self.player.speed_mult * self.perks.mods.speed_mult)

    def _player_reload_mult(self) -> float:
        return min(3.2, self.player.reload_mult * self.perks.mods.reload_mult)

    def _sync_player_from_perks(self, old_hp_bonus: int = 0, old_armor: int = 0) -> None:
        m = self.perks.mods
        p = self.player
        delta_hp = m.max_hp_bonus - old_hp_bonus
        if delta_hp > 0:
            p.max_hp = min(20, p.max_hp + delta_hp)
            p.hp = p.max_hp
        delta_arm = m.armor - old_armor
        if delta_arm > 0:
            p.armor += delta_arm
        p.max_grenades = PLAYER_MAX_GRENADES + m.max_grenades_bonus

    def _apply_perk_choice(self, upg: UpgradeSpec | PerkSpec) -> None:
        """Applies a drafted perk (PerkModifiers is the single source of truth) without advancing wave."""
        old_hp_b = self.perks.mods.max_hp_bonus
        old_arm = self.perks.mods.armor
        if isinstance(upg, PerkSpec):
            self.perks.apply(upg)
            self.bus.emit(EV_PERK_TAKEN, id=upg.id, category=upg.category)
            self._sync_player_from_perks(old_hp_b, old_arm)
            if upg.stat_key == "supply":
                self.player.refill_ammo()
                self.player.grenades = min(self.player.max_grenades, self.player.grenades + 2)
            elif upg.stat_key == "max_grenades":
                self.player.grenades = min(self.player.max_grenades, self.player.grenades + int(upg.stat_val))
            elif upg.stat_key == "turret_charge" and len(self.turrets) == 0:
                self._deploy_turret()
            self._check_weapon_evolutions()
        else:
            # Fallback UpgradeSpec mapped straight through PerkModifiers
            if upg.id == "hp_up":
                self.perks.mods.max_hp_bonus += 2
            elif upg.id == "reload":
                self.perks.mods.reload_mult += 0.20
            elif upg.id == "speed":
                self.perks.mods.speed_mult += 0.15
            elif upg.id == "damage":
                self.perks.mods.damage_mult += 0.25
            elif upg.id == "supply":
                self.player.refill_ammo()
                self.player.grenades = min(self.player.max_grenades, self.player.grenades + 2)
            self._sync_player_from_perks(old_hp_b, old_arm)

    def start_boss_rush(self) -> None:
        """Boss Rush mode: fight all 8 sector bosses back-to-back with a stocked radial wheel!"""
        self.daily_mode = False
        self.start_new_run()
        self.boss_rush = True
        self.wave_num = 3
        self.player.max_hp += 4
        self.player.hp = self.player.max_hp
        self.player.grenades = self.player.max_grenades
        for w in EXTRA_WEAPONS[:3]:  # SMG, Revolver, Double Barrel stocked in radial wheel!
            self.player.equip_weapon(w, keep_active=True)
        self._load_biome_for_wave(self.wave_num, reset_pos=True)
        self._start_wave(self.wave_num)

    def _apply_upgrade(self, upg: UpgradeSpec | PerkSpec) -> None:
        self.audio.play("pickup", 0.9)
        self._apply_perk_choice(upg)
        self.banish_mode = False

        next_wave = self.wave_num + (3 if self.boss_rush else 1)
        if self.boss_rush:
            self.player.hp = self.player.max_hp
        cur_biome = biome_for_wave(self.wave_num, self.start_biome_idx)
        nxt_biome = biome_for_wave(next_wave, self.start_biome_idx)
        if nxt_biome.id != cur_biome.id:
            self._load_biome_for_wave(next_wave, reset_pos=True)
        self._start_wave(next_wave)
        self.state = STATE_PLAYING
        self.wait_mouse_release = True
        pygame.mouse.set_visible(False)

    def _place_mine(self) -> bool:
        if self.perks.mods.mine_charges <= 0:
            return False
        self.perks.mods.mine_charges -= 1
        self.mines.append(ProximityMine(self.player.x, self.player.y + 4))
        self.audio.play("reload", 0.72)
        self.texts.append(FloatingText(self.player.x, self.player.y - 16, "MINE SET!", COLOR_ORANGE, life=0.65))
        return True

    def _deploy_turret(self) -> bool:
        if self.perks.mods.turret_charges <= 0:
            return False
        self.perks.mods.turret_charges -= 1
        tx, ty, _ = resolve_circle_world(self.player.x + 18.0, self.player.y, 8.0, self.arena.obstacles)
        self.turrets.append(AutoTurret(tx, ty))
        self.audio.play("pickup", 0.80)
        self.texts.append(FloatingText(tx, ty - 16, "TURRET DEPLOYED!", COLOR_CYAN, life=0.80))
        return True

    def _try_player_dash(self, mx: float, my: float) -> bool:
        p = self.player
        m = self.perks.mods
        if not p.try_dash(mx, my, cd_mult=m.dash_cd_mult, iframe_bonus=m.dash_iframe):
            return False
        self.audio.play("dash", 0.68)
        self._spawn_dust(p.x, p.y + 4, 8)
        if m.dash_reload and not p.weapon.is_melee:
            needed = p.weapon.mag_size - p.mag
            add = max(1, (needed + 1) // 2) if needed > 0 else 0
            if add > 0:
                if p.weapon.infinite_reserve:
                    p.mag = min(p.weapon.mag_size, p.mag + add)
                else:
                    take = min(add, p.reserve)
                    p.mag += take
                    p.reserve -= take
                if p.mag == p.weapon.mag_size:
                    p.reloading = False
                self.texts.append(FloatingText(p.x, p.y - 18, "SLIDE RELOAD!", COLOR_CYAN, life=0.60))
        if m.flame_dash:
            self.temp_lavas.append(TempLavaPuddle(p.x, p.y + 2, radius=14.0, life=2.6, max_life=2.6))
        return True

    def _hurt_player(self, amount: int, source_pos: tuple[float, float] | None = None, is_hazard: bool = False) -> bool:
        """Unified damage path applying armor, iframe_bonus, hazard_resist, thorns & second_wind."""
        p = self.player
        m = self.perks.mods
        if p.iframe_timer > 0 or p.hp <= 0:
            return False
        eff_amt = amount
        if is_hazard and m.hazard_resist > 0.0:
            if self.rng.random() < m.hazard_resist:
                self.texts.append(FloatingText(p.x, p.y - 18, "RESIST!", COLOR_GREEN, life=0.50))
                p.iframe_timer = 0.45 + m.iframe_bonus
                return False
            eff_amt = max(1, int(round(amount * (1.0 - m.hazard_resist * 0.5))))
        if p.armor > 0:
            p.damage(eff_amt, iframe_bonus=m.iframe_bonus)
            self.audio.play("armor", 0.78)
            self.texts.append(FloatingText(p.x, p.y - 18, "ARMOR BLOCK!", COLOR_CYAN, life=0.65))
            return False
        took = p.damage(eff_amt, iframe_bonus=m.iframe_bonus)
        if not took:
            return False
        self.bus.emit(EV_PLAYER_HIT, damage=eff_amt)
        self._wave_damage_taken += eff_amt
        self.pressure_points.append((p.x, p.y))
        self.chroma_pulse = max(self.chroma_pulse, 0.75)
        self.camera.add_trauma(0.42)
        if m.thorns > 0.0:
            for e in self.enemies:
                if not e.dead and math.hypot(e.x - p.x, e.y - p.y) <= 56.0:
                    e.take_damage(m.thorns, 0.0, 0.0)
                    if e.dead:
                        self._on_enemy_killed(e)
        if p.hp <= 0 and m.revives > 0:
            m.revives -= 1
            p.hp = max(2, p.max_hp // 2)
            p.iframe_timer = 2.0
            self.shockwaves.append(Shockwave(p.x, p.y, 6.0, 110.0, 260.0, 0, COLOR_GOLD))
            self.audio.play("wave_clear", 0.90)
            self.texts.append(FloatingText(p.x, p.y - 24, "SECOND WIND!", COLOR_GOLD, life=1.4))
            for e in self.enemies:
                if not e.dead and math.hypot(e.x - p.x, e.y - p.y) <= 92.0:
                    e.take_damage(55.0, 0.0, 0.0)
                    if e.dead:
                        self._on_enemy_killed(e)
        return True

    def _trigger_chain_lightning(self, src_x: float, src_y: float, skip_enemy, base_dmg: float, max_jumps: int = 2) -> None:
        hit_set = {id(skip_enemy)}
        cx, cy = src_x, src_y
        for _ in range(max_jumps):
            best = None
            best_d2 = 76.0 * 76.0
            for o in self.enemies:
                if o.dead or id(o) in hit_set:
                    continue
                d2 = (o.x - cx) ** 2 + (o.y - cy) ** 2
                if d2 < best_d2:
                    best_d2 = d2
                    best = o
            if best is None:
                break
            hit_set.add(id(best))
            dmg = base_dmg * (2.0 if (self.perks.mods.wet_shock and (best.in_water or best.wet_timer > 0)) else 1.0)
            self.bus.emit(EV_HIT_LANDED, damage=dmg, crit=False, weapon="shock_chain", count_hit=False)
            best.take_damage(dmg, 0.0, 0.0)
            best.shock_timer = max(best.shock_timer, 0.45)
            self.particles.append(Particle((cx + best.x) * 0.5, (cy + best.y) * 0.5 - 4, 0, -10, COLOR_CYAN, 3, 0.14, 0.14))
            cx, cy = best.x, best.y
            if best.dead:
                self._on_enemy_killed(best)

    def _apply_hit_perks(self, e: Enemy, base_dmg: float, is_melee: bool = False) -> tuple[float, bool]:
        """Applies crit, boss_mult, exec_mult, melee_mult, shatter_mult & elemental procs."""
        m = self.perks.mods
        dmg = base_dmg
        if is_melee:
            dmg *= m.melee_mult
        if e.spec.boss:
            dmg *= m.boss_mult
        if m.exec_mult > 0.0 and e.max_hp > 0 and (e.hp / e.max_hp) <= 0.35:
            dmg *= (1.0 + m.exec_mult)
        if m.shatter_mult > 0.0 and e.freeze_timer > 0.0:
            dmg *= (1.0 + m.shatter_mult)
        is_crit = self.rng.random() < m.crit_chance
        if is_crit:
            dmg *= m.crit_mult
        # Elemental procs
        if m.burn_chance > 0.0 and self.rng.random() < m.burn_chance:
            e.burn_timer = max(e.burn_timer, 3.0)
        if m.freeze_chance > 0.0 and self.rng.random() < m.freeze_chance:
            e.freeze_timer = max(e.freeze_timer, 2.4)
        if m.poison_chance > 0.0 and self.rng.random() < m.poison_chance:
            e.poison_timer = max(e.poison_timer, 3.5)
        shock_proc = m.shock_chance > 0.0 and self.rng.random() < m.shock_chance
        if shock_proc or (is_crit and m.crit_chain):
            e.shock_timer = max(e.shock_timer, 0.55)
            if m.wet_shock and (e.in_water or e.wet_timer > 0):
                dmg *= 2.0
            self._trigger_chain_lightning(e.x, e.y, e, base_dmg * 0.45, max_jumps=2 if is_crit and m.crit_chain else 1)
        elif m.wet_shock and (e.in_water or e.wet_timer > 0) and e.shock_timer > 0:
            dmg *= 2.0
        return dmg, is_crit

    # ------------------------------------------------------------------
    # Combat actions
    # ------------------------------------------------------------------

    def _spawn_water_splash(self, x: float, y: float, entering: bool = True, volume: float = 0.72) -> None:
        """Spawns foamy droplet burst + concentric expanding water ripples for wading/transitions."""
        self.audio.play("splash", volume)
        self.ripples.append(WaterRipple(x, y + 3, 4.0, 20.0 if entering else 16.0, 0.52, 0.52, (192, 224, 196)))
        self.ripples.append(WaterRipple(x, y + 3, 2.0, 13.0, 0.36, 0.36, (132, 178, 138)))
        count = 14 if entering else 9
        for _ in range(count):
            a = self.rng.uniform(0, math.tau)
            sp = self.rng.uniform(22, 68 if entering else 48)
            col = self.rng.choice(((196, 226, 202), (146, 188, 152), (104, 146, 102)))
            lf = self.rng.uniform(0.22, 0.42)
            self.particles.append(
                Particle(x, y + 1, math.cos(a) * sp, math.sin(a) * sp - (18.0 if entering else 10.0), col, self.rng.choice((1, 2)), lf, lf, gravity=135.0)
            )

    def _fire_weapon(self) -> None:
        if self.weapon_wheel_open:
            return
        p = self.player
        if p.in_water:
            if p.water_warn_cd <= 0:
                p.water_warn_cd = 0.9
                self.texts.append(FloatingText(p.x, p.y - 18, "NO WEAPON IN WATER!", (136, 222, 238), life=0.68))
            return
        w = p.weapon
        if p.reloading or p.fire_cd > 0:
            return
        if w.is_melee:
            self._swing_melee()
            return
        if p.mag <= 0:
            if p.start_reload():
                self.audio.play("reload", 0.7)
            return

        p.mag -= 1
        p.fire_cd = 1.0 / max(0.25, w.fire_rate * self.perks.mods.fire_rate_mult)
        p.recoil = 1.0
        p.muzzle_flash = 0.075
        self.muzzle_world_light = 0.095
        self.shake = max(self.shake, w.shake * float(self.save.settings.get("screen_shake_pct", 1.0)))
        self.audio.play(w.id, 0.82 if w.id != "shotgun" else 0.92)
        self.bus.emit(EV_WEAPON_FIRED, weapon=w.id, count=1)

        # Compute gun muzzle world position & directional camera recoil!
        cos_a = math.cos(p.aim_angle)
        sin_a = math.sin(p.aim_angle)
        recoil_kick = 4.2 if w.id == "shotgun" else (1.8 if w.id == "rifle" else 1.2)
        self.recoil_ox -= cos_a * recoil_kick
        self.recoil_oy -= sin_a * recoil_kick
        mx = p.x + cos_a * w.muzzle_len
        my = (p.y - 3) + sin_a * w.muzzle_len
        p.muzzle_pos = (mx, my)

        dmg_each = w.damage * self._player_damage_mult()
        kb_each = w.knockback * self.perks.mods.knockback_mult
        pierce_n = self.perks.mods.pierce
        half_spread = math.radians(w.spread_deg) * 0.5

        evolved = p.weapon.id in p.evolved_weapons
        tr_col = COLOR_CYAN if evolved else w.tracer_color
        for _ in range(w.pellets):
            ang = p.aim_angle + self.rng.uniform(-half_spread, half_spread)
            vx = math.cos(ang) * w.bullet_speed
            vy = math.sin(ang) * w.bullet_speed
            self.bullets.append(
                Bullet(
                    x=mx, y=my, vx=vx, vy=vy,
                    damage=dmg_each, knockback=kb_each,
                    color=tr_col, tracer_len=w.tracer_len * (1.25 if evolved else 1.0),
                    prev_x=mx, prev_y=my, pierce=pierce_n,
                )
            )

        # Fiery muzzle sparks
        for _ in range(6 if w.pellets > 1 else 3):
            sa = p.aim_angle + self.rng.uniform(-0.55, 0.55)
            sp = self.rng.uniform(70, 185)
            self.particles.append(
                Particle(
                    mx, my, math.cos(sa) * sp, math.sin(sa) * sp,
                    self.rng.choice((COLOR_YELLOW, COLOR_ORANGE, (255, 248, 212))),
                    self.rng.choice((1, 2)),
                    life=self.rng.uniform(0.06, 0.14), max_life=0.14,
                )
            )

        # Brass/red shell casing ejection!
        side = -1.0 if not p.facing_left else 1.0
        ej_ang = p.aim_angle + side * self.rng.uniform(1.15, 1.85)
        ej_sp = self.rng.uniform(34, 62)
        self.casings.append(
            ShellCasing(
                x=p.x + cos_a * 4, y=p.y - 2,
                vx=math.cos(ej_ang) * ej_sp, vy=math.sin(ej_ang) * ej_sp,
                z=6.0, vz=self.rng.uniform(46, 72),
                color=w.casing_color,
            )
        )

        # Auto-reload when magazine hits zero
        if p.mag == 0 and (w.infinite_reserve or p.reserve > 0):
            if p.start_reload():
                self.audio.play("reload", 0.65)

    def _swing_melee(self) -> None:
        """Executes a wide sweeping spiked-bat melee arc hitting multiple creatures & barrels."""
        p = self.player
        w = p.weapon
        p.fire_cd = 1.0 / max(0.25, w.fire_rate * self.perks.mods.fire_rate_mult)
        p.swing_dur = 0.19
        p.swing_timer = p.swing_dur
        p.swing_dir *= -1
        p.swing_angle = p.aim_angle
        self.audio.play("bat_swing", 0.78)
        self.bus.emit(EV_WEAPON_FIRED, weapon=w.id, count=1)

        half_arc = math.radians(w.melee_arc_deg) * 0.5
        dmg = w.damage * self._player_damage_mult()
        hit_any = False

        # Smash explosive barrels / canisters within melee arc
        for bar in self.arena.barrels:
            if not bar.alive:
                continue
            dx, dy = bar.x - p.x, bar.y - p.y
            d = math.hypot(dx, dy)
            if d <= w.melee_range + bar.radius:
                ang_diff = abs((math.atan2(dy, dx) - p.swing_angle + math.pi) % math.tau - math.pi)
                if ang_diff <= half_arc:
                    bar.hp -= dmg
                    bar.flash = 0.08
                    hit_any = True
                    if bar.hp <= 0:
                        bar.alive = False
                        self._explode(bar.x, bar.y, BARREL_EXPLODE_RADIUS, BARREL_EXPLODE_DAMAGE, 230.0, source="barrel")

        # Cleave all enemies inside the sweeping arc
        for e in self.enemies:
            if e.dead or (e.emerge_timer > e.emerge_dur * 0.72):
                continue
            dx, dy = e.x - p.x, e.y - p.y
            d = math.hypot(dx, dy)
            if d <= w.melee_range + e.radius:
                ang_diff = abs((math.atan2(dy, dx) - p.swing_angle + math.pi) % math.tau - math.pi)
                if ang_diff <= half_arc or d <= p.radius + e.radius + 4.0:
                    nx, ny = (dx / d, dy / d) if d > 1e-5 else (math.cos(p.swing_angle), math.sin(p.swing_angle))
                    eff_dmg, is_crit = self._apply_hit_perks(e, dmg, is_melee=True)
                    _, armored, mask_broke = e.take_damage(eff_dmg, nx * w.knockback * self.perks.mods.knockback_mult, ny * w.knockback * self.perks.mods.knockback_mult, p.x, p.y)
                    self.bus.emit(EV_HIT_LANDED, damage=eff_dmg, crit=is_crit, weapon=w.id)
                    hit_any = True
                    if is_crit:
                        self.texts.append(FloatingText(e.x, e.y - 18, f"CRIT {int(eff_dmg)}!", COLOR_YELLOW, life=0.55))
                    if mask_broke:
                        self.audio.play("armor", 0.9)
                        self.texts.append(FloatingText(e.x, e.y - 16, "MASK OFF!", COLOR_CYAN, life=0.75))
                    elif armored:
                        self.texts.append(FloatingText(e.x, e.y - 14, "CRUNCH!", COLOR_YELLOW, life=0.45))
                    for _ in range(6):
                        pa = math.atan2(ny, nx) + self.rng.uniform(-0.85, 0.85)
                        ps = self.rng.uniform(42, 130)
                        col = COLOR_ACID if e.kind == "bloated" else self.rng.choice((COLOR_BLOOD_BRIGHT, COLOR_YELLOW))
                        self.particles.append(Particle(e.x, e.y - 3, math.cos(pa) * ps, math.sin(pa) * ps, col, 2, 0.24, 0.24))
                    if e.dead:
                        self._on_enemy_killed(e)

        if hit_any:
            self.audio.play("bat_hit", 0.88)
            self.shake = max(self.shake, w.shake)
            self.hitstop = max(self.hitstop, 0.028)

    def _throw_grenade(self) -> None:
        p = self.player
        if p.in_water:
            if p.water_warn_cd <= 0:
                p.water_warn_cd = 0.9
                self.texts.append(FloatingText(p.x, p.y - 18, "NO WEAPON IN WATER!", (136, 222, 238), life=0.68))
            return
        if p.grenades <= 0:
            return
        p.grenades -= 1
        ca = math.cos(p.aim_angle)
        sa = math.sin(p.aim_angle)
        self.grenades.append(
            Grenade(
                x=p.x + ca * 8, y=p.y + sa * 8,
                vx=ca * GRENADE_SPEED, vy=sa * GRENADE_SPEED,
            )
        )
        self.audio.play("dash", 0.55)

    def _explode(self, x: float, y: float, radius: float, damage: float, knockback: float, source: str = "explosion") -> None:
        m = self.perks.mods
        eff_radius = radius * m.blast_mult
        eff_damage = damage * m.blast_dmg_mult
        self.audio.play_at("explosion", x, self.cam_x, VIRTUAL_W, 0.95)
        if source == "barrel":
            self.bus.emit(EV_BARREL_EXPLODED, x=x, y=y)
        if self.state == STATE_PLAYING:
            self.shake = max(self.shake, 7.8)
            self.hitstop = max(self.hitstop, 0.035)
        self.blast_flashes.append((x, y, 0.22))

        # Permanent scorch decal stamped onto floor
        pygame.draw.circle(self.arena.decals, (24, 22, 22, 165), (int(x), int(y)), int(eff_radius * 0.42))
        pygame.draw.circle(self.arena.decals, (48, 38, 32, 120), (int(x), int(y)), int(eff_radius * 0.26))

        # Fireball & smoke particles
        for _ in range(34):
            a = self.rng.uniform(0, math.tau)
            sp = self.rng.uniform(25, 195)
            col = self.rng.choice((COLOR_YELLOW, COLOR_ORANGE, (242, 74, 34), (72, 68, 66), COLOR_WHITE))
            sz = self.rng.choice((2, 3, 4))
            lf = self.rng.uniform(0.18, 0.52)
            self.particles.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp, col, sz, lf, lf))

        # Damage enemies
        for e in self.enemies:
            if e.dead:
                continue
            dx = e.x - x
            dy = e.y - y
            d = math.hypot(dx, dy)
            if d <= eff_radius + e.radius:
                falloff = max(0.35, 1.0 - d / (eff_radius + e.radius))
                nx, ny = (dx / d, dy / d) if d > 1e-5 else (1.0, 0.0)
                edmg = eff_damage * falloff
                e.take_damage(edmg, nx * knockback * falloff, ny * knockback * falloff)
                self.bus.emit(EV_HIT_LANDED, damage=edmg, crit=False, weapon=source, count_hit=False)
                if e.dead:
                    self._on_enemy_killed(e, source=source)

        # Chain-detonate nearby explosive barrels!
        for b in self.arena.barrels:
            if b.alive and math.hypot(b.x - x, b.y - y) <= eff_radius + b.radius:
                b.alive = False
                self._explode(b.x, b.y, BARREL_EXPLODE_RADIUS, BARREL_EXPLODE_DAMAGE, 230.0, source="barrel")

        # Mild self-damage if player stands right on top
        if self.state == STATE_PLAYING:
            pd = math.hypot(self.player.x - x, self.player.y - y)
            if pd < eff_radius * 0.58:
                if self._hurt_player(1, (x, y)):
                    self.audio.play("hurt", 0.85)
                    if self.player.hp <= 0:
                        self._trigger_game_over()

    def _on_enemy_killed(self, e: Enemy, source: str = "weapon") -> None:
        self.kills += 1
        m = self.perks.mods
        if m.leech_kills > 0:
            self.player.kills_since_leech += 1
            thresh = max(5, 25 // m.leech_kills)
            if self.player.kills_since_leech >= thresh:
                self.player.kills_since_leech = 0
                if self.player.hp < self.player.max_hp:
                    self.player.hp += 1
                    self.texts.append(FloatingText(self.player.x, self.player.y - 22, "+1 LEECH HP", COLOR_RED_BRIGHT, life=0.75))
        if m.pyro_boom and e.burn_timer > 0 and not e.rolled_explode:
            e.rolled_explode = True
            self._explode(e.x, e.y, 40.0, 72.0, 140.0, source="explosion")
        if m.plague_spread and e.poison_timer > 0:
            for o in self.enemies:
                if (not o.dead) and o is not e and math.hypot(o.x - e.x, o.y - e.y) <= 52.0:
                    o.poison_timer = max(o.poison_timer, 3.5)
        self.combo = min(8, self.combo + 1)
        self.combo_timer = 2.6
        mult = max(1, min(8, self.combo))
        pts = e.spec.score * mult
        self.score += pts
        label = f"+{pts} x{mult}!" if mult >= 3 else f"+{pts}"
        self.texts.append(FloatingText(e.x, e.y - 10, label, COLOR_YELLOW if mult >= 4 else COLOR_GOLD, life=0.68))
        if self.combo in (3, 5, 8):
            self.audio.play("combo", 0.72)
        if e.spec.heavy or e.spec.boss:
            self.hitstop = max(self.hitstop, 0.035)
            self.shake = max(self.shake, 4.5 if e.spec.boss else 2.8)
            self.audio.play("groan", 0.72)
        elif self.rng.random() < 0.25:
            self.audio.play("groan", 0.42)

        # Lightweight 3-frame enemy collapse death animation (capped at 14 active)
        if len(self.death_fx) < 14 and e.kind in self.assets.enemy_anims:
            base_spr = self.assets.enemy_anims[e.kind][min(3, len(self.assets.enemy_anims[e.kind]) - 1)]
            if e.facing_left:
                base_spr = pygame.transform.flip(base_spr, True, False)
            self.death_fx.append([e.x, e.y, base_spr, 0.27, 0.27])

        # Permanent blood splatter on floor decal surface
        splat_col = (94, 186, 46) if e.kind == "bloated" else COLOR_BLOOD
        for _ in range(7 if e.spec.heavy else 4):
            ox = self.rng.randint(-9, 9)
            oy = self.rng.randint(-7, 7)
            pygame.draw.circle(self.arena.decals, splat_col, (int(e.x + ox), int(e.y + oy)), self.rng.randint(2, 4))

        for _ in range(10 if e.spec.heavy else 6):
            a = self.rng.uniform(0, math.tau)
            sp = self.rng.uniform(22, 96)
            col = COLOR_ACID if e.kind == "bloated" else self.rng.choice((COLOR_BLOOD_BRIGHT, COLOR_BLOOD))
            self.particles.append(Particle(e.x, e.y - 3, math.cos(a) * sp, math.sin(a) * sp, col, 2, 0.28, 0.28))

        # Bloated Toxic Zombie bursts into a glowing green temporary acid puddle!
        if e.kind == "bloated":
            self.temp_acids.append(TempAcidPuddle(e.x, e.y, radius=24.0))
            self.texts.append(FloatingText(e.x, e.y - 18, "TOXIC!", COLOR_ACID, life=0.75))

        # Special Infected: Exploder detonates on death!
        if e.kind == "exploder" and not e.rolled_explode:
            e.rolled_explode = True
            self._explode(e.x, e.y, 44.0, 95.0, 165.0)

        # EventBus kill notification + XP/Cash progression
        self.bus.emit(EV_ENEMY_KILLED, kind=e.kind, combo=self.combo, heavy=e.spec.heavy, source=source)
        self.director.on_enemy_killed(heavy=e.spec.heavy)
        self.perks.cash += int((10 if e.spec.heavy else 4) * self.perks.mods.cash_mult)
        if self.perks.add_xp(18.0 if e.spec.heavy else 8.0):
            self.audio.play("pickup", 0.72)
            self.texts.append(FloatingText(self.player.x, self.player.y - 28, f"LVL {self.perks.level}! +DMG", COLOR_CYAN, life=1.0))

        # Cinder Beetle detonates in a mini-fireball on death!
        if e.kind == "cinder_beetle" and not e.rolled_explode:
            e.rolled_explode = True
            self._explode(e.x, e.y, 34.0, 62.0, 120.0)
            self.temp_lavas.append(TempLavaPuddle(e.x, e.y, radius=14.0, life=2.6, max_life=2.6))

        # Balloon Runner pops in colorful confetti, stunning adjacent zombies within 40px for 1.1s!
        if e.kind == "balloon_runner":
            for _ in range(18):
                a = self.rng.uniform(0, math.tau)
                sp = self.rng.uniform(24, 118)
                cc = self.rng.choice(((242, 68, 76), (252, 212, 68), (78, 178, 242), (112, 224, 128)))
                self.particles.append(Particle(e.x, e.y - 8, math.cos(a) * sp, math.sin(a) * sp, cc, 2, 0.55, 0.55))
            for other in self.enemies:
                if (not other.dead) and other is not e and math.hypot(other.x - e.x, other.y - e.y) <= 40.0:
                    other.stun_timer = max(other.stun_timer, 1.1)
            self.texts.append(FloatingText(e.x, e.y - 18, "POP! STUN!", COLOR_YELLOW, life=0.75))

        # Chance to drop crisp glowing pickups (+ Guaranteed Boss Piñata!)
        drop_roll = self.rng.random()
        if e.spec.boss:
            # Check if another Dust Devil Twin is still alive
            other_twins = [o for o in self.enemies if (not o.dead) and o is not e and o.kind in ("boss_deadeye", "boss_boomer")]
            if e.kind in ("boss_deadeye", "boss_boomer") and other_twins:
                # Enrage surviving twin (+20% HP, faster, Dust Devil summon!)
                surv = other_twins[0]
                surv.enraged = True
                surv.hp = min(surv.max_hp, surv.hp + surv.max_hp * 0.20)
                self.audio.play("boss_phase2", 0.92)
                self.texts.append(FloatingText(surv.x, surv.y - 24, "ENRAGED!", COLOR_RED_BRIGHT, life=1.35))
                self.dust_devils.append(DustDevil(surv.x, surv.y, 26.0, -8.0, 22.0, 7.0))
            else:
                self.hitstop = max(self.hitstop, 0.06)
                self.slowmo_timer = 0.65
                self.chroma_pulse = 1.0
                self.shake = max(self.shake, 7.2)
                self.boss_blackout = False
                self.bus.emit(EV_BOSS_KILLED, kind=e.kind)
                self.texts.append(FloatingText(e.x, e.y - 26, "BOSS DEFEATED!", COLOR_GOLD, life=1.5))
                self.pickups.append(Pickup(e.x - 14, e.y, "medkit"))
                self.pickups.append(Pickup(e.x, e.y + 8, "ammo"))
                self.pickups.append(Pickup(e.x + 14, e.y, "overcharge"))
                if any(w.id in self.save.unlocked_weapons for w in EXTRA_WEAPONS):
                    self.pickups.append(Pickup(e.x, e.y - 12, "weapon_crate"))
        elif drop_roll < 0.03 * self.perks.mods.luck_mult and any(w.id in self.save.unlocked_weapons for w in EXTRA_WEAPONS):
            self.pickups.append(Pickup(e.x, e.y, "weapon_crate"))
        elif drop_roll < 0.16 * self.perks.mods.luck_mult * (1.0 + self.director.drop_luck_bonus):
            low_hp = self.player.hp <= self.player.max_hp * 0.5
            kind = self.rng.choices(
                ["ammo", "medkit", "grenade", "overcharge"],
                weights=[0.36, 0.44 if low_hp else 0.26, 0.14, 0.10],
                k=1,
            )[0]
            self.pickups.append(Pickup(e.x, e.y, kind))

    def _emit_run_end_once(self) -> None:
        if self._run_ended_emitted:
            return
        self._run_ended_emitted = True
        self.bus.emit(EV_RUN_ENDED, score=self.score, scrap_mult=self.difficulty.scrap_mult)
        if self.score > self._run_start_best:
            self.high_score = self.score
            self.new_best = True
        else:
            self.new_best = False
        self.save.high_score = max(self.save.high_score, self.high_score)
        persist_save_data(self.save)

    def _buy_meta_item(self, kind: str, key: str) -> bool:
        if kind == "upgrade":
            max_lvl = next((ml for k, _, _, _, ml in META_UPGRADE_DEFS if k == key), 0)
            lvl = self.save.meta_upgrades.get(key, 0)
            cost = meta_upgrade_cost(key, lvl)
            if lvl < max_lvl and self.save.scrap >= cost:
                self.save.scrap -= cost
                self.save.meta_upgrades[key] = lvl + 1
                persist_save_data(self.save)
                self.audio.play("pickup", 0.85)
                return True
        elif kind == "survivor":
            sv = next((s for s in SURVIVORS if s.id == key), None)
            if sv and sv.id not in self.save.unlocked_characters and self.save.scrap >= sv.unlock_cost:
                self.save.scrap -= sv.unlock_cost
                self.save.unlocked_characters.append(sv.id)
                persist_save_data(self.save)
                self.audio.play("pickup", 0.90)
                return True
        elif kind == "weapon":
            cost = WEAPON_UNLOCK_COSTS.get(key, 150)
            if key not in self.save.unlocked_weapons and self.save.scrap >= cost:
                self.save.scrap -= cost
                self.save.unlocked_weapons.append(key)
                persist_save_data(self.save)
                self.audio.play("pickup", 0.90)
                return True
        self.audio.play("ui", 0.35)
        return False

    def _buy_shop_item(self, item_id: str, cost: int) -> bool:
        if self.perks.cash < cost:
            self.audio.play("ui", 0.35)
            return False
        self.perks.cash -= cost
        if item_id == "ammo":
            self.player.refill_ammo()
        elif item_id == "grenade":
            self.player.grenades = min(self.player.max_grenades, self.player.grenades + 1)
        elif item_id == "medkit":
            self.player.hp = min(self.player.max_hp, self.player.hp + 2)
        elif item_id == "reroll":
            self.perks.rerolls_left += 1
        self.audio.play("pickup", 0.80)
        return True

    def _trigger_game_over(self) -> None:
        self.state = STATE_GAME_OVER
        self.weapon_wheel_open = False
        self.shake = 0.0
        self.hitstop = 0.0
        self.muzzle_world_light = 0.0
        self.player.muzzle_flash = 0.0
        self.mouse_left_down = False
        self.shoot_buffer = 0.0
        self.pending_shoot = False
        self.audio.stop_ambient()
        self.audio.play("game_over", 0.85)
        self._emit_run_end_once()
        pygame.mouse.set_visible(True)

    # ------------------------------------------------------------------
    # Event handling
    # ------------------------------------------------------------------

    def _handle_events(self) -> None:
        for ev in pygame.event.get():
            if ev.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED):
                self.input.handle_device_event(ev)
                continue
            if ev.type == pygame.QUIT:
                self.running = False
            elif ev.type == pygame.VIDEORESIZE and not self.fullscreen:
                self.window_size = (max(480, ev.w), max(270, ev.h))
                # Never call set_mode() when OpenGL is active — on Windows SDL2 that destroys the GL context!
                if not getattr(self, "_use_gl_window", False):
                    self.screen = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
                self._update_letterbox()
            elif ev.type == pygame.MOUSEMOTION:
                self.mouse_virt = self.screen_to_virtual(*ev.pos)
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_F11:
                    self.toggle_fullscreen()
                elif ev.key == pygame.K_F3:
                    self.show_debug = not self.show_debug
                elif ev.key == pygame.K_F4:
                    self.show_level_debug = not self.show_level_debug
                elif ev.key == pygame.K_m:
                    self.audio.toggle_mute()
                elif self.state == STATE_TITLE:
                    if ev.key in (pygame.K_LEFT, pygame.K_a):
                        self._setup_title_demo(self.selected_biome_idx - 1)
                        self.audio.play("ui", 0.6)
                    elif ev.key in (pygame.K_RIGHT, pygame.K_d):
                        self._setup_title_demo(self.selected_biome_idx + 1)
                        self.audio.play("ui", 0.6)
                    elif ev.key in (pygame.K_UP, pygame.K_w):
                        self._setup_title_demo(self.selected_biome_idx - 4)
                        self.audio.play("ui", 0.6)
                    elif ev.key in (pygame.K_DOWN, pygame.K_s):
                        self._setup_title_demo(self.selected_biome_idx + 4)
                        self.audio.play("ui", 0.6)
                    elif pygame.K_1 <= ev.key <= pygame.K_8:
                        self._setup_title_demo(ev.key - pygame.K_1)
                        self.audio.play("ui", 0.6)
                    elif ev.key == pygame.K_h:
                        self.state = STATE_META_HUB
                        self.audio.play("ui", 0.65)
                    elif ev.key == pygame.K_o:
                        self.options_return_state = STATE_TITLE
                        self.state = STATE_OPTIONS
                        self.audio.play("ui", 0.65)
                    elif ev.key == pygame.K_d:
                        self.selected_diff_idx = (self.selected_diff_idx + 1) % len(DIFFICULTIES)
                        self.audio.play("ui_hover", 0.7)
                    elif ev.key == pygame.K_c:
                        self.selected_survivor_idx = (self.selected_survivor_idx + 1) % len(SURVIVORS)
                        self.audio.play("ui_hover", 0.7)
                    elif ev.key == pygame.K_b:
                        self.start_boss_rush()
                        self.audio.play("boss_horn", 0.85)
                    elif ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self.boss_rush = False
                        self.daily_mode = False
                        self.start_new_run()
                elif self.state == STATE_OPTIONS:
                    if ev.key in (pygame.K_ESCAPE, pygame.K_o):
                        self.state = self.options_return_state
                        self.audio.play("ui", 0.55)
                elif self.state == STATE_VICTORY:
                    if ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self.state = STATE_WAVE_CLEAR
                    elif ev.key == pygame.K_ESCAPE:
                        self._emit_run_end_once()
                        self.state = STATE_TITLE
                        self._setup_title_demo(self.selected_biome_idx)
                elif self.state == STATE_META_HUB:
                    if ev.key in (pygame.K_ESCAPE, pygame.K_h):
                        self.state = STATE_TITLE
                        self.audio.play("ui", 0.55)
                    elif ev.key == pygame.K_TAB:
                        self.meta_tab = (self.meta_tab + 1) % 3
                        self.audio.play("ui", 0.55)
                elif self.state == STATE_BOSS_INTRO:
                    if ev.key in (pygame.K_SPACE, pygame.K_RETURN):
                        self.boss_intro.skip(self)
                    elif ev.key in (pygame.K_p, pygame.K_ESCAPE):
                        self.state = STATE_PAUSED
                        pygame.mouse.set_visible(True)
                elif self.state == STATE_PLAYING:
                    if ev.key in (pygame.K_p, pygame.K_ESCAPE):
                        if self.weapon_wheel_open and ev.key == pygame.K_ESCAPE:
                            self.weapon_wheel_open = False
                        else:
                            self.weapon_wheel_open = False
                            self.state = STATE_PAUSED
                            self.shake = 0.0
                            self.mouse_left_down = False
                            self.shoot_buffer = 0.0
                            self.pending_shoot = False
                            pygame.mouse.set_visible(True)
                    elif ev.key == pygame.K_r:
                        if not self.player.in_water and self.player.start_reload():
                            self.audio.play("reload", 0.7)
                    elif ev.key == pygame.K_g:
                        self._throw_grenade()
                    elif ev.key == pygame.K_e:
                        self._place_mine()
                    elif ev.key == pygame.K_t:
                        self._deploy_turret()
                    elif ev.key in (pygame.K_SPACE, pygame.K_f, pygame.K_j):
                        self.shoot_buffer = 0.14
                    elif ev.key == pygame.K_TAB:
                        self.auto_fire = not self.auto_fire
                        self.texts.append(
                            FloatingText(
                                self.player.x,
                                self.player.y - 18,
                                "AUTO-FIRE ON" if self.auto_fire else "AUTO-FIRE OFF",
                                COLOR_CYAN if self.auto_fire else COLOR_WHITE,
                                life=0.85,
                            )
                        )
                    elif ev.key == pygame.K_q:
                        self.weapon_wheel_open = True
                        self.weapon_wheel_hover = self.player.weapon_idx
                        self.mouse_left_down = False
                        self.pending_shoot = False
                        self.audio.play("ui_hover", 0.65)
                    elif ev.key == pygame.K_i:
                        self.weapon_wheel_open = not self.weapon_wheel_open
                        self.weapon_wheel_hover = self.player.weapon_idx
                        self.mouse_left_down = False
                        self.pending_shoot = False
                        self.audio.play("ui_hover", 0.65)
                    elif pygame.K_1 <= ev.key <= pygame.K_9:
                        idx = ev.key - pygame.K_1
                        if idx < len(self.player.loadout):
                            self.player.switch_weapon(idx)
                            if self.weapon_wheel_open:
                                self.weapon_wheel_open = False
                                self.audio.play("ui", 0.55)
                    elif ev.key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                        keys = pygame.key.get_pressed()
                        mx = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
                        my = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
                        self._try_player_dash(mx, my)
                elif self.state == STATE_WAVE_CLEAR:
                    if ev.key == pygame.K_r:
                        rerolled = self.perks.reroll(3)
                        if rerolled:
                            self.wave_clear_choices = rerolled
                            self.banish_mode = False
                            self.audio.play("ui", 0.65)
                    elif ev.key == pygame.K_b:
                        self.banish_mode = not self.banish_mode
                        self.audio.play("ui", 0.55)
                    elif ev.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                        idx = ev.key - pygame.K_1
                        if idx < len(self.wave_clear_choices):
                            chosen = self.wave_clear_choices[idx]
                            if self.banish_mode and isinstance(chosen, PerkSpec):
                                self.perks.banish(chosen.id)
                                self.banish_mode = False
                                fresh = self.perks.draft(1)
                                if fresh:
                                    self.wave_clear_choices[idx] = fresh[0]
                                self.audio.play("ui", 0.72)
                            else:
                                self._apply_upgrade(chosen)
                    elif ev.key in (pygame.K_4, pygame.K_5, pygame.K_6, pygame.K_7):
                        si = ev.key - pygame.K_4
                        if si < len(SUPPLY_SHOP_ITEMS):
                            it_id, _, it_cost, _ = SUPPLY_SHOP_ITEMS[si]
                            self._buy_shop_item(it_id, it_cost)
                elif self.state == STATE_PAUSED:
                    if ev.key in (pygame.K_p, pygame.K_ESCAPE):
                        self.state = STATE_PLAYING
                        pygame.mouse.set_visible(False)
                    elif ev.key == pygame.K_o:
                        self.options_return_state = STATE_PAUSED
                        self.state = STATE_OPTIONS
                        self.audio.play("ui", 0.65)
                    elif ev.key == pygame.K_r:
                        self._emit_run_end_once()
                        self.start_new_run()
                    elif ev.key == pygame.K_q:
                        self._emit_run_end_once()
                        self.state = STATE_TITLE
                        self.audio.stop_ambient()
                        self._setup_title_demo(self.selected_biome_idx)
                elif self.state == STATE_GAME_OVER:
                    if ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_r):
                        self.start_new_run()
                    elif ev.key == pygame.K_ESCAPE:
                        self.state = STATE_TITLE
                        self._setup_title_demo(self.selected_biome_idx)

            elif ev.type == pygame.KEYUP and self.state == STATE_PLAYING:
                if ev.key == pygame.K_q and self.weapon_wheel_open:
                    if 0 <= self.weapon_wheel_hover < len(self.player.loadout):
                        self.player.switch_weapon(self.weapon_wheel_hover)
                        self.audio.play("ui", 0.60)
                    self.weapon_wheel_open = False

            elif ev.type == pygame.MOUSEWHEEL and self.state == STATE_PLAYING:
                self.player.switch_weapon(self.player.weapon_idx - ev.y)
                if self.weapon_wheel_open:
                    self.weapon_wheel_hover = self.player.weapon_idx

            elif ev.type == pygame.MOUSEBUTTONUP:
                if ev.button == 1:
                    self.mouse_left_down = False
                    self.wait_mouse_release = False
                elif ev.button == 2 and self.state == STATE_PLAYING and self.weapon_wheel_open:
                    if 0 <= self.weapon_wheel_hover < len(self.player.loadout):
                        self.player.switch_weapon(self.weapon_wheel_hover)
                        self.audio.play("ui", 0.60)
                    self.weapon_wheel_open = False

            elif ev.type == pygame.MOUSEBUTTONDOWN:
                vx, vy = self.screen_to_virtual(*ev.pos)
                self.mouse_virt = (vx, vy)
                if self.state == STATE_TITLE and ev.button == 1:
                    for i, rect in enumerate(self.title_card_rects):
                        if rect.collidepoint(vx, vy):
                            self._setup_title_demo(i)
                            self.audio.play("ui", 0.6)
                            break
                    if self.title_meta_rect.collidepoint(vx, vy):
                        self.state = STATE_META_HUB
                        self.audio.play("ui", 0.65)
                    elif self.title_opt_rect.collidepoint(vx, vy):
                        self.options_return_state = STATE_TITLE
                        self.state = STATE_OPTIONS
                        self.audio.play("ui", 0.65)
                    elif self.title_diff_rect.collidepoint(vx, vy):
                        self.selected_diff_idx = (self.selected_diff_idx + 1) % len(DIFFICULTIES)
                        self.audio.play("ui_hover", 0.7)
                    elif self.title_surv_rect.collidepoint(vx, vy):
                        self.selected_survivor_idx = (self.selected_survivor_idx + 1) % len(SURVIVORS)
                        self.audio.play("ui_hover", 0.7)
                    elif self.title_daily_rect.collidepoint(vx, vy):
                        self.daily_mode = True
                        self.start_new_run()
                    elif self.title_play_rect.collidepoint(vx, vy):
                        self.daily_mode = False
                        self.start_new_run()
                elif self.state == STATE_OPTIONS and ev.button == 1:
                    if self.options_back_rect.collidepoint(vx, vy):
                        self.state = self.options_return_state
                        self.audio.play("ui", 0.55)
                    for r, k, d in self.options_actions:
                        if r.collidepoint(vx, vy):
                            self._adjust_option(k, d)
                            break
                elif self.state == STATE_VICTORY and ev.button == 1:
                    if self.victory_cont_rect.collidepoint(vx, vy):
                        self.state = STATE_WAVE_CLEAR
                    elif self.victory_title_rect.collidepoint(vx, vy):
                        self._emit_run_end_once()
                        self.state = STATE_TITLE
                        self._setup_title_demo(self.selected_biome_idx)
                elif self.state == STATE_META_HUB and ev.button == 1:
                    if self.meta_back_rect.collidepoint(vx, vy):
                        self.state = STATE_TITLE
                        self.audio.play("ui", 0.55)
                    for i, tr in enumerate(self.meta_tab_rects):
                        if tr.collidepoint(vx, vy):
                            self.meta_tab = i
                            self.audio.play("ui", 0.55)
                            break
                    for br, bkind, bkey in self.meta_buy_actions:
                        if br.collidepoint(vx, vy):
                            self._buy_meta_item(bkind, bkey)
                            break
                elif self.state == STATE_BOSS_INTRO and ev.button == 1:
                    self.boss_intro.skip(self)
                elif self.state == STATE_PLAYING:
                    if self.weapon_wheel_open and ev.button == 1:
                        sl = wheel_slice_index(vx, vy, len(self.player.loadout))
                        if 0 <= sl < len(self.player.loadout):
                            self.player.switch_weapon(sl)
                            self.audio.play("ui", 0.65)
                        self.weapon_wheel_open = False
                    elif ev.button == 2:
                        self.weapon_wheel_open = True
                        self.weapon_wheel_hover = self.player.weapon_idx
                        self.mouse_left_down = False
                        self.audio.play("ui_hover", 0.65)
                    elif ev.button == 1:
                        self.mouse_left_down = True
                        self.pending_shoot = True
                        self.shoot_buffer = 0.14
                    elif ev.button == 3:
                        self._throw_grenade()
                elif self.state == STATE_WAVE_CLEAR and ev.button == 1:
                    for i, rect in enumerate(self.perk_rects):
                        if rect.collidepoint(vx, vy) and i < len(self.wave_clear_choices):
                            chosen = self.wave_clear_choices[i]
                            if self.banish_mode and isinstance(chosen, PerkSpec):
                                self.perks.banish(chosen.id)
                                self.banish_mode = False
                                fresh = self.perks.draft(1)
                                if fresh:
                                    self.wave_clear_choices[i] = fresh[0]
                                self.audio.play("ui", 0.72)
                            else:
                                self._apply_upgrade(chosen)
                            break
                    for sr, s_id, s_cost in self.shop_actions:
                        if sr.collidepoint(vx, vy):
                            self._buy_shop_item(s_id, s_cost)
                            break
                elif self.state == STATE_GAME_OVER and ev.button == 1:
                    if self.over_retry_rect.collidepoint(vx, vy):
                        self.start_new_run()
                    elif self.over_title_rect.collidepoint(vx, vy):
                        self.state = STATE_TITLE
                        self._setup_title_demo(self.selected_biome_idx)

    def _spawn_dust(self, x: float, y: float, count: int) -> None:
        for _ in range(count):
            a = self.rng.uniform(0, math.tau)
            sp = self.rng.uniform(14, 48)
            col = self.rng.choice(((214, 214, 206), (176, 174, 168)))
            self.particles.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp, col, 2, 0.25, 0.25))

    # ------------------------------------------------------------------
    # Simulation update
    # ------------------------------------------------------------------

    def _update_title(self, dt: float) -> None:
        self.fire_anim_t += dt
        for e in self.enemies:
            e.anim_time += dt * 0.9
            e.facing_angle = math.atan2(self.player.y - e.y, self.player.x - e.x)
            e.facing_left = math.cos(e.facing_angle) < 0

    def _update_playing(self, dt: float) -> None:
        self.fire_anim_t += dt

        # Always poll live cursor position during active play (prevents stale aim on focus changes/throttled events)
        if not self.headless:
            self.mouse_virt = self.screen_to_virtual(*pygame.mouse.get_pos())

        if self.shoot_buffer > 0:
            self.shoot_buffer = max(0.0, self.shoot_buffer - dt)

        if self.shake > 0:
            self.shake = max(0.0, self.shake - dt * 22.0)
        self.recoil_ox *= math.exp(-16.0 * dt)
        self.recoil_oy *= math.exp(-16.0 * dt)
        if self.combo_timer > 0:
            self.combo_timer -= dt
            if self.combo_timer <= 0:
                self.combo = 0

        self._step_ambient(dt)

        if self.hitstop > 0:
            self.hitstop = max(0.0, self.hitstop - dt)
            return

        p = self.player
        keys = pygame.key.get_pressed()

        # Timers
        if self.wave_banner_timer > 0:
            self.wave_banner_timer = max(0.0, self.wave_banner_timer - dt)
        for attr in ("fire_cd", "dash_cd", "iframe_timer", "overcharge_timer", "hurt_flash", "muzzle_flash", "water_warn_cd", "water_trans_timer", "water_wade_sfx", "wet_timer", "swing_timer"):
            v = getattr(p, attr)
            if v > 0:
                setattr(p, attr, max(0.0, v - dt))
        if self.muzzle_world_light > 0:
            self.muzzle_world_light = max(0.0, self.muzzle_world_light - dt)
        p.recoil = max(0.0, p.recoil - dt * 8.0)

        if p.reloading and not p.in_water:
            p.reload_timer -= dt * (self._player_reload_mult() / max(0.01, p.reload_mult))
            if p.reload_timer <= 0:
                p.finish_reload()
                self.audio.play("reload", 0.55)

        # Hazard check on player
        p_slow = 1.0
        for hz in self.arena.hazards:
            if hz.kind == "water":
                continue
            if hz.rect.collidepoint(p.x, p.y):
                p_slow = min(p_slow, hz.slow)
                if hz.dps <= 0.0:
                    continue
                p.hazard_tick += dt
                if p.hazard_tick >= 0.72 and p.dash_timer <= 0:
                    p.hazard_tick = 0.0
                    if self._hurt_player(1, is_hazard=True):
                        self.audio.play("zap" if hz.kind == "shock" else "hurt", 0.75)
                        label = "SHOCK!" if hz.kind == "shock" else hz.kind.upper() + "!"
                        self.texts.append(FloatingText(p.x, p.y - 16, label, COLOR_CYAN if hz.kind == "shock" else COLOR_ORANGE))
                        if p.hp <= 0:
                            self._trigger_game_over()
                            return
        for ta in self.temp_acids:
            if math.hypot(p.x - ta.x, p.y - ta.y) <= ta.radius:
                p_slow = min(p_slow, 0.64)
                p.hazard_tick += dt
                if p.hazard_tick >= 0.85 and p.dash_timer <= 0:
                    p.hazard_tick = 0.0
                    if self._hurt_player(1, is_hazard=True):
                        self.audio.play("hurt", 0.65)
                        if p.hp <= 0:
                            self._trigger_game_over()
                            return

        # Water & Frost Spider chill speed factors
        if p.chill_timer > 0:
            p.chill_timer = max(0.0, p.chill_timer - dt)
            p_slow = min(p_slow, 0.62)
        if p.in_water:
            p_slow = min(p_slow, 0.58)
        for lv in self.temp_lavas:
            if math.hypot(p.x - lv.x, p.y - lv.y) <= lv.radius:
                p_slow = min(p_slow, 0.80)
                p.hazard_tick += dt
                if p.hazard_tick >= 0.72 and p.dash_timer <= 0:
                    p.hazard_tick = 0.0
                    if self._hurt_player(1, is_hazard=True):
                        self.audio.play("hurt", 0.65)
                        self.texts.append(FloatingText(p.x, p.y - 16, "BURN!", COLOR_ORANGE))
                        if p.hp <= 0:
                            self._trigger_game_over()
                            return

        # Movement & sliding collision (keyboard + gamepad + Frost Base ice momentum + blizzard push!)
        pad = self.input.poll_gamepad()
        if pad.connected:
            if pad.pause_pressed:
                self.state = STATE_PAUSED
                pygame.mouse.set_visible(True)
                return
            if pad.reload_pressed and not p.in_water:
                p.start_reload()
            if pad.grenade_pressed:
                self._throw_grenade()
            if pad.weapon_delta != 0:
                p.switch_weapon((p.weapon_idx + pad.weapon_delta) % len(p.weapons))
                self.audio.play("reload", 0.35)
            if pad.dash_pressed and p.dash_cd <= 0 and p.dash_timer <= 0:
                d_x = pad.move_x if abs(pad.move_x) > 0.1 else math.cos(p.aim_angle)
                d_y = pad.move_y if abs(pad.move_y) > 0.1 else math.sin(p.aim_angle)
                dl = math.hypot(d_x, d_y)
                if dl > 1e-5:
                    p.dash_dir = (d_x / dl, d_y / dl)
                    p.dash_timer = 0.16
                    p.dash_cd = 0.95
                    self.audio.play("dash", 0.55)
            if pad.aim_active:
                self.mouse_virt = (
                    max(0.0, min(VIRTUAL_W - 1.0, (p.x - self.cam_x) + pad.aim_x * 64.0)),
                    max(HUD_H, min(VIRTUAL_H - 1.0, (p.y - self.cam_y + HUD_H) + pad.aim_y * 64.0)),
                )

        move_x = float((keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])) + pad.move_x
        move_y = float((keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])) + pad.move_y
        on_ice = any(iz.collidepoint(p.x, p.y + 3) for iz in self.arena.ice_zones)
        wind_push = (self.blizzard_dir * 32.0) if self.blizzard_active > 0 else 0.0
        if p.dash_timer > 0:
            p.dash_timer = max(0.0, p.dash_timer - dt)
            spd = PLAYER_DASH_SPEED * (0.55 if p.in_water else 1.0)
            vx, vy = p.dash_dir[0] * spd, p.dash_dir[1] * spd
            p.ice_vx, p.ice_vy = vx * 0.55, vy * 0.55
            if p.in_water:
                if self.rng.random() < 0.75:
                    self.ripples.append(WaterRipple(p.x, p.y + 3, 3.0, 14.0, 0.34, 0.34, (192, 224, 198)))
            elif self.rng.random() < 0.7:
                self._spawn_dust(p.x, p.y + 5, 1)
        else:
            ml = math.hypot(move_x, move_y)
            if ml > 1e-5:
                spd = PLAYER_BASE_SPEED * self._player_speed_mult() * p_slow
                tvx, tvy = (move_x / ml) * spd + wind_push, (move_y / ml) * spd
                p.anim_time += dt * (6.2 if p.in_water else 8.5)
            else:
                tvx, tvy = wind_push, 0.0
            if on_ice:
                blend = min(1.0, dt * 2.8)
                p.ice_vx += (tvx - p.ice_vx) * blend
                p.ice_vy += (tvy - p.ice_vy) * blend
                vx, vy = p.ice_vx, p.ice_vy
            else:
                p.ice_vx, p.ice_vy = tvx, tvy
                vx, vy = tvx, tvy

        old_x, old_y = p.x, p.y
        p.x, p.y, _ = resolve_circle_world(p.x + vx * dt, p.y + vy * dt, p.radius, self.arena.obstacles)
        moved = math.hypot(p.x - old_x, p.y - old_y)

        # Player enter / wade / exit water transitions!
        now_water = self.arena.is_in_water(p.x, p.y + 4)
        if now_water and not p.in_water:
            p.in_water = True
            p.water_trans_timer = 0.28
            p.water_trans_dir = 1
            p.reloading = False
            self._spawn_water_splash(p.x, p.y, entering=True, volume=0.78)
        elif not now_water and p.in_water:
            p.in_water = False
            p.water_trans_timer = 0.26
            p.water_trans_dir = -1
            p.wet_timer = 2.8
            self._spawn_water_splash(p.x, p.y, entering=False, volume=0.62)

        target_depth = 1.0 if p.in_water else 0.0
        p.water_depth += (target_depth - p.water_depth) * min(1.0, dt * 11.0)
        if abs(p.water_depth - target_depth) < 0.02:
            p.water_depth = target_depth

        if p.in_water:
            p.water_ripple_timer -= dt
            if p.water_ripple_timer <= 0:
                p.water_ripple_timer = 0.16 if moved > 0.25 else 0.48
                self.ripples.append(
                    WaterRipple(
                        p.x, p.y + 3, 4.0, 15.0 if moved > 0.25 else 11.0,
                        0.45 if moved > 0.25 else 0.55, 0.55,
                        (176, 212, 182) if moved > 0.25 else (132, 174, 138),
                    )
                )
            if moved > 0.25 and p.water_wade_sfx <= 0:
                p.water_wade_sfx = 0.34
                self.audio.play("wade", 0.42)
                # Subtle foam droplets kicked up while slogging through swamp water
                self.particles.append(
                    Particle(p.x + self.rng.uniform(-4, 4), p.y + 3, -vx * 0.15 + self.rng.uniform(-12, 12), self.rng.uniform(-18, -6), (176, 212, 182), 1, 0.24, 0.24, gravity=75.0)
                )
        elif p.wet_timer > 0 and moved > 0.1:
            # Damp footprints briefly trailed onto wooden boardwalk after climbing out!
            p.footprint_dist += moved
            if p.footprint_dist >= 8.0:
                p.footprint_dist = 0.0
                p.footprint_side *= -1
                fx = int(p.x + p.footprint_side * 2)
                fy = int(p.y + 6)
                pygame.draw.ellipse(self.arena.decals, (42, 34, 24, 115), (fx - 1, fy - 1, 3, 2))

        # Aim toward exact converted world mouse coordinate AFTER moving (zero 1-frame aim lag!)
        wx, wy = self.virtual_to_world(*self.mouse_virt)
        adx = wx - p.x
        ady = wy - (p.y - 3)
        if abs(adx) > 1e-4 or abs(ady) > 1e-4:
            p.aim_angle = math.atan2(ady, adx)
            p.facing_left = math.cos(p.aim_angle) < -0.05

        # Persistent footprints in snow (Frost Base) or warm sand/dust (Dust Canyon)!
        if self.arena.biome.footprints and moved > 0.1:
            p.footprint_dist += moved
            if p.footprint_dist >= 8.5:
                p.footprint_dist = 0.0
                p.footprint_side *= -1
                fx = int(p.x + p.footprint_side * 2)
                fy = int(p.y + 6)
                fp_col = (126, 82, 48, 130) if self.arena.biome.id == "canyon" else (112, 128, 152, 145)
                pygame.draw.ellipse(self.arena.decals, fp_col, (fx - 1, fy - 1, 3, 2))

        # Firing: cross-platform SDL buttons, optional Win32 hardware poll, keyboard, gamepad, or Auto-Fire
        mouse_btns = pygame.mouse.get_pressed(3)
        win_lmb = (not self.headless) and pygame.key.get_focused() and win_mouse_down(VK_LBUTTON)
        raw_lmb = bool(mouse_btns[0] or self.mouse_left_down or win_lmb)
        if self.wait_mouse_release and not raw_lmb:
            self.wait_mouse_release = False
        if self.wait_mouse_release:
            raw_lmb = False
        kb_fire = bool(keys[pygame.K_SPACE] or keys[pygame.K_f] or keys[pygame.K_j])
        fire_held = raw_lmb or kb_fire or pad.fire_held or self.auto_fire
        if (fire_held or self.pending_shoot or self.shoot_buffer > 0) and p.fire_cd <= 0:
            if p.in_water:
                # Only pop the warning once on explicit click/key press (never spam with Auto-Fire)
                if (self.pending_shoot or self.shoot_buffer > 0 or raw_lmb or kb_fire) and p.water_warn_cd <= 0:
                    p.water_warn_cd = 0.9
                    self.texts.append(FloatingText(p.x, p.y - 18, "NO WEAPON IN WATER!", (136, 222, 238), life=0.68))
            else:
                self._fire_weapon()
            self.shoot_buffer = 0.0
        self.pending_shoot = False

        # Wave spawning
        if self.spawn_queue:
            self.spawn_timer -= dt
            max_alive = min(38, 16 + self.wave_num * 2)
            if self.spawn_timer <= 0 and len(self.enemies) < max_alive:
                kind = self.spawn_queue.pop(0)
                self._spawn_enemy(kind)
                self.spawn_timer = max(0.28, 0.92 - self.wave_num * 0.032)

        # Bullets
        alive_bullets: list[Bullet] = []
        for b in self.bullets:
            b.prev_x, b.prev_y = b.x, b.y
            # Frost Base blizzard gently curves bullets sideways!
            if self.blizzard_active > 0:
                b.vx += self.blizzard_dir * 42.0 * dt
            # Dust Canyon dust devils deflect bullets passing through their core!
            for dd in self.dust_devils:
                if math.hypot(b.x - dd.x, b.y - dd.y) <= dd.radius * 0.72:
                    ang = math.atan2(b.vy, b.vx) + 1.8 * dt
                    spd_b = math.hypot(b.vx, b.vy)
                    b.vx, b.vy = math.cos(ang) * spd_b, math.sin(ang) * spd_b
            b.x += b.vx * dt
            b.y += b.vy * dt
            b.life -= dt
            if b.life <= 0 or b.x < 8 or b.x > WORLD_W - 8 or b.y < 12 or b.y > WORLD_H - 8:
                continue

            # Shootable Bio-Lab Steam Valves!
            hit_valve = False
            for sv in self.arena.steam_valves:
                if math.hypot(b.x - sv.x, b.y - sv.y) <= 10.0:
                    hit_valve = True
                    if sv.cooldown <= 0:
                        sv.cooldown = 8.0
                        sv.active_timer = 2.0
                        self.steam_cones.append(SteamCone(sv.x, sv.y, sv.dir_x, sv.dir_y, length=96.0, life=2.0))
                        self.audio.play("steam", 0.90)
                        self.texts.append(FloatingText(sv.x, sv.y - 12, "STEAM BLAST!", COLOR_WHITE, life=0.8))
                    break
            if hit_valve:
                continue

            # Shootable Midway Circus Cannon!
            hit_cannon = False
            for cc in self.arena.circus_cannons:
                if math.hypot(b.x - cc.x, b.y - cc.y) <= 16.0:
                    hit_cannon = True
                    if cc.cooldown <= 0:
                        cc.cooldown = 6.0
                        cc.recoil = 1.0
                        self.audio.play("cannon", 0.95)
                        self.shake = max(self.shake, 5.4)
                        self.cannonballs.append(Cannonball(cc.x + cc.dir_x * 16, cc.y + cc.dir_y * 16, cc.dir_x * 265.0, cc.dir_y * 265.0))
                        self.texts.append(FloatingText(cc.x, cc.y - 18, "BOOM!", COLOR_GOLD, life=0.72))
                    break
            if hit_cannon:
                continue

            # Shootable City Parked Cars (triggers 3.5s alarm lure -> detonation!)
            hit_car = False
            for ac in self.arena.alarm_cars:
                if ac.exploded:
                    continue
                if abs(b.x - ac.x) <= ac.w * 0.5 + 2 and abs(b.y - ac.y) <= ac.h * 0.5 + 2:
                    hit_car = True
                    ac.hp -= b.damage
                    if not ac.alarm_active:
                        ac.alarm_active = True
                        ac.alarm_timer = 3.5
                        self.alarm_sfx_cd = 0.0
                        self.texts.append(FloatingText(ac.x, ac.y - 16, "ALARM!", COLOR_RED_BRIGHT, life=0.85))
                    for _ in range(3):
                        self.particles.append(Particle(b.x, b.y, self.rng.uniform(-45, 45), self.rng.uniform(-45, 45), COLOR_YELLOW, 2, 0.14, 0.14))
                    if ac.hp <= 0:
                        self._detonate_car(ac)
                    break
            if hit_car:
                continue

            hit_wall = False
            for obs in self.arena.obstacles:
                if obs.collidepoint(b.x, b.y):
                    hit_wall = True
                    break
            if hit_wall:
                chip_col = (186, 128, 84) if self.arena.biome.id == "canyon" else (142, 106, 68) if self.arena.biome.id == "bayou" else COLOR_YELLOW
                for _ in range(2):
                    self.particles.append(Particle(b.x, b.y, -b.vx * 0.10 + self.rng.uniform(-22, 22), -b.vy * 0.10 + self.rng.uniform(-22, 22), chip_col, 2, 0.14, 0.14))
                # Bullet ricochet into Subway puddle electrifies it!
                for wp in self.arena.water_puddles:
                    if math.hypot((b.x - wp.cx) / max(1.0, wp.rx), (b.y - wp.cy) / max(1.0, wp.ry)) <= 1.25:
                        wp.electrified_timer = max(wp.electrified_timer, 2.5)
                        self.audio.play("zap", 0.52)
                continue

            # Hit explosive barrels
            hit_barrel = False
            for bar in self.arena.barrels:
                if bar.alive and math.hypot(b.x - bar.x, b.y - bar.y) <= bar.radius + 3:
                    bar.hp -= b.damage
                    bar.flash = 0.07
                    hit_barrel = True
                    if bar.hp <= 0:
                        bar.alive = False
                        self._explode(bar.x, bar.y, BARREL_EXPLODE_RADIUS, BARREL_EXPLODE_DAMAGE, 230.0, source="barrel")
                    else:
                        self.particles.append(Particle(b.x, b.y, self.rng.uniform(-40, 40), self.rng.uniform(-40, 40), COLOR_YELLOW, 2, 0.12, 0.12))
                    break
            if hit_barrel:
                continue

            # Hit enemies (supports pierce + crit + elemental procs + EV_HIT_LANDED!)
            keep_bullet = True
            bl = math.hypot(b.vx, b.vy)
            kx = (b.vx / bl) * b.knockback if bl > 1e-5 else 0.0
            ky = (b.vy / bl) * b.knockback if bl > 1e-5 else 0.0
            for e in self.enemies:
                if e.dead or e.boss_submerged or e.boss_airborne or (e.emerge_timer > e.emerge_dur * 0.72):
                    continue
                if id(e) in b.hit_ids:
                    continue
                if math.hypot(b.x - e.x, b.y - e.y) <= e.radius + 3.0:
                    b.hit_ids.add(id(e))
                    eff_dmg, is_crit = self._apply_hit_perks(e, b.damage, is_melee=False)
                    _, armored, mask_broke = e.take_damage(eff_dmg, kx, ky, b.prev_x, b.prev_y)
                    self.bus.emit(EV_HIT_LANDED, damage=eff_dmg, crit=is_crit, weapon=self.player.weapon.id)
                    if is_crit:
                        self.texts.append(FloatingText(e.x, e.y - 18, f"CRIT {int(eff_dmg)}!", COLOR_YELLOW, life=0.55))
                    if mask_broke:
                        self.audio.play("armor", 0.9)
                        self.texts.append(FloatingText(e.x, e.y - 16, "MASK OFF!", COLOR_CYAN, life=0.75))
                    elif armored:
                        self.audio.play("armor", 0.65)
                        self.texts.append(FloatingText(e.x, e.y - 14, "ARMOR!", COLOR_GRAY, life=0.45))
                    else:
                        self.audio.play("hit", 0.55)
                    for _ in range(4):
                        pa = math.atan2(b.vy, b.vx) + self.rng.uniform(-0.7, 0.7)
                        ps = self.rng.uniform(35, 110)
                        col = COLOR_YELLOW if (armored or is_crit) else (COLOR_ACID if e.kind == "bloated" else COLOR_BLOOD_BRIGHT)
                        self.particles.append(Particle(b.x, b.y, math.cos(pa) * ps, math.sin(pa) * ps, col, 2, 0.22, 0.22))
                    if e.dead:
                        self._on_enemy_killed(e)
                    if b.pierce > 0:
                        b.pierce -= 1
                    else:
                        keep_bullet = False
                        break
            if keep_bullet:
                alive_bullets.append(b)
        self.bullets = alive_bullets

        # Grenades
        alive_grenades: list[Grenade] = []
        for gr in self.grenades:
            gr.fuse -= dt
            nx, ny, hit = resolve_circle_world(gr.x + gr.vx * dt, gr.y + gr.vy * dt, 3.0, self.arena.obstacles)
            if hit:
                gr.vx *= -0.45
                gr.vy *= -0.45
                self.audio.play("bounce", 0.5)
            gr.x, gr.y = nx, ny
            gr.vz -= 280.0 * dt
            gr.z += gr.vz * dt
            if gr.z <= 0:
                gr.z = 0.0
                if not gr.bounced:
                    gr.bounced = True
                    gr.vz = 58.0
                    gr.vx *= 0.55
                    gr.vy *= 0.55
                    self.audio.play("bounce", 0.55)
                else:
                    gr.vz = 0.0
                    gr.vx *= 0.85
                    gr.vy *= 0.85
            if gr.fuse <= 0:
                if (not gr.is_cluster) and self.perks.mods.cluster_nade > 0:
                    n_sub = 2 + self.perks.mods.cluster_nade
                    for ci in range(n_sub):
                        ca = ci * (math.tau / n_sub) + self.rng.uniform(-0.2, 0.2)
                        alive_grenades.append(Grenade(gr.x, gr.y, math.cos(ca) * 90.0, math.sin(ca) * 90.0, z=6.0, vz=85.0, fuse=0.48, is_cluster=True))
                self._explode(gr.x, gr.y, GRENADE_RADIUS * (0.72 if gr.is_cluster else 1.0), GRENADE_DAMAGE * (0.65 if gr.is_cluster else 1.0), GRENADE_KNOCKBACK)
            else:
                alive_grenades.append(gr)
        self.grenades = alive_grenades

        # Update barrels flash
        for bar in self.arena.barrels:
            if bar.flash > 0:
                bar.flash = max(0.0, bar.flash - dt)

        # Swamp Witch speed-boost aura check (resets each frame, +35% speed to nearby Drowned/Bog!)
        witches = [e for e in self.enemies if not e.dead and e.kind == "swamp_witch"]
        for e in self.enemies:
            e.witch_boost = 1.0
        for w in witches:
            for other in self.enemies:
                if other is not w and other.kind in ("drowned", "bog") and math.hypot(other.x - w.x, other.y - w.y) <= 88.0:
                    other.witch_boost = 1.35

        # City Car Alarms & Decoy Beacons lure nearby zombies!
        active_alarms = [ac for ac in self.arena.alarm_cars if ac.alarm_active and not ac.exploded]
        for e in self.enemies:
            e.lure_target = None
            for dc in self.decoys:
                if math.hypot(e.x - dc.x, e.y - dc.y) <= dc.lure_radius:
                    e.lure_target = (dc.x, dc.y)
                    break
            if e.lure_target is None:
                for ac in active_alarms:
                    if math.hypot(e.x - ac.x, e.y - ac.y) <= 150.0:
                        e.lure_target = (ac.x, ac.y)
                        break

        # Enemies
        for e in self.enemies:
            if e.dead:
                continue
            slow = 1.0
            # Elemental status ticking (burn / freeze / poison / shock) + wet tracking
            if e.in_water:
                e.wet_timer = 2.5
            elif e.wet_timer > 0:
                e.wet_timer = max(0.0, e.wet_timer - dt)
            if e.burn_timer > 0:
                e.burn_timer = max(0.0, e.burn_timer - dt)
                if self.rng.random() < 0.35:
                    self.particles.append(Particle(e.x + self.rng.uniform(-4, 4), e.y - 6, self.rng.uniform(-8, 8), -26.0, COLOR_ORANGE, 2, 0.25, 0.25))
            if e.freeze_timer > 0:
                e.freeze_timer = max(0.0, e.freeze_timer - dt)
                slow = min(slow, 0.55)
                if self.rng.random() < 0.18:
                    self.particles.append(Particle(e.x + self.rng.uniform(-5, 5), e.y - 4, 0, -10.0, COLOR_CYAN, 2, 0.22, 0.22))
            if e.poison_timer > 0:
                e.poison_timer = max(0.0, e.poison_timer - dt)
                if self.rng.random() < 0.22:
                    self.particles.append(Particle(e.x + self.rng.uniform(-4, 4), e.y - 4, 0, -18.0, COLOR_ACID, 2, 0.28, 0.28))
            if e.shock_timer > 0:
                e.shock_timer = max(0.0, e.shock_timer - dt)
            if e.burn_timer > 0 or e.poison_timer > 0:
                e.elem_tick += dt
                if e.elem_tick >= 0.45:
                    e.elem_tick = 0.0
                    dot = (4.5 if e.burn_timer > 0 else 0.0) + (3.6 if e.poison_timer > 0 else 0.0)
                    e.take_damage(dot, 0.0, 0.0)
                    self.bus.emit(EV_HIT_LANDED, damage=dot, crit=False, weapon="dot", count_hit=False)
                    if e.dead:
                        self._on_enemy_killed(e)
                        continue
            for hz in self.arena.hazards:
                if hz.kind == "water":
                    continue
                if hz.rect.collidepoint(e.x, e.y):
                    if hz.kind == "acid" and e.spec.acid_immune:
                        continue
                    if hz.kind == "shock" and e.kind == "electro_brute":
                        continue
                    slow = min(slow, hz.slow)
                    if hz.dps <= 0.0:
                        continue
                    e.hazard_tick += dt
                    if e.hazard_tick >= 0.6:
                        e.hazard_tick = 0.0
                        e.take_damage(hz.dps * 0.6, 0.0, 0.0)
                        if e.dead:
                            self._on_enemy_killed(e)
            if e.dead:
                continue
            # Emerging-from-water spawn sequence (bubbles -> splash burst -> rise to surface!)
            if e.emerge_timer > 0:
                e.emerge_timer = max(0.0, e.emerge_timer - dt)
                e.anim_time += dt * 1.4
                e.facing_angle = math.atan2(p.y - e.y, p.x - e.x)
                e.facing_left = math.cos(e.facing_angle) < -0.05
                if (not e.emerge_splashed) and e.emerge_timer <= e.emerge_dur * 0.68:
                    e.emerge_splashed = True
                    self._spawn_water_splash(e.x, e.y, entering=True, volume=0.46)
                e.water_ripple_timer -= dt
                if e.water_ripple_timer <= 0:
                    e.water_ripple_timer = 0.22
                    self.ripples.append(WaterRipple(e.x, e.y + 3, 3.0, 14.0 if e.kind == "gator" else 11.0, 0.42, 0.42, (176, 218, 180)))
                continue

            if e.water_trans_timer > 0:
                e.water_trans_timer = max(0.0, e.water_trans_timer - dt)
            # Enemy water speed modifier: gators swim FASTER, drowned wade well, others slow
            if e.in_water:
                if e.kind == "gator":
                    slow = max(slow, 1.18)
                elif e.kind == "drowned":
                    slow = min(slow, 0.82)
                else:
                    slow = min(slow, 0.66)
            old_state = e.state
            old_ex, old_ey = e.x, e.y
            # Use shared FlowField steering for ordinary hordes far from player so they flank around cover!
            tgt_x, tgt_y = p.x, p.y
            if (not e.spec.boss) and e.kind not in ("gator", "strongman", "swamp_witch", "spitter", "lurker") and math.hypot(e.x - p.x, e.y - p.y) > 56.0:
                fvx, fvy = self.flow.sample(e.x, e.y)
                if fvx != 0.0 or fvy != 0.0:
                    tgt_x, tgt_y = e.x + fvx * 36.0, e.y + fvy * 36.0
            spawn_stomp, shoot_kind, wall_stunned = e.update(dt, tgt_x, tgt_y, slow, self.arena.obstacles)

            # Enemy enter / wade / exit water transitions & ripples!
            en_water = self.arena.is_in_water(e.x, e.y + 3)
            if en_water and not e.in_water:
                e.in_water = True
                e.water_trans_timer = 0.28
                e.water_trans_dir = 1
                self._spawn_water_splash(e.x, e.y, entering=True, volume=0.42)
            elif not en_water and e.in_water:
                e.in_water = False
                e.water_trans_timer = 0.26
                e.water_trans_dir = -1
                self._spawn_water_splash(e.x, e.y, entering=False, volume=0.36)

            etgt = 1.0 if e.in_water else 0.0
            e.water_depth += (etgt - e.water_depth) * min(1.0, dt * 10.0)
            if abs(e.water_depth - etgt) < 0.02:
                e.water_depth = etgt
            if e.in_water:
                e.water_ripple_timer -= dt
                if e.water_ripple_timer <= 0:
                    emoved = math.hypot(e.x - old_ex, e.y - old_ey)
                    e.water_ripple_timer = 0.22 if emoved > 0.2 else 0.58
                    self.ripples.append(
                        WaterRipple(e.x, e.y + 3, 3.0, 14.0 if e.kind == "gator" else 11.0, 0.44, 0.44, (152, 192, 158))
                    )
            if e.kind == "gator" and old_state != "lunge" and e.state == "lunge":
                self.audio.play("gator", 0.72)
            elif e.kind == "wolf" and old_state != "lunge" and e.state == "lunge":
                self.audio.play("gator", 0.45)
            elif e.kind == "street_dog" and old_state != "lunge" and e.state == "lunge":
                self.audio.play("bark", 0.62)
            elif e.kind in ("moccasin", "rattlesnake") and old_state != "lunge" and e.state == "lunge":
                self.audio.play("hiss", 0.62)
            # Cinder Beetle explodes on wall/end impact during rolling charge!
            if e.kind == "cinder_beetle" and old_state == "lunge" and (wall_stunned or e.state != "lunge"):
                e.rolled_explode = True
                e.dead = True
                self._explode(e.x, e.y, 34.0, 58.0, 115.0)
                self._on_enemy_killed(e)
                continue
            # Ringmaster Phase 2 transition below 50% HP!
            if e.kind == "ringmaster" and not e.phase2 and e.hp <= e.max_hp * 0.5:
                e.phase2 = True
                self.audio.play("boss_phase2", 0.95)
                self.shake = max(self.shake, 6.2)
                self.texts.append(FloatingText(e.x, e.y - 26, "PHASE 2!", COLOR_RED_BRIGHT, life=1.3))
                self.shockwaves.append(Shockwave(e.x, e.y + 4, 8.0, 78.0, 150.0, COLOR_RED_BRIGHT))
                for ox in (-24, 24):
                    bx, by, _ = resolve_circle_world(e.x + ox, e.y + 12, 6.0, self.arena.obstacles)
                    self.enemies.append(Enemy("balloon_runner", bx, by, hp_scale=1.0, rng=self.rng))

            # Generic Phase 2 triggers at 50% HP for the other 7 Sector Bosses!
            if e.spec.boss and e.kind not in ("ringmaster", "boss_deadeye", "boss_boomer") and (not e.phase2) and e.hp <= e.max_hp * 0.5:
                e.phase2 = True
                self.audio.play("boss_phase2", 0.95)
                self.shake = max(self.shake, 5.8)
                self.texts.append(FloatingText(e.x, e.y - 28, "PHASE 2!", COLOR_ORANGE, life=1.3))
                if e.kind == "boss_wrecker":
                    e.masked = False
                    # Roar triggers nearest intact parked City car alarm!
                    intact = [ac for ac in self.arena.alarm_cars if not ac.exploded and not ac.alarm_active]
                    if intact:
                        nearest = min(intact, key=lambda c: math.hypot(c.x - e.x, c.y - e.y))
                        nearest.alarm_active = True
                        nearest.alarm_timer = 3.5
                elif e.kind == "boss_wendigo":
                    self.blizzard_active = 10.0
                    for ox in (-26, 26):
                        wx, wy, _ = resolve_circle_world(e.x + ox, e.y + 10, 6.0, self.arena.obstacles)
                        self.enemies.append(Enemy("wolf", wx, wy, hp_scale=1.0, rng=self.rng))
                elif e.kind == "boss_conductor":
                    self.boss_blackout = True
                    door = self.rng.choice([(288, 98), (366, 98), (502, 98)])
                    e.x, e.y, _ = resolve_circle_world(door[0], door[1], e.radius, self.arena.obstacles)
                    self.audio.play("zap", 0.9)

            # Specimen Zero Phase 2 leaves continuous acid trail; armor strip countdown
            if e.armor_strip_timer > 0:
                e.armor_strip_timer = max(0.0, e.armor_strip_timer - dt)
            if e.kind == "boss_specimen_zero" and e.phase2:
                e.trail_timer -= dt
                if e.trail_timer <= 0:
                    e.trail_timer = 0.45
                    self.temp_acids.append(TempAcidPuddle(e.x, e.y, radius=13.0, life=4.2, max_life=4.2))
            if e.kind == "boss_bonejaw" and e.boss_submerged:
                e.water_ripple_timer -= dt
                if e.water_ripple_timer <= 0:
                    e.water_ripple_timer = 0.14
                    self.ripples.append(WaterRipple(e.x, e.y + 3, 4.0, 18.0, 0.45, 0.45, (198, 232, 198)))
                if e.phase2:
                    self.fog_active = max(self.fog_active, 2.0)
            if wall_stunned:
                self.audio.play("stun", 0.85)
                self.shake = max(self.shake, 3.2)
                self.texts.append(FloatingText(e.x, e.y - 16, "STUNNED!", COLOR_YELLOW, life=0.85))
            if shoot_kind:
                self._spawn_enemy_attack(e, shoot_kind, p.x, p.y)
            if spawn_stomp:
                if e.kind == "electro_brute":
                    self.audio.play("zap", 0.85)
                    col = COLOR_CYAN
                    for wp in self.arena.water_puddles:
                        if math.hypot(e.x - wp.cx, e.y - wp.cy) <= 135.0:
                            wp.electrified_timer = max(wp.electrified_timer, 2.5)
                else:
                    self.audio.play("stomp", 0.82)
                    col = (255, 132, 42) if e.kind == "juggernaut" else ((228, 166, 78) if e.kind == "prospector" else (246, 204, 72))
                self.shake = max(self.shake, 4.8)
                self.shockwaves.append(Shockwave(e.x, e.y + 4, 8.0, 74.0 if e.spec.boss else 54.0, 132.0, col))
                if e.kind == "juggernaut":
                    for _ in range(10):
                        a = self.rng.uniform(0, math.tau)
                        self.particles.append(Particle(e.x, e.y + 2, math.cos(a) * 65, math.sin(a) * 65, COLOR_ORANGE, 2, 0.35, 0.35))
                elif e.kind == "prospector":
                    for _ in range(10):
                        a = self.rng.uniform(0, math.tau)
                        self.particles.append(Particle(e.x, e.y + 4, math.cos(a) * 58, math.sin(a) * 58, (186, 134, 88), 3, 0.40, 0.40))

            # Melee damage against player
            if e.emerge_timer <= 0 and math.hypot(e.x - p.x, e.y - p.y) <= e.radius + p.radius + 2.0 and e.attack_cd <= 0:
                e.attack_cd = 0.75
                if e.kind == "cinder_beetle":
                    e.rolled_explode = True
                    e.dead = True
                    self._explode(e.x, e.y, 34.0, 58.0, 115.0)
                    self._on_enemy_killed(e)
                    continue
                if self._hurt_player(e.spec.damage, (e.x, e.y)):
                    self.audio.play("hurt", 0.88)
                    self.shake = max(self.shake, 4.2)
                    self.texts.append(FloatingText(p.x, p.y - 16, f"-{e.spec.damage} HP", COLOR_RED_BRIGHT, life=0.65))
                    if e.kind == "frost_spider":
                        p.chill_timer = 1.8
                        self.texts.append(FloatingText(p.x, p.y - 26, "CHILLED!", COLOR_CYAN, life=0.75))
                    if p.hp <= 0:
                        resolve_player_enemy_collisions(p, self.enemies, self.arena.obstacles)
                        self._trigger_game_over()
                        return

        self.enemies = [e for e in self.enemies if not e.dead]
        apply_enemy_separation_fast(self.enemies, self.arena.obstacles)
        resolve_player_enemy_collisions(p, self.enemies, self.arena.obstacles)

        # Shockwaves
        alive_sw: list[Shockwave] = []
        for sw in self.shockwaves:
            sw.radius += sw.speed * dt
            if not sw.hit_player:
                pd = math.hypot(p.x - sw.x, p.y - sw.y)
                if abs(pd - sw.radius) <= 6.5 and p.dash_timer <= 0:
                    sw.hit_player = True
                    if self._hurt_player(sw.damage, (sw.x, sw.y)):
                        self.audio.play("hurt", 0.82)
                        self.shake = max(self.shake, 4.0)
                        if p.hp <= 0:
                            self._trigger_game_over()
                            return
            if sw.radius < sw.max_radius:
                alive_sw.append(sw)
        self.shockwaves = alive_sw

        # Pickups (with magnet_mult attraction!)
        alive_pu: list[Pickup] = []
        mag_rad = 28.0 * self.perks.mods.magnet_mult
        for pu in self.pickups:
            pu.bob += dt * 4.5
            pu.life -= dt
            pd = math.hypot(p.x - pu.x, p.y - pu.y)
            if pd < mag_rad and pd > 1e-4:
                pull = 115.0 * self.perks.mods.magnet_mult * dt
                pu.x += ((p.x - pu.x) / pd) * min(pd, pull)
                pu.y += ((p.y - pu.y) / pd) * min(pd, pull)
            if pd <= p.radius + 9.0:
                self.audio.play("pickup", 0.82)
                if pu.kind == "ammo":
                    p.refill_ammo()
                    self.texts.append(FloatingText(pu.x, pu.y - 10, "+AMMO", COLOR_GOLD))
                elif pu.kind == "medkit":
                    p.hp = min(p.max_hp, p.hp + 2)
                    self.texts.append(FloatingText(pu.x, pu.y - 10, "+2 HP", COLOR_RED_BRIGHT))
                elif pu.kind == "grenade":
                    p.grenades = min(p.max_grenades, p.grenades + 1)
                    self.texts.append(FloatingText(pu.x, pu.y - 10, "+1 GRENADE", (142, 232, 128)))
                elif pu.kind == "overcharge":
                    p.overcharge_timer = OVERCHARGE_DURATION
                    self.texts.append(FloatingText(pu.x, pu.y - 10, "2X DAMAGE!", COLOR_YELLOW))
                elif pu.kind == "weapon_crate":
                    unlocked = [w for w in EXTRA_WEAPONS if w.id in self.save.unlocked_weapons]
                    if unlocked:
                        unowned = [w for w in unlocked if all(lw.id != w.id for lw in p.loadout)]
                        chosen_w = self.rng.choice(unowned if unowned else unlocked)
                        already = any(lw.id == chosen_w.id for lw in p.loadout)
                        slot_i = p.equip_weapon(chosen_w, keep_active=True)
                        self._check_weapon_evolutions()
                        if already:
                            self.texts.append(FloatingText(pu.x, pu.y - 14, f"{chosen_w.hud_label} +AMMO!", COLOR_CYAN, life=1.2))
                        else:
                            self.texts.append(FloatingText(pu.x, pu.y - 14, f"+[{slot_i + 1}] {chosen_w.hud_label}! (Q)", COLOR_CYAN, life=1.5))
                    else:
                        p.refill_ammo()
                        self.texts.append(FloatingText(pu.x, pu.y - 10, "+AMMO", COLOR_GOLD))
                continue
            if pu.life > 0:
                alive_pu.append(pu)
        self.pickups = alive_pu

        # Enemy projectiles (acid globs, ice shards, circus fire orbs, plasma bolts!)
        alive_ep: list[EnemyProjectile] = []
        for ep in self.enemy_projectiles:
            ep.x += ep.vx * dt
            ep.y += ep.vy * dt
            ep.life -= dt
            hit_wall = ep.x < 8 or ep.x > WORLD_W - 8 or ep.y < 12 or ep.y > WORLD_H - 8
            if ep.kind == "plasma":
                for wp in self.arena.water_puddles:
                    if math.hypot((ep.x - wp.cx) / max(1.0, wp.rx), (ep.y - wp.cy) / max(1.0, wp.ry)) <= 1.15:
                        wp.electrified_timer = max(wp.electrified_timer, 2.5)
            if not hit_wall:
                for obs in self.arena.obstacles:
                    if obs.collidepoint(ep.x, ep.y):
                        hit_wall = True
                        break
            if hit_wall or ep.life <= 0:
                if ep.kind == "acid":
                    self.temp_acids.append(TempAcidPuddle(ep.x, ep.y, radius=16.0, life=4.2, max_life=4.2))
                continue
            if math.hypot(ep.x - p.x, ep.y - p.y) <= ep.radius + p.radius and p.dash_timer <= 0:
                if self._hurt_player(ep.damage, (ep.x, ep.y)):
                    self.audio.play("zap" if ep.kind == "plasma" else "hurt", 0.82)
                    self.shake = max(self.shake, 3.6)
                    if ep.kind == "acid":
                        self.temp_acids.append(TempAcidPuddle(ep.x, ep.y, radius=16.0, life=4.2, max_life=4.2))
                    if p.hp <= 0:
                        self._trigger_game_over()
                        return
                continue
            alive_ep.append(ep)
        self.enemy_projectiles = alive_ep

        # Temp acid puddles + temp lava puddles + biome-specific interactive mechanics!
        alive_acids: list[TempAcidPuddle] = []
        for ta in self.temp_acids:
            ta.life -= dt
            if ta.life > 0:
                alive_acids.append(ta)
        self.temp_acids = alive_acids

        self._update_biome_mechanics(dt)

        # Shell casings (settle permanently onto decals!)
        alive_casings: list[ShellCasing] = []
        for c in self.casings:
            c.life -= dt
            c.x += c.vx * dt
            c.y += c.vy * dt
            c.vz -= 240.0 * dt
            c.z += c.vz * dt
            if c.z <= 0:
                c.z = 0
                c.vz = -c.vz * 0.35
                c.vx *= 0.55
                c.vy *= 0.55
            if c.life <= 0:
                pygame.draw.rect(self.arena.decals, c.color, (int(c.x), int(c.y), 2, 1))
            else:
                alive_casings.append(c)
        self.casings = alive_casings

        # Particles, water ripples, blast flashes, floating texts
        self.particles = [
            pt for pt in self.particles
            if self._step_particle(pt, dt)
        ]
        alive_ripples: list[WaterRipple] = []
        for rp in self.ripples:
            rp.life -= dt
            if rp.life > 0:
                progress = 1.0 - (rp.life / rp.max_life)
                rp.radius = 2.0 + (rp.max_radius - 2.0) * progress
                alive_ripples.append(rp)
        self.ripples = alive_ripples
        self.blast_flashes = [(bx, by, bt - dt) for bx, by, bt in self.blast_flashes if bt - dt > 0]
        self.texts = [
            ft for ft in self.texts
            if self._step_text(ft, dt)
        ]

        if p.hp <= 2 and p.hp > 0:
            self._heartbeat_cd -= dt
            if self._heartbeat_cd <= 0.0:
                self._heartbeat_cd = 0.95
                self.audio.play("heartbeat", 0.55)
        else:
            self._heartbeat_cd = 0.0

        # Update lightweight 3-frame death collapse sprites
        if self.death_fx:
            self.death_fx = [[d[0], d[1], d[2], d[3] - dt, d[4]] for d in self.death_fx if d[3] - dt > 0]

        # Wave clear check!
        if not self.spawn_queue and not self.enemies:
            if self.save.settings.get("show_hints", True):
                self.save.settings["show_hints"] = False
                persist_save_data(self.save)
            self.audio.play("wave_clear", 0.85)
            # Partial wave-clear heal (+1 extra right before a boss wave!)
            heal_amt = max(1, round(p.max_hp * 0.25)) + (1 if self.wave_num % 3 == 2 else 0)
            p.hp = min(p.max_hp, p.hp + heal_amt)
            # Skill-based wave bonuses: clear + flawless + speed!
            clear_bonus = 250 * self.wave_num
            no_dmg_bonus = 500 if self._wave_damage_taken == 0 else 0
            elapsed = max(0.0, self.time - self._wave_start_time)
            speed_bonus = max(0, int((45.0 - elapsed) * 15))
            self.score += clear_bonus + no_dmg_bonus + speed_bonus
            bits = [f"+{heal_amt} HP", f"+{clear_bonus + speed_bonus} PTS"]
            if no_dmg_bonus > 0:
                bits.append("NO-DMG +500!")
            self.wave_clear_bonus_txt = "  ".join(bits)
            self.bus.emit(EV_WAVE_CLEARED, wave=self.wave_num)
            drafted = self.perks.draft(3)
            self.wave_clear_choices = drafted if drafted else self.rng.sample(UPGRADES, k=3)
            if self.wave_num == 24 and not self.victory_shown:
                self.victory_shown = True
                self.state = STATE_VICTORY
            else:
                self.state = STATE_WAVE_CLEAR
            self.weapon_wheel_open = False
            self.shake = 0.0
            self.mouse_left_down = False
            self.shoot_buffer = 0.0
            self.pending_shoot = False
            pygame.mouse.set_visible(True)

        # AI Director pacing + shared FlowField update
        self.director.update(dt, p.hp / max(1, p.max_hp), len(self.enemies), self.wave_num, self.difficulty)
        self.flow.update(dt, p.x, p.y)

        # Deployable turrets, proximity mines & decoys
        for tx, ty, ex, ey in update_turrets(self.turrets, self.enemies, dt):
            ang = math.atan2(ey - ty, ex - tx)
            self.bullets.append(Bullet(tx, ty, math.cos(ang) * 340.0, math.sin(ang) * 340.0, 14.0, 35.0, (124, 244, 255), 8.0))
            self.audio.play("pistol", 0.25)
        for m_obj in self.mines:
            if not m_obj.alive:
                continue
            if m_obj.arm_timer > 0:
                m_obj.arm_timer = max(0.0, m_obj.arm_timer - dt)
                continue
            if any((not e.dead) and math.hypot(e.x - m_obj.x, e.y - m_obj.y) <= m_obj.trigger_radius + e.radius for e in self.enemies):
                m_obj.alive = False
                self._explode(m_obj.x, m_obj.y, m_obj.blast_radius, m_obj.damage, 210.0)
        self.mines = [m_obj for m_obj in self.mines if m_obj.alive]
        for dc in self.decoys:
            dc.life -= dt
        self.decoys = [dc for dc in self.decoys if dc.life > 0]

        # Camera follows player smoothly with subtle aim lead (managed by Camera module)
        self.camera.x = self.cam_x
        self.camera.y = self.cam_y
        self.camera.shake = self.shake
        focus = self.boss_intro_pos if self.boss_intro_timer > 0.2 else None
        self.camera.update(
            dt, p.x, p.y, self.mouse_virt[0], self.mouse_virt[1],
            focus_override=focus, lead_strength=26.0,
        )
        self.cam_x = self.camera.x
        self.cam_y = self.camera.y

    def _spawn_enemy_attack(self, e: Enemy, kind: str, px: float, py: float) -> None:
        """Spawns signature ranged attacks for Bloated, Ice Brute, Ringmaster, and Electro-Brute."""
        base_ang = math.atan2(py - e.y, px - e.x)
        if kind == "acid":
            self.audio.play("spit", 0.72)
            for off in (0.0,):
                a = base_ang + off
                self.enemy_projectiles.append(
                    EnemyProjectile(e.x, e.y - 3, math.cos(a) * 124.0, math.sin(a) * 124.0, "acid", 4.5, 1, (112, 224, 48), (222, 255, 168), life=1.35)
                )
        elif kind == "ice":
            self.audio.play("spit", 0.65)
            for off in (-0.26, 0.0, 0.26):
                a = base_ang + off
                self.enemy_projectiles.append(
                    EnemyProjectile(e.x, e.y - 3, math.cos(a) * 142.0, math.sin(a) * 142.0, "ice", 3.5, 1, (82, 206, 255), (228, 252, 255), life=1.5)
                )
        elif kind == "plasma":
            self.audio.play("zap", 0.78)
            self.enemy_projectiles.append(
                EnemyProjectile(e.x, e.y - 4, math.cos(base_ang) * 158.0, math.sin(base_ang) * 158.0, "plasma", 5.0, 1, (72, 218, 255), (236, 254, 255), life=1.55)
            )
        elif kind == "dynamite":
            self.audio.play("dash", 0.55)
            self.dynamites.append(DynamiteStick(e.x, e.y - 4, math.cos(base_ang) * 112.0, math.sin(base_ang) * 112.0))
        elif kind == "summon_minion":
            self.audio.play("groan", 0.65)
            for ox in (-16.0, 16.0):
                self.enemies.append(Enemy("shambler", max(16.0, min(WORLD_W - 16.0, e.x + ox)), e.y, self.wave_num))
            self.texts.append(FloatingText(e.x, e.y - 18, "RISE!", (178, 128, 255), life=0.65))
        elif kind == "scream_horde":
            self.audio.play("boss_horn", 0.55)
            self.spawn_queue.extend(["runner", "runner", "shambler"])
            self.texts.append(FloatingText(e.x, e.y - 18, "HORDE CALLED!", COLOR_RED_BRIGHT, life=0.85))
        elif kind == "fire":
            self.audio.play("stomp", 0.62)
            for off in (-0.34, 0.0, 0.34):
                a = base_ang + off
                self.enemy_projectiles.append(
                    EnemyProjectile(e.x, e.y - 8, math.cos(a) * 136.0, math.sin(a) * 136.0, "fire", 4.5, 1, (255, 128, 36), (255, 246, 178), life=1.65)
                )
            if e.kind == "ringmaster" and e.phase2:
                self.boomerangs.append(TopHatBoomerang(e.x, e.y - 10, math.cos(base_ang) * 158.0, math.sin(base_ang) * 158.0, e))
        # --- 8 Sector Boss Special Attacks ---
        elif kind == "debris":
            self.audio.play("stomp", 0.85)
            self.enemy_projectiles.append(
                EnemyProjectile(e.x, e.y - 6, math.cos(base_ang) * 195.0, math.sin(base_ang) * 195.0, "fire", 6.5, 2, (132, 124, 118), (222, 206, 188), life=1.8)
            )
        elif kind == "mortar":
            self.audio.play("spit", 0.85)
            for _ in range(4):
                mx = max(38.0, min(WORLD_W - 38.0, px + self.rng.uniform(-76, 76)))
                my = max(48.0, min(WORLD_H - 38.0, py + self.rng.uniform(-64, 64)))
                self.acid_mortars.append(AcidMortar(mx, my, 22.0, 1.05, 1.05))
        elif kind == "mitosis":
            self.audio.play("spit", 0.72)
            for ox in (-16, 16):
                rx, ry, _ = resolve_circle_world(e.x + ox, e.y + 8, 4.0, self.arena.obstacles)
                self.enemies.append(Enemy("lab_rat", rx, ry, hp_scale=1.0, rng=self.rng))
        elif kind == "dive_start":
            self.audio.play("dive_splash", 0.88)
            self._spawn_water_splash(e.x, e.y, entering=True, volume=0.7)
        elif kind == "dive_ambush":
            self.audio.play("dive_splash", 0.95)
            self.shake = max(self.shake, 5.2)
            self.shockwaves.append(Shockwave(e.x, e.y + 4, 8.0, 56.0, 145.0, (164, 214, 178)))
        elif kind == "tail_wave":
            self.audio.play("dive_splash", 0.78)
            for off in (-0.65, -0.32, 0.0, 0.32, 0.65):
                a = base_ang + off
                self.enemy_projectiles.append(
                    EnemyProjectile(e.x, e.y - 2, math.cos(a) * 142.0, math.sin(a) * 142.0, "acid", 4.5, 1, (98, 164, 128), (208, 244, 218), life=1.45)
                )
        elif kind == "molten_sweep":
            self.audio.play("explosion", 0.55)
            for off in (-0.9, -0.54, -0.18, 0.18, 0.54, 0.9):
                a = base_ang + off
                self.enemy_projectiles.append(
                    EnemyProjectile(e.x, e.y - 4, math.cos(a) * 148.0, math.sin(a) * 148.0, "fire", 5.0, 1, (255, 108, 24), (255, 232, 112), life=1.45)
                )
        elif kind == "slag_rain":
            self.audio.play("klaxon", 0.82)
            for _ in range(3):
                sx = max(48.0, min(WORLD_W - 48.0, px + self.rng.uniform(-68, 68)))
                sy = max(56.0, min(WORLD_H - 48.0, py + self.rng.uniform(-56, 56)))
                self.slag_warnings.append(SlagWarning(sx, sy, 26.0, 1.4, 1.4))
        elif kind == "cinder_ring":
            self.audio.play("stomp", 0.75)
            for k in range(8):
                a = e.spiral_ang + k * (math.tau / 8.0)
                self.enemy_projectiles.append(
                    EnemyProjectile(e.x, e.y - 4, math.cos(a) * 116.0, math.sin(a) * 116.0, "fire", 4.5, 1, (255, 128, 32), (255, 244, 168), life=1.85)
                )
        elif kind == "cryo_beam":
            self.audio.play("laser_charge", 0.85)
            self.cryo_beams.append(CryoBeam(e.x, e.y - 6, base_ang, 220.0, 0.65, 0.34))
        elif kind == "ice_slam":
            self.audio.play("stomp", 0.90)
            self.shake = max(self.shake, 5.8)
            for k in range(8):
                a = k * (math.tau / 8.0)
                self.enemy_projectiles.append(
                    EnemyProjectile(e.x, e.y - 2, math.cos(a) * 145.0, math.sin(a) * 145.0, "ice", 3.5, 1, (82, 206, 255), (228, 252, 255), life=1.45)
                )
        elif kind == "deadeye_burst":
            self.audio.play("pistol", 0.80)
            for off in (-0.14, 0.0, 0.14):
                a = base_ang + off
                self.enemy_projectiles.append(
                    EnemyProjectile(e.x, e.y - 4, math.cos(a) * 195.0, math.sin(a) * 195.0, "fire", 3.5, 1, (255, 202, 72), (255, 252, 214), life=1.55)
                )
        elif kind == "boomer_tnt":
            self.audio.play("dash", 0.65)
            for off in (-0.28, 0.28):
                a = base_ang + off
                self.dynamites.append(DynamiteStick(e.x, e.y - 4, math.cos(a) * 124.0, math.sin(a) * 124.0))
        elif kind == "rail_overload":
            self.audio.play("zap", 0.95)
            self.shake = max(self.shake, 4.6)
            for wp in self.arena.water_puddles:
                wp.electrified_timer = max(wp.electrified_timer, 3.0)
            self.texts.append(FloatingText(e.x, e.y - 24, "OVERLOAD!", COLOR_CYAN, life=0.9))
        elif kind == "plasma_fan":
            self.audio.play("zap", 0.85)
            for off in (-0.52, -0.26, 0.0, 0.26, 0.52):
                a = base_ang + off
                self.enemy_projectiles.append(
                    EnemyProjectile(e.x, e.y - 4, math.cos(a) * 160.0, math.sin(a) * 160.0, "plasma", 4.5, 1, (72, 218, 255), (236, 254, 255), life=1.65)
                )
        elif kind == "express_summon":
            self.audio.play("whistle", 0.95)
            self.train_warn = 1.6
            self.shockwaves.append(Shockwave(e.x, e.y + 4, 8.0, 88.0, 165.0, COLOR_CYAN))

    def _detonate_car(self, ac) -> None:
        if ac.exploded:
            return
        ac.exploded = True
        ac.alarm_active = False
        self._explode(ac.x, ac.y, 76.0, 185.0, 260.0)
        pygame.draw.ellipse(self.arena.decals, (22, 20, 22, 210), (int(ac.x - ac.w * 0.5), int(ac.y - ac.h * 0.4), int(ac.w), int(ac.h * 0.85)))
        if 0 <= ac.prop_idx < len(self.arena.props):
            self.arena.props[ac.prop_idx].key = "car_flipped"

    def _update_biome_mechanics(self, dt: float) -> None:
        p = self.player
        bid = self.arena.biome.id

        # --- CITY STREETS: Car Alarms & Detonation ---
        if self.alarm_sfx_cd > 0:
            self.alarm_sfx_cd -= dt
        any_alarm = False
        for ac in self.arena.alarm_cars:
            if ac.alarm_active and not ac.exploded:
                any_alarm = True
                ac.alarm_timer -= dt
                if ac.alarm_timer <= 0:
                    self._detonate_car(ac)
        if any_alarm and self.alarm_sfx_cd <= 0:
            self.alarm_sfx_cd = 0.58
            self.audio.play("alarm", 0.58)

        # --- BIO-LAB: Shootable Steam Valves ---
        for sv in self.arena.steam_valves:
            if sv.cooldown > 0:
                sv.cooldown = max(0.0, sv.cooldown - dt)
            if sv.active_timer > 0:
                sv.active_timer = max(0.0, sv.active_timer - dt)
        alive_sc: list[SteamCone] = []
        for sc in self.steam_cones:
            sc.life -= dt
            if sc.life > 0:
                # Clear temp acid puddles in steam path!
                self.temp_acids = [
                    ta for ta in self.temp_acids
                    if not (0 < (ta.x - sc.x) * sc.dir_x + (ta.y - sc.y) * sc.dir_y < sc.length
                            and abs(-(ta.x - sc.x) * sc.dir_y + (ta.y - sc.y) * sc.dir_x) < 26.0)
                ]
                for e in self.enemies:
                    if e.dead:
                        continue
                    rx, ry = e.x - sc.x, e.y - sc.y
                    along = rx * sc.dir_x + ry * sc.dir_y
                    perp = abs(-rx * sc.dir_y + ry * sc.dir_x)
                    if 0 < along < sc.length and perp < 24.0:
                        e.kb_vx += sc.dir_x * 260.0 * dt
                        e.kb_vy += sc.dir_y * 260.0 * dt
                        e.take_damage(18.0 * dt, 0.0, 0.0)
                        if e.kind == "boss_specimen_zero":
                            e.armor_strip_timer = 2.5
                        if e.dead:
                            self._on_enemy_killed(e)
                alive_sc.append(sc)
        self.steam_cones = alive_sc

        # --- DEAD BAYOU: Rolling Swamp Fog ---
        if bid == "bayou":
            if self.fog_active > 0:
                self.fog_active -= dt
                self.fog_x += 78.0 * dt
            else:
                self.fog_timer -= dt
                if self.fog_timer <= 0:
                    self.fog_timer = 14.0
                    self.fog_active = 9.0
                    self.fog_x = -220.0

        # --- SMELTERY: Overhead Molten Slag Pour ---
        if bid == "smeltery":
            self.slag_cd -= dt
            if self.slag_cd <= 0:
                self.slag_cd = 12.0
                sx = self.rng.uniform(110.0, WORLD_W - 110.0)
                sy = self.rng.uniform(96.0, WORLD_H - 96.0)
                self.slag_warnings.append(SlagWarning(sx, sy, 28.0, 1.6, 1.6))
                self.audio.play("klaxon", 0.72)
        alive_sw: list[SlagWarning] = []
        for sw in self.slag_warnings:
            sw.timer -= dt
            if sw.timer <= 0:
                self.audio.play("explosion", 0.78)
                self.shake = max(self.shake, 4.5)
                self.temp_lavas.append(TempLavaPuddle(sw.x, sw.y, sw.radius, 4.0, 4.0))
                for _ in range(18):
                    a = self.rng.uniform(0, math.tau)
                    sp = self.rng.uniform(25, 115)
                    self.particles.append(Particle(sw.x, sw.y, math.cos(a) * sp, math.sin(a) * sp, self.rng.choice((COLOR_YELLOW, COLOR_ORANGE)), 3, 0.35, 0.35))
                for e in self.enemies:
                    if not e.dead and math.hypot(e.x - sw.x, e.y - sw.y) <= sw.radius + e.radius:
                        e.take_damage(78.0, 0.0, 0.0)
                        if e.dead:
                            self._on_enemy_killed(e)
                if math.hypot(p.x - sw.x, p.y - sw.y) <= sw.radius and p.dash_timer <= 0:
                    self._hurt_player(1, (sw.x, sw.y), is_hazard=True)
            else:
                alive_sw.append(sw)
        self.slag_warnings = alive_sw
        self.temp_lavas = [
            TempLavaPuddle(lv.x, lv.y, lv.radius, lv.life - dt, lv.max_life)
            for lv in self.temp_lavas if lv.life - dt > 0
        ]

        # --- FROST BASE: Blizzard Wind Gusts ---
        if bid == "frost":
            if self.blizzard_active > 0:
                self.blizzard_active -= dt
            else:
                self.blizzard_timer -= dt
                if self.blizzard_timer <= 0:
                    self.blizzard_timer = 15.0
                    self.blizzard_active = 4.0
                    self.blizzard_dir = self.rng.choice((-1.0, 1.0))
                    self.audio.play("wind", 0.72)

        # --- DEAD CARNIVAL: Shootable Circus Cannonballs ---
        for cc in self.arena.circus_cannons:
            if cc.cooldown > 0:
                cc.cooldown = max(0.0, cc.cooldown - dt)
            if cc.recoil > 0:
                cc.recoil = max(0.0, cc.recoil - dt * 5.0)
        alive_cb: list[Cannonball] = []
        for cb in self.cannonballs:
            cb.x += cb.vx * dt
            cb.y += cb.vy * dt
            cb.life -= dt
            if cb.life <= 0 or cb.x < 10 or cb.x > WORLD_W - 10 or cb.y < 14 or cb.y > WORLD_H - 10:
                continue
            for e in self.enemies:
                if (not e.dead) and id(e) not in cb.hit_ids and math.hypot(e.x - cb.x, e.y - cb.y) <= cb.radius + e.radius + 4:
                    cb.hit_ids.add(id(e))
                    dmg = cb.damage if e.kind != "ringmaster" else max(cb.damage, e.max_hp * 0.20)
                    e.take_damage(dmg, cb.vx * 0.9, cb.vy * 0.4)
                    if e.kind == "ringmaster":
                        e.stun_timer = max(e.stun_timer, 1.2)
                        self.texts.append(FloatingText(e.x, e.y - 26, "CANNON STUN!", COLOR_GOLD, life=0.95))
                    self.shake = max(self.shake, 3.2)
                    if e.dead:
                        self._on_enemy_killed(e)
            alive_cb.append(cb)
        self.cannonballs = alive_cb

        # --- DUST CANYON: Drifting Dust Devils & Outlaw Dynamite ---
        if bid == "canyon":
            self.dust_devil_cd -= dt
            if self.dust_devil_cd <= 0 and len(self.dust_devils) < 2:
                self.dust_devil_cd = 10.5
                self.dust_devils.append(DustDevil(self.rng.uniform(140, 260), self.rng.uniform(96, 250), self.rng.uniform(22, 42), self.rng.uniform(-14, 14), 22.0, 7.0))
        alive_dd: list[DustDevil] = []
        for dd in self.dust_devils:
            dd.life -= dt
            dd.phase += dt * 14.0
            dd.x += dd.vx * dt
            dd.y += dd.vy * dt
            for e in self.enemies:
                if (not e.dead) and (not e.spec.heavy) and math.hypot(e.x - dd.x, e.y - dd.y) <= dd.radius * 1.4:
                    e.kb_vx += (dd.x - e.x) * 2.5 * dt
                    e.kb_vy += (dd.y - e.y) * 2.5 * dt
            if dd.life > 0:
                alive_dd.append(dd)
        self.dust_devils = alive_dd

        alive_dyn: list[DynamiteStick] = []
        for dn in self.dynamites:
            dn.fuse -= dt
            dn.x += dn.vx * dt
            dn.y += dn.vy * dt
            dn.vz -= 250.0 * dt
            dn.z += dn.vz * dt
            if dn.z <= 0:
                dn.z = 0.0
                dn.vz *= -0.35
                dn.vx *= 0.65
                dn.vy *= 0.65
            if dn.fuse <= 0:
                self._explode(dn.x, dn.y, 44.0, 72.0, 165.0)
            else:
                alive_dyn.append(dn)
        self.dynamites = alive_dyn

        # --- SUBWAY: Passing Express Train along REAL top track & Electrified Puddles ---
        if bid == "subway":
            track_y0, track_y1 = (368.0, 420.0) if self.arena.variant == "BOSS" else (344.0, 398.0)
            if self.train_active:
                self.train_x += 620.0 * dt
                self.shake = max(self.shake, 3.2)
                for e in self.enemies:
                    if not e.dead and track_y0 <= e.y <= track_y1 and self.train_x - 620 <= e.x <= self.train_x:
                        e.dead = True
                        self._on_enemy_killed(e)
                        self.texts.append(FloatingText(e.x, e.y - 12, "SPLAT!", COLOR_CYAN, life=0.6))
                if self.train_x > WORLD_W + 660:
                    self.train_active = False
            elif self.train_warn > 0:
                self.train_warn -= dt
                if self.train_warn <= 0:
                    self.train_active = True
                    self.train_x = -20.0
                    self.audio.play("train_pass", 0.90)
            else:
                self.train_timer -= dt
                if self.train_timer <= 0:
                    self.train_timer = 18.0
                    self.train_warn = 2.0
                    self.audio.play("train_bell", 0.85)

        for wp in self.arena.water_puddles:
            if wp.electrified_timer > 0:
                wp.electrified_timer = max(0.0, wp.electrified_timer - dt)
                wp.tick_timer += dt
                if wp.tick_timer >= 0.38:
                    wp.tick_timer = 0.0
                    for e in self.enemies:
                        if not e.dead and math.hypot((e.x - wp.cx) / max(1.0, wp.rx), (e.y - wp.cy) / max(1.0, wp.ry)) <= 1.15:
                            e.take_damage(16.0, 0.0, 0.0)
                            if e.dead:
                                self._on_enemy_killed(e)

        # Specimen Zero Acid Mortars
        alive_m: list[AcidMortar] = []
        for am in self.acid_mortars:
            am.timer -= dt
            if am.timer <= 0:
                self.temp_acids.append(TempAcidPuddle(am.x, am.y, radius=am.radius, life=5.2, max_life=5.2))
                if math.hypot(p.x - am.x, p.y - am.y) <= am.radius and p.dash_timer <= 0:
                    self._hurt_player(1, (am.x, am.y), is_hazard=True)
            else:
                alive_m.append(am)
        self.acid_mortars = alive_m

        # Ringmaster Phase 2 Top-Hat Boomerangs
        alive_bm: list[TopHatBoomerang] = []
        for bm in self.boomerangs:
            bm.life -= dt
            bm.spin += dt * 16.0
            if bm.life < 0.85:
                bm.returning = True
            if bm.returning and bm.owner is not None and not bm.owner.dead:
                dx, dy = bm.owner.x - bm.x, bm.owner.y - bm.y
                d = math.hypot(dx, dy)
                if d > 1e-5:
                    bm.vx += (dx / d) * 360.0 * dt
                    bm.vy += (dy / d) * 360.0 * dt
            bm.x += bm.vx * dt
            bm.y += bm.vy * dt
            if math.hypot(p.x - bm.x, p.y - bm.y) <= p.radius + 7.0 and p.dash_timer <= 0:
                self._hurt_player(1, (bm.x, bm.y))
                self.audio.play("hurt", 0.72)
            elif bm.life > 0:
                alive_bm.append(bm)
        self.boomerangs = alive_bm

        # Alpha Wendigo Cryo-Freeze Beams
        alive_cbm: list[CryoBeam] = []
        for bm in self.cryo_beams:
            if bm.telegraph > 0:
                bm.telegraph -= dt
                alive_cbm.append(bm)
            elif bm.active > 0:
                bm.active -= dt
                if not bm.hit_player and p.dash_timer <= 0:
                    dx, dy = math.cos(bm.ang), math.sin(bm.ang)
                    rx, ry = p.x - bm.x0, p.y - bm.y0
                    along = rx * dx + ry * dy
                    perp = abs(-rx * dy + ry * dx)
                    if 0 <= along <= bm.length and perp <= p.radius + 6.0:
                        bm.hit_player = True
                        self._hurt_player(1, (bm.x0, bm.y0))
                        p.chill_timer = 1.8
                        self.texts.append(FloatingText(p.x, p.y - 24, "FROZEN!", COLOR_CYAN, life=0.8))
                alive_cbm.append(bm)
        self.cryo_beams = alive_cbm
        # (boss_intro_timer is handled solely by BossIntroController in STATE_BOSS_INTRO)

    def _seed_ambient(self, count: int = 16) -> None:
        """Pre-populates 12-18 ambient depth particles so every arena feels alive on frame 1."""
        self.ambient_motes.clear()
        bid = self.arena.biome.id
        for _ in range(count):
            mx = self.rng.uniform(0, WORLD_W)
            my = self.rng.uniform(24, WORLD_H - 18)
            ph = self.rng.uniform(0, math.tau)
            if bid == "frost":
                self.ambient_motes.append(AmbientMote(mx, my, self.rng.uniform(-28, -16), self.rng.uniform(30, 52), (226, 238, 250), self.rng.choice((1, 2)), ph, 4.5, 4.5, "snow"))
            elif bid == "smeltery":
                self.ambient_motes.append(AmbientMote(mx, my, self.rng.uniform(-12, 12), self.rng.uniform(-32, -16), self.rng.choice((COLOR_ORANGE, COLOR_YELLOW)), self.rng.choice((1, 2)), ph, 2.8, 2.8, "ember"))
            elif bid == "bayou":
                self.ambient_motes.append(AmbientMote(mx, my, self.rng.uniform(-9, 9), self.rng.uniform(-7, 7), (244, 224, 96), 2, ph, 3.6, 3.6, "firefly"))
            elif bid == "biolab":
                self.ambient_motes.append(AmbientMote(mx, my, self.rng.uniform(-6, 6), self.rng.uniform(-15, -5), COLOR_ACID, 2, ph, 2.8, 2.8, "spore"))
            elif bid == "canyon":
                self.ambient_motes.append(AmbientMote(mx, my, self.rng.uniform(46, 82), self.rng.uniform(-6, 10), (226, 178, 124), 2, ph, 4.0, 4.0, "dust"))
            elif bid == "carnival":
                col = self.rng.choice(((238, 72, 76), (252, 212, 74), (92, 186, 242), (242, 238, 222)))
                self.ambient_motes.append(AmbientMote(mx, my, self.rng.uniform(-12, 12), self.rng.uniform(14, 26), col, 2, ph, 4.2, 4.2, "confetti"))
            elif bid == "subway":
                is_spark = self.rng.random() < 0.55
                if is_spark:
                    self.ambient_motes.append(AmbientMote(mx, self.rng.choice((78, 294, 316)) + self.rng.uniform(-8, 8), self.rng.uniform(-22, 22), self.rng.uniform(-28, -8), COLOR_CYAN, 1, ph, 0.85, 0.85, "spark"))
                else:
                    self.ambient_motes.append(AmbientMote(mx, my, 0.0, self.rng.uniform(68, 104), (146, 218, 242), 1, 0.0, 0.9, 0.9, "drip"))
            else:
                self.ambient_motes.append(AmbientMote(mx, my, self.rng.uniform(-8, 10), self.rng.uniform(6, 14), (192, 186, 174), 1, ph, 3.6, 3.6, "ash"))

    def _step_ambient(self, dt: float) -> None:
        """Spawns and animates living atmospheric weather & biome storytelling particles."""
        bid = self.arena.biome.id
        self.ambient_spawn_timer -= dt
        cap = 48 if (bid == "frost" and self.blizzard_active > 0) else 32
        if self.ambient_spawn_timer <= 0 and len(self.ambient_motes) < cap:
            if bid == "frost":
                self.ambient_spawn_timer = 0.032 if self.blizzard_active > 0 else 0.065
                self.ambient_motes.append(AmbientMote(self.rng.uniform(0, WORLD_W), self.cam_y - 6, self.rng.uniform(-34, -18), self.rng.uniform(34, 58), (226, 238, 250), self.rng.choice((1, 2)), self.rng.uniform(0, 6.2), 5.0, 5.0, "snow"))
            elif bid == "smeltery":
                self.ambient_spawn_timer = 0.08
                self.ambient_motes.append(AmbientMote(self.rng.uniform(0, WORLD_W), self.rng.uniform(80, WORLD_H), self.rng.uniform(-12, 12), self.rng.uniform(-34, -18), self.rng.choice((COLOR_ORANGE, COLOR_YELLOW)), self.rng.choice((1, 2)), self.rng.uniform(0, 6.2), 2.8, 2.8, "ember"))
            elif bid == "bayou":
                self.ambient_spawn_timer = 0.14
                self.ambient_motes.append(AmbientMote(self.rng.uniform(20, WORLD_W - 20), self.rng.uniform(20, WORLD_H - 20), self.rng.uniform(-10, 10), self.rng.uniform(-8, 8), (244, 224, 96), 2, self.rng.uniform(0, 6.2), 3.6, 3.6, "firefly"))
            elif bid == "biolab":
                self.ambient_spawn_timer = 0.14
                self.ambient_motes.append(AmbientMote(self.rng.uniform(20, WORLD_W - 20), self.rng.uniform(40, WORLD_H - 20), self.rng.uniform(-6, 6), self.rng.uniform(-16, -6), COLOR_ACID, 2, self.rng.uniform(0, 6.2), 2.8, 2.8, "spore"))
            elif bid == "canyon":
                self.ambient_spawn_timer = 0.075
                self.ambient_motes.append(AmbientMote(self.cam_x - 8, self.rng.uniform(20, WORLD_H - 20), self.rng.uniform(52, 86), self.rng.uniform(-8, 12), (226, 178, 124), 2, self.rng.uniform(0, 6.2), 4.5, 4.5, "dust"))
            elif bid == "carnival":
                self.ambient_spawn_timer = 0.12
                col = self.rng.choice(((238, 72, 76), (252, 212, 74), (92, 186, 242), (242, 238, 222)))
                self.ambient_motes.append(AmbientMote(self.rng.uniform(0, WORLD_W), self.cam_y - 6, self.rng.uniform(-14, 14), self.rng.uniform(16, 28), col, 2, self.rng.uniform(0, 6.2), 4.6, 4.6, "confetti"))
            elif bid == "subway":
                self.ambient_spawn_timer = 0.12
                if self.rng.random() < 0.55:
                    sy = self.rng.choice((78.0, 294.0, 316.0))
                    self.ambient_motes.append(AmbientMote(self.rng.uniform(30, WORLD_W - 30), sy, self.rng.uniform(-24, 24), self.rng.uniform(-32, -8), self.rng.choice((COLOR_CYAN, COLOR_WHITE)), 1, 0.0, 0.55, 0.55, "spark"))
                else:
                    self.ambient_motes.append(AmbientMote(self.rng.uniform(20, WORLD_W - 20), self.rng.uniform(86, 260), 0.0, self.rng.uniform(72, 110), (146, 218, 242), 1, 0.0, 0.9, 0.9, "drip"))
            else:
                self.ambient_spawn_timer = 0.16
                self.ambient_motes.append(AmbientMote(self.rng.uniform(0, WORLD_W), self.rng.uniform(20, WORLD_H - 20), self.rng.uniform(-8, 10), self.rng.uniform(6, 14), (192, 186, 174), 1, self.rng.uniform(0, 6.2), 3.6, 3.6, "ash"))

        alive: list[AmbientMote] = []
        for m in self.ambient_motes:
            m.life -= dt
            m.phase += dt * 4.2
            m.x += (m.vx + (math.sin(m.phase) * 8.0 if m.kind in ("confetti", "firefly", "spore") else 0.0)) * dt
            m.y += m.vy * dt
            if m.life > 0:
                alive.append(m)
        self.ambient_motes = alive

    def _spawn_enemy(self, kind: str) -> None:
        # Pick spawn point safely away from the player
        candidates = [sp for sp in self.arena.spawn_points if math.hypot(sp[0] - self.player.x, sp[1] - self.player.y) > 95.0]
        sp = self.rng.choice(candidates if candidates else self.arena.spawn_points)
        if self.arena.water_deck_rects:
            # Keep Dead Bayou spawns cleanly inside murky swamp water lagoons
            x, y = sp[0], sp[1]
            for _ in range(6):
                tx = sp[0] + self.rng.uniform(-10, 10)
                ty = sp[1] + self.rng.uniform(-8, 8)
                tx, ty, _ = resolve_circle_world(tx, ty, 8.0, self.arena.obstacles)
                if self.arena.is_in_water(tx, ty + 3):
                    x, y = tx, ty
                    break
        else:
            ox = self.rng.uniform(-14, 14)
            oy = self.rng.uniform(-12, 12)
            x, y, _ = resolve_circle_world(sp[0] + ox, sp[1] + oy, 8.0, self.arena.obstacles)
        hp_scale = 1.0 + (self.wave_num - 1) * 0.08
        if kind.startswith("boss_") or kind == "ringmaster":
            if self.wave_num == 3:
                hp_scale *= 0.85  # Soften first sector boss for fair curve!
        en = Enemy(kind, x, y, hp_scale=hp_scale, rng=self.rng)
        if en.spec.boss:
            self.meta.stats.boss_damaged_during_fight = False
        if en.spec.boss and (not self.headless) and (not self.boss_intro.active):
            intro_spec = get_boss_intro_spec(kind)
            if intro_spec is not None:
                # Dual boss check: spawn DEADEYE & BOOMER together cleanly so neither pops in late!
                sec_en = None
                if intro_spec.secondary_boss_id:
                    sec_id = intro_spec.secondary_boss_id
                    if kind == sec_id:
                        primary_id = intro_spec.boss_id
                        en = Enemy(primary_id, x, y, hp_scale=hp_scale, rng=self.rng)
                        if primary_id in self.spawn_queue:
                            self.spawn_queue.remove(primary_id)
                    else:
                        if sec_id in self.spawn_queue:
                            self.spawn_queue.remove(sec_id)
                    sec_pos = intro_spec.secondary_final_pos or (x + 28.0, y + 36.0)
                    sec_en = Enemy(sec_id, sec_pos[0], sec_pos[1], hp_scale=hp_scale, rng=self.rng)
                    self.enemies.append(sec_en)
                self.enemy_projectiles.clear()
                self.boss_intro_name = intro_spec.display_name
                self.boss_intro.start(intro_spec, en, sec_en, (self.player.x, self.player.y), arena=self.arena)
                self.boss_intro_pos = self.boss_intro._resolved_anchor
                self.state = STATE_BOSS_INTRO
                self.mouse_left_down = False
                self.pending_shoot = False
                self.shoot_buffer = 0.0
        elif en.spec.boss and self.boss_intro_timer <= 0:
            self.boss_intro_timer = 1.2
            self.boss_intro_name = BOSS_DISPLAY_NAMES.get(kind, kind.upper())
            self.boss_intro_pos = (en.x, en.y)
            self.audio.play("boss_horn", 0.92)
        if self.arena.is_in_water(en.x, en.y + 3):
            en.in_water = True
            en.water_depth = 1.0
            en.emerge_dur = 0.78 if en.kind == "gator" else 0.95
            en.emerge_timer = en.emerge_dur
            en.emerge_splashed = False
            en.water_ripple_timer = 0.05
            self.ripples.append(WaterRipple(en.x, en.y + 3, 2.0, 13.0, 0.45, 0.45, (158, 206, 166)))
        self.enemies.append(en)

    def _step_particle(self, pt: Particle, dt: float) -> bool:
        pt.x += pt.vx * dt
        pt.y += pt.vy * dt
        pt.vy += pt.gravity * dt
        pt.vx *= 0.92
        if pt.gravity == 0.0:
            pt.vy *= 0.92
        pt.life -= dt
        return pt.life > 0

    def _step_text(self, ft: FloatingText, dt: float) -> bool:
        ft.y += ft.vy * dt
        ft.life -= dt
        return ft.life > 0

    # ------------------------------------------------------------------
    # Rendering pipeline
    # ------------------------------------------------------------------

    def _draw_world(self) -> None:
        pv = self.play_view
        if self.state == STATE_PLAYING and self.shake > 0.2:
            shake_x = self.rng.uniform(-self.shake, self.shake)
            shake_y = self.rng.uniform(-self.shake, self.shake)
        else:
            shake_x = 0.0
            shake_y = 0.0
        rec_x = self.recoil_ox if self.state == STATE_PLAYING else 0.0
        rec_y = self.recoil_oy if self.state == STATE_PLAYING else 0.0
        cx = int(self.cam_x + shake_x + rec_x)
        cy = int(self.cam_y + shake_y + rec_y)

        # Static arena ground + persistent decals + world-aligned env shimmer
        pv.blit(self.arena.ground, (-cx, -cy))
        pv.blit(self.arena.decals, (-cx, -cy))
        self.env_fx.draw_pre_light(pv, self.arena.biome.id, cx, cy, self.time)

        # Animated expanding water ripples in Dead Bayou
        for rp in self.ripples:
            rx = int(rp.radius)
            ry = max(2, int(rx * 0.52))
            alpha = max(0, min(200, int(185 * (rp.life / rp.max_life))))
            s = pygame.Surface((rx * 2 + 4, ry * 2 + 4), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (rp.color[0], rp.color[1], rp.color[2], alpha), (1, 1, rx * 2 + 2, ry * 2 + 2), 1)
            pv.blit(s, (int(rp.x - cx - rx - 2), int(rp.y - cy - ry - 2)))

        # Temporary acid puddles from dead Bloated Toxic Zombies
        for ta in self.temp_acids:
            sx, sy = int(ta.x - cx), int(ta.y - cy)
            alpha = min(255, int(220 * (ta.life / ta.max_life)))
            r = int(ta.radius)
            s = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (78, 168, 42, alpha), (0, 2, r * 2 + 4, r * 2 - 2))
            pygame.draw.ellipse(s, (148, 242, 62, alpha), (4, 5, r * 2 - 4, r * 2 - 8))
            pv.blit(s, (sx - r - 2, sy - r - 2))

        # Temporary molten lava puddles (Smeltery slag pour / Cinder Beetle!)
        for lv in self.temp_lavas:
            sx, sy = int(lv.x - cx), int(lv.y - cy)
            alpha = min(255, int(235 * (lv.life / lv.max_life)))
            r = int(lv.radius)
            s = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (224, 62, 18, alpha), (0, 2, r * 2 + 4, r * 2 - 2))
            pygame.draw.ellipse(s, (255, 162, 34, alpha), (4, 5, r * 2 - 4, r * 2 - 8))
            pygame.draw.ellipse(s, (255, 232, 112, alpha), (8, 8, max(2, r * 2 - 12), max(2, r * 2 - 14)))
            pv.blit(s, (sx - r - 2, sy - r - 2))

        # Smeltery overhead molten slag pour target warning shadows!
        for sw in self.slag_warnings:
            sx, sy = int(sw.x - cx), int(sw.y - cy)
            prog = 1.0 - max(0.0, sw.timer / sw.max_timer)
            rad = int(sw.radius * (0.4 + 0.6 * prog))
            pygame.draw.circle(pv, (255, 74, 24), (sx, sy), int(sw.radius), 1)
            pygame.draw.circle(pv, COLOR_ORANGE if int(self.fire_anim_t * 14) % 2 == 0 else COLOR_RED_BRIGHT, (sx, sy), max(3, rad), 2)
            pygame.draw.line(pv, COLOR_YELLOW, (sx - 6, sy), (sx + 6, sy), 1)
            pygame.draw.line(pv, COLOR_YELLOW, (sx, sy - 6), (sx, sy + 6), 1)

        # Electrified Subway floor puddles crackling with cyan lightning arcs!
        for wp in self.arena.water_puddles:
            if wp.electrified_timer > 0:
                px, py = int(wp.cx - cx), int(wp.cy - cy)
                pts = []
                for step in range(7):
                    lx = px - int(wp.rx * 0.7) + step * int(wp.rx * 0.24)
                    ly = py + int(math.sin(self.fire_anim_t * 32.0 + step * 2.2) * (wp.ry * 0.45))
                    pts.append((lx, ly))
                pygame.draw.lines(pv, COLOR_CYAN, False, pts, 2)
                pygame.draw.lines(pv, COLOR_WHITE, False, pts, 1)

        # Swamp Witch orbiting glowing green rune/wisp particles + buffed zombie rising sparks (no debug circle!)
        for e in self.enemies:
            if e.dead:
                continue
            sx, sy = int(e.x - cx), int(e.y - cy)
            if e.kind == "swamp_witch":
                for wi in range(5):
                    ang = self.fire_anim_t * 2.4 + e.zigzag_phase + wi * (math.tau / 5.0)
                    wx = sx + int(math.cos(ang) * 18)
                    wy = sy - 8 + int(math.sin(ang) * 9)
                    pygame.draw.rect(pv, (82, 228, 92), (wx - 1, wy - 1, 3, 3))
                    pygame.draw.rect(pv, (218, 255, 198), (wx, wy, 1, 1))
            elif e.witch_boost > 1.05:
                for bi in range(2):
                    by = sy - 4 - int((self.fire_anim_t * 22 + bi * 9 + e.zigzag_phase * 3) % 16)
                    bx = sx + (-5 if bi == 0 else 5)
                    pygame.draw.rect(pv, (118, 248, 104), (bx, by, 2, 2))

        # Bio-Lab shootable Steam Valves (drawn crisp on partition walls!)
        for sv in self.arena.steam_valves:
            vx, vy = int(sv.x - cx), int(sv.y - cy)
            vcol = (232, 68, 56) if sv.cooldown <= 0 else (112, 118, 126)
            pygame.draw.circle(pv, OUTLINE, (vx, vy), 6)
            pygame.draw.circle(pv, vcol, (vx, vy), 5)
            pygame.draw.line(pv, COLOR_WHITE if sv.cooldown <= 0 else COLOR_GRAY, (vx - 3, vy), (vx + 3, vy), 1)
            pygame.draw.line(pv, COLOR_WHITE if sv.cooldown <= 0 else COLOR_GRAY, (vx, vy - 3), (vx, vy + 3), 1)

        # Bio-Lab pressurized white Steam Blast cones!
        for sc in self.steam_cones:
            sx, sy = int(sc.x - cx), int(sc.y - cy)
            perp_x, perp_y = -sc.dir_y, sc.dir_x
            tip1 = (int(sx + sc.dir_x * sc.length + perp_x * 22), int(sy + sc.dir_y * sc.length + perp_y * 22))
            tip2 = (int(sx + sc.dir_x * sc.length - perp_x * 22), int(sy + sc.dir_y * sc.length - perp_y * 22))
            s = pygame.Surface((VIRTUAL_W, PLAY_H), pygame.SRCALPHA)
            a = min(195, int(190 * (sc.life / 2.0)))
            pygame.draw.polygon(s, (232, 244, 248, a), [(sx, sy), tip1, tip2])
            pygame.draw.line(s, (255, 255, 255, min(255, a + 40)), (sx, sy), (int(sx + sc.dir_x * sc.length), int(sy + sc.dir_y * sc.length)), 3)
            pv.blit(s, (0, 0))

        # Shockwave rings (Ringmaster & Juggernaut)
        for sw in self.shockwaves:
            pygame.draw.circle(pv, sw.color, (int(sw.x - cx), int(sw.y - cy)), int(sw.radius), 3)
            pygame.draw.circle(pv, COLOR_WHITE, (int(sw.x - cx), int(sw.y - cy)), max(1, int(sw.radius - 2)), 1)

        # Animated crackling cyan lightning arcs along Subway electrified third rail!
        if self.arena.biome.id == "subway":
            for arc_idx in range(3):
                ax0 = 40 + arc_idx * 175 + int(math.sin(self.fire_anim_t * 3.0 + arc_idx) * 28)
                pts = []
                for step in range(8):
                    lx = ax0 + step * 14
                    ly = 308 + int(math.sin(self.fire_anim_t * 26.0 + step * 2.4 + arc_idx * 5.0) * 6)
                    pts.append((lx - cx, ly - cy))
                pygame.draw.lines(pv, (82, 224, 255), False, pts, 2)
                pygame.draw.lines(pv, (236, 254, 255), False, pts, 1)

        # Gator / Scorpion / Strongman / Wolf lunge telegraph indicators
        for e in self.enemies:
            if e.state == "telegraph":
                sx, sy = int(e.x - cx), int(e.y - cy)
                if e.kind in ("gator", "strongman", "scorpion", "wolf"):
                    ln = 56 if e.kind in ("scorpion", "wolf") else 68
                    tx = int(sx + e.lunge_dir[0] * ln)
                    ty = int(sy + e.lunge_dir[1] * ln)
                    pygame.draw.line(pv, COLOR_RED_BRIGHT, (sx, sy), (tx, ty), 1)
                    pygame.draw.circle(pv, COLOR_RED_BRIGHT, (tx, ty), 3, 1)
                elif e.kind == "ringmaster":
                    pygame.draw.circle(pv, COLOR_GOLD, (sx, sy + 4), int(74 * (1.0 - e.state_timer / 0.65)), 1)
            elif e.state == "spit":
                sx, sy = int(e.x - cx), int(e.y - cy)
                pcol = COLOR_ACID if e.kind == "bloated" else (COLOR_CYAN if e.kind in ("ice_brute", "electro_brute") else COLOR_ORANGE)
                pygame.draw.circle(pv, pcol, (sx, sy - 4), 10 + int(math.sin(self.fire_anim_t * 24) * 2), 1)

        # Pickups (pulsing crisp icons)
        for pu in self.pickups:
            spr = self.assets.pickups.get(pu.kind)
            if spr:
                by = int(math.sin(pu.bob) * 2.0)
                sx, sy = int(pu.x - cx), int(pu.y - cy)
                pv.blit(self.assets.shadows["small"], (sx - 7, sy + 2))
                pv.blit(spr, (sx - spr.get_width() // 2, sy - spr.get_height() // 2 + by))

        # 3-frame collapsing enemy death silhouettes
        for dx_e, dy_e, dspr, dt_left, dt_max in self.death_fx:
            prog = 1.0 - (dt_left / max(0.01, dt_max))
            stage = 0 if prog < 0.34 else (1 if prog < 0.67 else 2)
            sy_scale = (0.85, 0.56, 0.30)[stage]
            sx_scale = (1.06, 1.18, 1.28)[stage]
            nw = max(4, int(dspr.get_width() * sx_scale))
            nh = max(3, int(dspr.get_height() * sy_scale))
            sc = pygame.transform.scale(dspr, (nw, nh))
            sc.set_alpha(200 - stage * 55)
            pv.blit(sc, (int(dx_e - cx - nw // 2), int(dy_e - cy + 4 - nh)))

        # Depth-sorted draw list (props, explosive barrels, enemies, player!)
        if self.boss_intro.active:
            self.boss_intro.draw_world_underlay(pv, cx, cy)
        drawables: list[tuple[float, object]] = []
        for pr in self.arena.props:
            drawables.append((pr.depth_y, ("prop", pr)))
        for bar in self.arena.barrels:
            if bar.alive:
                drawables.append((bar.y + 6, ("barrel", bar)))
        for e in self.enemies:
            if self.boss_intro.active and not self.boss_intro.is_boss_visible(e):
                continue
            drawables.append((e.y + 4, ("enemy", e)))
        drawables.append((self.player.y + 4, ("player", self.player)))

        drawables.sort(key=lambda item: item[0])
        self._enemy_glow_blits.clear()
        self._norm_lights.clear()
        _gl_map = {
            "orange_lg": (110.0, (255, 162, 64)),
            "orange_md": (82.0, (255, 148, 48)),
            "cyan_lg": (105.0, (82, 232, 248)),
            "acid_sm": (64.0, (132, 248, 52)),
            "lava_md": (96.0, (255, 108, 28)),
            "amber_md": (86.0, (255, 192, 82)),
            "bulb_sm": (56.0, (255, 206, 108)),
        }
        for ls in self.arena.lights:
            rad, col = _gl_map.get(ls.glow_key, (72.0, (255, 210, 140)))
            self._norm_lights.append((ls.x, ls.y, rad, col))
        if self.muzzle_world_light > 0.01:
            self._norm_lights.append((
                self.player.x + math.cos(self.player.aim_angle) * 14.0,
                self.player.y + math.sin(self.player.aim_angle) * 14.0,
                118.0, (255, 212, 112),
            ))
        for bx, by, _bt in self.blast_flashes:
            self._norm_lights.append((bx, by, 138.0, (255, 184, 78)))

        for _, (tag, obj) in drawables:
            if tag == "prop":
                spr = self.assets.props.get(obj.key)
                if spr:
                    pv.blit(spr, (int(obj.x - cx), int(obj.y - cy)))
            elif tag == "barrel":
                bk = f"explosive_{self.arena.biome.id}"
                spr = self.assets.props.get(bk) or self.assets.props["bio_barrel" if self.arena.biome.id == "biolab" else "gas_canister"]
                sx, sy = int(obj.x - cx), int(obj.y - cy)
                pv.blit(self.assets.shadows["small"], (sx - 7, sy + 3))
                pv.blit(spr, (sx - spr.get_width() // 2, sy - spr.get_height() + 9))
                if obj.flash > 0:
                    pygame.draw.circle(pv, COLOR_WHITE, (sx, sy - 2), 6)
            elif tag == "enemy":
                self._draw_enemy(pv, obj, cx, cy)
            elif tag == "player":
                self._draw_player(pv, cx, cy)

        # Animated burning flames on oil barrels & smeltery furnaces
        for fx, fy in self.arena.fire_points:
            sx, sy = int(fx - cx), int(fy - cy)
            for i in range(4):
                fh = 6 + int(math.sin(self.fire_anim_t * 14 + i * 1.9) * 3)
                ox = i * 2 - 3
                col = COLOR_YELLOW if i % 2 == 0 else COLOR_ORANGE
                pygame.draw.ellipse(pv, col, (sx + ox - 2, sy - fh, 5, fh + 2))

        # Overhead carnival string lights (catenary cable matching bulbs!)
        for p0, p1 in self.arena.string_lights:
            x0, y0 = int(p0[0] - cx), int(p0[1] - cy)
            x1, y1 = int(p1[0] - cx), int(p1[1] - cy)
            wire_pts = []
            for i in range(15):
                t = i / 14.0
                wire_pts.append((int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t + math.sin(t * math.pi) * 6)))
            pygame.draw.lines(pv, OUTLINE, False, wire_pts, 1)
            for i in range(1, 7):
                t = i / 7.0
                bx = int(x0 + (x1 - x0) * t)
                by = int(y0 + (y1 - y0) * t + math.sin(t * math.pi) * 6)
                pygame.draw.circle(pv, (255, 224, 118), (bx, by), 2)
                pygame.draw.circle(pv, COLOR_WHITE, (bx, by), 1)

        # Grenades
        for gr in self.grenades:
            sx, sy = int(gr.x - cx), int(gr.y - cy)
            pv.blit(self.assets.shadows["small"], (sx - 6, sy + 1))
            blink = COLOR_RED_BRIGHT if int(gr.fuse * 14) % 2 == 0 and gr.fuse < 0.4 else (88, 122, 68)
            pygame.draw.circle(pv, OUTLINE, (sx, int(sy - gr.z)), 4)
            pygame.draw.circle(pv, blink, (sx, int(sy - gr.z)), 3)

        # Shell casings
        for c in self.casings:
            pygame.draw.rect(pv, c.color, (int(c.x - cx), int(c.y - c.z - cy), 2, 2))

        # Bullets (crisp glowing tracer streaks matching reference images!)
        for b in self.bullets:
            bl = math.hypot(b.vx, b.vy)
            if bl > 1e-5:
                tx = b.x - (b.vx / bl) * b.tracer_len
                ty = b.y - (b.vy / bl) * b.tracer_len
                pygame.draw.line(pv, COLOR_ORANGE, (int(tx - cx), int(ty - cy)), (int(b.x - cx), int(b.y - cy)), 2)
                pygame.draw.line(pv, b.color, (int((tx + b.x) * 0.5 - cx), int((ty + b.y) * 0.5 - cy)), (int(b.x - cx), int(b.y - cy)), 1)

        # Fiery orange muzzle flash cone right in front of the gun barrel!
        if self.player.muzzle_flash > 0:
            mx, my = self.player.muzzle_pos
            sx, sy = mx - cx, my - cy
            ang = self.player.aim_angle
            length = 28 if self.player.weapon.id == "shotgun" else 20
            spread = 0.50 if self.player.weapon.id == "shotgun" else 0.34
            tip = (int(sx + math.cos(ang) * length), int(sy + math.sin(ang) * length))
            lpt = (int(sx + math.cos(ang - spread) * 9), int(sy + math.sin(ang - spread) * 9))
            rpt = (int(sx + math.cos(ang + spread) * 9), int(sy + math.sin(ang + spread) * 9))
            pygame.draw.polygon(pv, (238, 92, 24), [(int(sx), int(sy)), lpt, tip, rpt])
            mtip = (int(sx + math.cos(ang) * (length * 0.78)), int(sy + math.sin(ang) * (length * 0.78)))
            mlpt = (int(sx + math.cos(ang - spread * 0.6) * 7), int(sy + math.sin(ang - spread * 0.6) * 7))
            mrpt = (int(sx + math.cos(ang + spread * 0.6) * 7), int(sy + math.sin(ang + spread * 0.6) * 7))
            pygame.draw.polygon(pv, COLOR_ORANGE, [(int(sx), int(sy)), mlpt, mtip, mrpt])
            itip = (int(sx + math.cos(ang) * (length * 0.52)), int(sy + math.sin(ang) * (length * 0.52)))
            pygame.draw.polygon(pv, (255, 250, 200), [(int(sx), int(sy)), mlpt, itip, mrpt])

        # Particles
        for pt in self.particles:
            pygame.draw.rect(pv, pt.color, (int(pt.x - cx), int(pt.y - cy), pt.size, pt.size))

        # Enemy projectiles (glowing acid globs, ice shards, circus fire orbs, plasma bolts!)
        for ep in self.enemy_projectiles:
            sx, sy = int(ep.x - cx), int(ep.y - cy)
            pygame.draw.ellipse(pv, (16, 18, 22), (sx - int(ep.radius), sy + 3, int(ep.radius * 2), 3))
            if ep.kind == "ice":
                ang = math.atan2(ep.vy, ep.vx)
                tip = (int(sx + math.cos(ang) * 7), int(sy + math.sin(ang) * 7))
                lpt = (int(sx + math.cos(ang - 2.3) * 4), int(sy + math.sin(ang - 2.3) * 4))
                rpt = (int(sx + math.cos(ang + 2.3) * 4), int(sy + math.sin(ang + 2.3) * 4))
                pygame.draw.polygon(pv, OUTLINE, [tip, lpt, rpt])
                pygame.draw.polygon(pv, ep.color, [tip, lpt, rpt])
                pygame.draw.circle(pv, ep.core_color, (sx, sy), 2)
            else:
                pygame.draw.circle(pv, OUTLINE, (sx, sy), int(ep.radius) + 1)
                pygame.draw.circle(pv, ep.color, (sx, sy), int(ep.radius))
                pygame.draw.circle(pv, ep.core_color, (sx - 1, sy - 1), max(1, int(ep.radius) - 2))

        # Living ambient weather & atmosphere motes
        for m in self.ambient_motes:
            mx, my = int(m.x - cx), int(m.y - cy)
            if -4 <= mx <= VIRTUAL_W + 4 and -4 <= my <= PLAY_H + 4:
                if m.kind == "firefly":
                    if math.sin(m.phase) > 0.0:
                        pygame.draw.rect(pv, m.color, (mx, my, 2, 2))
                        pygame.draw.rect(pv, (255, 252, 210), (mx, my, 1, 1))
                elif m.kind == "dust":
                    pygame.draw.line(pv, m.color, (mx, my), (mx - 6, my), 1)
                elif m.kind == "drip":
                    pygame.draw.line(pv, m.color, (mx, my), (mx, my + 4), 1)
                else:
                    pygame.draw.rect(pv, m.color, (mx, my, m.size, m.size))

        # City Car Alarm flashing red/amber siren cones!
        for ac in self.arena.alarm_cars:
            if ac.alarm_active and not ac.exploded:
                ax, ay = int(ac.x - cx), int(ac.y - cy)
                col = COLOR_RED_BRIGHT if int(self.fire_anim_t * 14) % 2 == 0 else COLOR_ORANGE
                pygame.draw.circle(pv, col, (ax, ay), int(12 + (self.fire_anim_t * 36) % 22), 2)
                pygame.draw.circle(pv, col, (ax - int(ac.w * 0.42), ay), 4)
                pygame.draw.circle(pv, col, (ax + int(ac.w * 0.42), ay), 4)

        # Midway Circus Cannonballs
        for cb in self.cannonballs:
            sx, sy = int(cb.x - cx), int(cb.y - cy)
            pygame.draw.circle(pv, OUTLINE, (sx, sy), 7)
            pygame.draw.circle(pv, (52, 56, 66), (sx, sy), 6)
            pygame.draw.circle(pv, (164, 174, 188), (sx - 2, sy - 2), 2)

        # Dust Canyon spinning Dust Devils (mini-tornadoes!)
        for dd in self.dust_devils:
            dx, dy = int(dd.x - cx), int(dd.y - cy)
            for ring in range(4):
                ry = dy + 8 - ring * 7
                rw = 6 + ring * 5
                ox = int(math.sin(dd.phase + ring * 1.4) * 3)
                pygame.draw.ellipse(pv, (198, 146, 94) if ring % 2 == 0 else (228, 182, 132), (dx - rw + ox, ry - 4, rw * 2, 8), 2)

        # Specimen Zero Acid Mortar landing rings!
        for am in self.acid_mortars:
            ax, ay = int(am.x - cx), int(am.y - cy)
            prog = 1.0 - max(0.0, am.timer / am.max_timer)
            pygame.draw.circle(pv, COLOR_ACID, (ax, ay), int(am.radius), 1)
            pygame.draw.circle(pv, (216, 255, 136), (ax, ay), max(2, int(am.radius * prog)), 1)

        # Alpha Wendigo Cryo-Freeze Beams!
        for bm in self.cryo_beams:
            x0, y0 = int(bm.x0 - cx), int(bm.y0 - cy)
            x1 = int(x0 + math.cos(bm.ang) * bm.length)
            y1 = int(y0 + math.sin(bm.ang) * bm.length)
            if bm.telegraph > 0:
                pygame.draw.line(pv, COLOR_CYAN, (x0, y0), (x1, y1), 1)
            else:
                pygame.draw.line(pv, (72, 206, 255), (x0, y0), (x1, y1), 7)
                pygame.draw.line(pv, (230, 254, 255), (x0, y0), (x1, y1), 3)

        # Ringmaster Phase 2 Top-Hat Boomerangs!
        for bm in self.boomerangs:
            bx, by = int(bm.x - cx), int(bm.y - cy)
            pygame.draw.ellipse(pv, OUTLINE, (bx - 6, by - 4, 12, 8))
            pygame.draw.ellipse(pv, (36, 36, 44), (bx - 5, by - 3, 10, 6))
            pygame.draw.line(pv, COLOR_RED_BRIGHT, (bx - 3, by), (bx + 3, by), 2)

        # Alpha Wendigo Blizzard Leap landing ring!
        for e in self.enemies:
            if e.boss_airborne:
                lx, ly = int(e.leap_target[0] - cx), int(e.leap_target[1] - cy)
                pygame.draw.circle(pv, COLOR_CYAN, (lx, ly), 22, 2)
                pygame.draw.circle(pv, COLOR_WHITE, (lx, ly), max(2, int(22 * (1.0 - e.state_timer / 0.80))), 1)

        # Dust Canyon Outlaw Dynamite sticks
        for dn in self.dynamites:
            dx, dy = int(dn.x - cx), int(dn.y - cy - dn.z)
            pygame.draw.rect(pv, OUTLINE, (dx - 2, dy - 4, 5, 8))
            pygame.draw.rect(pv, (218, 42, 38), (dx - 1, dy - 3, 3, 6))
            if int(dn.fuse * 14) % 2 == 0:
                pygame.draw.circle(pv, COLOR_YELLOW, (dx, dy - 5), 2)

        # Subway high-speed 3-car Commuter Train running cleanly along the REAL top track!
        if self.train_warn > 0 and not self.boss_intro.active:
            col = COLOR_RED_BRIGHT if int(self.fire_anim_t * 16) % 2 == 0 else COLOR_YELLOW
            warn_y = (356 if self.arena.variant == "BOSS" else 326) - cy
            pygame.draw.rect(pv, col, (0, int(warn_y), VIRTUAL_W, 3))
        if self.train_active and not self.boss_intro.active:
            if not self._subway_train_loaded:
                self._subway_train_loaded = True
                tp = Path(__file__).resolve().parent / "assets" / "biomes" / "subway_train_top.png"
                if tp.exists():
                    img = pygame.image.load(str(tp))
                    try:
                        img = img.convert_alpha()
                    except pygame.error:
                        pass
                    self._subway_train_spr = img
            ty = int((364 if self.arena.variant == "BOSS" else 342) - cy)
            if self._subway_train_spr is not None:
                tx = int(self.train_x - self._subway_train_spr.get_width() - cx)
                pv.blit(self._subway_train_spr, (tx, ty))
            else:
                tx = int(self.train_x - cx)
                car_rect = pygame.Rect(tx - 600, ty + 4, 600, 44)
                pygame.draw.rect(pv, (206, 212, 222), car_rect)
                pygame.draw.rect(pv, (196, 52, 54), (car_rect.x, car_rect.bottom - 8, car_rect.w, 8))
                pygame.draw.rect(pv, OUTLINE, car_rect, 2)

        # Frost Base Blizzard slanted snow streaks!
        if self.blizzard_active > 0:
            for bi in range(26):
                bx = int((self.fire_anim_t * 280 * self.blizzard_dir + bi * 37) % VIRTUAL_W)
                by = int((self.fire_anim_t * 95 + bi * 23) % PLAY_H)
                pygame.draw.line(pv, (226, 242, 255), (bx, by), (bx + int(16 * self.blizzard_dir), by + 7), 1)

        # Dead Bayou soft feathered horizontal rolling mist bands (no oval blobs!)
        if self.arena.biome.id == "bayou" and self.fog_active > 0:
            fog_s = pygame.Surface((VIRTUAL_W, PLAY_H), pygame.SRCALPHA)
            for band_y, bh, alpha in ((8, 34, 16), (62, 42, 18), (126, 38, 14), (192, 46, 20)):
                drift = int((self.fog_x + band_y * 3) % (VIRTUAL_W + 180)) - 180
                # Soft feathered 3-layer horizontal mist ribbon
                pygame.draw.rect(fog_s, (162, 190, 158, alpha // 2), (drift, band_y, 260, bh))
                pygame.draw.rect(fog_s, (176, 204, 170, alpha), (drift + 28, band_y + 7, 204, max(8, bh - 14)))
                pygame.draw.rect(fog_s, (192, 218, 184, alpha // 2), (drift + 64, band_y + 13, 132, max(4, bh - 26)))
            pv.blit(fog_s, (0, 0))

        # Boss intro foreground prop effects (sliding train doors, steam plume, blizzard veil, shards)
        if self.boss_intro.active:
            self.boss_intro.draw_world_overlay(pv, cx, cy)

        # --- Lighting pass (ambient BLEND_RGB_MULT + warm BLEND_RGB_ADD glows) ---
        self._apply_lighting(pv, cx, cy)

        # --- Godot HD-2D Emissive Bloom Layer (rendered ABOVE darkness for true neon/CRT pop!) ---
        flick = 0.92 + 0.08 * math.sin(self.fire_anim_t * 9.0)
        for pr in self.arena.props:
            glow = self.assets.prop_glows.get(pr.key)
            if glow is None:
                continue
            gx, gy = int(pr.x - cx), int(pr.y - cy)
            pv.blit(glow, (gx, gy), special_flags=pygame.BLEND_RGB_ADD)
            # Subtle wet-floor mirror reflection underneath Subway glowing terminals!
            if pr.key == "vending_machine":
                refl = pygame.transform.flip(glow, False, True)
                refl = pygame.transform.scale(refl, (refl.get_width(), max(6, refl.get_height() // 2)))
                tint = int(85 * flick)
                refl.fill((tint, tint, tint), special_flags=pygame.BLEND_RGB_MULT)
                pv.blit(refl, (gx, gy + glow.get_height() - 1), special_flags=pygame.BLEND_RGB_ADD)
        # Explosive barrels / bio-barrels subtle glowing rim above darkness
        bar_key = "bio_barrel" if self.arena.biome.id == "biolab" else "gas_canister"
        bar_glow = self.assets.prop_glows.get(bar_key)
        if bar_glow is not None:
            for bar in self.arena.barrels:
                if bar.alive:
                    sx, sy = int(bar.x - cx), int(bar.y - cy)
                    pv.blit(bar_glow, (sx - bar_glow.get_width() // 2, sy - bar_glow.get_height() + 9), special_flags=pygame.BLEND_RGB_ADD)

        # Enemy emissive bloom layer (lava cracks, acid boils, ice crystals, electro arcs, visors!)
        for gsurf, gx, gy in self._enemy_glow_blits:
            pv.blit(gsurf, (gx, gy), special_flags=pygame.BLEND_RGB_ADD)

        # Animated weather, volumetric light shafts & foreground framing overlays
        draw_deployables(pv, self.turrets, self.mines, self.decoys, cx, cy, self.time)
        if self.show_debug:
            self.flow.debug_draw(pv, cx, cy)
        self.env_fx.draw_post_light(pv, self.arena.biome.id, self.time, blizzard_active=self.blizzard_active)

        # Floating damage / score texts (drawn crisp above lighting!)
        f_ft = self.assets.get_font(8)
        show_nums = bool(self.save.settings.get("damage_numbers", True))
        for ft in self.texts:
            if (not show_nums) and (ft.text.startswith(("+", "-", "CRIT ")) and any(c.isdigit() for c in ft.text)):
                continue
            sx, sy = int(ft.x - cx), int(ft.y - cy)
            sh = f_ft.render(ft.text, False, OUTLINE)
            img = f_ft.render(ft.text, False, ft.color)
            pv.blit(sh, (sx - img.get_width() // 2 + 1, sy + 1))
            pv.blit(img, (sx - img.get_width() // 2, sy))

        self.canvas.blit(pv, (0, HUD_H))

    def _draw_player(self, pv: pygame.Surface, cx: int, cy: int) -> None:
        p = self.player
        sx, sy = int(p.x - cx), int(p.y - cy)

        # Smooth plunge / climb-out hop arc when crossing pier <-> water edge
        hop_y = 0
        if p.water_trans_timer > 0:
            tp = p.water_trans_timer / (0.28 if p.water_trans_dir == 1 else 0.26)
            hop_y = -int(math.sin(tp * math.pi) * (3.5 if p.water_trans_dir == 1 else 5.0))
        bob_y = int(math.sin(self.fire_anim_t * 5.2) * 1.1) if p.water_depth > 0.35 else 0

        if p.water_depth < 0.65:
            pv.blit(self.assets.shadows["med"], (sx - 9, sy + 4))

        norm_spr = None
        if p.dash_timer > 0 and self.assets.player_roll is not None:
            spr = self.assets.player_roll
            sw = max(4, int(round(spr.get_width() * 1.22)))
            sh = max(4, int(round(spr.get_height() * 0.82)))
            spr = pygame.transform.scale(spr, (sw, sh))
        else:
            use_back = bool(self.assets.player_back_frames) and math.sin(p.aim_angle) < -0.35
            frames = self.assets.player_back_frames if use_back else self.assets.player_frames
            nframes = self.assets.player_back_normals if use_back else self.assets.player_normals
            frame_idx = int(p.anim_time) % len(frames)
            spr = frames[frame_idx]
            norm_spr = nframes[frame_idx % len(nframes)] if nframes else None
        if p.facing_left:
            spr = pygame.transform.flip(spr, True, False)
        if p.dash_timer <= 0 and p.hurt_flash <= 0 and norm_spr is not None:
            li = find_dominant_light(p.x, p.y, self._norm_lights)
            spr = shade_sprite_with_normal(spr, norm_spr, p.facing_left, li, strength=0.46)
        if p.hurt_flash > 0:
            spr = spr.copy()
            spr.fill((255, 110, 110), special_flags=pygame.BLEND_RGB_ADD)

        # Submerge & clip lower body beneath murky swamp waterline!
        clip_px = int(round(p.water_depth * 6.5))
        foot_pad = self.assets.player_foot_pad
        draw_y = sy - spr.get_height() + 8 + foot_pad + int(p.water_depth * 3.0) + hop_y + bob_y
        if clip_px > 0:
            vis_h = max(4, spr.get_height() - clip_px)
            sub_spr = spr.subsurface((0, 0, spr.get_width(), vis_h))
            pv.blit(sub_spr, (sx - spr.get_width() // 2, draw_y))
            # Waterline foam collar hugging the wading survivor
            w_rad = 8 + int(math.sin(self.fire_anim_t * 6.0) * 1.0)
            pygame.draw.ellipse(pv, (66, 98, 62), (sx - w_rad, sy + 2 + bob_y, w_rad * 2, 5))
            pygame.draw.arc(pv, (186, 224, 192), (sx - w_rad, sy + 1 + bob_y, w_rad * 2, 6), 0.15, math.pi - 0.15, 1)
        else:
            pv.blit(spr, (sx - spr.get_width() // 2, draw_y))

        # Equipped weapon: rotated toward cursor on land, held RAISED & DRY while wading in water!
        if p.dash_timer <= 0:
            wspr = self.assets.world_weapons.get(p.weapon.id)
            if wspr:
                if p.in_water:
                    # Hold gun angled straight up overhead out of the swamp water
                    wbase = pygame.transform.flip(wspr, True, False) if p.facing_left else wspr
                    wrot = pygame.transform.rotate(wbase, 72 if not p.facing_left else -72)
                    wx = sx + (-6 if p.facing_left else 6)
                    wy = draw_y + 2
                    pv.blit(wrot, (int(wx - wrot.get_width() // 2), int(wy - wrot.get_height() // 2)))
                else:
                    if p.weapon.is_melee:
                        # Sweeping spiked baseball bat animation + glowing slash arc!
                        if p.swing_timer > 0 and p.swing_dur > 0:
                            progress = 1.0 - (p.swing_timer / p.swing_dur)  # 0.0 -> 1.0
                            sweep_rad = math.radians(p.weapon.melee_arc_deg) * 0.52
                            cur_ang = p.swing_angle + (-sweep_rad + 2.0 * sweep_rad * progress) * p.swing_dir
                            # Draw curved white-cream kinetic slash smear arc in front of player
                            arc_r = int(p.weapon.melee_range * 0.82)
                            arc_pts = []
                            for si in range(9):
                                st = si / 8.0
                                sa = p.swing_angle + (-sweep_rad + 2.0 * sweep_rad * (progress * 0.35 + st * 0.65 * progress)) * p.swing_dir
                                arc_pts.append((int(sx + math.cos(sa) * arc_r), int((sy - 2) + math.sin(sa) * arc_r)))
                            if len(arc_pts) >= 2:
                                pygame.draw.lines(pv, COLOR_ORANGE, False, arc_pts, 4)
                                pygame.draw.lines(pv, (255, 250, 224), False, arc_pts, 2)
                        else:
                            cur_ang = p.aim_angle + math.radians(48 * p.swing_dir)
                        deg = -math.degrees(cur_ang)
                        wrot = pygame.transform.flip(wspr, False, True) if math.cos(cur_ang) < 0 else wspr
                        wrot = pygame.transform.rotate(wrot, deg)
                        reach = 11.0 if p.swing_timer > 0 else 7.5
                        wx = sx + math.cos(cur_ang) * reach
                        wy = (sy - 2) + math.sin(cur_ang) * reach
                        pv.blit(wrot, (int(wx - wrot.get_width() // 2), int(wy - wrot.get_height() // 2)))
                    else:
                        deg = -math.degrees(p.aim_angle)
                        wrot = pygame.transform.flip(wspr, False, True) if p.facing_left else wspr
                        wrot = pygame.transform.rotate(wrot, deg)
                        kick = p.recoil * 3.0
                        wx = sx + math.cos(p.aim_angle) * (5.5 - kick)
                        wy = (sy - 2) + math.sin(p.aim_angle) * (5.5 - kick)
                        pv.blit(wrot, (int(wx - wrot.get_width() // 2), int(wy - wrot.get_height() // 2)))

        # Mini world-space reload bar right under player's feet!
        if p.reloading and p.weapon.reload_time > 0:
            dur = p.weapon.reload_time / max(0.4, p.reload_mult)
            prog = 1.0 - max(0.0, min(1.0, p.reload_timer / max(0.05, dur)))
            bw = 18
            bx = sx - bw // 2
            by = sy + 11
            pygame.draw.rect(pv, OUTLINE, (bx - 1, by - 1, bw + 2, 4))
            pygame.draw.rect(pv, (36, 40, 48), (bx, by, bw, 2))
            pygame.draw.rect(pv, COLOR_YELLOW, (bx, by, max(1, int(bw * prog)), 2))

    def _draw_enemy(self, pv: pygame.Surface, e: Enemy, cx: int, cy: int) -> None:
        sx, sy = int(e.x - cx), int(e.y - cy)
        if e.boss_airborne:
            return
        if e.boss_submerged:
            pygame.draw.ellipse(pv, (52, 82, 48), (sx - 16, sy + 1, 32, 9))
            pygame.draw.ellipse(pv, (186, 232, 198), (sx - 14, sy + 2, 28, 7), 1)
            return

        # Emerging-from-water animation (swirling swamp bubbles -> rising up through waterline!)
        if e.emerge_timer > 0 and e.emerge_dur > 0:
            progress = 1.0 - (e.emerge_timer / e.emerge_dur)  # 0.0 -> 1.0
            w_rad = 9 if e.kind != "gator" else 13
            pygame.draw.ellipse(pv, (52, 82, 48), (sx - w_rad, sy + 1, w_rad * 2, 6))
            pygame.draw.ellipse(pv, (164, 212, 168), (sx - w_rad + 1, sy + 2, w_rad * 2 - 2, 4), 1)
            # Rising pale swamp bubbles before & during breakthrough
            for bi in range(4):
                bx = sx + int(math.sin(self.fire_anim_t * 10 + bi * 2.1 + e.zigzag_phase) * 6)
                by = sy + 2 - int(((self.fire_anim_t * 16 + bi * 3) % 7) * (1.0 - progress * 0.35))
                br = 2 if bi % 2 == 0 else 1
                pygame.draw.circle(pv, (186, 228, 184), (bx, by), br)
            if progress < 0.28:
                return  # Still purely bubbling beneath surface!

            rise = (progress - 0.28) / 0.72  # 0.0 -> 1.0
            frame_idx = int(e.anim_time * 4.2) % len(self.assets.enemy_anims[e.kind])
            spr = self.assets.enemy_flashes[e.kind][frame_idx] if e.hit_flash > 0 else self.assets.enemy_anims[e.kind][frame_idx]
            if e.kind == "gator":
                deg = -math.degrees(e.facing_angle)
                base = pygame.transform.flip(spr, False, True) if math.cos(e.facing_angle) < 0 else spr
                spr = pygame.transform.rotate(base, deg)
                full_vis = max(6, spr.get_height() - 3)
                vis_h = max(3, int(full_vis * rise))
                pv.blit(spr.subsurface((0, 0, spr.get_width(), vis_h)), (sx - spr.get_width() // 2, sy + 4 - vis_h))
                pygame.draw.arc(pv, (198, 232, 196), (sx - 13, sy, 26, 7), 0.15, math.pi - 0.15, 1)
            else:
                if e.facing_left:
                    spr = pygame.transform.flip(spr, True, False)
                full_vis = max(4, spr.get_height() - 6)
                vis_h = max(2, int(full_vis * rise))
                pv.blit(spr.subsurface((0, 0, spr.get_width(), vis_h)), (sx - spr.get_width() // 2, sy + 4 - vis_h))
                pygame.draw.arc(pv, (198, 232, 196), (sx - w_rad, sy + 1, w_rad * 2, 6), 0.12, math.pi - 0.12, 1)
            return

        hop_y = 0
        if e.water_trans_timer > 0:
            tp = e.water_trans_timer / (0.28 if e.water_trans_dir == 1 else 0.26)
            hop_y = -int(math.sin(tp * math.pi) * (3.0 if e.water_trans_dir == 1 else 4.5))
        bob_y = int(math.sin(self.fire_anim_t * 4.5 + e.zigzag_phase) * 1.0) if e.water_depth > 0.35 else 0

        if e.water_depth < 0.65:
            if e.kind == "gator":
                pv.blit(self.assets.shadows["gator"], (sx - 17, sy + 2))
            elif e.spec.heavy or e.spec.boss:
                pv.blit(self.assets.shadows["large"], (sx - 12, sy + 4))
            else:
                pv.blit(self.assets.shadows["med"], (sx - 9, sy + 4))

        frame_idx = int(e.anim_time * 4.2) % len(self.assets.enemy_anims[e.kind])
        if e.kind == "gator" and e.state in ("telegraph", "lunge"):
            frame_idx = 1

        if e.hit_flash > 0:
            spr = self.assets.enemy_flashes[e.kind][frame_idx]
        elif e.kind == "welder" and not e.masked:
            spr = self.assets.enemy_extras["welder_unmasked"]
        elif e.kind == "miner" and not e.masked:
            spr = self.assets.enemy_extras["miner_unmasked"]
        elif e.kind == "riot_cop" and not e.masked:
            spr = self.assets.enemy_extras["riot_cop_unmasked"]
        else:
            spr = self.assets.enemy_anims[e.kind][frame_idx]
            if e.burn_timer > 0 or e.freeze_timer > 0 or e.poison_timer > 0 or e.shock_timer > 0:
                spr = spr.copy()
                if e.freeze_timer > 0:
                    spr.fill((128, 224, 255, 255), special_flags=pygame.BLEND_RGB_MULT)
                elif e.burn_timer > 0:
                    spr.fill((255, 168, 96, 255), special_flags=pygame.BLEND_RGB_MULT)
                elif e.poison_timer > 0:
                    spr.fill((162, 248, 128, 255), special_flags=pygame.BLEND_RGB_MULT)
                elif e.shock_timer > 0:
                    spr.fill((168, 244, 255, 255), special_flags=pygame.BLEND_RGB_MULT)

        if e.kind in (
            "gator", "boss_bonejaw", "scorpion", "street_dog", "lab_rat", "sewer_rat",
            "moccasin", "rattlesnake", "cinder_beetle", "frost_spider",
        ):
            deg = -math.degrees(e.facing_angle)
            base = pygame.transform.flip(spr, False, True) if math.cos(e.facing_angle) < 0 else spr
            spr = pygame.transform.rotate(base, deg)
            glist = self.assets.enemy_glows.get(e.kind)
            gspr = None
            if glist and e.hit_flash <= 0:
                gbase = glist[frame_idx % len(glist)]
                gbase = pygame.transform.flip(gbase, False, True) if math.cos(e.facing_angle) < 0 else gbase
                gspr = pygame.transform.rotate(gbase, deg)
            if e.kind == "gator" and e.water_depth > 0.25:
                # Swimming gator rides low with subtle foam wake
                vis_h = max(6, spr.get_height() - int(e.water_depth * 3.0))
                gx = sx - spr.get_width() // 2
                gy = sy - spr.get_height() // 2 + 2 + bob_y
                pv.blit(spr.subsurface((0, 0, spr.get_width(), vis_h)), (gx, gy))
                if gspr is not None:
                    gvis = min(gspr.get_height(), max(6, vis_h))
                    self._enemy_glow_blits.append((gspr.subsurface((0, 0, gspr.get_width(), gvis)), gx, gy))
                pygame.draw.arc(pv, (168, 206, 178), (sx - 13, sy - 2 + bob_y, 26, 7), 0.2, math.pi - 0.2, 1)
            else:
                gx = sx - spr.get_width() // 2
                gy = sy - spr.get_height() // 2 + hop_y
                pv.blit(spr, (gx, gy))
                if gspr is not None:
                    self._enemy_glow_blits.append((gspr, gx, gy))
        else:
            if e.facing_left:
                spr = pygame.transform.flip(spr, True, False)
            if e.hit_flash <= 0 and not (e.kind in ("welder", "miner", "riot_cop") and not e.masked):
                nlist = self.assets.enemy_normals.get(e.kind)
                if nlist:
                    li = find_dominant_light(e.x, e.y, self._norm_lights)
                    spr = shade_sprite_with_normal(spr, nlist[frame_idx % len(nlist)], e.facing_left, li, strength=0.52)
            glist = self.assets.enemy_glows.get(e.kind)
            gspr = None
            if glist and e.hit_flash <= 0 and not (e.kind in ("welder", "miner", "riot_cop") and not e.masked):
                gspr = glist[frame_idx % len(glist)]
                if e.facing_left:
                    gspr = pygame.transform.flip(gspr, True, False)
            clip_px = int(round(e.water_depth * 6.0))
            foot_pad = self.assets.enemy_foot_pad.get(e.kind, 2)
            draw_x = sx - spr.get_width() // 2
            draw_y = sy - spr.get_height() + 8 + foot_pad + int(e.water_depth * 3.0) + hop_y + bob_y
            if clip_px > 0:
                vis_h = max(4, spr.get_height() - clip_px)
                pv.blit(spr.subsurface((0, 0, spr.get_width(), vis_h)), (draw_x, draw_y))
                if gspr is not None:
                    gvis = min(gspr.get_height(), max(4, vis_h))
                    self._enemy_glow_blits.append((gspr.subsurface((0, 0, gspr.get_width(), gvis)), draw_x, draw_y))
                w_rad = 8 if not e.spec.heavy else 10
                pygame.draw.ellipse(pv, (64, 96, 58), (sx - w_rad, sy + 2 + bob_y, w_rad * 2, 5))
                pygame.draw.arc(pv, (168, 206, 176), (sx - w_rad, sy + 1 + bob_y, w_rad * 2, 6), 0.2, math.pi - 0.2, 1)
            else:
                pv.blit(spr, (draw_x, draw_y))
                if gspr is not None:
                    self._enemy_glow_blits.append((gspr, draw_x, draw_y))

            # Animated crackling lightning aura around Subway Electro-Brutes!
            if e.kind == "electro_brute":
                j1 = int(math.sin(self.fire_anim_t * 28.0 + e.zigzag_phase) * 4)
                j2 = int(math.cos(self.fire_anim_t * 24.0 + e.zigzag_phase) * 4)
                pygame.draw.line(pv, COLOR_CYAN, (sx - 10, sy - 10 + j1), (sx - 6, sy - 2 - j2), 1)
                pygame.draw.line(pv, COLOR_CYAN, (sx + 10, sy - 11 - j2), (sx + 6, sy - 3 + j1), 1)
                pygame.draw.circle(pv, (230, 254, 255), (sx + j1, sy - 13), 1)

            # Diegetic status pips above afflicted enemies (burn/freeze/poison/shock/stun)
            draw_enemy_status_pips(pv, e, sx, sy, self.time)
            # Status overlays: Enraged flame sparks / Armor-stripped cyan vulnerability arcs
            if e.enraged:
                for fi in range(3):
                    fx_e = sx + int(math.sin(self.fire_anim_t * 14.0 + fi * 2.1) * 9)
                    fy_e = sy - 8 - int((self.fire_anim_t * 22.0 + fi * 7) % 14)
                    pygame.draw.rect(pv, COLOR_RED_BRIGHT if fi % 2 == 0 else COLOR_ORANGE, (fx_e, fy_e, 2, 2))
            if e.armor_strip_timer > 0:
                ang = self.fire_anim_t * 8.0
                for si in range(3):
                    a = ang + si * 2.09
                    pv.fill(COLOR_CYAN, (sx + int(math.cos(a) * 11), sy - 8 + int(math.sin(a) * 6), 2, 2))

        # Mini HP bar on damaged heavy non-boss enemies (bosses use the bottom Boss Health Bar only!)
        if e.spec.heavy and (not e.spec.boss) and e.hp < e.max_hp:
            bw = 18
            bx = sx - bw // 2
            by = sy - spr.get_height() + 3
            pygame.draw.rect(pv, OUTLINE, (bx - 1, by - 1, bw + 2, 4))
            pygame.draw.rect(pv, (44, 24, 28), (bx, by, bw, 2))
            fw = max(1, int(bw * max(0.0, e.hp / e.max_hp)))
            pygame.draw.rect(pv, COLOR_ORANGE, (bx, by, fw, 2))

        # Spinning golden stun stars over wall-slammed chargers!
        if e.stun_timer > 0:
            star_y = sy - spr.get_height() + 2
            for si in range(3):
                ang = self.fire_anim_t * 8.5 + si * (math.tau / 3.0)
                stx = sx + int(math.cos(ang) * 7)
                sty = star_y + int(math.sin(ang) * 2.5)
                pygame.draw.rect(pv, OUTLINE, (stx - 1, sty - 1, 4, 4))
                pygame.draw.rect(pv, COLOR_YELLOW, (stx, sty, 2, 2))

    def _apply_lighting(self, pv: pygame.Surface, cx: int, cy: int) -> None:
        hp_ratio = self.player.hp / max(1, self.player.max_hp)
        self.lighting.apply(
            pv,
            self.assets,
            self.arena.biome.ambient_tint,
            self.boss_blackout,
            self.arena.lights,
            self.player.x,
            self.player.y,
            self.player.aim_angle,
            self.player.muzzle_pos,
            self.muzzle_world_light,
            self.blast_flashes,
            cx,
            cy,
            self.time,
            hp_ratio=hp_ratio,
            enable_flashlight=True,
        )

    def _render(self) -> None:
        self._draw_world()

        if self.state == STATE_TITLE:
            self.title_card_rects, self.title_play_rect = draw_title_screen(
                self.canvas, self.assets, self.selected_biome_idx, self.high_score, self.time
            )
            # Crisp top-row controls: [D] DIFF | [C] SURV | [DAILY] | [O] OPT | [H] META
            f_tiny = self.assets.get_font(8)
            diff_cur = DIFFICULTIES[self.selected_diff_idx % len(DIFFICULTIES)]
            surv_cur = SURVIVORS[self.selected_survivor_idx % len(SURVIVORS)]
            surv_locked = surv_cur.id not in self.save.unlocked_characters
            self.title_diff_rect = pygame.Rect(6, 6, 86, 16)
            self.title_surv_rect = pygame.Rect(96, 6, 102, 16)
            self.title_daily_rect = pygame.Rect(202, 6, 82, 16)
            self.title_opt_rect = pygame.Rect(VIRTUAL_W - 164, 6, 64, 16)
            self.title_meta_rect = pygame.Rect(VIRTUAL_W - 96, 6, 90, 16)
            for rect, txt, col in (
                (self.title_diff_rect, f"[D] {diff_cur.name}", COLOR_GOLD if diff_cur.id != "nightmare" else COLOR_RED_BRIGHT),
                (self.title_surv_rect, f"[C] {surv_cur.name}{'*' if surv_locked else ''}", COLOR_GRAY if surv_locked else COLOR_GREEN),
                (self.title_daily_rect, "DAILY RUN", COLOR_ORANGE),
                (self.title_opt_rect, "[O] OPT", COLOR_CYAN),
                (self.title_meta_rect, "[H] META HUB", COLOR_GOLD),
            ):
                hov = rect.collidepoint(*self.mouse_virt)
                pygame.draw.rect(self.canvas, (26, 34, 48) if hov else (16, 20, 30), rect)
                pygame.draw.rect(self.canvas, COLOR_WHITE if hov else col, rect, 1)
                ls = f_tiny.render(txt, False, COLOR_WHITE if hov else col)
                self.canvas.blit(ls, (rect.centerx - ls.get_width() // 2, rect.y + 4))
        elif self.state == STATE_OPTIONS:
            self.options_actions, self.options_back_rect = draw_options_screen(
                self.canvas, self.assets, self.save.settings, self.presenter.settings.crt_scanlines, self.mouse_virt
            )
        elif self.state == STATE_VICTORY:
            self.victory_cont_rect, self.victory_title_rect = draw_victory_screen(
                self.canvas, self.assets, self.score, self.wave_num, self.kills, self.mouse_virt
            )
        elif self.state == STATE_META_HUB:
            self.meta_tab_rects, self.meta_buy_actions, self.meta_back_rect = draw_meta_hub(
                self.canvas, self.assets, self.save, self.meta_tab, self.mouse_virt
            )
        else:
            remaining = len(self.enemies) + len(self.spawn_queue)
            draw_hud(
                self.canvas, self.assets, self.player,
                self.score, self.wave_num, self.arena.biome.name,
                remaining, self.audio.muted, self.auto_fire, self.combo,
                mine_charges=self.perks.mods.mine_charges,
                turret_charges=self.perks.mods.turret_charges,
                xp_ratio=self.perks.xp / max(1.0, self.perks.xp_next),
                level=self.perks.level,
            )
            if self.state == STATE_BOSS_INTRO and self.boss_intro.active:
                active_bosses = [e for e in self.enemies if not e.dead and e.spec.boss]
                if active_bosses and self.boss_intro.hp_fill_ratio > 0.0:
                    draw_boss_health_bar(self.canvas, self.assets, active_bosses, fill_ratio=self.boss_intro.hp_fill_ratio)
                draw_boss_title_card(
                    self.canvas,
                    self.assets,
                    self.boss_intro.spec,
                    self.boss_intro.letterbox_ratio,
                    self.boss_intro.title_progress,
                    can_skip=(self.boss_intro.t >= 0.45),
                )
            elif self.state == STATE_PLAYING:
                active_bosses = [e for e in self.enemies if not e.dead and e.spec.boss]
                if active_bosses:
                    draw_boss_health_bar(self.canvas, self.assets, active_bosses)
                    draw_boss_edge_indicators(self.canvas, active_bosses, self.cam_x, self.cam_y)
                if self.wave_num == 1 and self.save.settings.get("show_hints", True):
                    draw_tutorial_hint(self.canvas, "WASD MOVE | SHIFT DASH | R RELOAD | G FRAG | Q WEAPON WHEEL")
                if self.weapon_wheel_open:
                    hov = wheel_slice_index(self.mouse_virt[0], self.mouse_virt[1], len(self.player.loadout))
                    if hov >= 0:
                        self.weapon_wheel_hover = hov
                    draw_weapon_wheel(self.canvas, self.assets, self.player, self.weapon_wheel_hover, self.time)
                if self.boss_intro_timer > 0:
                    prog = 1.0 - (self.boss_intro_timer / 1.2)
                    draw_boss_intro_banner(self.canvas, self.assets, self.boss_intro_name, prog)
                elif self.wave_banner_timer > 0:
                    w_prog = 1.0 - (self.wave_banner_timer / 1.9)
                    b_label = self.arena.biome.name if self.director.wave_identity == "STANDARD" else f"{self.arena.biome.name}  [{self.director.wave_identity}]"
                    if self.boss_rush:
                        b_label = f"{self.arena.biome.name}  [BOSS RUSH]"
                    draw_wave_start_banner(self.canvas, self.assets, self.wave_num, b_label, w_prog)
                if self.show_debug:
                    draw_debug_overlay(
                        self.canvas,
                        self.assets.get_font(8),
                        fps=self.clock.get_fps(),
                        enemies_alive=len(self.enemies),
                        spawn_queue=len(self.spawn_queue),
                        bullets=len(self.bullets),
                        particles=len(self.particles),
                        director_phase=self.director.phase,
                        director_intensity=self.director.intensity,
                        wave_identity=self.director.wave_identity,
                        synergies=self.perks.active_synergies(),
                        scrap=self.save.scrap,
                        level=self.perks.level,
                    )
                if self.show_level_debug:
                    draw_level_debug_overlay(
                        self.canvas,
                        self.assets.get_font(8),
                        self.arena,
                        self.player.x,
                        self.player.y,
                        self.pressure_points,
                        int(self.cam_x),
                        int(self.cam_y),
                        getattr(self.arena, "variant", "A"),
                    )
                if self.show_debug and not self.headless:
                    draw_fps_counter(self.canvas, self.clock.get_fps(), self.presenter.backend)
                draw_hurt_vignette(self.canvas, self.player.hurt_flash)
                r_prog = 0.0
                if self.player.reloading:
                    dur = max(0.05, self.player.weapon.reload_time)
                    r_prog = 1.0 - max(0.0, min(1.0, self.player.reload_timer / dur))
                draw_crosshair(
                    self.canvas,
                    int(self.mouse_virt[0]), int(self.mouse_virt[1]),
                    reloading=self.player.reloading,
                    in_water=self.player.in_water,
                    reload_prog=r_prog,
                )
            elif self.state == STATE_WAVE_CLEAR:
                hover = -1
                for i, r in enumerate(self.perk_rects):
                    if r.collidepoint(*self.mouse_virt):
                        hover = i
                        break
                nxt = biome_for_wave(self.wave_num + 1, self.start_biome_idx)
                switching = nxt.id != self.arena.biome.id
                self.perk_rects = draw_wave_clear(
                    self.canvas, self.assets, self.wave_num, nxt.name, switching,
                    self.wave_clear_choices, hover,
                    perks=self.perks, banish_mode=self.banish_mode,
                )
                self.shop_actions = draw_supply_shop_bar(self.canvas, self.assets, self.perks.cash, self.mouse_virt)
            elif self.state == STATE_PAUSED:
                draw_pause_overlay(self.canvas, self.assets)
            elif self.state == STATE_GAME_OVER:
                self.over_retry_rect, self.over_title_rect = draw_run_summary(
                    self.canvas, self.assets, self.score, self.high_score,
                    self.new_best, self.wave_num, self.meta.stats, self.mouse_virt,
                )

        # Apply optional colorblind filter across entire finished 480x270 frame (0 cost when 'none')
        cb_mode = str(self.save.settings.get("colorblind_mode", "none"))
        if cb_mode != "none":
            apply_colorblind_filter(self.canvas, cb_mode)

        # Present 480x270 canvas via optional ModernGL shaders or nearest-neighbor SW fallback!
        self._update_letterbox()
        dw = max(1, int(round(VIRTUAL_W * self.view_scale)))
        dh = max(1, int(round(VIRTUAL_H * self.view_scale)))
        sub_x = self.cam_x - int(self.cam_x)
        sub_y = self.cam_y - int(self.cam_y)
        heat_amt = 1.0 if self.arena.biome.id == "smeltery" else 0.0
        water_amt = 0.7 if self.arena.biome.id == "bayou" else 0.0
        self.presenter.present(
            self.screen, self.canvas,
            self.view_offset_x, self.view_offset_y, dw, dh,
            time_s=self.time,
            subpixel=(sub_x * 0.25, sub_y * 0.25),
            chroma=self.chroma_pulse,
            heat=heat_amt,
            water=water_amt,
            grade=BIOME_COLOR_GRADES.get(self.arena.biome.id, (1.0, 1.0, 1.0)),
        )
        if not self.headless and getattr(self, "_use_gl_window", False) and self.presenter.backend != "opengl":
            self._use_gl_window = False
            self.screen = pygame.display.set_mode(
                (0, 0) if self.fullscreen else self._live_window_size(),
                pygame.FULLSCREEN if self.fullscreen else pygame.RESIZABLE,
            )

    # ------------------------------------------------------------------
    # Main loop & headless verification snapshot mode
    # ------------------------------------------------------------------

    def run(self) -> None:
        while self.running:
            raw_dt = min(self.clock.tick(FPS) / 1000.0, MAX_DT)
            if self.slowmo_timer > 0:
                self.slowmo_timer = max(0.0, self.slowmo_timer - raw_dt)
                dt = raw_dt * 0.35
            else:
                dt = raw_dt
            if self.chroma_pulse > 0:
                self.chroma_pulse = max(0.0, self.chroma_pulse - raw_dt * 3.8)
            self.time += dt
            self._handle_events()
            has_boss = any(not e.dead and e.spec.boss for e in self.enemies)
            is_calm = self.state in (STATE_TITLE, STATE_WAVE_CLEAR, STATE_PAUSED, STATE_META_HUB, STATE_OPTIONS, STATE_VICTORY)
            self.audio.update_music(self.arena.biome.id, is_boss=(self.state == STATE_PLAYING and has_boss), is_calm=is_calm, dt=raw_dt)
            if self.state == STATE_TITLE:
                self._update_title(dt)
            elif self.state == STATE_BOSS_INTRO:
                self.fire_anim_t += dt
                done = self.boss_intro.update(raw_dt, self)
                fx, fy = self.boss_intro.camera_focus()
                self.camera.update(raw_dt, self.player.x, self.player.y, self.mouse_virt[0], self.mouse_virt[1], focus_override=(fx, fy), lead_strength=0.0)
                self.cam_x, self.cam_y = self.camera.x, self.camera.y
                self.shake = self.camera.shake
                if done:
                    self.player.iframe_timer = max(self.player.iframe_timer, 0.65)
                    self.state = STATE_PLAYING
            elif self.state == STATE_PLAYING:
                if self.weapon_wheel_open:
                    self._update_playing(dt * 0.16)  # Tactical slow-mo while choosing from wheel!
                else:
                    self._update_playing(dt)
            self._render()
        pygame.quit()

    def save_snapshots(self, out_dir: Path) -> None:
        """Headlessly renders every biome & title screen to PNGs for visual inspection."""
        out_dir.mkdir(parents=True, exist_ok=True)
        # Title screen snapshot
        self._setup_title_demo(0)
        self.state = STATE_TITLE
        self._render()
        pygame.image.save(self.canvas, str(out_dir / "title.png"))

        # All 6 gameplay biome snapshots with active muzzle flash & zombies!
        for idx, b in enumerate(BIOMES):
            self.selected_biome_idx = idx
            self.start_biome_idx = idx
            self.wave_num = idx * 3 + 2
            self.score = 42500 + idx * 51200
            self.player = Player(0, 0)
            self.player.weapon_idx = 1 if idx % 2 == 0 else 2
            self._load_biome_for_wave(1, reset_pos=True)
            self.arena = build_arena(b.id, self.assets, seed=777 + idx)
            self.player.x, self.player.y = self.arena.player_spawn
            self.player.aim_angle = 0.0
            self.player.muzzle_flash = 0.07
            self.muzzle_world_light = 0.08
            self.player.muzzle_pos = (self.player.x + 15, self.player.y - 3)
            self.cam_x = max(0.0, min(WORLD_W - VIRTUAL_W, self.player.x - VIRTUAL_W * 0.36))
            self.cam_y = max(0.0, min(WORLD_H - PLAY_H, self.player.y - PLAY_H * 0.50))

            # Spawn rich biome horde on right side (guaranteed to showcase new signature creatures!)
            must_show = {
                "city": ["street_dog", "street_dog"],
                "biolab": ["lab_rat", "lab_rat", "lab_rat"],
                "bayou": ["moccasin", "swamp_witch"],
                "smeltery": ["cinder_beetle", "juggernaut"],
                "frost": ["frost_spider", "frost_spider"],
                "carnival": ["balloon_runner", "ringmaster"],
                "canyon": ["rattlesnake", "outlaw"],
                "subway": ["sewer_rat", "electro_brute"],
            }.get(b.id, [])
            demo_enemies = must_show + build_wave_queue(b.id, self.wave_num, random.Random(300 + idx))[: max(0, 14 - len(must_show))]
            self.enemies = []
            self._seed_ambient(16)
            for j, kind in enumerate(demo_enemies):
                ex = self.player.x + 76 + (j % 5) * 28 + self.rng.uniform(-6, 6)
                ey = self.player.y - 60 + (j // 5) * 44 + self.rng.uniform(-10, 10)
                ex, ey, _ = resolve_circle_world(ex, ey, 8.0, self.arena.obstacles)
                en = Enemy(kind, ex, ey, rng=self.rng)
                en.facing_angle = math.pi
                en.facing_left = True
                self.enemies.append(en)

            # Showcase each sector's signature interactive mechanic cleanly in its snapshot!
            if b.id == "city" and self.arena.alarm_cars:
                self.arena.alarm_cars[1].alarm_active = True
                self.arena.alarm_cars[1].alarm_timer = 2.6
            elif b.id == "biolab" and self.arena.steam_valves:
                sv = self.arena.steam_valves[0]
                self.steam_cones.append(SteamCone(sv.x, sv.y, sv.dir_x, sv.dir_y, 96.0, 1.4))
            elif b.id == "bayou":
                self.fog_active = 6.0
                self.fog_x = 120.0
            elif b.id == "smeltery":
                self.slag_warnings.append(SlagWarning(self.player.x + 112, self.player.y + 4, 28.0, 0.9, 1.6))
            elif b.id == "frost":
                self.blizzard_active = 2.5
                self.blizzard_dir = -1.0
            elif b.id == "carnival" and self.arena.circus_cannons:
                cc = self.arena.circus_cannons[0]
                self.cannonballs.append(Cannonball(cc.x + 48, cc.y, 265.0, 0.0))
            elif b.id == "canyon":
                self.dust_devils.append(DustDevil(self.player.x + 68, self.player.y + 42, 24.0, -6.0, 22.0, 5.0))
                self.dynamites.append(DynamiteStick(self.player.x + 92, self.player.y - 18, 0.0, 0.0, 12.0, 20.0, 0.6))
            elif b.id == "subway":
                self.train_active = True
                self.train_x = self.player.x + 420
                if self.arena.water_puddles:
                    self.arena.water_puddles[0].electrified_timer = 2.0

            self.bullets = [
                Bullet(self.player.x + 48, self.player.y - 3, 320, -18, 20, 40, COLOR_YELLOW, 14),
                Bullet(self.player.x + 62, self.player.y + 1, 320, 22, 20, 40, COLOR_YELLOW, 14),
            ]
            self.state = STATE_PLAYING
            self.mouse_virt = (int(self.player.x - self.cam_x + 92), int(self.player.y - self.cam_y + HUD_H))
            self._render()
            # Save scaled 2x crisp preview
            preview = pygame.transform.scale(self.canvas, (VIRTUAL_W * 2, VIRTUAL_H * 2))
            pygame.image.save(preview, str(out_dir / f"biome_{idx + 1}_{b.id}.png"))

            # Also run a brief 12-frame physics simulation smoke test per biome!
            for _ in range(12):
                self._update_playing(1.0 / 60.0)
        pygame.quit()


    def save_boss_snapshots(self, out_dir: Path) -> None:
        """Headlessly renders all 8 Sector Boss arenas with Bottom Boss Health Bar + 15-frame combat smoke test."""
        out_dir.mkdir(parents=True, exist_ok=True)
        boss_plan = [
            ("city", ["boss_wrecker"], "boss_1_wrecker"),
            ("biolab", ["boss_specimen_zero"], "boss_2_specimen_zero"),
            ("bayou", ["boss_bonejaw"], "boss_3_bonejaw"),
            ("smeltery", ["boss_forgemaster"], "boss_4_forgemaster"),
            ("frost", ["boss_wendigo"], "boss_5_wendigo"),
            ("carnival", ["ringmaster"], "boss_6_ringmaster"),
            ("canyon", ["boss_deadeye", "boss_boomer"], "boss_7_twins"),
            ("subway", ["boss_conductor"], "boss_8_conductor"),
        ]
        for idx, (bid, kinds, fname) in enumerate(boss_plan):
            self.selected_biome_idx = idx
            self.start_biome_idx = idx
            self.wave_num = (idx + 1) * 3
            self.score = 120000 + idx * 45000
            self.player = Player(0, 0)
            self.player.weapon_idx = 1
            self._load_biome_for_wave(1, reset_pos=True)
            self.arena = build_boss_arena(bid, self.assets, seed=700 + idx)
            self.player.x, self.player.y = self.arena.player_spawn
            self.player.aim_angle = 0.0
            self.player.muzzle_flash = 0.06
            self.muzzle_world_light = 0.07
            self.player.muzzle_pos = (self.player.x + 15, self.player.y - 3)
            self.cam_x = max(0.0, min(WORLD_W - VIRTUAL_W, self.player.x - VIRTUAL_W * 0.34))
            self.cam_y = max(0.0, min(WORLD_H - PLAY_H, self.player.y - PLAY_H * 0.50))
            self.enemies = []
            self._seed_ambient(16)
            for k_i, bkind in enumerate(kinds):
                bx = self.player.x + 132 + k_i * 38
                by = self.player.y + (k_i - 0.5 * (len(kinds) - 1)) * 44
                bx, by, _ = resolve_circle_world(bx, by, 13.0, self.arena.obstacles)
                be = Enemy(bkind, bx, by, hp_scale=1.0, rng=self.rng)
                be.facing_angle = math.pi
                be.facing_left = True
                if bkind in ("boss_wrecker", "boss_forgemaster", "ringmaster"):
                    be.hp = be.max_hp * 0.72
                self.enemies.append(be)
            self.state = STATE_PLAYING
            self.mouse_virt = (int(self.player.x - self.cam_x + 120), int(self.player.y - self.cam_y + HUD_H))
            self._render()
            preview = pygame.transform.scale(self.canvas, (VIRTUAL_W * 2, VIRTUAL_H * 2))
            pygame.image.save(preview, str(out_dir / f"{fname}.png"))
            # 15-frame combat smoke test per boss!
            for _ in range(15):
                self._update_playing(1.0 / 60.0)

        # Render boss closeup sheet showing all 9 boss sprites + emissive glows!
        sheet = pygame.Surface((320, 128))
        sheet.fill((40, 44, 52))
        bkeys = [
            "boss_wrecker", "boss_specimen_zero", "boss_bonejaw", "boss_forgemaster",
            "boss_wendigo", "ringmaster", "boss_deadeye", "boss_boomer", "boss_conductor",
        ]
        for i, bk in enumerate(bkeys):
            x = 10 + (i % 5) * 62
            y = 10 + (i // 5) * 58
            s = self.assets.enemy_anims[bk][0]
            sheet.blit(s, (x, y))
            if bk in self.assets.enemy_glows:
                sheet.blit(self.assets.enemy_glows[bk][0], (x - 1, y - 1), special_flags=pygame.BLEND_RGB_ADD)
        pygame.image.save(pygame.transform.scale(sheet, (960, 384)), str(out_dir / "boss_sheet.png"))
        pygame.quit()

    def save_intro_snapshots(self, out_dir: Path) -> None:
        """Headlessly captures peak title-card + diegetic entrance frames for all 8 bosses (+ Subway door beat)."""
        out_dir.mkdir(parents=True, exist_ok=True)
        plan = [
            ("city", "boss_wrecker", 2.20, "intro_1_wrecker"),
            ("biolab", "boss_specimen_zero", 2.34, "intro_2_specimen_zero"),
            ("bayou", "boss_bonejaw", 2.48, "intro_3_bonejaw"),
            ("smeltery", "boss_forgemaster", 2.60, "intro_4_forgemaster"),
            ("frost", "boss_wendigo", 2.24, "intro_5_wendigo"),
            ("carnival", "ringmaster", 2.32, "intro_6_ringmaster"),
            ("canyon", "boss_deadeye", 2.44, "intro_7_twins"),
            ("subway", "boss_conductor", 2.48, "intro_8_conductor_exit"),
            ("subway", "boss_conductor", 3.16, "intro_8_conductor_card"),
        ]
        for idx, (bid, bkind, snap_t, fname) in enumerate(plan):
            b_idx = ["city", "biolab", "bayou", "smeltery", "frost", "carnival", "canyon", "subway"].index(bid)
            self.selected_biome_idx = b_idx
            self.start_biome_idx = b_idx
            self.wave_num = (b_idx + 1) * 3
            self.player = Player(0, 0)
            self._load_biome_for_wave(1, reset_pos=True)
            self.arena = build_boss_arena(bid, self.assets, seed=700 + b_idx)
            self.player.x, self.player.y = self.arena.player_spawn
            spec = BOSS_INTRO_SPECS[bkind]
            be = Enemy(bkind, spec.final_pos[0], spec.final_pos[1], hp_scale=1.0, rng=self.rng)
            sec = None
            if spec.secondary_boss_id:
                sx, sy = spec.secondary_final_pos or (spec.final_pos[0], spec.final_pos[1] + 48)
                sec = Enemy(spec.secondary_boss_id, sx, sy, hp_scale=1.0, rng=self.rng)
                self.enemies = [be, sec]
            else:
                self.enemies = [be]
            self.boss_intro.start(spec, be, sec, (self.player.x, self.player.y), arena=self.arena)
            step = 1.0 / 60.0
            while self.boss_intro.t < snap_t and self.boss_intro.active:
                self.fire_anim_t += step
                self.boss_intro.update(step, self)
            fx, fy = self.boss_intro.camera_focus()
            self.camera.snap_to(fx, fy)
            self.cam_x, self.cam_y = self.camera.x, self.camera.y
            self.state = STATE_BOSS_INTRO
            self._render()
            pygame.image.save(self.canvas, str(out_dir / f"{fname}.png"))
        pygame.quit()


def main() -> None:
    # Support optional --seed N for reproducible level generation
    custom_seed: int | None = None
    if "--seed" in sys.argv:
        idx = sys.argv.index("--seed")
        if idx + 1 < len(sys.argv):
            try:
                custom_seed = int(sys.argv[idx + 1])
            except ValueError:
                custom_seed = None

    if "--layout-report" in sys.argv:
        game = DeadSectorGame(headless=True)
        seed_base = custom_seed if custom_seed is not None else 101
        print("=== DEAD SECTOR LEVEL VALIDATOR REPORT (ALL 8 BIOMES x A/B/C) ===")
        bad = 0
        for b in BIOMES:
            for v in ("A", "B", "C"):
                ar = build_arena(b.id, game.assets, seed=seed_base, variant=v)
                rep = ar.layout_report
                recs = getattr(ar, "placement_records", [])
                viol = sum(1 for r in recs if not r.ok)
                if rep is not None:
                    print(f"{format_report_line(rep)} | rules_ok={len(recs) - viol}/{len(recs)} | violations={viol}")
                    if not rep.valid or viol > 0:
                        bad += 1
        print(f"Total layouts checked: {len(BIOMES) * 3} | Failures: {bad}")
        sys.exit(0 if bad == 0 else 1)

    force_sw = "--software" in sys.argv
    enable_crt = "--crt" in sys.argv

    if "--benchmark" in sys.argv:
        import time as _time
        game = DeadSectorGame(headless=True, force_software=True, crt=enable_crt)
        times_ms: list[float] = []
        for b_idx in range(len(BIOMES)):
            game.start_biome_idx = b_idx
            game.start_new_run()
            for _ in range(40):
                t0 = _time.perf_counter()
                game._update_playing(1.0 / 60.0)
                game._render()
                times_ms.append((_time.perf_counter() - t0) * 1000.0)
        times_ms.sort()
        avg = sum(times_ms) / max(1, len(times_ms))
        p99 = times_ms[min(len(times_ms) - 1, int(len(times_ms) * 0.99))]
        print(f"=== DEAD SECTOR BENCHMARK ({len(times_ms)} frames across 8 biomes) ===")
        print(f"Backend: {game.presenter.backend} | CRT: {enable_crt}")
        print(f"Min: {times_ms[0]:.2f} ms | Avg: {avg:.2f} ms ({1000.0/max(0.01,avg):.0f} FPS eq) | P99: {p99:.2f} ms | Max: {times_ms[-1]:.2f} ms")
        return

    if len(sys.argv) >= 3 and sys.argv[1] == "--snapshot":
        game = DeadSectorGame(headless=True, force_software=force_sw, crt=enable_crt)
        if custom_seed is not None:
            game.custom_seed = custom_seed
        game.save_snapshots(Path(sys.argv[2]))
        print(f"Saved snapshots to {sys.argv[2]}")
        return
    if len(sys.argv) >= 3 and sys.argv[1] == "--boss-snapshots":
        game = DeadSectorGame(headless=True, force_software=force_sw, crt=enable_crt)
        if custom_seed is not None:
            game.custom_seed = custom_seed
        game.save_boss_snapshots(Path(sys.argv[2]))
        print(f"Saved boss snapshots to {sys.argv[2]}")
        return
    if len(sys.argv) >= 3 and sys.argv[1] == "--intro-snapshots":
        game = DeadSectorGame(headless=True, force_software=force_sw, crt=enable_crt)
        if custom_seed is not None:
            game.custom_seed = custom_seed
        game.save_intro_snapshots(Path(sys.argv[2]))
        print(f"Saved intro snapshots to {sys.argv[2]}")
        return
    game = DeadSectorGame(headless=False, force_software=force_sw, crt=enable_crt)
    if custom_seed is not None:
        game.custom_seed = custom_seed
    if "--boss-rush" in sys.argv:
        game.start_boss_rush()
    try:
        game.run()
    except Exception:
        import traceback
        log_path = Path(__file__).resolve().parent / "crash.log"
        tb = traceback.format_exc()
        try:
            log_path.write_text(tb, encoding="utf-8")
        except OSError:
            pass
        print(f"[DEAD SECTOR] Fatal error written to {log_path}:\n{tb}", file=sys.stderr)
        raise


if __name__ == "__main__":
    main()

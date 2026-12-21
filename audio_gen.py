"""Procedural 16-bit arcade SFX & ambient pulse synthesizer using stdlib array('h')."""

from __future__ import annotations

import array
import math
import random

import pygame


SAMPLE_RATE = 22050


def _clamp16(val: float) -> int:
    if val > 32767.0:
        return 32767
    if val < -32768.0:
        return -32768
    return int(val)


def _soft_clip(val: float, drive: float = 2.0) -> float:
    """Subtle analog saturation for punchy 16-bit arcade impact."""
    return math.tanh(val * drive) / math.tanh(drive)


def _make_sound(samples: list[float], drive: float = 1.0) -> pygame.mixer.Sound:
    if drive > 1.01:
        samples = [_soft_clip(s, drive) for s in samples]
    init_info = pygame.mixer.get_init()
    ch = init_info[2] if init_info else 1
    if ch == 2:
        buf = array.array("h")
        for s in samples:
            v = _clamp16(s * 32767.0)
            buf.append(v)
            buf.append(v)
    else:
        buf = array.array("h", (_clamp16(s * 32767.0) for s in samples))
    return pygame.mixer.Sound(buffer=buf)


def _make_variants(synth_fn, count: int = 3) -> list[pygame.mixer.Sound]:
    """Generates subtle pitch/decay variations to eliminate repetitive machine-gunning."""
    out: list[pygame.mixer.Sound] = []
    for v in range(count):
        out.append(synth_fn(v))
    return out


def _synth_pistol(variant: int = 0) -> pygame.mixer.Sound:
    rng = random.Random(101 + variant * 37)
    pitch = 1.0 + (variant - 1) * 0.08
    n = int(SAMPLE_RATE * 0.14)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 28.0)
        freq = (280.0 - 180.0 * (i / n)) * pitch
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        tone = math.sin(phase) * 0.48
        noise = (rng.random() * 2.0 - 1.0) * math.exp(-t * 44.0) * 0.78
        out.append((tone + noise) * env * 0.80)
    return _make_sound(out, drive=2.1)


def _synth_shotgun(variant: int = 0) -> pygame.mixer.Sound:
    rng = random.Random(202 + variant * 41)
    pitch = 1.0 + (variant - 1) * 0.06
    n = int(SAMPLE_RATE * 0.34)
    out = []
    phase = 0.0
    prev_n = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        boom_env = math.exp(-t * 14.0)
        freq = (145.0 * math.exp(-t * 10.0) + 38.0) * pitch
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        body = math.sin(phase) * 0.72
        raw = rng.random() * 2.0 - 1.0
        filt = prev_n * 0.55 + raw * 0.45
        prev_n = filt
        crack = filt * math.exp(-t * 18.0) * 0.90
        rack = 0.0
        if 0.21 < t < 0.29:
            rt = t - 0.21
            rack = (rng.random() * 2.0 - 1.0) * 0.22 * math.sin(rt / 0.08 * math.pi)
        out.append((body + crack) * boom_env * 0.84 + rack)
    return _make_sound(out, drive=2.3)


def _synth_rifle(variant: int = 0) -> pygame.mixer.Sound:
    rng = random.Random(303 + variant * 29)
    pitch = 1.0 + (variant - 1) * 0.09
    n = int(SAMPLE_RATE * 0.10)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 36.0)
        freq = (240.0 * math.exp(-t * 18.0) + 60.0) * pitch
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        tone = (1.0 if math.sin(phase) > 0 else -1.0) * 0.24
        noise = (rng.random() * 2.0 - 1.0) * math.exp(-t * 50.0) * 0.74
        out.append((tone + noise) * env * 0.68)
    return _make_sound(out, drive=2.0)


def _synth_reload() -> pygame.mixer.Sound:
    rng = random.Random(404)
    n = int(SAMPLE_RATE * 0.22)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        c1 = math.exp(-((t - 0.04) * 95.0) ** 2) * math.sin(t * 2400.0) * 0.35
        c2 = math.exp(-((t - 0.14) * 85.0) ** 2) * math.sin(t * 1800.0) * 0.42
        scrape = (rng.random() * 2.0 - 1.0) * 0.12 * math.exp(-((t - 0.09) * 35.0) ** 2)
        out.append(c1 + c2 + scrape)
    return _make_sound(out)


def _synth_hit(variant: int = 0) -> pygame.mixer.Sound:
    rng = random.Random(505 + variant * 53)
    pitch = 1.0 + (variant - 1) * 0.11
    n = int(SAMPLE_RATE * 0.09)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 38.0)
        freq = (155.0 - 80.0 * (i / n)) * pitch
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        out.append((math.sin(phase) * 0.58 + (rng.random() * 2.0 - 1.0) * 0.38) * env * 0.50)
    return _make_sound(out, drive=1.9)


def _synth_armor() -> pygame.mixer.Sound:
    n = int(SAMPLE_RATE * 0.11)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 28.0)
        s = math.sin(2.0 * math.pi * 1180.0 * t) * 0.5 + math.sin(2.0 * math.pi * 1820.0 * t) * 0.35
        out.append(s * env * 0.42)
    return _make_sound(out)


def _synth_groan(variant: int = 0) -> pygame.mixer.Sound:
    rng = random.Random(606 + variant * 67)
    pitch = 1.0 + (variant - 1) * 0.12
    n = int(SAMPLE_RATE * 0.28)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(min(1.0, t / 0.28) * math.pi)
        freq = (92.0 - 28.0 * (i / n) + math.sin(t * 28.0) * 8.0) * pitch
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        saw = (phase / math.pi % 2.0) - 1.0
        noise = (rng.random() * 2.0 - 1.0) * 0.16
        out.append((saw * 0.45 + noise) * env * 0.28)
    return _make_sound(out)


def _synth_gator() -> pygame.mixer.Sound:
    rng = random.Random(707)
    n = int(SAMPLE_RATE * 0.24)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 9.0)
        freq = 120.0 + 95.0 * (i / n)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        hiss = (rng.random() * 2.0 - 1.0) * 0.45
        out.append((math.sin(phase) * 0.3 + hiss) * env * 0.42)
    return _make_sound(out)


def _synth_explosion() -> pygame.mixer.Sound:
    rng = random.Random(808)
    n = int(SAMPLE_RATE * 0.62)
    out = []
    phase = 0.0
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 5.2)
        freq = 95.0 * math.exp(-t * 4.5) + 28.0
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        sub = math.sin(phase) * 0.68
        raw = rng.random() * 2.0 - 1.0
        lp = lp * 0.72 + raw * 0.28
        roar = lp * 1.15
        out.append(max(-1.0, min(1.0, (sub + roar) * env * 0.88)))
    return _make_sound(out)


def _synth_bounce() -> pygame.mixer.Sound:
    n = int(SAMPLE_RATE * 0.07)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 45.0)
        out.append(math.sin(2.0 * math.pi * 620.0 * t) * env * 0.28)
    return _make_sound(out)


def _synth_dash() -> pygame.mixer.Sound:
    rng = random.Random(909)
    n = int(SAMPLE_RATE * 0.16)
    out = []
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(t / 0.16 * math.pi)
        raw = rng.random() * 2.0 - 1.0
        lp = lp * 0.6 + raw * 0.4
        out.append(lp * env * 0.34)
    return _make_sound(out)


def _synth_pickup() -> pygame.mixer.Sound:
    n = int(SAMPLE_RATE * 0.20)
    out = []
    notes = (523.25, 659.25, 783.99)
    for i in range(n):
        t = i / SAMPLE_RATE
        idx = min(2, int(t / 0.065))
        lt = t - idx * 0.065
        env = math.exp(-lt * 18.0)
        out.append(math.sin(2.0 * math.pi * notes[idx] * t) * env * 0.34)
    return _make_sound(out)


def _synth_wave_clear() -> pygame.mixer.Sound:
    n = int(SAMPLE_RATE * 0.58)
    out = []
    notes = (392.0, 493.88, 587.33, 783.99)
    for i in range(n):
        t = i / SAMPLE_RATE
        idx = min(3, int(t / 0.12))
        lt = t - idx * 0.12
        env = math.exp(-lt * 6.5) if idx == 3 else math.exp(-lt * 12.0)
        f = notes[idx]
        s = math.sin(2.0 * math.pi * f * t) * 0.45 + math.sin(2.0 * math.pi * f * 2.0 * t) * 0.15
        out.append(s * env * 0.42)
    return _make_sound(out)


def _synth_hurt() -> pygame.mixer.Sound:
    rng = random.Random(1111)
    n = int(SAMPLE_RATE * 0.20)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 16.0)
        freq = 165.0 - 90.0 * (i / n)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        out.append((math.sin(phase) * 0.6 + (rng.random() * 2.0 - 1.0) * 0.35) * env * 0.58)
    return _make_sound(out)


def _synth_game_over() -> pygame.mixer.Sound:
    n = int(SAMPLE_RATE * 0.72)
    out = []
    notes = (293.66, 261.63, 220.0, 146.83)
    for i in range(n):
        t = i / SAMPLE_RATE
        idx = min(3, int(t / 0.16))
        lt = t - idx * 0.16
        env = math.exp(-lt * 5.0)
        f = notes[idx]
        s = math.sin(2.0 * math.pi * f * t) * 0.5 + math.sin(2.0 * math.pi * f * 0.5 * t) * 0.25
        out.append(s * env * 0.42)
    return _make_sound(out)


def _synth_stomp() -> pygame.mixer.Sound:
    rng = random.Random(1212)
    n = int(SAMPLE_RATE * 0.36)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 9.5)
        freq = 110.0 * math.exp(-t * 6.0) + 32.0
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        out.append((math.sin(phase) * 0.75 + (rng.random() * 2.0 - 1.0) * 0.3) * env * 0.65)
    return _make_sound(out)


def _synth_ui_tick() -> pygame.mixer.Sound:
    n = int(SAMPLE_RATE * 0.045)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 60.0)
        out.append(math.sin(2.0 * math.pi * 660.0 * t) * env * 0.22)
    return _make_sound(out)


def _synth_splash() -> pygame.mixer.Sound:
    """Filtered foamy splash burst for entering or exiting swamp water."""
    rng = random.Random(1313)
    n = int(SAMPLE_RATE * 0.30)
    out = []
    lp = 0.0
    prev = 0.0
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(min(1.0, t / 0.03) * (math.pi * 0.5)) * math.exp(-t * 9.5)
        raw = rng.random() * 2.0 - 1.0
        lp = lp * 0.70 + raw * 0.30
        hp = lp - prev * 0.45
        prev = lp
        freq = 180.0 - 80.0 * (i / n)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        plop = math.sin(phase) * math.exp(-t * 22.0) * 0.28
        out.append(max(-1.0, min(1.0, (hp * 0.95 + plop) * env * 0.62)))
    return _make_sound(out)


def _synth_wade() -> pygame.mixer.Sound:
    """Soft gentle water slosh while moving through swamp water."""
    rng = random.Random(1414)
    n = int(SAMPLE_RATE * 0.16)
    out = []
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(t / 0.16 * math.pi)
        raw = rng.random() * 2.0 - 1.0
        lp = lp * 0.84 + raw * 0.16
        out.append(lp * env * 0.24)
    return _make_sound(out)


def _synth_zap() -> pygame.mixer.Sound:
    """Crackling electric arc shock for Subway rails & Electro-Brutes."""
    rng = random.Random(1515)
    n = int(SAMPLE_RATE * 0.24)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 11.0)
        freq = 460.0 + math.sin(t * 190.0) * 280.0
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        buzz = 1.0 if math.sin(phase) > 0 else -1.0
        crackle = (rng.random() * 2.0 - 1.0) * (0.9 if rng.random() < 0.35 else 0.2)
        out.append((buzz * 0.34 + crackle * 0.52) * env * 0.45)
    return _make_sound(out)


def _synth_bat_swing() -> pygame.mixer.Sound:
    """Heavy rushing air whoosh for spiked baseball bat swings."""
    rng = random.Random(1616)
    n = int(SAMPLE_RATE * 0.16)
    out = []
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(t / 0.16 * math.pi) ** 1.3
        raw = rng.random() * 2.0 - 1.0
        lp = lp * 0.68 + raw * 0.32
        out.append(lp * env * 0.58)
    return _make_sound(out)


def _synth_bat_hit() -> pygame.mixer.Sound:
    """Punchy wooden bat crack + meaty thud on enemy impact."""
    rng = random.Random(1717)
    n = int(SAMPLE_RATE * 0.15)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 24.0)
        freq = 210.0 * math.exp(-t * 12.0) + 65.0
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        thud = math.sin(phase) * 0.65
        crack = (rng.random() * 2.0 - 1.0) * math.exp(-t * 52.0) * 0.72
        out.append((thud + crack) * env * 0.80)
    return _make_sound(out)


def _synth_spit() -> pygame.mixer.Sound:
    """Wet bubbling acid/orb launch sound."""
    n = int(SAMPLE_RATE * 0.16)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 14.0)
        freq = 160.0 + 340.0 * (i / n)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        wob = math.sin(t * 90.0) * 0.25
        out.append((math.sin(phase) * 0.55 + wob) * env * 0.42)
    return _make_sound(out)


def _synth_stun() -> pygame.mixer.Sound:
    """Heavy wall-slam thud + dizzy ring when a charger stuns itself."""
    n = int(SAMPLE_RATE * 0.30)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        thud = math.sin(2.0 * math.pi * (95.0 - 50.0 * (i / n)) * t) * math.exp(-t * 16.0) * 0.6
        ring = math.sin(2.0 * math.pi * 880.0 * t) * math.exp(-t * 8.5) * 0.25
        out.append(max(-1.0, min(1.0, thud + ring)))
    return _make_sound(out)


def _synth_combo() -> pygame.mixer.Sound:
    """Bright arcade chime on kill-streak combo milestones."""
    n = int(SAMPLE_RATE * 0.14)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 18.0)
        s = math.sin(2.0 * math.pi * 880.0 * t) * 0.45 + math.sin(2.0 * math.pi * 1318.5 * t) * 0.32
        out.append(s * env * 0.32)
    return _make_sound(out)


def _synth_alarm() -> pygame.mixer.Sound:
    """Two-tone car alarm siren chirp (City Streets)."""
    n = int(SAMPLE_RATE * 0.46)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 920.0 if (int(t * 9.0) % 2 == 0) else 690.0
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = math.sin(min(1.0, t / 0.46) * math.pi)
        sq = 1.0 if math.sin(phase) > 0 else -1.0
        out.append(sq * env * 0.24)
    return _make_sound(out)


def _synth_steam() -> pygame.mixer.Sound:
    """Pressurized white-noise hiss burst for shootable Bio-Lab steam valves."""
    rng = random.Random(2121)
    n = int(SAMPLE_RATE * 0.85)
    out = []
    lp = 0.0
    prev = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(min(1.0, t / 0.06) * (math.pi * 0.5)) * math.exp(-t * 1.9)
        raw = rng.random() * 2.0 - 1.0
        lp = lp * 0.48 + raw * 0.52
        hp = lp - prev * 0.62
        prev = lp
        out.append(hp * env * 0.58)
    return _make_sound(out, drive=1.5)


def _synth_klaxon() -> pygame.mixer.Sound:
    """Industrial hazard warning horn for Smeltery molten slag pour."""
    n = int(SAMPLE_RATE * 0.52)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        pulse = 1.0 if (t < 0.22 or t > 0.28) else 0.1
        freq = 215.0 + 35.0 * math.sin(t * 24.0)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        saw = (phase / math.pi % 2.0) - 1.0
        out.append(saw * pulse * 0.30)
    return _make_sound(out, drive=1.7)


def _synth_wind() -> pygame.mixer.Sound:
    """Howling Arctic blizzard wind gust."""
    rng = random.Random(2222)
    n = int(SAMPLE_RATE * 1.15)
    out = []
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(t / 1.15 * math.pi)
        raw = rng.random() * 2.0 - 1.0
        coeff = 0.82 + 0.12 * math.sin(t * 4.5)
        lp = lp * coeff + raw * (1.0 - coeff)
        out.append(lp * env * 0.62)
    return _make_sound(out)


def _synth_cannon() -> pygame.mixer.Sound:
    """Deep booming midway circus cannon shot."""
    rng = random.Random(2323)
    n = int(SAMPLE_RATE * 0.50)
    out = []
    phase = 0.0
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 6.5)
        freq = 128.0 * math.exp(-t * 7.0) + 32.0
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        boom = math.sin(phase) * 0.82
        raw = rng.random() * 2.0 - 1.0
        lp = lp * 0.62 + raw * 0.38
        out.append((boom + lp * 0.80) * env * 0.88)
    return _make_sound(out, drive=2.4)


def _synth_train_bell() -> pygame.mixer.Sound:
    """Metallic subway platform crossing warning ding-ding."""
    n = int(SAMPLE_RATE * 0.56)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        hit1 = math.exp(-t * 10.0)
        hit2 = math.exp(-(t - 0.28) * 10.0) if t >= 0.28 else 0.0
        env = hit1 + hit2
        s = math.sin(2.0 * math.pi * 1120.0 * t) * 0.55 + math.sin(2.0 * math.pi * 2245.0 * t) * 0.28
        out.append(s * env * 0.32)
    return _make_sound(out)


def _synth_train_pass() -> pygame.mixer.Sound:
    """Thundering Doppler rumble of the derelict express train."""
    rng = random.Random(2424)
    n = int(SAMPLE_RATE * 1.15)
    out = []
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(t / 1.15 * math.pi)
        chug = 0.72 + 0.28 * math.sin(t * 28.0)
        raw = rng.random() * 2.0 - 1.0
        lp = lp * 0.78 + raw * 0.22
        rumble = math.sin(2.0 * math.pi * 54.0 * t) * 0.42
        out.append((lp * 0.85 + rumble) * env * chug * 0.74)
    return _make_sound(out, drive=1.8)


def _synth_bark(variant: int = 0) -> pygame.mixer.Sound:
    """Sharp rabid dog bark."""
    rng = random.Random(2525 + variant * 19)
    pitch = 1.0 + (variant - 1) * 0.1
    n = int(SAMPLE_RATE * 0.16)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(min(1.0, t / 0.03) * (math.pi * 0.5)) * math.exp(-t * 16.0)
        freq = (420.0 - 200.0 * (i / n)) * pitch
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        grit = (rng.random() * 2.0 - 1.0) * 0.35
        out.append((math.sin(phase) * 0.6 + grit) * env * 0.55)
    return _make_sound(out, drive=2.0)


def _synth_hiss() -> pygame.mixer.Sound:
    """Sharp serpent hiss for moccasin & rattlesnake."""
    rng = random.Random(2626)
    n = int(SAMPLE_RATE * 0.22)
    out = []
    prev = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(t / 0.22 * math.pi)
        raw = rng.random() * 2.0 - 1.0
        hp = raw - prev * 0.75
        prev = raw
        rattle = 0.65 + 0.35 * math.sin(t * 140.0)
        out.append(hp * env * rattle * 0.42)
    return _make_sound(out)


def _synth_boss_horn() -> pygame.mixer.Sound:
    """Low ominous brass foghorn for Boss Intro banner."""
    n = int(SAMPLE_RATE * 0.95)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = min(1.0, t / 0.08) * math.exp(-max(0.0, t - 0.18) * 2.4)
        s = (
            math.sin(2.0 * math.pi * 65.4 * t) * 0.55
            + math.sin(2.0 * math.pi * 98.0 * t) * 0.30
            + math.sin(2.0 * math.pi * 130.8 * t) * 0.22
            + math.sin(2.0 * math.pi * 69.3 * t) * 0.18  # dissonant grit!
        )
        out.append(s * env * 0.78)
    return _make_sound(out, drive=2.2)


def _synth_boss_phase2() -> pygame.mixer.Sound:
    """Rising metallic roar/power-up sting when a boss enters Phase 2."""
    rng = random.Random(2727)
    n = int(SAMPLE_RATE * 0.65)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = min(1.0, t / 0.05) * math.exp(-max(0.0, t - 0.14) * 3.4)
        freq = 110.0 + 260.0 * (i / n) ** 1.4
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        saw = (phase / math.pi % 2.0) - 1.0
        grit = (rng.random() * 2.0 - 1.0) * 0.25
        out.append((saw * 0.62 + grit) * env * 0.62)
    return _make_sound(out, drive=2.1)


def _synth_laser_charge() -> pygame.mixer.Sound:
    """High-pitched rising cryo beam telegraph."""
    n = int(SAMPLE_RATE * 0.48)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = min(1.0, t / 0.32) * (1.0 - max(0.0, (t - 0.38) / 0.10))
        freq = 320.0 + 1180.0 * (i / n) ** 1.7
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        out.append(math.sin(phase) * max(0.0, env) * 0.36)
    return _make_sound(out)


def _synth_whistle() -> pygame.mixer.Sound:
    """Distorted dual-tone subway train whistle for The Conductor's Express Summon."""
    n = int(SAMPLE_RATE * 0.72)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = min(1.0, t / 0.06) * math.exp(-max(0.0, t - 0.28) * 3.8)
        s = (
            math.sin(2.0 * math.pi * 466.0 * t) * 0.44
            + math.sin(2.0 * math.pi * 554.0 * t) * 0.36
            + math.sin(2.0 * math.pi * 698.0 * t) * 0.24
        )
        out.append(s * env * 0.56)
    return _make_sound(out, drive=2.0)


def _synth_dive_splash() -> pygame.mixer.Sound:
    """Deep colossal splash boom for Old Bonejaw submerging & ambushing."""
    rng = random.Random(2828)
    n = int(SAMPLE_RATE * 0.46)
    out = []
    lp = 0.0
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(min(1.0, t / 0.04) * (math.pi * 0.5)) * math.exp(-t * 5.8)
        raw = rng.random() * 2.0 - 1.0
        lp = lp * 0.76 + raw * 0.24
        freq = 135.0 * math.exp(-t * 5.0) + 34.0
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        out.append((math.sin(phase) * 0.55 + lp * 0.95) * env * 0.78)
    return _make_sound(out)


def _synth_pulse_loop() -> pygame.mixer.Sound:
    """8-second dark retro arcade bass pulse with subtle filtered hat & low drone progression."""
    rng = random.Random(999)
    dur = 8.0
    n = int(SAMPLE_RATE * dur)
    out = []
    # 4-bar minor progression (Am -> F -> G -> E)
    freqs = (
        55.0, 55.0, 55.0, 55.0, 65.41, 55.0, 49.0, 55.0,
        43.65, 43.65, 43.65, 43.65, 55.0, 43.65, 49.0, 43.65,
        49.0, 49.0, 49.0, 49.0, 58.27, 49.0, 43.65, 49.0,
        41.20, 41.20, 49.0, 41.20, 55.0, 49.0, 43.65, 41.20,
    )
    beat = dur / len(freqs)
    hat_lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        step = min(len(freqs) - 1, int(t / beat))
        lt = t - step * beat
        f = freqs[step]
        env = math.exp(-lt * 9.5) if step % 2 == 0 else math.exp(-lt * 15.0) * 0.55
        bass = math.sin(2.0 * math.pi * f * t) * 0.58 + math.sin(2.0 * math.pi * f * 2.0 * t) * 0.16
        drone = math.sin(2.0 * math.pi * f * 0.5 * t) * 0.14
        # Soft off-beat filtered noise hi-hat tick
        raw = rng.random() * 2.0 - 1.0
        hat_lp = hat_lp * 0.42 + raw * 0.58
        hat = hat_lp * math.exp(-lt * 46.0) * (0.06 if step % 2 == 1 else 0.025)
        out.append((bass * env + drone) * 0.17 + hat)
    return _make_sound(out)


def _synth_extra_weapon_sfx(kind: str) -> pygame.mixer.Sound:
    """Compact procedural synth tuned for each of the 8 extra weapons."""
    rng = random.Random(hash(kind) & 0xFFFF)
    if kind in ("smg", "minigun"):
        n = int(SAMPLE_RATE * 0.065)
        f0 = 310.0 if kind == "smg" else 220.0
        out = [(math.sin(2.0 * math.pi * f0 * (i / SAMPLE_RATE)) * 0.38 + (rng.random() * 2.0 - 1.0) * 0.62) * math.exp(-i / SAMPLE_RATE * 46.0) * 0.68 for i in range(n)]
        return _make_sound(out, drive=1.5)
    if kind == "revolver":
        n = int(SAMPLE_RATE * 0.22)
        out = [(math.sin(2.0 * math.pi * (160.0 - 95.0 * (i / n)) * (i / SAMPLE_RATE)) * 0.65 + (rng.random() * 2.0 - 1.0) * 0.55) * math.exp(-i / SAMPLE_RATE * 15.0) * 0.85 for i in range(n)]
        return _make_sound(out, drive=1.8)
    if kind == "double_barrel":
        n = int(SAMPLE_RATE * 0.34)
        out = [(math.sin(2.0 * math.pi * (120.0 - 70.0 * (i / n)) * (i / SAMPLE_RATE)) * 0.72 + (rng.random() * 2.0 - 1.0) * 0.75) * math.exp(-i / SAMPLE_RATE * 9.5) * 0.92 for i in range(n)]
        return _make_sound(out, drive=2.0)
    if kind == "crossbow":
        n = int(SAMPLE_RATE * 0.14)
        out = [(math.sin(2.0 * math.pi * (420.0 + 180.0 * (i / n)) * (i / SAMPLE_RATE)) * 0.52 + (rng.random() * 2.0 - 1.0) * 0.25) * math.exp(-i / SAMPLE_RATE * 26.0) * 0.62 for i in range(n)]
        return _make_sound(out, drive=1.2)
    if kind == "flamethrower":
        n = int(SAMPLE_RATE * 0.12)
        lp = 0.0
        out = []
        for i in range(n):
            lp = lp * 0.78 + (rng.random() * 2.0 - 1.0) * 0.22
            out.append(lp * math.sin((i / n) * math.pi) * 0.72)
        return _make_sound(out, drive=1.4)
    if kind == "railgun":
        n = int(SAMPLE_RATE * 0.36)
        out = []
        ph = 0.0
        for i in range(n):
            t = i / SAMPLE_RATE
            ph += 2.0 * math.pi * (980.0 * math.exp(-t * 5.2) + 85.0) / SAMPLE_RATE
            out.append((math.sin(ph) * 0.65 + (rng.random() * 2.0 - 1.0) * 0.48) * math.exp(-t * 6.5) * 0.88)
        return _make_sound(out, drive=2.1)
    # arc_gun
    n = int(SAMPLE_RATE * 0.16)
    out = [math.sin(2.0 * math.pi * (680.0 + 260.0 * math.sin((i / SAMPLE_RATE) * 90.0)) * (i / SAMPLE_RATE)) * math.exp(-i / SAMPLE_RATE * 19.0) * 0.65 for i in range(n)]
    return _make_sound(out, drive=1.5)


def _synth_ui_cue(kind: str) -> pygame.mixer.Sound:
    if kind == "hover":
        n = int(SAMPLE_RATE * 0.04)
        return _make_sound([math.sin(2.0 * math.pi * 680.0 * (i / SAMPLE_RATE)) * math.exp(-i / SAMPLE_RATE * 60.0) * 0.22 for i in range(n)])
    if kind == "buy":
        n = int(SAMPLE_RATE * 0.18)
        out = [math.sin(2.0 * math.pi * (659.25 if i < n // 2 else 987.77) * (i / SAMPLE_RATE)) * math.exp(-(i % (n // 2)) / SAMPLE_RATE * 18.0) * 0.38 for i in range(n)]
        return _make_sound(out)
    if kind == "deny":
        n = int(SAMPLE_RATE * 0.14)
        return _make_sound([math.sin(2.0 * math.pi * 165.0 * (i / SAMPLE_RATE)) * math.exp(-i / SAMPLE_RATE * 18.0) * 0.42 for i in range(n)], drive=1.4)
    if kind == "level_up":
        notes = (440.0, 554.37, 659.25, 880.0)
        n = int(SAMPLE_RATE * 0.42)
        out = []
        for i in range(n):
            t = i / SAMPLE_RATE
            idx = min(3, int(t / 0.095))
            lt = t - idx * 0.095
            out.append(math.sin(2.0 * math.pi * notes[idx] * t) * math.exp(-lt * 10.0) * 0.42)
        return _make_sound(out)
    # heartbeat
    n = int(SAMPLE_RATE * 0.26)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        b1 = math.exp(-t * 28.0) * math.sin(2.0 * math.pi * 58.0 * t)
        b2 = (math.exp(-(t - 0.14) * 32.0) * math.sin(2.0 * math.pi * 48.0 * (t - 0.14))) if t >= 0.14 else 0.0
        out.append((b1 * 0.85 + b2 * 0.65) * 0.65)
    return _make_sound(out)


def _synth_train_brake() -> pygame.mixer.Sound:
    """Metallic screech & wheel hiss as the Subway express decelerates to a halt."""
    rng = random.Random(2026)
    dur = 1.05
    n = int(SAMPLE_RATE * dur)
    out = []
    p1 = 0.0
    p2 = 0.0
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        prog = t / dur
        env = math.sin(min(1.0, prog * 3.0) * math.pi * 0.5) * (1.0 - prog * 0.72)
        f1 = 1920.0 - 640.0 * prog + math.sin(t * 26.0) * 35.0
        f2 = 2490.0 - 780.0 * prog + math.sin(t * 33.0) * 42.0
        p1 += 2.0 * math.pi * f1 / SAMPLE_RATE
        p2 += 2.0 * math.pi * f2 / SAMPLE_RATE
        screech = (math.sin(p1) * 0.34 + math.sin(p2) * 0.24) * (0.65 + 0.35 * math.sin(t * 14.0))
        raw = rng.random() * 2.0 - 1.0
        lp = lp * 0.65 + raw * 0.35
        out.append(max(-1.0, min(1.0, (screech + lp * 0.28) * env * 0.55)))
    return _make_sound(out, drive=1.4)


def _synth_glass_shatter() -> pygame.mixer.Sound:
    """Crisp shattering containment glass with high shimmering shard bursts."""
    rng = random.Random(2027)
    dur = 0.52
    n = int(SAMPLE_RATE * dur)
    out = []
    hp = 0.0
    prev = 0.0
    shimmer_freqs = (2240.0, 2890.0, 3420.0, 4120.0)
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 9.0)
        raw = rng.random() * 2.0 - 1.0
        hp = 0.72 * (hp + raw - prev)
        prev = raw
        shards = 0.0
        for idx, f in enumerate(shimmer_freqs):
            lt = max(0.0, t - idx * 0.045)
            if t >= idx * 0.045:
                shards += math.sin(2.0 * math.pi * f * lt) * math.exp(-lt * 22.0) * 0.22
        out.append(max(-1.0, min(1.0, (hp * 0.78 + shards) * env * 0.82)))
    return _make_sound(out, drive=1.3)


def _synth_door_slide() -> pygame.mixer.Sound:
    """Pneumatic subway door release hiss followed by short steel track rumble."""
    rng = random.Random(2028)
    dur = 0.44
    n = int(SAMPLE_RATE * dur)
    out = []
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        raw = rng.random() * 2.0 - 1.0
        lp = lp * 0.55 + raw * 0.45
        hiss_env = math.exp(-t * 14.0) if t < 0.16 else 0.0
        rumble_env = math.sin(max(0.0, (t - 0.08) / 0.36) * math.pi) if t >= 0.08 else 0.0
        rumble = math.sin(2.0 * math.pi * (86.0 - 24.0 * t) * t) * 0.32 * rumble_env
        out.append(max(-1.0, min(1.0, (raw * hiss_env * 0.42 + lp * rumble_env * 0.35 + rumble) * 0.72)))
    return _make_sound(out)


# Per-biome chord/tempo specs: (bpm, root_hz, scale_semitones, bass_pattern, grit)
_BIOME_MUSIC_SPECS: dict[str, tuple[float, float, tuple[int, ...], tuple[int, ...], float]] = {
    "calm":     (78.0,  55.0, (0, 3, 7, 10), (0, 0, -1, 0, 3, -1, 0, 7), 0.10),
    "city":     (112.0, 55.0, (0, 3, 7, 10), (0, 0, 3, 0, 5, 3, 7, 5), 0.30),
    "biolab":   (118.0, 58.3, (0, 1, 6, 10), (0, -1, 0, 6, 0, -1, 1, 6), 0.36),
    "bayou":    (96.0,  49.0, (0, 3, 5, 7),  (0, 0, -1, 5, 0, 3, -1, 7), 0.22),
    "smeltery": (124.0, 51.9, (0, 3, 6, 10), (0, 0, 0, 3, 6, 0, 5, 3), 0.55),
    "frost":    (104.0, 65.4, (0, 2, 3, 7),  (0, -1, 7, 3, 0, -1, 2, 7), 0.16),
    "carnival": (126.0, 61.7, (0, 3, 6, 9),  (0, 3, 6, 3, 0, 6, 9, 6), 0.32),
    "canyon":   (108.0, 61.7, (0, 3, 7, 12), (0, 0, 7, 0, 5, 5, 3, 7), 0.28),
    "subway":   (122.0, 55.0, (0, 2, 5, 10), (0, 0, 10, 0, 5, 0, 2, 5), 0.42),
    "boss":     (140.0, 49.0, (0, 1, 3, 7),  (0, 0, 1, 0, 7, 0, 3, 1), 0.65),
}


def _synth_music_loop(track_id: str) -> pygame.mixer.Sound:
    """Compact 2-bar procedural 16-bit synth bass + arp loop tailored to each biome & boss."""
    bpm, root, scale, pat, grit = _BIOME_MUSIC_SPECS.get(track_id, _BIOME_MUSIC_SPECS["city"])
    step_s = 60.0 / bpm / 2.0  # eighth-note step
    total_steps = len(pat)
    dur = step_s * total_steps
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(hash(track_id) & 0xFFFF)
    out = [0.0] * n
    is_boss = track_id == "boss"
    is_calm = track_id == "calm"
    for i in range(n):
        t = i / SAMPLE_RATE
        step = min(total_steps - 1, int(t / step_s))
        lt = t - step * step_s
        semi = pat[step]
        bass = 0.0
        if semi >= 0:
            freq = root * (2.0 ** (semi / 12.0))
            env = math.exp(-lt * (7.5 if not is_calm else 3.2))
            sq = 1.0 if math.sin(2.0 * math.pi * freq * t) >= 0.0 else -1.0
            bass = (math.sin(2.0 * math.pi * freq * t) * 0.72 + sq * grit * 0.35) * env * (0.42 if is_boss else 0.32)
        # Subtle high arp twinkle
        arp_semi = scale[(step + (1 if is_boss else 0)) % len(scale)]
        afreq = root * (4.0 if not is_calm else 3.0) * (2.0 ** (arp_semi / 12.0))
        aenv = math.exp(-lt * (14.0 if is_boss else 9.5))
        arp = math.sin(2.0 * math.pi * afreq * t) * aenv * (0.14 if is_boss else 0.09)
        # Soft kick/hat pulse on combat & boss loops
        perc = 0.0
        if not is_calm:
            if step % 2 == 0 and lt < 0.09:
                perc += math.sin(2.0 * math.pi * (120.0 - 900.0 * lt) * lt) * math.exp(-lt * 28.0) * (0.34 if is_boss else 0.22)
            elif step % 2 == 1 and lt < 0.035:
                perc += (rng.random() * 2.0 - 1.0) * math.exp(-lt * 75.0) * (0.11 if is_boss else 0.06)
        out[i] = max(-1.0, min(1.0, (bass + arp + perc) * 0.78))
    return _make_sound(out, drive=1.25 if is_boss else 1.08)


class AudioBank:
    """Gracefully manages procedural stereo SFX & adaptive biome music even without an audio device."""

    def __init__(self) -> None:
        self.enabled = False
        self.muted = False
        self.master_volume: float = 0.85
        self.sfx_volume: float = 0.90
        self.music_volume: float = 0.55
        self.sounds: dict[str, pygame.mixer.Sound | list[pygame.mixer.Sound]] = {}
        self.music_tracks: dict[str, pygame.mixer.Sound] = {}
        self.music_channel: pygame.mixer.Channel | None = None
        self.music_xfade_channel: pygame.mixer.Channel | None = None
        self._active_track: str = ""
        self._next_track: str = ""
        self._xfade: float = 1.0
        self._music_duck: float = 1.0
        self._rng = random.Random(42)
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(16)
            pygame.mixer.set_reserved(2)  # Reserve ch 0 & 1 for adaptive music crossfades!
            self.sounds = {
                "pistol": _make_variants(_synth_pistol, 3),
                "shotgun": _make_variants(_synth_shotgun, 3),
                "rifle": _make_variants(_synth_rifle, 4),
                "reload": _synth_reload(),
                "hit": _make_variants(_synth_hit, 3),
                "armor": _synth_armor(),
                "groan": _make_variants(_synth_groan, 3),
                "gator": _synth_gator(),
                "explosion": _synth_explosion(),
                "bounce": _synth_bounce(),
                "dash": _synth_dash(),
                "pickup": _synth_pickup(),
                "wave_clear": _synth_wave_clear(),
                "hurt": _synth_hurt(),
                "game_over": _synth_game_over(),
                "stomp": _synth_stomp(),
                "ui": _synth_ui_tick(),
                "splash": _synth_splash(),
                "wade": _synth_wade(),
                "zap": _synth_zap(),
                "bat_swing": _synth_bat_swing(),
                "bat_hit": _synth_bat_hit(),
                "spit": _synth_spit(),
                "stun": _synth_stun(),
                "combo": _synth_combo(),
                "alarm": _synth_alarm(),
                "steam": _synth_steam(),
                "klaxon": _synth_klaxon(),
                "wind": _synth_wind(),
                "cannon": _synth_cannon(),
                "train_bell": _synth_train_bell(),
                "train_pass": _synth_train_pass(),
                "bark": _make_variants(_synth_bark, 3),
                "hiss": _synth_hiss(),
                "boss_horn": _synth_boss_horn(),
                "boss_phase2": _synth_boss_phase2(),
                "laser_charge": _synth_laser_charge(),
                "whistle": _synth_whistle(),
                "dive_splash": _synth_dive_splash(),
                "train_brake": _synth_train_brake(),
                "glass_shatter": _synth_glass_shatter(),
                "door_slide": _synth_door_slide(),
                "smg": _synth_extra_weapon_sfx("smg"),
                "revolver": _synth_extra_weapon_sfx("revolver"),
                "double_barrel": _synth_extra_weapon_sfx("double_barrel"),
                "crossbow": _synth_extra_weapon_sfx("crossbow"),
                "flamethrower": _synth_extra_weapon_sfx("flamethrower"),
                "minigun": _synth_extra_weapon_sfx("minigun"),
                "railgun": _synth_extra_weapon_sfx("railgun"),
                "arc_gun": _synth_extra_weapon_sfx("arc_gun"),
                "ui_hover": _synth_ui_cue("hover"),
                "ui_buy": _synth_ui_cue("buy"),
                "ui_deny": _synth_ui_cue("deny"),
                "level_up": _synth_ui_cue("level_up"),
                "heartbeat": _synth_ui_cue("heartbeat"),
                "pulse": _synth_pulse_loop(),
            }
            self.music_tracks = {tid: _synth_music_loop(tid) for tid in _BIOME_MUSIC_SPECS}
            self.enabled = True
        except Exception:
            self.enabled = False

    def play(self, name: str, volume: float = 1.0) -> None:
        if not self.enabled or self.muted:
            return
        entry = self.sounds.get(name)
        if entry is None:
            return
        snd = self._rng.choice(entry) if isinstance(entry, list) else entry
        try:
            eff = max(0.0, min(1.0, volume * self.master_volume * self.sfx_volume))
            ch = pygame.mixer.find_channel(True)
            if ch is not None:
                ch.set_volume(eff, eff)
                ch.play(snd)
            else:
                snd.set_volume(eff)
                snd.play()
        except Exception:
            pass

    def play_at(self, name: str, world_x: float, cam_x: float, view_w: float = 480.0, volume: float = 1.0) -> None:
        """Plays SFX with true stereo left/right panning and distance attenuation."""
        if not self.enabled or self.muted:
            return
        entry = self.sounds.get(name)
        if entry is None:
            return
        snd = self._rng.choice(entry) if isinstance(entry, list) else entry
        try:
            rel = (world_x - (cam_x + view_w * 0.5)) / max(1.0, view_w * 0.55)
            pan = max(-1.0, min(1.0, rel))
            dist_att = max(0.28, 1.0 - max(0.0, abs(rel) - 0.65) * 0.65)
            eff = max(0.0, min(1.0, volume * dist_att * self.master_volume * self.sfx_volume))
            # Constant-power stereo pan curve
            angle = (pan + 1.0) * (math.pi * 0.25)
            lv = eff * math.cos(angle) * 1.15
            rv = eff * math.sin(angle) * 1.15
            ch = pygame.mixer.find_channel(True)
            if ch is not None:
                ch.set_volume(min(1.0, lv), min(1.0, rv))
                ch.play(snd)
            else:
                snd.set_volume(eff)
                snd.play()
        except Exception:
            pass

    def update_music(self, biome_id: str, *, is_boss: bool = False, is_calm: bool = False, dt: float = 0.016) -> None:
        """Smoothly crossfades adaptive music between calm, biome combat, and boss intensity."""
        if not self.enabled or self.muted or not self.music_tracks:
            return
        target = "boss" if is_boss else ("calm" if is_calm else (biome_id if biome_id in self.music_tracks else "city"))
        try:
            if self.music_channel is None:
                self.music_channel = pygame.mixer.Channel(0)
            if self.music_xfade_channel is None:
                self.music_xfade_channel = pygame.mixer.Channel(1)
            base_v = 0.34 * self.master_volume * self.music_volume * self._music_duck
            if target != self._active_track:
                if not self._active_track:
                    self._active_track = target
                    self.music_channel.play(self.music_tracks[target], loops=-1)
                    self.music_channel.set_volume(base_v, base_v)
                    self._xfade = 1.0
                else:
                    # Swap channels cleanly and begin crossfade
                    self.music_channel, self.music_xfade_channel = self.music_xfade_channel, self.music_channel
                    self._active_track = target
                    self.music_channel.play(self.music_tracks[target], loops=-1)
                    self._xfade = 0.0
            if self._xfade < 1.0:
                self._xfade = min(1.0, self._xfade + dt * 1.15)
                self.music_channel.set_volume(base_v * self._xfade, base_v * self._xfade)
                self.music_xfade_channel.set_volume(base_v * (1.0 - self._xfade), base_v * (1.0 - self._xfade))
                if self._xfade >= 1.0:
                    self.music_xfade_channel.stop()
            else:
                self.music_channel.set_volume(base_v, base_v)
        except Exception:
            pass

    def start_ambient(self) -> None:
        if not self.enabled or self.muted:
            return
        self.update_music(self._active_track or "calm", is_calm=True, dt=0.0)

    def stop_ambient(self) -> None:
        for ch in (self.music_channel, self.music_xfade_channel):
            if ch is not None:
                try:
                    ch.stop()
                except Exception:
                    pass
        self._active_track = ""

    def set_ambient_volume(self, volume: float) -> None:
        """Smoothly adjusts ambient music ducking factor (used during boss intros)."""
        self._music_duck = max(0.0, min(1.0, volume / 0.34 if volume > 0 else 0.0))
        if not self.enabled or self.muted or self.music_channel is None:
            return
        try:
            eff = max(0.0, min(1.0, volume * self.master_volume * self.music_volume))
            self.music_channel.set_volume(eff, eff)
        except Exception:
            pass

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        if self.muted:
            self.stop_ambient()
        else:
            self.start_ambient()
        return self.muted

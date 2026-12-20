"""Perk pool manager, rarity drafting, reroll/banish, synergy tags, and XP level-up curve."""

from __future__ import annotations

from dataclasses import dataclass, field
import random

from data_tables import PERKS, PERK_BY_ID, PerkSpec, RARITY_WEIGHTS


@dataclass
class PerkModifiers:
    """Aggregated stat modifiers derived from all perks picked in the current run."""
    max_hp_bonus: int = 0
    speed_mult: float = 1.0
    reload_mult: float = 1.0
    max_grenades_bonus: int = 0
    damage_mult: float = 1.0
    crit_chance: float = 0.05
    crit_mult: float = 1.85
    fire_rate_mult: float = 1.0
    pierce: int = 0
    knockback_mult: float = 1.0
    melee_mult: float = 1.0
    boss_mult: float = 1.0
    exec_mult: float = 0.0
    armor: int = 0
    leech_kills: int = 0
    thorns: float = 0.0
    iframe_bonus: float = 0.0
    hazard_resist: float = 0.0
    revives: int = 0
    dash_cd_mult: float = 1.0
    flame_dash: bool = False
    dash_reload: bool = False
    dash_iframe: float = 0.0
    blast_mult: float = 1.0
    blast_dmg_mult: float = 1.0
    pyro_boom: bool = False
    cluster_nade: int = 0
    barrel_bonus: int = 0
    burn_chance: float = 0.0
    freeze_chance: float = 0.0
    poison_chance: float = 0.0
    shock_chance: float = 0.0
    crit_chain: bool = False
    wet_shock: bool = False
    shatter_mult: float = 0.0
    plague_spread: bool = False
    magnet_mult: float = 1.0
    cash_mult: float = 1.0
    xp_mult: float = 1.0
    luck_mult: float = 1.0
    turret_charges: int = 0
    mine_charges: int = 0
    tags: dict[str, int] = field(default_factory=dict)


class PerkManager:
    """Manages the 42+ perk pool, rerolls, banishes, synergies, and mid-wave XP level-ups."""

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.stacks: dict[str, int] = {}
        self.banished: set[str] = set()
        self.rerolls_left: int = 3
        self.mods = PerkModifiers()
        self.xp: float = 0.0
        self.xp_next: float = 120.0
        self.level: int = 1
        self.cash: int = 0
        self.total_perks: int = 0

    def reset(self, start_cash: int = 0) -> None:
        self.stacks.clear()
        self.banished.clear()
        self.rerolls_left = 3
        self.mods = PerkModifiers()
        self.xp = 0.0
        self.xp_next = 120.0
        self.level = 1
        self.cash = start_cash
        self.total_perks = 0

    def add_xp(self, amount: float) -> bool:
        """Adds XP scaled by xp_mult; returns True on level-up."""
        self.xp += amount * self.mods.xp_mult
        if self.xp >= self.xp_next:
            self.xp -= self.xp_next
            self.level += 1
            self.xp_next = round(self.xp_next * 1.32 + 40.0)
            # Small immediate trickle buff on level-up so progress feels constant mid-wave
            self.mods.damage_mult += 0.04
            self.mods.fire_rate_mult += 0.02
            return True
        return False

    def draft(self, count: int = 3) -> list[PerkSpec]:
        """Samples `count` distinct perks weighted by rarity and unmaxed stack limits."""
        pool: list[PerkSpec] = []
        weights: list[float] = []
        for p in PERKS:
            if p.id in self.banished:
                continue
            cur = self.stacks.get(p.id, 0)
            if cur >= p.max_stacks:
                continue
            w = RARITY_WEIGHTS.get(p.rarity, 1.0)
            # Gently favor tags the player is already building for satisfying synergies!
            if any(self.mods.tags.get(t, 0) > 0 for t in p.tags):
                w *= 1.25
            pool.append(p)
            weights.append(w)

        chosen: list[PerkSpec] = []
        temp_pool = list(pool)
        temp_w = list(weights)
        while len(chosen) < count and temp_pool:
            pick = self.rng.choices(temp_pool, weights=temp_w, k=1)[0]
            idx = temp_pool.index(pick)
            chosen.append(pick)
            temp_pool.pop(idx)
            temp_w.pop(idx)
        return chosen

    def reroll(self, count: int = 3) -> list[PerkSpec] | None:
        if self.rerolls_left <= 0:
            return None
        self.rerolls_left -= 1
        return self.draft(count)

    def banish(self, perk_id: str) -> None:
        if perk_id in PERK_BY_ID:
            self.banished.add(perk_id)

    def apply(self, perk: PerkSpec) -> None:
        """Applies a perk stack and updates aggregated modifiers & synergy tags."""
        self.stacks[perk.id] = self.stacks.get(perk.id, 0) + 1
        self.total_perks += 1
        for tag in perk.tags:
            self.mods.tags[tag] = self.mods.tags.get(tag, 0) + 1

        k, v = perk.stat_key, perk.stat_val
        m = self.mods
        if k == "max_hp":
            m.max_hp_bonus += int(v)
        elif k == "speed_mult":
            m.speed_mult += v
        elif k == "reload_mult":
            m.reload_mult += v
        elif k == "max_grenades":
            m.max_grenades_bonus += int(v)
        elif k == "damage_mult":
            m.damage_mult += v
        elif k == "crit_chance":
            m.crit_chance = min(0.85, m.crit_chance + v)
        elif k == "crit_mult":
            m.crit_mult += v
        elif k == "fire_rate_mult":
            m.fire_rate_mult += v
        elif k == "pierce":
            m.pierce += int(v)
        elif k == "knockback_mult":
            m.knockback_mult += v
        elif k == "melee_mult":
            m.melee_mult += v
        elif k == "boss_mult":
            m.boss_mult += v
        elif k == "exec_mult":
            m.exec_mult += v
        elif k == "armor":
            m.armor += int(v)
        elif k == "leech_kills":
            m.leech_kills += int(v)
        elif k == "thorns":
            m.thorns += v
        elif k == "iframe_bonus":
            m.iframe_bonus += v
        elif k == "hazard_resist":
            m.hazard_resist = min(0.85, m.hazard_resist + v)
        elif k == "revives":
            m.revives += int(v)
        elif k == "dash_cd_mult":
            m.dash_cd_mult = max(0.35, m.dash_cd_mult * (1.0 - v))
        elif k == "flame_dash":
            m.flame_dash = True
        elif k == "dash_reload":
            m.dash_reload = True
        elif k == "dash_iframe":
            m.dash_iframe += v
        elif k == "blast_mult":
            m.blast_mult += v
        elif k == "blast_dmg_mult":
            m.blast_dmg_mult += v
        elif k == "pyro_boom":
            m.pyro_boom = True
        elif k == "cluster_nade":
            m.cluster_nade += int(v)
        elif k == "barrel_bonus":
            m.barrel_bonus += int(v)
        elif k == "burn_chance":
            m.burn_chance = min(1.0, m.burn_chance + v)
        elif k == "freeze_chance":
            m.freeze_chance = min(1.0, m.freeze_chance + v)
        elif k == "poison_chance":
            m.poison_chance = min(1.0, m.poison_chance + v)
        elif k == "shock_chance":
            m.shock_chance = min(1.0, m.shock_chance + v)
        elif k == "crit_chain":
            m.crit_chain = True
        elif k == "wet_shock":
            m.wet_shock = True
        elif k == "shatter_mult":
            m.shatter_mult += v
        elif k == "plague_spread":
            m.plague_spread = True
        elif k == "magnet_mult":
            m.magnet_mult += v
        elif k == "cash_mult":
            m.cash_mult += v
        elif k == "xp_mult":
            m.xp_mult += v
        elif k == "luck_mult":
            m.luck_mult += v
        elif k == "turret_charge":
            m.turret_charges += int(v)
        elif k == "mine_charge":
            m.mine_charges += int(v)

    def active_synergies(self) -> list[str]:
        """Returns readable labels of synergy combos currently unlocked."""
        t = self.mods.tags
        syn: list[str] = []
        if t.get("FIRE", 0) >= 2 and t.get("EXPLOSIVE", 0) >= 1:
            syn.append("INFERNO BLAST")
        if t.get("CRIT", 0) >= 2 and t.get("SHOCK", 0) >= 1:
            syn.append("ARC CRIT")
        if t.get("FROST", 0) >= 2:
            syn.append("CRYO SHATTER")
        if t.get("TOXIC", 0) >= 2:
            syn.append("PLAGUE SPREAD")
        if t.get("SPEED", 0) >= 3:
            syn.append("BLITZ")
        return syn

    def would_unlock_synergy(self, perk: PerkSpec) -> str | None:
        """Returns the synergy name unlocked if `perk` is picked, else None."""
        before = set(self.active_synergies())
        t = dict(self.mods.tags)
        for tag in perk.tags:
            t[tag] = t.get(tag, 0) + 1
        after: list[str] = []
        if t.get("FIRE", 0) >= 2 and t.get("EXPLOSIVE", 0) >= 1:
            after.append("INFERNO BLAST")
        if t.get("CRIT", 0) >= 2 and t.get("SHOCK", 0) >= 1:
            after.append("ARC CRIT")
        if t.get("FROST", 0) >= 2:
            after.append("CRYO SHATTER")
        if t.get("TOXIC", 0) >= 2:
            after.append("PLAGUE SPREAD")
        if t.get("SPEED", 0) >= 3:
            after.append("BLITZ")
        for s in after:
            if s not in before:
                return s
        return None

from functools import cached_property, lru_cache
from typing import Optional

from data_model import CombatSkill, Hero

from .game_data import GameCatalog, get_game_catalog

# Shows how buffs/debuffs should be sorted.
# Eg: for a buff if dmg1 > dmg2 then dmg1 is better, but for debuff the other way.
STAT_DESIRABILITY: dict[str, int] = {
    "DMG": +1,
    "SPD": +1,
    "ACC": +1,
    "CRIT": +1,
    "PROT": +1,
    "DODGE": +1,
    "BLIGHT_RESIST": +1,
    "BLEED_RESIST": +1,
    "HEAL_RECEIVED": +1,
    "STRESS": -1,
    "STRESS_RECEIVED": -1,
    "DMG_TAKEN": -1,
    "HEALING_SKILLS": +1,
    "TORCH": +1,
    "BLIGHT_CHANCE": +1,
    "DEBUFF_RESIST": +1,
    "MOVE_RESIST": +1,
}

# Torch is not a hero-specific buff, like stress heal.
EXCLUDED_BUFF_TYPES: frozenset[str] = frozenset({
    "OTHER",
    "STRESS_HEAL",
    "CURE_BLIGHT_BLEED",
    "TORCH",
    "HEAL",
    "RIPOSTE",
    "RIPOSTE_CRIT",
    "RIPOSTE_DMG",
})

EXCLUDED_DEBUFF_TYPES: frozenset[str] = frozenset({
    "OTHER",
    "TORCH",
    "RIPOSTE_DMG",
})


def calculate_max_self_heal(skill: CombatSkill, hero: Hero) -> float:
    max_hp = float(hero.base_stats_lvl6.HP)
    self_heals = [
        h.calc_expected_heal(max_hp)
        for h in skill.heal
        if h.can_target_self or h.target == "self"
    ]
    buff_self_heals = [
        ((b.val_lvl5 / 100.0) * max_hp if b.value_type == "percent" else b.val_lvl5)
        * (b.duration or 1)
        for b in skill.buffs
        if b.stat == "HEAL" and b.target == "self" and b.val_lvl5 is not None
    ]
    all_self_heals = self_heals + buff_self_heals
    return max(all_self_heals, default=0.0)


def calculate_max_dps(skill: CombatSkill, hero: Hero) -> float:
    return skill.raw_expected_damage(hero)


class StatBounds:
    """Global normalization bounds and canonical buff/debuff stat lists."""

    def __init__(self, catalog: Optional[GameCatalog] = None) -> None:
        self._catalog = catalog if catalog is not None else get_game_catalog()

    @cached_property
    def max_skill_dps(self) -> float:
        """Maximum single-skill raw expected damage across all heroes."""
        return max(
            (calculate_max_dps(skill, hero) for hero, skill in self._catalog.all_combat_skill_pairs()),
            default=0.0,
        )

    @cached_property
    def max_skill_bleed(self) -> float:
        return max(
            (skill.bleed_dmg() for skill in self._catalog.all_combat_skills()),
            default=0.0,
        )

    @cached_property
    def max_skill_blight(self) -> float:
        return max(
            (skill.blight_dmg() for skill in self._catalog.all_combat_skills()),
            default=0.0,
        )

    @cached_property
    def max_skill_self_heal(self) -> float:
        """Maximum single-skill self healing output across all heroes."""
        return max(
            (calculate_max_self_heal(skill, hero) for hero, skill in self._catalog.all_combat_skill_pairs()),
            default=0.0,
        )

    @cached_property
    def max_skill_heal(self) -> float:
        return max(
            (skill.healing_value(h) for h, skill in self._catalog.all_combat_skill_pairs()),
            default=0.0,
        )

    @cached_property
    def max_skill_stun(self) -> int:
        """The biggest number of stuns of a skill."""
        return max(
            (skill.number_of_stuns() for skill in self._catalog.all_combat_skills()),
            default=0,
        )

    @cached_property
    def max_skill_backline_dmg(self) -> float:
        return max(
            (
                skill.raw_expected_damage(hero)
                for hero, skill in self._catalog.all_combat_skill_pairs()
                if skill.has_backline_reach()
            ),
            default=0.0,
        )

    @cached_property
    def all_buff_types(self) -> tuple[str, ...]:
        types = {
            buff.stat
            for skill in self._catalog.all_combat_skills()
            if skill.is_buff()
            for buff in skill.buffs
            if buff.stat not in EXCLUDED_BUFF_TYPES and buff.val_lvl5 is not None
        }
        return tuple(sorted(types))

    @cached_property
    def all_debuff_types(self) -> tuple[str, ...]:
        types = {
            debuff.stat
            for skill in self._catalog.all_combat_skills()
            if skill.is_debuff()
            for debuff in skill.debuffs
            if debuff.is_target_enemy()
        }
        types -= EXCLUDED_DEBUFF_TYPES
        return tuple(sorted(types))

    @cached_property
    def max_values_for_buffs(self) -> dict[str, float]:
        max_vals: dict[str, float] = {}
        for skill in self._catalog.all_combat_skills():
            if not skill.is_buff():
                continue
            for stat, val in skill.buffs_formated():
                if stat in EXCLUDED_BUFF_TYPES:
                    continue
                if (
                    stat in max_vals
                    and val * STAT_DESIRABILITY.get(stat, 1)
                    > max_vals[stat] * STAT_DESIRABILITY.get(stat, 1)
                ) or stat not in max_vals:
                    max_vals[stat] = val
        return max_vals

    @cached_property
    def max_values_for_debuffs(self) -> dict[str, float]:
        max_vals: dict[str, float] = {}
        for skill in self._catalog.all_combat_skills():
            for stat, val in skill.debuffs_formated():
                if stat in EXCLUDED_DEBUFF_TYPES:
                    continue
                if (
                    stat in max_vals
                    and -val * STAT_DESIRABILITY[stat]
                    > STAT_DESIRABILITY[stat] * -max_vals[stat]
                ) or stat not in max_vals:
                    max_vals[stat] = val
        return max_vals


@lru_cache(maxsize=1)
def get_stat_bounds() -> StatBounds:
    """Returns the process-wide cached StatBounds built from the default GameCatalog."""
    return StatBounds(get_game_catalog())

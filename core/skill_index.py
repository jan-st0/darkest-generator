from functools import cached_property, lru_cache
from typing import Optional

from data_model import CombatSkill, Hero

from .game_data import GameCatalog, get_game_catalog


def _skill_self_heal_value(skill: CombatSkill, hero: Hero) -> float:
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
    return max(self_heals + buff_self_heals, default=0.0)


class SkillIndex:
    """Precomputed skill synergy sets and complement relationships."""

    def __init__(self, catalog: Optional[GameCatalog] = None) -> None:
        self._catalog = catalog if catalog is not None else get_game_catalog()
        self._init_skill_complements()

    @cached_property
    def self_heal_skills(self) -> tuple[tuple[CombatSkill, Hero], ...]:
        """Self-healing skills sorted by maximum lvl 5 output (descending)."""
        unsorted_skills = tuple(
            (skill, hero)
            for hero, skill in self._catalog.all_combat_skill_pairs()
            if skill.is_self_heal()
        )
        return tuple(
            sorted(
                unsorted_skills,
                key=lambda pair: _skill_self_heal_value(pair[0], pair[1]),
                reverse=True,
            )
        )

    @cached_property
    def vs_marked_skills(self) -> set[CombatSkill]:
        return {
            skill
            for skill in self._catalog.all_combat_skills()
            if skill.has_vs_marked_bonus()
        }

    @cached_property
    def mark_skills(self) -> set[CombatSkill]:
        return {
            skill
            for skill in self._catalog.all_combat_skills()
            if skill.applies_mark()
        }

    @cached_property
    def vs_stunned_skills(self) -> set[CombatSkill]:
        return {
            skill
            for skill in self._catalog.all_combat_skills()
            if skill.has_vs_stunned_bonus()
        }

    @cached_property
    def stun_skills(self) -> set[CombatSkill]:
        return {
            skill
            for skill in self._catalog.all_combat_skills()
            if skill.applies_stun()
        }

    def _init_skill_complements(self) -> None:
        """Populates coupled_skills on mark/stun skills with their complement skills."""
        vs_marked = self.vs_marked_skills
        vs_stunned = self.vs_stunned_skills

        for skill in self._catalog.all_combat_skills():
            complements: list[CombatSkill] = []
            if skill.applies_mark():
                complements.extend(vs_marked)
            if skill.applies_stun():
                complements.extend(vs_stunned)

            if complements:
                seen: set[int] = set()
                deduped: list[CombatSkill] = []
                for comp in complements:
                    if id(comp) not in seen:
                        seen.add(id(comp))
                        deduped.append(comp)
                skill.coupled_skills = tuple(deduped)
            else:
                skill.coupled_skills = ()

    @cached_property
    def mark_or_stun_skills(self) -> tuple[CombatSkill, ...]:
        """Skills that apply mark or stun with their coupled complements populated."""
        return tuple(
            skill
            for skill in self._catalog.all_combat_skills()
            if skill.applies_mark_or_stun()
        )


@lru_cache(maxsize=1)
def get_skill_index() -> SkillIndex:
    """Returns the process-wide cached SkillIndex built from the default GameCatalog."""
    return SkillIndex(get_game_catalog())

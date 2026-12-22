from functools import cached_property, lru_cache
from typing import Optional

import numpy as np

from core.game_data import GameCatalog, get_game_catalog
from core.stat_bounds import StatBounds, get_stat_bounds
from core.types import FloatVector
from data_model import CombatSkill


class SkillVectorizer:
    """Converts combat skill buff and debuff effects into normalized NumPy vectors."""

    def __init__(
        self,
        catalog: Optional[GameCatalog] = None,
        stat_bounds: Optional[StatBounds] = None,
    ) -> None:
        self._catalog = catalog if catalog is not None else get_game_catalog()
        self._bounds = stat_bounds if stat_bounds is not None else get_stat_bounds()

    def _vectorize_effects(
        self,
        is_applicable: str,
        effects_attr: str,
        stat_types: tuple[str, ...],
        max_map: dict[str, float],
    ) -> dict[CombatSkill, FloatVector]:
        if not stat_types:
            return {}

        inv_max = np.array(
            [1.0 / max_map[stat] if max_map.get(stat, 0.0) != 0 else 0.0 for stat in stat_types],
            dtype=np.float64,
        )
        stat_indices = {stat: i for i, stat in enumerate(stat_types)}
        num_stats = len(stat_types)

        result: dict[CombatSkill, FloatVector] = {}
        for skill in self._catalog.all_combat_skills():
            if not getattr(skill, is_applicable)():
                continue

            vec = np.zeros(num_stats, dtype=np.float64)
            for eff in getattr(skill, effects_attr):
                if eff.stat in stat_indices and eff.val_lvl5 is not None:
                    vec[stat_indices[eff.stat]] = eff.max_val

            result[skill] = vec * inv_max

        return result

    @cached_property
    def skills_buff_values(self) -> dict[CombatSkill, FloatVector]:
        stat_types = self._bounds.all_buff_types
        if not stat_types:
            return {}

        max_map = self._bounds.max_values_for_buffs
        inv_max = np.array(
            [1.0 / max_map[stat] if max_map.get(stat, 0.0) != 0 else 0.0 for stat in stat_types],
            dtype=np.float64,
        )
        stat_indices = {stat: i for i, stat in enumerate(stat_types)}
        num_stats = len(stat_types)

        result: dict[CombatSkill, FloatVector] = {}
        for skill in self._catalog.all_combat_skills():
            if not skill.is_buff():
                continue

            vec = np.zeros(num_stats, dtype=np.float64)
            for b in skill.buffs:
                if b.stat in stat_indices and b.val_lvl5 is not None:
                    vec[stat_indices[b.stat]] += b.max_val

            # Negative values for self/friendly debuffs (e.g. Revenge -10 DODGE)
            for d in skill.debuffs:
                if d.is_target_team() and d.stat in stat_indices and d.val_lvl5 is not None:
                    vec[stat_indices[d.stat]] += d.max_val

            result[skill] = vec * inv_max

        return result

    @cached_property
    def skills_debuff_values(self) -> dict[CombatSkill, FloatVector]:
        return self._vectorize_effects(
            is_applicable="is_debuff",
            effects_attr="debuffs",
            stat_types=self._bounds.all_debuff_types,
            max_map=self._bounds.max_values_for_debuffs,
        )


@lru_cache(maxsize=1)
def get_skill_vectorizer() -> SkillVectorizer:
    """Returns the process-wide cached SkillVectorizer built from default catalog and bounds."""
    return SkillVectorizer(get_game_catalog(), get_stat_bounds())

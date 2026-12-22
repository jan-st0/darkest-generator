from collections.abc import Iterator
from functools import cached_property, lru_cache
from itertools import chain, product
from pathlib import Path
from typing import Optional

from data_model import CombatSkill, Hero, Metadata, Trinket, TrinketSet

from .io import GameDataHandler
from .paths import FilePaths
from .yaml_parser import parse_raw_game_data


class GameCatalog:
    """Read-only, immutable catalog of Darkest Dungeon heroes, skills, and trinkets."""

    def __init__(self, file_path: Optional[Path | str] = None) -> None:
        target_path: Path = (
            FilePaths.GAME_INFO_SOURCE.value
            if file_path is None
            else Path(file_path)
        )
        handler = GameDataHandler(target_path)
        metadata, heroes, trinkets, trinket_sets = parse_raw_game_data(handler.raw_data)
        self._metadata = metadata
        self._heroes = heroes
        self._trinkets = trinkets
        self._trinket_sets = trinket_sets

    @property
    def metadata(self) -> Metadata:
        return self._metadata

    @property
    def heroes(self) -> tuple[Hero, ...]:
        return self._heroes

    @property
    def trinkets(self) -> tuple[Trinket, ...]:
        return self._trinkets

    @property
    def trinket_sets(self) -> tuple[TrinketSet, ...]:
        return self._trinket_sets

    def all_combat_skills(self) -> Iterator[CombatSkill]:
        """Returns an iterator over all combat skills."""
        return chain.from_iterable(hero.combat_skills for hero in self._heroes)

    def all_combat_skill_pairs(self) -> Iterator[tuple[Hero, CombatSkill]]:
        """Returns an iterator of (hero, skill) pairs for all combat skills."""
        return chain.from_iterable(
            product((hero,), hero.combat_skills) for hero in self._heroes
        )

    @cached_property
    def heroes_by_name(self) -> dict[str, Hero]:
        return {h.class_name: h for h in self._heroes}

    @cached_property
    def skills_by_name(self) -> dict[str, CombatSkill]:
        return {s.name: s for h in self._heroes for s in h.combat_skills}

    @cached_property
    def trinkets_by_name(self) -> dict[str, Trinket]:
        return {t.name: t for t in self._trinkets}


@lru_cache(maxsize=1)
def get_game_catalog() -> GameCatalog:
    """Returns the process-wide cached GameCatalog loaded from the default YAML file."""
    return GameCatalog()

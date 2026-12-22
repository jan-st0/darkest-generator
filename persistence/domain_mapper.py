from data_model import (
    DomainConversionError,
    HeroBuild,
    HeroBuildRequest,
    Party,
    PartyRequest,
)
from core.game_data import GameCatalog, get_game_catalog


class PartyDomainMapper:
    def __init__(self, catalog: GameCatalog | None = None):
        self.catalog = catalog if catalog is not None else get_game_catalog()

    def to_hero_domain(self, req: HeroBuildRequest, rank: int) -> HeroBuild:
        if req.name not in self.catalog.heroes_by_name:
            raise DomainConversionError(f"Unknown hero '{req.name}' at rank {rank}")

        missing_skills = [s for s in req.skills if s not in self.catalog.skills_by_name]
        if missing_skills:
            raise DomainConversionError(
                f"Hero '{req.name}' has unknown skills: {missing_skills}"
            )

        missing_trinkets = [
            t for t in req.trinkets if t not in self.catalog.trinkets_by_name
        ]
        if missing_trinkets:
            raise DomainConversionError(
                f"Hero '{req.name}' has unknown trinkets: {missing_trinkets}"
            )

        hero = self.catalog.heroes_by_name[req.name]
        skill_tuple = tuple(self.catalog.skills_by_name[s] for s in req.skills)
        trinket_tuple = tuple(self.catalog.trinkets_by_name[t] for t in req.trinkets)

        return HeroBuild(hero, rank, skill_tuple, trinket_tuple)

    def to_party_domain(self, req: PartyRequest) -> Party:
        members = tuple(
            self.to_hero_domain(hero_build, 4 - idx)
            for idx, hero_build in enumerate(req.members)
        )
        return Party(members)

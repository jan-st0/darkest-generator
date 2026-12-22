from typing import Protocol

import pandas as pd

from data_model import (
    ComparisonRequest,
)
from core.io import append_to_party_comp, read_party_comp
from core.paths import FilePaths
from core.game_data import GameCatalog, get_game_catalog

from .domain_mapper import PartyDomainMapper


class PartyDB(Protocol):
    def save_comparison(self, comp: ComparisonRequest) -> None: ...
    # TODO: Can change all records into a generator
    def load_all_records(self) -> list[ComparisonRequest]: ...
    def load_unique_records(self) -> list[ComparisonRequest]: ...
    def to_pandas(self) -> pd.DataFrame: ...


class JsonlDB:
    def __init__(self, catalog: GameCatalog | None = None):
        self.catalog = catalog if catalog is not None else get_game_catalog()
        self.mapper = PartyDomainMapper(self.catalog)

    def save_comparison(self, comp: ComparisonRequest) -> None:
        # Validate both parties before appending (raises DomainConversionError on invalid input)
        self.mapper.to_party_domain(comp.party_1)
        self.mapper.to_party_domain(comp.party_2)
        with append_to_party_comp() as f:
            f.write(comp.model_dump_json() + "\n")

    def load_all_records(self) -> list[ComparisonRequest]:
        return [
            ComparisonRequest.model_validate_json(line) for line in read_party_comp()
        ]
    
    def load_unique_records(self) -> list[ComparisonRequest]:
        return [
            ComparisonRequest.model_validate_json(req)
            for req in dict.fromkeys(read_party_comp()) # preserves order of teams
        ]

        

    def to_pandas(self) -> pd.DataFrame:
        return pd.read_json(FilePaths.PARTY_COMPARISON_JSONL.value, lines=True)

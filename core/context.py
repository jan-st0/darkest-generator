from pydantic import BaseModel

from persistence import DVectorManager, PartyDomainMapper

from .game_data import GameCatalog, get_game_catalog
from .io import load_train_conf


class ModelConf(BaseModel):
    max_iterations: int = 10
    c_regularization: float = 1.0
    test_split: float


class GameContext:
    def __init__(self, catalog: GameCatalog | None = None) -> None:
        self.catalog = catalog if catalog is not None else get_game_catalog()
        self.mapper = PartyDomainMapper(self.catalog)
        self.dvec = DVectorManager()
        self.train_conf = load_train_conf()

    def model_conf(self) -> ModelConf:
        return ModelConf.model_validate(self.train_conf)

from pathlib import Path
from typing import Optional, TYPE_CHECKING

import numpy as np
import numpy.typing as npt

from core.io import load_desire_vectors
from core.paths import FilePaths

if TYPE_CHECKING:
    from core.game_data import GameCatalog
    from core.stat_bounds import StatBounds

type d_vec_type = dict[str, npt.NDArray[np.float64]]

REQUIRED_YAML_KEYS: tuple[str, ...] = (
    "buff_stat_order",
    "debuff_stat_order",
    "debuff_weights",
    "hero_stat_desires",
    "hero_extended_desires",
)


class DVectorManager:
    """Loads and validates hero desire and enemy debuff weight vectors from YAML."""

    _desire_vectors: d_vec_type
    _debuff_vector: npt.NDArray[np.float64]
    _extended_desires: dict[str, dict[str, float]]

    def __init__(
        self,
        path: Optional[Path | str] = None,
        catalog: Optional["GameCatalog"] = None,
        stat_bounds: Optional["StatBounds"] = None,
    ) -> None:
        target_path = Path(path) if path is not None else FilePaths.HERO_D_VECTORS.value
        raw_data = load_desire_vectors(target_path)

        missing_keys = [key for key in REQUIRED_YAML_KEYS if key not in raw_data]
        if missing_keys:
            raise ValueError(
                f"Desire vector file {target_path} is missing required keys: {missing_keys}"
            )

        buff_order: tuple[str, ...] = (
            stat_bounds.all_buff_types
            if stat_bounds is not None
            else tuple(raw_data["buff_stat_order"])
        )
        debuff_order: tuple[str, ...] = (
            stat_bounds.all_debuff_types
            if stat_bounds is not None
            else tuple(raw_data["debuff_stat_order"])
        )

        debuff_weights: dict[str, float] = raw_data["debuff_weights"]
        missing_debuff_stats = [s for s in debuff_order if s not in debuff_weights]
        if missing_debuff_stats:
            raise ValueError(
                f"Missing debuff weights in {target_path}: {missing_debuff_stats}"
            )
        self._debuff_vector = np.array(
            [debuff_weights[stat] for stat in debuff_order], dtype=np.float64
        )

        hero_stat_desires: dict[str, dict[str, float]] = raw_data["hero_stat_desires"]
        hero_names = (
            [h.class_name for h in catalog.heroes]
            if catalog is not None
            else list(hero_stat_desires.keys())
        )
        desire_dict: d_vec_type = {}
        for hero_name in hero_names:
            if hero_name not in hero_stat_desires:
                raise ValueError(
                    f"Missing hero_stat_desires entry for '{hero_name}' in {target_path}"
                )
            stat_map = hero_stat_desires[hero_name]
            missing_stats = [s for s in buff_order if s not in stat_map]
            if missing_stats:
                raise ValueError(
                    f"Missing buff stats for '{hero_name}' in {target_path}: {missing_stats}"
                )
            desire_dict[hero_name] = np.array(
                [stat_map[stat] for stat in buff_order], dtype=np.float64
            )
        self._desire_vectors = desire_dict

        self._extended_desires = raw_data["hero_extended_desires"]

    @property
    def vec(self) -> d_vec_type:
        """Hero desire weight vectors matching the canonical buff stat ordering."""
        return self._desire_vectors

    @property
    def debuff(self) -> npt.NDArray[np.float64]:
        """Strategic enemy debuff weight vector matching canonical debuff ordering."""
        return self._debuff_vector

    @property
    def extended_desires(self) -> dict[str, dict[str, float]]:
        """Extended hero desire weights for trinket-exclusive stats."""
        return self._extended_desires

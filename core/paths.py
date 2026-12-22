from pathlib import Path
from enum import Enum


def find_project_root(marker: str = "pyproject.toml") -> Path:
    """Walk up from this file's directory to locate the repository root."""
    current = Path(__file__).resolve().parent
    for parent in [current, *current.parents]:
        if (parent / marker).exists():
            return parent
    return Path.cwd()


ROOT_DIR = find_project_root()


class FilePaths(Enum):
    GAME_INFO_SOURCE = ROOT_DIR / "data" / "darkest_dungeon_data-v4.yml"
    HERO_D_VECTORS = ROOT_DIR / "data" / "hero_desire_vectors.yml"
    PARTY_COMPARISON_JSONL = ROOT_DIR / "data" / "party_comparison.jsonl"
    RANKER_MODEL = ROOT_DIR / "models" / "ranker.pkl"
    YAML_TRAIN_CONF = ROOT_DIR / "config" / "train_config.yml"

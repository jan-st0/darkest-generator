import pickle
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, TextIO

import yaml

try:
    from yaml import CSafeLoader as SafeLoader
except ImportError:
    from yaml import SafeLoader  # type: ignore[assignment]

from .paths import FilePaths

type raw_data_type = dict[str, Any]


@contextmanager
def append_to_party_comp() -> Generator[TextIO]:
    with open(
        FilePaths.PARTY_COMPARISON_JSONL.value, encoding="utf-8", mode="a"
    ) as file:
        yield file


def read_party_comp() -> Generator[str]:
    with open(
        FilePaths.PARTY_COMPARISON_JSONL.value, mode="r", encoding="utf-8"
    ) as file:
        for line in file:
            yield line.strip()


def _load_simple_yml_no_fallback(file_path: Path | str) -> dict[str, Any]:
    with open(file_path, "r", encoding="utf-8") as file:
        yml: Any = yaml.load(file, Loader=SafeLoader)

    return yml if isinstance(yml, dict) else {}


def load_train_conf() -> dict[str, Any]:
    return _load_simple_yml_no_fallback(FilePaths.YAML_TRAIN_CONF.value)


def load_desire_vectors(
    file_path: Path | str = FilePaths.HERO_D_VECTORS.value,
) -> dict[str, Any]:
    target_path = Path(file_path)
    if not target_path.exists():
        raise FileNotFoundError(f"Desire vector file not found: {target_path}")
    try:
        return _load_simple_yml_no_fallback(target_path)
    except yaml.YAMLError as e:
        raise ValueError(f"Invalid YAML format in {target_path}: {e}")


def save_model(
    model: Any, file_path: Path | str = FilePaths.RANKER_MODEL.value
) -> Path:
    target_path = Path(file_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with open(target_path, "wb") as f:
        pickle.dump(model, f)
    return target_path


def load_model(file_path: Path | str = FilePaths.RANKER_MODEL.value) -> Any:
    target_path = Path(file_path)
    with open(target_path, "rb") as f:
        return pickle.load(f)


class GameDataHandler:
    def __init__(self, file_path: Path = FilePaths.GAME_INFO_SOURCE.value) -> None:
        try:
            self._file_path = file_path
            self._raw_data = _load_simple_yml_no_fallback(file_path)
        except FileNotFoundError:
            raise FileNotFoundError(f"Data file not found: {file_path}")
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML format in {file_path}: {e}")

    @property
    def raw_data(self) -> raw_data_type:
        return self._raw_data

    @property
    def file_path(self) -> Path:
        return self._file_path

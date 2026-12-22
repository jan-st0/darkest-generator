import numpy as np
import pytest

from data_model.trinket_data_model import TrinketEvaluationContext
from core.game_data import get_game_catalog
from core.paths import FilePaths
from core.stat_bounds import get_stat_bounds
from party_vectorizer.trinket_scoring import calculate_trinket_score
from persistence.desire_vector import DVectorManager


@pytest.fixture(scope="module")
def gman():
    return get_game_catalog()


@pytest.fixture(scope="module")
def bounds():
    return get_stat_bounds()


def test_default_yaml_path_exists():
    assert FilePaths.HERO_D_VECTORS.value.suffix == ".yml"
    assert FilePaths.HERO_D_VECTORS.value.exists()


def test_missing_file_raises(tmp_path):
    missing = tmp_path / "does_not_exist.yml"
    with pytest.raises(FileNotFoundError):
        DVectorManager(path=missing)


def test_missing_required_key_raises(tmp_path):
    bad_yaml = tmp_path / "incomplete.yml"
    bad_yaml.write_text("debuff_weights:\n  ACC: 0.95\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing required keys"):
        DVectorManager(path=bad_yaml)


def test_loads_all_heroes_and_matches_stat_order(gman, bounds):
    dvec = DVectorManager(catalog=gman, stat_bounds=bounds)
    hero_names = {h.class_name for h in gman.heroes}

    assert set(dvec.vec.keys()) == hero_names
    assert set(dvec.extended_desires.keys()) == hero_names
    assert dvec.debuff.shape == (len(bounds.all_debuff_types),)
    assert dvec.debuff.dtype == np.float64

    for hero_name, vec in dvec.vec.items():
        assert vec.shape == (len(bounds.all_buff_types),), f"Wrong shape for {hero_name}"
        assert vec.dtype == np.float64


def test_no_arg_init_matches_game_manager_init(gman, bounds):
    dvec_default = DVectorManager()
    dvec_gman = DVectorManager(catalog=gman, stat_bounds=bounds)

    assert np.array_equal(dvec_default.debuff, dvec_gman.debuff)
    assert set(dvec_default.vec.keys()) == set(dvec_gman.vec.keys())
    for hero in dvec_default.vec:
        assert np.array_equal(dvec_default.vec[hero], dvec_gman.vec[hero])


def test_trinket_score_smoke(gman, bounds):
    dvec = DVectorManager(catalog=gman, stat_bounds=bounds)
    trinket = gman.trinkets_by_name["Blasphemous Vial"]
    ctx = TrinketEvaluationContext(hero_name="Plague Doctor")
    score = calculate_trinket_score(trinket, ctx, dvec, bounds)
    assert isinstance(score, float)
    assert score > 0.0

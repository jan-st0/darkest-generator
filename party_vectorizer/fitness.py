from enum import IntEnum

import numpy as np

from core.skill_index import get_skill_index
from core.stat_bounds import get_stat_bounds
from data_model.party_data_model import Party
from persistence.desire_vector import DVectorManager

from .skill_vectorizer import get_skill_vectorizer
from .trinket_scoring import process_trinket_scores


class Category(IntEnum):
    ENEMY_DEBUFFS = 0
    PARTY_HEALING = 1
    BUFFS = 2
    SELF_HEALING = 3
    RAW_DPS = 4
    BACKLINE_DPS = 5
    VS_STUNNED_PRESENT = 6
    VS_STUNNED_SYNERGY = 7
    VS_MARKED_PRESENT = 8
    VS_MARKED_SYNERGY = 9
    BLEED_OUTPUT = 10
    BLIGHT_OUTPUT = 11
    STUN_COVERAGE = 12
    ENEMY_R1_REACH = 13
    ENEMY_R2_REACH = 14
    ENEMY_R3_REACH = 15
    ENEMY_R4_REACH = 16
    TRINKET_SCORE = 17
    ACTIVE_SKILL_COMPLETENESS = 18


CATEGORIES_LEN = len(Category)
UNSCALED_CATEGORIES: list[int] = [
    int(Category.ENEMY_DEBUFFS),
    int(Category.BUFFS),
    int(Category.TRINKET_SCORE),
]
CATEGORY_NAMES: tuple[str, ...] = tuple(c.name.lower() for c in Category)

type CatVec = np.typing.NDArray[np.float64]

MAX_POSSIBLE_REACH = 16  # 4 heroes x 4 active skills hitting a rank


def party_to_category_vector(party: Party, dvec: DVectorManager) -> CatVec:
    """Encodes a Party into the normalized 19-element category feature vector."""
    bounds = get_stat_bounds()
    skill_index = get_skill_index()
    skill_vec = get_skill_vectorizer()
    members = party.members
    num_members = len(members)
    output = np.zeros(CATEGORIES_LEN, dtype=np.float64)

    # Enemy debuffs (unscaled)
    debf = np.zeros(len(dvec.debuff), dtype=np.float64)
    for skill, _ in party.skill_parent_tuple:
        debf += skill_vec.skills_debuff_values.get(skill, 0)
    output[Category.ENEMY_DEBUFFS] = np.dot(debf, dvec.debuff)

    # Healing
    output[Category.PARTY_HEALING] = sum(m.max_heal for m in members) / (
        bounds.max_skill_heal * num_members
    )

    # Buffs / self-debuffs (unscaled)
    for skill, supplier in party.skill_parent_tuple:
        buff_v = skill_vec.skills_buff_values.get(skill)
        if buff_v is None:
            continue
        match skill.target_type:
            case "ally":
                out = max(
                    (
                        np.dot(buff_v, dvec.vec[hero.name])
                        for hero in members
                        if hero is not supplier and hero.name in dvec.vec
                    ),
                    default=0.0,
                )
            case "party":
                out = sum(
                    np.dot(buff_v, dvec.vec[hero.name])
                    for hero in members
                    if hero is not supplier and hero.name in dvec.vec
                )
            case "self":
                out = (
                    np.dot(buff_v, dvec.vec[supplier.name])
                    if supplier.name in dvec.vec
                    else 0.0
                )
            case _:
                out = 0.0
        output[Category.BUFFS] += out

    # Self-heal, raw DPS, backline DPS
    output[Category.SELF_HEALING] = sum(m.max_self_heal_skill for m in members) / (
        bounds.max_skill_self_heal * num_members
    )
    output[Category.RAW_DPS] = sum(m.max_raw_dmg for m in members) / (
        bounds.max_skill_dps * num_members
    )
    output[Category.BACKLINE_DPS] = sum(m.backiline_dmg for m in members) / (
        bounds.max_skill_backline_dmg * num_members
    )

    # Skill synergy complements (vs stunned / vs marked)
    vs_stunned_present = not skill_index.vs_stunned_skills.isdisjoint(
        party.all_active_skills
    )
    output[Category.VS_STUNNED_PRESENT] = 1.0 if vs_stunned_present else 0.0
    output[Category.VS_STUNNED_SYNERGY] = (
        1.0 if vs_stunned_present and party.has_stun else 0.0
    )

    vs_marked_present = not skill_index.vs_marked_skills.isdisjoint(
        party.all_active_skills
    )
    output[Category.VS_MARKED_PRESENT] = 1.0 if vs_marked_present else 0.0
    output[Category.VS_MARKED_SYNERGY] = (
        1.0 if vs_marked_present and party.has_mark else 0.0
    )

    # DoTs & stuns
    output[Category.BLEED_OUTPUT] = sum(m.max_bleed for m in members) / (
        bounds.max_skill_bleed * num_members
    )
    output[Category.BLIGHT_OUTPUT] = sum(m.max_blight for m in members) / (
        bounds.max_skill_blight * num_members
    )
    output[Category.STUN_COVERAGE] = sum(m.stuns_num for m in members) / (
        bounds.max_skill_stun * num_members
    )

    # Enemy rank reach
    reach = [0, 0, 0, 0]
    for skill, _ in party.skill_parent_tuple:
        if skill.target_type != "enemy":
            continue
        for pos in skill.target_ranks:
            reach[pos - 1] += 1

    output[Category.ENEMY_R1_REACH] = reach[0] / MAX_POSSIBLE_REACH
    output[Category.ENEMY_R2_REACH] = reach[1] / MAX_POSSIBLE_REACH
    output[Category.ENEMY_R3_REACH] = reach[2] / MAX_POSSIBLE_REACH
    output[Category.ENEMY_R4_REACH] = reach[3] / MAX_POSSIBLE_REACH

    # Trinket value (unscaled)
    output[Category.TRINKET_SCORE] = process_trinket_scores(party, dvec, bounds)

    # Active skill completeness
    output[Category.ACTIVE_SKILL_COMPLETENESS] = (
        len(party.skill_parent_tuple) / MAX_POSSIBLE_REACH
    )

    return output

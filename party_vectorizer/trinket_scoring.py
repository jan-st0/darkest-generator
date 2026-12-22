from typing import Optional

import numpy as np
import numpy.typing as npt

from core.stat_bounds import StatBounds, get_stat_bounds
from data_model import Party, Trinket, TrinketEvaluationContext
from persistence.desire_vector import DVectorManager

from .trinket_evaluator import evaluate_trinket_stats, is_trinket_ignored


def trinket_to_buff_vector(
    trinket: Trinket,
    context: Optional[TrinketEvaluationContext] = None,
    stat_bounds: Optional[StatBounds] = None,
) -> npt.NDArray[np.float64]:
    """Maps the evaluated stats of a trinket into a normalized buff vector."""
    if stat_bounds is None:
        stat_bounds = get_stat_bounds()

    eff_stats = evaluate_trinket_stats(trinket, context)
    stat_types = stat_bounds.all_buff_types
    max_map = stat_bounds.max_values_for_buffs

    vec = np.zeros(len(stat_types), dtype=np.float64)
    stat_indices = {stat: i for i, stat in enumerate(stat_types)}

    # Map core stats from trinket to buff stat index
    acc = (
        eff_stats.get("ACC", 0.0)
        + eff_stats.get("ACC Melee Skills", 0.0)
        + eff_stats.get("ACC Ranged Skills", 0.0)
    )
    if "ACC" in stat_indices:
        vec[stat_indices["ACC"]] = acc

    dmg = (
        eff_stats.get("DMG", 0.0)
        + eff_stats.get("DMG Melee Skills", 0.0)
        + eff_stats.get("DMG Ranged Skills", 0.0)
    )
    if "DMG" in stat_indices:
        vec[stat_indices["DMG"]] = dmg

    crit = (
        eff_stats.get("CRIT", 0.0)
        + eff_stats.get("CRIT Melee Skills", 0.0)
        + eff_stats.get("CRIT Ranged Skills", 0.0)
    )
    if "CRIT" in stat_indices:
        vec[stat_indices["CRIT"]] = crit

    spd = eff_stats.get("SPD", 0.0) + eff_stats.get("SPD after First Round", 0.0)
    if "SPD" in stat_indices:
        vec[stat_indices["SPD"]] = spd

    if "DODGE" in stat_indices:
        vec[stat_indices["DODGE"]] = eff_stats.get("DODGE", 0.0)

    if "PROT" in stat_indices:
        vec[stat_indices["PROT"]] = eff_stats.get("PROT", 0.0)

    bleed_res = (
        eff_stats.get("Bleed Resist", 0.0)
        + eff_stats.get("Bleed/Blight Resist", 0.0)
        + eff_stats.get("Debuff/Bleed Resist", 0.0)
    )
    if "BLEED_RESIST" in stat_indices:
        vec[stat_indices["BLEED_RESIST"]] = bleed_res

    blight_res = (
        eff_stats.get("Blight Resist", 0.0)
        + eff_stats.get("Blight/Bleed Resist", 0.0)
        + eff_stats.get("Disease/Blight Resist", 0.0)
        + eff_stats.get("Blight/Disease Resist", 0.0)
    )
    if "BLIGHT_RESIST" in stat_indices:
        vec[stat_indices["BLIGHT_RESIST"]] = blight_res

    debuff_res = (
        eff_stats.get("Debuff Resist", 0.0)
        + eff_stats.get("Debuff/Bleed Resist", 0.0)
        + eff_stats.get("Stun/Debuff Resist", 0.0)
    )
    if "DEBUFF_RESIST" in stat_indices:
        vec[stat_indices["DEBUFF_RESIST"]] = debuff_res

    move_res = eff_stats.get("Move Resist", 0.0) + eff_stats.get("Stun/Move Resist", 0.0)
    if "MOVE_RESIST" in stat_indices:
        vec[stat_indices["MOVE_RESIST"]] = move_res

    blight_chance = (
        eff_stats.get("Blight Skill Chance", 0.0)
        + eff_stats.get("Blight/Debuff Skill Chance", 0.0)
    )
    if "BLIGHT_CHANCE" in stat_indices:
        vec[stat_indices["BLIGHT_CHANCE"]] = blight_chance

    # On trinkets, positive Stress means extra stress taken (+Stress is undesirable).
    # Since max_map["STRESS_RECEIVED"] is -20.0 (stress reduction), positive Stress divided by -20.0
    # produces a negative (penalty) value in the normalized vector.
    stress = eff_stats.get("Stress", 0.0)
    if "STRESS_RECEIVED" in stat_indices:
        vec[stat_indices["STRESS_RECEIVED"]] = stress

    # Normalize by max values
    inv_max = np.array(
        [1.0 / max_map[s] if max_map.get(s, 0.0) != 0 else 0.0 for s in stat_types],
        dtype=np.float64,
    )
    return vec * inv_max


def calculate_trinket_score(
    trinket: Trinket,
    context: TrinketEvaluationContext,
    d_manager: Optional[DVectorManager] = None,
    stat_bounds: Optional[StatBounds] = None,
) -> float:
    """Calculates overall trinket suitability score for a hero.

    Evaluates:
    1. Special conditions and ignored item exceptions.
    2. Class restriction match (score 0.0 if not equipable).
    3. Core combat stats against hero's desire vector (dot product).
    4. Utility stats (scouting, trap disarm, surprise) via min-max scaling.
    5. Extended stats (Healing Skills, Stun Chance, Bleed Chance, MAX HP) scaled by hero capabilities.
    """
    if is_trinket_ignored(trinket.name):
        return 0.0

    if trinket.class_restriction and trinket.class_restriction != context.hero_name:
        return 0.0

    if stat_bounds is None:
        stat_bounds = get_stat_bounds()

    if d_manager is None:
        d_manager = DVectorManager()

    eff_stats = evaluate_trinket_stats(trinket, context)
    if not eff_stats:
        return 0.0

    # 1. Core combat stats via desire vector dot product
    trinket_vec = trinket_to_buff_vector(trinket, context, stat_bounds)
    hero_desire = d_manager.vec.get(context.hero_name)
    core_score = (
        float(np.dot(trinket_vec, hero_desire)) if hero_desire is not None else 0.0
    )

    # 2. Utility stats via min-max scaling (diagram.md n22 -> n23)
    utility_score = 0.0
    scout = eff_stats.get("Scouting Chance", 0.0) + eff_stats.get("Scouting", 0.0)
    if scout != 0.0:
        utility_score += (scout / 25.0) * 0.8

    trap = eff_stats.get("Trap Disarm Chance", 0.0)
    if trap != 0.0:
        utility_score += (trap / 30.0) * 0.7

    surprise_monsters = eff_stats.get("Chance Monsters Surprised", 0.0) + eff_stats.get(
        "Surprise Chance", 0.0
    )
    if surprise_monsters != 0.0:
        utility_score += (surprise_monsters / 20.0) * 0.8

    surprise_party = eff_stats.get("Chance Party Surprised", 0.0)
    if surprise_party != 0.0:
        utility_score -= (surprise_party / 20.0) * 0.8

    # 3. Extended stats
    ext_desires = d_manager.extended_desires.get(context.hero_name, {})
    ext_score = 0.0

    max_hp = eff_stats.get("MAX HP", 0.0)
    if max_hp != 0.0:
        ext_score += (max_hp / 33.0) * ext_desires.get("MAX HP", 1.0)

    healing_skills = eff_stats.get("Healing Skills", 0.0)
    if healing_skills != 0.0:
        ext_score += (healing_skills / 50.0) * ext_desires.get("Healing Skills", 0.0)

    healing_recv = eff_stats.get("Healing Received", 0.0)
    if healing_recv != 0.0:
        ext_score += (healing_recv / 40.0) * 0.8

    stun_chance = eff_stats.get("Stun Skill Chance", 0.0) + eff_stats.get(
        "Debuff/Stun/Move Skill Chance", 0.0
    )
    if stun_chance != 0.0:
        ext_score += (stun_chance / 35.0) * ext_desires.get("Stun Skill Chance", 0.0)

    bleed_chance = eff_stats.get("Bleed Skill Chance", 0.0)
    if bleed_chance != 0.0:
        ext_score += (bleed_chance / 40.0) * ext_desires.get("Bleed Skill Chance", 0.0)

    stun_res = eff_stats.get("Stun Resist", 0.0)
    if stun_res != 0.0:
        ext_score += (stun_res / 50.0) * 0.7

    death_blow = eff_stats.get("Death Blow Resist", 0.0)
    if death_blow != 0.0:
        ext_score += (death_blow / 15.0) * ext_desires.get("Death Blow Resist", 0.6)

    virtue = eff_stats.get("Virtue Chance", 0.0)
    if virtue != 0.0:
        ext_score += (virtue / 25.0) * 0.7

    # Restraining Padlock / Abomination stress mitigation
    trans_stress = eff_stats.get("Transformation Stress", 0.0)
    party_stress = eff_stats.get("Stress Inflicted on Party", 0.0)
    if trans_stress < 0:
        ext_score += (-trans_stress / 40.0) * 1.5
    if party_stress < 0:
        ext_score += (-party_stress / 40.0) * 1.5

    return core_score + utility_score + ext_score


def process_trinket_scores(
    party: Party,
    d_manager: DVectorManager,
    stat_bounds: Optional[StatBounds] = None,
) -> float:
    """Sums evaluated trinket scores across all heroes in a party."""
    out_sum = 0.0
    for hero in party.members:
        ctx = TrinketEvaluationContext.from_hero(hero, party)
        for trinket in hero.trinkets:
            out_sum += calculate_trinket_score(trinket, ctx, d_manager, stat_bounds)
    return out_sum

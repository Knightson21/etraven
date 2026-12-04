"""Attribute-driven combat math: stat derivation, damage, crit, evasion, and part breaks."""

from __future__ import annotations

import random
from typing import Any, Dict, List, Optional

from src.combat.models import (
    Attributes,
    BodyPart,
    Combatant,
    ConsumableItem,
    HitDetail,
    InventorySlot,
    MonsterCombatant,
    PlayerCombatant,
    StatusEffect,
    Technique,
    Weapon,
)


def build_player_from_data(
    player_data: Dict[str, Any],
    weapons_db: Dict[str, Dict[str, Any]],
    techniques_db: Dict[str, Dict[str, Any]],
    items_db: Dict[str, Dict[str, Any]],
) -> PlayerCombatant:
    """Derive balanced combat stats from player attributes & equipped Sword."""
    attrs = Attributes.from_dict(player_data["attributes"])
    level = int(player_data.get("level", 5))
    weapon = Weapon.from_dict(weapons_db[player_data["weapon_id"]])

    max_hp = 115 + attrs.VIT * 8 + level * 6
    max_ep = 50 + attrs.INT * 3 + attrs.WIS * 2
    base_attack = 10 + int(attrs.STR * 1.45) + weapon.attack_bonus
    base_defense = 5 + int(attrs.VIT * 0.85) + int(attrs.STR * 0.2)
    base_speed = 8 + int(attrs.AGI * 0.72) + weapon.speed_bonus
    base_crit = min(0.45, 0.06 + attrs.LCK * 0.008 + weapon.crit_bonus)
    base_evasion = min(0.30, 0.03 + attrs.AGI * 0.004 + attrs.LCK * 0.002)

    techniques: List[Technique] = [
        Technique.from_dict(techniques_db[tid]) for tid in player_data.get("techniques", [])
    ]
    inventory: List[InventorySlot] = [
        InventorySlot(item=ConsumableItem.from_dict(items_db[entry["item_id"]]), quantity=int(entry["quantity"]))
        for entry in player_data.get("starting_items", [])
    ]

    return PlayerCombatant(
        id=player_data["id"],
        name=player_data["name"],
        title=player_data.get("title", "Frontier Scout"),
        side="player",
        level=level,
        attributes=attrs,
        max_hp=max_hp,
        hp=max_hp,
        max_ep=max_ep,
        ep=max_ep,
        base_attack=base_attack,
        base_defense=base_defense,
        base_speed=base_speed,
        base_crit=base_crit,
        base_evasion=base_evasion,
        weapon=weapon,
        techniques=techniques,
        cooldowns={t.id: 0 for t in techniques},
        inventory=inventory,
    )


def build_monster_from_data(monster_data: Dict[str, Any]) -> MonsterCombatant:
    """Instantiate a biological monster combatant from monsters.json."""
    attrs = Attributes.from_dict(monster_data["stats"])
    bp_data = monster_data.get("body_part")
    body_part = None
    if bp_data:
        body_part = BodyPart(
            id=bp_data["id"],
            name=bp_data["name"],
            max_hp=int(bp_data["max_hp"]),
            current_hp=int(bp_data["max_hp"]),
            break_effect=bp_data["break_effect"],
            bonus_drop=bp_data["bonus_drop"],
        )

    max_hp = int(monster_data["max_hp"])
    max_ep = int(monster_data["max_ep"])
    base_crit = min(0.35, 0.05 + attrs.LCK * 0.006)
    base_evasion = min(0.22, 0.02 + attrs.AGI * 0.0035)

    return MonsterCombatant(
        id=monster_data["id"],
        name=monster_data["species_name"],
        species_name=monster_data["species_name"],
        classification=monster_data["classification"],
        threat_rank=monster_data["threat_rank"],
        habitat=monster_data["habitat"],
        background=monster_data.get("background", "frozen_forest_bg"),
        ecological_niche=monster_data["ecological_niche"],
        diet=monster_data["diet"],
        temperament=monster_data["temperament"],
        anatomy=monster_data["anatomy"],
        biological_adaptations=monster_data["biological_adaptations"],
        ai_archetype=monster_data["ai_archetype"],
        side="enemy",
        level=int(monster_data["level"]),
        attributes=attrs,
        max_hp=max_hp,
        hp=max_hp,
        max_ep=max_ep,
        ep=max_ep,
        base_attack=int(monster_data["base_attack"]),
        base_defense=int(monster_data["base_defense"]),
        base_speed=int(monster_data["base_speed"]),
        base_crit=base_crit,
        base_evasion=base_evasion,
        weaknesses=list(monster_data.get("weaknesses", [])),
        resistances=list(monster_data.get("resistances", [])),
        material_drops=list(monster_data.get("material_drops", [])),
        moves=dict(monster_data.get("moves", {})),
        body_part=body_part,
        portrait_icon=monster_data.get("portrait_icon", ""),
        sprite_dir=monster_data.get("sprite_dir", ""),
    )


def calculate_hit(
    attacker: Combatant,
    defender: Combatant,
    damage_multiplier: float = 1.0,
    crit_bonus: float = 0.0,
    accuracy_bonus: float = 0.0,
    part_damage_multiplier: float = 1.0,
    target_part: bool = False,
    bonus_damage_mult: float = 1.0,
    status_spec: Optional[Dict[str, Any]] = None,
    rng: Optional[random.Random] = None,
) -> HitDetail:
    """Resolve one offensive strike including evasion, crit, defense, defend stance, and part break."""
    rand = rng or random

    # 1. Evasion check (reduced when defender is defending or attacker has accuracy bonus)
    evade_chance = max(0.0, defender.base_evasion - accuracy_bonus)
    if defender.defending:
        evade_chance *= 0.25
    if rand.random() < evade_chance:
        return HitDetail(damage=0, is_evaded=True)

    # 2. Base attack vs defense curve (smooth Ninja Saga-feel scaling without zeroing out)
    atk_val = attacker.effective_attack() * damage_multiplier * bonus_damage_mult
    def_val = defender.effective_defense()
    # Defense reduces damage smoothly: raw = atk * (100 / (100 + def * 3.1))
    mitigated = atk_val * (100.0 / (100.0 + def_val * 3.1))
    # Add small STR floor so hits always feel crisp
    raw_damage = max(4.0, mitigated * 1.32)

    # Focused part strike trades minor HP damage for boosted biological part break
    if target_part and isinstance(defender, MonsterCombatant) and defender.body_part and not defender.body_part.broken:
        raw_damage *= 0.92

    # 3. Critical hit roll
    crit_chance = min(0.75, attacker.base_crit + crit_bonus)
    is_crit = rand.random() < crit_chance
    if is_crit:
        raw_damage *= 1.55

    # 4. Status damage reduction & active Defend guard
    reduction = defender.total_damage_reduction()
    raw_damage *= (1.0 - reduction)

    was_defended = False
    if defender.defending:
        raw_damage *= 0.50
        was_defended = True

    # 5. Controlled ±7% variance
    variance = rand.uniform(0.93, 1.07)
    final_damage = max(2, int(round(raw_damage * variance)))

    # 6. Apply damage to defender HP
    actual_damage = defender.take_damage(final_damage)

    # 7. Biological Body Part damage (player striking monster)
    part_damage = 0
    part_broken_now = False
    if isinstance(defender, MonsterCombatant) and defender.body_part and not defender.body_part.broken:
        weapon_part_bonus = 1.0
        if isinstance(attacker, PlayerCombatant) and attacker.weapon:
            weapon_part_bonus = attacker.weapon.part_break_bonus
        focus_mult = 1.40 if target_part else 0.72
        part_damage = max(1, int(round(actual_damage * part_damage_multiplier * weapon_part_bonus * focus_mult)))
        part_broken_now = defender.body_part.apply_damage(part_damage)

    # 8. Optional biological status effect roll (resisted partially by defender WIS)
    status_applied = None
    if status_spec and defender.is_alive:
        base_chance = float(status_spec.get("chance", 0.0))
        wis_resist = defender.attributes.WIS * 0.008
        effective_chance = max(0.05, base_chance - wis_resist)
        if was_defended:
            effective_chance *= 0.55
        if rand.random() < effective_chance:
            effect = StatusEffect(
                id=status_spec["id"],
                name=status_spec["name"],
                remaining_turns=int(status_spec.get("duration", 2)),
                is_buff=False,
                dot_damage=int(status_spec.get("dot_damage", 0)),
                def_multiplier=float(status_spec.get("def_multiplier", 1.0)),
                spd_multiplier=float(status_spec.get("spd_multiplier", 1.0)),
                atk_multiplier=float(status_spec.get("atk_multiplier", 1.0)),
                damage_reduction=float(status_spec.get("damage_reduction", 0.0)),
                description=status_spec.get("description", ""),
            )
            defender.add_or_refresh_status(effect)
            status_applied = effect.name

    return HitDetail(
        damage=actual_damage,
        is_crit=is_crit,
        is_evaded=False,
        was_defended=was_defended,
        part_damage=part_damage,
        part_broken_now=part_broken_now,
        status_applied=status_applied,
    )

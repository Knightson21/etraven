"""Pure data models for ÉTRAVEN combatants, biological parts, status effects, and action results."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Attributes:
    STR: int
    AGI: int
    VIT: int
    INT: int
    WIS: int
    LCK: int

    @classmethod
    def from_dict(cls, data: Dict[str, int]) -> "Attributes":
        return cls(
            STR=int(data["STR"]),
            AGI=int(data["AGI"]),
            VIT=int(data["VIT"]),
            INT=int(data["INT"]),
            WIS=int(data["WIS"]),
            LCK=int(data["LCK"]),
        )


@dataclass
class StatusEffect:
    id: str
    name: str
    remaining_turns: int
    is_buff: bool = False
    dot_damage: int = 0
    def_multiplier: float = 1.0
    spd_multiplier: float = 1.0
    atk_multiplier: float = 1.0
    damage_reduction: float = 0.0
    description: str = ""


@dataclass
class BodyPart:
    id: str
    name: str
    max_hp: int
    current_hp: int
    break_effect: str
    bonus_drop: str
    broken: bool = False

    @property
    def ratio(self) -> float:
        return max(0.0, self.current_hp / max(1, self.max_hp))

    def apply_damage(self, amount: int) -> bool:
        """Apply part damage; returns True on the exact hit that breaks the part."""
        if self.broken or amount <= 0:
            return False
        self.current_hp = max(0, self.current_hp - amount)
        if self.current_hp == 0:
            self.broken = True
            return True
        return False


@dataclass
class Weapon:
    id: str
    name: str
    category: str
    rarity: str
    attack_bonus: int
    crit_bonus: float
    speed_bonus: int
    part_break_bonus: float
    passive_name: str
    passive_description: str
    description: str

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Weapon":
        return cls(
            id=data["id"],
            name=data["name"],
            category=data["category"],
            rarity=data["rarity"],
            attack_bonus=int(data["attack_bonus"]),
            crit_bonus=float(data["crit_bonus"]),
            speed_bonus=int(data["speed_bonus"]),
            part_break_bonus=float(data.get("part_break_bonus", 1.0)),
            passive_name=data.get("passive_name", ""),
            passive_description=data.get("passive_description", ""),
            description=data.get("description", ""),
        )


@dataclass
class Technique:
    id: str
    name: str
    category: str
    weapon_category: str
    ep_cost: int
    cooldown: int
    hits: int
    damage_multiplier: float
    part_damage_multiplier: float
    crit_bonus: float
    accuracy_bonus: float
    animation: str
    vfx: str
    sfx: str
    icon: str
    heavy_hit: bool
    description: str
    self_buff: Optional[Dict[str, Any]] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Technique":
        return cls(
            id=data["id"],
            name=data["name"],
            category=data["category"],
            weapon_category=data["weapon_category"],
            ep_cost=int(data["ep_cost"]),
            cooldown=int(data["cooldown"]),
            hits=int(data["hits"]),
            damage_multiplier=float(data["damage_multiplier"]),
            part_damage_multiplier=float(data.get("part_damage_multiplier", 1.0)),
            crit_bonus=float(data.get("crit_bonus", 0.0)),
            accuracy_bonus=float(data.get("accuracy_bonus", 0.0)),
            animation=data["animation"],
            vfx=data["vfx"],
            sfx=data["sfx"],
            icon=data["icon"],
            heavy_hit=bool(data.get("heavy_hit", False)),
            description=data.get("description", ""),
            self_buff=data.get("self_buff"),
        )


@dataclass
class ConsumableItem:
    id: str
    name: str
    category: str
    hp_restore: int
    ep_restore: int
    cleanses: List[str]
    icon: str
    vfx: str
    sfx: str
    description: str

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConsumableItem":
        return cls(
            id=data["id"],
            name=data["name"],
            category=data["category"],
            hp_restore=int(data.get("hp_restore", 0)),
            ep_restore=int(data.get("ep_restore", 0)),
            cleanses=list(data.get("cleanses", [])),
            icon=data["icon"],
            vfx=data["vfx"],
            sfx=data["sfx"],
            description=data.get("description", ""),
        )


@dataclass
class InventorySlot:
    item: ConsumableItem
    quantity: int


@dataclass
class Combatant:
    id: str
    name: str
    side: str  # "player" or "enemy"
    level: int
    attributes: Attributes
    max_hp: int
    hp: int
    max_ep: int
    ep: int
    base_attack: int
    base_defense: int
    base_speed: int
    base_crit: float
    base_evasion: float
    defending: bool = False
    statuses: List[StatusEffect] = field(default_factory=list)
    initiative: float = 0.0

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    @property
    def hp_ratio(self) -> float:
        return max(0.0, self.hp / max(1, self.max_hp))

    @property
    def ep_ratio(self) -> float:
        return max(0.0, self.ep / max(1, self.max_ep))

    def has_status(self, status_id: str) -> bool:
        return any(s.id == status_id for s in self.statuses)

    def add_or_refresh_status(self, effect: StatusEffect) -> None:
        for idx, existing in enumerate(self.statuses):
            if existing.id == effect.id:
                self.statuses[idx] = effect
                return
        self.statuses.append(effect)

    def remove_status(self, status_id: str) -> bool:
        before = len(self.statuses)
        self.statuses = [s for s in self.statuses if s.id != status_id]
        return len(self.statuses) < before

    def effective_attack(self) -> float:
        mult = 1.0
        for s in self.statuses:
            mult *= s.atk_multiplier
        return max(1.0, self.base_attack * mult)

    def effective_defense(self) -> float:
        mult = 1.0
        for s in self.statuses:
            mult *= s.def_multiplier
        return max(1.0, self.base_defense * mult)

    def effective_speed(self) -> float:
        mult = 1.0
        for s in self.statuses:
            mult *= s.spd_multiplier
        return max(4.0, self.base_speed * mult)

    def total_damage_reduction(self) -> float:
        reduction = 0.0
        for s in self.statuses:
            reduction += s.damage_reduction
        return min(0.65, reduction)

    def spend_ep(self, amount: int) -> bool:
        if amount > self.ep:
            return False
        self.ep -= amount
        return True

    def restore_hp(self, amount: int) -> int:
        if amount <= 0 or not self.is_alive:
            return 0
        before = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        return self.hp - before

    def restore_ep(self, amount: int) -> int:
        if amount <= 0:
            return 0
        before = self.ep
        self.ep = min(self.max_ep, self.ep + amount)
        return self.ep - before

    def take_damage(self, amount: int) -> int:
        dmg = max(0, int(amount))
        before = self.hp
        self.hp = max(0, self.hp - dmg)
        return before - self.hp


@dataclass
class PlayerCombatant(Combatant):
    title: str = "Frontier Scout"
    weapon: Optional[Weapon] = None
    techniques: List[Technique] = field(default_factory=list)
    cooldowns: Dict[str, int] = field(default_factory=dict)
    inventory: List[InventorySlot] = field(default_factory=list)
    counter_ready: bool = False  # Sword passive after Defend

    def can_use_technique(self, tech_id: str) -> tuple[bool, str]:
        tech = self.get_technique(tech_id)
        if tech is None:
            return False, "Unknown technique"
        cd = self.cooldowns.get(tech_id, 0)
        if cd > 0:
            return False, f"Cooldown ({cd}t)"
        if self.ep < tech.ep_cost:
            return False, f"Need {tech.ep_cost} EP"
        return True, ""

    def get_technique(self, tech_id: str) -> Optional[Technique]:
        for t in self.techniques:
            if t.id == tech_id:
                return t
        return None

    def get_item_slot(self, item_id: str) -> Optional[InventorySlot]:
        for slot in self.inventory:
            if slot.item.id == item_id:
                return slot
        return None


@dataclass
class MonsterCombatant(Combatant):
    species_name: str = ""
    classification: str = ""
    threat_rank: str = ""
    habitat: str = ""
    background: str = "frozen_forest_bg"
    ecological_niche: str = ""
    diet: str = ""
    temperament: str = ""
    anatomy: str = ""
    biological_adaptations: str = ""
    ai_archetype: str = ""
    weaknesses: List[str] = field(default_factory=list)
    resistances: List[str] = field(default_factory=list)
    material_drops: List[str] = field(default_factory=list)
    moves: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    body_part: Optional[BodyPart] = None
    portrait_icon: str = ""
    sprite_dir: str = ""
    turns_taken: int = 0
    enraged: bool = False

    def effective_defense(self) -> float:
        base = super().effective_defense()
        if self.body_part and self.body_part.id == "dorsal_carapace" and self.body_part.broken:
            base *= 0.70
        return max(1.0, base)


@dataclass
class HitDetail:
    damage: int
    is_crit: bool = False
    is_evaded: bool = False
    was_defended: bool = False
    part_damage: int = 0
    part_broken_now: bool = False
    status_applied: Optional[str] = None


@dataclass
class ActionResult:
    actor_side: str
    actor_name: str
    action_type: str  # "attack", "technique", "item", "defend", "enemy_move", "status_tick"
    action_id: str
    action_name: str
    animation: str
    vfx: str
    sfx: str
    heavy_hit: bool = False
    ep_spent: int = 0
    ep_restored: int = 0
    hp_restored: int = 0
    hits: List[HitDetail] = field(default_factory=list)
    buff_applied: Optional[str] = None
    cleansed_statuses: List[str] = field(default_factory=list)
    log_messages: List[str] = field(default_factory=list)
    target_defeated: bool = False
    actor_defeated: bool = False
    is_ranged_or_self: bool = False

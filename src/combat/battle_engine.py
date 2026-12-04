"""Rendering-independent turn-based combat engine for ÉTRAVEN."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from src.combat.ai import MonsterAI
from src.combat.formulas import build_monster_from_data, build_player_from_data, calculate_hit
from src.combat.models import (
    ActionResult,
    Combatant,
    HitDetail,
    MonsterCombatant,
    PlayerCombatant,
    StatusEffect,
)
from src.core.data_loader import GameDatabase


@dataclass
class BattleStats:
    turns_elapsed: int = 0
    damage_dealt: int = 0
    damage_taken: int = 0
    crits_landed: int = 0
    techniques_used: int = 0
    items_used: int = 0
    part_broken: bool = False
    materials_awarded: List[str] = field(default_factory=list)


class BattleEngine:
    """Pure state machine governing turn order, actions, status effects, and win/loss."""

    INITIATIVE_THRESHOLD = 100.0

    def __init__(
        self,
        db: GameDatabase,
        monster_id: str,
        seed: Optional[int] = None,
    ) -> None:
        self.db = db
        self.monster_id = monster_id
        self._seed = seed
        self.rng = random.Random(seed)
        self.player: PlayerCombatant
        self.enemy: MonsterCombatant
        self.phase: str = "init"  # "player_turn", "enemy_turn", "victory", "defeat"
        self.active_side: str = "player"
        self.turn_number: int = 0
        self.battle_log: List[str] = []
        self.stats: BattleStats = BattleStats()
        self.reset(monster_id=monster_id, seed=seed)

    def reset(self, monster_id: Optional[str] = None, seed: Optional[int] = None) -> None:
        if monster_id is not None:
            self.monster_id = monster_id
        if seed is not None:
            self._seed = seed
        self.rng = random.Random(self._seed)

        self.player = build_player_from_data(
            self.db.player,
            self.db.weapons,
            self.db.techniques,
            self.db.items,
        )
        self.enemy = build_monster_from_data(self.db.monsters[self.monster_id])
        self.turn_number = 0
        self.battle_log = [
            f"Encounter engaged: {self.enemy.species_name} ({self.enemy.threat_rank})!",
            f"Habitat: {self.enemy.habitat}. Weapon: {self.player.weapon.name}.",
        ]
        self.stats = BattleStats()
        self.phase = "init"
        self._advance_to_next_turn()

    def _log(self, message: str) -> None:
        self.battle_log.append(message)
        if len(self.battle_log) > 40:
            self.battle_log = self.battle_log[-40:]

    def preview_turn_order(self, count: int = 5) -> List[str]:
        """Deterministically simulate the next `count` turn owners based on current speeds & gauges."""
        if self.phase in ("victory", "defeat"):
            return []
        p_init = self.player.initiative
        e_init = self.enemy.initiative
        p_spd = self.player.effective_speed()
        e_spd = self.enemy.effective_speed()
        order: List[str] = [self.active_side]
        while len(order) < count:
            # Find time to threshold for each
            p_need = max(0.0, self.INITIATIVE_THRESHOLD - p_init) / p_spd
            e_need = max(0.0, self.INITIATIVE_THRESHOLD - e_init) / e_spd
            step = min(p_need, e_need)
            p_init += p_spd * step
            e_init += e_spd * step
            if p_init >= e_init:
                order.append("player")
                p_init -= self.INITIATIVE_THRESHOLD
            else:
                order.append("enemy")
                e_init -= self.INITIATIVE_THRESHOLD
        return order

    def _select_next_actor(self) -> Combatant:
        """Advance initiative meters using effective speed to pick the next turn owner."""
        p_spd = self.player.effective_speed()
        e_spd = self.enemy.effective_speed()
        p_need = max(0.0, self.INITIATIVE_THRESHOLD - self.player.initiative) / p_spd
        e_need = max(0.0, self.INITIATIVE_THRESHOLD - self.enemy.initiative) / e_spd
        step = min(p_need, e_need)
        self.player.initiative += p_spd * step
        self.enemy.initiative += e_spd * step

        if self.player.initiative >= self.enemy.initiative:
            self.player.initiative -= self.INITIATIVE_THRESHOLD
            return self.player
        self.enemy.initiative -= self.INITIATIVE_THRESHOLD
        return self.enemy

    def _tick_turn_start(self, actor: Combatant) -> List[str]:
        """Reset defending flag, tick cooldowns, recover small natural EP, apply DoT statuses."""
        msgs: List[str] = []
        actor.defending = False

        # Natural biological stamina/EP recovery each turn
        ep_regen = 5 if actor.side == "player" else 6
        recovered = actor.restore_ep(ep_regen)
        if recovered > 0 and self.turn_number > 1:
            msgs.append(f"{actor.name} recovers +{recovered} EP.")

        # Tick player technique cooldowns
        if isinstance(actor, PlayerCombatant):
            for tid in list(actor.cooldowns.keys()):
                if actor.cooldowns[tid] > 0:
                    actor.cooldowns[tid] -= 1

        # Tick status effects (DoT & duration)
        remaining: List[StatusEffect] = []
        for status in actor.statuses:
            if status.dot_damage > 0 and actor.is_alive:
                dmg = actor.take_damage(status.dot_damage)
                if actor.side == "player":
                    self.stats.damage_taken += dmg
                else:
                    self.stats.damage_dealt += dmg
                msgs.append(f"{actor.name} suffers {dmg} damage from {status.name}!")
            status.remaining_turns -= 1
            if status.remaining_turns > 0:
                remaining.append(status)
            else:
                msgs.append(f"{actor.name}'s {status.name} wore off.")
        actor.statuses = remaining
        return msgs

    def _advance_to_next_turn(self) -> List[str]:
        """Determine next actor, apply start-of-turn effects, and update battle phase."""
        if self._check_battle_end():
            return []

        actor = self._select_next_actor()
        self.turn_number += 1
        self.stats.turns_elapsed = self.turn_number
        self.active_side = actor.side

        start_msgs = self._tick_turn_start(actor)
        for m in start_msgs:
            self._log(m)

        if self._check_battle_end():
            return start_msgs

        self.phase = "player_turn" if actor.side == "player" else "enemy_turn"
        return start_msgs

    def _check_battle_end(self) -> bool:
        if not self.enemy.is_alive:
            self.phase = "victory"
            if not self.stats.materials_awarded:
                drops = list(self.enemy.material_drops)
                if self.enemy.body_part and self.enemy.body_part.broken:
                    drops.append(f"{self.enemy.body_part.bonus_drop} (Part Break Bonus)")
                self.stats.materials_awarded = drops
                self._log(f"VICTORY! {self.enemy.species_name} has been neutralized.")
            return True
        if not self.player.is_alive:
            self.phase = "defeat"
            self._log(f"DEFEAT! {self.player.name} collapsed on the field.")
            return True
        return False

    # ------------------------------------------------------------------
    # Player Actions
    # ------------------------------------------------------------------
    def player_basic_attack(self, target_part: bool = False) -> ActionResult:
        if self.phase != "player_turn":
            raise RuntimeError(f"Cannot act during phase '{self.phase}'")

        bonus_mult = 1.15 if self.player.counter_ready else 1.0
        used_counter = self.player.counter_ready
        self.player.counter_ready = False

        hit = calculate_hit(
            attacker=self.player,
            defender=self.enemy,
            damage_multiplier=1.0,
            crit_bonus=0.0,
            accuracy_bonus=0.05,
            part_damage_multiplier=1.0,
            target_part=target_part,
            bonus_damage_mult=bonus_mult,
            rng=self.rng,
        )
        ep_gain = self.player.restore_ep(4)

        logs: List[str] = []
        prefix = "Counter-ready " if used_counter else ""
        if hit.is_evaded:
            logs.append(f"{self.player.name} swings {self.player.weapon.name} — {self.enemy.name} evades!")
        else:
            crit_txt = " CRITICAL!" if hit.is_crit else ""
            part_txt = " [PART TARGET]" if target_part else ""
            logs.append(f"{self.player.name} uses {prefix}Sword Slash{part_txt} for {hit.damage} DMG!{crit_txt}")
            self.stats.damage_dealt += hit.damage
            if hit.is_crit:
                self.stats.crits_landed += 1
            if hit.part_broken_now and self.enemy.body_part:
                self.stats.part_broken = True
                logs.append(f"PART BROKEN! {self.enemy.body_part.name} shattered!")
                logs.append(self.enemy.body_part.break_effect)

        for m in logs:
            self._log(m)

        result = ActionResult(
            actor_side="player",
            actor_name=self.player.name,
            action_type="attack",
            action_id="basic_attack",
            action_name="Sword Slash",
            animation="attack",
            vfx="slash_arc",
            sfx="crit" if hit.is_crit else "slash",
            heavy_hit=hit.is_crit or hit.part_broken_now,
            ep_restored=ep_gain,
            hits=[hit],
            log_messages=logs,
            target_defeated=not self.enemy.is_alive,
        )
        self._advance_to_next_turn()
        return result

    def player_use_technique(self, technique_id: str, target_part: bool = False) -> ActionResult:
        if self.phase != "player_turn":
            raise RuntimeError(f"Cannot act during phase '{self.phase}'")

        can_use, reason = self.player.can_use_technique(technique_id)
        if not can_use:
            raise ValueError(f"Cannot use technique '{technique_id}': {reason}")

        tech = self.player.get_technique(technique_id)
        assert tech is not None

        self.player.spend_ep(tech.ep_cost)
        self.player.cooldowns[tech.id] = tech.cooldown + 1  # Ticks down at start of player's next turn
        self.stats.techniques_used += 1

        logs: List[str] = []
        hits: List[HitDetail] = []
        buff_name: Optional[str] = None
        is_self = tech.hits == 0

        if tech.self_buff:
            spec = tech.self_buff
            effect = StatusEffect(
                id=spec["id"],
                name=spec["name"],
                remaining_turns=int(spec.get("duration", 3)),
                is_buff=True,
                def_multiplier=float(spec.get("def_multiplier", 1.0)),
                damage_reduction=float(spec.get("damage_reduction", 0.0)),
                description=spec.get("description", ""),
            )
            self.player.add_or_refresh_status(effect)
            self.player.defending = True
            buff_name = effect.name
            logs.append(f"{self.player.name} activates {tech.name}! ({effect.name} for {effect.remaining_turns} turns)")
        else:
            bonus_mult = 1.15 if self.player.counter_ready else 1.0
            self.player.counter_ready = False

            for _ in range(tech.hits):
                if not self.enemy.is_alive:
                    break
                hit = calculate_hit(
                    attacker=self.player,
                    defender=self.enemy,
                    damage_multiplier=tech.damage_multiplier,
                    crit_bonus=tech.crit_bonus,
                    accuracy_bonus=tech.accuracy_bonus,
                    part_damage_multiplier=tech.part_damage_multiplier,
                    target_part=target_part,
                    bonus_damage_mult=bonus_mult,
                    rng=self.rng,
                )
                hits.append(hit)
                if not hit.is_evaded:
                    self.stats.damage_dealt += hit.damage
                    if hit.is_crit:
                        self.stats.crits_landed += 1
                    if hit.part_broken_now and self.enemy.body_part:
                        self.stats.part_broken = True

            total_dmg = sum(h.damage for h in hits)
            any_crit = any(h.is_crit for h in hits)
            all_missed = all(h.is_evaded for h in hits)
            if all_missed:
                logs.append(f"{self.player.name} unleashes {tech.name}, but {self.enemy.name} evades!")
            elif tech.hits > 1:
                per_hit = " + ".join(str(h.damage) if not h.is_evaded else "MISS" for h in hits)
                crit_txt = " CRIT!" if any_crit else ""
                logs.append(f"{self.player.name} executes {tech.name} ({per_hit}) = {total_dmg} DMG!{crit_txt}")
            else:
                crit_txt = " CRITICAL!" if any_crit else ""
                logs.append(f"{self.player.name} unleashes {tech.name} for {total_dmg} DMG!{crit_txt}")

            if any(h.part_broken_now for h in hits) and self.enemy.body_part:
                logs.append(f"PART BROKEN! {self.enemy.body_part.name} shattered!")
                logs.append(self.enemy.body_part.break_effect)

        for m in logs:
            self._log(m)

        any_heavy = tech.heavy_hit or any(h.is_crit or h.part_broken_now for h in hits)
        result = ActionResult(
            actor_side="player",
            actor_name=self.player.name,
            action_type="technique",
            action_id=tech.id,
            action_name=tech.name,
            animation=tech.animation,
            vfx=tech.vfx,
            sfx="crit" if any(h.is_crit for h in hits) and tech.hits == 1 else tech.sfx,
            heavy_hit=any_heavy,
            ep_spent=tech.ep_cost,
            hits=hits,
            buff_applied=buff_name,
            log_messages=logs,
            target_defeated=not self.enemy.is_alive,
            is_ranged_or_self=is_self,
        )
        self._advance_to_next_turn()
        return result

    def player_use_item(self, item_id: str) -> ActionResult:
        if self.phase != "player_turn":
            raise RuntimeError(f"Cannot act during phase '{self.phase}'")

        slot = self.player.get_item_slot(item_id)
        if slot is None or slot.quantity <= 0:
            raise ValueError(f"Item '{item_id}' unavailable")

        item = slot.item
        slot.quantity -= 1
        self.stats.items_used += 1

        hp_gain = self.player.restore_hp(item.hp_restore)
        ep_gain = self.player.restore_ep(item.ep_restore)
        cleansed: List[str] = []
        for status_id in item.cleanses:
            if self.player.remove_status(status_id):
                cleansed.append(status_id.capitalize())

        parts: List[str] = []
        if hp_gain > 0:
            parts.append(f"+{hp_gain} HP")
        if ep_gain > 0:
            parts.append(f"+{ep_gain} EP")
        if cleansed:
            parts.append(f"cured {', '.join(cleansed)}")
        summary = ", ".join(parts) if parts else "no additional effect"
        logs = [f"{self.player.name} uses {item.name} ({summary})."]
        for m in logs:
            self._log(m)

        result = ActionResult(
            actor_side="player",
            actor_name=self.player.name,
            action_type="item",
            action_id=item.id,
            action_name=item.name,
            animation="defend",
            vfx=item.vfx,
            sfx=item.sfx,
            hp_restored=hp_gain,
            ep_restored=ep_gain,
            cleansed_statuses=cleansed,
            log_messages=logs,
            is_ranged_or_self=True,
        )
        self._advance_to_next_turn()
        return result

    def player_defend(self) -> ActionResult:
        if self.phase != "player_turn":
            raise RuntimeError(f"Cannot act during phase '{self.phase}'")

        self.player.defending = True
        self.player.counter_ready = True  # Sword Balanced Guard passive
        ep_gain = self.player.restore_ep(8)
        logs = [
            f"{self.player.name} raises Frontier Broadsword to Defend (-50% incoming DMG, +{ep_gain} EP, Counter Ready +15%)."
        ]
        for m in logs:
            self._log(m)

        result = ActionResult(
            actor_side="player",
            actor_name=self.player.name,
            action_type="defend",
            action_id="defend",
            action_name="Defend",
            animation="defend",
            vfx="shield_aura",
            sfx="guard",
            ep_restored=ep_gain,
            buff_applied="Guard + Counter Ready",
            log_messages=logs,
            is_ranged_or_self=True,
        )
        self._advance_to_next_turn()
        return result

    # ------------------------------------------------------------------
    # Enemy AI Turn
    # ------------------------------------------------------------------
    def execute_enemy_turn(self) -> ActionResult:
        if self.phase != "enemy_turn":
            raise RuntimeError(f"Cannot run enemy turn during phase '{self.phase}'")

        move_id = MonsterAI.choose_move(self.enemy, self.player, rng=self.rng)
        move = self.enemy.moves[move_id]
        ep_cost = int(move.get("ep_cost", 0))
        if ep_cost > 0:
            self.enemy.spend_ep(min(ep_cost, self.enemy.ep))
        self.enemy.turns_taken += 1

        logs: List[str] = []
        hits: List[HitDetail] = []
        buff_name: Optional[str] = None
        is_self = False

        if move.get("self_buff"):
            is_self = True
            spec = dict(move["self_buff"])
            # If Carapax dorsal carapace is broken, Shell Guard is weakened
            def_mult = float(spec.get("def_multiplier", 1.5))
            dmg_red = float(spec.get("damage_reduction", 0.2))
            if self.enemy.body_part and self.enemy.body_part.broken:
                def_mult = 1.30
                dmg_red = 0.12
            effect = StatusEffect(
                id=spec["id"],
                name=spec["name"],
                remaining_turns=int(spec.get("duration", 2)),
                is_buff=True,
                def_multiplier=def_mult,
                damage_reduction=dmg_red,
                description=spec.get("description", ""),
            )
            self.enemy.add_or_refresh_status(effect)
            self.enemy.defending = True
            buff_name = effect.name
            logs.append(f"{self.enemy.name} locks its chitin plates — {move['name']} active!")
        else:
            hit_count = int(move.get("hits", 1))
            dmg_mult = float(move.get("hit_multiplier", move.get("damage_multiplier", 1.0)))
            # Frostfang broken cryo-glands weaken Cryo-Venom Bite & remove Frostbite secretion
            status_spec = move.get("status_effect")
            if (
                move.get("requires_intact_part_for_status")
                and self.enemy.body_part
                and self.enemy.body_part.broken
            ):
                dmg_mult *= 0.75
                status_spec = None

            for _ in range(hit_count):
                if not self.player.is_alive:
                    break
                hit = calculate_hit(
                    attacker=self.enemy,
                    defender=self.player,
                    damage_multiplier=dmg_mult,
                    crit_bonus=float(move.get("crit_bonus", 0.0)),
                    accuracy_bonus=0.04,
                    status_spec=status_spec,
                    rng=self.rng,
                )
                hits.append(hit)
                if not hit.is_evaded:
                    self.stats.damage_taken += hit.damage

            total_dmg = sum(h.damage for h in hits)
            any_crit = any(h.is_crit for h in hits)
            any_guard = any(h.was_defended for h in hits)
            statuses = [h.status_applied for h in hits if h.status_applied]

            if all(h.is_evaded for h in hits):
                logs.append(f"{self.enemy.name} strikes with {move['name']}, but {self.player.name} evades!")
            else:
                crit_txt = " CRITICAL!" if any_crit else ""
                guard_txt = " (GUARDED)" if any_guard else ""
                logs.append(f"{self.enemy.name} uses {move['name']} for {total_dmg} DMG!{crit_txt}{guard_txt}")
                for st in statuses:
                    logs.append(f"{self.player.name} is afflicted with {st}!")

        for m in logs:
            self._log(m)

        result = ActionResult(
            actor_side="enemy",
            actor_name=self.enemy.name,
            action_type="enemy_move",
            action_id=move_id,
            action_name=move["name"],
            animation=move["animation"],
            vfx=move["vfx"],
            sfx=move["sfx"],
            heavy_hit=bool(move.get("heavy_hit", False)) or any(h.is_crit for h in hits),
            ep_spent=ep_cost,
            hits=hits,
            buff_applied=buff_name,
            log_messages=logs,
            target_defeated=not self.player.is_alive,
            is_ranged_or_self=is_self,
        )
        self._advance_to_next_turn()
        return result

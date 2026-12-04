"""Ecological, behavior-driven Monster AI for ÉTRAVEN."""

from __future__ import annotations

import random
from typing import Optional

from src.combat.models import MonsterCombatant, PlayerCombatant


class MonsterAI:
    """Selects monster moves based on species ecology, health state, part integrity, and EP."""

    @staticmethod
    def choose_move(
        monster: MonsterCombatant,
        player: PlayerCombatant,
        rng: Optional[random.Random] = None,
    ) -> str:
        rand = rng or random
        archetype = monster.ai_archetype

        if archetype == "frostfang_predator":
            return MonsterAI._frostfang_ai(monster, player, rand)
        if archetype == "carapax_armored":
            return MonsterAI._carapax_ai(monster, player, rand)

        # Fallback: first affordable move
        for move_id, spec in monster.moves.items():
            if monster.ep >= int(spec.get("ep_cost", 0)):
                return move_id
        return next(iter(monster.moves.keys()))

    @staticmethod
    def _frostfang_ai(
        monster: MonsterCombatant,
        player: PlayerCombatant,
        rand: random.Random,
    ) -> str:
        """
        Frostfang Ecology: Aggressive pursuit predator.
        - Pressures with Rending Lunge and Cryo-Venom Bite to chill prey (Frostbite).
        - If sub-mandibular cryo-glands are intact and prey is not frostbitten, favors Cryo-Venom Bite.
        - When wounded (HP <= 55%), becomes territorial/frenzied and unleashes 2-hit Feral Pounce.
        """
        moves = monster.moves
        bite_cost = int(moves["cryo_bite"].get("ep_cost", 16))
        frenzy_cost = int(moves["predator_frenzy"].get("ep_cost", 18))
        glands_intact = not (monster.body_part and monster.body_part.broken)

        # Territorial wounded escalation
        if monster.hp_ratio <= 0.55:
            monster.enraged = True
            if monster.ep >= frenzy_cost and (monster.turns_taken % 2 == 1 or rand.random() < 0.55):
                return "predator_frenzy"
            if monster.ep >= bite_cost and rand.random() < 0.55:
                return "cryo_bite"
            return "rending_lunge"

        # Healthy stalking & chilling prey
        if glands_intact and not player.has_status("frostbite") and monster.ep >= bite_cost:
            if monster.turns_taken >= 1 and rand.random() < 0.68:
                return "cryo_bite"
        if monster.ep >= bite_cost and monster.turns_taken % 3 == 2:
            return "cryo_bite"
        if monster.ep >= frenzy_cost and player.hp_ratio < 0.45 and rand.random() < 0.5:
            return "predator_frenzy"
        return "rending_lunge"

    @staticmethod
    def _carapax_ai(
        monster: MonsterCombatant,
        player: PlayerCombatant,
        rand: random.Random,
    ) -> str:
        """
        Carapax Ecology: Armored defensive browser & juggernaut.
        - Periodically locks dorsal plates (Shell Guard) when unguarded and under pressure.
        - While Shell Guard is active, retaliates with crushing Carapace Slam.
        - If Dorsal Chitin Plate is shattered, fights more desperately with heavy slams & claw swipes.
        """
        moves = monster.moves
        guard_cost = int(moves["shell_guard"].get("ep_cost", 14))
        slam_cost = int(moves["tectonic_slam"].get("ep_cost", 20))
        shell_active = monster.has_status("shell_guard")
        shell_broken = bool(monster.body_part and monster.body_part.broken)

        # When protected by Shell Guard, capitalize with Carapace Slam!
        if shell_active:
            if monster.ep >= slam_cost and rand.random() < 0.78:
                return "tectonic_slam"
            return "crusher_swipe"

        # Fortify dorsal plates defensively if not active and shell is intact (or low HP)
        if monster.ep >= guard_cost:
            if not shell_broken and (monster.turns_taken == 1 or (monster.turns_taken % 3 == 1 and rand.random() < 0.75)):
                return "shell_guard"
            if not shell_broken and monster.hp_ratio < 0.55 and rand.random() < 0.50:
                return "shell_guard"

        # Heavy attack opportunity if player is not defending or shell is broken
        if monster.ep >= slam_cost:
            if shell_broken and rand.random() < 0.65:
                return "tectonic_slam"
            if not player.defending and monster.turns_taken >= 2 and rand.random() < 0.52:
                return "tectonic_slam"

        return "crusher_swipe"

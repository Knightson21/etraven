"""Unit & integration tests for the pure ÉTRAVEN Combat Engine."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.combat.battle_engine import BattleEngine
from src.core.data_loader import load_game_database


@pytest.fixture
def db():
    return load_game_database()


def _advance_to_player_turn(engine: BattleEngine) -> None:
    guard = 0
    while engine.phase == "enemy_turn" and guard < 10:
        engine.execute_enemy_turn()
        guard += 1
    assert engine.phase == "player_turn"


def test_speed_based_turn_order(db):
    # Frostfang SPD 21 > Player SPD ~20 -> Frostfang acts first
    ff_battle = BattleEngine(db, "frostfang", seed=12)
    assert ff_battle.phase == "enemy_turn"
    assert ff_battle.active_side == "enemy"
    preview = ff_battle.preview_turn_order(5)
    assert len(preview) == 5
    assert preview[0] == "enemy"
    assert "player" in preview

    # Carapax SPD 13 < Player SPD ~20 -> Player acts first
    cx_battle = BattleEngine(db, "carapax", seed=12)
    assert cx_battle.phase == "player_turn"
    assert cx_battle.active_side == "player"
    preview_cx = cx_battle.preview_turn_order(5)
    assert preview_cx[0] == "player"


def test_basic_attack_and_damage(db):
    engine = BattleEngine(db, "carapax", seed=42)
    start_hp = engine.enemy.hp
    res = engine.player_basic_attack()
    assert res.action_type == "attack"
    assert len(res.hits) == 1
    if not res.hits[0].is_evaded:
        assert res.hits[0].damage > 0
        assert engine.enemy.hp == start_hp - res.hits[0].damage


def test_all_three_techniques_and_ep_consumption(db):
    engine = BattleEngine(db, "carapax", seed=7)

    # 1. Power Slash (18 EP, heavy single hit)
    ep0 = engine.player.ep
    hp0 = engine.enemy.hp
    res_ps = engine.player_use_technique("power_slash")
    assert res_ps.ep_spent == 18
    assert engine.player.ep == ep0 - 18
    assert res_ps.heavy_hit is True
    assert len(res_ps.hits) == 1
    assert engine.enemy.hp < hp0

    # Cooldown prevents immediate reuse on next turn
    _advance_to_player_turn(engine)
    can_use, reason = engine.player.can_use_technique("power_slash")
    assert not can_use
    assert "Cooldown" in reason

    # 2. Rapid Strike (16 EP, 2 consecutive hits)
    ep1 = engine.player.ep
    res_rs = engine.player_use_technique("rapid_strike")
    assert res_rs.ep_spent == 16
    assert len(res_rs.hits) == 2
    assert engine.player.ep <= ep1 - 16 + 10  # accounting for next-turn regen if player went twice

    # 3. Defensive Stance (12 EP, applies Fortified buff)
    _advance_to_player_turn(engine)
    res_ds = engine.player_use_technique("defensive_stance")
    assert res_ds.ep_spent == 12
    assert res_ds.buff_applied == "Fortified"
    assert engine.player.has_status("fortified_stance")


def test_insufficient_ep_blocks_technique(db):
    engine = BattleEngine(db, "carapax", seed=5)
    engine.player.ep = 5
    ok, reason = engine.player.can_use_technique("power_slash")
    assert not ok
    assert "EP" in reason
    with pytest.raises(ValueError):
        engine.player_use_technique("power_slash")


def test_defend_mitigation_and_sword_passive(db):
    engine = BattleEngine(db, "frostfang", seed=3)
    _advance_to_player_turn(engine)
    engine.player.ep = 50
    res = engine.player_defend()
    assert engine.player.defending is True
    assert engine.player.counter_ready is True
    assert res.ep_restored == 8
    assert engine.player.ep >= 58

    # Enemy strike against defending player records was_defended=True
    if engine.phase == "enemy_turn":
        eres = engine.execute_enemy_turn()
        if eres.hits and not eres.hits[0].is_evaded:
            assert eres.hits[0].was_defended is True


def test_items_restore_hp_ep_and_cleanse(db):
    engine = BattleEngine(db, "carapax", seed=11)
    engine.player.hp = 100
    engine.player.ep = 20

    res_hp = engine.player_use_item("hemostatic_salve")
    assert res_hp.hp_restored == 75
    assert engine.player.hp == 175
    assert engine.player.get_item_slot("hemostatic_salve").quantity == 2

    _advance_to_player_turn(engine)
    ep_before = engine.player.ep
    res_ep = engine.player_use_item("adrenal_tonic")
    assert res_ep.ep_restored > 0
    assert engine.player.ep >= ep_before + res_ep.ep_restored


def test_biological_ai_frostfang_and_carapax(db):
    # Frostfang uses aggressive attacks & bites
    ff = BattleEngine(db, "frostfang", seed=99)
    ff_moves = set()
    for _ in range(8):
        if ff.phase == "enemy_turn":
            ff_moves.add(ff.execute_enemy_turn().action_id)
        elif ff.phase == "player_turn":
            ff.player_defend()
        else:
            break
    assert len(ff_moves) >= 2
    assert ff_moves.issubset({"rending_lunge", "cryo_bite", "predator_frenzy"})

    # Carapax uses Shell Guard and heavy attacks
    cx = BattleEngine(db, "carapax", seed=99)
    cx_moves = set()
    for _ in range(10):
        if cx.phase == "player_turn":
            cx.player_basic_attack()
        elif cx.phase == "enemy_turn":
            cx_moves.add(cx.execute_enemy_turn().action_id)
        else:
            break
    assert "shell_guard" in cx_moves
    assert len(cx_moves) >= 2


def test_victory_defeat_and_restart(db):
    # Victory path
    eng = BattleEngine(db, "frostfang", seed=21)
    _advance_to_player_turn(eng)
    eng.enemy.hp = 10
    res = eng.player_basic_attack()
    if not res.hits[0].is_evaded:
        assert eng.phase == "victory"
        assert len(eng.stats.materials_awarded) >= 3

    # Restart cleanly resets everything
    eng.reset()
    assert eng.player.hp == eng.player.max_hp
    assert eng.player.ep == eng.player.max_ep
    assert eng.enemy.hp == eng.enemy.max_hp
    assert eng.phase in ("player_turn", "enemy_turn")

    # Defeat path
    eng2 = BattleEngine(db, "frostfang", seed=22)
    eng2.player.hp = 1
    assert eng2.phase == "enemy_turn"
    for _ in range(5):
        if eng2.phase == "enemy_turn":
            eng2.execute_enemy_turn()
        elif eng2.phase == "player_turn":
            eng2.player_defend()
        if eng2.phase == "defeat":
            break
    assert eng2.phase == "defeat"

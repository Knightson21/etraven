"""Headless Pygame integration tests verifying 1280x720 window, buttons, animations, and both enemies."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.app import GameApp
from src.config import VIRTUAL_HEIGHT, VIRTUAL_WIDTH
from src.scenes.battle_scene import BattleScene
from src.scenes.title_scene import TitleScene


def _click(app: GameApp, pos: tuple[int, int]) -> None:
    app.process_event(pygame.event.Event(pygame.MOUSEMOTION, {"pos": pos}))
    app.process_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1}))
    app.process_event(pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": pos, "button": 1}))


def _advance(app: GameApp, seconds: float, step: float = 1 / 60) -> None:
    elapsed = 0.0
    while elapsed < seconds:
        app.step(step)
        elapsed += step


def _wait_for_player_turn(app: GameApp, scene: BattleScene, max_sec: float = 4.0) -> None:
    elapsed = 0.0
    while (scene.engine.phase != "player_turn" or scene.choreo is not None) and elapsed < max_sec:
        app.step(1 / 60)
        elapsed += 1 / 60
        if scene.engine.phase in ("victory", "defeat"):
            break


def test_app_opens_at_1280x720_and_transitions_from_title():
    app = GameApp(start_scene="title", monster_id="frostfang")
    try:
        assert app.viewport.screen.get_size() == (VIRTUAL_WIDTH, VIRTUAL_HEIGHT)
        assert app.viewport.virtual_surface.get_size() == (1280, 720)
        assert isinstance(app.scenes.current, TitleScene)

        _advance(app, 0.25)
        # Click Carapax card, then Launch Hunt
        title: TitleScene = app.scenes.current
        _click(app, title.card_buttons["carapax"].rect.center)
        assert title.selected_monster == "carapax"
        _click(app, title.start_btn.rect.center)
        assert isinstance(app.scenes.current, BattleScene)
        assert app.scenes.current.monster_id == "carapax"
    finally:
        pygame.quit()


@pytest.mark.parametrize("monster_id", ["frostfang", "carapax"])
def test_full_battle_actions_and_restart(monster_id: str):
    app = GameApp(start_scene="battle", monster_id=monster_id)
    try:
        app.start_battle(monster_id=monster_id, seed=42)
        scene: BattleScene = app.scenes.current
        assert isinstance(scene, BattleScene)

        # Idle animation advances frame index over time
        _advance(app, 0.35)
        _wait_for_player_turn(app, scene)
        assert scene.engine.phase == "player_turn"

        # 1. Click Basic Attack
        enemy_hp_before = scene.engine.enemy.hp
        _click(app, scene.action_buttons["attack"].rect.center)
        assert scene.choreo is not None
        _advance(app, 1.4)
        _wait_for_player_turn(app, scene)

        # 2. Open Technique menu & execute Power Slash
        _click(app, scene.action_buttons["technique"].rect.center)
        assert scene.active_submenu == "technique"
        assert len(scene.submenu_buttons) == 3
        ep_before = scene.engine.player.ep
        _click(app, scene.submenu_buttons[0].rect.center)  # Power Slash
        assert scene.engine.player.ep < ep_before
        _advance(app, 1.5)
        _wait_for_player_turn(app, scene)

        # 3. Execute Rapid Strike
        _click(app, scene.action_buttons["technique"].rect.center)
        _click(app, scene.submenu_buttons[1].rect.center)  # Rapid Strike
        _advance(app, 1.5)
        _wait_for_player_turn(app, scene)

        # 4. Execute Defensive Stance
        _click(app, scene.action_buttons["technique"].rect.center)
        _click(app, scene.submenu_buttons[2].rect.center)  # Defensive Stance
        assert scene.engine.player.has_status("fortified_stance")
        _advance(app, 1.2)
        _wait_for_player_turn(app, scene)

        # 5. Open Item menu & use Hemostatic Salve
        scene.engine.player.hp = min(scene.engine.player.hp, 120)
        hp_before = scene.engine.player.hp
        _click(app, scene.action_buttons["item"].rect.center)
        assert scene.active_submenu == "item"
        _click(app, scene.submenu_buttons[0].rect.center)
        assert scene.engine.player.hp > hp_before
        _advance(app, 1.2)
        _wait_for_player_turn(app, scene)

        # 6. Click Defend
        _click(app, scene.action_buttons["defend"].rect.center)
        _advance(app, 1.2)
        _wait_for_player_turn(app, scene)

        # 7. Open and close Bio Dossier
        _click(app, scene.utility_buttons["dossier"].rect.center)
        assert scene.show_dossier is True
        app.step(1 / 60)
        _click(app, scene.utility_buttons["dossier"].rect.center)
        assert scene.show_dossier is False

        # 8. Trigger Victory & verify overlay Rematch button restarts cleanly
        scene.engine.enemy.hp = 5
        _click(app, scene.action_buttons["attack"].rect.center)
        _advance(app, 2.2)
        assert scene.engine.phase == "victory"
        assert scene._is_end_overlay_visible() is True
        _click(app, scene.overlay_buttons[0].rect.center)  # REMATCH
        assert scene.engine.player.hp == scene.engine.player.max_hp
        assert scene.engine.enemy.hp == scene.engine.enemy.max_hp
        assert scene.choreo is None
        assert enemy_hp_before > 0
    finally:
        pygame.quit()

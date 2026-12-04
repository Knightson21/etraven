"""Main GameApp coordinator tying Viewport, Data, Assets, Audio, and Scenes together."""

from __future__ import annotations

import pygame

from src.config import MAX_DT, TARGET_FPS
from src.core.asset_manager import AssetManager
from src.core.audio_manager import AudioManager
from src.core.data_loader import GameDatabase, load_game_database
from src.core.scene_manager import SceneManager
from src.core.viewport import Viewport
from src.scenes.battle_scene import BattleScene
from src.scenes.title_scene import TitleScene


class GameApp:
    """Top-level ÉTRAVEN application host."""

    def __init__(self, start_scene: str = "title", monster_id: str = "frostfang") -> None:
        pygame.init()
        self.viewport = Viewport(start_fullscreen=False)
        self.db: GameDatabase = load_game_database()
        self.assets = AssetManager()
        self.audio = AudioManager()
        self.audio.preload()
        self.scenes = SceneManager()
        self.clock = pygame.time.Clock()
        self.running: bool = True

        if start_scene == "battle":
            self.start_battle(monster_id)
        else:
            self.open_title(monster_id)

    def open_title(self, initial_monster: str = "frostfang") -> None:
        self.scenes.switch_to(TitleScene(self, initial_monster=initial_monster))

    def start_battle(self, monster_id: str = "frostfang", seed: int | None = None) -> None:
        self.scenes.switch_to(BattleScene(self, monster_id=monster_id, seed=seed))

    def process_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
            return
        if event.type == pygame.VIDEORESIZE:
            self.viewport.handle_resize(event.w, event.h)
            return
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_F11 or (event.key == pygame.K_RETURN and (event.mod & pygame.KMOD_ALT)):
                self.viewport.toggle_fullscreen()
                return

        # Remap physical window mouse coordinates into fixed 1280x720 virtual space
        if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            mapped_pos = self.viewport.window_to_virtual(event.pos)
            attrs = dict(event.dict)
            attrs["pos"] = mapped_pos
            event = pygame.event.Event(event.type, attrs)

        self.scenes.handle_event(event)

    def step(self, dt: float) -> None:
        clamped_dt = min(MAX_DT, max(0.0, dt))
        self.scenes.update(clamped_dt)
        self.scenes.render(self.viewport.virtual_surface)
        self.viewport.present()

    def run(self) -> None:
        try:
            while self.running:
                dt = self.clock.tick(TARGET_FPS) / 1000.0
                for event in pygame.event.get():
                    self.process_event(event)
                if not self.running:
                    break
                self.step(dt)
        finally:
            pygame.quit()

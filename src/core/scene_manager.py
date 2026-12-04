"""Scene lifecycle interface and SceneManager."""

from __future__ import annotations

from typing import Optional

import pygame


class Scene:
    """Base class for all ÉTRAVEN scenes."""

    def __init__(self, app: "GameApp") -> None:  # noqa: F821
        self.app = app

    def on_enter(self) -> None:
        """Called when the scene becomes active."""

    def on_exit(self) -> None:
        """Called before transitioning away from this scene."""

    def handle_event(self, event: pygame.event.Event) -> None:
        """Process a Pygame event (mouse coords already mapped to 1280x720)."""

    def update(self, dt: float) -> None:
        """Advance scene logic and animations by dt seconds."""

    def render(self, surface: pygame.Surface) -> None:
        """Render the scene onto the 1280x720 virtual surface."""


class SceneManager:
    """Manages active scene switching and delegation."""

    def __init__(self) -> None:
        self.current: Optional[Scene] = None

    def switch_to(self, scene: Scene) -> None:
        if self.current is not None:
            self.current.on_exit()
        self.current = scene
        self.current.on_enter()

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.current is not None:
            self.current.handle_event(event)

    def update(self, dt: float) -> None:
        if self.current is not None:
            self.current.update(dt)

    def render(self, surface: pygame.Surface) -> None:
        if self.current is not None:
            self.current.render(surface)

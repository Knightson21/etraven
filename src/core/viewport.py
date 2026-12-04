"""Aspect-ratio preserving 1280x720 virtual viewport with fullscreen & mouse mapping."""

from __future__ import annotations

import sys
from typing import Tuple

import pygame

from src.config import GAME_TITLE, ICONS_DIR, VIRTUAL_HEIGHT, VIRTUAL_SIZE, VIRTUAL_WIDTH


def _enable_windows_dpi_awareness() -> None:
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


class Viewport:
    """Renders all gameplay onto a fixed 1280x720 surface and scales cleanly to any window."""

    def __init__(self, start_fullscreen: bool = False) -> None:
        _enable_windows_dpi_awareness()
        self.virtual_size: Tuple[int, int] = VIRTUAL_SIZE
        self.fullscreen: bool = start_fullscreen
        self.windowed_size: Tuple[int, int] = VIRTUAL_SIZE
        self.screen: pygame.Surface = self._create_display(VIRTUAL_SIZE, fullscreen=start_fullscreen)
        self.virtual_surface = pygame.Surface(self.virtual_size, pygame.SRCALPHA).convert_alpha()
        self.render_rect = pygame.Rect(0, 0, VIRTUAL_WIDTH, VIRTUAL_HEIGHT)
        self.scale: float = 1.0
        self._recalculate_layout()
        pygame.display.set_caption(GAME_TITLE)
        icon_path = ICONS_DIR / "icon_attack.png"
        if icon_path.exists():
            try:
                pygame.display.set_icon(pygame.image.load(str(icon_path)))
            except pygame.error:
                pass

    def _create_display(self, size: Tuple[int, int], fullscreen: bool) -> pygame.Surface:
        if fullscreen:
            return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        return pygame.display.set_mode(size, pygame.RESIZABLE)

    def _recalculate_layout(self) -> None:
        win_w, win_h = self.screen.get_size()
        if win_w <= 0 or win_h <= 0:
            self.scale = 1.0
            self.render_rect = pygame.Rect(0, 0, VIRTUAL_WIDTH, VIRTUAL_HEIGHT)
            return
        scale_x = win_w / VIRTUAL_WIDTH
        scale_y = win_h / VIRTUAL_HEIGHT
        self.scale = min(scale_x, scale_y)
        draw_w = max(1, int(round(VIRTUAL_WIDTH * self.scale)))
        draw_h = max(1, int(round(VIRTUAL_HEIGHT * self.scale)))
        offset_x = (win_w - draw_w) // 2
        offset_y = (win_h - draw_h) // 2
        self.render_rect = pygame.Rect(offset_x, offset_y, draw_w, draw_h)

    def handle_resize(self, width: int, height: int) -> None:
        if not self.fullscreen:
            safe_w = max(640, width)
            safe_h = max(360, height)
            self.windowed_size = (safe_w, safe_h)
            self.screen = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)
        self._recalculate_layout()

    def toggle_fullscreen(self) -> None:
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.screen = self._create_display((0, 0), fullscreen=True)
        else:
            self.screen = self._create_display(self.windowed_size, fullscreen=False)
        self._recalculate_layout()

    def window_to_virtual(self, pos: Tuple[int, int]) -> Tuple[int, int]:
        """Convert physical window coordinates to 1280x720 virtual canvas coordinates."""
        vx = (pos[0] - self.render_rect.x) / max(self.scale, 1e-6)
        vy = (pos[1] - self.render_rect.y) / max(self.scale, 1e-6)
        return (int(round(vx)), int(round(vy)))

    def present(self) -> None:
        """Blit the 1280x720 virtual canvas onto the display with 16:9 letterboxing."""
        self.screen.fill((6, 9, 15))
        if self.render_rect.size == self.virtual_size:
            self.screen.blit(self.virtual_surface, self.render_rect.topleft)
        else:
            scaled = pygame.transform.smoothscale(self.virtual_surface, self.render_rect.size)
            self.screen.blit(scaled, self.render_rect.topleft)
        pygame.display.flip()

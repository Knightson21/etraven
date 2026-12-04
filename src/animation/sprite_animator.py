"""Reusable delta-time frame-based SpriteAnimator with hit-flash and combat motion."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import pygame


@dataclass
class AnimationClip:
    name: str
    frames: List[pygame.Surface]
    frame_duration: float = 0.11
    loop: bool = True


class SpriteAnimator:
    """Delta-time-driven multi-state sprite animator with pivot placement and hit flash."""

    def __init__(
        self,
        clips: Dict[str, AnimationClip],
        pivot: Tuple[int, int],
        default_state: str = "idle",
    ) -> None:
        self.clips = clips
        self.pivot = pivot
        self.default_state = default_state
        self.state: str = default_state
        self.frame_index: int = 0
        self.elapsed: float = 0.0
        self.finished: bool = False
        self.hold_last_frame: bool = False

        # Combat visual feedback offsets
        self.offset_x: float = 0.0
        self.offset_y: float = 0.0
        self.flash_timer: float = 0.0
        self.flash_color: Tuple[int, int, int] = (255, 255, 255)

    def play(self, state: str, force_restart: bool = False, hold_last: bool = False) -> None:
        if state not in self.clips:
            state = self.default_state
        if self.state == state and not force_restart and not self.finished:
            return
        self.state = state
        self.frame_index = 0
        self.elapsed = 0.0
        self.finished = False
        self.hold_last_frame = hold_last

    def trigger_flash(self, duration: float = 0.14, color: Tuple[int, int, int] = (255, 255, 255)) -> None:
        self.flash_timer = max(self.flash_timer, duration)
        self.flash_color = color

    def update(self, dt: float) -> None:
        if self.flash_timer > 0.0:
            self.flash_timer = max(0.0, self.flash_timer - dt)

        clip = self.clips.get(self.state)
        if not clip or not clip.frames:
            return
        if self.finished:
            return

        self.elapsed += dt
        while self.elapsed >= clip.frame_duration:
            self.elapsed -= clip.frame_duration
            if self.frame_index + 1 < len(clip.frames):
                self.frame_index += 1
            elif clip.loop:
                self.frame_index = 0
            else:
                self.finished = True
                if not self.hold_last_frame and self.state != self.default_state:
                    self.play(self.default_state, force_restart=True)
                break

    @property
    def current_surface(self) -> pygame.Surface:
        clip = self.clips[self.state]
        idx = min(self.frame_index, len(clip.frames) - 1)
        return clip.frames[idx]

    def draw(
        self,
        target: pygame.Surface,
        anchor_pos: Tuple[float, float],
        camera_offset: Tuple[int, int] = (0, 0),
    ) -> pygame.Rect:
        """Draw the current frame aligned by its ground pivot point."""
        frame = self.current_surface
        draw_x = int(round(anchor_pos[0] + self.offset_x - self.pivot[0] + camera_offset[0]))
        draw_y = int(round(anchor_pos[1] + self.offset_y - self.pivot[1] + camera_offset[1]))

        if self.flash_timer > 0.0:
            tinted = frame.copy()
            tinted.fill((*self.flash_color, 0), special_flags=pygame.BLEND_RGBA_ADD)
            target.blit(tinted, (draw_x, draw_y))
        else:
            target.blit(frame, (draw_x, draw_y))

        return pygame.Rect(draw_x, draw_y, frame.get_width(), frame.get_height())

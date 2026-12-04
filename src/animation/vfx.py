"""Combat VFX sprites, floating damage numbers, hitstop, screen shake, and animated meters."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import List, Tuple

import pygame


class VFXInstance:
    """One-shot animated battle visual effect sprite."""

    def __init__(
        self,
        frames: List[pygame.Surface],
        center_pos: Tuple[float, float],
        frame_duration: float = 0.055,
        scale: float = 1.0,
    ) -> None:
        self.frames = frames
        self.center_pos = center_pos
        self.frame_duration = frame_duration
        self.scale = scale
        self.elapsed = 0.0
        self.index = 0
        self.alive = True

    def update(self, dt: float) -> None:
        if not self.alive:
            return
        self.elapsed += dt
        while self.elapsed >= self.frame_duration:
            self.elapsed -= self.frame_duration
            self.index += 1
            if self.index >= len(self.frames):
                self.alive = False
                return

    def draw(self, surface: pygame.Surface, camera_offset: Tuple[int, int] = (0, 0)) -> None:
        if not self.alive or not self.frames:
            return
        frame = self.frames[min(self.index, len(self.frames) - 1)]
        if abs(self.scale - 1.0) > 0.02:
            nw = max(1, int(frame.get_width() * self.scale))
            nh = max(1, int(frame.get_height() * self.scale))
            frame = pygame.transform.smoothscale(frame, (nw, nh))
        rect = frame.get_rect(
            center=(int(self.center_pos[0] + camera_offset[0]), int(self.center_pos[1] + camera_offset[1]))
        )
        surface.blit(frame, rect)


class FloatingText:
    """Crisp outlined floating damage/heal/status popup."""

    def __init__(
        self,
        text: str,
        pos: Tuple[float, float],
        color: Tuple[int, int, int],
        font: pygame.font.Font,
        duration: float = 1.05,
        vy: float = -78.0,
        subtext: str = "",
        sub_font: pygame.font.Font | None = None,
    ) -> None:
        self.text = text
        self.subtext = subtext
        self.x = float(pos[0])
        self.y = float(pos[1])
        self.color = color
        self.font = font
        self.sub_font = sub_font or font
        self.duration = duration
        self.elapsed = 0.0
        self.vy = vy
        self.alive = True

    def update(self, dt: float) -> None:
        self.elapsed += dt
        if self.elapsed >= self.duration:
            self.alive = False
            return
        # Fast upward pop, then settle
        damp = max(0.15, 1.0 - (self.elapsed / self.duration))
        self.y += self.vy * damp * dt

    def draw(self, surface: pygame.Surface, camera_offset: Tuple[int, int] = (0, 0)) -> None:
        if not self.alive:
            return
        progress = self.elapsed / self.duration
        alpha = 255 if progress < 0.65 else int(255 * max(0.0, (1.0 - progress) / 0.35))
        # Subtle pop-in scale in first 0.12s
        cx = int(self.x + camera_offset[0])
        cy = int(self.y + camera_offset[1])

        _draw_outlined_text(surface, self.text, self.font, (cx, cy), self.color, alpha=alpha, center=True)
        if self.subtext:
            _draw_outlined_text(
                surface,
                self.subtext,
                self.sub_font,
                (cx, cy - self.font.get_height() // 2 - 12),
                (255, 224, 98),
                alpha=alpha,
                center=True,
            )


def _draw_outlined_text(
    surface: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    pos: Tuple[int, int],
    color: Tuple[int, int, int],
    outline_color: Tuple[int, int, int] = (14, 18, 26),
    alpha: int = 255,
    center: bool = False,
) -> None:
    fg = font.render(text, True, color)
    bg = font.render(text, True, outline_color)
    if alpha < 255:
        fg.set_alpha(alpha)
        bg.set_alpha(alpha)
    w, h = fg.get_size()
    x = pos[0] - w // 2 if center else pos[0]
    y = pos[1] - h // 2 if center else pos[1]
    for ox, oy in [(-2, 0), (2, 0), (0, -2), (0, 2), (-2, -2), (2, -2), (-2, 2), (2, 2)]:
        surface.blit(bg, (x + ox, y + oy))
    surface.blit(fg, (x, y))


class CameraFeedback:
    """Manages brief impact hitstop pauses and damped screen shake for heavy hits."""

    def __init__(self) -> None:
        self.hitstop_timer: float = 0.0
        self.shake_timer: float = 0.0
        self.shake_duration: float = 0.0
        self.shake_intensity: float = 0.0
        self.offset: Tuple[int, int] = (0, 0)

    def trigger_hitstop(self, duration: float = 0.07) -> None:
        self.hitstop_timer = max(self.hitstop_timer, duration)

    def trigger_shake(self, intensity: float = 10.0, duration: float = 0.24) -> None:
        self.shake_intensity = max(self.shake_intensity, intensity)
        self.shake_timer = max(self.shake_timer, duration)
        self.shake_duration = max(self.shake_duration, duration)

    def update(self, dt: float) -> float:
        """Update shake/hitstop; returns effective dt for world animations (0 during hitstop)."""
        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            factor = self.shake_timer / max(0.001, self.shake_duration)
            mag = self.shake_intensity * factor
            self.offset = (
                int(round(random.uniform(-mag, mag))),
                int(round(random.uniform(-mag * 0.65, mag * 0.65))),
            )
            if self.shake_timer == 0.0:
                self.offset = (0, 0)
                self.shake_intensity = 0.0
                self.shake_duration = 0.0
        else:
            self.offset = (0, 0)

        if self.hitstop_timer > 0.0:
            self.hitstop_timer = max(0.0, self.hitstop_timer - dt)
            return 0.0
        return dt


@dataclass
class AnimatedMeter:
    """Smoothly interpolates current & trailing values for HP/EP/Part bars."""

    display_value: float
    trail_value: float
    max_value: float

    def sync(self, target_value: float, max_value: float, dt: float) -> None:
        self.max_value = max(1.0, float(max_value))
        target = max(0.0, min(self.max_value, float(target_value)))
        speed = max(25.0, self.max_value * 1.9)
        if self.display_value > target:
            self.display_value = max(target, self.display_value - speed * dt)
        elif self.display_value < target:
            self.display_value = min(target, self.display_value + speed * dt)

        trail_speed = max(16.0, self.max_value * 0.72)
        if self.trail_value > self.display_value:
            self.trail_value = max(self.display_value, self.trail_value - trail_speed * dt)
        else:
            self.trail_value = self.display_value

    def snap(self, value: float, max_value: float) -> None:
        self.max_value = max(1.0, float(max_value))
        self.display_value = float(value)
        self.trail_value = float(value)

    @property
    def ratio(self) -> float:
        return max(0.0, min(1.0, self.display_value / max(1.0, self.max_value)))

    @property
    def trail_ratio(self) -> float:
        return max(0.0, min(1.0, self.trail_value / max(1.0, self.max_value)))

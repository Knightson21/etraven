"""Cel-shaded browser-RPG UI widgets: interactive buttons, panels, bars, and text."""

from __future__ import annotations

from typing import Optional, Tuple

import pygame

from src.animation.vfx import AnimatedMeter
from src.config import COLORS


def draw_text_shadow(
    surface: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    pos: Tuple[int, int],
    color: Tuple[int, int, int] = COLORS["text_white"],
    shadow_color: Tuple[int, int, int] = (10, 14, 22),
    center: bool = False,
    right: bool = False,
) -> pygame.Rect:
    fg = font.render(text, True, color)
    sh = font.render(text, True, shadow_color)
    rect = fg.get_rect()
    if center:
        rect.center = pos
    elif right:
        rect.topright = pos
    else:
        rect.topleft = pos
    surface.blit(sh, (rect.x + 2, rect.y + 2))
    surface.blit(fg, rect)
    return rect


def draw_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    bg_color: Tuple[int, int, int] = COLORS["hud_panel"],
    border_color: Tuple[int, int, int] = COLORS["hud_accent_dim"],
    outer_outline: Tuple[int, int, int] = COLORS["outline"],
    radius: int = 10,
    top_highlight: bool = True,
) -> None:
    """Draw a crisp Ninja Saga-inspired beveled anime RPG panel."""
    pygame.draw.rect(surface, outer_outline, rect.inflate(4, 4), border_radius=radius + 2)
    pygame.draw.rect(surface, bg_color, rect, border_radius=radius)
    if top_highlight and rect.height >= 24:
        hi = pygame.Rect(rect.x + 3, rect.y + 3, rect.width - 6, min(14, rect.height // 3))
        hi_surf = pygame.Surface(hi.size, pygame.SRCALPHA)
        pygame.draw.rect(hi_surf, (255, 255, 255, 18), hi_surf.get_rect(), border_radius=max(2, radius - 3))
        surface.blit(hi_surf, hi.topleft)
    pygame.draw.rect(surface, border_color, rect, width=2, border_radius=radius)


def draw_meter_bar(
    surface: pygame.Surface,
    rect: pygame.Rect,
    meter: AnimatedMeter,
    fill_color: Tuple[int, int, int],
    label: str,
    value_text: str,
    font: pygame.font.Font,
    trail_color: Tuple[int, int, int] = (244, 224, 152),
) -> None:
    """Draw a glossy cel-shaded HP/EP/Part bar with smooth animated drain trail."""
    pygame.draw.rect(surface, COLORS["outline"], rect.inflate(4, 4), border_radius=7)
    pygame.draw.rect(surface, (16, 22, 34), rect, border_radius=6)

    inner = rect.inflate(-4, -4)
    if inner.width > 0 and inner.height > 0:
        trail_w = int(round(inner.width * meter.trail_ratio))
        if trail_w > 0:
            pygame.draw.rect(
                surface,
                trail_color,
                pygame.Rect(inner.x, inner.y, trail_w, inner.height),
                border_radius=4,
            )
        fill_w = int(round(inner.width * meter.ratio))
        if fill_w > 0:
            fill_rect = pygame.Rect(inner.x, inner.y, fill_w, inner.height)
            pygame.draw.rect(surface, fill_color, fill_rect, border_radius=4)
            # Glossy top strip
            gloss = pygame.Rect(fill_rect.x, fill_rect.y, fill_rect.width, max(2, fill_rect.height // 3))
            gloss_surf = pygame.Surface(gloss.size, pygame.SRCALPHA)
            pygame.draw.rect(gloss_surf, (255, 255, 255, 65), gloss_surf.get_rect(), border_radius=3)
            surface.blit(gloss_surf, gloss.topleft)

    pygame.draw.rect(surface, (90, 110, 140), rect, width=1, border_radius=6)
    if label:
        draw_text_shadow(surface, label, font, (rect.x + 8, rect.y + (rect.height - font.get_height()) // 2), COLORS["text_white"])
    if value_text:
        draw_text_shadow(
            surface,
            value_text,
            font,
            (rect.right - 8, rect.y + (rect.height - font.get_height()) // 2),
            COLORS["text_white"],
            right=True,
        )


def hp_color_for_ratio(ratio: float) -> Tuple[int, int, int]:
    if ratio > 0.50:
        return COLORS["hp_green"]
    if ratio > 0.25:
        return COLORS["hp_yellow"]
    return COLORS["hp_red"]


class RPGButton:
    """Interactive cel-shaded button with Normal, Hover, Selected, and Disabled visual states."""

    def __init__(
        self,
        rect: pygame.Rect,
        label: str,
        action_id: str,
        subtitle: str = "",
        badge_text: str = "",
        hotkey: str = "",
        icon: Optional[pygame.Surface] = None,
        accent_color: Tuple[int, int, int] = COLORS["btn_normal"],
        tooltip: str = "",
    ) -> None:
        self.rect = rect
        self.label = label
        self.action_id = action_id
        self.subtitle = subtitle
        self.badge_text = badge_text
        self.hotkey = hotkey
        self.icon = icon
        self.accent_color = accent_color
        self.tooltip = tooltip

        self.hovered: bool = False
        self.selected: bool = False
        self.disabled: bool = False
        self.disabled_reason: str = ""

    def update_hover(self, mouse_pos: Tuple[int, int]) -> bool:
        """Update hover state; returns True on rising edge (newly hovered)."""
        was_hovered = self.hovered
        self.hovered = (not self.disabled) and self.rect.collidepoint(mouse_pos)
        return self.hovered and not was_hovered

    def is_clicked(self, event: pygame.event.Event) -> bool:
        if self.disabled:
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return self.rect.collidepoint(event.pos)
        return False

    def draw(
        self,
        surface: pygame.Surface,
        title_font: pygame.font.Font,
        sub_font: pygame.font.Font,
    ) -> None:
        if self.disabled:
            bg = COLORS["btn_disabled"]
            border = (64, 72, 88)
            text_col = (128, 138, 156)
        elif self.selected:
            bg = COLORS["btn_selected"]
            border = (255, 232, 148)
            text_col = COLORS["text_dark"]
        elif self.hovered:
            bg = tuple(min(255, c + 24) for c in self.accent_color)
            border = COLORS["hud_accent"]
            text_col = COLORS["text_white"]
        else:
            bg = self.accent_color
            border = (118, 142, 178)
            text_col = COLORS["text_white"]

        draw_rect = self.rect.move(0, -1) if self.hovered and not self.disabled else self.rect
        pygame.draw.rect(surface, COLORS["outline"], draw_rect.inflate(4, 4), border_radius=10)
        pygame.draw.rect(surface, bg, draw_rect, border_radius=9)

        # Glossy top highlight band (signature browser anime RPG button look)
        if not self.disabled:
            gloss = pygame.Rect(draw_rect.x + 3, draw_rect.y + 3, draw_rect.width - 6, max(6, draw_rect.height // 3))
            gsurf = pygame.Surface(gloss.size, pygame.SRCALPHA)
            pygame.draw.rect(gsurf, (255, 255, 255, 36 if self.hovered else 24), gsurf.get_rect(), border_radius=6)
            surface.blit(gsurf, gloss.topleft)

        pygame.draw.rect(surface, border, draw_rect, width=2, border_radius=9)

        content_x = draw_rect.x + 10
        if self.icon is not None:
            ic_y = draw_rect.centery - self.icon.get_height() // 2
            ic_surf = self.icon
            if self.disabled:
                ic_surf = self.icon.copy()
                ic_surf.set_alpha(110)
            surface.blit(ic_surf, (content_x, ic_y))
            content_x += self.icon.get_width() + 10

        sub_line = self.disabled_reason if (self.disabled and self.disabled_reason) else self.subtitle
        if sub_line:
            lbl_y = draw_rect.y + 8
            if self.selected:
                lbl_s = title_font.render(self.label, True, text_col)
                surface.blit(lbl_s, (content_x, lbl_y))
                sub_s = sub_font.render(sub_line, True, (40, 34, 24))
                surface.blit(sub_s, (content_x, lbl_y + title_font.get_height() + 1))
            else:
                draw_text_shadow(surface, self.label, title_font, (content_x, lbl_y), text_col)
                sub_col = (224, 128, 128) if self.disabled else COLORS["text_muted"]
                draw_text_shadow(surface, sub_line, sub_font, (content_x, lbl_y + title_font.get_height() + 1), sub_col)
        else:
            lbl_y = draw_rect.centery - title_font.get_height() // 2
            if self.selected:
                lbl_s = title_font.render(self.label, True, text_col)
                surface.blit(lbl_s, (content_x, lbl_y))
            else:
                draw_text_shadow(surface, self.label, title_font, (content_x, lbl_y), text_col)

        # Optional badge (e.g., EP cost or item quantity)
        if self.badge_text:
            badge_surf = sub_font.render(self.badge_text, True, COLORS["text_white"] if not self.disabled else (140, 148, 162))
            bw = badge_surf.get_width() + 12
            bh = badge_surf.get_height() + 6
            brect = pygame.Rect(draw_rect.right - bw - 8, draw_rect.y + 8, bw, bh)
            bcol = (26, 36, 54) if not self.selected else (84, 52, 14)
            pygame.draw.rect(surface, bcol, brect, border_radius=6)
            pygame.draw.rect(surface, border, brect, width=1, border_radius=6)
            surface.blit(badge_surf, (brect.x + 6, brect.y + 3))

        # Optional hotkey chip
        if self.hotkey:
            hk = sub_font.render(self.hotkey, True, (220, 230, 244))
            hr = pygame.Rect(draw_rect.right - hk.get_width() - 12, draw_rect.bottom - hk.get_height() - 7, hk.get_width() + 8, hk.get_height() + 3)
            pygame.draw.rect(surface, (18, 26, 40), hr, border_radius=4)
            surface.blit(hk, (hr.x + 4, hr.y + 1))


def wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if font.size(candidate)[0] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines

"""Centralized image, sprite-sheet, and font loader with safe fallback surfaces."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

import pygame

from src.config import ASSETS_DIR, BACKGROUNDS_DIR, EFFECTS_DIR, ICONS_DIR, SPRITES_DIR


class AssetManager:
    """Loads, slices, and caches transparent PNG sprite sheets, icons, backgrounds, and fonts."""

    def __init__(self, assets_root: Path = ASSETS_DIR) -> None:
        self.assets_root = assets_root
        self._images: Dict[str, pygame.Surface] = {}
        self._sheets: Dict[Tuple[str, int, int], List[pygame.Surface]] = {}
        self._fonts: Dict[Tuple[int, bool], pygame.font.Font] = {}
        self._font_name = self._pick_font_name()

    @staticmethod
    def _pick_font_name() -> str:
        available = set(pygame.font.get_fonts())
        preferred = [
            "dejavusans",
            "liberationsans",
            "ubuntu",
            "notosans",
            "segoeui",
            "arial",
            "freesans",
        ]
        for name in preferred:
            if name in available:
                return name
        return ""

    def get_font(self, size: int, bold: bool = False) -> pygame.font.Font:
        key = (size, bold)
        if key not in self._fonts:
            if self._font_name:
                self._fonts[key] = pygame.font.SysFont(self._font_name, size, bold=bold)
            else:
                self._fonts[key] = pygame.font.Font(None, size)
        return self._fonts[key]

    def _make_fallback(self, size: Tuple[int, int], label: str) -> pygame.Surface:
        surf = pygame.Surface(size, pygame.SRCALPHA)
        surf.fill((60, 40, 70, 220))
        pygame.draw.rect(surf, (236, 178, 66), surf.get_rect(), 3)
        font = self.get_font(14, bold=True)
        txt = font.render(label[:14], True, (245, 245, 250))
        surf.blit(txt, (8, size[1] // 2 - txt.get_height() // 2))
        return surf

    def load_image(self, path: Path, fallback_size: Tuple[int, int] = (64, 64)) -> pygame.Surface:
        key = str(path.resolve())
        if key not in self._images:
            if path.exists():
                raw = pygame.image.load(str(path))
                try:
                    surf = raw.convert_alpha()
                except pygame.error:
                    surf = raw
                self._images[key] = surf
            else:
                self._images[key] = self._make_fallback(fallback_size, path.stem)
        return self._images[key]

    def load_sprite_sheet(
        self,
        path: Path,
        frame_width: int,
        frame_height: int,
    ) -> List[pygame.Surface]:
        """Slice a horizontal transparent PNG strip into individual frame surfaces."""
        key = (str(path.resolve()), frame_width, frame_height)
        if key in self._sheets:
            return self._sheets[key]

        sheet = self.load_image(path, fallback_size=(frame_width, frame_height))
        sheet_w, sheet_h = sheet.get_size()
        count = max(1, sheet_w // frame_width)
        frames: List[pygame.Surface] = []
        for idx in range(count):
            frame = pygame.Surface((frame_width, frame_height), pygame.SRCALPHA)
            src_rect = pygame.Rect(
                idx * frame_width,
                0,
                min(frame_width, sheet_w - idx * frame_width),
                min(frame_height, sheet_h),
            )
            frame.blit(sheet, (0, 0), src_rect)
            frames.append(frame)
        self._sheets[key] = frames
        return frames

    def get_background(self, name: str) -> pygame.Surface:
        return self.load_image(BACKGROUNDS_DIR / f"{name}.png", fallback_size=(1280, 720))

    def get_icon(self, name: str, size: Tuple[int, int] | None = None) -> pygame.Surface:
        surf = self.load_image(ICONS_DIR / f"{name}.png", fallback_size=(56, 56))
        if size is not None and surf.get_size() != size:
            cache_key = f"__scaled_icon_{name}_{size[0]}x{size[1]}"
            if cache_key not in self._images:
                self._images[cache_key] = pygame.transform.smoothscale(surf, size)
            return self._images[cache_key]
        return surf

    def get_vfx_frames(self, name: str, frame_size: Tuple[int, int] = (220, 220)) -> List[pygame.Surface]:
        return self.load_sprite_sheet(EFFECTS_DIR / f"{name}.png", frame_size[0], frame_size[1])

    def get_entity_frames(
        self,
        sprite_subpath: str,
        state: str,
        frame_size: Tuple[int, int],
    ) -> List[pygame.Surface]:
        path = SPRITES_DIR / sprite_subpath / f"{state}.png"
        return self.load_sprite_sheet(path, frame_size[0], frame_size[1])

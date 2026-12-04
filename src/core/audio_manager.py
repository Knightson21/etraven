"""Sound effects manager with graceful headless/no-audio fallback."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import pygame

from src.config import AUDIO_DIR


class AudioManager:
    """Manages combat and UI WAV sound effects safely across all environments."""

    def __init__(self, audio_dir: Path = AUDIO_DIR) -> None:
        self.audio_dir = audio_dir
        self.muted: bool = False
        self.enabled: bool = False
        self._sounds: Dict[str, pygame.mixer.Sound] = {}
        self._init_mixer()

    def _init_mixer(self) -> None:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.enabled = True
        except pygame.error:
            self.enabled = False

    def preload(self) -> None:
        if not self.enabled or not self.audio_dir.exists():
            return
        for wav in self.audio_dir.glob("*.wav"):
            try:
                self._sounds[wav.stem] = pygame.mixer.Sound(str(wav))
            except pygame.error:
                continue

    def play(self, name: str, volume: float = 0.65) -> None:
        if not self.enabled or self.muted:
            return
        if name not in self._sounds:
            path = self.audio_dir / f"{name}.wav"
            if path.exists():
                try:
                    self._sounds[name] = pygame.mixer.Sound(str(path))
                except pygame.error:
                    return
            else:
                return
        sound = self._sounds[name]
        sound.set_volume(max(0.0, min(1.0, volume)))
        try:
            sound.play()
        except pygame.error:
            pass

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        return self.muted

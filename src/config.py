"""Global configuration constants for ÉTRAVEN (1280x720 2D Side-View)."""

import sys
from pathlib import Path

GAME_TITLE = "ÉTRAVEN — Combat Prototype"
VIRTUAL_WIDTH = 1280
VIRTUAL_HEIGHT = 720
VIRTUAL_SIZE = (VIRTUAL_WIDTH, VIRTUAL_HEIGHT)
ASPECT_RATIO = VIRTUAL_WIDTH / VIRTUAL_HEIGHT
TARGET_FPS = 60
MAX_DT = 0.05  # Clamp delta time to prevent physics/animation jumps on lag spikes


def get_resource_root() -> Path:
    """Return bundled PyInstaller _MEIPASS directory when frozen, else project root."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


# Paths
PROJECT_ROOT = get_resource_root()
DATA_DIR = PROJECT_ROOT / "data"
ASSETS_DIR = PROJECT_ROOT / "assets"
SPRITES_DIR = ASSETS_DIR / "sprites"
BACKGROUNDS_DIR = ASSETS_DIR / "backgrounds"
EFFECTS_DIR = ASSETS_DIR / "effects"
ICONS_DIR = ASSETS_DIR / "icons"
AUDIO_DIR = ASSETS_DIR / "audio"

# Battle Stage Geometry (1280 x 720 reference coordinate system)
STAGE_HEIGHT = 486
HUD_TOP = STAGE_HEIGHT
HUD_HEIGHT = VIRTUAL_HEIGHT - STAGE_HEIGHT  # 234px lower RPG command deck

GROUND_Y = 442
PLAYER_HOME_POS = (310, GROUND_Y)
ENEMY_HOME_POS = (965, GROUND_Y)

# Consistent Sprite Frame Specs
PLAYER_FRAME_SIZE = (240, 240)
PLAYER_PIVOT = (116, 214)  # Foot-ground contact pivot inside frame

FROSTFANG_FRAME_SIZE = (300, 240)
FROSTFANG_PIVOT = (155, 214)

CARAPAX_FRAME_SIZE = (320, 260)
CARAPAX_PIVOT = (165, 232)

VFX_FRAME_SIZE = (220, 220)

# Ninja Saga-Inspired Controlled Cel Palette (Frontier Ice & Ember Theme)
COLORS = {
    "bg_dark": (14, 20, 32),
    "hud_bg": (22, 30, 46),
    "hud_panel": (30, 41, 61),
    "hud_panel_light": (41, 56, 82),
    "hud_border": (16, 22, 34),
    "hud_accent": (236, 178, 66),
    "hud_accent_dim": (164, 120, 42),
    "ice_cyan": (106, 210, 236),
    "ice_deep": (52, 124, 168),
    "ember_orange": (238, 126, 56),
    "crimson": (218, 66, 72),
    "hp_green": (72, 204, 114),
    "hp_yellow": (236, 188, 62),
    "hp_red": (222, 68, 72),
    "ep_blue": (66, 168, 242),
    "ep_glow": (136, 214, 255),
    "text_white": (244, 248, 255),
    "text_muted": (176, 192, 214),
    "text_dark": (20, 26, 38),
    "outline": (18, 22, 30),
    "btn_normal": (46, 63, 92),
    "btn_hover": (64, 88, 126),
    "btn_selected": (214, 146, 44),
    "btn_disabled": (34, 40, 52),
    "status_buff": (82, 206, 152),
    "status_debuff": (214, 88, 116),
    "status_frost": (110, 212, 248),
    "status_armor": (226, 178, 74),
}

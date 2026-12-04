"""Title and Hunt Selection screen for the ÉTRAVEN Combat Prototype."""

from __future__ import annotations

import math
import random
from typing import Dict, List, Tuple

import pygame

from src.animation.sprite_animator import AnimationClip, SpriteAnimator
from src.config import (
    CARAPAX_FRAME_SIZE,
    CARAPAX_PIVOT,
    COLORS,
    FROSTFANG_FRAME_SIZE,
    FROSTFANG_PIVOT,
    PLAYER_FRAME_SIZE,
    PLAYER_PIVOT,
    VIRTUAL_HEIGHT,
    VIRTUAL_WIDTH,
)
from src.core.scene_manager import Scene
from src.ui.widgets import RPGButton, draw_panel, draw_text_shadow, wrap_text


class TitleScene(Scene):
    """Encounter selection & biological briefing screen at 1280x720."""

    def __init__(self, app: "GameApp", initial_monster: str = "frostfang") -> None:  # noqa: F821
        super().__init__(app)
        self.selected_monster: str = initial_monster if initial_monster in app.db.monsters else "frostfang"
        self.bg = app.assets.get_background("frozen_forest_bg")
        self.player_anim = self._make_player_idle()
        self.monster_anims: Dict[str, SpriteAnimator] = {
            "frostfang": self._make_monster_idle("frostfang", FROSTFANG_FRAME_SIZE, FROSTFANG_PIVOT),
            "carapax": self._make_monster_idle("carapax", CARAPAX_FRAME_SIZE, CARAPAX_PIVOT),
        }
        self.elapsed: float = 0.0
        rng = random.Random(101)
        self.snowflakes: List[List[float]] = [
            [rng.uniform(0, VIRTUAL_WIDTH), rng.uniform(0, 480), rng.uniform(18, 46), rng.uniform(1.5, 3.2)]
            for _ in range(45)
        ]

        # Buttons
        self.card_buttons: Dict[str, RPGButton] = {}
        self._build_buttons()

    def _make_player_idle(self) -> SpriteAnimator:
        frames = self.app.assets.get_entity_frames("player", "idle", PLAYER_FRAME_SIZE)
        return SpriteAnimator({"idle": AnimationClip("idle", frames, 0.13, True)}, PLAYER_PIVOT)

    def _make_monster_idle(self, monster_id: str, size: Tuple[int, int], pivot: Tuple[int, int]) -> SpriteAnimator:
        frames = self.app.assets.get_entity_frames(f"monsters/{monster_id}", "idle", size)
        return SpriteAnimator({"idle": AnimationClip("idle", frames, 0.14, True)}, pivot)

    def _build_buttons(self) -> None:
        ff = self.app.db.monsters["frostfang"]
        cx = self.app.db.monsters["carapax"]
        self.card_buttons = {
            "frostfang": RPGButton(
                rect=pygame.Rect(420, 488, 396, 86),
                label=ff["species_name"].upper(),
                subtitle=f"{ff['habitat']}  •  Rank II Swift Predator",
                badge_text=f"HP {ff['max_hp']}",
                hotkey="1",
                action_id="select_frostfang",
                icon=self.app.assets.get_icon("icon_frostfang", (56, 56)),
                accent_color=(42, 72, 108),
            ),
            "carapax": RPGButton(
                rect=pygame.Rect(420, 586, 396, 86),
                label=cx["species_name"].upper(),
                subtitle=f"{cx['habitat']}  •  Rank III Armored Juggernaut",
                badge_text=f"HP {cx['max_hp']}",
                hotkey="2",
                action_id="select_carapax",
                icon=self.app.assets.get_icon("icon_carapax", (56, 56)),
                accent_color=(76, 62, 92),
            ),
        }
        self.start_btn = RPGButton(
            rect=pygame.Rect(836, 586, 420, 86),
            label="LAUNCH HUNT",
            subtitle="Enter 2D Side-View Turn-Based Combat",
            hotkey="ENTER",
            action_id="start_battle",
            icon=self.app.assets.get_icon("icon_attack", (54, 54)),
            accent_color=(178, 66, 46),
        )
        self.fullscreen_btn = RPGButton(
            rect=pygame.Rect(1026, 18, 118, 34),
            label="FULLSCREEN",
            action_id="fullscreen",
            accent_color=(42, 56, 82),
        )
        self.mute_btn = RPGButton(
            rect=pygame.Rect(1152, 18, 108, 34),
            label="SFX: ON",
            action_id="mute",
            accent_color=(42, 56, 82),
        )

    def _sync_selection_states(self) -> None:
        for mid, btn in self.card_buttons.items():
            btn.selected = mid == self.selected_monster
        self.mute_btn.label = "SFX: OFF" if self.app.audio.muted else "SFX: ON"

    def handle_event(self, event: pygame.event.Event) -> None:
        self._sync_selection_states()
        if event.type == pygame.MOUSEMOTION:
            for btn in [*self.card_buttons.values(), self.start_btn, self.fullscreen_btn, self.mute_btn]:
                if btn.update_hover(event.pos):
                    self.app.audio.play("ui_hover", 0.3)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for mid, btn in self.card_buttons.items():
                if btn.is_clicked(event):
                    self.selected_monster = mid
                    self.app.audio.play("ui_click", 0.45)
                    return
            if self.start_btn.is_clicked(event):
                self.app.audio.play("ui_click", 0.55)
                self.app.start_battle(self.selected_monster)
                return
            if self.fullscreen_btn.is_clicked(event):
                self.app.audio.play("ui_click", 0.45)
                self.app.viewport.toggle_fullscreen()
                return
            if self.mute_btn.is_clicked(event):
                self.app.audio.toggle_mute()
                self._sync_selection_states()
                return
        elif event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_1, pygame.K_UP, pygame.K_LEFT):
                self.selected_monster = "frostfang"
                self.app.audio.play("ui_click", 0.4)
            elif event.key in (pygame.K_2, pygame.K_DOWN, pygame.K_RIGHT):
                self.selected_monster = "carapax"
                self.app.audio.play("ui_click", 0.4)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.app.audio.play("ui_click", 0.55)
                self.app.start_battle(self.selected_monster)
            elif event.key == pygame.K_v:
                self.app.audio.toggle_mute()

    def update(self, dt: float) -> None:
        self.elapsed += dt
        self.player_anim.update(dt)
        self.monster_anims[self.selected_monster].update(dt)
        for flake in self.snowflakes:
            flake[1] += flake[2] * dt
            flake[0] -= flake[2] * 0.35 * dt
            if flake[1] > 475:
                flake[1] = -4
                flake[0] = (flake[0] + 240) % VIRTUAL_WIDTH
            if flake[0] < -4:
                flake[0] = VIRTUAL_WIDTH + 4

    def render(self, surface: pygame.Surface) -> None:
        self._sync_selection_states()
        mdata = self.app.db.monsters[self.selected_monster]
        bg_name = mdata.get("background", "frozen_forest_bg")
        surface.blit(self.app.assets.get_background(bg_name), (0, 0))

        # Subtle snow motes on Frozen Forest
        if bg_name == "frozen_forest_bg":
            for fx, fy, _, fr in self.snowflakes:
                pygame.draw.circle(surface, (238, 248, 255), (int(fx), int(fy)), int(fr))

        # Ground contact shadows & live animated showdown preview!
        pygame.draw.ellipse(surface, (22, 32, 46, 120), pygame.Rect(228, 422, 168, 28))
        pygame.draw.ellipse(surface, (22, 32, 46, 120), pygame.Rect(838, 420, 236, 32))
        self.player_anim.draw(surface, (310, 440))
        self.monster_anims[self.selected_monster].draw(surface, (955, 440))

        # Title Banner Crest
        title_font = self.app.assets.get_font(60, bold=True)
        sub_font = self.app.assets.get_font(16, bold=True)
        body_font = self.app.assets.get_font(13, bold=False)
        btn_title_font = self.app.assets.get_font(19, bold=True)
        btn_sub_font = self.app.assets.get_font(12, bold=False)
        small_btn_font = self.app.assets.get_font(12, bold=True)

        crest_rect = pygame.Rect(270, 22, 740, 114)
        draw_panel(surface, crest_rect, bg_color=(20, 28, 44), border_color=COLORS["hud_accent"], radius=14)
        draw_text_shadow(surface, "É T R A V E N", title_font, (640, 62), COLORS["hud_accent"], center=True)
        draw_text_shadow(
            surface,
            "HUNT. LEARN. ADAPT. SURVIVE.   •   COMBAT PROTOTYPE (1280×720)",
            sub_font,
            (640, 108),
            COLORS["ice_cyan"],
            center=True,
        )

        # Lower Command Deck Backdrop
        pygame.draw.rect(surface, COLORS["hud_bg"], pygame.Rect(0, 470, VIRTUAL_WIDTH, VIRTUAL_HEIGHT - 470))
        pygame.draw.line(surface, COLORS["hud_accent"], (0, 470), (VIRTUAL_WIDTH, 470), 3)

        # Left Panel: Playable Frontier Survivor Loadout
        left_panel = pygame.Rect(22, 488, 382, 184)
        draw_panel(surface, left_panel, bg_color=COLORS["hud_panel"], border_color=(96, 130, 168))
        pdata = self.app.db.player
        wdata = self.app.db.weapons[pdata["weapon_id"]]
        surface.blit(self.app.assets.get_icon("icon_player", (54, 54)), (left_panel.x + 14, left_panel.y + 14))
        draw_text_shadow(surface, f"{pdata['name']}  •  Lv.{pdata['level']}", btn_title_font, (left_panel.x + 78, left_panel.y + 16), COLORS["text_white"])
        draw_text_shadow(surface, f"{pdata['title']}  |  {wdata['name']}", btn_sub_font, (left_panel.x + 78, left_panel.y + 42), COLORS["hud_accent"])

        attrs = pdata["attributes"]
        stat_str = f"STR {attrs['STR']}  AGI {attrs['AGI']}  VIT {attrs['VIT']}  INT {attrs['INT']}  WIS {attrs['WIS']}  LCK {attrs['LCK']}"
        draw_text_shadow(surface, stat_str, btn_sub_font, (left_panel.x + 14, left_panel.y + 80), COLORS["ice_cyan"])
        draw_text_shadow(surface, "Skills: Power Slash • Rapid Strike • Defensive Stance", btn_sub_font, (left_panel.x + 14, left_panel.y + 105), COLORS["text_white"])
        draw_text_shadow(surface, "Items: Hemostatic Salve • Adrenal Tonic • Ampoule", btn_sub_font, (left_panel.x + 14, left_panel.y + 129), COLORS["text_muted"])
        draw_text_shadow(surface, "Controls: Mouse or Keys [1-4] • [F11] Fullscreen", btn_sub_font, (left_panel.x + 14, left_panel.y + 155), (156, 176, 202))

        # Center Column: Target Hunt Selector Cards
        for btn in self.card_buttons.values():
            btn.draw(surface, btn_title_font, btn_sub_font)

        # Right Top Panel: Selected Organism Biological Dossier Preview
        bio_rect = pygame.Rect(836, 488, 420, 86)
        draw_panel(surface, bio_rect, bg_color=COLORS["hud_panel"], border_color=COLORS["ice_deep"])
        draw_text_shadow(surface, f"BIOLOGICAL BRIEFING — {mdata['classification']}", btn_sub_font, (bio_rect.x + 12, bio_rect.y + 8), COLORS["ice_cyan"])
        lines = wrap_text(mdata["biological_adaptations"], body_font, bio_rect.width - 24)
        for idx, line in enumerate(lines[:3]):
            draw_text_shadow(surface, line, btn_sub_font, (bio_rect.x + 12, bio_rect.y + 27 + idx * 17), COLORS["text_white"])

        # Launch Hunt CTA
        self.start_btn.draw(surface, btn_title_font, btn_sub_font)

        # Top-right utility buttons
        self.fullscreen_btn.draw(surface, small_btn_font, btn_sub_font)
        self.mute_btn.draw(surface, small_btn_font, btn_sub_font)

        # Subtle footer prompt
        pulse = int(200 + 55 * math.sin(self.elapsed * 3.5))
        draw_text_shadow(
            surface,
            "Select a target Etraven and click LAUNCH HUNT (or press ENTER)",
            btn_sub_font,
            (640, 696),
            (pulse, pulse, 255),
            center=True,
        )

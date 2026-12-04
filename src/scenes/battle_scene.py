"""Full 1280x720 2D Side-View Ninja Saga-inspired Battle Scene for ÉTRAVEN."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import pygame

from src.animation.sprite_animator import AnimationClip, SpriteAnimator
from src.animation.vfx import AnimatedMeter, CameraFeedback, FloatingText, VFXInstance
from src.combat.battle_engine import BattleEngine
from src.combat.models import ActionResult
from src.config import (
    CARAPAX_FRAME_SIZE,
    CARAPAX_PIVOT,
    COLORS,
    ENEMY_HOME_POS,
    FROSTFANG_FRAME_SIZE,
    FROSTFANG_PIVOT,
    HUD_HEIGHT,
    HUD_TOP,
    PLAYER_FRAME_SIZE,
    PLAYER_PIVOT,
    PLAYER_HOME_POS,
    STAGE_HEIGHT,
    VIRTUAL_HEIGHT,
    VIRTUAL_WIDTH,
)
from src.core.scene_manager import Scene
from src.ui.widgets import (
    RPGButton,
    draw_meter_bar,
    draw_panel,
    draw_text_shadow,
    hp_color_for_ratio,
    wrap_text,
)


@dataclass
class CombatChoreography:
    """Drives lunge -> strike(s) -> impact feedback -> retreat sequence cleanly in delta time."""

    result: ActionResult
    phase: str = "approach"  # approach, act, retreat, done
    timer: float = 0.0
    hits_triggered: int = 0
    is_melee: bool = True
    approach_dur: float = 0.20
    act_dur: float = 0.54
    retreat_dur: float = 0.20
    target_x_offset: float = 0.0
    impact_times: List[float] | None = None


class BattleScene(Scene):
    """Side-view turn-based combat scene with full animation choreography and Ninja Saga HUD."""

    def __init__(self, app: "GameApp", monster_id: str = "frostfang", seed: Optional[int] = None) -> None:  # noqa: F821
        super().__init__(app)
        self.monster_id = monster_id
        self.seed = seed
        self.engine = BattleEngine(app.db, monster_id=monster_id, seed=seed)

        # Animators & Visual Feedback
        self.player_anim: SpriteAnimator
        self.enemy_anim: SpriteAnimator
        self.camera = CameraFeedback()
        self.vfx_list: List[VFXInstance] = []
        self.floating_texts: List[FloatingText] = []

        # Smooth HP/EP/Part bars
        self.player_hp_meter = AnimatedMeter(self.engine.player.hp, self.engine.player.hp, self.engine.player.max_hp)
        self.player_ep_meter = AnimatedMeter(self.engine.player.ep, self.engine.player.ep, self.engine.player.max_ep)
        self.enemy_hp_meter = AnimatedMeter(self.engine.enemy.hp, self.engine.enemy.hp, self.engine.enemy.max_hp)
        part_hp = self.engine.enemy.body_part.max_hp if self.engine.enemy.body_part else 1
        self.enemy_part_meter = AnimatedMeter(part_hp, part_hp, part_hp)

        # UI State
        self.active_submenu: Optional[str] = None  # None, "technique", "item"
        self.target_part_mode: bool = False
        self.show_dossier: bool = False
        self.hovered_tooltip: str = ""
        self.choreo: Optional[CombatChoreography] = None
        self.enemy_think_timer: float = 0.0
        self.end_overlay_timer: float = 0.0
        self.end_sound_played: bool = False
        self.banner_text: str = ""
        self.banner_timer: float = 0.0

        # Buttons
        self.action_buttons: Dict[str, RPGButton] = {}
        self.submenu_buttons: List[RPGButton] = []
        self.utility_buttons: Dict[str, RPGButton] = {}
        self.overlay_buttons: List[RPGButton] = []

        self._setup_sprites()
        self._build_static_buttons()
        self._sync_ui_states()

        # If enemy has higher speed (e.g. Frostfang), queue brief intro delay before its opening turn
        if self.engine.phase == "enemy_turn":
            self.enemy_think_timer = 0.65
            self._show_banner(f"{self.engine.enemy.species_name.upper()} AMBUSHES FIRST!")
        else:
            self._show_banner("BATTLE START — YOUR TURN!")

    # ------------------------------------------------------------------
    # Setup & Restart
    # ------------------------------------------------------------------
    def _setup_sprites(self) -> None:
        am = self.app.assets
        p_clips = {
            "idle": AnimationClip("idle", am.get_entity_frames("player", "idle", PLAYER_FRAME_SIZE), 0.12, True),
            "attack": AnimationClip("attack", am.get_entity_frames("player", "attack", PLAYER_FRAME_SIZE), 0.075, False),
            "power_slash": AnimationClip("power_slash", am.get_entity_frames("player", "power_slash", PLAYER_FRAME_SIZE), 0.075, False),
            "rapid_strike": AnimationClip("rapid_strike", am.get_entity_frames("player", "rapid_strike", PLAYER_FRAME_SIZE), 0.068, False),
            "defend": AnimationClip("defend", am.get_entity_frames("player", "defend", PLAYER_FRAME_SIZE), 0.10, False),
            "hit": AnimationClip("hit", am.get_entity_frames("player", "hit", PLAYER_FRAME_SIZE), 0.075, False),
            "victory": AnimationClip("victory", am.get_entity_frames("player", "victory", PLAYER_FRAME_SIZE), 0.13, True),
            "defeat": AnimationClip("defeat", am.get_entity_frames("player", "defeat", PLAYER_FRAME_SIZE), 0.11, False),
        }
        self.player_anim = SpriteAnimator(p_clips, PLAYER_PIVOT)

        m = self.engine.enemy
        if m.id == "carapax":
            msize, mpivot = CARAPAX_FRAME_SIZE, CARAPAX_PIVOT
            states = [("idle", 0.14, True), ("attack", 0.085, False), ("shell_guard", 0.095, False), ("heavy_slam", 0.085, False), ("hit", 0.08, False), ("defeat", 0.11, False)]
        else:
            msize, mpivot = FROSTFANG_FRAME_SIZE, FROSTFANG_PIVOT
            states = [("idle", 0.12, True), ("attack", 0.078, False), ("bite", 0.078, False), ("hit", 0.075, False), ("defeat", 0.11, False)]

        m_clips = {
            st: AnimationClip(st, am.get_entity_frames(m.sprite_dir, st, msize), dur, loop)
            for st, dur, loop in states
        }
        self.enemy_anim = SpriteAnimator(m_clips, mpivot)

    def _build_static_buttons(self) -> None:
        am = self.app.assets
        bx = 352
        bw = 186
        bh = 44
        gap = 6
        by0 = 524
        self.action_buttons = {
            "attack": RPGButton(
                pygame.Rect(bx, by0 + 0 * (bh + gap), bw, bh),
                "ATTACK",
                "attack",
                hotkey="1",
                icon=am.get_icon("icon_attack", (30, 30)),
                accent_color=(158, 56, 52),
                tooltip="Basic Broadsword Slash (0 EP). Restores +4 EP on strike.",
            ),
            "technique": RPGButton(
                pygame.Rect(bx, by0 + 1 * (bh + gap), bw, bh),
                "TECHNIQUE",
                "technique",
                hotkey="2",
                icon=am.get_icon("icon_technique", (30, 30)),
                accent_color=(44, 96, 152),
                tooltip="Execute Sword combat techniques using EP.",
            ),
            "item": RPGButton(
                pygame.Rect(bx, by0 + 2 * (bh + gap), bw, bh),
                "ITEM",
                "item",
                hotkey="3",
                icon=am.get_icon("icon_item", (30, 30)),
                accent_color=(42, 118, 78),
                tooltip="Use frontier survival consumables (HP, EP, cleanse).",
            ),
            "defend": RPGButton(
                pygame.Rect(bx, by0 + 3 * (bh + gap), bw, bh),
                "DEFEND",
                "defend",
                hotkey="4",
                icon=am.get_icon("icon_defend", (30, 30)),
                accent_color=(156, 114, 38),
                tooltip="Brace blade: -50% incoming DMG, +8 EP, +15% next attack DMG.",
            ),
        }

        # Trim-bar utility buttons (y = 488..514)
        ty = 489
        th = 24
        self.utility_buttons = {
            "aim": RPGButton(pygame.Rect(422, ty, 198, th), "AIM: BODY (BALANCED)", "toggle_aim", accent_color=(46, 66, 94)),
            "dossier": RPGButton(pygame.Rect(654, ty, 118, th), "BIO DOSSIER", "dossier", accent_color=(44, 72, 102)),
            "switch": RPGButton(pygame.Rect(780, ty, 126, th), "SWITCH FOE", "switch_foe", accent_color=(72, 58, 92)),
            "restart": RPGButton(pygame.Rect(914, ty, 108, th), "RESTART", "restart", accent_color=(118, 56, 52)),
            "fullscreen": RPGButton(pygame.Rect(1030, ty, 114, th), "FULLSCREEN", "fullscreen", accent_color=(44, 58, 82)),
            "mute": RPGButton(pygame.Rect(1152, ty, 110, th), "SFX: ON", "mute", accent_color=(44, 58, 82)),
        }

        # Victory / Defeat overlay buttons
        self.overlay_buttons = [
            RPGButton(pygame.Rect(386, 428, 162, 54), "REMATCH", "overlay_restart", hotkey="R", accent_color=(172, 68, 46)),
            RPGButton(pygame.Rect(560, 428, 174, 54), "OTHER FOE", "overlay_switch", accent_color=(52, 92, 138)),
            RPGButton(pygame.Rect(746, 428, 150, 54), "TITLE MENU", "overlay_title", accent_color=(62, 72, 94)),
        ]

    def restart_battle(self, new_monster_id: Optional[str] = None) -> None:
        """Cleanly reset combat engine, animators, meters, VFX, and UI states."""
        if new_monster_id is not None:
            self.monster_id = new_monster_id
        self.engine.reset(monster_id=self.monster_id, seed=self.seed)
        self.vfx_list.clear()
        self.floating_texts.clear()
        self.choreo = None
        self.active_submenu = None
        self.show_dossier = False
        self.target_part_mode = False
        self.end_overlay_timer = 0.0
        self.end_sound_played = False
        self.camera = CameraFeedback()
        self._setup_sprites()

        self.player_hp_meter.snap(self.engine.player.hp, self.engine.player.max_hp)
        self.player_ep_meter.snap(self.engine.player.ep, self.engine.player.max_ep)
        self.enemy_hp_meter.snap(self.engine.enemy.hp, self.engine.enemy.max_hp)
        part_hp = self.engine.enemy.body_part.max_hp if self.engine.enemy.body_part else 1
        self.enemy_part_meter.snap(part_hp, part_hp)

        if self.engine.phase == "enemy_turn":
            self.enemy_think_timer = 0.55
            self._show_banner(f"{self.engine.enemy.species_name.upper()} STRIKES FIRST!")
        else:
            self.enemy_think_timer = 0.0
            self._show_banner("BATTLE RESTARTED — YOUR TURN!")
        self._sync_ui_states()

    def _other_monster_id(self) -> str:
        return "carapax" if self.monster_id == "frostfang" else "frostfang"

    def _show_banner(self, text: str, duration: float = 1.35) -> None:
        self.banner_text = text
        self.banner_timer = duration

    # ------------------------------------------------------------------
    # Submenu & Button State Synchronization
    # ------------------------------------------------------------------
    def _can_player_input(self) -> bool:
        return (
            self.engine.phase == "player_turn"
            and self.choreo is None
            and not self.show_dossier
        )

    def _rebuild_submenu_buttons(self) -> None:
        self.submenu_buttons = []
        am = self.app.assets
        sx = 548
        sw = 352
        sh = 58
        gap = 8
        sy0 = 524
        can_act = self._can_player_input()

        if self.active_submenu == "technique":
            for idx, tech in enumerate(self.engine.player.techniques):
                ok, reason = self.engine.player.can_use_technique(tech.id)
                btn = RPGButton(
                    rect=pygame.Rect(sx, sy0 + idx * (sh + gap), sw, sh),
                    label=tech.name,
                    action_id=f"tech:{tech.id}",
                    subtitle=f"{tech.category}  •  CD {tech.cooldown}t",
                    badge_text=f"{tech.ep_cost} EP",
                    icon=am.get_icon(tech.icon, (40, 40)),
                    accent_color=(44, 72, 112),
                    tooltip=tech.description,
                )
                btn.disabled = (not can_act) or (not ok)
                if not ok:
                    btn.disabled_reason = reason
                self.submenu_buttons.append(btn)

        elif self.active_submenu == "item":
            for idx, slot in enumerate(self.engine.player.inventory):
                item = slot.item
                btn = RPGButton(
                    rect=pygame.Rect(sx, sy0 + idx * (sh + gap), sw, sh),
                    label=item.name,
                    action_id=f"item:{item.id}",
                    subtitle=item.category,
                    badge_text=f"x{slot.quantity}",
                    icon=am.get_icon(item.icon, (40, 40)),
                    accent_color=(40, 88, 66),
                    tooltip=item.description,
                )
                btn.disabled = (not can_act) or (slot.quantity <= 0)
                if slot.quantity <= 0:
                    btn.disabled_reason = "Depleted"
                self.submenu_buttons.append(btn)

    def _sync_ui_states(self) -> None:
        can_act = self._can_player_input()
        for key, btn in self.action_buttons.items():
            btn.disabled = not can_act
            btn.selected = (key == self.active_submenu) and can_act

        bp = self.engine.enemy.body_part
        aim_btn = self.utility_buttons["aim"]
        if bp and bp.broken:
            aim_btn.label = "PART BROKEN!"
            aim_btn.disabled = True
            aim_btn.selected = False
            self.target_part_mode = False
        else:
            aim_btn.disabled = False
            aim_btn.selected = self.target_part_mode
            aim_btn.label = "AIM: WEAK PART (BREAK)" if self.target_part_mode else "AIM: BODY (BALANCED)"

        self.utility_buttons["dossier"].selected = self.show_dossier
        self.utility_buttons["mute"].label = "SFX: OFF" if self.app.audio.muted else "SFX: ON"
        self._rebuild_submenu_buttons()

    # ------------------------------------------------------------------
    # Action Dispatch & Combat Choreography
    # ------------------------------------------------------------------
    def _begin_choreography(self, result: ActionResult) -> None:
        is_melee = not result.is_ranged_or_self
        hits_n = max(1, len(result.hits))
        if result.action_id == "rapid_strike" or hits_n > 1:
            impact_times = [0.14, 0.34] if hits_n >= 2 else [0.18]
            act_dur = 0.56
        elif result.heavy_hit:
            impact_times = [0.24]
            act_dur = 0.58
        else:
            impact_times = [0.18]
            act_dur = 0.48

        if result.actor_side == "player":
            dist = (ENEMY_HOME_POS[0] - PLAYER_HOME_POS[0]) - 215
            target_x = dist if is_melee else 0.0
        else:
            dist = (PLAYER_HOME_POS[0] - ENEMY_HOME_POS[0]) + 225
            target_x = dist if is_melee else 0.0

        self.choreo = CombatChoreography(
            result=result,
            phase="approach" if is_melee else "act",
            timer=0.0,
            hits_triggered=0,
            is_melee=is_melee,
            approach_dur=0.20,
            act_dur=act_dur,
            retreat_dur=0.20,
            target_x_offset=target_x,
            impact_times=impact_times,
        )

        # If self/support action, trigger animation and VFX immediately
        if not is_melee:
            actor_anim = self.player_anim if result.actor_side == "player" else self.enemy_anim
            actor_pos = PLAYER_HOME_POS if result.actor_side == "player" else ENEMY_HOME_POS
            actor_anim.play(result.animation, force_restart=True)
            self._spawn_vfx(result.vfx, (actor_pos[0], actor_pos[1] - 96))
            self.app.audio.play(result.sfx, 0.65)
            self._spawn_self_action_popups(result, actor_pos)

    def _spawn_vfx(self, vfx_name: str, pos: Tuple[float, float], scale: float = 1.0) -> None:
        if not vfx_name:
            return
        frames = self.app.assets.get_vfx_frames(vfx_name)
        self.vfx_list.append(VFXInstance(frames, pos, frame_duration=0.055, scale=scale))

    def _spawn_popup(
        self,
        text: str,
        pos: Tuple[float, float],
        color: Tuple[int, int, int],
        size: int = 30,
        subtext: str = "",
    ) -> None:
        font = self.app.assets.get_font(size, bold=True)
        sub_font = self.app.assets.get_font(16, bold=True)
        self.floating_texts.append(FloatingText(text, pos, color, font, subtext=subtext, sub_font=sub_font))

    def _spawn_self_action_popups(self, result: ActionResult, pos: Tuple[float, float]) -> None:
        base_x, base_y = pos[0], pos[1] - 165
        offset = 0
        if result.hp_restored > 0:
            self._spawn_popup(f"+{result.hp_restored} HP", (base_x, base_y - offset), COLORS["hp_green"], size=28)
            offset += 34
        if result.ep_restored > 0:
            self._spawn_popup(f"+{result.ep_restored} EP", (base_x, base_y - offset), COLORS["ep_glow"], size=24)
            offset += 30
        if result.cleansed_statuses:
            self._spawn_popup(f"CURED {', '.join(result.cleansed_statuses).upper()}", (base_x, base_y - offset), (162, 248, 210), size=20)
            offset += 26
        if result.buff_applied:
            self._spawn_popup(result.buff_applied.upper(), (base_x, base_y - offset), COLORS["hud_accent"], size=24)

    def _trigger_hit_impact(self, result: ActionResult, hit_idx: int) -> None:
        if hit_idx >= len(result.hits):
            return
        hit = result.hits[hit_idx]
        target_is_enemy = result.actor_side == "player"
        target_anim = self.enemy_anim if target_is_enemy else self.player_anim
        target_pos = ENEMY_HOME_POS if target_is_enemy else PLAYER_HOME_POS
        impact_pt = (target_pos[0], target_pos[1] - 102)
        popup_pt = (target_pos[0] + (hit_idx * 24 - 10), target_pos[1] - 168 - hit_idx * 26)

        if hit.is_evaded:
            self._spawn_popup("EVADED!", popup_pt, (212, 228, 248), size=26)
            self.app.audio.play("ui_hover", 0.5)
            return

        # VFX & SFX
        scale = 1.18 if (result.heavy_hit or hit.is_crit) else 0.96
        self._spawn_vfx(result.vfx, impact_pt, scale=scale)
        self.app.audio.play("crit" if hit.is_crit else result.sfx, 0.72)

        # Target hit animation & flash
        target_anim.play("hit", force_restart=True)
        target_anim.trigger_flash(0.15, (255, 220, 200) if hit.is_crit else (255, 255, 255))

        # Hitstop & Screen Shake
        if result.heavy_hit or hit.is_crit or hit.part_broken_now:
            self.camera.trigger_hitstop(0.085)
            self.camera.trigger_shake(12.0 if hit.is_crit or hit.part_broken_now else 8.5, 0.26)
        else:
            self.camera.trigger_hitstop(0.048)
            self.camera.trigger_shake(4.0, 0.14)

        # Damage popup
        if hit.is_crit:
            self._spawn_popup(f"-{hit.damage}", popup_pt, (255, 224, 78), size=38, subtext="CRITICAL!")
        elif hit.was_defended:
            self._spawn_popup(f"-{hit.damage}", popup_pt, (148, 214, 252), size=26, subtext="GUARDED")
        else:
            col = (255, 248, 236) if target_is_enemy else (255, 114, 118)
            self._spawn_popup(f"-{hit.damage}", popup_pt, col, size=31)

        if hit.part_broken_now:
            self._spawn_vfx("part_break", (target_pos[0], target_pos[1] - 118), scale=1.15)
            self.app.audio.play("part_break", 0.8)
            self._spawn_popup("PART BREAK!", (target_pos[0], target_pos[1] - 216), (255, 186, 62), size=28)

        if hit.status_applied:
            self._spawn_popup(f"{hit.status_applied.upper()}!", (target_pos[0], target_pos[1] - 208), COLORS["status_frost"], size=22)

    def _update_choreography(self, dt: float) -> None:
        ch = self.choreo
        if ch is None:
            return
        res = ch.result
        actor_anim = self.player_anim if res.actor_side == "player" else self.enemy_anim
        ch.timer += dt

        if ch.phase == "approach":
            t = min(1.0, ch.timer / ch.approach_dur)
            eased = 1.0 - (1.0 - t) ** 2
            actor_anim.offset_x = ch.target_x_offset * eased
            if t >= 1.0:
                ch.phase = "act"
                ch.timer = 0.0
                actor_anim.play(res.animation, force_restart=True)

        elif ch.phase == "act":
            if ch.is_melee and ch.impact_times:
                while ch.hits_triggered < len(ch.impact_times) and ch.timer >= ch.impact_times[ch.hits_triggered]:
                    self._trigger_hit_impact(res, ch.hits_triggered)
                    ch.hits_triggered += 1
            if ch.timer >= ch.act_dur:
                if ch.is_melee:
                    ch.phase = "retreat"
                    ch.timer = 0.0
                else:
                    self._finish_choreography()

        elif ch.phase == "retreat":
            t = min(1.0, ch.timer / ch.retreat_dur)
            eased = 1.0 - (1.0 - t) ** 2
            actor_anim.offset_x = ch.target_x_offset * (1.0 - eased)
            if t >= 1.0:
                actor_anim.offset_x = 0.0
                self._finish_choreography()

    def _finish_choreography(self) -> None:
        self.choreo = None
        self.player_anim.offset_x = 0.0
        self.enemy_anim.offset_x = 0.0

        if self.engine.phase == "victory":
            self.enemy_anim.play("defeat", force_restart=True, hold_last=True)
            self.player_anim.play("victory", force_restart=True)
            if not self.end_sound_played:
                self.app.audio.play("victory", 0.72)
                self.end_sound_played = True
            self.end_overlay_timer = 0.90
        elif self.engine.phase == "defeat":
            self.player_anim.play("defeat", force_restart=True, hold_last=True)
            if not self.end_sound_played:
                self.app.audio.play("defeat", 0.72)
                self.end_sound_played = True
            self.end_overlay_timer = 0.90
        elif self.engine.phase == "enemy_turn":
            self.enemy_think_timer = 0.50
        self._sync_ui_states()

    # ------------------------------------------------------------------
    # Player Command Triggers
    # ------------------------------------------------------------------
    def _exec_player_attack(self) -> None:
        if not self._can_player_input():
            return
        self.active_submenu = None
        result = self.engine.player_basic_attack(target_part=self.target_part_mode)
        self._begin_choreography(result)
        self._sync_ui_states()

    def _exec_player_technique(self, tech_id: str) -> None:
        if not self._can_player_input():
            return
        ok, _ = self.engine.player.can_use_technique(tech_id)
        if not ok:
            return
        self.active_submenu = None
        result = self.engine.player_use_technique(tech_id, target_part=self.target_part_mode)
        self._begin_choreography(result)
        self._sync_ui_states()

    def _exec_player_item(self, item_id: str) -> None:
        if not self._can_player_input():
            return
        slot = self.engine.player.get_item_slot(item_id)
        if not slot or slot.quantity <= 0:
            return
        self.active_submenu = None
        result = self.engine.player_use_item(item_id)
        self._begin_choreography(result)
        self._sync_ui_states()

    def _exec_player_defend(self) -> None:
        if not self._can_player_input():
            return
        self.active_submenu = None
        result = self.engine.player_defend()
        self._begin_choreography(result)
        self._sync_ui_states()

    # ------------------------------------------------------------------
    # Event Handling
    # ------------------------------------------------------------------
    def handle_event(self, event: pygame.event.Event) -> None:
        self._sync_ui_states()

        if event.type == pygame.MOUSEMOTION:
            self.hovered_tooltip = ""
            all_btns = list(self.utility_buttons.values()) + list(self.action_buttons.values()) + self.submenu_buttons
            if self._is_end_overlay_visible():
                all_btns += self.overlay_buttons
            for btn in all_btns:
                if btn.update_hover(event.pos):
                    self.app.audio.play("ui_hover", 0.25)
                if btn.hovered and btn.tooltip:
                    self.hovered_tooltip = btn.tooltip
            return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            # End-of-battle overlay buttons take priority
            if self._is_end_overlay_visible():
                for btn in self.overlay_buttons:
                    if btn.is_clicked(event):
                        self.app.audio.play("ui_click", 0.5)
                        if btn.action_id == "overlay_restart":
                            self.restart_battle()
                        elif btn.action_id == "overlay_switch":
                            self.restart_battle(self._other_monster_id())
                        elif btn.action_id == "overlay_title":
                            self.app.open_title(self.monster_id)
                        return
                return

            # Dossier modal click-to-close
            if self.show_dossier:
                if self.utility_buttons["dossier"].is_clicked(event) or not pygame.Rect(210, 74, 860, 400).collidepoint(event.pos):
                    self.show_dossier = False
                    self.app.audio.play("ui_click", 0.4)
                    self._sync_ui_states()
                return

            # Utility buttons
            for key, btn in self.utility_buttons.items():
                if btn.is_clicked(event):
                    self.app.audio.play("ui_click", 0.45)
                    if key == "aim":
                        self.target_part_mode = not self.target_part_mode
                    elif key == "dossier":
                        self.show_dossier = not self.show_dossier
                    elif key == "switch":
                        self.restart_battle(self._other_monster_id())
                    elif key == "restart":
                        self.restart_battle()
                    elif key == "fullscreen":
                        self.app.viewport.toggle_fullscreen()
                    elif key == "mute":
                        self.app.audio.toggle_mute()
                    self._sync_ui_states()
                    return

            # Submenu buttons (Techniques / Items)
            for btn in self.submenu_buttons:
                if btn.is_clicked(event):
                    self.app.audio.play("ui_click", 0.5)
                    if btn.action_id.startswith("tech:"):
                        self._exec_player_technique(btn.action_id.split(":", 1)[1])
                    elif btn.action_id.startswith("item:"):
                        self._exec_player_item(btn.action_id.split(":", 1)[1])
                    return

            # Primary 4 action buttons
            for key, btn in self.action_buttons.items():
                if btn.is_clicked(event):
                    self.app.audio.play("ui_click", 0.5)
                    if key == "attack":
                        self._exec_player_attack()
                    elif key == "technique":
                        self.active_submenu = None if self.active_submenu == "technique" else "technique"
                        self._sync_ui_states()
                    elif key == "item":
                        self.active_submenu = None if self.active_submenu == "item" else "item"
                        self._sync_ui_states()
                    elif key == "defend":
                        self._exec_player_defend()
                    return

        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.show_dossier:
                    self.show_dossier = False
                elif self.active_submenu is not None:
                    self.active_submenu = None
                else:
                    self.app.open_title(self.monster_id)
                self._sync_ui_states()
            elif event.key == pygame.K_r:
                self.restart_battle()
            elif event.key == pygame.K_m:
                self.restart_battle(self._other_monster_id())
            elif event.key == pygame.K_b:
                self.show_dossier = not self.show_dossier
                self._sync_ui_states()
            elif event.key == pygame.K_v:
                self.app.audio.toggle_mute()
                self._sync_ui_states()
            elif self._can_player_input():
                if event.key == pygame.K_1:
                    self._exec_player_attack()
                elif event.key == pygame.K_2:
                    self.active_submenu = None if self.active_submenu == "technique" else "technique"
                    self._sync_ui_states()
                elif event.key == pygame.K_3:
                    self.active_submenu = None if self.active_submenu == "item" else "item"
                    self._sync_ui_states()
                elif event.key == pygame.K_4:
                    self._exec_player_defend()

    # ------------------------------------------------------------------
    # Update Loop
    # ------------------------------------------------------------------
    def _is_end_overlay_visible(self) -> bool:
        return self.engine.phase in ("victory", "defeat") and self.choreo is None and self.end_overlay_timer <= 0.0

    def update(self, dt: float) -> None:
        if self.banner_timer > 0.0:
            self.banner_timer = max(0.0, self.banner_timer - dt)

        world_dt = self.camera.update(dt)

        # Smooth HP / EP / Body Part meters always animate smoothly
        self.player_hp_meter.sync(self.engine.player.hp, self.engine.player.max_hp, dt)
        self.player_ep_meter.sync(self.engine.player.ep, self.engine.player.max_ep, dt)
        self.enemy_hp_meter.sync(self.engine.enemy.hp, self.engine.enemy.max_hp, dt)
        if self.engine.enemy.body_part:
            self.enemy_part_meter.sync(
                self.engine.enemy.body_part.current_hp,
                self.engine.enemy.body_part.max_hp,
                dt,
            )

        if world_dt > 0.0:
            self.player_anim.update(world_dt)
            self.enemy_anim.update(world_dt)
            self._update_choreography(world_dt)

            for vfx in self.vfx_list:
                vfx.update(world_dt)
            self.vfx_list = [v for v in self.vfx_list if v.alive]

            for ft in self.floating_texts:
                ft.update(world_dt)
            self.floating_texts = [f for f in self.floating_texts if f.alive]

        # Trigger Enemy AI turn once choreography settles
        if self.choreo is None and self.engine.phase == "enemy_turn":
            self.enemy_think_timer -= dt
            if self.enemy_think_timer <= 0.0:
                res = self.engine.execute_enemy_turn()
                self._begin_choreography(res)
                self._sync_ui_states()

        # Delay Victory/Defeat modal briefly so death/victory animation reads cleanly
        if self.choreo is None and self.engine.phase in ("victory", "defeat") and self.end_overlay_timer > 0.0:
            self.end_overlay_timer = max(0.0, self.end_overlay_timer - dt)

    # ------------------------------------------------------------------
    # Rendering (1280 x 720)
    # ------------------------------------------------------------------
    def render(self, surface: pygame.Surface) -> None:
        cam = self.camera.offset
        surface.fill(COLORS["bg_dark"])

        # 1. Battlefield Stage (upper 486px)
        stage_clip = pygame.Rect(0, 0, VIRTUAL_WIDTH, STAGE_HEIGHT)
        surface.set_clip(stage_clip)
        bg = self.app.assets.get_background(self.engine.enemy.background)
        surface.blit(bg, cam)

        # Ground contact shadows (track lunge offsets)
        p_shadow = pygame.Rect(
            int(PLAYER_HOME_POS[0] + self.player_anim.offset_x - 68 + cam[0]),
            int(PLAYER_HOME_POS[1] - 12 + cam[1]),
            136,
            24,
        )
        e_shadow = pygame.Rect(
            int(ENEMY_HOME_POS[0] + self.enemy_anim.offset_x - 104 + cam[0]),
            int(ENEMY_HOME_POS[1] - 14 + cam[1]),
            208,
            28,
        )
        sh_surf = pygame.Surface((VIRTUAL_WIDTH, STAGE_HEIGHT), pygame.SRCALPHA)
        pygame.draw.ellipse(sh_surf, (14, 22, 34, 120), p_shadow)
        pygame.draw.ellipse(sh_surf, (14, 22, 34, 130), e_shadow)
        surface.blit(sh_surf, (0, 0))

        # Draw active combatant on top when lunging so overlap looks crisp
        if self.choreo and self.choreo.result.actor_side == "enemy":
            self.player_anim.draw(surface, PLAYER_HOME_POS, cam)
            self.enemy_anim.draw(surface, ENEMY_HOME_POS, cam)
        else:
            self.enemy_anim.draw(surface, ENEMY_HOME_POS, cam)
            self.player_anim.draw(surface, PLAYER_HOME_POS, cam)

        # Combat VFX & Floating Damage Numbers
        for vfx in self.vfx_list:
            vfx.draw(surface, cam)
        for ft in self.floating_texts:
            ft.draw(surface, cam)

        # Top Stage HUD (Player Badge, Turn Ribbon, Enemy Boss Plate)
        self._render_top_hud(surface)

        # Transient Action / Turn Banner
        if self.banner_timer > 0.0 and self.banner_text:
            self._render_banner(surface)

        surface.set_clip(None)

        # 2. Lower Battle Interface (y = 486..720)
        self._render_lower_hud(surface)

        # 3. Modals (Bio Dossier or Victory/Defeat)
        if self.show_dossier:
            self._render_dossier_modal(surface)
        elif self._is_end_overlay_visible():
            self._render_end_overlay(surface)

    def _render_status_pills(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        combatant,
        right_align: bool = False,
    ) -> None:
        font = self.app.assets.get_font(12, bold=True)
        pills: List[Tuple[str, Tuple[int, int, int]]] = []
        if combatant.defending:
            pills.append(("GUARDING", COLORS["status_armor"]))
        if getattr(combatant, "counter_ready", False):
            pills.append(("COUNTER +15%", COLORS["hud_accent"]))
        if getattr(combatant, "enraged", False):
            pills.append(("FRENZIED", COLORS["crimson"]))
        for s in combatant.statuses:
            col = COLORS["status_buff"] if s.is_buff else (COLORS["status_frost"] if s.id == "frostbite" else COLORS["status_debuff"])
            pills.append((f"{s.name.upper()} {s.remaining_turns}t", col))

        cursor = x
        for text, col in pills:
            surf = font.render(text, True, COLORS["text_dark"])
            pw = surf.get_width() + 12
            ph = 20
            px = cursor - pw if right_align else cursor
            rect = pygame.Rect(px, y, pw, ph)
            pygame.draw.rect(surface, COLORS["outline"], rect.inflate(2, 2), border_radius=5)
            pygame.draw.rect(surface, col, rect, border_radius=4)
            surface.blit(surf, (rect.x + 6, rect.y + 2))
            cursor = px - 6 if right_align else cursor + pw + 6

    def _render_top_hud(self, surface: pygame.Surface) -> None:
        p = self.engine.player
        e = self.engine.enemy
        am = self.app.assets
        name_font = am.get_font(18, bold=True)
        small_font = am.get_font(13, bold=True)
        bar_font = am.get_font(13, bold=True)

        # Left: Player Stage Card
        p_rect = pygame.Rect(16, 12, 354, 78)
        draw_panel(surface, p_rect, bg_color=(24, 34, 52), border_color=COLORS["ice_cyan"] if self.engine.active_side == "player" else (78, 96, 124))
        surface.blit(am.get_icon("icon_player", (54, 54)), (p_rect.x + 10, p_rect.y + 12))
        draw_text_shadow(surface, f"{p.name}   Lv.{p.level}", name_font, (p_rect.x + 74, p_rect.y + 10), COLORS["text_white"])
        draw_text_shadow(surface, f"{p.weapon.name}  •  SPD {int(p.effective_speed())}", small_font, (p_rect.x + 74, p_rect.y + 34), COLORS["hud_accent"])
        self._render_status_pills(surface, p_rect.x + 74, p_rect.y + 54, p)

        # Center: Turn Indicator + Speed Turn Queue Ribbon
        c_rect = pygame.Rect(422, 12, 436, 72)
        is_p_turn = self.engine.active_side == "player"
        border_c = COLORS["hud_accent"] if is_p_turn else COLORS["crimson"]
        draw_panel(surface, c_rect, bg_color=(20, 28, 44), border_color=border_c)
        turn_label = (
            "VICTORY!" if self.engine.phase == "victory"
            else ("DEFEAT" if self.engine.phase == "defeat"
            else (f"TURN {self.engine.turn_number}  •  YOUR TURN" if is_p_turn else f"TURN {self.engine.turn_number}  •  {e.species_name.upper()} TURN"))
        )
        draw_text_shadow(surface, turn_label, am.get_font(16, bold=True), (c_rect.centerx, c_rect.y + 16), border_c, center=True)

        # Speed-ordered next 5 turns ribbon
        order = self.engine.preview_turn_order(5)
        if order:
            draw_text_shadow(surface, "ORDER:", am.get_font(12, bold=True), (c_rect.x + 18, c_rect.y + 42), COLORS["text_muted"])
            qx = c_rect.x + 76
            for idx, side in enumerate(order):
                pill = pygame.Rect(qx + idx * 68, c_rect.y + 36, 62, 24)
                is_curr = idx == 0
                pcol = (46, 114, 168) if side == "player" else (164, 58, 62)
                pygame.draw.rect(surface, COLORS["outline"], pill.inflate(2, 2), border_radius=6)
                pygame.draw.rect(surface, pcol, pill, border_radius=5)
                if is_curr:
                    pygame.draw.rect(surface, COLORS["hud_accent"], pill, width=2, border_radius=5)
                lbl = "YOU" if side == "player" else "FOE"
                draw_text_shadow(surface, lbl, am.get_font(12, bold=True), pill.center, COLORS["text_white"], center=True)
        else:
            draw_text_shadow(surface, "ENCOUNTER CONCLUDED", am.get_font(13, bold=True), (c_rect.centerx, c_rect.y + 48), COLORS["text_muted"], center=True)

        # Right: Enemy Monster Plate with HP & Biological Part Bar
        e_rect = pygame.Rect(884, 12, 380, 106)
        draw_panel(surface, e_rect, bg_color=(28, 30, 48), border_color=COLORS["crimson"] if not is_p_turn else (112, 84, 96))
        surface.blit(am.get_icon(e.portrait_icon, (54, 54)), (e_rect.right - 64, e_rect.y + 12))
        draw_text_shadow(surface, f"{e.species_name}   Lv.{e.level}", name_font, (e_rect.x + 12, e_rect.y + 8), COLORS["text_white"])
        draw_text_shadow(surface, f"{e.threat_rank}  •  SPD {int(e.effective_speed())}", am.get_font(12, bold=False), (e_rect.x + 12, e_rect.y + 29), COLORS["text_muted"])

        draw_meter_bar(
            surface,
            pygame.Rect(e_rect.x + 12, e_rect.y + 48, 294, 22),
            self.enemy_hp_meter,
            hp_color_for_ratio(e.hp_ratio),
            "HP",
            f"{e.hp} / {e.max_hp}",
            bar_font,
        )

        if e.body_part:
            bp = e.body_part
            bp_col = (110, 116, 130) if bp.broken else COLORS["hud_accent"]
            bp_txt = "BROKEN!" if bp.broken else f"{bp.current_hp}/{bp.max_hp}"
            draw_meter_bar(
                surface,
                pygame.Rect(e_rect.x + 12, e_rect.y + 76, 294, 18),
                self.enemy_part_meter,
                bp_col,
                bp.name[:20],
                bp_txt,
                am.get_font(11, bold=True),
                trail_color=(255, 196, 112),
            )

        self._render_status_pills(surface, e_rect.right - 12, e_rect.bottom + 6, e, right_align=True)

    def _render_banner(self, surface: pygame.Surface) -> None:
        font = self.app.assets.get_font(22, bold=True)
        txt = font.render(self.banner_text, True, COLORS["hud_accent"])
        bw = txt.get_width() + 48
        rect = pygame.Rect(VIRTUAL_WIDTH // 2 - bw // 2, 108, bw, 40)
        draw_panel(surface, rect, bg_color=(18, 24, 38), border_color=COLORS["hud_accent"], radius=8)
        draw_text_shadow(surface, self.banner_text, font, rect.center, COLORS["hud_accent"], center=True)

    def _render_lower_hud(self, surface: pygame.Surface) -> None:
        am = self.app.assets
        p = self.engine.player
        e = self.engine.enemy

        # Main HUD backing
        pygame.draw.rect(surface, COLORS["hud_bg"], pygame.Rect(0, HUD_TOP, VIRTUAL_WIDTH, HUD_HEIGHT))
        pygame.draw.line(surface, COLORS["hud_accent"], (0, HUD_TOP), (VIRTUAL_WIDTH, HUD_TOP), 3)

        # Top slim trim bar (y = 486..516)
        pygame.draw.rect(surface, (18, 25, 38), pygame.Rect(0, HUD_TOP + 2, VIRTUAL_WIDTH, 28))
        draw_text_shadow(
            surface,
            f"REGION: {e.habitat.upper()}   •   TARGET: {e.species_name.upper()}",
            am.get_font(13, bold=True),
            (18, HUD_TOP + 8),
            COLORS["ice_cyan"],
        )
        util_font = am.get_font(12, bold=True)
        for btn in self.utility_buttons.values():
            btn.draw(surface, util_font, util_font)

        # --- Column 1: Player Vitals & Stats Panel (x = 16..336) ---
        vitals_rect = pygame.Rect(16, 522, 322, 186)
        draw_panel(surface, vitals_rect, bg_color=COLORS["hud_panel"], border_color=(90, 118, 152))
        draw_text_shadow(surface, f"{p.name.upper()} — VITALS", am.get_font(15, bold=True), (vitals_rect.x + 14, vitals_rect.y + 10), COLORS["hud_accent"])

        bar_font = am.get_font(14, bold=True)
        draw_meter_bar(
            surface,
            pygame.Rect(vitals_rect.x + 14, vitals_rect.y + 36, 294, 28),
            self.player_hp_meter,
            hp_color_for_ratio(p.hp_ratio),
            "HP",
            f"{p.hp} / {p.max_hp}",
            bar_font,
        )
        draw_meter_bar(
            surface,
            pygame.Rect(vitals_rect.x + 14, vitals_rect.y + 72, 294, 26),
            self.player_ep_meter,
            COLORS["ep_blue"],
            "EP",
            f"{p.ep} / {p.max_ep}",
            bar_font,
            trail_color=COLORS["ep_glow"],
        )

        stat_font = am.get_font(13, bold=True)
        stat_line = f"ATK {int(p.effective_attack())}   DEF {int(p.effective_defense())}   SPD {int(p.effective_speed())}   CRIT {int(p.base_crit * 100)}%"
        draw_text_shadow(surface, stat_line, stat_font, (vitals_rect.x + 14, vitals_rect.y + 112), COLORS["text_white"])

        passive_font = am.get_font(12, bold=False)
        draw_text_shadow(surface, f"Sword Passive: {p.weapon.passive_name}", am.get_font(12, bold=True), (vitals_rect.x + 14, vitals_rect.y + 136), COLORS["ice_cyan"])
        for i, ln in enumerate(wrap_text(p.weapon.passive_description, passive_font, 294)[:2]):
            draw_text_shadow(surface, ln, passive_font, (vitals_rect.x + 14, vitals_rect.y + 153 + i * 15), COLORS["text_muted"])

        # --- Column 2: Command Deck (Primary 4 Actions + Submenu / Context Panel) ---
        btn_font = am.get_font(16, bold=True)
        sub_font = am.get_font(12, bold=False)
        for btn in self.action_buttons.values():
            btn.draw(surface, btn_font, sub_font)

        sub_panel = pygame.Rect(546, 522, 358, 186)
        if self.active_submenu in ("technique", "item"):
            for btn in self.submenu_buttons:
                btn.draw(surface, am.get_font(15, bold=True), sub_font)
        else:
            draw_panel(surface, sub_panel, bg_color=COLORS["hud_panel"], border_color=(84, 108, 142))
            if self.hovered_tooltip:
                draw_text_shadow(surface, "ACTION DETAILS", am.get_font(14, bold=True), (sub_panel.x + 14, sub_panel.y + 12), COLORS["hud_accent"])
                for idx, ln in enumerate(wrap_text(self.hovered_tooltip, am.get_font(14, bold=False), sub_panel.width - 28)[:5]):
                    draw_text_shadow(surface, ln, am.get_font(14, bold=False), (sub_panel.x + 14, sub_panel.y + 38 + idx * 21), COLORS["text_white"])
            else:
                draw_text_shadow(surface, f"FIELD NOTES — {e.species_name.upper()}", am.get_font(14, bold=True), (sub_panel.x + 14, sub_panel.y + 12), COLORS["ice_cyan"])
                tip = f"Ecology: {e.temperament}."
                for idx, ln in enumerate(wrap_text(tip, am.get_font(13, bold=False), sub_panel.width - 28)[:2]):
                    draw_text_shadow(surface, ln, am.get_font(13, bold=False), (sub_panel.x + 14, sub_panel.y + 36 + idx * 19), COLORS["text_white"])
                if e.body_part:
                    bp_status = "BROKEN!" if e.body_part.broken else f"{e.body_part.current_hp}/{e.body_part.max_hp}"
                    draw_text_shadow(surface, f"Part: {e.body_part.name} [{bp_status}]", am.get_font(12, bold=True), (sub_panel.x + 14, sub_panel.y + 82), COLORS["hud_accent"])
                    for idx, ln in enumerate(wrap_text(e.body_part.break_effect, am.get_font(12, bold=False), sub_panel.width - 28)[:3]):
                        draw_text_shadow(surface, ln, am.get_font(12, bold=False), (sub_panel.x + 14, sub_panel.y + 102 + idx * 17), COLORS["text_muted"])
                draw_text_shadow(surface, "Tip: Click [AIM] to focus part breaks, or press [1-4].", am.get_font(12, bold=True), (sub_panel.x + 14, sub_panel.y + 160), (156, 184, 212))

        # --- Column 3: Battle Log Panel (x = 916..1264) ---
        log_rect = pygame.Rect(916, 522, 348, 186)
        draw_panel(surface, log_rect, bg_color=(20, 27, 42), border_color=(76, 98, 130))
        draw_text_shadow(surface, "COMBAT LOG", am.get_font(14, bold=True), (log_rect.x + 12, log_rect.y + 9), COLORS["hud_accent"])

        log_font = am.get_font(12, bold=False)
        wrapped_entries: List[Tuple[str, Tuple[int, int, int]]] = []
        for entry in self.engine.battle_log[-8:]:
            col = COLORS["text_white"]
            if "CRITICAL" in entry or "PART BROKEN" in entry or "VICTORY" in entry:
                col = COLORS["hud_accent"]
            elif "DEFEAT" in entry or "afflicted" in entry or "suffers" in entry:
                col = (244, 128, 134)
            elif "uses Hemostatic" in entry or "uses Adrenal" in entry or "uses Thermal" in entry or "recovers" in entry:
                col = COLORS["status_buff"]
            elif self.engine.enemy.name in entry and "uses" in entry:
                col = (246, 174, 134)
            for ln in wrap_text(entry, log_font, log_rect.width - 24):
                wrapped_entries.append((ln, col))

        visible_lines = wrapped_entries[-9:]
        for idx, (ln, col) in enumerate(visible_lines):
            draw_text_shadow(surface, ln, log_font, (log_rect.x + 12, log_rect.y + 30 + idx * 16), col)

    def _render_dossier_modal(self, surface: pygame.Surface) -> None:
        dim = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT), pygame.SRCALPHA)
        dim.fill((6, 10, 18, 185))
        surface.blit(dim, (0, 0))

        e = self.engine.enemy
        am = self.app.assets
        rect = pygame.Rect(210, 64, 860, 412)
        draw_panel(surface, rect, bg_color=(24, 34, 52), border_color=COLORS["ice_cyan"], radius=14)
        surface.blit(am.get_icon(e.portrait_icon, (64, 64)), (rect.x + 20, rect.y + 18))
        draw_text_shadow(surface, f"BIOLOGICAL DOSSIER — {e.species_name.upper()}", am.get_font(24, bold=True), (rect.x + 98, rect.y + 20), COLORS["hud_accent"])
        draw_text_shadow(surface, f"{e.classification}  •  {e.threat_rank}", am.get_font(14, bold=True), (rect.x + 98, rect.y + 52), COLORS["ice_cyan"])

        label_f = am.get_font(14, bold=True)
        body_f = am.get_font(14, bold=False)
        rows = [
            ("Habitat & Niche", f"{e.habitat} — {e.ecological_niche}"),
            ("Diet & Temperament", f"{e.diet} | {e.temperament}"),
            ("Anatomy", e.anatomy),
            ("Biological Mechanism", e.biological_adaptations),
            ("Weak / Resist", f"Weak: {', '.join(e.weaknesses)}   |   Resist: {', '.join(e.resistances)}"),
            ("Material Drops", ", ".join(e.material_drops)),
        ]
        y = rect.y + 98
        for title, val in rows:
            draw_text_shadow(surface, f"{title}:", label_f, (rect.x + 24, y), COLORS["hud_accent"])
            lines = wrap_text(val, body_f, rect.width - 244)
            for idx, ln in enumerate(lines[:2]):
                draw_text_shadow(surface, ln, body_f, (rect.x + 224, y + idx * 19), COLORS["text_white"])
            y += max(30, len(lines[:2]) * 20 + 10)

        draw_text_shadow(surface, "Click outside or press [B] / [ESC] to close", am.get_font(13, bold=True), (rect.centerx, rect.bottom - 22), COLORS["text_muted"], center=True)

    def _render_end_overlay(self, surface: pygame.Surface) -> None:
        dim = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT), pygame.SRCALPHA)
        dim.fill((6, 10, 18, 175))
        surface.blit(dim, (0, 0))

        am = self.app.assets
        is_victory = self.engine.phase == "victory"
        border = COLORS["hud_accent"] if is_victory else COLORS["crimson"]
        panel = pygame.Rect(340, 138, 600, 366)
        draw_panel(surface, panel, bg_color=(22, 30, 48), border_color=border, radius=14)

        heading = "HUNT COMPLETE — VICTORY!" if is_victory else "HUNTER DOWN — DEFEAT"
        draw_text_shadow(surface, heading, am.get_font(32, bold=True), (panel.centerx, panel.y + 38), border, center=True)

        st = self.engine.stats
        sub = (
            f"{self.engine.enemy.species_name} neutralized in {st.turns_elapsed} turns."
            if is_victory
            else f"Overwhelmed by {self.engine.enemy.species_name} after {st.turns_elapsed} turns."
        )
        draw_text_shadow(surface, sub, am.get_font(16, bold=True), (panel.centerx, panel.y + 76), COLORS["text_white"], center=True)

        # Stats summary box
        stat_box = pygame.Rect(panel.x + 34, panel.y + 104, panel.width - 68, 166)
        draw_panel(surface, stat_box, bg_color=(16, 23, 36), border_color=(72, 92, 124), radius=8, top_highlight=False)
        sf = am.get_font(14, bold=True)
        bf = am.get_font(13, bold=False)
        draw_text_shadow(surface, f"Damage Dealt: {st.damage_dealt}", sf, (stat_box.x + 18, stat_box.y + 14), COLORS["text_white"])
        draw_text_shadow(surface, f"Damage Taken: {st.damage_taken}", sf, (stat_box.x + 270, stat_box.y + 14), COLORS["text_white"])
        draw_text_shadow(surface, f"Critical Hits: {st.crits_landed}", sf, (stat_box.x + 18, stat_box.y + 40), COLORS["hud_accent"])
        draw_text_shadow(surface, f"Techniques Used: {st.techniques_used}  |  Items: {st.items_used}", sf, (stat_box.x + 270, stat_box.y + 40), COLORS["ice_cyan"])

        if is_victory:
            draw_text_shadow(surface, "BIOLOGICAL MATERIALS HARVESTED:", sf, (stat_box.x + 18, stat_box.y + 76), COLORS["status_buff"])
            for idx, mat in enumerate(st.materials_awarded[:4]):
                draw_text_shadow(surface, f"• {mat}", bf, (stat_box.x + 28, stat_box.y + 98 + idx * 17), COLORS["text_white"])
        else:
            draw_text_shadow(surface, "SURVIVAL TIP:", sf, (stat_box.x + 18, stat_box.y + 82), COLORS["hud_accent"])
            tip = "Use Defend or Defensive Stance to blunt heavy strikes, and break the monster's biological part to weaken its signature move."
            for idx, ln in enumerate(wrap_text(tip, bf, stat_box.width - 36)[:3]):
                draw_text_shadow(surface, ln, bf, (stat_box.x + 18, stat_box.y + 106 + idx * 18), COLORS["text_muted"])

        # Action Buttons
        btn_f = am.get_font(16, bold=True)
        sub_f = am.get_font(12, bold=False)
        for btn in self.overlay_buttons:
            btn.draw(surface, btn_f, sub_f)

# ÉTRAVEN — Combat Prototype (2D Anime Monster Hunting RPG)

**Resolution:** `1280 × 720` (16:9 Landscape, 2D Side-View)  
**Engine:** Python 3 + Pygame  
**Creative Direction:** *Ninja Saga* turn-based combat & bold cel-shaded anime aesthetics × *Monster Hunter World: Iceborne* biological ecology, part breaking, and frontier survival.

---

## Quick Start

### Option 1 — Run Standalone Windows `.exe` (No Python Needed)
- Download **`releases/Etraven.exe`** directly from GitHub (`https://github.com/Knightson21/etraven/raw/main/releases/Etraven.exe`) and double-click `Etraven.exe`.
  *(If Windows SmartScreen appears because the executable is unsigned, click **More info → Run anyway**.)*
- Or rebuild `dist\Etraven.exe` locally on Windows anytime by double-clicking `build_windows.bat` (or running `pyinstaller --clean --noconfirm etraven.spec`).

### Option 2 — Run from Python Source
```bash
pip install -r requirements.txt
python3 main.py
```

Optional direct battle launch flags:
```bash
python3 main.py --battle frostfang
python3 main.py --battle carapax
```

Regenerate all PNG sprite sheets, backgrounds, VFX, icons, and WAV audio deterministically:
```bash
python3 tools/generate_assets.py
```

Run automated test suite:
```bash
pytest -v tests
```

---

## Controls

- **Mouse:** Click any interactive button (`ATTACK`, `TECHNIQUE`, `ITEM`, `DEFEND`, sub-menus, `AIM`, `BIO DOSSIER`, `SWITCH FOE`, `RESTART`, `FULLSCREEN`, `SFX`).
- **Keyboard Shortcuts:**
  - `1` — Basic Attack (Sword Slash)
  - `2` — Toggle Technique Panel (`Power Slash`, `Rapid Strike`, `Defensive Stance`)
  - `3` — Toggle Item Panel (`Hemostatic Salve`, `Adrenal Tonic`, `Thermal Ampoule`)
  - `4` — Defend (halves incoming damage, +8 EP, +15% next attack via *Balanced Guard*)
  - `B` — Toggle Biological Dossier modal
  - `R` — Restart Battle
  - `M` — Switch Monster (`Frostfang` ↔ `Carapax`)
  - `F11` or `Alt+Enter` — Toggle Fullscreen (16:9 aspect-preserving scaling)
  - `V` — Mute / Unmute SFX
  - `Esc` — Close submenu/modal or return to Title screen

---

## Architecture Overview

- `data/` — Externalized JSON definitions (`player.json`, `weapons.json`, `techniques.json`, `items.json`, `monsters.json`).
- `src/core/` — Aspect-preserving `1280 × 720` `Viewport`, `SceneManager`, `AssetManager`, `AudioManager`, and `data_loader`.
- `src/combat/` — Pure rendering-independent combat engine (`models.py`, `formulas.py`, `ai.py`, `battle_engine.py`) featuring attribute scaling (`STR/AGI/VIT/INT/WIS/LCK`), speed-initiative turn queue, biological status effects, destructible monster body parts, and ecological AI for Frostfang and Carapax.
- `src/animation/` — Reusable delta-time `SpriteAnimator`, `VFXInstance`, `FloatingText`, `CameraFeedback` (hitstop & screen shake), and `AnimatedMeter` bars.
- `src/ui/` — Cel-shaded browser-RPG widgets (`RPGButton` with Normal/Hover/Selected/Disabled states, panels, glossy meters).
- `src/scenes/` — `TitleScene` (encounter selector) and `BattleScene` (full 1280×720 side-view Ninja Saga combat stage).
- `assets/` — Transparent PNG sprite sheets, illustrated side-view battlefields, cartoon VFX sheets, icons, and WAV SFX.

---

## Combat Prototype Acceptance Checklist

- [x] Game opens at `1280 × 720` (16:9 aspect-preserving + fullscreen/windowed support)
- [x] Classic 2D side-view battle composition (Player left facing right, Monster right facing left)
- [x] Player and monster transparent PNG sprite sheets visible with consistent pivots
- [x] Delta-time idle, attack, technique, defend, hit, victory, and defeat animations
- [x] Basic Attack works
- [x] All three Sword techniques work (`Power Slash`, `Rapid Strike`, `Defensive Stance`)
- [x] EP consumption & cooldown rules work
- [x] Ecological Enemy AI works for both `Frostfang` and `Carapax`
- [x] HP, EP, and Biological Part integrity bars update smoothly
- [x] Attribute-driven damage, critical hit, evasion, status effect, and part-break calculations work
- [x] Speed-based turn order & live next-5-turns queue work
- [x] Defend mitigation & Sword *Balanced Guard* passive work
- [x] Victory & Defeat states and overlays work
- [x] Battle restart & foe switching work cleanly
- [x] All interactive buttons work with Normal/Hover/Selected/Disabled visual feedback
- [x] Automated `pytest` suite & headless visual verification pass with zero runtime errors

"""Deterministic 2x-supersampled cel-shaded asset & WAV SFX generator for ÉTRAVEN."""

from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path
from typing import Callable, List, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
SPRITES = ASSETS / "sprites"
BACKGROUNDS = ASSETS / "backgrounds"
EFFECTS = ASSETS / "effects"
ICONS = ASSETS / "icons"
AUDIO = ASSETS / "audio"

INK = (20, 24, 34, 255)


# ======================================================================
# Drawing Helpers (2x supersampled crisp cel-shaded cartoon primitives)
# ======================================================================
def rot_pt(px: float, py: float, cx: float, cy: float, angle_deg: float) -> Tuple[float, float]:
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    dx, dy = px - cx, py - cy
    return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)


def draw_poly_outline(
    draw: ImageDraw.ImageDraw,
    pts: Sequence[Tuple[float, float]],
    fill: Tuple[int, int, int, int],
    outline: Tuple[int, int, int, int] = INK,
    width: int = 6,
) -> None:
    if len(pts) < 3:
        return
    draw.polygon(pts, fill=fill)
    closed = list(pts) + [pts[0]]
    draw.line(closed, fill=outline, width=width, joint="curve")


def draw_capsule(
    draw: ImageDraw.ImageDraw,
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    radius: float,
    fill: Tuple[int, int, int, int],
    outline: Tuple[int, int, int, int] = INK,
    outline_w: int = 6,
) -> None:
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy)
    if dist < 1e-3:
        r = radius + outline_w
        draw.ellipse((x1 - r, y1 - r, x1 + r, y1 + r), fill=outline)
        draw.ellipse((x1 - radius, y1 - radius, x1 + radius, y1 + radius), fill=fill)
        return
    nx, ny = -dy / dist, dx / dist

    # Outer silhouette (ink)
    ro = radius + outline_w * 0.65
    outer_pts = [
        (x1 + nx * ro, y1 + ny * ro),
        (x2 + nx * ro, y2 + ny * ro),
        (x2 - nx * ro, y2 - ny * ro),
        (x1 - nx * ro, y1 - ny * ro),
    ]
    draw.polygon(outer_pts, fill=outline)
    draw.ellipse((x1 - ro, y1 - ro, x1 + ro, y1 + ro), fill=outline)
    draw.ellipse((x2 - ro, y2 - ro, x2 + ro, y2 + ro), fill=outline)

    # Inner fill
    inner_pts = [
        (x1 + nx * radius, y1 + ny * radius),
        (x2 + nx * radius, y2 + ny * radius),
        (x2 - nx * radius, y2 - ny * radius),
        (x1 - nx * radius, y1 - ny * radius),
    ]
    draw.polygon(inner_pts, fill=fill)
    draw.ellipse((x1 - radius, y1 - radius, x1 + radius, y1 + radius), fill=fill)
    draw.ellipse((x2 - radius, y2 - radius, x2 + radius, y2 + radius), fill=fill)


def build_sprite_sheet(
    out_path: Path,
    frame_size: Tuple[int, int],
    num_frames: int,
    draw_frame_fn: Callable[[ImageDraw.ImageDraw, int, int, int, int], None],
) -> None:
    """Render num_frames at 2x scale, downsample cleanly, and save transparent PNG strip."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fw, fh = frame_size
    strip = Image.new("RGBA", (fw * num_frames, fh), (0, 0, 0, 0))
    for i in range(num_frames):
        hi = Image.new("RGBA", (fw * 2, fh * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(hi)
        draw_frame_fn(d, i, num_frames, fw * 2, fh * 2)
        lo = hi.resize((fw, fh), Image.Resampling.LANCZOS)
        strip.paste(lo, (i * fw, 0))
    strip.save(out_path)


# ======================================================================
# 1. PLAYER CHARACTER ("Kaelen" — Frontier Survivor w/ Broadsword)
#    Frame: 240x240 (480x480 hi-res), Ground Pivot: (116, 214) -> (232, 428)
# ======================================================================
def draw_sword(
    draw: ImageDraw.ImageDraw,
    grip: Tuple[float, float],
    angle_deg: float,
    length: float = 175,
    glow: Tuple[int, int, int, int] | None = None,
) -> None:
    gx, gy = grip

    def p(lx: float, ly: float) -> Tuple[float, float]:
        return rot_pt(gx + lx, gy + ly, gx, gy, angle_deg)

    if glow is not None:
        glow_pts = [
            p(16, -24),
            p(length + 22, -12),
            p(length + 34, 0),
            p(length + 14, 18),
            p(16, 20),
        ]
        draw.polygon(glow_pts, fill=glow)

    # Pommel & grip
    draw_poly_outline(
        draw,
        [p(-34, -7), p(8, -7), p(8, 7), p(-34, 7)],
        fill=(92, 58, 38, 255),
        width=5,
    )
    draw.ellipse((p(-36, 0)[0] - 9, p(-36, 0)[1] - 9, p(-36, 0)[0] + 9, p(-36, 0)[1] + 9), fill=(214, 166, 68, 255), outline=INK, width=4)

    # Blade body (distinctive frontier hunter broadsword silhouette with spine notch)
    blade_pts = [
        p(14, -15),
        p(length * 0.68, -17),
        p(length * 0.75, -10),
        p(length * 0.86, -15),
        p(length + 16, -2),
        p(length * 0.88, 15),
        p(14, 13),
    ]
    draw_poly_outline(draw, blade_pts, fill=(198, 212, 228, 255), width=6)

    # Cel-shaded darker bevel along lower edge
    shade_pts = [
        p(18, 1),
        p(length * 0.85, 2),
        p(length + 8, -1),
        p(length * 0.86, 12),
        p(18, 10),
    ]
    draw.polygon(shade_pts, fill=(138, 156, 178, 255))

    # Bright steel edge highlight
    draw.line([p(20, -10), p(length * 0.65, -12), p(length + 4, -2)], fill=(246, 252, 255, 255), width=4)

    # Crossguard (warm bronze-gold frontier alloy)
    guard_pts = [p(4, -28), p(20, -24), p(22, 24), p(4, 28)]
    draw_poly_outline(draw, guard_pts, fill=(216, 162, 62, 255), width=5)


def draw_player_pose(
    draw: ImageDraw.ImageDraw,
    *,
    body_dx: float = 0,
    body_dy: float = 0,
    torso_lean: float = 4,
    head_tilt: float = 0,
    front_leg_angle: float = 18,
    back_leg_angle: float = -22,
    front_arm_angle: float = -22,
    back_arm_angle: float = 32,
    sword_angle: float = -42,
    scarf_wave: float = 0,
    expression: str = "focused",  # focused, fierce, hurt, happy, ko
    sword_glow: Tuple[int, int, int, int] | None = None,
    slash_trail: Tuple[float, float, Tuple[int, int, int, int]] | None = None,
    collapsed: float = 0.0,
) -> None:
    """Draw Kaelen at 2x resolution (480x480) with ground contact near y=428."""
    cx = 232 + body_dx
    ground_y = 428
    pelvis_x = cx + torso_lean * 0.6
    pelvis_y = ground_y - 122 + body_dy + collapsed * 75

    # Palette (Ninja Saga vibrant controlled anime colors)
    coat_main = (46, 86, 112, 255)
    coat_shade = (30, 58, 78, 255)
    coat_trim = (224, 166, 66, 255)
    scarf_col = (206, 62, 58, 255)
    scarf_shade = (148, 36, 36, 255)
    pants_col = (44, 48, 60, 255)
    boot_col = (74, 54, 44, 255)
    skin = (248, 214, 186, 255)
    skin_shade = (222, 178, 148, 255)
    hair = (42, 48, 66, 255)
    hair_hi = (78, 92, 122, 255)
    fur_col = (226, 218, 202, 255)

    # Shoulder & Neck anchors
    sh_x = pelvis_x + torso_lean * 1.4
    sh_y = pelvis_y - 84 + collapsed * 28

    # Optional anime motion slash arc behind/around weapon
    if slash_trail is not None:
        a0, a1, tcol = slash_trail
        bbox = (cx - 120, sh_y - 140, cx + 210, sh_y + 185)
        draw.pieslice(bbox, start=a0, end=a1, fill=tcol)

    # Flowing red frontier scarf tails (behind torso)
    sw = math.sin(scarf_wave) * 18
    sw2 = math.cos(scarf_wave * 1.3) * 12
    tail1 = [
        (sh_x - 10, sh_y - 4),
        (sh_x - 68, sh_y + 12 + sw),
        (sh_x - 128, sh_y + 34 + sw * 1.3),
        (sh_x - 114, sh_y + 58 + sw * 1.1),
        (sh_x - 56, sh_y + 34 + sw * 0.6),
        (sh_x - 4, sh_y + 18),
    ]
    tail2 = [
        (sh_x - 12, sh_y + 4),
        (sh_x - 54, sh_y + 36 + sw2),
        (sh_x - 98, sh_y + 68 + sw2 * 1.2),
        (sh_x - 82, sh_y + 82 + sw2),
        (sh_x - 40, sh_y + 48 + sw2 * 0.5),
    ]
    draw_poly_outline(draw, tail2, fill=scarf_shade, width=5)
    draw_poly_outline(draw, tail1, fill=scarf_col, width=5)

    # Back arm
    b_elbow = rot_pt(sh_x - 12, sh_y + 44, sh_x - 6, sh_y + 6, back_arm_angle)
    b_hand = rot_pt(b_elbow[0] + 24, b_elbow[1] + 28, b_elbow[0], b_elbow[1], back_arm_angle * 0.6)
    draw_capsule(draw, (sh_x - 8, sh_y + 8), b_elbow, 14, coat_shade, outline_w=5)
    draw_capsule(draw, b_elbow, b_hand, 12, (86, 68, 58, 255), outline_w=5)

    # Legs (Back leg then Front leg)
    def draw_leg(hip: Tuple[float, float], angle: float, shade: bool = False) -> None:
        hx, hy = hip
        if collapsed > 0.5:
            knee = (hx - 48, ground_y - 16)
            foot = (hx - 98, ground_y - 10)
        else:
            knee = rot_pt(hx + 8, hy + 56, hx, hy, angle)
            foot = (knee[0] + math.sin(math.radians(angle)) * 34, min(ground_y - 12, knee[1] + 58))
        p_col = (32, 36, 46, 255) if shade else pants_col
        b_col = (56, 40, 32, 255) if shade else boot_col
        draw_capsule(draw, (hx, hy), knee, 16, p_col, outline_w=5)
        draw_capsule(draw, knee, foot, 14, b_col, outline_w=5)
        # Boot toe
        fx, fy = foot
        draw_poly_outline(
            draw,
            [(fx - 14, fy - 4), (fx + 28, fy + 2), (fx + 26, fy + 14), (fx - 16, fy + 14)],
            fill=b_col,
            width=5,
        )

    draw_leg((pelvis_x - 16, pelvis_y + 8), back_leg_angle, shade=True)
    draw_leg((pelvis_x + 14, pelvis_y + 10), front_leg_angle, shade=False)

    # Coat lower skirt flaps
    skirt = [
        (pelvis_x - 38, pelvis_y - 14),
        (pelvis_x + 34, pelvis_y - 14),
        (pelvis_x + 48, pelvis_y + 42),
        (pelvis_x + 6, pelvis_y + 34),
        (pelvis_x - 48, pelvis_y + 48),
    ]
    draw_poly_outline(draw, skirt, fill=coat_shade, width=5)

    # Torso (layered survival hunter jacket)
    torso = [
        (sh_x - 32, sh_y - 6),
        (sh_x + 34, sh_y - 4),
        (pelvis_x + 32, pelvis_y + 8),
        (pelvis_x - 34, pelvis_y + 8),
    ]
    draw_poly_outline(draw, torso, fill=coat_main, width=6)

    # Diagonal survivor harness strap & belt
    draw.line([(sh_x - 24, sh_y + 2), (pelvis_x + 26, pelvis_y + 4)], fill=(116, 76, 46, 255), width=11)
    draw.line([(pelvis_x - 34, pelvis_y - 2), (pelvis_x + 34, pelvis_y - 2)], fill=(96, 62, 38, 255), width=14)
    draw_poly_outline(
        draw,
        [(pelvis_x + 4, pelvis_y - 10), (pelvis_x + 24, pelvis_y - 10), (pelvis_x + 24, pelvis_y + 8), (pelvis_x + 4, pelvis_y + 8)],
        fill=coat_trim,
        width=4,
    )

    # Fur collar & red neck scarf wrap
    draw_poly_outline(
        draw,
        [(sh_x - 36, sh_y - 14), (sh_x + 36, sh_y - 14), (sh_x + 40, sh_y + 12), (sh_x - 40, sh_y + 12)],
        fill=fur_col,
        width=5,
    )
    draw_poly_outline(
        draw,
        [(sh_x - 28, sh_y - 22), (sh_x + 28, sh_y - 20), (sh_x + 32, sh_y + 2), (sh_x - 30, sh_y + 4)],
        fill=scarf_col,
        width=5,
    )

    # Head (compact stylized Ninja Saga anime proportions!)
    hx = sh_x + 6 + head_tilt * 0.4
    hy = sh_y - 64 + collapsed * 18

    # Back hair spikes
    back_hair = [
        (hx - 44, hy - 14),
        (hx - 76, hy - 34),
        (hx - 54, hy - 4),
        (hx - 78, hy + 16),
        (hx - 40, hy + 20),
    ]
    draw_poly_outline(draw, back_hair, fill=hair, width=5)

    # Anime head & jawline facing right
    face_pts = [
        (hx - 36, hy - 28),
        (hx + 34, hy - 28),
        (hx + 44, hy + 4),
        (hx + 34, hy + 34),
        (hx + 6, hy + 46),
        (hx - 28, hy + 36),
        (hx - 40, hy + 4),
    ]
    draw_poly_outline(draw, face_pts, fill=skin, width=6)

    # Jaw shading
    draw.polygon([(hx - 32, hy + 18), (hx - 24, hy + 34), (hx + 6, hy + 42), (hx + 28, hy + 32), (hx + 4, hy + 30)], fill=skin_shade)

    # Frontier headband with alloy plate
    draw_poly_outline(
        draw,
        [(hx - 42, hy - 26), (hx + 40, hy - 24), (hx + 42, hy - 8), (hx - 42, hy - 10)],
        fill=(56, 74, 96, 255),
        width=5,
    )
    draw_poly_outline(
        draw,
        [(hx + 2, hy - 24), (hx + 32, hy - 23), (hx + 32, hy - 10), (hx + 2, hy - 11)],
        fill=(206, 218, 232, 255),
        width=4,
    )

    # Expressive Anime Eyes (right-facing 3/4 profile)
    eye_y = hy + 6
    if expression == "ko":
        draw.line([(hx + 14, eye_y - 6), (hx + 30, eye_y + 8)], fill=INK, width=5)
        draw.line([(hx + 30, eye_y - 6), (hx + 14, eye_y + 8)], fill=INK, width=5)
    elif expression == "hurt":
        draw.line([(hx + 12, eye_y - 4), (hx + 30, eye_y + 2), (hx + 12, eye_y + 8)], fill=INK, width=5)
    else:
        # Left & right anime eyes
        for ex, ew in [(hx - 4, 15), (hx + 22, 16)]:
            draw.ellipse((ex - ew * 0.5, eye_y - 10, ex + ew * 0.5, eye_y + 10), fill=(252, 254, 255, 255), outline=INK, width=4)
            iris_col = (228, 146, 44, 255)
            draw.ellipse((ex - 3, eye_y - 7, ex + 8, eye_y + 7), fill=iris_col, outline=INK, width=3)
            draw.ellipse((ex + 1, eye_y - 3, ex + 6, eye_y + 3), fill=INK)
            draw.ellipse((ex - 1, eye_y - 6, ex + 3, eye_y - 2), fill=(255, 255, 255, 255))
        # Brows
        brow_tilt = 5 if expression == "fierce" else 2
        draw.line([(hx - 12, eye_y - 14 - brow_tilt), (hx + 4, eye_y - 10)], fill=INK, width=5)
        draw.line([(hx + 12, eye_y - 10), (hx + 34, eye_y - 15 - brow_tilt)], fill=INK, width=5)

    # Mouth
    if expression == "fierce":
        draw_poly_outline(draw, [(hx + 4, hy + 24), (hx + 26, hy + 22), (hx + 22, hy + 34), (hx + 6, hy + 32)], fill=(198, 74, 78, 255), width=4)
    elif expression == "happy":
        draw.arc((hx + 2, hy + 14, hx + 28, hy + 34), start=10, end=170, fill=INK, width=5)
    elif expression == "hurt":
        draw.ellipse((hx + 10, hy + 22, hx + 24, hy + 34), fill=(180, 62, 68, 255), outline=INK, width=4)
    else:
        draw.line([(hx + 8, hy + 26), (hx + 24, hy + 25)], fill=INK, width=4)

    # Front spiky anime hair crown & bangs
    hair_top = [
        (hx - 48, hy - 14),
        (hx - 54, hy - 54),
        (hx - 24, hy - 44),
        (hx - 20, hy - 78),
        (hx + 8, hy - 52),
        (hx + 34, hy - 74),
        (hx + 32, hy - 44),
        (hx + 58, hy - 46),
        (hx + 40, hy - 18),
        (hx + 20, hy - 22),
        (hx + 6, hy - 6),
        (hx - 6, hy - 22),
        (hx - 22, hy - 4),
        (hx - 32, hy - 22),
    ]
    draw_poly_outline(draw, hair_top, fill=hair, width=6)
    # Anime hair highlight band
    draw.polygon([(hx - 32, hy - 40), (hx - 6, hy - 48), (hx + 20, hy - 42), (hx + 14, hy - 32), (hx - 24, hy - 32)], fill=hair_hi)

    # Front Arm + Weapon!
    f_shoulder = (sh_x + 12, sh_y + 10)
    f_elbow = rot_pt(f_shoulder[0] + 18, f_shoulder[1] + 44, f_shoulder[0], f_shoulder[1], front_arm_angle)
    f_hand = rot_pt(f_elbow[0] + 36, f_elbow[1] + 14, f_elbow[0], f_elbow[1], front_arm_angle * 0.8)

    # Draw sword held in front hand (unless ko, where sword is planted beside Kaelen)
    if expression == "ko":
        draw_sword(draw, (cx + 88, ground_y - 108), 86, length=165)
    else:
        draw_sword(draw, f_hand, sword_angle, length=175, glow=sword_glow)

    draw_capsule(draw, f_shoulder, f_elbow, 15, coat_main, outline_w=5)
    draw_capsule(draw, f_elbow, f_hand, 13, (112, 84, 62, 255), outline_w=5)
    # Bracer highlight
    draw.ellipse((f_hand[0] - 11, f_hand[1] - 11, f_hand[0] + 11, f_hand[1] + 11), fill=skin, outline=INK, width=4)


def generate_player_sprites() -> None:
    pdir = SPRITES / "player"
    size = (240, 240)

    # Idle (6 frames)
    def idle_fn(d, i, n, w, h):
        t = (i / n) * math.tau
        bob = math.sin(t) * 6
        draw_player_pose(
            d,
            body_dy=bob,
            torso_lean=5 + math.sin(t) * 1.5,
            front_arm_angle=-20 + math.sin(t) * 4,
            sword_angle=-42 + math.sin(t) * 3,
            scarf_wave=t,
            expression="focused",
        )

    build_sprite_sheet(pdir / "idle.png", size, 6, idle_fn)

    # Basic Attack (6 frames)
    atk_poses = [
        dict(body_dx=-22, body_dy=10, torso_lean=-8, front_arm_angle=-95, sword_angle=-135, expression="fierce"),
        dict(body_dx=4, body_dy=-4, torso_lean=12, front_arm_angle=-52, sword_angle=-78, expression="fierce", sword_glow=(255, 244, 180, 120)),
        dict(body_dx=20, body_dy=2, torso_lean=18, front_arm_angle=12, sword_angle=16, expression="fierce", sword_glow=(255, 244, 180, 180), slash_trail=(-68, 28, (255, 236, 150, 110))),
        dict(body_dx=22, body_dy=6, torso_lean=18, front_arm_angle=26, sword_angle=32, expression="fierce", slash_trail=(-35, 42, (255, 224, 120, 75))),
        dict(body_dx=12, body_dy=4, torso_lean=10, front_arm_angle=4, sword_angle=2, expression="focused"),
        dict(body_dx=2, body_dy=0, torso_lean=5, front_arm_angle=-16, sword_angle=-36, expression="focused"),
    ]
    build_sprite_sheet(pdir / "attack.png", size, len(atk_poses), lambda d, i, n, w, h: draw_player_pose(d, scarf_wave=i * 0.9, **atk_poses[i]))

    # Power Slash (7 frames — dramatic overhead ember cleave)
    ps_poses = [
        dict(body_dx=-28, body_dy=14, torso_lean=-12, front_arm_angle=-122, sword_angle=-152, expression="fierce", sword_glow=(255, 148, 52, 130)),
        dict(body_dx=-32, body_dy=10, torso_lean=-16, front_arm_angle=-134, sword_angle=-164, expression="fierce", sword_glow=(255, 168, 62, 190)),
        dict(body_dx=-6, body_dy=-8, torso_lean=8, front_arm_angle=-78, sword_angle=-96, expression="fierce", sword_glow=(255, 180, 68, 210), slash_trail=(-108, -22, (255, 148, 48, 125))),
        dict(body_dx=18, body_dy=4, torso_lean=20, front_arm_angle=16, sword_angle=20, expression="fierce", sword_glow=(255, 132, 42, 210), slash_trail=(-85, 36, (255, 134, 46, 155))),
        dict(body_dx=22, body_dy=8, torso_lean=22, front_arm_angle=26, sword_angle=32, expression="fierce", slash_trail=(-42, 46, (255, 186, 86, 90))),
        dict(body_dx=12, body_dy=6, torso_lean=12, front_arm_angle=6, sword_angle=4, expression="focused"),
        dict(body_dx=2, body_dy=0, torso_lean=6, front_arm_angle=-16, sword_angle=-38, expression="focused"),
    ]
    build_sprite_sheet(pdir / "power_slash.png", size, len(ps_poses), lambda d, i, n, w, h: draw_player_pose(d, scarf_wave=i * 1.1, **ps_poses[i]))

    # Rapid Strike (7 frames — twin criss-cross slash)
    rs_poses = [
        dict(body_dx=-16, body_dy=10, torso_lean=10, front_arm_angle=28, sword_angle=36, expression="fierce", sword_glow=(120, 226, 255, 140)),
        dict(body_dx=14, body_dy=-4, torso_lean=16, front_arm_angle=-64, sword_angle=-78, expression="fierce", sword_glow=(120, 226, 255, 190), slash_trail=(-78, 36, (124, 224, 255, 130))),
        dict(body_dx=6, body_dy=4, torso_lean=4, front_arm_angle=-98, sword_angle=-114, expression="fierce", sword_glow=(120, 226, 255, 150)),
        dict(body_dx=20, body_dy=4, torso_lean=20, front_arm_angle=16, sword_angle=22, expression="fierce", sword_glow=(160, 240, 255, 200), slash_trail=(-68, 40, (162, 238, 255, 145))),
        dict(body_dx=18, body_dy=8, torso_lean=16, front_arm_angle=26, sword_angle=32, expression="fierce"),
        dict(body_dx=8, body_dy=4, torso_lean=10, front_arm_angle=-4, sword_angle=-16, expression="focused"),
        dict(body_dx=0, body_dy=0, torso_lean=4, front_arm_angle=-20, sword_angle=-40, expression="focused"),
    ]
    build_sprite_sheet(pdir / "rapid_strike.png", size, len(rs_poses), lambda d, i, n, w, h: draw_player_pose(d, scarf_wave=i * 1.3, **rs_poses[i]))

    # Defend (5 frames — vertical blade brace)
    def defend_fn(d, i, n, w, h):
        pulse = math.sin((i / n) * math.pi)
        draw_player_pose(
            d,
            body_dx=-10 - pulse * 4,
            body_dy=12,
            torso_lean=-4,
            front_leg_angle=26,
            back_leg_angle=-28,
            front_arm_angle=-34,
            sword_angle=-88,
            scarf_wave=i * 0.8,
            expression="focused",
            sword_glow=(112, 214, 248, int(80 + 70 * pulse)),
        )

    build_sprite_sheet(pdir / "defend.png", size, 5, defend_fn)

    # Hit reaction (5 frames)
    hit_poses = [
        dict(body_dx=-28, body_dy=-4, torso_lean=-18, head_tilt=-14, front_arm_angle=16, sword_angle=-10, expression="hurt"),
        dict(body_dx=-36, body_dy=4, torso_lean=-22, head_tilt=-18, front_arm_angle=26, sword_angle=8, expression="hurt"),
        dict(body_dx=-24, body_dy=8, torso_lean=-12, head_tilt=-10, front_arm_angle=10, sword_angle=-16, expression="hurt"),
        dict(body_dx=-10, body_dy=4, torso_lean=-4, head_tilt=-4, front_arm_angle=-8, sword_angle=-30, expression="focused"),
        dict(body_dx=0, body_dy=0, torso_lean=4, head_tilt=0, front_arm_angle=-18, sword_angle=-40, expression="focused"),
    ]
    build_sprite_sheet(pdir / "hit.png", size, len(hit_poses), lambda d, i, n, w, h: draw_player_pose(d, scarf_wave=2.5 + i * 0.6, **hit_poses[i]))

    # Victory (6 frames — triumphant blade flourish)
    def vic_fn(d, i, n, w, h):
        t = (i / n) * math.tau
        draw_player_pose(
            d,
            body_dx=4,
            body_dy=-4 - abs(math.sin(t * 0.5)) * 8,
            torso_lean=2,
            front_arm_angle=-108 + math.sin(t) * 6,
            sword_angle=-132 + math.sin(t) * 5,
            scarf_wave=t,
            expression="happy",
            sword_glow=(255, 224, 118, 95),
        )

    build_sprite_sheet(pdir / "victory.png", size, 6, vic_fn)

    # Defeat (6 frames — kneel & collapse)
    def defeat_fn(d, i, n, w, h):
        prog = i / max(1, n - 1)
        draw_player_pose(
            d,
            body_dx=-18 * prog,
            body_dy=22 * prog,
            torso_lean=-16 * prog,
            front_arm_angle=30 * prog,
            sword_angle=40 * prog,
            scarf_wave=prog * 2.0,
            expression="hurt" if prog < 0.6 else "ko",
            collapsed=prog,
        )

    build_sprite_sheet(pdir / "defeat.png", size, 6, defeat_fn)


# ======================================================================
# 2. FROSTFANG (Cryo-Lupine Canid Predator — facing LEFT)
#    Frame: 300x240 (600x480 hi-res), Pivot: (155, 214) -> (310, 428)
# ======================================================================
def draw_frostfang_pose(
    draw: ImageDraw.ImageDraw,
    *,
    dx: float = 0,
    dy: float = 0,
    head_dx: float = 0,
    head_dy: float = 0,
    jaw_open: float = 0.0,
    paw_swipe: float = 0.0,
    tail_wave: float = 0.0,
    cryo_glow: float = 0.3,
    hurt: bool = False,
    collapsed: float = 0.0,
) -> None:
    cx = 310 + dx
    ground_y = 428
    torso_y = ground_y - 122 + dy + collapsed * 68

    fur_main = (72, 104, 134, 255)
    fur_shade = (44, 68, 92, 255)
    fur_belly = (206, 226, 240, 255)
    cryo_bright = (118, 228, 252, 255)
    cryo_deep = (58, 152, 198, 255)
    claw_col = (224, 244, 255, 255)

    # Tail with cryo-barbs (right side of creature)
    tw = math.sin(tail_wave) * 24
    tail_pts = [
        (cx + 92, torso_y - 10),
        (cx + 158, torso_y - 46 + tw),
        (cx + 216, torso_y - 26 + tw * 1.2),
        (cx + 188, torso_y + 12 + tw * 0.9),
        (cx + 132, torso_y + 20 + tw * 0.4),
        (cx + 84, torso_y + 18),
    ]
    draw_poly_outline(draw, tail_pts, fill=fur_main, width=6)
    # Ice keratin tail crest
    draw_poly_outline(
        draw,
        [(cx + 168, torso_y - 36 + tw), (cx + 234, torso_y - 46 + tw * 1.2), (cx + 204, torso_y - 12 + tw)],
        fill=cryo_bright,
        width=5,
    )

    # Back legs (far side)
    if collapsed < 0.6:
        draw_capsule(draw, (cx + 70, torso_y + 24), (cx + 96, ground_y - 54), 16, fur_shade, outline_w=5)
        draw_capsule(draw, (cx + 96, ground_y - 54), (cx + 114, ground_y - 14), 14, fur_shade, outline_w=5)
        draw_capsule(draw, (cx - 56, torso_y + 22), (cx - 82, ground_y - 54), 16, fur_shade, outline_w=5)
        draw_capsule(draw, (cx - 82, ground_y - 54), (cx - 98, ground_y - 14), 14, fur_shade, outline_w=5)

    # Muscular lupine torso
    body_pts = [
        (cx - 92, torso_y - 38),
        (cx - 24, torso_y - 52),
        (cx + 68, torso_y - 36),
        (cx + 104, torso_y + 2),
        (cx + 80, torso_y + 42),
        (cx - 22, torso_y + 46),
        (cx - 86, torso_y + 34),
    ]
    draw_poly_outline(draw, body_pts, fill=fur_main, width=6)
    # Pale frost underbelly
    belly_pts = [
        (cx - 72, torso_y + 12),
        (cx + 66, torso_y + 16),
        (cx + 48, torso_y + 42),
        (cx - 60, torso_y + 38),
    ]
    draw.polygon(belly_pts, fill=fur_belly)

    # Dorsal cryogenic vascular spines (translucent cyan biological heat-sinks)
    spine_col = cryo_bright if collapsed < 0.7 else (86, 134, 158, 255)
    for sx, sy, sh_h in [(-56, -42, 46), (-18, -50, 56), (22, -46, 48), (58, -36, 36)]:
        spts = [
            (cx + sx - 12, torso_y + sy + 8),
            (cx + sx + 14, torso_y + sy - sh_h),
            (cx + sx + 18, torso_y + sy + 10),
        ]
        draw_poly_outline(draw, spts, fill=spine_col, width=5)

    # Near hind leg
    if collapsed < 0.7:
        draw_capsule(draw, (cx + 48, torso_y + 24), (cx + 76, ground_y - 58), 20, fur_main, outline_w=6)
        draw_capsule(draw, (cx + 76, ground_y - 58), (cx + 62, ground_y - 14), 15, fur_main, outline_w=5)
        draw_poly_outline(
            draw,
            [(cx + 38, ground_y - 18), (cx + 74, ground_y - 18), (cx + 72, ground_y - 2), (cx + 32, ground_y - 2)],
            fill=fur_belly,
            width=5,
        )

    # Near front leg (animates claw swipe!)
    paw_x = cx - 84 - paw_swipe * 78
    paw_y = ground_y - 14 - paw_swipe * 86 + collapsed * 12
    elbow_x = cx - 54 - paw_swipe * 30
    elbow_y = torso_y + 52 - paw_swipe * 32
    draw_capsule(draw, (cx - 56, torso_y + 18), (elbow_x, elbow_y), 19, fur_main, outline_w=6)
    draw_capsule(draw, (elbow_x, elbow_y), (paw_x, paw_y), 15, fur_belly, outline_w=5)
    # Razor ice-keratin claws
    for ci in range(3):
        cy_off = ci * 8 - 8
        draw_poly_outline(
            draw,
            [(paw_x - 8, paw_y + cy_off - 4), (paw_x - 36 - paw_swipe * 16, paw_y + cy_off + 2), (paw_x - 6, paw_y + cy_off + 6)],
            fill=claw_col,
            width=4,
        )

    # Neck ruff (jagged frost-white fur mane)
    hx = cx - 104 + head_dx
    hy = torso_y - 34 + head_dy + collapsed * 28
    mane = [
        (cx - 84, torso_y - 46),
        (cx - 46, torso_y - 68),
        (cx - 52, torso_y - 20),
        (cx - 38, torso_y + 24),
        (cx - 92, torso_y + 38),
        (hx + 10, hy + 34),
    ]
    draw_poly_outline(draw, mane, fill=fur_belly, width=6)

    # Cryogenic vapor glow around fangs during bite/idle
    if cryo_glow > 0.35 and collapsed < 0.6:
        alpha = int(min(170, cryo_glow * 180))
        draw.ellipse((hx - 110, hy - 8, hx - 20, hy + 68), fill=(120, 232, 255, alpha))

    # Lower jaw (hinges open for Cryo-Venom Bite)
    jaw_drop = jaw_open * 34
    lower_jaw = [
        (hx + 4, hy + 18),
        (hx - 78, hy + 24 + jaw_drop),
        (hx - 62, hy + 42 + jaw_drop),
        (hx + 12, hy + 36),
    ]
    draw_poly_outline(draw, lower_jaw, fill=fur_belly, width=5)

    # Upper skull & snout (facing LEFT)
    skull = [
        (hx + 28, hy - 34),
        (hx - 24, hy - 38),
        (hx - 94, hy - 6 - jaw_open * 8),
        (hx - 82, hy + 18 - jaw_open * 4),
        (hx + 18, hy + 20),
    ]
    draw_poly_outline(draw, skull, fill=fur_main, width=6)

    # Serrated translucent saber fangs (signature Frostfang anatomy)
    fang1 = [(hx - 72, hy + 12 - jaw_open * 4), (hx - 82, hy + 46 + jaw_open * 4), (hx - 58, hy + 14)]
    fang2 = [(hx - 52, hy + 14), (hx - 58, hy + 38 + jaw_open * 4), (hx - 40, hy + 16)]
    draw_poly_outline(draw, fang1, fill=cryo_bright, width=4)
    draw_poly_outline(draw, fang2, fill=cryo_bright, width=4)

    # Swept-back predator ears
    ear_tilt = 22 if hurt else 0
    ear_pts = [(hx + 4, hy - 32), (hx + 46 + ear_tilt, hy - 78 + ear_tilt), (hx + 34, hy - 18)]
    draw_poly_outline(draw, ear_pts, fill=fur_main, width=5)
    draw.polygon([(hx + 14, hy - 34), (hx + 38 + ear_tilt, hy - 64 + ear_tilt), (hx + 30, hy - 26)], fill=cryo_deep)

    # Fierce amber predator eye
    if collapsed > 0.7:
        draw.line([(hx - 36, hy - 14), (hx - 14, hy - 2)], fill=INK, width=5)
        draw.line([(hx - 14, hy - 14), (hx - 36, hy - 2)], fill=INK, width=5)
    else:
        eye_pts = [(hx - 40, hy - 12), (hx - 14, hy - 20), (hx - 16, hy - 4), (hx - 34, hy - 4)]
        draw_poly_outline(draw, eye_pts, fill=(252, 188, 52, 255), width=4)
        draw.ellipse((hx - 30, hy - 14, hx - 22, hy - 6), fill=INK)


def generate_frostfang_sprites() -> None:
    fdir = SPRITES / "monsters" / "frostfang"
    size = (300, 240)

    def idle_fn(d, i, n, w, h):
        t = (i / n) * math.tau
        draw_frostfang_pose(d, dy=math.sin(t) * 6, head_dy=math.sin(t + 0.5) * 4, jaw_open=0.12 + 0.08 * math.sin(t), tail_wave=t, cryo_glow=0.35 + 0.15 * math.sin(t))

    build_sprite_sheet(fdir / "idle.png", size, 6, idle_fn)

    atk = [
        dict(dx=26, dy=14, head_dx=14, jaw_open=0.45, paw_swipe=0.15),
        dict(dx=-18, dy=-12, head_dx=-16, jaw_open=0.75, paw_swipe=0.85, cryo_glow=0.6),
        dict(dx=-52, dy=-4, head_dx=-28, jaw_open=0.85, paw_swipe=1.0, cryo_glow=0.75),
        dict(dx=-40, dy=6, head_dx=-16, jaw_open=0.5, paw_swipe=0.65),
        dict(dx=-14, dy=4, head_dx=-4, jaw_open=0.25, paw_swipe=0.2),
        dict(dx=0, dy=0, head_dx=0, jaw_open=0.1, paw_swipe=0.0),
    ]
    build_sprite_sheet(fdir / "attack.png", size, len(atk), lambda d, i, n, w, h: draw_frostfang_pose(d, tail_wave=i * 0.9, **atk[i]))

    bite = [
        dict(dx=34, dy=12, head_dx=22, head_dy=-10, jaw_open=0.35, cryo_glow=0.65),
        dict(dx=40, dy=16, head_dx=26, head_dy=-14, jaw_open=0.85, cryo_glow=0.95),
        dict(dx=-24, dy=-10, head_dx=-36, head_dy=4, jaw_open=1.0, cryo_glow=1.0),
        dict(dx=-64, dy=0, head_dx=-44, head_dy=10, jaw_open=0.2, cryo_glow=0.95),
        dict(dx=-48, dy=8, head_dx=-26, head_dy=6, jaw_open=0.1, cryo_glow=0.6),
        dict(dx=-18, dy=4, head_dx=-10, head_dy=2, jaw_open=0.15, cryo_glow=0.4),
        dict(dx=0, dy=0, head_dx=0, head_dy=0, jaw_open=0.1, cryo_glow=0.3),
    ]
    build_sprite_sheet(fdir / "bite.png", size, len(bite), lambda d, i, n, w, h: draw_frostfang_pose(d, tail_wave=i * 1.0, **bite[i]))

    hit = [
        dict(dx=30, dy=-8, head_dx=18, head_dy=-12, jaw_open=0.6, hurt=True),
        dict(dx=38, dy=2, head_dx=24, head_dy=-6, jaw_open=0.5, hurt=True),
        dict(dx=22, dy=6, head_dx=12, head_dy=0, jaw_open=0.3, hurt=True),
        dict(dx=8, dy=2, head_dx=4, head_dy=0, jaw_open=0.15, hurt=False),
        dict(dx=0, dy=0, head_dx=0, head_dy=0, jaw_open=0.1, hurt=False),
    ]
    build_sprite_sheet(fdir / "hit.png", size, len(hit), lambda d, i, n, w, h: draw_frostfang_pose(d, tail_wave=i * 0.7, **hit[i]))

    def defeat_fn(d, i, n, w, h):
        p = i / max(1, n - 1)
        draw_frostfang_pose(d, dx=26 * p, dy=16 * p, head_dy=18 * p, jaw_open=0.25 * (1 - p), hurt=True, collapsed=p, cryo_glow=0.1)

    build_sprite_sheet(fdir / "defeat.png", size, 6, defeat_fn)


# ======================================================================
# 3. CARAPAX (Mineralized Chitin Quadruped Juggernaut — facing LEFT)
#    Frame: 320x260 (640x520 hi-res), Pivot: (165, 232) -> (330, 464)
# ======================================================================
def draw_carapax_pose(
    draw: ImageDraw.ImageDraw,
    *,
    dx: float = 0,
    dy: float = 0,
    rear_up: float = 0.0,
    shell_tuck: float = 0.0,
    claw_raise: float = 0.0,
    claw_slam: float = 0.0,
    hurt: bool = False,
    collapsed: float = 0.0,
) -> None:
    cx = 330 + dx
    ground_y = 464
    base_y = ground_y - 134 + dy + shell_tuck * 28 + collapsed * 66 - rear_up * 36

    chitin_dark = (62, 70, 96, 255)
    chitin_mid = (86, 98, 130, 255)
    chitin_ridge = (212, 152, 64, 255)
    chitin_hi = (138, 156, 192, 255)
    under_col = (54, 48, 56, 255)
    claw_col = (196, 178, 146, 255)

    # Armored spiked counterbalance tail (right side)
    tail_pts = [
        (cx + 110, base_y + 18),
        (cx + 206, base_y + 10 + shell_tuck * 18),
        (cx + 242, base_y - 12 + shell_tuck * 28),
        (cx + 208, base_y + 42 + shell_tuck * 14),
        (cx + 108, base_y + 52),
    ]
    draw_poly_outline(draw, tail_pts, fill=chitin_dark, width=6)

    # Far legs
    if collapsed < 0.7:
        draw_capsule(draw, (cx + 84, base_y + 42), (cx + 124, ground_y - 18), 22, under_col, outline_w=6)
        draw_capsule(draw, (cx - 72, base_y + 40 - rear_up * 24), (cx - 116, ground_y - 22 - claw_raise * 70), 22, under_col, outline_w=6)

    # Thick armored underbody
    draw.ellipse((cx - 126, base_y - 18, cx + 132, base_y + 84), fill=under_col, outline=INK, width=6)

    # Layered mineralized dorsal chitin carapace (3 interlocking ridge plates)
    tilt = -rear_up * 18
    plates = [
        # Rear plate
        [(cx + 20, base_y - 68), (cx + 114, base_y - 44), (cx + 144, base_y + 24), (cx + 38, base_y + 38)],
        # Mid main dome plate
        [(cx - 56, base_y - 90 + tilt), (cx + 48, base_y - 82), (cx + 64, base_y + 22), (cx - 54, base_y + 30)],
        # Front shoulder shield plate
        [(cx - 134, base_y - 54 + tilt), (cx - 32, base_y - 84 + tilt), (cx - 18, base_y + 24), (cx - 128, base_y + 34 + tilt)],
    ]
    plate_fills = [chitin_dark, chitin_mid, chitin_mid]
    for pts, pfill in zip(plates, plate_fills):
        draw_poly_outline(draw, pts, fill=pfill, width=7)
        # Mineralized ochre dorsal crest band
        draw.line([pts[0], pts[1]], fill=chitin_ridge, width=10)
        # Specular chitin facet
        mid_x = (pts[0][0] + pts[1][0]) * 0.5
        mid_y = (pts[0][1] + pts[1][1]) * 0.5 + 16
        draw.line([(mid_x - 24, mid_y), (mid_x + 24, mid_y + 6)], fill=chitin_hi, width=5)

    # Dorsal mineral spikes
    for spx, spy in [(-82, -74 + tilt), (-10, -90 + tilt), (58, -74)]:
        draw_poly_outline(
            draw,
            [(cx + spx - 14, base_y + spy + 12), (cx + spx + 4, base_y + spy - 32), (cx + spx + 20, base_y + spy + 14)],
            fill=chitin_ridge,
            width=5,
        )

    # Shell guard glowing mineral lock seams
    if shell_tuck > 0.3:
        alpha = int(190 * shell_tuck)
        draw.arc((cx - 165, base_y - 115, cx + 165, base_y + 115), start=190, end=350, fill=(246, 206, 94, alpha), width=12)

    # Armored head & mandibles (tucks under front plate during Shell Guard!)
    hx = cx - 124 + shell_tuck * 46
    hy = base_y + 14 + tilt + shell_tuck * 18
    head_pts = [
        (hx + 24, hy - 36),
        (hx - 54, hy - 26),
        (hx - 76, hy + 8),
        (hx - 48, hy + 34),
        (hx + 28, hy + 30),
    ]
    draw_poly_outline(draw, head_pts, fill=chitin_dark, width=6)
    # Horned brow ridge
    draw_poly_outline(draw, [(hx - 14, hy - 34), (hx - 74, hy - 54), (hx - 46, hy - 14)], fill=chitin_ridge, width=5)
    # Lower bone-crushing mandible
    draw_poly_outline(draw, [(hx - 44, hy + 18), (hx - 80, hy + 28), (hx - 42, hy + 36)], fill=claw_col, width=4)

    # Recessed orange-amber compound eye
    if collapsed > 0.7:
        draw.line([(hx - 36, hy - 6), (hx - 18, hy + 8)], fill=INK, width=5)
        draw.line([(hx - 18, hy - 6), (hx - 36, hy + 8)], fill=INK, width=5)
    elif shell_tuck < 0.75:
        eye_col = (255, 118, 56, 255) if not hurt else (255, 224, 140, 255)
        draw.ellipse((hx - 38, hy - 10, hx - 16, hy + 6), fill=eye_col, outline=INK, width=4)
        draw.ellipse((hx - 32, hy - 6, hx - 24, hy + 2), fill=INK)

    # Near hind leg
    if collapsed < 0.75:
        draw_capsule(draw, (cx + 62, base_y + 42), (cx + 88, ground_y - 54), 26, chitin_dark, outline_w=6)
        draw_capsule(draw, (cx + 88, ground_y - 54), (cx + 76, ground_y - 16), 24, chitin_mid, outline_w=6)

    # Massive Hydraulic Crusher Forelimb (Signature attack limb!)
    sh_x = cx - 64
    sh_y = base_y + 34 + tilt * 0.6
    claw_x = cx - 126 - claw_slam * 54 + shell_tuck * 36
    claw_y = ground_y - 22 - claw_raise * 124 + claw_slam * 12
    elbow_x = (sh_x + claw_x) * 0.5 + 16
    elbow_y = (sh_y + claw_y) * 0.5 - 24 - claw_raise * 30
    draw_capsule(draw, (sh_x, sh_y), (elbow_x, elbow_y), 26, chitin_mid, outline_w=6)
    draw_capsule(draw, (elbow_x, elbow_y), (claw_x, claw_y), 28, chitin_dark, outline_w=6)
    # Crusher pincer/hammer plate
    hammer = [
        (claw_x + 16, claw_y - 22),
        (claw_x - 42, claw_y - 16),
        (claw_x - 56, claw_y + 12),
        (claw_x - 28, claw_y + 26),
        (claw_x + 22, claw_y + 18),
    ]
    draw_poly_outline(draw, hammer, fill=claw_col, width=6)


def generate_carapax_sprites() -> None:
    cdir = SPRITES / "monsters" / "carapax"
    size = (320, 260)

    def idle_fn(d, i, n, w, h):
        t = (i / n) * math.tau
        draw_carapax_pose(d, dy=math.sin(t) * 5, claw_raise=max(0.0, math.sin(t)) * 0.08)

    build_sprite_sheet(cdir / "idle.png", size, 6, idle_fn)

    atk = [
        dict(dx=16, dy=6, claw_raise=0.55),
        dict(dx=12, dy=-4, rear_up=0.25, claw_raise=0.9),
        dict(dx=-34, dy=4, claw_raise=0.1, claw_slam=0.9),
        dict(dx=-44, dy=10, claw_raise=0.0, claw_slam=1.0),
        dict(dx=-18, dy=6, claw_slam=0.4),
        dict(dx=0, dy=0),
    ]
    build_sprite_sheet(cdir / "attack.png", size, len(atk), lambda d, i, n, w, h: draw_carapax_pose(d, **atk[i]))

    guard = [
        dict(dy=6, shell_tuck=0.35),
        dict(dy=12, shell_tuck=0.85),
        dict(dy=14, shell_tuck=1.0),
        dict(dy=14, shell_tuck=1.0),
        dict(dy=10, shell_tuck=0.75),
        dict(dy=4, shell_tuck=0.3),
    ]
    build_sprite_sheet(cdir / "shell_guard.png", size, len(guard), lambda d, i, n, w, h: draw_carapax_pose(d, **guard[i]))

    slam = [
        dict(dx=22, dy=8, rear_up=0.45, claw_raise=0.5),
        dict(dx=26, dy=-10, rear_up=1.0, claw_raise=1.0),
        dict(dx=10, dy=-16, rear_up=0.9, claw_raise=0.95),
        dict(dx=-42, dy=14, rear_up=0.0, claw_raise=0.0, claw_slam=1.0),
        dict(dx=-48, dy=18, rear_up=0.0, claw_raise=0.0, claw_slam=1.0),
        dict(dx=-22, dy=8, claw_slam=0.45),
        dict(dx=0, dy=0),
    ]
    build_sprite_sheet(cdir / "heavy_slam.png", size, len(slam), lambda d, i, n, w, h: draw_carapax_pose(d, **slam[i]))

    hit = [
        dict(dx=24, dy=-4, hurt=True),
        dict(dx=30, dy=4, hurt=True),
        dict(dx=18, dy=6, hurt=True),
        dict(dx=6, dy=2, hurt=False),
        dict(dx=0, dy=0, hurt=False),
    ]
    build_sprite_sheet(cdir / "hit.png", size, len(hit), lambda d, i, n, w, h: draw_carapax_pose(d, **hit[i]))

    def defeat_fn(d, i, n, w, h):
        p = i / max(1, n - 1)
        draw_carapax_pose(d, dx=18 * p, dy=18 * p, hurt=True, collapsed=p)

    build_sprite_sheet(cdir / "defeat.png", size, 6, defeat_fn)


# ======================================================================
# 4. ILLUSTRATED SIDE-VIEW BATTLE BACKGROUNDS (1280 x 720)
#    Battle Stage: y = 0..486, Ground plane around y = 388..486
# ======================================================================
def draw_vertical_gradient(img: Image.Image, top_rgb: Tuple[int, int, int], bot_rgb: Tuple[int, int, int], y0: int, y1: int) -> None:
    d = ImageDraw.Draw(img)
    span = max(1, y1 - y0)
    for y in range(y0, y1):
        t = (y - y0) / span
        r = int(top_rgb[0] + (bot_rgb[0] - top_rgb[0]) * t)
        g = int(top_rgb[1] + (bot_rgb[1] - top_rgb[1]) * t)
        b = int(top_rgb[2] + (bot_rgb[2] - top_rgb[2]) * t)
        d.line([(0, y), (img.width, y)], fill=(r, g, b, 255))


def _alpha_overlay(base: Image.Image, draw_fn: Callable[[ImageDraw.ImageDraw], None], blur: float = 0.0) -> Image.Image:
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    if blur > 0:
        layer = layer.filter(ImageFilter.GaussianBlur(radius=blur))
    return Image.alpha_composite(base, layer)


def _draw_anime_cloud(d: ImageDraw.ImageDraw, cx: float, cy: float, scale: float, tint: Tuple[int, int, int], alpha: int) -> None:
    puffs = [
        (-86, 8, 48, 22),
        (-36, -6, 62, 32),
        (24, -10, 68, 34),
        (82, 6, 52, 24),
        (0, 14, 118, 20),
    ]
    col_hi = (tint[0], tint[1], tint[2], alpha)
    col_sh = (max(0, tint[0] - 32), max(0, tint[1] - 28), max(0, tint[2] - 18), int(alpha * 0.85))
    for ox, oy, rx, ry in puffs:
        d.ellipse((cx + ox * scale - rx * scale, cy + (oy + 7) * scale - ry * scale, cx + ox * scale + rx * scale, cy + (oy + 7) * scale + ry * scale), fill=col_sh)
    for ox, oy, rx, ry in puffs:
        d.ellipse((cx + ox * scale - rx * scale, cy + oy * scale - ry * scale, cx + ox * scale + rx * scale, cy + oy * scale + ry * scale), fill=col_hi)


def generate_backgrounds() -> None:
    BACKGROUNDS.mkdir(parents=True, exist_ok=True)
    W, H = 1280, 720

    # --- 1. FROZEN FOREST (Frostfang habitat, colossal Icewall in distance) ---
    bg = Image.new("RGBA", (W, H), (16, 24, 38, 255))
    draw_vertical_gradient(bg, (28, 62, 112), (162, 216, 240), 0, 395)

    # Soft anime sky clouds & subtle cyan aurora ribbon
    bg = _alpha_overlay(
        bg,
        lambda d: (
            d.polygon([(0, 88), (380, 44), (860, 78), (1280, 36), (1280, 96), (820, 128), (360, 96), (0, 134)], fill=(128, 232, 248, 52)),
            _draw_anime_cloud(d, 210, 84, 1.05, (238, 248, 255), 145),
            _draw_anime_cloud(d, 690, 66, 1.2, (240, 250, 255), 135),
            _draw_anime_cloud(d, 1080, 94, 0.95, (234, 246, 255), 135),
        ),
        blur=1.5,
    )
    d = ImageDraw.Draw(bg)

    # Distant Colossal ICEWALL Boundary (signature ÉTRAVEN landmark!)
    icewall_pts = [
        (0, 385), (0, 148), (120, 130), (240, 154), (370, 112), (520, 138),
        (650, 98), (790, 134), (940, 104), (1090, 142), (1210, 118), (1280, 140), (1280, 385),
    ]
    d.polygon(icewall_pts, fill=(134, 190, 224, 255))
    for x0, top_y, x1, mid_y in [(40, 138, 210, 360), (370, 112, 500, 360), (650, 98, 810, 360), (940, 104, 1120, 360)]:
        d.polygon([(x0, top_y), (x0 + 70, top_y + 18), (x1, mid_y), (x0 - 20, mid_y)], fill=(176, 224, 248, 255))
    d.line(icewall_pts[1:-1], fill=(228, 248, 255, 255), width=4)

    # Atmospheric cold valley mist between Icewall & ridges
    bg = _alpha_overlay(
        bg,
        lambda d: d.rectangle((0, 215, W, 330), fill=(208, 236, 250, 75)),
        blur=18.0,
    )
    d = ImageDraw.Draw(bg)

    # Midground snow-covered pine ridges
    ridge1 = [(0, 390), (0, 274), (160, 236), (340, 268), (540, 222), (760, 262), (980, 226), (1180, 256), (1280, 240), (1280, 390)]
    d.polygon(ridge1, fill=(68, 104, 138, 255))
    d.line(ridge1[1:-1], fill=(26, 42, 62, 255), width=3)

    # Layered cartoon pine trees (back & mid rows)
    rng = random.Random(42)
    for row, (base_y, scale, col, snow_col) in enumerate([
        (356, 0.75, (42, 74, 96, 255), (192, 224, 242, 255)),
        (386, 1.05, (30, 58, 76, 255), (218, 238, 250, 255)),
    ]):
        for tx in range(-20, 1310, int(74 / scale)):
            jx = tx + rng.randint(-14, 14)
            if row == 1 and 260 < jx < 1020 and rng.random() < 0.55:
                continue
            th = int(rng.randint(86, 128) * scale)
            tw = int(38 * scale)
            d.rectangle((jx - 5, base_y - 16, jx + 5, base_y + 10), fill=(52, 42, 40, 255))
            for tier in range(3):
                ty = base_y - 18 - tier * int(th * 0.27)
                w_tier = int(tw * (1.0 - tier * 0.22))
                h_tier = int(th * 0.42)
                tri = [(jx, ty - h_tier), (jx - w_tier, ty), (jx + w_tier, ty)]
                d.polygon(tri, fill=col)
                d.line(tri + [tri[0]], fill=(18, 30, 44, 255), width=2)
                cap = [(jx, ty - h_tier), (jx - int(w_tier * 0.62), ty - int(h_tier * 0.44)), (jx + int(w_tier * 0.62), ty - int(h_tier * 0.44))]
                d.polygon(cap, fill=snow_col)

    # Shared side-view ground plane (clean high-contrast snowfield arena y = 382..495)
    draw_vertical_gradient(bg, (198, 224, 240), (144, 178, 206), 382, 495)
    d = ImageDraw.Draw(bg)
    d.line([(0, 384), (W, 384)], fill=(48, 74, 102, 255), width=4)
    d.ellipse((140, 412, 1140, 476), fill=(172, 204, 226, 255))
    d.ellipse((200, 422, 1080, 466), fill=(186, 216, 236, 255))

    # Foreground snow-dusted rocks on extreme edges
    for rx, ry, rw, rh in [(54, 416, 62, 30), (1222, 418, 74, 34), (636, 392, 48, 16)]:
        pts = [(rx - rw, ry + rh), (rx - rw * 0.7, ry - rh * 0.5), (rx + rw * 0.1, ry - rh), (rx + rw * 0.85, ry - rh * 0.3), (rx + rw, ry + rh)]
        draw_poly_outline(d, pts, fill=(78, 96, 118, 255), width=3)
        d.polygon([pts[1], pts[2], (rx + rw * 0.4, ry - rh * 0.35), (rx - rw * 0.2, ry - rh * 0.1)], fill=(224, 240, 252, 255))

    # Crisp snow motes
    snow_layer = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(snow_layer)
    for _ in range(60):
        sx = rng.randint(10, W - 10)
        sy = rng.randint(12, 370)
        sr = rng.choice([2, 2, 3])
        sd.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(244, 252, 255, 165))
    bg = Image.alpha_composite(bg, snow_layer)
    bg.save(BACKGROUNDS / "frozen_forest_bg.png")

    # --- 2. RUINED OUTPOST (Carapax habitat — shattered frontier walls & dusk sky) ---
    bg2 = Image.new("RGBA", (W, H), (20, 22, 34, 255))
    draw_vertical_gradient(bg2, (42, 52, 86), (224, 152, 98), 0, 392)

    # Soft low dusk sun glow & warm clouds
    bg2 = _alpha_overlay(
        bg2,
        lambda d: (
            d.ellipse((510, 150, 770, 410), fill=(255, 206, 134, 90)),
            d.ellipse((555, 195, 725, 365), fill=(255, 232, 178, 125)),
            _draw_anime_cloud(d, 245, 96, 1.15, (246, 204, 168), 125),
            _draw_anime_cloud(d, 855, 86, 1.25, (244, 198, 162), 120),
            _draw_anime_cloud(d, 1110, 140, 0.9, (238, 184, 148), 110),
        ),
        blur=1.8,
    )
    d2 = ImageDraw.Draw(bg2)

    # Distant breached Icewall silhouette in dusk violet (extends cleanly to y=390)
    breach = [
        (0, 390), (0, 164), (180, 148), (380, 170), (520, 144), (595, 252),
        (685, 256), (760, 142), (940, 158), (1140, 134), (1280, 154), (1280, 390),
    ]
    d2.polygon(breach, fill=(84, 90, 124, 255))
    d2.line(breach[1:-1], fill=(182, 188, 218, 255), width=3)

    # Soft dusk mist behind the ruins
    bg2 = _alpha_overlay(bg2, lambda d: d.rectangle((0, 260, W, 386), fill=(218, 164, 130, 58)), blur=16.0)
    d2 = ImageDraw.Draw(bg2)

    # Midground ruined frontier watchtower with battlements & masonry slits
    tower = [(936, 386), (948, 176), (998, 176), (1006, 208), (1034, 192), (1054, 238), (1066, 386)]
    draw_poly_outline(d2, tower, fill=(72, 70, 86, 255), width=4)
    d2.rectangle((978, 224, 994, 268), fill=(36, 34, 46, 255), outline=INK, width=2)
    for by in range(214, 376, 28):
        d2.line([(948, by), (1054, by)], fill=(54, 52, 66, 255), width=2)

    # Broken rampart walls left & center-left
    wall_l = [(0, 386), (0, 242), (110, 242), (128, 282), (195, 274), (222, 322), (298, 318), (324, 386)]
    draw_poly_outline(d2, wall_l, fill=(80, 76, 92, 255), width=4)
    for by in range(268, 380, 26):
        d2.line([(4, by), (min(310, 110 + (by - 240) * 2), by)], fill=(58, 56, 70, 255), width=2)

    # Broken arch ruins in mid-distance
    draw_poly_outline(d2, [(440, 386), (446, 294), (482, 294), (486, 386)], fill=(66, 66, 82, 255), width=3)
    draw_poly_outline(d2, [(790, 386), (798, 306), (836, 290), (848, 386)], fill=(66, 66, 82, 255), width=3)

    # Tattered expedition banner pole
    d2.line([(172, 184), (172, 320)], fill=(40, 34, 40, 255), width=6)
    draw_poly_outline(d2, [(174, 190), (246, 204), (220, 222), (238, 238), (174, 244)], fill=(188, 62, 56, 255), width=3)

    # Cracked stone & ash-snow battlefield ground plane (y = 382..495)
    draw_vertical_gradient(bg2, (132, 126, 134), (86, 84, 96), 382, 495)
    d2 = ImageDraw.Draw(bg2)
    d2.line([(0, 384), (W, 384)], fill=(40, 36, 46, 255), width=4)
    for sx in range(80, 1240, 140):
        d2.line([(sx, 386), (sx - 48, 488)], fill=(66, 64, 76, 255), width=2)
    d2.line([(0, 418), (W, 418)], fill=(66, 64, 76, 255), width=2)
    d2.line([(0, 454), (W, 454)], fill=(66, 64, 76, 255), width=2)

    bg2 = _alpha_overlay(bg2, lambda d: d.ellipse((190, 416, 1090, 472), fill=(154, 148, 158, 72)))
    d2 = ImageDraw.Draw(bg2)
    for rx, ry, rw, rh in [(68, 412, 74, 34), (1216, 416, 80, 34)]:
        pts = [(rx - rw, ry + rh), (rx - rw * 0.65, ry - rh * 0.6), (rx + rw * 0.2, ry - rh), (rx + rw, ry + rh)]
        draw_poly_outline(d2, pts, fill=(96, 92, 104, 255), width=3)

    bg2.save(BACKGROUNDS / "ruined_outpost_bg.png")


# ======================================================================
# 5. CARTOON ANIME BATTLE VFX SPRITE SHEETS (220 x 220 x 6 frames)
# ======================================================================
def generate_vfx() -> None:
    EFFECTS.mkdir(parents=True, exist_ok=True)
    size = (220, 220)

    def slash_arc(d, i, n, w, h):
        p = i / (n - 1)
        alpha = int(255 * (1.0 - abs(p - 0.45) * 1.45))
        alpha = max(0, min(255, alpha))
        r = 120 + p * 60
        bbox = (w * 0.5 - r, h * 0.5 - r, w * 0.5 + r, h * 0.5 + r)
        d.arc(bbox, start=-55 + p * 25, end=120 + p * 25, fill=(255, 240, 170, alpha), width=int(34 * (1.1 - p * 0.7)))
        d.arc((bbox[0] + 10, bbox[1] + 10, bbox[2] - 10, bbox[3] - 10), start=-45 + p * 25, end=110 + p * 25, fill=(255, 255, 255, alpha), width=14)
        # Anime impact sparks
        for a in range(0, 360, 60):
            rad = math.radians(a + i * 18)
            r0 = 40 + p * 80
            r1 = r0 + 55 * (1.0 - p * 0.5)
            d.line([(w * 0.5 + math.cos(rad) * r0, h * 0.5 + math.sin(rad) * r0), (w * 0.5 + math.cos(rad) * r1, h * 0.5 + math.sin(rad) * r1)], fill=(255, 224, 120, alpha), width=7)

    build_sprite_sheet(EFFECTS / "slash_arc.png", size, 6, slash_arc)

    def power_slash_vfx(d, i, n, w, h):
        p = i / (n - 1)
        alpha = max(0, min(255, int(255 * (1.0 - max(0, p - 0.35) * 1.45))))
        r = 115 + p * 85
        bbox = (w * 0.5 - r, h * 0.5 - r, w * 0.5 + r, h * 0.5 + r)
        d.arc(bbox, start=-85, end=85, fill=(246, 108, 42, alpha), width=int(52 * (1.15 - p * 0.65)))
        d.arc((bbox[0] + 16, bbox[1] + 16, bbox[2] - 16, bbox[3] - 16), start=-75, end=75, fill=(255, 226, 120, alpha), width=24)
        # Impact star burst
        pts = []
        for k in range(12):
            ang = math.radians(k * 30 + p * 20)
            rad = (135 if k % 2 == 0 else 48) * (0.5 + p * 0.7)
            pts.append((w * 0.5 + math.cos(ang) * rad, h * 0.5 + math.sin(ang) * rad))
        d.polygon(pts, fill=(255, 198, 86, int(alpha * 0.8)))

    build_sprite_sheet(EFFECTS / "power_slash_vfx.png", size, 6, power_slash_vfx)

    def rapid_slash_vfx(d, i, n, w, h):
        p = i / (n - 1)
        alpha = max(0, min(255, int(255 * (1.0 - max(0, p - 0.4) * 1.5))))
        span = 110 + p * 75
        w_line = max(6, int(28 * (1.1 - p * 0.65)))
        d.line([(w * 0.5 - span, h * 0.5 - span * 0.7), (w * 0.5 + span, h * 0.5 + span * 0.7)], fill=(96, 218, 255, alpha), width=w_line)
        d.line([(w * 0.5 - span, h * 0.5 - span * 0.7), (w * 0.5 + span, h * 0.5 + span * 0.7)], fill=(255, 255, 255, alpha), width=max(3, w_line // 2))
        if i >= 1:
            d.line([(w * 0.5 + span, h * 0.5 - span * 0.7), (w * 0.5 - span, h * 0.5 + span * 0.7)], fill=(120, 232, 255, alpha), width=w_line)
            d.line([(w * 0.5 + span, h * 0.5 - span * 0.7), (w * 0.5 - span, h * 0.5 + span * 0.7)], fill=(255, 255, 255, alpha), width=max(3, w_line // 2))

    build_sprite_sheet(EFFECTS / "rapid_slash_vfx.png", size, 6, rapid_slash_vfx)

    def bite_fangs(d, i, n, w, h):
        p = i / (n - 1)
        alpha = max(0, min(255, int(255 * (1.0 - max(0, p - 0.45) * 1.6))))
        gap = max(0, int((1.0 - min(1.0, p * 1.8)) * 90))
        cy = h * 0.5
        # Upper and lower cartoon ice fangs snapping shut
        for x_off, flen in [(-92, 68), (-36, 92), (36, 92), (92, 68)]:
            d.polygon([(w * 0.5 + x_off - 24, cy - 115 + gap), (w * 0.5 + x_off, cy - 115 + gap + flen), (w * 0.5 + x_off + 24, cy - 115 + gap)], fill=(140, 234, 255, alpha), outline=(24, 52, 78, alpha))
            d.polygon([(w * 0.5 + x_off - 22, cy + 115 - gap), (w * 0.5 + x_off, cy + 115 - gap - flen), (w * 0.5 + x_off + 22, cy + 115 - gap)], fill=(140, 234, 255, alpha), outline=(24, 52, 78, alpha))
        if p > 0.35:
            r = 50 + (p - 0.35) * 160
            d.ellipse((w * 0.5 - r, cy - r * 0.5, w * 0.5 + r, cy + r * 0.5), outline=(220, 250, 255, alpha), width=12)

    build_sprite_sheet(EFFECTS / "bite_fangs.png", size, 6, bite_fangs)

    def frost_burst(d, i, n, w, h):
        p = i / (n - 1)
        alpha = max(0, min(255, int(255 * (1.0 - p * 0.85))))
        r = 45 + p * 145
        d.ellipse((w * 0.5 - r, h * 0.5 - r, w * 0.5 + r, h * 0.5 + r), outline=(128, 228, 255, alpha), width=16)
        for k in range(8):
            ang = math.radians(k * 45 + 15)
            d0 = 25 + p * 55
            d1 = 90 + p * 105
            cx0, cy0 = w * 0.5 + math.cos(ang) * d0, h * 0.5 + math.sin(ang) * d0
            cx1, cy1 = w * 0.5 + math.cos(ang) * d1, h * 0.5 + math.sin(ang) * d1
            nx, ny = -math.sin(ang) * 16, math.cos(ang) * 16
            d.polygon([(cx0 + nx, cy0 + ny), (cx1, cy1), (cx0 - nx, cy0 - ny)], fill=(176, 242, 255, alpha))

    build_sprite_sheet(EFFECTS / "frost_burst.png", size, 6, frost_burst)

    def heavy_impact(d, i, n, w, h):
        p = i / (n - 1)
        alpha = max(0, min(255, int(255 * (1.0 - p * 0.88))))
        r = 55 + p * 145
        d.ellipse((w * 0.5 - r, h * 0.5 - r * 0.72, w * 0.5 + r, h * 0.5 + r * 0.72), outline=(244, 178, 72, alpha), width=22)
        d.ellipse((w * 0.5 - r * 0.65, h * 0.5 - r * 0.45, w * 0.5 + r * 0.65, h * 0.5 + r * 0.45), outline=(255, 244, 210, alpha), width=12)
        for k in range(7):
            ang = math.radians(k * 52 + 12)
            dist = 45 + p * 135
            rx, ry = w * 0.5 + math.cos(ang) * dist, h * 0.5 + math.sin(ang) * dist * 0.75
            d.polygon([(rx - 14, ry), (rx, ry - 16), (rx + 14, ry + 4), (rx - 4, ry + 14)], fill=(120, 112, 118, alpha))

    build_sprite_sheet(EFFECTS / "heavy_impact.png", size, 6, heavy_impact)

    def shield_aura(d, i, n, w, h):
        p = i / (n - 1)
        alpha = max(0, min(255, int(230 * math.sin(p * math.pi))))
        r = 110 + p * 42
        hex_pts = [(w * 0.5 + math.cos(math.radians(k * 60 - 30)) * r, h * 0.5 + math.sin(math.radians(k * 60 - 30)) * r) for k in range(6)]
        d.polygon(hex_pts, fill=(92, 198, 242, int(alpha * 0.35)))
        d.line(hex_pts + [hex_pts[0]], fill=(166, 234, 255, alpha), width=14)
        r2 = r * 0.72
        hex2 = [(w * 0.5 + math.cos(math.radians(k * 60 - 30)) * r2, h * 0.5 + math.sin(math.radians(k * 60 - 30)) * r2) for k in range(6)]
        d.line(hex2 + [hex2[0]], fill=(246, 214, 112, alpha), width=8)

    build_sprite_sheet(EFFECTS / "shield_aura.png", size, 6, shield_aura)

    def heal_sparkle(d, i, n, w, h):
        p = i / (n - 1)
        alpha = max(0, min(255, int(250 * math.sin(max(0.05, p) * math.pi))))
        for ox, oy, sc in [(-75, 40, 1.0), (0, -10, 1.3), (78, 55, 0.9), (-42, -55, 0.8), (52, -48, 1.05)]:
            cx = w * 0.5 + ox
            cy = h * 0.5 + oy - p * 110
            s = int(24 * sc)
            t = int(8 * sc)
            d.rectangle((cx - t, cy - s, cx + t, cy + s), fill=(98, 240, 162, alpha))
            d.rectangle((cx - s, cy - t, cx + s, cy + t), fill=(98, 240, 162, alpha))
            d.rectangle((cx - t // 2, cy - s // 2, cx + t // 2, cy + s // 2), fill=(240, 255, 248, alpha))

    build_sprite_sheet(EFFECTS / "heal_sparkle.png", size, 6, heal_sparkle)

    def part_break(d, i, n, w, h):
        p = i / (n - 1)
        alpha = max(0, min(255, int(255 * (1.0 - p * 0.8))))
        r = 65 + p * 145
        d.ellipse((w * 0.5 - r, h * 0.5 - r, w * 0.5 + r, h * 0.5 + r), outline=(255, 184, 58, alpha), width=18)
        for k in range(9):
            ang = math.radians(k * 40 + 8)
            dist = 42 + p * 145
            fx, fy = w * 0.5 + math.cos(ang) * dist, h * 0.5 + math.sin(ang) * dist
            d.polygon([(fx - 18, fy - 8), (fx + 10, fy - 18), (fx + 18, fy + 10), (fx - 8, fy + 16)], fill=(238, 168, 66, alpha), outline=(44, 30, 22, alpha))

    build_sprite_sheet(EFFECTS / "part_break.png", size, 6, part_break)


# ======================================================================
# 6. CARTOON RPG ICONS & PORTRAITS (64 x 64 transparent PNGs)
# ======================================================================
def make_icon(name: str, draw_fn: Callable[[ImageDraw.ImageDraw], None]) -> None:
    ICONS.mkdir(parents=True, exist_ok=True)
    hi = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(hi)
    draw_fn(d)
    hi.resize((64, 64), Image.Resampling.LANCZOS).save(ICONS / f"{name}.png")


def generate_icons() -> None:
    def badge(d: ImageDraw.ImageDraw, bg_col: Tuple[int, int, int, int]) -> None:
        d.rounded_rectangle((6, 6, 122, 122), radius=22, fill=bg_col, outline=INK, width=6)
        d.rounded_rectangle((12, 12, 116, 54), radius=16, fill=(255, 255, 255, 42))

    # Action Icons
    def ic_attack(d):
        badge(d, (164, 58, 54, 255))
        draw_poly_outline(d, [(32, 94), (86, 26), (102, 24), (98, 44), (44, 102)], fill=(224, 234, 244, 255), width=5)
        draw_poly_outline(d, [(24, 82), (50, 104), (42, 112), (18, 90)], fill=(236, 182, 66, 255), width=4)

    def ic_technique(d):
        badge(d, (46, 104, 166, 255))
        d.arc((22, 22, 106, 106), start=-50, end=190, fill=(138, 228, 255, 255), width=16)
        pts = [(64, 24), (74, 52), (102, 62), (74, 72), (64, 102), (54, 72), (26, 62), (54, 52)]
        draw_poly_outline(d, pts, fill=(252, 226, 112, 255), width=4)

    def ic_item(d):
        badge(d, (46, 128, 86, 255))
        draw_poly_outline(d, [(50, 24), (78, 24), (78, 42), (96, 66), (94, 102), (34, 102), (32, 66), (50, 42)], fill=(208, 236, 222, 255), width=5)
        d.polygon([(38, 72), (90, 72), (88, 96), (40, 96)], fill=(86, 224, 134, 255))
        d.rectangle((50, 18, 78, 30), fill=(154, 104, 62, 255), outline=INK, width=4)

    def ic_defend(d):
        badge(d, (168, 122, 42, 255))
        shield = [(64, 20), (102, 34), (96, 78), (64, 108), (32, 78), (26, 34)]
        draw_poly_outline(d, shield, fill=(184, 202, 222, 255), width=5)
        d.polygon([(64, 28), (92, 38), (88, 74), (64, 98)], fill=(134, 154, 178, 255))

    # Technique Icons
    def ic_power_slash(d):
        badge(d, (176, 74, 34, 255))
        d.arc((18, 18, 110, 110), start=-110, end=50, fill=(255, 206, 84, 255), width=20)
        draw_poly_outline(d, [(28, 96), (92, 24), (104, 36), (42, 106)], fill=(244, 248, 255, 255), width=5)

    def ic_rapid_strike(d):
        badge(d, (36, 118, 152, 255))
        d.line([(24, 96), (104, 28)], fill=(156, 238, 255, 255), width=16)
        d.line([(24, 32), (104, 98)], fill=(255, 255, 255, 255), width=14)
        d.line([(24, 96), (104, 28)], fill=(255, 255, 255, 255), width=6)

    def ic_def_stance(d):
        badge(d, (54, 92, 134, 255))
        hex_p = [(64 + math.cos(math.radians(k * 60 - 30)) * 42, 64 + math.sin(math.radians(k * 60 - 30)) * 42) for k in range(6)]
        draw_poly_outline(d, hex_p, fill=(116, 204, 242, 255), width=5)
        draw_poly_outline(d, [(58, 28), (70, 28), (70, 94), (58, 94)], fill=(238, 244, 252, 255), width=4)
        draw_poly_outline(d, [(44, 72), (84, 72), (84, 82), (44, 82)], fill=(232, 178, 66, 255), width=4)

    # Item Icons
    def ic_salve(d):
        badge(d, (42, 122, 82, 255))
        d.rounded_rectangle((30, 44, 98, 102), radius=14, fill=(214, 232, 224, 255), outline=INK, width=5)
        d.rounded_rectangle((26, 32, 102, 50), radius=8, fill=(144, 92, 54, 255), outline=INK, width=5)
        d.rectangle((58, 56, 70, 92), fill=(72, 206, 114, 255))
        d.rectangle((46, 68, 82, 80), fill=(72, 206, 114, 255))

    def ic_tonic(d):
        badge(d, (38, 86, 152, 255))
        draw_poly_outline(d, [(52, 22), (76, 22), (76, 44), (96, 74), (92, 104), (36, 104), (32, 74), (52, 44)], fill=(198, 226, 252, 255), width=5)
        d.polygon([(38, 72), (90, 72), (88, 98), (40, 98)], fill=(78, 186, 255, 255))

    def ic_antidote(d):
        badge(d, (148, 88, 42, 255))
        draw_poly_outline(d, [(32, 88), (82, 30), (98, 44), (48, 102)], fill=(246, 198, 112, 255), width=5)
        d.line([(86, 36), (106, 18)], fill=(230, 240, 250, 255), width=6)

    # Portraits
    def ic_player(d):
        badge(d, (46, 78, 104, 255))
        # Close-up Kaelen anime bust
        d.polygon([(24, 120), (36, 86), (92, 86), (104, 120)], fill=(206, 62, 58, 255), outline=INK)
        d.ellipse((34, 26, 94, 94), fill=(248, 214, 186, 255), outline=INK, width=5)
        d.polygon([(26, 52), (32, 18), (58, 28), (74, 14), (96, 32), (104, 52), (84, 42), (64, 52), (46, 40)], fill=(42, 48, 66, 255), outline=INK)
        d.rectangle((34, 40, 94, 52), fill=(56, 74, 96, 255), outline=INK, width=3)
        d.ellipse((46, 56, 60, 70), fill=(255, 255, 255, 255), outline=INK, width=3)
        d.ellipse((68, 56, 82, 70), fill=(255, 255, 255, 255), outline=INK, width=3)
        d.ellipse((50, 59, 57, 68), fill=(228, 146, 44, 255))
        d.ellipse((72, 59, 79, 68), fill=(228, 146, 44, 255))

    def ic_frostfang(d):
        badge(d, (38, 72, 108, 255))
        draw_poly_outline(d, [(28, 78), (44, 34), (88, 28), (104, 62), (76, 96), (34, 96)], fill=(72, 104, 134, 255), width=5)
        draw_poly_outline(d, [(32, 78), (24, 108), (46, 84)], fill=(128, 232, 255, 255), width=4)
        draw_poly_outline(d, [(50, 82), (48, 104), (62, 84)], fill=(128, 232, 255, 255), width=4)
        draw_poly_outline(d, [(48, 52), (72, 46), (68, 62), (52, 62)], fill=(252, 188, 52, 255), width=3)

    def ic_carapax(d):
        badge(d, (64, 54, 78, 255))
        draw_poly_outline(d, [(22, 84), (36, 36), (96, 32), (108, 86), (64, 104)], fill=(86, 98, 130, 255), width=5)
        draw_poly_outline(d, [(26, 48), (62, 20), (96, 44), (64, 56)], fill=(212, 152, 64, 255), width=5)
        d.ellipse((38, 64, 56, 78), fill=(255, 118, 56, 255), outline=INK, width=3)
        d.ellipse((72, 64, 90, 78), fill=(255, 118, 56, 255), outline=INK, width=3)

    for name, fn in [
        ("icon_attack", ic_attack),
        ("icon_technique", ic_technique),
        ("icon_item", ic_item),
        ("icon_defend", ic_defend),
        ("icon_power_slash", ic_power_slash),
        ("icon_rapid_strike", ic_rapid_strike),
        ("icon_defensive_stance", ic_def_stance),
        ("icon_salve", ic_salve),
        ("icon_tonic", ic_tonic),
        ("icon_antidote", ic_antidote),
        ("icon_player", ic_player),
        ("icon_frostfang", ic_frostfang),
        ("icon_carapax", ic_carapax),
    ]:
        make_icon(name, fn)

    # Multi-size Windows application icon (etraven.ico)
    ico_hi = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    idraw = ImageDraw.Draw(ico_hi)
    idraw.rounded_rectangle((12, 12, 244, 244), radius=46, fill=(24, 38, 62, 255), outline=(236, 178, 66, 255), width=12)
    idraw.rounded_rectangle((24, 24, 232, 112), radius=34, fill=(255, 255, 255, 28))
    # Frontier broadsword & ice fang emblem
    draw_poly_outline(idraw, [(62, 194), (174, 52), (206, 46), (196, 86), (86, 210)], fill=(220, 234, 248, 255), width=10)
    draw_poly_outline(idraw, [(46, 166), (102, 212), (86, 228), (34, 182)], fill=(236, 178, 66, 255), width=8)
    draw_poly_outline(idraw, [(66, 62), (104, 108), (74, 122)], fill=(116, 222, 248, 255), width=8)
    draw_poly_outline(idraw, [(188, 138), (212, 198), (156, 176)], fill=(238, 126, 56, 255), width=8)
    ico_hi.save(ICONS / "etraven.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


# ======================================================================
# 7. SYNTHESIZED WAV AUDIO SFX
# ======================================================================
def write_wav(path: Path, samples: List[float], rate: int = 22050) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        packed = bytearray()
        for s in samples:
            val = max(-1.0, min(1.0, s))
            packed.extend(struct.pack("<h", int(val * 32000)))
        wf.writeframes(bytes(packed))


def generate_audio() -> None:
    rate = 22050
    rng = random.Random(7)

    def synth(duration: float, fn: Callable[[float, float], float]) -> List[float]:
        n = int(rate * duration)
        return [fn(i / rate, i / max(1, n - 1)) for i in range(n)]

    # Sword slash (crisp metallic swoosh)
    write_wav(AUDIO / "slash.wav", synth(0.22, lambda t, p: (1.0 - p) * (0.55 * rng.uniform(-1, 1) * math.exp(-p * 3.5) + 0.45 * math.sin(math.tau * (980 - 620 * p) * t))))
    # Power slash (deep heavy cleave + metallic ring)
    write_wav(AUDIO / "power_slash.wav", synth(0.36, lambda t, p: (1.0 - p) * (0.5 * math.sin(math.tau * (320 - 180 * p) * t) + 0.45 * rng.uniform(-1, 1) * math.exp(-p * 2.4) + 0.25 * math.sin(math.tau * 1240 * t) * math.exp(-p * 4))))
    # Rapid hit (quick crisp double snap)
    write_wav(AUDIO / "rapid_hit.wav", synth(0.18, lambda t, p: (1.0 - p) * (0.5 * math.sin(math.tau * (1150 - 700 * p) * t) + 0.45 * rng.uniform(-1, 1))))
    # Cryo bite (crunchy snap + icy shimmer)
    write_wav(AUDIO / "bite.wav", synth(0.30, lambda t, p: (1.0 - p) * (0.55 * rng.uniform(-1, 1) * math.exp(-p * 4.5) + 0.35 * math.sin(math.tau * (1600 - 400 * p) * t) * math.exp(-p * 2.5) + 0.3 * math.sin(math.tau * 180 * t))))
    # Heavy slam (low seismic thud)
    write_wav(AUDIO / "heavy_slam.wav", synth(0.42, lambda t, p: (1.0 - p) * (0.75 * math.sin(math.tau * (135 - 88 * p) * t) + 0.35 * rng.uniform(-1, 1) * math.exp(-p * 3.2))))
    # Guard / Shell Guard (resonant steel chime)
    write_wav(AUDIO / "guard.wav", synth(0.28, lambda t, p: math.exp(-p * 4.5) * (0.5 * math.sin(math.tau * 620 * t) + 0.35 * math.sin(math.tau * 930 * t))))
    # Hit impact
    write_wav(AUDIO / "hit.wav", synth(0.16, lambda t, p: (1.0 - p) * (0.6 * math.sin(math.tau * (210 - 110 * p) * t) + 0.4 * rng.uniform(-1, 1))))
    # Critical hit
    write_wav(AUDIO / "crit.wav", synth(0.32, lambda t, p: (1.0 - p) * (0.5 * math.sin(math.tau * (880 + 420 * (1 - p)) * t) + 0.45 * math.sin(math.tau * (240 - 120 * p) * t) + 0.35 * rng.uniform(-1, 1) * math.exp(-p * 3))))
    # Heal / Item recovery (rising harmonic arpeggio)
    def heal_fn(t, p):
        freq = 523 if p < 0.33 else (659 if p < 0.66 else 784)
        return math.exp(-p * 2.2) * 0.55 * math.sin(math.tau * freq * t)
    write_wav(AUDIO / "heal.wav", synth(0.36, heal_fn))
    # Part break (dramatic shatter)
    write_wav(AUDIO / "part_break.wav", synth(0.40, lambda t, p: (1.0 - p) * (0.6 * rng.uniform(-1, 1) * math.exp(-p * 2.5) + 0.4 * math.sin(math.tau * (480 - 280 * p) * t) + 0.3 * math.sin(math.tau * 1420 * t) * math.exp(-p * 3))))
    # UI hover & click
    write_wav(AUDIO / "ui_hover.wav", synth(0.05, lambda t, p: (1.0 - p) * 0.25 * math.sin(math.tau * 760 * t)))
    write_wav(AUDIO / "ui_click.wav", synth(0.08, lambda t, p: (1.0 - p) * 0.38 * math.sin(math.tau * (580 + 260 * p) * t)))
    # Victory fanfare
    def vic_fn(t, p):
        notes = [523.25, 659.25, 783.99, 1046.5]
        idx = min(3, int(p * 4))
        return (1.0 - p * 0.45) * 0.45 * math.sin(math.tau * notes[idx] * t)
    write_wav(AUDIO / "victory.wav", synth(0.65, vic_fn))
    # Defeat tone
    def def_fn(t, p):
        notes = [392.0, 349.23, 311.13, 261.63]
        idx = min(3, int(p * 4))
        return (1.0 - p * 0.3) * 0.45 * math.sin(math.tau * notes[idx] * t)
    write_wav(AUDIO / "defeat.wav", synth(0.75, def_fn))


def main() -> None:
    print("Generating ÉTRAVEN sprites, backgrounds, VFX, icons, and audio...")
    generate_player_sprites()
    generate_frostfang_sprites()
    generate_carapax_sprites()
    generate_backgrounds()
    generate_vfx()
    generate_icons()
    generate_audio()
    print("Asset generation complete.")


if __name__ == "__main__":
    main()

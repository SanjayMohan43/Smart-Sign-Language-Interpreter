"""Pre-render lightweight H.264 MP4 sign language avatar animations and PNG thumbnails."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import db  # noqa: E402

ANIM_DIR = ROOT_DIR / "public" / "static" / "animations"
THUMB_DIR = ROOT_DIR / "public" / "static" / "thumbnails"

SIZE = 320
FPS = 24


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in (
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ):
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


FONT_BADGE = _load_font(20)
FONT_SUB = _load_font(13)


def _ease_in_out(t: float) -> float:
    return 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, t)))


def _draw_avatar_base(draw: ImageDraw.ImageDraw, head_tilt: float = 0.0) -> None:
    """Draw a clean friendly upper-body avatar backdrop in the center."""
    # Soft studio background & spotlight
    draw.rectangle([0, 0, SIZE, SIZE], fill=(244, 248, 253))
    draw.ellipse([30, 18, 290, 278], fill=(229, 240, 253))

    cx = SIZE // 2
    # Torso / shoulders
    draw.rounded_rectangle([cx - 72, 168, cx + 72, 290], radius=34, fill=(37, 99, 235))
    draw.polygon([(cx - 18, 168), (cx + 18, 168), (cx, 194)], fill=(255, 255, 255))

    # Neck
    draw.rounded_rectangle([cx - 14, 142, cx + 14, 176], radius=8, fill=(241, 194, 155))

    # Hair back
    hx = cx + int(head_tilt * 4)
    draw.ellipse([hx - 40, 56, hx + 40, 146], fill=(45, 55, 72))

    # Head
    draw.ellipse([hx - 35, 66, hx + 35, 148], fill=(245, 203, 167))

    # Hair bang
    draw.pieslice([hx - 37, 60, hx + 37, 110], start=180, end=360, fill=(45, 55, 72))

    # Eyes & eyebrows
    draw.ellipse([hx - 16, 100, hx - 9, 107], fill=(30, 41, 59))
    draw.ellipse([hx + 9, 100, hx + 16, 107], fill=(30, 41, 59))
    draw.arc([hx - 19, 92, hx - 6, 99], start=190, end=350, fill=(45, 55, 72), width=2)
    draw.arc([hx + 6, 92, hx + 19, 99], start=190, end=350, fill=(45, 55, 72), width=2)

    # Gentle smile
    draw.arc([hx - 11, 114, hx + 11, 129], start=15, end=165, fill=(180, 83, 83), width=3)


def _draw_arm(draw: ImageDraw.ImageDraw, shoulder: tuple[float, float], hand: tuple[float, float], side: int = 1) -> None:
    """Draw smooth sleeve/forearm connecting shoulder to wrist."""
    sx, sy = shoulder
    hx, hy = hand
    elbow_x = (sx + hx) * 0.5 + side * 26
    elbow_y = max(sy, hy) + 28
    draw.line([(sx, sy), (elbow_x, elbow_y)], fill=(29, 78, 216), width=16)
    draw.line([(elbow_x, elbow_y), (hx, hy)], fill=(241, 194, 155), width=13)
    draw.ellipse([elbow_x - 8, elbow_y - 8, elbow_x + 8, elbow_y + 8], fill=(29, 78, 216))


def _draw_hand(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    fingers: tuple[float, float, float, float, float],
    angle_deg: float = 0.0,
    spread: float = 1.0,
    scale: float = 1.0,
    palm_color: tuple[int, int, int] = (245, 203, 167),
    outline: tuple[int, int, int] = (146, 94, 62),
    curved_c: bool = False,
    o_ring: bool = False,
    crossed: bool = False,
) -> None:
    """Draw an articulated 5-finger hand centered at (cx, cy).

    fingers = (thumb, index, middle, ring, pinky) extension in [0.0..1.0].
    """
    rad = math.radians(angle_deg)
    cos_a, sin_a = math.cos(rad), math.sin(rad)

    def rot(dx: float, dy: float) -> tuple[float, float]:
        dx *= scale
        dy *= scale
        return (cx + dx * cos_a - dy * sin_a, cy + dx * sin_a + dy * cos_a)

    # Palm polygon
    palm_pts = [rot(-16, -12), rot(16, -12), rot(14, 16), rot(-14, 16)]
    draw.polygon(palm_pts, fill=palm_color, outline=outline)

    # Finger anchor offsets & angles
    finger_specs = [
        # (base_x, base_y, dir_x, dir_y, max_len, width)
        (-16, 4, -0.88, -0.46, 22, 7),               # thumb
        (-11, -12, -0.22 * spread, -1.0, 29, 6),     # index
        (-3, -13, -0.05 * spread, -1.0, 32, 6),      # middle
        (5, -12, 0.12 * spread, -1.0, 29, 6),        # ring
        (13, -10, 0.28 * spread, -0.96, 24, 5),      # pinky
    ]

    if crossed and fingers[1] > 0.5 and fingers[2] > 0.5:
        finger_specs[1] = (-8, -12, 0.16, -0.98, 29, 6)
        finger_specs[2] = (-1, -13, -0.18, -0.98, 31, 6)

    for idx, (bx, by, dx, dy, max_len, w) in enumerate(finger_specs):
        ext = max(0.0, min(1.0, fingers[idx]))
        p0 = rot(bx, by)
        if ext > 0.18:
            length = 6 + ext * max_len
            if curved_c and idx > 0:
                mid = rot(bx + dx * length * 0.55 - 5, by + dy * length * 0.55)
                tip = rot(bx + dx * length * 0.75 - 14, by + dy * length * 0.45)
                draw.line([p0, mid, tip], fill=palm_color, width=int(w * scale))
                draw.ellipse([tip[0] - 3, tip[1] - 3, tip[0] + 3, tip[1] + 3], fill=palm_color, outline=outline)
            else:
                tip = rot(bx + dx * length, by + dy * length)
                draw.line([p0, tip], fill=palm_color, width=int(w * scale))
                r = max(2.5, w * scale * 0.5)
                draw.ellipse([tip[0] - r, tip[1] - r, tip[0] + r, tip[1] + r], fill=palm_color, outline=outline)
        else:
            # Curled knuckle fold
            knuckle = rot(bx, by + 5)
            r = max(2.5, w * scale * 0.55)
            draw.ellipse([knuckle[0] - r, knuckle[1] - r, knuckle[0] + r, knuckle[1] + r], fill=(228, 179, 142), outline=outline)

    if o_ring:
        ring_c = rot(-10, -18)
        draw.ellipse([ring_c[0] - 8, ring_c[1] - 8, ring_c[0] + 8, ring_c[1] + 8], outline=outline, width=4)


# Handshape presets: (fingers_tuple, angle, spread, curved_c, o_ring, crossed)
HANDSHAPES: dict[str, tuple[tuple[float, float, float, float, float], float, float, bool, bool, bool]] = {
    "open": ((1.0, 1.0, 1.0, 1.0, 1.0), 0.0, 1.3, False, False, False),
    "flat": ((0.5, 1.0, 1.0, 1.0, 1.0), 0.0, 0.25, False, False, False),
    "fist": ((0.35, 0.05, 0.05, 0.05, 0.05), 0.0, 0.5, False, False, False),
    "a": ((0.75, 0.05, 0.05, 0.05, 0.05), 0.0, 0.4, False, False, False),
    "b": ((0.15, 1.0, 1.0, 1.0, 1.0), 0.0, 0.2, False, False, False),
    "c": ((0.75, 0.8, 0.8, 0.8, 0.75), 18.0, 0.35, True, False, False),
    "d": ((0.3, 1.0, 0.15, 0.15, 0.15), 0.0, 0.5, False, True, False),
    "e": ((0.15, 0.22, 0.22, 0.22, 0.22), 0.0, 0.4, False, False, False),
    "f": ((0.45, 0.35, 1.0, 1.0, 1.0), 0.0, 1.0, False, True, False),
    "g": ((0.75, 1.0, 0.05, 0.05, 0.05), -78.0, 0.4, False, False, False),
    "h": ((0.2, 1.0, 1.0, 0.05, 0.05), -82.0, 0.2, False, False, False),
    "i": ((0.2, 0.05, 0.05, 0.05, 1.0), 0.0, 0.6, False, False, False),
    "j": ((0.2, 0.05, 0.05, 0.05, 1.0), 12.0, 0.6, False, False, False),
    "k": ((0.6, 1.0, 0.95, 0.05, 0.05), -10.0, 1.1, False, False, False),
    "l": ((1.0, 1.0, 0.05, 0.05, 0.05), 0.0, 0.9, False, False, False),
    "m": ((0.2, 0.25, 0.25, 0.25, 0.05), 0.0, 0.3, False, False, False),
    "n": ((0.2, 0.25, 0.25, 0.05, 0.05), 0.0, 0.3, False, False, False),
    "o": ((0.55, 0.5, 0.5, 0.5, 0.5), 10.0, 0.2, True, True, False),
    "p": ((0.6, 1.0, 0.9, 0.05, 0.05), 145.0, 1.0, False, False, False),
    "q": ((0.75, 1.0, 0.05, 0.05, 0.05), 155.0, 0.4, False, False, False),
    "r": ((0.2, 1.0, 0.95, 0.05, 0.05), 0.0, 0.2, False, False, True),
    "s": ((0.15, 0.05, 0.05, 0.05, 0.05), 0.0, 0.3, False, False, False),
    "t": ((0.45, 0.2, 0.05, 0.05, 0.05), 0.0, 0.3, False, False, False),
    "u": ((0.2, 1.0, 1.0, 0.05, 0.05), 0.0, 0.15, False, False, False),
    "v": ((0.2, 1.0, 1.0, 0.05, 0.05), 0.0, 1.35, False, False, False),
    "w": ((0.2, 1.0, 1.0, 1.0, 0.05), 0.0, 1.2, False, False, False),
    "x": ((0.2, 0.55, 0.05, 0.05, 0.05), 0.0, 0.4, True, False, False),
    "y": ((1.0, 0.05, 0.05, 0.05, 1.0), -12.0, 1.1, False, False, False),
    "z": ((0.2, 1.0, 0.05, 0.05, 0.05), 8.0, 0.5, False, False, False),
    "0": ((0.55, 0.5, 0.5, 0.5, 0.5), 10.0, 0.2, True, True, False),
    "1": ((0.2, 1.0, 0.05, 0.05, 0.05), 0.0, 0.4, False, False, False),
    "2": ((0.2, 1.0, 1.0, 0.05, 0.05), 0.0, 1.3, False, False, False),
    "3": ((1.0, 1.0, 1.0, 0.05, 0.05), 0.0, 1.2, False, False, False),
    "4": ((0.15, 1.0, 1.0, 1.0, 1.0), 0.0, 1.2, False, False, False),
    "5": ((1.0, 1.0, 1.0, 1.0, 1.0), 0.0, 1.4, False, False, False),
    "6": ((0.45, 1.0, 1.0, 1.0, 0.35), 0.0, 1.1, False, False, False),
    "7": ((0.45, 1.0, 1.0, 0.35, 1.0), 0.0, 1.1, False, False, False),
    "8": ((0.45, 1.0, 0.35, 1.0, 1.0), 0.0, 1.1, False, False, False),
    "9": ((0.45, 0.35, 1.0, 1.0, 1.0), 0.0, 1.1, False, True, False),
    "point": ((0.2, 1.0, 0.05, 0.05, 0.05), 0.0, 0.4, False, False, False),
    "thumbs_up": ((1.0, 0.08, 0.08, 0.08, 0.08), 0.0, 0.4, False, False, False),
}


def _draw_badge(draw: ImageDraw.ImageDraw, label: str, sublabel: str) -> None:
    """Draw bottom pill badge with sign label."""
    draw.rounded_rectangle([18, 266, 302, 308], radius=14, fill=(15, 23, 42))
    draw.text((34, 274), label, font=FONT_BADGE, fill=(255, 255, 255))
    bbox = draw.textbbox((0, 0), sublabel, font=FONT_SUB)
    sw = bbox[2] - bbox[0]
    draw.text((288 - sw, 280), sublabel, font=FONT_SUB, fill=(147, 197, 253))


def _render_frame(sign_key: str, t: float) -> Image.Image:
    """Render a single 320x320 frame for sign_key at normalized time t in [0, 1]."""
    img = Image.new("RGB", (SIZE, SIZE), (244, 248, 253))
    draw = ImageDraw.Draw(img)
    e = _ease_in_out(t)
    osc = math.sin(2.0 * math.pi * t)

    # Defaults: right hand active in center-right signing zone
    head_tilt = 0.0
    r_pos = [208.0, 192.0]
    r_shape = "open"
    r_angle_delta = 0.0
    l_active = False
    l_pos = [112.0, 206.0]
    l_shape = "flat"
    l_angle_delta = 0.0
    trail_pts: list[tuple[float, float]] = []

    if sign_key in HANDSHAPES and len(sign_key) == 1:
        r_shape = sign_key
        r_pos = [206.0, 178.0 - 10.0 * math.sin(math.pi * t)]
        if sign_key == "j":
            r_pos = [212.0 - 24.0 * e, 165.0 + 26.0 * math.sin(math.pi * e)]
            r_angle_delta = -25.0 * e
            trail_pts = [(212 - 24 * (k / 10), 165 + 26 * math.sin(math.pi * (k / 10))) for k in range(11)]
        elif sign_key == "z":
            if t < 0.33:
                p = t / 0.33
                r_pos = [184 + 36 * p, 162.0]
            elif t < 0.66:
                p = (t - 0.33) / 0.33
                r_pos = [220 - 36 * p, 162.0 + 30 * p]
            else:
                p = (t - 0.66) / 0.34
                r_pos = [184 + 36 * p, 192.0]
            trail_pts = [(184, 162), (220, 162), (184, 192), (220, 192)]
        sub = "NUMBER" if sign_key.isdigit() else "FINGERSPELL"
        label = sign_key.upper()
    else:
        sub = "SIGN"
        label = sign_key.replace("_", " ").upper()

        if sign_key == "hello":
            r_shape = "flat"
            r_pos = [210.0 + 22.0 * e, 118.0 + 6.0 * osc]
            r_angle_delta = 18.0 * math.sin(2.5 * math.pi * t)
            trail_pts = [(205, 118), (228, 114), (242, 122)]
        elif sign_key == "goodbye":
            r_shape = "open" if int(t * 4) % 2 == 0 else "e"
            r_pos = [224.0, 144.0]
            r_angle_delta = 12.0 * osc
        elif sign_key == "welcome":
            r_shape = "flat"
            r_pos = [238.0 - 52.0 * e, 198.0 - 8.0 * math.sin(math.pi * e)]
            r_angle_delta = -24.0 * e
            trail_pts = [(238, 198), (212, 190), (186, 190)]
        elif sign_key == "thank_you":
            r_shape = "flat"
            r_pos = [164.0 + 34.0 * e, 134.0 + 48.0 * e]
            r_angle_delta = 35.0 * e
            trail_pts = [(164, 134), (182, 158), (198, 182)]
        elif sign_key == "please":
            r_shape = "flat"
            r_pos = [160.0 + 18.0 * math.cos(2 * math.pi * t), 192.0 + 16.0 * math.sin(2 * math.pi * t)]
            trail_pts = [(160 + 18 * math.cos(a), 192 + 16 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 16)]
        elif sign_key == "sorry":
            r_shape = "a"
            r_pos = [160.0 + 16.0 * math.cos(2 * math.pi * t), 192.0 + 16.0 * math.sin(2 * math.pi * t)]
            head_tilt = -0.5
        elif sign_key == "yes":
            r_shape = "s"
            r_pos = [208.0, 174.0 + 18.0 * abs(osc)]
            r_angle_delta = 25.0 * abs(osc)
            head_tilt = 0.4 * abs(osc)
        elif sign_key == "no":
            r_shape = "u" if t < 0.5 else "e"
            r_pos = [206.0, 170.0]
            r_angle_delta = -18.0
        elif sign_key == "help":
            l_active = True
            l_shape = "flat"
            r_shape = "thumbs_up"
            lift = 34.0 * e
            l_pos = [148.0, 214.0 - lift]
            r_pos = [168.0, 192.0 - lift]
            trail_pts = [(168, 192), (168, 158)]
        elif sign_key == "good":
            l_active = True
            l_shape = "flat"
            l_pos = [146.0, 212.0]
            r_shape = "flat"
            r_pos = [164.0 - 10.0 * e, 136.0 + 62.0 * e]
            r_angle_delta = 30.0 * e
        elif sign_key in ("morning", "good_morning"):
            l_active = True
            l_shape = "flat"
            l_pos = [152.0, 218.0]
            r_shape = "flat"
            r_pos = [182.0, 222.0 - 52.0 * e]
            trail_pts = [(182, 222), (182, 170)]
        elif sign_key == "how_are_you":
            l_active = True
            l_shape = "c"
            r_shape = "c" if t < 0.65 else "point"
            l_pos = [132.0, 194.0]
            r_pos = [188.0 + 18.0 * max(0.0, t - 0.5), 194.0 - 10.0 * max(0.0, t - 0.5)]
        elif sign_key == "name":
            l_active = True
            l_shape = "h"
            r_shape = "h"
            l_pos = [148.0, 196.0]
            r_pos = [174.0, 182.0 + 10.0 * abs(osc)]
        elif sign_key == "water":
            r_shape = "w"
            r_pos = [176.0 - 8.0 * abs(osc), 138.0]
        elif sign_key == "food":
            r_shape = "o"
            r_pos = [174.0 - 10.0 * abs(osc), 132.0]
        elif sign_key == "friend":
            l_active = True
            l_shape = "x"
            r_shape = "x"
            l_pos = [148.0, 194.0 + 8.0 * osc]
            r_pos = [174.0, 194.0 - 8.0 * osc]
        elif sign_key == "family":
            l_active = True
            l_shape = "f"
            r_shape = "f"
            l_pos = [146.0 - 24.0 * math.sin(math.pi * t), 192.0 + 14.0 * e]
            r_pos = [174.0 + 24.0 * math.sin(math.pi * t), 192.0 + 14.0 * e]
        elif sign_key == "love":
            l_active = True
            l_shape = "s"
            r_shape = "s"
            l_pos = [146.0 + 28.0 * e, 192.0]
            r_pos = [174.0 - 28.0 * e, 192.0]
        elif sign_key == "learn":
            l_active = True
            l_shape = "flat"
            l_pos = [142.0, 212.0]
            r_shape = "o" if t > 0.35 else "open"
            r_pos = [152.0 + 30.0 * e, 200.0 - 88.0 * e]
            trail_pts = [(152, 200), (168, 156), (182, 112)]
        elif sign_key == "school":
            l_active = True
            l_shape = "flat"
            r_shape = "flat"
            gap = 18.0 * abs(osc)
            l_pos = [144.0, 196.0 + gap]
            r_pos = [176.0, 196.0 - gap]
        elif sign_key == "understand":
            r_shape = "s" if t < 0.35 else "point"
            r_pos = [206.0, 110.0 - 12.0 * e]
        elif sign_key == "stop":
            l_active = True
            l_shape = "flat"
            l_pos = [144.0, 206.0]
            r_shape = "flat"
            r_pos = [164.0, 162.0 + 36.0 * e]
            r_angle_delta = -25.0
        elif sign_key == "wait":
            l_active = True
            l_shape = "open"
            r_shape = "open"
            l_pos = [122.0, 194.0 + 4.0 * osc]
            r_pos = [198.0, 194.0 - 4.0 * osc]
        elif sign_key == "repeat":
            l_active = True
            l_shape = "flat"
            l_pos = [142.0, 208.0]
            r_shape = "c"
            r_pos = [198.0 - 38.0 * e, 178.0 + 22.0 * math.sin(math.pi * e)]
        elif sign_key == "doctor":
            l_active = True
            l_shape = "flat"
            l_pos = [142.0, 204.0]
            r_shape = "d"
            r_pos = [152.0, 190.0 + 10.0 * abs(osc)]
        elif sign_key == "hospital":
            r_shape = "h"
            r_pos = [118.0 + 18.0 * (1 if t > 0.5 else 0), 178.0 + 18.0 * (0 if t > 0.5 else 1)]
        elif sign_key == "emergency":
            r_shape = "e"
            r_pos = [208.0 + 18.0 * math.sin(4 * math.pi * t), 166.0]
            r_angle_delta = 18.0 * math.sin(4 * math.pi * t)
        else:
            # default ready pose
            r_shape = "open"
            r_pos = [208.0, 190.0 - 6.0 * osc]

    _draw_avatar_base(draw, head_tilt=head_tilt)

    # Subtle motion trajectory line
    if len(trail_pts) >= 2:
        draw.line(trail_pts, fill=(96, 165, 250), width=3)

    # Arms and hands
    if l_active:
        _draw_arm(draw, (96.0, 184.0), (l_pos[0], l_pos[1]), side=-1)
        f, ang, spr, cc, oring, cr = HANDSHAPES[l_shape]
        _draw_hand(draw, l_pos[0], l_pos[1], f, ang + l_angle_delta, spr, 1.0, curved_c=cc, o_ring=oring, crossed=cr)

    _draw_arm(draw, (224.0, 184.0), (r_pos[0], r_pos[1]), side=1)
    f, ang, spr, cc, oring, cr = HANDSHAPES[r_shape]
    _draw_hand(draw, r_pos[0], r_pos[1], f, ang + r_angle_delta, spr, 1.05, curved_c=cc, o_ring=oring, crossed=cr)

    _draw_badge(draw, label, sub)
    return img


def _write_mp4(sign_key: str, out_mp4: Path, out_thumb: Path, num_frames: int) -> None:
    """Encode frames into browser-friendly H.264 MP4 + save peak-pose PNG thumbnail."""
    container = av.open(str(out_mp4), mode="w", options={"movflags": "faststart"})
    stream = container.add_stream("libx264", rate=FPS)
    stream.width = SIZE
    stream.height = SIZE
    stream.pix_fmt = "yuv420p"
    stream.options = {"crf": "26", "preset": "fast"}

    thumb_frame_idx = num_frames // 2
    for idx in range(num_frames):
        t = idx / max(1, num_frames - 1)
        pil_img = _render_frame(sign_key, t)
        if idx == thumb_frame_idx:
            pil_img.resize((160, 160), Image.Resampling.LANCZOS).save(out_thumb, optimize=True)

        frame = av.VideoFrame.from_image(pil_img)
        for packet in stream.encode(frame):
            container.mux(packet)

    for packet in stream.encode():
        container.mux(packet)
    container.close()


def main() -> None:
    ANIM_DIR.mkdir(parents=True, exist_ok=True)
    THUMB_DIR.mkdir(parents=True, exist_ok=True)

    # Collect all unique animation keys from db.py seed
    word_keys = sorted({row[2].removesuffix(".mp4") for row in db.CORE_SIGNS + db.ISL_SIGNS})
    char_keys = list("abcdefghijklmnopqrstuvwxyz0123456789")

    total = len(word_keys) + len(char_keys)
    print(f"Generating {total} MP4 animations and PNG thumbnails...")

    for key in word_keys:
        _write_mp4(key, ANIM_DIR / f"{key}.mp4", THUMB_DIR / f"{key}.png", num_frames=36)

    for key in char_keys:
        _write_mp4(key, ANIM_DIR / f"{key}.mp4", THUMB_DIR / f"{key}.png", num_frames=28)

    db_path = db.init_db()
    print(f"Done! Generated {total} animations in {ANIM_DIR} and initialized SQLite DB at {db_path}.")


if __name__ == "__main__":
    main()

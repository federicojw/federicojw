"""
Animated 3D Voxel & 2.5D Pixel-Art Room Banner Generator for GitHub README.
- Character walks along the X-axis between: Bed (sleep), Bookshelf (read),
  Desk PC (code / gaming with headset), and Gaming Lounge (controller).
- Supports dynamic WIB (UTC+07:00) daycycle and randomized weather.
- Outputs crisp, GitHub-safe animated GIFs via Pillow (+ optional FFmpeg palette).

Usage:
  python scripts/render_room_banners.py --demo
  python scripts/render_room_banners.py --style voxel --theme crimson --out assets/room-live.gif
"""

from __future__ import annotations

import argparse
import math
import os
import random
import shutil
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

WIB = timezone(timedelta(hours=7))
WEATHERS = ("clear", "cloudy", "rain", "storm")

# ---------------------------------------------------------------------------
# Color helpers
# ---------------------------------------------------------------------------
def hex_rgb(h: str) -> Tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)

def mix(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )

def scale(c: Tuple[int, int, int], k: float) -> Tuple[int, int, int]:
    return (
        max(0, min(255, int(c[0] * k))),
        max(0, min(255, int(c[1] * k))),
        max(0, min(255, int(c[2] * k))),
    )

def sky_palette(hour: int, weather: str) -> Dict[str, Tuple[int, int, int]]:
    if 5 <= hour <= 7:
        top, bot, sun, label = hex_rgb("#312e81"), hex_rgb("#fb923c"), hex_rgb("#fde68a"), "DAWN"
        ambient = 0.72
    elif 8 <= hour <= 15:
        top, bot, sun, label = hex_rgb("#0284c7"), hex_rgb("#bae6fd"), hex_rgb("#fef08a"), "DAY"
        ambient = 1.00
    elif 16 <= hour <= 18:
        top, bot, sun, label = hex_rgb("#4c1d95"), hex_rgb("#f97316"), hex_rgb("#fed7aa"), "SUNSET"
        ambient = 0.76
    elif 19 <= hour <= 22:
        top, bot, sun, label = hex_rgb("#090d1f"), hex_rgb("#1e293b"), hex_rgb("#e2e8f0"), "NIGHT"
        ambient = 0.44
    else:
        top, bot, sun, label = hex_rgb("#03050c"), hex_rgb("#0f172a"), hex_rgb("#cbd5e1"), "MIDNIGHT"
        ambient = 0.34

    if weather == "cloudy":
        top = mix(top, hex_rgb("#475569"), 0.50)
        bot = mix(bot, hex_rgb("#64748b"), 0.50)
        ambient *= 0.88
    elif weather in ("rain", "storm"):
        top = mix(top, hex_rgb("#0f172a"), 0.62)
        bot = mix(bot, hex_rgb("#334155"), 0.58)
        ambient *= 0.78
    return {"top": top, "bot": bot, "orb": sun, "label": label, "ambient": ambient}

# ---------------------------------------------------------------------------
# Character X-axis schedule (100% deterministic loop across all 5 states!)
# Normalized station X coordinates in [0.0..1.0]
# ---------------------------------------------------------------------------
STATIONS = {
    "bed": 0.14,
    "bookshelf": 0.40,
    "desk": 0.65,
    "lounge": 0.94,
}

# Total loop = 96 frames @ 10 fps = 9.6s smooth showcase of ALL actions
def build_timeline(total_frames: int = 96) -> List[Tuple[float, str, int]]:
    segments = [
        # (duration_frames, action, x_from, x_to, facing)
        (14, "sleep", STATIONS["bed"], STATIONS["bed"], 1),
        (10, "walk", STATIONS["bed"], STATIONS["bookshelf"], 1),
        (14, "read", STATIONS["bookshelf"], STATIONS["bookshelf"], 1),
        (10, "walk", STATIONS["bookshelf"], STATIONS["desk"], 1),
        (14, "code", STATIONS["desk"], STATIONS["desk"], 1),
        (12, "game_pc", STATIONS["desk"], STATIONS["desk"], 1),
        (10, "walk", STATIONS["desk"], STATIONS["lounge"], 1),
        (12, "controller", STATIONS["lounge"], STATIONS["lounge"], -1),
    ]
    out: List[Tuple[float, str, int]] = []
    for dur, act, x0, x1, face in segments:
        for i in range(dur):
            t = i / max(1, dur - 1)
            # Smooth ease-in-out for walking
            et = t * t * (3 - 2 * t)
            x = x0 + (x1 - x0) * et
            out.append((x, act, face))
    # Resize precisely if total_frames differs
    return out[:total_frames]

# ---------------------------------------------------------------------------
# Save frames to crisp optimized GIF via FFmpeg palettegen (fallback: Pillow)
# ---------------------------------------------------------------------------
def save_gif(frames: List[Image.Image], out_path: Path, fps: int = 10) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        with tempfile.TemporaryDirectory() as td:
            for i, im in enumerate(frames):
                im.convert("RGBA").save(os.path.join(td, f"f_{i:04d}.png"))
            pal = os.path.join(td, "palette.png")
            inp = os.path.join(td, "f_%04d.png")
            subprocess.run(
                [ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", inp,
                 "-vf", "palettegen=max_colors=128:stats_mode=diff", pal],
                check=True,
            )
            subprocess.run(
                [ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", inp,
                 "-i", pal, "-lavfi",
                 "paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle",
                 "-loop", "0", str(out_path)],
                check=True,
            )
    else:
        frames[0].save(
            out_path,
            save_all=True,
            append_images=frames[1:],
            duration=int(1000 / fps),
            loop=0,
            optimize=True,
        )
    print(f"[OK] {out_path} ({out_path.stat().st_size / 1024:.1f} KB, {len(frames)} frames)")

# ---------------------------------------------------------------------------
# MODE A: TRUE 3D-PROJECTED VOXEL CUTAWAY ROOM (960 x 340)
# Uses oblique 3/4 3D projection so character moves strictly along world X!
# ---------------------------------------------------------------------------
class VoxelScene:
    def __init__(self, w: int = 960, h: int = 340, theme: str = "crimson",
                 hour: int = 21, weather: str = "rain", seed: int = 7):
        self.w = w
        self.h = h
        self.theme = theme
        self.hour = hour
        self.weather = weather
        self.sky = sky_palette(hour, weather)
        self.rng = random.Random(seed)
        self.rain_drops = [
            (self.rng.uniform(0, 1), self.rng.uniform(0, 1), self.rng.uniform(0.7, 1.3))
            for _ in range(42)
        ]
        self.stars = [
            (self.rng.uniform(0.05, 0.95), self.rng.uniform(0.06, 0.72), self.rng.choice([1, 2]))
            for _ in range(28)
        ]
        self.clouds = [
            (self.rng.uniform(0.0, 1.0), self.rng.uniform(0.15, 0.50), self.rng.uniform(0.16, 0.28))
            for _ in range(4)
        ]
        # Theme accents
        if theme == "crimson":
            self.bg = hex_rgb("#070508")
            self.wall_back = hex_rgb("#1a1014")
            self.wall_side = hex_rgb("#140b0f")
            self.floor_a = hex_rgb("#24191e")
            self.floor_b = hex_rgb("#1d1418")
            self.accent = hex_rgb("#ef4444")
            self.accent2 = hex_rgb("#f87171")
            self.desk_wood = hex_rgb("#2e2024")
            self.hoodie = hex_rgb("#1c191f")
            self.rug = hex_rgb("#450a0a")
        else:
            self.bg = hex_rgb("#0d0d1a")
            self.wall_back = hex_rgb("#262238")
            self.wall_side = hex_rgb("#1e1a2e")
            self.floor_a = hex_rgb("#3f2e2b")
            self.floor_b = hex_rgb("#362624")
            self.accent = hex_rgb("#f59e0b")
            self.accent2 = hex_rgb("#38bdf8")
            self.desk_wood = hex_rgb("#6b4435")
            self.hoodie = hex_rgb("#1e293b")
            self.rug = hex_rgb("#1e3a5f")

        # Adjust walls/floor smoothly by WIB daycycle ambient
        amb = self.sky["ambient"]
        self.wall_lit = mix(self.wall_back, self.sky["bot"], 0.20 * amb)
        self.floor_lit_a = mix(self.floor_a, self.sky["orb"], 0.12 * amb)
        self.floor_lit_b = mix(self.floor_b, self.sky["orb"], 0.08 * amb)

    # Oblique 3/4 3D projection:
    # X in [0..16] left-to-right, Y in [0..5.2] depth (0=back wall, 5.2=front edge),
    # Z in [0..5.6] height up.
    def proj(self, x: float, y: float, z: float) -> Tuple[float, float]:
        sx = 88 + x * 51.0 - y * 13.0
        sy = 278 - z * 41.5 + y * 11.0
        return sx, sy

    def box(self, draw: ImageDraw.ImageDraw, x: float, y: float, z: float,
            dx: float, dy: float, dz: float, color: Tuple[int, int, int],
            outline: Tuple[int, int, int] | None = None, emissive: bool = False) -> None:
        # 8 corners
        p000 = self.proj(x, y, z)
        p100 = self.proj(x + dx, y, z)
        p110 = self.proj(x + dx, y + dy, z)
        p010 = self.proj(x, y + dy, z)
        p001 = self.proj(x, y, z + dz)
        p101 = self.proj(x + dx, y, z + dz)
        p111 = self.proj(x + dx, y + dy, z + dz)
        p011 = self.proj(x, y + dy, z + dz)

        top_c = color if emissive else scale(color, 1.18)
        front_c = color if emissive else scale(color, 0.94)
        right_c = color if emissive else scale(color, 0.68)
        left_c = color if emissive else scale(color, 0.78)
        edge = outline if outline is not None else (scale(color, 0.42) if not emissive else None)

        # Draw visible faces (left or right depending on camera angle)
        draw.polygon([p000, p010, p011, p001], fill=left_c, outline=edge)
        draw.polygon([p100, p110, p111, p101], fill=right_c, outline=edge)
        draw.polygon([p010, p110, p111, p011], fill=front_c, outline=edge)
        draw.polygon([p001, p101, p111, p011], fill=top_c, outline=edge)

    def draw_sky_window(self, base: Image.Image, draw: ImageDraw.ImageDraw, fi: int) -> None:
        # Large panoramic developer window centered behind the dual-monitor desk
        wx0, wx1 = 6.75, 11.95
        wz0, wz1 = 2.55, 4.65
        p_bl = self.proj(wx0, 0.02, wz0)
        p_br = self.proj(wx1, 0.02, wz0)
        p_tr = self.proj(wx1, 0.02, wz1)
        p_tl = self.proj(wx0, 0.02, wz1)

        ix0, iy0 = int(p_tl[0]), int(p_tl[1])
        ix1, iy1 = int(p_br[0]), int(p_br[1])
        ww, wh = max(1, ix1 - ix0), max(1, iy1 - iy0)

        win = Image.new("RGBA", (ww, wh), (0, 0, 0, 255))
        wd = ImageDraw.Draw(win)
        for yy in range(wh):
            t = yy / max(1, wh - 1)
            c = mix(self.sky["top"], self.sky["bot"], t)
            wd.line([(0, yy), (ww, yy)], fill=c + (255,))

        # Stars at night/midnight
        if self.hour >= 19 or self.hour <= 5:
            for sx, sy, sr in self.stars:
                tw = 0.5 + 0.5 * math.sin(fi * 0.28 + sx * 21)
                if tw > 0.35:
                    px, py = int(sx * ww), int(sy * wh)
                    wd.ellipse([px, py, px + sr, py + sr], fill=(240, 248, 255, int(140 + 110 * tw)))

        # Sun / Moon orb
        ox = int(ww * (0.24 if self.hour < 12 else 0.74))
        oy = int(wh * (0.34 if 8 <= self.hour <= 16 else 0.30))
        if self.weather != "storm":
            wd.ellipse([ox - 16, oy - 16, ox + 16, oy + 16], fill=self.sky["orb"] + (55,))
            wd.ellipse([ox - 9, oy - 9, ox + 9, oy + 9], fill=self.sky["orb"] + (245,))
            if self.hour >= 19 or self.hour <= 5:
                wd.ellipse([ox - 5, oy - 11, ox + 12, oy + 7], fill=self.sky["top"] + (245,))

        # Distant city skyline silhouettes
        bheights = [22, 34, 18, 42, 26, 36, 20, 48, 28, 30, 16, 38, 24, 34]
        bw = ww / len(bheights)
        for bi, bh in enumerate(bheights):
            bx0 = int(bi * bw)
            bx1 = int((bi + 1) * bw - 1)
            by0 = wh - bh
            wd.rectangle([bx0, by0, bx1, wh], fill=mix(self.sky["top"], (8, 10, 18), 0.72) + (255,))
            # Tiny warm city windows
            if bi % 2 == 0 and bh > 20:
                for wy in range(by0 + 5, wh - 4, 8):
                    wd.rectangle([bx0 + 4, wy, bx0 + 7, wy + 3], fill=(253, 224, 71, 165))

        # Drifting clouds
        if self.weather in ("cloudy", "rain", "storm"):
            ccol = (71, 85, 105, 170) if self.weather != "cloudy" else (226, 232, 240, 145)
            for cx, cy, cw in self.clouds:
                rx = ((cx + fi * 0.004) % 1.3 - 0.15) * ww
                ry = cy * wh
                rw = cw * ww
                wd.rounded_rectangle([rx, ry, rx + rw, ry + 14], radius=7, fill=ccol)
                wd.rounded_rectangle([rx + 10, ry - 7, rx + rw - 12, ry + 8], radius=6, fill=ccol)

        # Rain / Storm streaks
        if self.weather in ("rain", "storm"):
            for rx, ry, sp in self.rain_drops:
                px = ((rx - fi * 0.020 * sp) % 1.0) * ww
                py = ((ry + fi * 0.085 * sp) % 1.0) * wh
                wd.line([(px, py), (px - 4, py + 11)], fill=(186, 230, 253, 180), width=1)
        if self.weather == "storm" and fi % 31 in (0, 1):
            flash = Image.new("RGBA", (ww, wh), (240, 249, 255, 120))
            win = Image.alpha_composite(win, flash)

        # Outer frame + mullions
        self.box(draw, wx0 - 0.16, 0.0, wz0 - 0.14, (wx1 - wx0) + 0.32, 0.16, (wz1 - wz0) + 0.28, hex_rgb("#26222c"))
        base.paste(win.convert("RGB"), (ix0, iy0))
        mid_x = (ix0 + ix1) // 2
        mid_y = (iy0 + iy1) // 2
        draw.rectangle([ix0, iy0, ix1, iy1], outline=hex_rgb("#3f3a47"), width=3)
        draw.line([(mid_x, iy0), (mid_x, iy1)], fill=hex_rgb("#3f3a47"), width=3)
        draw.line([(ix0, mid_y), (ix1, mid_y)], fill=hex_rgb("#3f3a47"), width=3)

        # Soft diagonal light beam onto floor
        beam = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        bd = ImageDraw.Draw(beam)
        fb_l = self.proj(wx0 + 0.4, 3.8, 0.0)
        fb_r = self.proj(wx1 + 0.8, 3.8, 0.0)
        alpha = 30 if self.hour in range(6, 19) else 18
        if self.weather in ("rain", "storm"):
            alpha = 12
        bd.polygon([p_bl, p_br, fb_r, fb_l], fill=self.sky["orb"] + (alpha,))
        comp = Image.alpha_composite(base.convert("RGBA"), beam)
        base.paste(comp.convert("RGB"))

    def draw_character(self, draw: ImageDraw.ImageDraw, world_x: float, action: str, face: int, fi: int) -> None:
        # World X coordinates map to real room stations
        x = 0.6 + world_x * 14.1
        y = 2.05

        skin = hex_rgb("#f1c29b")
        hair = hex_rgb("#1c1414")
        pants = hex_rgb("#334155")
        shoe = self.accent
        headset = self.accent

        # Soft floor shadow ellipse
        if action != "sleep":
            sp = self.proj(x, y + 0.25, 0.01)
            draw.ellipse([sp[0] - 20, sp[1] - 6, sp[0] + 20, sp[1] + 6], fill=scale(self.floor_b, 0.45))

        if action == "sleep":
            # Lying in bed at left side (head on pillow)
            self.box(draw, 1.05, 1.35, 0.72, 0.68, 0.65, 0.62, hair)
            self.box(draw, 1.15, 1.42, 0.74, 0.50, 0.56, 0.40, skin)
            # Blanket bump over torso
            self.box(draw, 1.72, 1.05, 0.68, 1.60, 1.55, 0.44, mix(self.accent, (30, 26, 36), 0.52))
            # Floating animated Zzz
            for zi in range(3):
                off = ((fi * 0.9 + zi * 9) % 28)
                zp = self.proj(1.5 + zi * 0.26, 1.3, 1.65 + off * 0.045)
                fade = max(0.25, 1.0 - off / 30.0)
                zc = mix(self.wall_lit, (248, 250, 252), fade)
                draw.text((zp[0], zp[1]), "z" if zi < 2 else "Z", fill=zc)
            return

        bob = 0.06 * abs(math.sin(fi * 0.72)) if action == "walk" else 0.02 * math.sin(fi * 0.25)
        leg_swing = 0.22 * math.sin(fi * 0.72) if action == "walk" else 0.0

        # Sitting offset for desk / controller lounge
        sitting = action in ("code", "game_pc", "controller")
        hip_z = 0.74 if sitting else 0.85 + bob
        if action in ("code", "game_pc"):
            x = 9.55
            y = 1.65
        elif action == "controller":
            x = 13.85
            y = 1.35
            hip_z = 0.72
        elif action == "read":
            x = 5.35
            y = 1.60

        # Legs
        if sitting:
            self.box(draw, x - 0.24, y - 0.15, 0.04, 0.22, 0.26, 0.66, pants)
            self.box(draw, x + 0.04, y - 0.15, 0.04, 0.22, 0.26, 0.66, pants)
            self.box(draw, x - 0.24, y + 0.05, 0.02, 0.22, 0.30, 0.16, shoe)
            self.box(draw, x + 0.04, y + 0.05, 0.02, 0.22, 0.30, 0.16, shoe)
        else:
            self.box(draw, x - 0.22 + leg_swing, y, 0.14, 0.22, 0.30, 0.72, pants)
            self.box(draw, x + 0.02 - leg_swing, y, 0.14, 0.22, 0.30, 0.72, pants)
            self.box(draw, x - 0.22 + leg_swing, y, 0.0, 0.22, 0.36, 0.16, shoe)
            self.box(draw, x + 0.02 - leg_swing, y, 0.0, 0.22, 0.36, 0.16, shoe)

        # Torso (hoodie)
        self.box(draw, x - 0.32, y - 0.08, hip_z, 0.64, 0.44, 0.82, self.hoodie)
        # Hoodie stripe / logo glow
        self.box(draw, x - 0.10, y + 0.35, hip_z + 0.36, 0.20, 0.04, 0.20, self.accent, emissive=True)

        # Arms + props by action
        if action == "read":
            # Holding open book
            self.box(draw, x - 0.38, y + 0.14, hip_z + 0.28, 0.16, 0.32, 0.22, self.hoodie)
            self.box(draw, x + 0.22, y + 0.14, hip_z + 0.28, 0.16, 0.32, 0.22, self.hoodie)
            self.box(draw, x - 0.24, y + 0.42, hip_z + 0.32, 0.50, 0.16, 0.30, hex_rgb("#f8fafc"))
            self.box(draw, x - 0.01, y + 0.42, hip_z + 0.32, 0.04, 0.18, 0.30, hex_rgb("#94a3b8"))
        elif action in ("code", "game_pc"):
            typing = 0.06 * math.sin(fi * 1.4)
            self.box(draw, x - 0.36, y - 0.18, hip_z + 0.36 + typing, 0.18, 0.28, 0.18, skin)
            self.box(draw, x + 0.20, y - 0.18, hip_z + 0.36 - typing, 0.18, 0.28, 0.18, skin)
        elif action == "controller":
            self.box(draw, x - 0.22, y + 0.34, hip_z + 0.32, 0.46, 0.22, 0.14, hex_rgb("#111827"))
            # Glowing thumbstick LED
            led = self.accent if fi % 6 < 3 else hex_rgb("#38bdf8")
            self.box(draw, x - 0.05, y + 0.54, hip_z + 0.36, 0.12, 0.05, 0.06, led, emissive=True)
        else:
            arm_sw = -leg_swing * 0.9
            self.box(draw, x - 0.48 + arm_sw, y, hip_z + 0.16, 0.16, 0.28, 0.62, self.hoodie)
            self.box(draw, x + 0.32 - arm_sw, y, hip_z + 0.16, 0.16, 0.28, 0.62, self.hoodie)

        # Head (chunky cute voxel cube)
        hz = hip_z + 0.84
        self.box(draw, x - 0.36, y - 0.12, hz, 0.72, 0.62, 0.72, skin)
        # Hair cap
        self.box(draw, x - 0.39, y - 0.15, hz + 0.44, 0.78, 0.66, 0.32, hair)
        # Eyes (blink occasionally)
        if fi % 26 != 0:
            eye_z = hz + 0.22
            eye_y = y + 0.49
            self.box(draw, x - 0.18, eye_y, eye_z, 0.09, 0.03, 0.12, hex_rgb("#0f172a"), emissive=True)
            self.box(draw, x + 0.11, eye_y, eye_z, 0.09, 0.03, 0.12, hex_rgb("#0f172a"), emissive=True)

        # Glowing Gaming Headset when playing on PC!
        if action == "game_pc":
            self.box(draw, x - 0.43, y + 0.06, hz + 0.12, 0.08, 0.30, 0.32, headset, emissive=True)
            self.box(draw, x + 0.35, y + 0.06, hz + 0.12, 0.08, 0.30, 0.32, headset, emissive=True)
            self.box(draw, x - 0.42, y + 0.14, hz + 0.68, 0.84, 0.14, 0.10, hex_rgb("#18181b"))

    def render_frame(self, fi: int, world_x: float, action: str, face: int) -> Image.Image:
        img = Image.new("RGB", (self.w, self.h), self.bg)
        draw = ImageDraw.Draw(img)

        # Back wall, left wall, floor slabs
        fl = [self.proj(0, 0, 0), self.proj(16, 0, 0), self.proj(16, 4.8, 0), self.proj(0, 4.8, 0)]
        draw.polygon(fl, fill=self.floor_lit_a)
        # Floor planks
        for px in range(1, 16):
            draw.line([self.proj(px, 0, 0), self.proj(px, 4.8, 0)], fill=self.floor_lit_b, width=1)
        bw = [self.proj(0, 0, 0), self.proj(16, 0, 0), self.proj(16, 0, 5.2), self.proj(0, 0, 5.2)]
        draw.polygon(bw, fill=self.wall_lit, outline=scale(self.wall_back, 0.6))
        sw = [self.proj(0, 0, 0), self.proj(0, 4.8, 0), self.proj(0, 4.8, 5.2), self.proj(0, 0, 5.2)]
        draw.polygon(sw, fill=scale(self.wall_side, 1.0 + 0.12 * self.sky["ambient"]), outline=scale(self.wall_side, 0.6))
        # Baseboard trim
        draw.line([self.proj(0, 0, 0.25), self.proj(16, 0, 0.25)], fill=scale(self.wall_back, 0.55), width=4)

        # Panoramic window with WIB sky + clouds/rain/lightning
        self.draw_sky_window(img, draw, fi)

        # Rug under center walkway
        rug_pts = [self.proj(3.8, 1.3, 0.01), self.proj(12.2, 1.3, 0.01),
                   self.proj(12.2, 3.6, 0.01), self.proj(3.8, 3.6, 0.01)]
        draw.polygon(rug_pts, fill=self.rug, outline=scale(self.accent, 0.55))

        # --- STATION 1: BED (left) ---
        self.box(draw, 0.5, 0.4, 0.0, 3.1, 2.5, 0.58, self.desk_wood)           # Frame
        self.box(draw, 0.5, 0.3, 0.58, 0.24, 2.6, 1.05, scale(self.desk_wood, 0.85))  # Headboard
        self.box(draw, 0.78, 0.52, 0.58, 2.68, 2.25, 0.28, hex_rgb("#e2e8f0"))  # Mattress
        self.box(draw, 0.90, 0.95, 0.86, 0.62, 1.25, 0.22, hex_rgb("#f8fafc"))  # Pillow
        if action != "sleep":
            self.box(draw, 1.72, 0.52, 0.86, 1.74, 2.25, 0.20, mix(self.accent, (24, 20, 30), 0.52))

        # --- STATION 2: BOOKSHELF (mid-left-center) ---
        self.box(draw, 4.3, 0.15, 0.0, 2.1, 0.85, 3.6, self.desk_wood)
        book_cols = [hex_rgb("#38bdf8"), hex_rgb("#ef4444"), hex_rgb("#f59e0b"),
                     hex_rgb("#22c55e"), hex_rgb("#a855f7"), hex_rgb("#f472b6")]
        for shelf_z in (0.45, 1.40, 2.35):
            self.box(draw, 4.42, 0.22, shelf_z, 1.86, 0.72, 0.10, scale(self.desk_wood, 0.72))
            for bi in range(6):
                bh = 0.52 + ((bi + int(shelf_z * 10)) % 3) * 0.10
                self.box(draw, 4.48 + bi * 0.28, 0.28, shelf_z + 0.10, 0.22, 0.55, bh,
                         book_cols[(bi + int(shelf_z)) % len(book_cols)])

        # --- WALL CLOCK (WIB UTC+07:00) ---
        cp = self.proj(4.85, 0.02, 4.35)
        draw.ellipse([cp[0] - 20, cp[1] - 20, cp[0] + 20, cp[1] + 20],
                     fill=hex_rgb("#0f172a"), outline=self.accent, width=2)
        h_ang = ((self.hour % 12) / 12.0) * 2 * math.pi - math.pi / 2
        m_ang = ((fi * 6) % 60) / 60.0 * 2 * math.pi - math.pi / 2
        draw.line([cp, (cp[0] + 9 * math.cos(h_ang), cp[1] + 9 * math.sin(h_ang))], fill=(255, 255, 255), width=2)
        draw.line([cp, (cp[0] + 13 * math.cos(m_ang), cp[1] + 13 * math.sin(m_ang))], fill=self.accent2, width=1)

        # --- STATION 3: DESK + DUAL MONITOR PC (center-right) ---
        self.box(draw, 7.6, 0.3, 0.0, 0.22, 1.45, 1.38, hex_rgb("#18181b"))  # Left leg
        self.box(draw, 11.4, 0.3, 0.0, 0.22, 1.45, 1.38, hex_rgb("#18181b")) # Right leg
        self.box(draw, 7.4, 0.2, 1.38, 4.4, 1.7, 0.16, self.desk_wood)       # Tabletop
        # Glowing LED desk strip
        self.box(draw, 7.45, 1.88, 1.36, 4.3, 0.05, 0.06, self.accent, emissive=True)
        # Dual monitors
        scr_col = hex_rgb("#0f172a")
        glow_col = self.accent2 if action == "game_pc" else hex_rgb("#38bdf8")
        if action == "game_pc" and fi % 4 < 2:
            glow_col = self.accent
        self.box(draw, 8.15, 0.50, 1.54, 1.45, 0.14, 1.12, hex_rgb("#111827"))
        self.box(draw, 8.22, 0.63, 1.62, 1.31, 0.03, 0.96, scr_col, emissive=True)
        # Animated code / game bars on monitor
        for li in range(4):
            lw = 0.35 + 0.6 * ((math.sin(fi * 0.4 + li * 1.9) + 1) / 2)
            self.box(draw, 8.32, 0.66, 2.38 - li * 0.20, lw, 0.02, 0.09, glow_col, emissive=True)

        self.box(draw, 9.75, 0.50, 1.54, 1.35, 0.14, 1.02, hex_rgb("#111827"))
        self.box(draw, 9.82, 0.63, 1.62, 1.21, 0.03, 0.86, scr_col, emissive=True)
        self.box(draw, 9.95, 0.66, 1.90, 0.90, 0.02, 0.42, mix(self.accent, (15, 23, 42), 0.35), emissive=True)

        # PC Tower with RGB fan glow
        self.box(draw, 11.15, 0.42, 1.54, 0.54, 1.0, 1.25, hex_rgb("#111827"))
        self.box(draw, 11.24, 1.40, 1.72, 0.36, 0.04, 0.36, self.accent, emissive=True)
        # Desk chair tucked behind character slot (center x=9.55)
        self.box(draw, 9.0, 1.30, 0.0, 1.1, 0.95, 0.68, hex_rgb("#1f2937"))
        self.box(draw, 9.05, 1.25, 0.68, 1.0, 0.16, 0.72, scale(self.accent, 0.55))

        # --- STATION 4: GAMING SOFA + TV / CONSOLE (right) ---
        self.box(draw, 12.6, 0.4, 0.0, 2.8, 1.65, 0.66, mix(self.accent, (24, 24, 34), 0.70))
        self.box(draw, 12.6, 0.3, 0.66, 2.8, 0.45, 0.88, mix(self.accent, (24, 24, 34), 0.62))
        # Mounted mini gaming TV on right back wall
        self.box(draw, 12.8, 0.06, 2.05, 2.3, 0.14, 1.32, hex_rgb("#111827"))
        tv_col = self.accent if (action == "controller" and fi % 6 < 3) else hex_rgb("#1d4ed8")
        self.box(draw, 12.9, 0.20, 2.15, 2.1, 0.03, 1.12, mix(tv_col, (10, 12, 20), 0.38), emissive=True)
        # Game console box below right
        self.box(draw, 13.6, 2.3, 0.0, 1.0, 0.6, 0.35, hex_rgb("#1f2937"))
        self.box(draw, 14.3, 2.88, 0.14, 0.18, 0.04, 0.08, self.accent2, emissive=True)

        # --- CHARACTER (walks smoothly along X!) ---
        self.draw_character(draw, world_x, action, face, fi)

        # Subtle HUD pill at top-right (WIB time + Weather + Current Action)
        action_labels = {
            "sleep": "SLEEPING",
            "walk": "WALKING",
            "read": "READING",
            "code": "CODING",
            "game_pc": "GAMING · HEADSET",
            "controller": "GAMING · CONTROLLER",
        }
        badge_txt = f"WIB {self.hour:02d}:00 · {self.sky['label']} · {self.weather.upper()} · {action_labels[action]}"
        draw.rounded_rectangle([self.w - 372, 12, self.w - 14, 38], radius=13,
                               fill=hex_rgb("#090b12"), outline=self.accent, width=1)
        draw.ellipse([self.w - 360, 21, self.w - 352, 29], fill=self.accent)
        draw.text((self.w - 344, 19), badge_txt, fill=(241, 245, 249))

        # Title corner badge top-left
        draw.rounded_rectangle([14, 12, 196, 38], radius=13,
                               fill=hex_rgb("#090b12"), outline=scale(self.accent, 0.65), width=1)
        draw.text((28, 19), "FICO · 3D VOXEL ROOM", fill=self.accent2)

        # Outer border
        draw.rounded_rectangle([1, 1, self.w - 2, self.h - 2], radius=10,
                               outline=scale(self.accent, 0.45), width=2)
        return img

# ---------------------------------------------------------------------------
# MODE B: CRISP 2.5D PIXEL-ART STUDIO (320 x 104 native -> 3x = 960 x 312)
# Directly inspired by TikTok GitSkins "Pixel Studio" with Fico's stations!
# ---------------------------------------------------------------------------
class PixelStudioScene:
    def __init__(self, theme: str = "navy", hour: int = 22, weather: str = "rain", seed: int = 11):
        self.nw, self.nh = 320, 104
        self.scale = 3
        self.theme = theme
        self.hour = hour
        self.weather = weather
        self.sky = sky_palette(hour, weather)
        self.rng = random.Random(seed)
        self.rain = [(self.rng.randint(0, 44), self.rng.randint(0, 34)) for _ in range(18)]
        self.stars = [(self.rng.randint(2, 42), self.rng.randint(2, 24)) for _ in range(16)]

        if theme == "crimson":
            self.wall_a, self.wall_b = hex_rgb("#160b0f"), hex_rgb("#1d0e14")
            self.floor_a, self.floor_b = hex_rgb("#24171c"), hex_rgb("#1a1014")
            self.accent = hex_rgb("#ef4444")
            self.accent2 = hex_rgb("#fca5a5")
            self.wood = hex_rgb("#3f262a")
            self.lamp = hex_rgb("#fb7185")
            self.hoodie = hex_rgb("#19151d")
            self.blanket = hex_rgb("#7f1d1d")
        else:
            self.wall_a, self.wall_b = hex_rgb("#182136"), hex_rgb("#1f2b45")
            self.floor_a, self.floor_b = hex_rgb("#3b2824"), hex_rgb("#2f201d")
            self.accent = hex_rgb("#38bdf8")
            self.accent2 = hex_rgb("#fde68a")
            self.wood = hex_rgb("#6e4736")
            self.lamp = hex_rgb("#fbbf24")
            self.hoodie = hex_rgb("#1e293b")
            self.blanket = hex_rgb("#1e3a8a")

        amb = self.sky["ambient"]
        self.wall_a = mix(self.wall_a, self.sky["bot"], 0.14 * amb)
        self.wall_b = mix(self.wall_b, self.sky["bot"], 0.14 * amb)

    def draw_pixel_char(self, d: ImageDraw.ImageDraw, cx: int, action: str, fi: int) -> None:
        skin = hex_rgb("#f1c29b")
        hair = hex_rgb("#161113")
        pants = hex_rgb("#1f2937")
        shoe = self.accent

        if action == "sleep":
            # Head on pillow inside bed (x=14..60)
            d.rectangle([20, 68, 28, 76], fill=hair)
            d.rectangle([22, 70, 27, 75], fill=skin)
            # Blanket lump
            d.rectangle([29, 67, 56, 77], fill=self.blanket)
            d.rectangle([29, 67, 56, 68], fill=mix(self.blanket, (255, 255, 255), 0.25))
            # Pixel Zzz
            zoff = (fi // 2) % 10
            d.text((22, 54 - zoff), "z", fill=(241, 245, 249))
            d.text((28, 48 - zoff), "Z", fill=self.accent2)
            return

        y0 = 56 if action in ("code", "game_pc", "controller") else 54
        bob = (fi % 4 in (1, 2)) if action == "walk" else 0
        y0 -= 1 if bob else 0
        ls = (2 if fi % 4 < 2 else -2) if action == "walk" else 0

        # Shadow
        d.rectangle([cx - 6, 82, cx + 6, 84], fill=scale(self.floor_b, 0.55))

        # Legs
        d.rectangle([cx - 4 + ls, y0 + 18, cx - 1 + ls, y0 + 25], fill=pants)
        d.rectangle([cx + 1 - ls, y0 + 18, cx + 4 - ls, y0 + 25], fill=pants)
        d.rectangle([cx - 4 + ls, y0 + 25, cx + 0 + ls, y0 + 27], fill=shoe)
        d.rectangle([cx + 1 - ls, y0 + 25, cx + 5 - ls, y0 + 27], fill=shoe)

        # Hoodie torso
        d.rectangle([cx - 6, y0 + 9, cx + 6, y0 + 19], fill=self.hoodie)
        d.rectangle([cx - 1, y0 + 12, cx + 1, y0 + 15], fill=self.accent)  # hoodie glow

        # Action props
        if action == "read":
            d.rectangle([cx + 5, y0 + 12, cx + 11, y0 + 17], fill=(248, 250, 252))
            d.rectangle([cx + 8, y0 + 12, cx + 8, y0 + 17], fill=(100, 116, 139))
        elif action == "controller":
            c_col = self.accent if fi % 4 < 2 else hex_rgb("#38bdf8")
            d.rectangle([cx - 4, y0 + 14, cx + 4, y0 + 17], fill=hex_rgb("#0f172a"))
            d.point((cx - 2, y0 + 15), fill=c_col)
            d.point((cx + 2, y0 + 15), fill=hex_rgb("#22c55e"))
        elif action in ("code", "game_pc"):
            d.rectangle([cx + 4, y0 + 12, cx + 8, y0 + 14], fill=skin)

        # Head
        d.rectangle([cx - 5, y0, cx + 5, y0 + 9], fill=skin)
        d.rectangle([cx - 6, y0 - 2, cx + 6, y0 + 3], fill=hair)
        # Eyes
        if fi % 20 != 0:
            d.point((cx - 2, y0 + 5), fill=(10, 10, 15))
            d.point((cx + 2, y0 + 5), fill=(10, 10, 15))

        # Headset LED when gaming on PC
        if action == "game_pc":
            d.rectangle([cx - 7, y0 + 2, cx - 5, y0 + 7], fill=self.accent)
            d.rectangle([cx + 5, y0 + 2, cx + 7, y0 + 7], fill=self.accent)
            d.line([(cx - 6, y0 - 2), (cx + 6, y0 - 2)], fill=hex_rgb("#111827"))

    def render_frame(self, fi: int, world_x: float, action: str, face: int) -> Image.Image:
        im = Image.new("RGB", (self.nw, self.nh), self.wall_a)
        d = ImageDraw.Draw(im)

        # Striped cozy wallpaper
        for x in range(0, self.nw, 8):
            d.rectangle([x, 0, x + 3, 76], fill=self.wall_b)
        # Floorboards
        d.rectangle([0, 76, self.nw, self.nh], fill=self.floor_a)
        for x in range(0, self.nw, 18):
            d.line([(x, 76), (x, self.nh)], fill=self.floor_b)
        d.rectangle([0, 74, self.nw, 76], fill=scale(self.wall_a, 0.55))

        # --- WINDOW (Left-Center: x=70..118, y=14..52) ---
        d.rectangle([68, 12, 120, 54], fill=hex_rgb("#0b0f1c"), outline=self.wood, width=2)
        for yy in range(14, 52):
            c = mix(self.sky["top"], self.sky["bot"], (yy - 14) / 38.0)
            d.line([(70, yy), (118, yy)], fill=c)
        if self.hour >= 19 or self.hour <= 5:
            for sx, sy in self.stars:
                if (fi + sx) % 7 != 0:
                    d.point((70 + sx, 14 + sy), fill=(248, 250, 252))
        # Moon / sun
        d.ellipse([98, 18, 108, 28], fill=self.sky["orb"])
        if self.hour >= 19 or self.hour <= 5:
            d.ellipse([95, 16, 105, 26], fill=self.sky["top"])
        # Rain
        if self.weather in ("rain", "storm"):
            for rx, ry in self.rain:
                px = 70 + ((rx - fi) % 46)
                py = 14 + ((ry + fi * 3) % 36)
                d.line([(px, py), (px - 1, py + 3)], fill=hex_rgb("#bae6fd"))
        if self.weather == "storm" and fi % 28 == 0:
            d.rectangle([70, 14, 118, 52], fill=(240, 249, 255))
        # Window crossbars
        d.line([(94, 14), (94, 52)], fill=self.wood)
        d.line([(70, 33), (118, 33)], fill=self.wood)

        # --- BED (Far left: x=10..60) ---
        d.rectangle([10, 58, 15, 83], fill=self.wood)  # headboard
        d.rectangle([10, 72, 60, 83], fill=self.wood)  # base
        d.rectangle([15, 68, 58, 76], fill=hex_rgb("#e2e8f0"))  # sheet
        d.rectangle([16, 65, 28, 71], fill=hex_rgb("#f8fafc"))  # pillow
        if action != "sleep":
            d.rectangle([28, 67, 58, 76], fill=self.blanket)

        # --- BOOKSHELF (x=126..158) ---
        d.rectangle([126, 26, 158, 82], fill=self.wood, outline=scale(self.wood, 0.55))
        bcols = [hex_rgb("#38bdf8"), hex_rgb("#ef4444"), hex_rgb("#facc15"),
                 hex_rgb("#22c55e"), hex_rgb("#a855f7")]
        for sy in (34, 48, 62):
            d.rectangle([128, sy + 9, 156, sy + 11], fill=scale(self.wood, 0.65))
            for bi in range(6):
                bh = 7 + (bi % 2)
                d.rectangle([129 + bi * 4, sy + (9 - bh), 132 + bi * 4, sy + 9],
                            fill=bcols[(bi + sy) % len(bcols)])

        # --- DESK + DUAL MONITOR + LAMP (x=170..236) ---
        # Wall plaque
        d.rectangle([182, 20, 224, 30], fill=hex_rgb("#0f172a"), outline=self.accent)
        d.text((192, 20), "FICO", fill=self.accent2)
        # Desk legs & top
        d.rectangle([170, 62, 236, 66], fill=self.wood)
        d.rectangle([173, 66, 176, 83], fill=hex_rgb("#111827"))
        d.rectangle([230, 66, 233, 83], fill=hex_rgb("#111827"))
        # Warm desk lamp glow + soft light cone
        d.polygon([(172, 52), (183, 52), (195, 74), (162, 74)],
                  fill=mix(self.wall_a, self.lamp, 0.16))
        d.rectangle([175, 51, 180, 62], fill=hex_rgb("#334155"))
        d.rectangle([172, 48, 183, 52], fill=self.lamp)
        # Monitors
        scr = self.accent if action == "game_pc" and fi % 4 < 2 else hex_rgb("#0f172a")
        d.rectangle([188, 43, 214, 59], fill=hex_rgb("#111827"), outline=hex_rgb("#334155"))
        d.rectangle([190, 45, 212, 57], fill=scr)
        # Scrolling pixel code lines
        for li in range(4):
            lw = 6 + ((fi + li * 5) % 12)
            d.line([(192, 47 + li * 2), (192 + lw, 47 + li * 2)], fill=self.accent)
        d.rectangle([200, 59, 202, 62], fill=hex_rgb("#334155"))
        # Coffee mug with steam
        d.rectangle([222, 57, 226, 62], fill=(248, 250, 252))
        if fi % 6 < 3:
            d.point((224, 54), fill=(203, 213, 225))
            d.point((223, 52), fill=(148, 163, 184))

        # --- ROUND CLOCK (WIB) + TROPHY SHELF (x=244..266) ---
        d.ellipse([246, 18, 262, 34], fill=hex_rgb("#0f172a"), outline=self.accent)
        ha = ((self.hour % 12) / 12.0) * 2 * math.pi - math.pi / 2
        d.line([(254, 26), (254 + 4 * math.cos(ha), 26 + 4 * math.sin(ha))], fill=(255, 255, 255))
        d.rectangle([244, 46, 268, 49], fill=self.wood)
        for tx in (248, 256, 262):
            d.rectangle([tx, 41, tx + 3, 46], fill=hex_rgb("#fbbf24"))

        # --- GAMING SOFA + TV (Right: x=270..312) ---
        d.rectangle([272, 34, 308, 52], fill=hex_rgb("#0f172a"), outline=hex_rgb("#334155"))
        tv_c = self.accent if (action == "controller" and fi % 4 < 2) else hex_rgb("#1e3a8a")
        d.rectangle([274, 36, 306, 50], fill=tv_c)
        d.rectangle([272, 66, 310, 82], fill=mix(self.accent, (24, 24, 34), 0.72))
        d.rectangle([272, 60, 310, 68], fill=mix(self.accent, (24, 24, 34), 0.60))

        # Potted plant near window
        d.rectangle([118, 72, 124, 82], fill=hex_rgb("#b45309"))
        d.ellipse([116, 62, 126, 73], fill=hex_rgb("#16a34a"))

        # Sleeping orange pixel cat at bottom right
        cx_cat = 250
        d.rectangle([cx_cat, 77, cx_cat + 9, 82], fill=hex_rgb("#fb923c"))
        d.rectangle([cx_cat + 1, 75, cx_cat + 3, 77], fill=hex_rgb("#fb923c"))
        if fi % 8 < 4:
            d.point((cx_cat + 10, 77), fill=hex_rgb("#f97316"))

        # --- WALKING PIXEL CHARACTER (X-axis!) ---
        if action == "read":
            char_px = 142
        elif action in ("code", "game_pc"):
            char_px = 202
        elif action == "controller":
            char_px = 290
        else:
            char_px = int(38 + world_x * 252)
        self.draw_pixel_char(d, char_px, action, fi)

        # Tiny pixel footer bar with WIB time + weather + action
        d.rectangle([0, 91, self.nw, self.nh], fill=hex_rgb("#07090f"))
        d.line([(0, 91), (self.nw, 91)], fill=self.accent)
        info = f"WIB {self.hour:02d}:00 | {self.sky['label']} | {self.weather.upper()} | {action.upper()}"
        d.text((8, 93), info, fill=(226, 232, 240))
        d.text((self.nw - 88, 93), "@FEDERICOJW", fill=self.accent2)

        return im.resize((self.nw * self.scale, self.nh * self.scale), Image.Resampling.NEAREST)

# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
def build_demo_pack(out_dir: Path) -> None:
    timeline = build_timeline(96)
    demos = [
        ("room-01-voxel-3d-crimson.gif", VoxelScene(theme="crimson", hour=21, weather="rain", seed=7)),
        ("room-02-voxel-3d-sunset.gif", VoxelScene(theme="cozy", hour=17, weather="clear", seed=19)),
        ("room-03-pixel-studio-navy.gif", PixelStudioScene(theme="navy", hour=22, weather="rain", seed=11)),
        ("room-04-pixel-studio-crimson.gif", PixelStudioScene(theme="crimson", hour=23, weather="storm", seed=23)),
    ]
    for fname, scene in demos:
        frames = [scene.render_frame(i, x, act, face) for i, (x, act, face) in enumerate(timeline)]
        save_gif(frames, out_dir / fname, fps=10)

def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--demo", action="store_true", help="Render all 4 showcase GIFs into assets/room-demos/")
    p.add_argument("--style", choices=("voxel", "pixel"), default="voxel")
    p.add_argument("--theme", choices=("crimson", "cozy", "navy"), default="crimson")
    p.add_argument("--hour", type=int, default=-1, help="0..23 in WIB (default: current UTC+07:00)")
    p.add_argument("--weather", choices=WEATHERS + ("random",), default="random")
    p.add_argument("--out", default="assets/room-demos/room-live.gif")
    args = p.parse_args()

    if args.demo:
        build_demo_pack(Path("assets/room-demos"))
        return

    now_wib = datetime.now(WIB)
    hour = now_wib.hour if args.hour < 0 else args.hour % 24
    weather = random.choice(WEATHERS) if args.weather == "random" else args.weather
    scene = VoxelScene(theme=args.theme, hour=hour, weather=weather) if args.style == "voxel" \
        else PixelStudioScene(theme=args.theme, hour=hour, weather=weather)
    frames = [scene.render_frame(i, x, act, face) for i, (x, act, face) in enumerate(build_timeline(96))]
    save_gif(frames, Path(args.out), fps=10)

if __name__ == "__main__":
    main()

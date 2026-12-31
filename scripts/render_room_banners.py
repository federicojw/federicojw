"""
Animated 3D Voxel Room Banner Generator for GitHub README (Clean Edition).
- Zero text/HUD clutter — pure immersive 3D cutaway room.
- Smooth, chill X-axis walk between Bed (sleep), Bookshelf (read),
  Desk PC (code / gaming with headset), and Sofa TV (controller).
- Randomized seamless Markov loop (A -> B/C/D -> ... -> back to start)
  with constant natural walking speed.
- Live WIB (UTC+07:00) daycycle lighting + randomized weather.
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

from PIL import Image, ImageDraw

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

def sky_palette(hour: int, weather: str) -> Dict[str, object]:
    if 5 <= hour <= 7:
        top, bot, orb, ambient = hex_rgb("#312e81"), hex_rgb("#fb923c"), hex_rgb("#fde68a"), 0.72
    elif 8 <= hour <= 15:
        top, bot, orb, ambient = hex_rgb("#0284c7"), hex_rgb("#bae6fd"), hex_rgb("#fef08a"), 1.00
    elif 16 <= hour <= 18:
        top, bot, orb, ambient = hex_rgb("#4c1d95"), hex_rgb("#f97316"), hex_rgb("#fed7aa"), 0.78
    elif 19 <= hour <= 22:
        top, bot, orb, ambient = hex_rgb("#090d1f"), hex_rgb("#1e293b"), hex_rgb("#e2e8f0"), 0.48
    else:
        top, bot, orb, ambient = hex_rgb("#03050c"), hex_rgb("#0f172a"), hex_rgb("#cbd5e1"), 0.36

    if weather == "cloudy":
        top = mix(top, hex_rgb("#475569"), 0.50)
        bot = mix(bot, hex_rgb("#64748b"), 0.50)
        ambient *= 0.88
    elif weather in ("rain", "storm"):
        top = mix(top, hex_rgb("#0f172a"), 0.60)
        bot = mix(bot, hex_rgb("#334155"), 0.55)
        ambient *= 0.80
    return {"top": top, "bot": bot, "orb": orb, "ambient": ambient}

# ---------------------------------------------------------------------------
# World X coordinates for each station (0..16 room units)
# ---------------------------------------------------------------------------
STATION_X = {
    "bed": 1.65,
    "bookshelf": 5.35,
    "desk": 9.55,
    "sofa": 13.95,
}

# Smooth, seamless randomized Markov timeline:
# Starts at "bed" (sleeping), visits shuffled other stations (each node transitions
# to any other unvisited node), and ALWAYS walks smoothly back to "bed" so the GIF
# loops infinitely with ZERO teleportation.
def build_random_seamless_timeline(rng: random.Random) -> List[Tuple[float, str, int]]:
    others = ["bookshelf", "desk", "sofa"]
    rng.shuffle(others)
    route = ["bed"] + others + ["bed"]

    timeline: List[Tuple[float, str, int]] = []
    # Relaxed strolling speed @ 12 fps (~2.4 world units/sec)
    speed_per_frame = 0.20

    for idx in range(len(route) - 1):
        curr = route[idx]
        nxt = route[idx + 1]

        # Stay & perform station action calmly for ~5 seconds (60 frames @ 12fps)
        if curr == "bed":
            for _ in range(60):
                timeline.append((STATION_X["bed"], "sleep", 1))
        elif curr == "bookshelf":
            for _ in range(60):
                timeline.append((STATION_X["bookshelf"], "read", 1))
        elif curr == "desk":
            for _ in range(60):
                timeline.append((STATION_X["desk"], "code", 1))
            for _ in range(60):
                timeline.append((STATION_X["desk"], "game_pc", 1))
        elif curr == "sofa":
            for _ in range(60):
                timeline.append((STATION_X["sofa"], "pushup", -1))

        # Smooth, relaxed walk segment from curr -> nxt
        x0 = STATION_X[curr]
        x1 = STATION_X[nxt]
        dist = abs(x1 - x0)
        face = 1 if x1 >= x0 else -1
        walk_frames = max(14, int(round(dist / speed_per_frame)))
        for i in range(walk_frames):
            t = i / max(1, walk_frames - 1)
            et = t * t * (3 - 2 * t)
            timeline.append((x0 + (x1 - x0) * et, "walk", face))

    return timeline

# ---------------------------------------------------------------------------
# Save optimized animated GIF via FFmpeg palettegen (fallback: Pillow)
# ---------------------------------------------------------------------------
def save_gif(frames: List[Image.Image], out_path: Path, fps: int = 12) -> None:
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
    print(f"[OK] {out_path} ({out_path.stat().st_size / 1024:.1f} KB, {len(frames)} frames @ {fps}fps)")

# ---------------------------------------------------------------------------
# CLEAN 3D-PROJECTED VOXEL ROOM (960 x 300 — edge-to-edge, zero text HUD)
# ---------------------------------------------------------------------------
class VoxelRoomClean:
    def __init__(self, w: int = 960, h: int = 300, theme: str = "crimson",
                 hour: int = 21, weather: str = "rain", seed: int = 7):
        self.w = w
        self.h = h
        self.theme = theme
        self.hour = hour
        self.weather = weather
        self.sky = sky_palette(hour, weather)
        self.rng = random.Random(seed)
        self.rain_drops = [
            (self.rng.uniform(0, 1), self.rng.uniform(0, 1), self.rng.uniform(0.65, 1.25))
            for _ in range(44)
        ]
        self.stars = [
            (self.rng.uniform(0.05, 0.95), self.rng.uniform(0.06, 0.72), self.rng.choice([1, 2]))
            for _ in range(30)
        ]
        self.clouds = [
            (self.rng.uniform(0.0, 1.0), self.rng.uniform(0.14, 0.48), self.rng.uniform(0.16, 0.28))
            for _ in range(4)
        ]

        if theme == "crimson":
            self.bg = hex_rgb("#070508")
            self.wall_back = hex_rgb("#1c1116")
            self.wall_side = hex_rgb("#140c10")
            self.floor_a = hex_rgb("#261a1f")
            self.floor_b = hex_rgb("#1e1419")
            self.accent = hex_rgb("#ef4444")
            self.accent2 = hex_rgb("#f87171")
            self.wood = hex_rgb("#332227")
            self.hoodie = hex_rgb("#1f1b24")
            self.rug = hex_rgb("#4a0e13")
        else:
            self.bg = hex_rgb("#0b0c18")
            self.wall_back = hex_rgb("#28233c")
            self.wall_side = hex_rgb("#1f1b30")
            self.floor_a = hex_rgb("#3f2e2b")
            self.floor_b = hex_rgb("#352624")
            self.accent = hex_rgb("#f59e0b")
            self.accent2 = hex_rgb("#38bdf8")
            self.wood = hex_rgb("#6b4435")
            self.hoodie = hex_rgb("#1e293b")
            self.rug = hex_rgb("#1e3a5f")

        amb = float(self.sky["ambient"])
        self.wall_lit = mix(self.wall_back, self.sky["bot"], 0.18 * amb)
        self.floor_lit_a = mix(self.floor_a, self.sky["orb"], 0.11 * amb)
        self.floor_lit_b = mix(self.floor_b, self.sky["orb"], 0.08 * amb)

    # Projection tuned so the room fills 960x300 cleanly with no black void above!
    def proj(self, x: float, y: float, z: float) -> Tuple[float, float]:
        sx = 88 + x * 52.0 - y * 13.5
        sy = 246 - z * 45.0 + y * 11.2
        return sx, sy

    def box(self, draw: ImageDraw.ImageDraw, x: float, y: float, z: float,
            dx: float, dy: float, dz: float, color: Tuple[int, int, int],
            outline: Tuple[int, int, int] | None = None, emissive: bool = False) -> None:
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

        draw.polygon([p000, p010, p011, p001], fill=left_c, outline=edge)
        draw.polygon([p100, p110, p111, p101], fill=right_c, outline=edge)
        draw.polygon([p010, p110, p111, p011], fill=front_c, outline=edge)
        draw.polygon([p001, p101, p111, p011], fill=top_c, outline=edge)

    def draw_window(self, base: Image.Image, draw: ImageDraw.ImageDraw, fi: int) -> None:
        wx0, wx1 = 6.75, 11.95
        wz0, wz1 = 2.55, 4.75
        p_bl = self.proj(wx0, 0.02, wz0)
        p_br = self.proj(wx1, 0.02, wz0)
        p_tl = self.proj(wx0, 0.02, wz1)

        ix0, iy0 = int(p_tl[0]), int(p_tl[1])
        ix1, iy1 = int(p_br[0]), int(p_br[1])
        ww, wh = max(1, ix1 - ix0), max(1, iy1 - iy0)

        win = Image.new("RGBA", (ww, wh), (0, 0, 0, 255))
        wd = ImageDraw.Draw(win)
        sky_top = self.sky["top"]
        sky_bot = self.sky["bot"]
        sky_orb = self.sky["orb"]
        for yy in range(wh):
            t = yy / max(1, wh - 1)
            wd.line([(0, yy), (ww, yy)], fill=mix(sky_top, sky_bot, t) + (255,))

        if self.hour >= 19 or self.hour <= 5:
            for sx, sy, sr in self.stars:
                tw = 0.5 + 0.5 * math.sin(fi * 0.22 + sx * 21)
                if tw > 0.35:
                    px, py = int(sx * ww), int(sy * wh)
                    wd.ellipse([px, py, px + sr, py + sr], fill=(240, 248, 255, int(140 + 110 * tw)))

        ox = int(ww * (0.24 if self.hour < 12 else 0.74))
        oy = int(wh * (0.34 if 8 <= self.hour <= 16 else 0.30))
        if self.weather != "storm":
            wd.ellipse([ox - 16, oy - 16, ox + 16, oy + 16], fill=sky_orb + (52,))
            wd.ellipse([ox - 9, oy - 9, ox + 9, oy + 9], fill=sky_orb + (245,))
            if self.hour >= 19 or self.hour <= 5:
                wd.ellipse([ox - 5, oy - 11, ox + 12, oy + 7], fill=sky_top + (245,))

        bheights = [20, 32, 16, 40, 24, 34, 18, 44, 26, 28, 16, 36, 22, 32]
        bw = ww / len(bheights)
        for bi, bh in enumerate(bheights):
            bx0 = int(bi * bw)
            bx1 = int((bi + 1) * bw - 1)
            by0 = wh - bh
            wd.rectangle([bx0, by0, bx1, wh], fill=mix(sky_top, (8, 10, 18), 0.72) + (255,))
            if bi % 2 == 0 and bh > 20:
                for wy in range(by0 + 5, wh - 4, 8):
                    wd.rectangle([bx0 + 4, wy, bx0 + 7, wy + 3], fill=(253, 224, 71, 165))

        if self.weather in ("cloudy", "rain", "storm"):
            ccol = (71, 85, 105, 165) if self.weather != "cloudy" else (226, 232, 240, 145)
            for cx, cy, cw in self.clouds:
                rx = ((cx + fi * 0.003) % 1.3 - 0.15) * ww
                ry = cy * wh
                rw = cw * ww
                wd.rounded_rectangle([rx, ry, rx + rw, ry + 14], radius=7, fill=ccol)
                wd.rounded_rectangle([rx + 10, ry - 7, rx + rw - 12, ry + 8], radius=6, fill=ccol)

        if self.weather in ("rain", "storm"):
            for rx, ry, sp in self.rain_drops:
                px = ((rx - fi * 0.016 * sp) % 1.0) * ww
                py = ((ry + fi * 0.068 * sp) % 1.0) * wh
                wd.line([(px, py), (px - 4, py + 11)], fill=(186, 230, 253, 175), width=1)
        if self.weather == "storm" and fi % 38 in (0, 1):
            win = Image.alpha_composite(win, Image.new("RGBA", (ww, wh), (240, 249, 255, 110)))

        self.box(draw, wx0 - 0.16, 0.0, wz0 - 0.14, (wx1 - wx0) + 0.32, 0.16, (wz1 - wz0) + 0.28, hex_rgb("#26222c"))
        base.paste(win.convert("RGB"), (ix0, iy0))
        mid_x, mid_y = (ix0 + ix1) // 2, (iy0 + iy1) // 2
        draw.rectangle([ix0, iy0, ix1, iy1], outline=hex_rgb("#3f3a47"), width=3)
        draw.line([(mid_x, iy0), (mid_x, iy1)], fill=hex_rgb("#3f3a47"), width=3)
        draw.line([(ix0, mid_y), (ix1, mid_y)], fill=hex_rgb("#3f3a47"), width=3)

        # Soft diagonal light beam
        beam = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        bd = ImageDraw.Draw(beam)
        fb_l = self.proj(wx0 + 0.4, 3.8, 0.0)
        fb_r = self.proj(wx1 + 0.8, 3.8, 0.0)
        alpha = 28 if 6 <= self.hour <= 18 else 16
        if self.weather in ("rain", "storm"):
            alpha = 11
        bd.polygon([p_bl, p_br, fb_r, fb_l], fill=sky_orb + (alpha,))
        comp = Image.alpha_composite(base.convert("RGBA"), beam)
        base.paste(comp.convert("RGB"))

    def draw_character(self, draw: ImageDraw.ImageDraw, x: float, action: str, face: int, fi: int) -> None:
        skin = hex_rgb("#f1c29b")
        hair = hex_rgb("#1a1314")
        pants = hex_rgb("#334155")
        shoe = self.accent
        headset = self.accent
        y = 2.08

        if action == "sleep":
            self.box(draw, 1.05, 1.35, 0.72, 0.68, 0.65, 0.62, hair)
            self.box(draw, 1.15, 1.42, 0.74, 0.50, 0.56, 0.40, skin)
            breath = 0.03 * math.sin(fi * 0.22)
            self.box(draw, 1.72, 1.05, 0.68, 1.60, 1.55, 0.44 + breath, mix(self.accent, (30, 26, 36), 0.52))
            for zi in range(3):
                off = ((fi * 0.65 + zi * 9) % 28)
                zp = self.proj(1.5 + zi * 0.26, 1.3, 1.65 + off * 0.042)
                zc = mix(self.wall_lit, (248, 250, 252), max(0.25, 1.0 - off / 30.0))
                draw.text((zp[0], zp[1]), "z" if zi < 2 else "Z", fill=zc)
            return

        # ------------------------------------------------------------------
        # WORKOUT: SIDE-PROFILE PUSH-UPS (in front of sofa on workout mat!)
        # ------------------------------------------------------------------
        if action == "pushup":
            y_mat = 2.55
            # Thin dark workout mat with subtle crimson border
            self.box(draw, x - 1.25, y_mat - 0.30, 0.00, 2.50, 0.90, 0.06, hex_rgb("#1e1b24"))
            self.box(draw, x - 1.20, y_mat - 0.25, 0.05, 2.40, 0.80, 0.02, scale(self.accent, 0.65))

            # Smooth sinusoidal push-up motion (0.0 = down, 1.0 = up)
            p_up = 0.5 + 0.5 * math.sin(fi * 0.42)
            body_z = 0.30 + p_up * 0.30
            arm_h = 0.28 + p_up * 0.30

            # Shoes planted on right side
            self.box(draw, x + 0.72, y_mat + 0.02, 0.06, 0.24, 0.32, 0.26, shoe)
            # Horizontal legs (angled slightly up with torso)
            self.box(draw, x + 0.14, y_mat + 0.02, 0.18 + p_up * 0.14, 0.64, 0.30, 0.26, pants)
            # Horizontal hoodie torso
            self.box(draw, x - 0.54, y_mat - 0.02, body_z, 0.72, 0.38, 0.34, self.hoodie)
            self.box(draw, x - 0.32, y_mat + 0.34, body_z + 0.12, 0.18, 0.04, 0.12, self.accent, emissive=True)
            # Supporting arms bending vertically straight onto the mat!
            self.box(draw, x - 0.46, y_mat + 0.10, 0.06, 0.16, 0.18, arm_h, scale(self.hoodie, 1.08))
            self.box(draw, x - 0.48, y_mat + 0.08, 0.04, 0.20, 0.20, 0.08, skin)
            # Head facing left (looking down toward the mat)
            self.box(draw, x - 1.04, y_mat - 0.06, body_z + 0.06, 0.54, 0.46, 0.50, skin)
            self.box(draw, x - 1.06, y_mat - 0.08, body_z + 0.36, 0.58, 0.50, 0.22, hair)
            self.box(draw, x - 0.88, y_mat - 0.08, body_z + 0.10, 0.40, 0.50, 0.28, hair)
            # Tiny floating effort/sweat drop near forehead on the push-up!
            if p_up > 0.72:
                dp = self.proj(x - 1.12, y_mat + 0.12, body_z + 0.52 + (p_up - 0.72) * 0.5)
                draw.ellipse([dp[0] - 2, dp[1] - 3, dp[0] + 2, dp[1] + 2], fill=hex_rgb("#38bdf8"))
            return

        # Position refinements for seated / standing / open-aisle walking
        if action in ("code", "game_pc"):
            y = 1.98
        elif action == "sofa_chill":
            y = 1.12
        elif action == "read":
            y = 1.84  # Clean gap in front of bookshelf — zero clipping!
        elif action == "walk":
            y = 2.68  # Open floor aisle in front of chair & desk — zero clipping!

        # Floor contact shadow
        sp = self.proj(x, y + 0.22, 0.01)
        draw.ellipse([sp[0] - 20, sp[1] - 6, sp[0] + 20, sp[1] + 6], fill=scale(self.floor_b, 0.44))

        bob = 0.055 * abs(math.sin(fi * 0.62)) if action == "walk" else 0.018 * math.sin(fi * 0.20)
        stride = 0.24 * math.sin(fi * 0.62) if action == "walk" else 0.0
        sitting = action in ("code", "game_pc", "sofa_chill")
        hip_z = 0.68 if sitting else 0.85 + bob

        # ------------------------------------------------------------------
        # SIDE-PROFILE WALK (90° right when face=+1, 90° left when face=-1)
        # ------------------------------------------------------------------
        if action == "walk":
            # Striding legs along X axis
            self.box(draw, x - 0.12 - stride, y + 0.02, 0.14, 0.24, 0.26, 0.72, scale(pants, 0.82))
            self.box(draw, x - 0.12 - stride, y + 0.02, 0.00, 0.28 + (0.04 if face > 0 else 0), 0.26, 0.16, shoe)
            self.box(draw, x - 0.12 + stride, y + 0.16, 0.14, 0.24, 0.26, 0.72, pants)
            shoe_x = x - 0.12 + stride - (0.06 if face < 0 else 0.0)
            self.box(draw, shoe_x, y + 0.16, 0.00, 0.30, 0.26, 0.16, shoe)

            # Side-profile torso
            self.box(draw, x - 0.22, y - 0.04, hip_z, 0.44, 0.48, 0.82, self.hoodie)
            # Small glowing logo stripe on leading side edge
            lx = x + (0.20 if face > 0 else -0.24)
            self.box(draw, lx, y + 0.10, hip_z + 0.36, 0.05, 0.20, 0.18, self.accent, emissive=True)

            # Swinging arm on camera-facing side
            arm_x = x - 0.10 - stride * 0.85
            self.box(draw, arm_x, y + 0.38, hip_z + 0.16, 0.18, 0.14, 0.60, scale(self.hoodie, 1.08))
            self.box(draw, arm_x + 0.02, y + 0.40, hip_z + 0.06, 0.14, 0.12, 0.12, skin)

            # Head in crisp side profile (hair wraps back of head, eye on leading side!)
            hz = hip_z + 0.84
            self.box(draw, x - 0.30, y - 0.10, hz, 0.60, 0.62, 0.72, skin)
            # Top hair cap
            self.box(draw, x - 0.33, y - 0.13, hz + 0.46, 0.66, 0.66, 0.28, hair)
            # Back-of-head hair opposite walking direction
            if face > 0:
                self.box(draw, x - 0.33, y - 0.13, hz + 0.06, 0.24, 0.66, 0.46, hair)
                eye_x = x + 0.14
            else:
                self.box(draw, x + 0.09, y - 0.13, hz + 0.06, 0.24, 0.66, 0.46, hair)
                eye_x = x - 0.22
            if fi % 28 != 0:
                self.box(draw, eye_x, y + 0.51, hz + 0.22, 0.09, 0.03, 0.12, hex_rgb("#0f172a"), emissive=True)
            return

        # ------------------------------------------------------------------
        # STATION POSES:
        #   - code / game_pc        -> 180° BACK VIEW (facing monitors!)
        #   - read / sofa_chill     -> FRONT VIEW (holding open book / chilling!)
        # ------------------------------------------------------------------
        facing_back = action in ("code", "game_pc")

        # Legs (hidden behind solid chair when seated rear-view at PC!)
        if action in ("code", "game_pc"):
            pass  # Seated behind chair backrest — legs are naturally occluded by the chair!
        elif sitting:
            self.box(draw, x - 0.24, y - 0.14, 0.06, 0.22, 0.26, 0.62, pants)
            self.box(draw, x + 0.04, y - 0.14, 0.06, 0.22, 0.26, 0.62, pants)
            self.box(draw, x - 0.24, y + 0.06, 0.00, 0.22, 0.30, 0.16, shoe)
            self.box(draw, x + 0.04, y + 0.06, 0.00, 0.22, 0.30, 0.16, shoe)
        else:
            self.box(draw, x - 0.22, y, 0.14, 0.22, 0.30, 0.72, pants)
            self.box(draw, x + 0.02, y, 0.14, 0.22, 0.30, 0.72, pants)
            self.box(draw, x - 0.22, y, 0.00, 0.22, 0.36, 0.16, shoe)
            self.box(draw, x + 0.02, y, 0.00, 0.22, 0.36, 0.16, shoe)

        # Hoodie torso
        self.box(draw, x - 0.32, y - 0.08, hip_z, 0.64, 0.44, 0.82, self.hoodie)
        if facing_back:
            # Back of hoodie: folded hood collar + subtle crimson spine emblem
            self.box(draw, x - 0.24, y + 0.34, hip_z + 0.64, 0.48, 0.08, 0.16, scale(self.hoodie, 0.78))
            self.box(draw, x - 0.07, y + 0.35, hip_z + 0.34, 0.14, 0.03, 0.16, scale(self.accent, 0.85), emissive=True)
        else:
            # Relaxed front chest emblem (sofa chill!)
            self.box(draw, x - 0.10, y + 0.35, hip_z + 0.36, 0.20, 0.04, 0.20, self.accent, emissive=True)

        # Arms + action props
        if action == "read":
            # Front view holding a clear open book in front of chest + floating language words!
            self.box(draw, x - 0.44, y + 0.08, hip_z + 0.24, 0.16, 0.34, 0.22, self.hoodie)
            self.box(draw, x + 0.28, y + 0.08, hip_z + 0.24, 0.16, 0.34, 0.22, self.hoodie)
            # Crimson book cover base + crisp white open pages + center spine
            self.box(draw, x - 0.34, y + 0.36, hip_z + 0.20, 0.68, 0.16, 0.34, scale(self.accent, 0.78))
            self.box(draw, x - 0.30, y + 0.39, hip_z + 0.23, 0.60, 0.15, 0.28, hex_rgb("#f8fafc"))
            self.box(draw, x - 0.02, y + 0.40, hip_z + 0.22, 0.04, 0.16, 0.30, hex_rgb("#64748b"))

            # Floating programming language words rising like sleeping Zzz!
            lang_words = ("TS", "React", "JS", "Python", "Java", "SQL", "Next", "C++", "Flutter")
            for wi in range(3):
                cycle = (fi * 0.75 + wi * 18) % 54
                frac = cycle / 54.0
                word = lang_words[(wi * 3 + (fi // 54)) % len(lang_words)]
                wx_off = math.sin(fi * 0.14 + wi * 2.1) * 0.35 + (wi - 1) * 0.65
                wp = self.proj(x + wx_off, y + 0.15, hip_z + 2.35 + frac * 1.45)
                fade = max(0.0, min(1.0, (1.0 - frac) * 1.4))
                wcol = mix(self.wall_lit, self.accent2 if wi % 2 == 0 else (248, 250, 252), fade)
                # Subtle dark outline shadow so words pop over colorful books
                draw.text((wp[0] - 7, wp[1] + 1), word, fill=(10, 8, 12))
                draw.text((wp[0] - 8, wp[1]), word, fill=wcol)
        elif action in ("code", "game_pc"):
            # Arms raised forward onto the desk keyboard (top of desk z=1.54!)
            typing = 0.04 * math.sin(fi * 1.0)
            self.box(draw, x - 0.40, y - 0.36, 1.48 + typing, 0.16, 0.38, 0.18, self.hoodie)
            self.box(draw, x + 0.24, y - 0.36, 1.48 - typing, 0.16, 0.38, 0.18, self.hoodie)
            self.box(draw, x - 0.36, y - 0.50, 1.52 + typing, 0.14, 0.16, 0.10, skin)
            self.box(draw, x + 0.22, y - 0.50, 1.52 - typing, 0.14, 0.16, 0.10, skin)
        elif action == "sofa_chill":
            # Arms resting casually on sofa/lap — super relaxed!
            self.box(draw, x - 0.46, y + 0.02, hip_z + 0.14, 0.16, 0.34, 0.52, self.hoodie)
            self.box(draw, x + 0.30, y + 0.02, hip_z + 0.14, 0.16, 0.34, 0.52, self.hoodie)

        # Head
        hz = hip_z + 0.84
        if facing_back:
            self.box(draw, x - 0.37, y - 0.14, hz, 0.74, 0.64, 0.74, hair)
            self.box(draw, x - 0.16, y + 0.42, hz - 0.04, 0.32, 0.10, 0.10, scale(skin, 0.85))
        else:
            self.box(draw, x - 0.36, y - 0.12, hz, 0.72, 0.62, 0.72, skin)
            self.box(draw, x - 0.39, y - 0.15, hz + 0.44, 0.78, 0.66, 0.32, hair)
            if fi % 28 != 0:
                self.box(draw, x - 0.18, y + 0.49, hz + 0.22, 0.09, 0.03, 0.12, hex_rgb("#0f172a"), emissive=True)
                self.box(draw, x + 0.11, y + 0.49, hz + 0.22, 0.09, 0.03, 0.12, hex_rgb("#0f172a"), emissive=True)

        # Glowing headset when gaming on PC
        if action == "game_pc":
            self.box(draw, x - 0.43, y + 0.06, hz + 0.12, 0.08, 0.30, 0.32, headset, emissive=True)
            self.box(draw, x + 0.35, y + 0.06, hz + 0.12, 0.08, 0.30, 0.32, headset, emissive=True)
            self.box(draw, x - 0.42, y + 0.14, hz + 0.68, 0.84, 0.14, 0.10, hex_rgb("#18181b"))

    def render_frame(self, fi: int, world_x: float, action: str, face: int) -> Image.Image:
        img = Image.new("RGB", (self.w, self.h), self.bg)
        draw = ImageDraw.Draw(img)

        # Floor, back wall, side wall (filling full frame cleanly)
        fl = [self.proj(0, 0, 0), self.proj(16, 0, 0), self.proj(16, 4.8, 0), self.proj(0, 4.8, 0)]
        draw.polygon(fl, fill=self.floor_lit_a)
        for px in range(1, 16):
            draw.line([self.proj(px, 0, 0), self.proj(px, 4.8, 0)], fill=self.floor_lit_b, width=1)
        bw = [self.proj(0, 0, 0), self.proj(16, 0, 0), self.proj(16, 0, 5.5), self.proj(0, 0, 5.5)]
        draw.polygon(bw, fill=self.wall_lit, outline=scale(self.wall_back, 0.6))
        sw = [self.proj(0, 0, 0), self.proj(0, 4.8, 0), self.proj(0, 4.8, 5.5), self.proj(0, 0, 5.5)]
        draw.polygon(sw, fill=scale(self.wall_side, 1.0 + 0.10 * float(self.sky["ambient"])), outline=scale(self.wall_side, 0.6))
        # Subtle baseboard + ceiling LED accent trim
        draw.line([self.proj(0, 0, 0.22), self.proj(16, 0, 0.22)], fill=scale(self.wall_back, 0.52), width=3)
        draw.line([self.proj(0, 0, 5.18), self.proj(16, 0, 5.18)], fill=scale(self.accent, 0.45), width=2)

        # Panoramic window (WIB daycycle + weather)
        self.draw_window(img, draw, fi)

        # Rug
        rug_pts = [self.proj(3.8, 1.3, 0.01), self.proj(12.2, 1.3, 0.01),
                   self.proj(12.2, 3.6, 0.01), self.proj(3.8, 3.6, 0.01)]
        draw.polygon(rug_pts, fill=self.rug, outline=scale(self.accent, 0.55))

        # --- BED (left) ---
        self.box(draw, 0.5, 0.4, 0.0, 3.1, 2.5, 0.58, self.wood)
        self.box(draw, 0.5, 0.3, 0.58, 0.24, 2.6, 1.05, scale(self.wood, 0.85))
        self.box(draw, 0.78, 0.52, 0.58, 2.68, 2.25, 0.28, hex_rgb("#e2e8f0"))
        self.box(draw, 0.90, 0.95, 0.86, 0.62, 1.25, 0.22, hex_rgb("#f8fafc"))
        if action != "sleep":
            self.box(draw, 1.72, 0.52, 0.86, 1.74, 2.25, 0.20, mix(self.accent, (24, 20, 30), 0.52))
        # Subtle under-bed crimson glow
        self.box(draw, 0.65, 2.86, 0.04, 2.8, 0.04, 0.05, scale(self.accent, 0.75), emissive=True)

        # --- BOOKSHELF ---
        self.box(draw, 4.3, 0.15, 0.0, 2.1, 0.85, 3.6, self.wood)
        book_cols = [hex_rgb("#38bdf8"), hex_rgb("#ef4444"), hex_rgb("#f59e0b"),
                     hex_rgb("#22c55e"), hex_rgb("#a855f7"), hex_rgb("#f472b6")]
        for shelf_z in (0.45, 1.40, 2.35):
            self.box(draw, 4.42, 0.22, shelf_z, 1.86, 0.72, 0.10, scale(self.wood, 0.72))
            for bi in range(6):
                bh = 0.52 + ((bi + int(shelf_z * 10)) % 3) * 0.10
                self.box(draw, 4.48 + bi * 0.28, 0.28, shelf_z + 0.10, 0.22, 0.55, bh,
                         book_cols[(bi + int(shelf_z)) % len(book_cols)])

        # --- WALL CLOCK (shows real WIB hour, NO text label!) ---
        cp = self.proj(5.35, 0.02, 4.35)
        draw.ellipse([cp[0] - 18, cp[1] - 18, cp[0] + 18, cp[1] + 18],
                     fill=hex_rgb("#0f172a"), outline=self.accent, width=2)
        h_ang = ((self.hour % 12) / 12.0) * 2 * math.pi - math.pi / 2
        m_ang = ((fi * 5) % 60) / 60.0 * 2 * math.pi - math.pi / 2
        draw.line([cp, (cp[0] + 8 * math.cos(h_ang), cp[1] + 8 * math.sin(h_ang))], fill=(255, 255, 255), width=2)
        draw.line([cp, (cp[0] + 12 * math.cos(m_ang), cp[1] + 12 * math.sin(m_ang))], fill=self.accent2, width=1)

        # --- DESK + DUAL MONITOR PC ---
        self.box(draw, 7.6, 0.3, 0.0, 0.22, 1.45, 1.38, hex_rgb("#18181b"))
        self.box(draw, 11.4, 0.3, 0.0, 0.22, 1.45, 1.38, hex_rgb("#18181b"))
        self.box(draw, 7.4, 0.2, 1.38, 4.4, 1.7, 0.16, self.wood)
        self.box(draw, 7.45, 1.88, 1.36, 4.3, 0.05, 0.06, self.accent, emissive=True)
        # Dual monitors with scrolling syntax-highlighted code lines!
        code_colors = [
            hex_rgb("#4ade80"),  # green (strings/funcs)
            hex_rgb("#facc15"),  # yellow (numbers/types)
            hex_rgb("#f87171"),  # red (keywords)
            hex_rgb("#e2e8f0"),  # white (vars/text)
            hex_rgb("#38bdf8"),  # cyan (imports/props)
            hex_rgb("#c084fc"),  # purple (control flow)
        ]

        def draw_code_screen(mx: float, mz: float, mw: float, mh: float, seed_off: int, speed: float) -> None:
            # Outer monitor bezel & dark editor screen
            self.box(draw, mx, 0.50, mz, mw + 0.14, 0.14, mh + 0.16, hex_rgb("#111827"))
            self.box(draw, mx + 0.07, 0.63, mz + 0.08, mw, 0.03, mh, hex_rgb("#0b0f19"), emissive=True)
            rows = 8
            row_step = (mh - 0.12) / rows
            scroll = (fi * speed + seed_off) % (rows * 2)
            for ri in range(rows):
                line_id = int(ri + scroll) % 16
                rz = mz + mh - 0.12 - ri * row_step
                indent = ((line_id * 3) % 3) * 0.10
                x_cur = mx + 0.14 + indent
                # 2–3 colored token segments per code line
                segs = 2 + (line_id % 2)
                for si in range(segs):
                    seg_w = 0.14 + ((line_id * 7 + si * 5 + seed_off) % 4) * 0.07
                    if x_cur + seg_w > mx + mw:
                        seg_w = max(0.06, mx + mw - x_cur - 0.02)
                    if seg_w <= 0.06:
                        break
                    col = code_colors[(line_id + si * 2 + seed_off) % len(code_colors)]
                    if action == "game_pc" and seed_off > 0:
                        col = self.accent if (fi + ri + si) % 3 == 0 else hex_rgb("#facc15")
                    self.box(draw, x_cur, 0.66, rz, seg_w, 0.02, 0.055, col, emissive=True)
                    x_cur += seg_w + 0.06

        draw_code_screen(8.15, 1.54, 1.31, 0.96, seed_off=0, speed=0.22)
        draw_code_screen(9.75, 1.54, 1.21, 0.86, seed_off=5, speed=0.16)
        # Mechanical keyboard & mouse on desk right in front of chair
        self.box(draw, 8.85, 1.32, 1.54, 1.32, 0.38, 0.06, hex_rgb("#1f2937"))
        kb_glow = self.accent if action == "game_pc" else hex_rgb("#38bdf8")
        self.box(draw, 8.95, 1.40, 1.59, 1.12, 0.20, 0.02, kb_glow, emissive=True)
        self.box(draw, 10.35, 1.44, 1.54, 0.18, 0.22, 0.06, hex_rgb("#1f2937"))

        # PC Tower
        self.box(draw, 11.15, 0.42, 1.54, 0.54, 1.0, 1.25, hex_rgb("#111827"))
        self.box(draw, 11.24, 1.40, 1.72, 0.36, 0.04, 0.36, self.accent, emissive=True)

        # Ergo/Gaming chair base + seat (faces the desk monitors at -Y!)
        self.box(draw, 9.02, 1.66, 0.0, 1.06, 0.78, 0.62, hex_rgb("#1e2430"))
        self.box(draw, 9.08, 1.70, 0.62, 0.94, 0.72, 0.08, hex_rgb("#2a3242"))

        # --- GAMING SOFA + TV (right — console tucked cleanly on floor left-side!) ---
        self.box(draw, 12.6, 0.4, 0.0, 2.8, 1.65, 0.66, mix(self.accent, (24, 24, 34), 0.70))
        self.box(draw, 12.6, 0.3, 0.66, 2.8, 0.45, 0.88, mix(self.accent, (24, 24, 34), 0.62))
        self.box(draw, 12.8, 0.06, 2.20, 2.3, 0.14, 1.32, hex_rgb("#111827"))
        tv_base = self.accent if (action == "pushup" and fi % 10 < 5) else hex_rgb("#1d4ed8")
        self.box(draw, 12.9, 0.20, 2.30, 2.1, 0.03, 1.12, mix(tv_base, (10, 12, 20), 0.34), emissive=True)
        # Console tucked beside sofa (zero overlap with seated character!)
        self.box(draw, 12.02, 1.85, 0.0, 0.48, 0.72, 0.32, hex_rgb("#1f2937"))
        self.box(draw, 12.16, 2.55, 0.14, 0.18, 0.04, 0.06, self.accent2, emissive=True)

        # Proper Z-order for chair backrest (at camera side y=2.36 so chair faces PC!):
        # - If walking in front (y=2.68): draw backrest BEFORE character
        # - If seated at PC (y=1.98): draw backrest AFTER character so back rests on it!
        if action not in ("code", "game_pc"):
            self.box(draw, 9.08, 2.34, 0.64, 0.94, 0.14, 0.82, hex_rgb("#1b202b"))
            self.box(draw, 9.16, 2.46, 1.34, 0.78, 0.04, 0.10, self.accent, emissive=True)

        # --- CHARACTER (pure X-axis smooth seamless loop!) ---
        self.draw_character(draw, world_x, action, face, fi)

        if action in ("code", "game_pc"):
            # Backrest drawn behind character's back (camera side) with crimson top trim!
            self.box(draw, 9.10, 2.36, 0.64, 0.90, 0.12, 0.68, hex_rgb("#1b202b"))
            self.box(draw, 9.18, 2.46, 1.22, 0.74, 0.04, 0.09, self.accent, emissive=True)

        # Minimal crisp frame border ONLY — zero text badges!
        draw.rounded_rectangle([1, 1, self.w - 2, self.h - 2], radius=12,
                               outline=scale(self.accent, 0.48), width=2)
        return img

def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--theme", choices=("crimson", "cozy"), default="crimson")
    p.add_argument("--hour", type=int, default=-1, help="0..23 WIB (default: current UTC+07:00)")
    p.add_argument("--weather", choices=WEATHERS + ("random",), default="random")
    p.add_argument("--seed", type=int, default=-1, help="Random seed for loop route & weather")
    p.add_argument("--out", default="assets/room-live.gif")
    args = p.parse_args()

    now_wib = datetime.now(WIB)
    hour = now_wib.hour if args.hour < 0 else args.hour % 24
    rng = random.Random(None if args.seed < 0 else args.seed)
    weather = rng.choice(WEATHERS) if args.weather == "random" else args.weather

    scene = VoxelRoomClean(theme=args.theme, hour=hour, weather=weather, seed=rng.randint(1, 99999))
    timeline = build_random_seamless_timeline(rng)
    frames = [scene.render_frame(i, x, act, face) for i, (x, act, face) in enumerate(timeline)]
    save_gif(frames, Path(args.out), fps=12)
    print(f"Rendered: WIB {hour:02d}:00 | weather={weather} | frames={len(frames)}")

if __name__ == "__main__":
    main()

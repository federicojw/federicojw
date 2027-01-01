"""
Auto-generate streak-crimson-fire.svg and night-city-crimson.svg
from live public GitHub contributions data (jogruber API).
"""

from __future__ import annotations

import argparse
import json
import math
import random
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

USER = "federicojw"

def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "federicojw-readme-bot"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8-sig"))

def fmt_date(iso_date: str) -> str:
    try:
        dt = datetime.strptime(iso_date, "%Y-%m-%d")
        return dt.strftime("%b %d, %Y").replace(" 0", " ")
    except ValueError:
        return iso_date

def compute_longest_streak(days: List[dict]) -> Tuple[int, str, str]:
    best = cur = 0
    best_s = best_e = cur_s = ""
    for d in sorted(days, key=lambda x: x.get("date", "")):
        if int(d.get("count", 0)) > 0:
            if cur == 0:
                cur_s = d.get("date", "")
            cur += 1
            if cur > best:
                best, best_s, best_e = cur, cur_s, d.get("date", "")
        else:
            cur = 0
    return best, best_s, best_e

def render_streak_svg(total: int, first_date: str, longest: int, s_date: str, e_date: str, out: Path) -> None:
    total_range = f"{fmt_date(first_date)} – Present" if first_date else "All Time"
    streak_range = f"{fmt_date(s_date)} – {fmt_date(e_date)}" if (s_date and e_date) else "—"
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 190" width="100%" role="img" aria-label="GitHub Stats — {total} Total Contributions, {longest} Longest Streak">
  <defs>
    <linearGradient id="bgSt" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#070508" />
      <stop offset="55%" stop-color="#14060a" />
      <stop offset="100%" stop-color="#22060d" />
    </linearGradient>
    <linearGradient id="flameOuter" x1="0%" y1="100%" x2="0%" y2="0%">
      <stop offset="0%" stop-color="#dc2626" />
      <stop offset="55%" stop-color="#f97316" />
      <stop offset="100%" stop-color="#facc15" stop-opacity="0.9" />
    </linearGradient>
    <linearGradient id="flameInner" x1="0%" y1="100%" x2="0%" y2="0%">
      <stop offset="0%" stop-color="#f97316" />
      <stop offset="100%" stop-color="#fef08a" />
    </linearGradient>
    <linearGradient id="fireBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#ef4444" />
      <stop offset="50%" stop-color="#facc15" />
      <stop offset="100%" stop-color="#f97316" />
    </linearGradient>
    <radialGradient id="fireGlow" cx="50%" cy="48%" r="42%">
      <stop offset="0%" stop-color="#ef4444" stop-opacity="0.30" />
      <stop offset="100%" stop-color="#ef4444" stop-opacity="0" />
    </radialGradient>
    <clipPath id="clipSt"><rect width="760" height="190" rx="14" /></clipPath>
    <style>
      .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Roboto, sans-serif; }}
      .mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, ui-monospace, monospace; }}
      .fl1 {{ transform-box: fill-box; transform-origin: center bottom; animation: flick1 1.4s ease-in-out infinite; }}
      .fl2 {{ transform-box: fill-box; transform-origin: center bottom; animation: flick2 1.0s ease-in-out infinite; }}
      .emb {{ animation: rise 2.4s ease-out infinite; }}
      .emb2 {{ animation: rise 2.4s ease-out 0.8s infinite; }}
      .emb3 {{ animation: rise 2.4s ease-out 1.6s infinite; }}
      .trace {{ stroke-dasharray: 220 1650; animation: race 5.5s linear infinite; }}
      .trace2 {{ stroke-dasharray: 160 1710; animation: race 5.5s linear -2.75s infinite; }}
      @keyframes flick1 {{ 0%, 100% {{ transform: scaleY(1); }} 50% {{ transform: scaleY(1.12); }} }}
      @keyframes flick2 {{ 0%, 100% {{ transform: scaleY(1); }} 50% {{ transform: scaleY(0.86); }} }}
      @keyframes rise {{ 0% {{ transform: translateY(0px); opacity: 0.9; }} 100% {{ transform: translateY(-28px); opacity: 0; }} }}
      @keyframes race {{ from {{ stroke-dashoffset: 0; }} to {{ stroke-dashoffset: -1870; }} }}
    </style>
  </defs>
  <g clip-path="url(#clipSt)">
    <rect width="760" height="190" fill="url(#bgSt)" />
    <ellipse cx="566" cy="86" rx="140" ry="76" fill="url(#fireGlow)" />
    <circle cx="530" cy="48" r="2" fill="#facc15" class="emb" />
    <circle cx="602" cy="44" r="1.8" fill="#fb923c" class="emb2" />
    <circle cx="584" cy="36" r="1.6" fill="#ef4444" class="emb3" />
    <line x1="380" y1="28" x2="380" y2="162" stroke="#ef4444" stroke-opacity="0.48" stroke-width="1.5" />
    <g transform="translate(190, 0)" text-anchor="middle">
      <text x="0" y="96" font-size="48" font-weight="800" fill="#ffffff" class="sans">{total}</text>
      <text x="0" y="128" font-size="15" font-weight="700" fill="#fca5a5" class="sans">Total Contributions</text>
      <text x="0" y="150" font-size="12" fill="#a1a1aa" class="mono">{total_range}</text>
    </g>
    <g transform="translate(566, 0)" text-anchor="middle">
      <g transform="translate(-14, 18)">
        <path class="fl1" d="M14 0 C22 10, 28 18, 26 27 C25 33, 20 36, 14 36 C8 36, 3 33, 2 27 C0 18, 6 10, 14 0 Z" fill="url(#flameOuter)" />
        <path class="fl2" d="M14 13 C18 19, 20 24, 19 29 C18 33, 16 34, 14 34 C12 34, 10 33, 9 29 C8 24, 10 19, 14 13 Z" fill="url(#flameInner)" />
      </g>
      <text x="0" y="106" font-size="48" font-weight="800" fill="#ffffff" class="sans">{longest}</text>
      <text x="0" y="134" font-size="15" font-weight="700" fill="#fb923c" class="sans">Longest Streak</text>
      <text x="0" y="154" font-size="12" fill="#a1a1aa" class="mono">{streak_range}</text>
    </g>
    <rect x="1.5" y="1.5" width="757" height="187" rx="13" fill="none" stroke="#ef4444" stroke-opacity="0.34" stroke-width="1.5" />
    <rect x="1.5" y="1.5" width="757" height="187" rx="13" fill="none" stroke="url(#fireBorder)" stroke-width="2.6" stroke-linecap="round" class="trace" />
    <rect x="1.5" y="1.5" width="757" height="187" rx="13" fill="none" stroke="url(#fireBorder)" stroke-width="2.2" stroke-linecap="round" class="trace2" />
  </g>
</svg>
'''
    out.write_text(svg, encoding="utf-8")
    ET.parse(out)
    print(f"[OK] {out} (total={total}, longest={longest})")

def render_night_city_svg(days_52w: List[dict], total: int, longest: int, out: Path) -> None:
    W, H = 1120, 420
    rnd = random.Random(17)

    def iso(c: float, r: float, z: float = 0.0) -> Tuple[float, float]:
        return 112 + c * 16.5 + r * 11.8, 232 + c * 2.5 - r * 7.8 - z

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="Night City — Contribution Skyline">',
        "  <defs>",
        '    <linearGradient id="ncBg" x1="0%" y1="0%" x2="100%" y2="100%">',
        '      <stop offset="0%" stop-color="#07050c" />',
        '      <stop offset="55%" stop-color="#130714" />',
        '      <stop offset="100%" stop-color="#240812" />',
        "    </linearGradient>",
        '    <radialGradient id="ncMoon" cx="50%" cy="50%" r="50%">',
        '      <stop offset="0%" stop-color="#fef08a" />',
        '      <stop offset="38%" stop-color="#fde047" stop-opacity="0.75" />',
        '      <stop offset="70%" stop-color="#ef4444" stop-opacity="0.20" />',
        '      <stop offset="100%" stop-color="#ef4444" stop-opacity="0" />',
        "    </radialGradient>",
        f'    <clipPath id="ncClip"><rect width="{W}" height="{H}" rx="14" /></clipPath>',
        "    <style>",
        "      .mono { font-family: 'JetBrains Mono', 'Fira Code', Consolas, ui-monospace, monospace; }",
        "      .sans { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Roboto, sans-serif; }",
        "      .tw { animation: ncTw 3s ease-in-out infinite; }",
        "      .win { animation: ncWin 2.8s ease-in-out infinite; }",
        "      .moonGlow { animation: ncMoonP 4.5s ease-in-out infinite; }",
        "      .tower { transform-box: fill-box; transform-origin: center bottom; animation: ncWave 4.6s ease-in-out infinite; }",
        "      @keyframes ncTw { 0%, 100% { opacity: 0.9; } 50% { opacity: 0.2; } }",
        "      @keyframes ncWin { 0%, 100% { opacity: 0.92; } 50% { opacity: 0.28; } }",
        "      @keyframes ncMoonP { 0%, 100% { opacity: 0.95; } 50% { opacity: 0.6; } }",
        "      @keyframes ncWave { 0%, 100% { transform: scaleY(0.25); opacity: 0.72; } 50% { transform: scaleY(1.0); opacity: 1; } }",
        "    </style>",
        "  </defs>",
        '  <g clip-path="url(#ncClip)">',
        f'    <rect width="{W}" height="{H}" fill="url(#ncBg)" />',
    ]

    for i in range(42):
        sx, sy = rnd.randint(20, W - 20), rnd.randint(18, 220)
        sr = rnd.choice([0.9, 1.2, 1.5])
        cls = ' class="tw"' if i % 4 == 0 else ""
        parts.append(f'    <circle cx="{sx}" cy="{sy}" r="{sr}" fill="#f8fafc" opacity="{rnd.uniform(0.3, 0.85):.2f}"{cls} />')

    parts.append('    <circle cx="940" cy="100" r="90" fill="url(#ncMoon)" class="moonGlow" />')
    parts.append('    <circle cx="940" cy="100" r="34" fill="#fef3c7" />')

    for r in range(6, -1, -1):
        for c in range(52):
            idx = c * 7 + r
            if idx >= len(days_52w):
                continue
            cnt = int(days_52w[idx].get("count", 0))
            lvl = int(days_52w[idx].get("level", 0))
            h = 0 if cnt == 0 else min(132, 20 + int(math.sqrt(cnt) * 26))
            p0, p1, p2, p3 = iso(c, r, 0), iso(c + 0.92, r, 0), iso(c + 0.92, r + 0.92, 0), iso(c, r + 0.92, 0)
            if h == 0:
                parts.append(f'    <polygon points="{p0[0]:.1f},{p0[1]:.1f} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f} {p3[0]:.1f},{p3[1]:.1f}" fill="#170d1c" stroke="#3b182a" stroke-width="0.7" />')
                continue
            t0, t1, t2, t3 = iso(c, r, h), iso(c + 0.92, r, h), iso(c + 0.92, r + 0.92, h), iso(c, r + 0.92, h)
            if lvl >= 4:
                top_c, left_c, right_c, win_c = "#fb7185", "#9f1239", "#4c0519", "#fef08a"
            elif lvl == 3:
                top_c, left_c, right_c, win_c = "#38bdf8", "#0369a1", "#082f49", "#e0f2fe"
            elif lvl == 2:
                top_c, left_c, right_c, win_c = "#a855f7", "#581c87", "#2e1065", "#f3e8ff"
            else:
                top_c, left_c, right_c, win_c = "#f87171", "#7f1d1d", "#3b0712", "#fde68a"

            delay = round(0.025 * c + 0.04 * (6 - r), 2)
            parts.append(f'    <g class="tower" style="animation-delay:{delay}s">')
            parts.append(f'      <polygon points="{p0[0]:.1f},{p0[1]:.1f} {p1[0]:.1f},{p1[1]:.1f} {t1[0]:.1f},{t1[1]:.1f} {t0[0]:.1f},{t0[1]:.1f}" fill="{left_c}" />')
            parts.append(f'      <polygon points="{p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f} {t2[0]:.1f},{t2[1]:.1f} {t1[0]:.1f},{t1[1]:.1f}" fill="{right_c}" />')
            parts.append(f'      <polygon points="{t0[0]:.1f},{t0[1]:.1f} {t1[0]:.1f},{t1[1]:.1f} {t2[0]:.1f},{t2[1]:.1f} {t3[0]:.1f},{t3[1]:.1f}" fill="{top_c}" />')
            for si in range(max(1, int(h // 11))):
                wz = 6 + si * 10
                if wz >= h - 4:
                    break
                wx, wy = iso(c + 0.34, r, wz)
                wdel = round((si * 0.35 + c * 0.1) % 2.4, 2)
                parts.append(f'      <rect x="{wx:.1f}" y="{wy:.1f}" width="3" height="3" fill="{win_c}" class="win" style="animation-delay:{wdel}s" />')
            parts.append("    </g>")

    parts.extend([
        '    <text x="36" y="346" font-size="11" font-weight="700" letter-spacing="2.5" fill="#fca5a5" class="mono">NIGHT CITY</text>',
        f'    <text x="36" y="382" font-size="32" font-weight="800" fill="#ffffff" class="sans">{total}</text>',
        f'    <text x="104" y="382" font-size="13" fill="#a1a1aa" class="mono">contributions · {longest} longest streak</text>',
        '    <text x="1084" y="384" text-anchor="end" font-size="11.5" fill="#71717a" class="mono">@federicojw</text>',
        f'    <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="13" fill="none" stroke="#ef4444" stroke-opacity="0.38" stroke-width="1.5" />',
        "  </g>",
        "</svg>",
    ])
    out.write_text("\n".join(parts), encoding="utf-8")
    ET.parse(out)
    print(f"[OK] {out}")

def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out-dir", default="dist")
    args = p.parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    last_data = fetch_json(f"https://github-contributions-api.jogruber.de/v4/{USER}?y=last")
    all_data = fetch_json(f"https://github-contributions-api.jogruber.de/v4/{USER}?y=all")

    all_days = all_data.get("contributions", []) or last_data.get("contributions", [])
    totals = all_data.get("total", {})
    total = sum(int(v) for v in totals.values()) if isinstance(totals, dict) else int(last_data.get("total", {}).get("lastYear", 0))
    active_dates = sorted(d.get("date", "") for d in all_days if int(d.get("count", 0)) > 0)
    first_date = active_dates[0] if active_dates else ""
    longest, s_date, e_date = compute_longest_streak(all_days)

    days_52w = (last_data.get("contributions", []) or all_days)[-(52 * 7):]
    render_streak_svg(total, first_date, longest, s_date, e_date, out_dir / "streak-crimson-fire.svg")
    render_night_city_svg(days_52w, total, longest, out_dir / "night-city-crimson.svg")

if __name__ == "__main__":
    main()

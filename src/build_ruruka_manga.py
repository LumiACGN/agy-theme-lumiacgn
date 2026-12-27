#!/usr/bin/env python3
"""
Build native 4K (3840x2160) Moria Ruruka Magical Girl Manga wallpapers & animated
SVG chatColumn borders for Directions A (Manuscript Light), B (Gothic Dark), and C (Duotone Light).
(Zero Nano Banana quota — pure code rendering from the user's uploaded artwork.)
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import numpy as np
from PIL import Image, ImageDraw

from common.manga_fx import (
    FONT_CN,
    FONT_CN_BOLD,
    FONT_JP_SERIF,
    FONT_MONO,
    FONT_MONO_B,
    apply_vertical_fade,
    draw_heart,
    draw_magic_circle,
    draw_manga_sfx,
    draw_speedlines,
    draw_star4,
    fill_diagonal_halftone_bg,
    paste_styled_panel,
    render_manga_bw_classic,
    render_manga_dark_gothic,
    render_manga_duotone_pop,
)

ROOT = Path(r"d:\GitHub\AntigravityTheme")
SRC_PATH = Path(r"C:\Users\admin\.gemini\antigravity\brain\8e3a7561-1f32-4c2a-8eff-c314166ead31\.user_uploaded\media_1798283040498_afda3a4d.jpg")
ASSETS_DIR = ROOT / "plugins" / "lumiacgn-themes" / "assets" / "ruruka"
PREVIEW_DIR = ROOT / "docs" / "previews"
QA_DIR = ROOT / "qa_previews"

W, H = 3840, 2160
MAX_BYTES = 3_900_000  # Keep comfortable safety margin under 4 MiB (4,194,304 B)


def save_4k_webp(img: Image.Image, out_path: Path, preview_path: Path) -> int:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    preview_path.parent.mkdir(parents=True, exist_ok=True)
    rgb = img.convert("RGB")
    rgb.resize((1280, 720), Image.LANCZOS).save(preview_path)
    for q in (94, 92, 89, 85, 80, 75):
        rgb.save(out_path, format="WEBP", quality=q, method=6)
        sz = out_path.stat().st_size
        print(f"  Saved {out_path.name} (q={q}, 3840x2160): {sz:,} bytes ({sz/1024/1024:.2f} MiB)")
        if sz <= MAX_BYTES:
            return sz
    raise RuntimeError(f"{out_path.name} exceeded {MAX_BYTES} bytes even at q=75!")


def build_direction_a(portrait: np.ndarray, eyes: np.ndarray, bow: np.ndarray, brooch: np.ndarray) -> None:
    """Direction A — 《魔法少女·原稿网点刊》(Light · Classic B&W Shoujo Manga)."""
    print("\n=== Building Ruruka Direction A (Manuscript Light 4K) ===")
    paper = (247, 245, 240)
    ink = (22, 19, 26)
    ruby = (176, 25, 87)

    s_p = lambda img: render_manga_bw_classic(img, dot_cell=8.5, line_block=17, with_spot_heart=True)
    s_d = lambda img: render_manga_bw_classic(img, dot_cell=7.2, line_block=15, with_spot_heart=True)
    s_b = lambda img: render_manga_bw_classic(img, dot_cell=7.2, line_block=15, with_spot_heart=False)

    # --- HOME 4K ---
    bg = fill_diagonal_halftone_bg(
        W, H, paper, (222, 217, 208), cell=20.0, angle=45.0,
        strength_fn=lambda x, y: np.clip(0.52 + 0.44 * np.exp(-((x - 0.50) ** 2 + (y - 0.25) ** 2) * 5.2), 0.42, 0.96),
    )
    cv = Image.fromarray(bg, "RGB").convert("RGBA")
    draw_speedlines(cv, W // 2, 520, 560, 2300, 74, (22, 19, 26, 44), seed=11, width_max=3.0)

    # Left flanking panels (x = 96..980)
    paste_styled_panel(cv, eyes, s_d, (96, 86, 980, 446), ink, 9, (*ink, 255), (16, 16), bias_y=0.5)
    paste_styled_panel(cv, bow, s_b, (96, 504, 620, 1020), ink, 9, (*ink, 255), (16, 16))
    paste_styled_panel(cv, brooch, s_d, (96, 1078, 760, 1520), ink, 9, (*ink, 255), (16, 16))

    # Right flanking panels (x = 2860..3744)
    paste_styled_panel(cv, brooch, s_d, (2920, 86, 3744, 610), ink, 9, (*ink, 255), (-16, 16))
    paste_styled_panel(cv, eyes, s_d, (2820, 668, 3744, 1018), ink, 9, (*ink, 255), (-16, 16), bias_y=0.5)
    d = ImageDraw.Draw(cv)
    draw_star4(d, 3360, 1340, 260, 76, (*ink, 255), rot=14)
    draw_star4(d, 3360, 1340, 234, 64, (255, 255, 255, 255), rot=14)
    draw_heart(d, 3360, 1332, 78, (*ruby, 255), outline=(*ink, 255))

    # Chapter plaque bottom-left (above fade)
    d.rectangle([96, 1560, 780, 1800], fill=(255, 255, 255, 245), outline=(*ink, 255), width=8)
    d.text((134, 1592), "EP.01 · 魔法原稿", font=FONT_CN_BOLD(42), fill=ink)
    d.text((134, 1662), "MORIA RURUKA", font=FONT_JP_SERIF(52), fill=ruby)
    d.text((134, 1734), "G-PEN · 600DPI · 45° 网点", font=FONT_CN(26), fill=(86, 80, 90))

    # Centerpiece hero panel (6.5%–39.5% safe zone above 41%–46% greeting pill!)
    paste_styled_panel(cv, portrait, s_p, (1280, 138, 2560, 854), ink, 11, (*ink, 255), (20, 20), bias_y=0.22)
    draw_manga_sfx(cv, "キラッ★", (2630, 290), 108, (255, 255, 255, 255), (*ink, 255), angle=11, stroke_w=13)
    draw_manga_sfx(cv, "ドキッ♥", (1210, 710), 96, (*ruby, 255), (255, 255, 255, 255), angle=-14, stroke_w=11)

    home_final = apply_vertical_fade(cv, paper, y_start=0.66, y_end=0.84)
    home_final.crop((1240, 100, 2600, 900)).save(QA_DIR / "ruruka_4k_crop_a.png")
    save_4k_webp(home_final, ASSETS_DIR / "manga-a-home.webp", PREVIEW_DIR / "ruruka-a-home.png")

    # --- CHAT 4K (object-cover safe, clean reading center 25.5%–74.5%) ---
    bg_c = fill_diagonal_halftone_bg(
        W, H, paper, (225, 220, 212), cell=20.0, angle=45.0,
        strength_fn=lambda x, y: np.clip(0.95 - 0.44 * np.clip((np.abs(x - 0.50) - 0.22) / 0.28, 0.0, 1.0), 0.44, 0.99),
    )
    cc = Image.fromarray(bg_c, "RGB").convert("RGBA")
    draw_speedlines(cc, 3360, 1480, 400, 1650, 56, (22, 19, 26, 30), seed=21, width_max=2.6)

    # Left outer strip (x = 172..888)
    paste_styled_panel(cc, eyes, s_d, (172, 72, 888, 396), ink, 8, (*ink, 255), (12, 12), bias_y=0.5)
    paste_styled_panel(cc, bow, s_b, (172, 444, 888, 1016), ink, 8, (*ink, 255), (12, 12))
    paste_styled_panel(cc, brooch, s_d, (172, 1064, 888, 1590), ink, 8, (*ink, 255), (12, 12))
    draw_manga_sfx(cc, "ゴゴゴ…", (520, 1810), 86, (*ink, 232), (255, 255, 255, 255), angle=-8, stroke_w=10)

    # Right outer strip + large expressive bottom-right pop-out panel (above composer y=85%!)
    paste_styled_panel(cc, eyes, s_d, (2850, 68, 3668, 398), ink, 8, (*ink, 255), (-12, 12), bias_y=0.5)
    paste_styled_panel(cc, brooch, s_d, (3060, 448, 3668, 898), ink, 8, (*ink, 255), (-12, 12))
    paste_styled_panel(cc, portrait, s_p, (2836, 972, 3668, 1814), ink, 11, (*ink, 255), (-16, 16), bias_y=0.22)
    draw_manga_sfx(cc, "ドキッ♥", (2980, 956), 86, (*ruby, 255), (255, 255, 255, 255), angle=-12, stroke_w=11)

    save_4k_webp(cc, ASSETS_DIR / "manga-a-chat.webp", PREVIEW_DIR / "ruruka-a-chat.png")


def build_direction_b(portrait: np.ndarray, eyes: np.ndarray, bow: np.ndarray, brooch: np.ndarray) -> None:
    """Direction B — 《真红魔导·暗夜哥特漫》(Dark · Midnight Gothic + Luminous Eye/Heart Pop)."""
    print("\n=== Building Ruruka Direction B (Gothic Dark 4K) ===")
    bg_dark = (17, 16, 22)
    silver = (238, 232, 246)
    ruby = (224, 48, 116)
    gold = (217, 167, 74)

    s_p = lambda img: render_manga_dark_gothic(img, dot_cell=8.5, line_block=17)
    s_d = lambda img: render_manga_dark_gothic(img, dot_cell=7.2, line_block=15)

    # --- HOME 4K ---
    bg = fill_diagonal_halftone_bg(
        W, H, bg_dark, (40, 34, 58), cell=20.0, angle=45.0,
        strength_fn=lambda x, y: np.clip(0.32 + 0.56 * np.exp(-((x - 0.50) ** 2 + (y - 0.25) ** 2) * 4.5), 0.22, 0.92),
    )
    cv = Image.fromarray(bg, "RGB").convert("RGBA")
    draw_magic_circle(cv, W // 2, 490, 680, (*gold, 145), (*ruby, 165), scale_w=2)
    draw_magic_circle(cv, 540, 1280, 440, (*silver, 100), (*ruby, 130), scale_w=2)
    draw_magic_circle(cv, 3300, 1280, 450, (*silver, 100), (*gold, 135), scale_w=2)
    draw_speedlines(cv, W // 2, 510, 560, 2300, 68, (*silver, 38), seed=31, width_max=2.8)

    paste_styled_panel(cv, eyes, s_d, (96, 86, 980, 446), gold, 8, (*ruby, 190), (16, 16), bias_y=0.5)
    paste_styled_panel(cv, brooch, s_d, (96, 504, 710, 1030), silver, 8, (*gold, 165), (16, 16))
    paste_styled_panel(cv, eyes, s_d, (2820, 86, 3744, 446), gold, 8, (*ruby, 190), (-16, 16), bias_y=0.5)
    paste_styled_panel(cv, bow, s_d, (3120, 504, 3744, 1030), silver, 8, (*gold, 165), (-16, 16))

    d = ImageDraw.Draw(cv)
    for (hx, hy, hs) in [(820, 740, 40), (3010, 760, 40), (1120, 320, 46), (2720, 680, 42)]:
        draw_heart(d, hx, hy, hs, (*ruby, 225), outline=(*silver, 255))

    paste_styled_panel(cv, portrait, s_p, (1280, 138, 2560, 854), gold, 10, (*ruby, 215), (18, 18), bias_y=0.22)
    draw_manga_sfx(cv, "ドクン♥", (2630, 290), 108, (*ruby, 255), (255, 255, 255, 255), angle=10, stroke_w=12)
    draw_manga_sfx(cv, "契約完了★", (1200, 700), 82, (245, 214, 128, 255), (*bg_dark, 255), angle=-12, stroke_w=12)

    home_final = apply_vertical_fade(cv, bg_dark, y_start=0.66, y_end=0.84)
    home_final.crop((1240, 100, 2600, 900)).save(QA_DIR / "ruruka_4k_crop_b.png")
    save_4k_webp(home_final, ASSETS_DIR / "manga-b-home.webp", PREVIEW_DIR / "ruruka-b-home.png")

    # --- CHAT 4K ---
    bg_c = fill_diagonal_halftone_bg(
        W, H, bg_dark, (38, 32, 54), cell=20.0, angle=45.0,
        strength_fn=lambda x, y: np.clip(0.90 - 0.50 * np.clip((np.abs(x - 0.50) - 0.22) / 0.28, 0.0, 1.0), 0.30, 0.96),
    )
    cc = Image.fromarray(bg_c, "RGB").convert("RGBA")
    draw_magic_circle(cc, 3260, 1390, 560, (*gold, 145), (*ruby, 160), scale_w=2)
    draw_magic_circle(cc, 530, 1820, 280, (*silver, 95), (*gold, 130), scale_w=2)

    paste_styled_panel(cc, eyes, s_d, (172, 72, 888, 396), gold, 8, (*ruby, 180), (12, 12), bias_y=0.5)
    paste_styled_panel(cc, brooch, s_d, (172, 444, 888, 1016), silver, 8, (*gold, 155), (12, 12))
    paste_styled_panel(cc, bow, s_d, (172, 1064, 888, 1550), gold, 8, (*ruby, 155), (12, 12))

    paste_styled_panel(cc, eyes, s_d, (2850, 68, 3668, 398), gold, 8, (*ruby, 180), (-12, 12), bias_y=0.5)
    paste_styled_panel(cc, brooch, s_d, (3060, 448, 3668, 898), silver, 8, (*gold, 165), (-12, 12))
    paste_styled_panel(cc, portrait, s_p, (2836, 972, 3668, 1814), gold, 10, (*ruby, 225), (-16, 16), bias_y=0.22)
    draw_manga_sfx(cc, "ドクン♥", (2980, 956), 88, (*ruby, 255), (255, 255, 255, 255), angle=-12, stroke_w=11)

    save_4k_webp(cc, ASSETS_DIR / "manga-b-chat.webp", PREVIEW_DIR / "ruruka-b-chat.png")


def build_direction_c(portrait: np.ndarray, eyes: np.ndarray, bow: np.ndarray, brooch: np.ndarray) -> None:
    """Direction C — 《紫晶圣典·双色特装版》(Light · Amethyst × Magenta Duotone Special Issue)."""
    print("\n=== Building Ruruka Direction C (Duotone Light 4K) ===")
    paper = (249, 246, 251)
    ink = (30, 23, 40)
    violet = (116, 50, 204)
    magenta = (204, 34, 104)

    s_p = lambda img: render_manga_duotone_pop(img, dot_cell=8.5, line_block=17)
    s_d = lambda img: render_manga_duotone_pop(img, dot_cell=7.2, line_block=15)

    # --- HOME 4K ---
    bg = fill_diagonal_halftone_bg(
        W, H, paper, (226, 214, 244), cell=20.0, angle=15.0,
        strength_fn=lambda x, y: np.clip(0.46 + 0.48 * np.exp(-((x - 0.50) ** 2 + (y - 0.25) ** 2) * 4.8), 0.30, 0.96),
    )
    cv = Image.fromarray(bg, "RGB").convert("RGBA")
    rb = Image.new("RGBA", cv.size, (0, 0, 0, 0))
    rbd = ImageDraw.Draw(rb)
    rbd.polygon([(0, 0), (540, 0), (220, H), (0, H)], fill=(*violet, 42))
    rbd.polygon([(W - 520, 0), (W, 0), (W, H), (W - 220, H)], fill=(*magenta, 42))
    cv.alpha_composite(rb)
    draw_speedlines(cv, W // 2, 510, 560, 2300, 62, (*violet, 40), seed=41, width_max=3.0)

    paste_styled_panel(cv, eyes, s_d, (96, 86, 980, 446), ink, 9, (*violet, 255), (18, 18), bias_y=0.5)
    paste_styled_panel(cv, bow, s_d, (96, 504, 620, 1020), ink, 9, (*magenta, 255), (18, 18))
    paste_styled_panel(cv, brooch, s_d, (96, 1078, 760, 1520), ink, 9, (*violet, 255), (18, 18))

    d = ImageDraw.Draw(cv)
    d.rectangle([96, 1560, 790, 1810], fill=(*ink, 250), outline=(*ink, 255), width=8)
    d.text((134, 1594), "SPECIAL ISSUE", font=FONT_MONO_B(28), fill=(255, 200, 224))
    d.text((134, 1644), "二色刷り特装版", font=FONT_CN_BOLD(52), fill=(255, 255, 255))
    d.text((134, 1730), "AMETHYST × MAGENTA · 4K", font=FONT_MONO_B(24), fill=(214, 186, 255))

    paste_styled_panel(cv, brooch, s_d, (2920, 86, 3744, 610), ink, 9, (*magenta, 255), (-18, 18))
    paste_styled_panel(cv, eyes, s_d, (2820, 668, 3744, 1018), ink, 9, (*violet, 255), (-18, 18), bias_y=0.5)
    draw_star4(d, 3360, 1340, 260, 84, (*violet, 255), rot=8)
    draw_star4(d, 3360, 1340, 232, 70, (*paper, 255), rot=8)
    draw_heart(d, 3360, 1332, 76, (*magenta, 255), outline=(*ink, 255))

    paste_styled_panel(cv, portrait, s_p, (1280, 138, 2560, 854), ink, 11, (*violet, 255), (22, 22), bias_y=0.22)
    draw_manga_sfx(cv, "ルルカ★", (2630, 290), 106, (*violet, 255), (255, 255, 255, 255), angle=11, stroke_w=13)
    draw_manga_sfx(cv, "ドキッ♥", (1210, 710), 96, (*magenta, 255), (255, 255, 255, 255), angle=-14, stroke_w=11)

    home_final = apply_vertical_fade(cv, paper, y_start=0.66, y_end=0.84)
    save_4k_webp(home_final, ASSETS_DIR / "manga-c-home.webp", PREVIEW_DIR / "ruruka-c-home.png")

    # --- CHAT 4K ---
    bg_c = fill_diagonal_halftone_bg(
        W, H, paper, (228, 216, 246), cell=20.0, angle=15.0,
        strength_fn=lambda x, y: np.clip(0.95 - 0.46 * np.clip((np.abs(x - 0.50) - 0.22) / 0.28, 0.0, 1.0), 0.40, 0.99),
    )
    cc = Image.fromarray(bg_c, "RGB").convert("RGBA")
    paste_styled_panel(cc, eyes, s_d, (172, 72, 888, 396), ink, 8, (*violet, 255), (14, 14), bias_y=0.5)
    paste_styled_panel(cc, bow, s_d, (172, 444, 888, 1016), ink, 8, (*magenta, 255), (14, 14))
    paste_styled_panel(cc, brooch, s_d, (172, 1064, 888, 1590), ink, 8, (*violet, 255), (14, 14))
    draw_manga_sfx(cc, "POP!", (520, 1810), 92, (*magenta, 255), (255, 255, 255, 255), angle=-10, stroke_w=11)

    paste_styled_panel(cc, eyes, s_d, (2850, 68, 3668, 398), ink, 8, (*magenta, 255), (-14, 14), bias_y=0.5)
    paste_styled_panel(cc, brooch, s_d, (3060, 448, 3668, 898), ink, 8, (*violet, 255), (-14, 14))
    paste_styled_panel(cc, portrait, s_p, (2836, 972, 3668, 1814), ink, 11, (*violet, 255), (-18, 18), bias_y=0.22)
    draw_manga_sfx(cc, "ドキッ♥", (2980, 956), 86, (*magenta, 255), (255, 255, 255, 255), angle=-12, stroke_w=11)

    save_4k_webp(cc, ASSETS_DIR / "manga-c-chat.webp", PREVIEW_DIR / "ruruka-c-chat.png")


def write_column_svgs() -> None:
    """Crisp, infinite-4K animated chatColumn SVGs with nested aspect-locked corner ornaments & ZERO fog veil."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    # Direction A: Double G-pen ink lines + crisp crop marks (トンボ) + pulsing ruby hearts/stars
    svg_a = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" preserveAspectRatio="none">
  <style>
    @keyframes glint { 0%, 100% { opacity: 0.55; } 50% { opacity: 1; } }
    .glint { animation: glint 3.6s ease-in-out infinite; }
    @media (prefers-reduced-motion: reduce) { .glint { animation: none; opacity: 0.8; } }
  </style>
  <g fill="none" stroke-linecap="square">
    <line x1="6" y1="8" x2="6" y2="992" stroke="#16141A" stroke-width="2.5" stroke-opacity="0.72" vector-effect="non-scaling-stroke"/>
    <line x1="14" y1="16" x2="14" y2="984" stroke="#B01957" stroke-width="1" stroke-dasharray="10 10" stroke-opacity="0.45" vector-effect="non-scaling-stroke"/>
    <line x1="986" y1="16" x2="986" y2="984" stroke="#B01957" stroke-width="1" stroke-dasharray="10 10" stroke-opacity="0.45" vector-effect="non-scaling-stroke"/>
    <line x1="994" y1="8" x2="994" y2="992" stroke="#16141A" stroke-width="2.5" stroke-opacity="0.72" vector-effect="non-scaling-stroke"/>
  </g>
  <svg x="0" y="0" width="60" height="60" viewBox="0 0 60 60" preserveAspectRatio="xMinYMin meet">
    <path d="M4 18h14M18 4v14M10 10l8 8" stroke="#16141A" stroke-width="2" fill="none" stroke-opacity="0.75"/>
    <path class="glint" d="M30 12l2.2 5.8L38 20l-5.8 2.2L30 28l-2.2-5.8L22 20l5.8-2.2Z" fill="#B01957"/>
  </svg>
  <svg x="940" y="0" width="60" height="60" viewBox="0 0 60 60" preserveAspectRatio="xMaxYMin meet">
    <path d="M56 18H42M42 4v14M50 10l-8 8" stroke="#16141A" stroke-width="2" fill="none" stroke-opacity="0.75"/>
    <path class="glint" d="M30 12l2.2 5.8L38 20l-5.8 2.2L30 28l-2.2-5.8L22 20l5.8-2.2Z" fill="#B01957"/>
  </svg>
  <svg x="0" y="940" width="60" height="60" viewBox="0 0 60 60" preserveAspectRatio="xMinYMax meet">
    <path d="M4 42h14M18 56V42M10 50l8-8" stroke="#16141A" stroke-width="2" fill="none" stroke-opacity="0.75"/>
  </svg>
  <svg x="940" y="940" width="60" height="60" viewBox="0 0 60 60" preserveAspectRatio="xMaxYMax meet">
    <path d="M56 42H42M42 56V42M50 50l-8-8" stroke="#16141A" stroke-width="2" fill="none" stroke-opacity="0.75"/>
  </svg>
</svg>
"""

    # Direction B: Antique-gold & ruby gothic frames + smoothly rotating corner magic sigils
    svg_b = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" preserveAspectRatio="none">
  <style>
    @keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
    @keyframes glow { 0%, 100% { opacity: 0.6; } 50% { opacity: 1; } }
    .sigil { transform-origin: 28px 28px; animation: spin 24s linear infinite; }
    .gem { animation: glow 3.2s ease-in-out infinite; }
    @media (prefers-reduced-motion: reduce) { .sigil, .gem { animation: none; } }
  </style>
  <g fill="none" stroke-linecap="round">
    <line x1="6" y1="10" x2="6" y2="990" stroke="#D9A74A" stroke-width="2" stroke-opacity="0.70" vector-effect="non-scaling-stroke"/>
    <line x1="14" y1="20" x2="14" y2="980" stroke="#E03074" stroke-width="1" stroke-dasharray="6 10" stroke-opacity="0.52" vector-effect="non-scaling-stroke"/>
    <line x1="986" y1="20" x2="986" y2="980" stroke="#E03074" stroke-width="1" stroke-dasharray="6 10" stroke-opacity="0.52" vector-effect="non-scaling-stroke"/>
    <line x1="994" y1="10" x2="994" y2="990" stroke="#D9A74A" stroke-width="2" stroke-opacity="0.70" vector-effect="non-scaling-stroke"/>
  </g>
  <svg x="0" y="0" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMinYMin meet">
    <g class="sigil" fill="none">
      <circle cx="28" cy="28" r="16" stroke="#D9A74A" stroke-width="1.3" stroke-opacity="0.8"/>
      <rect x="17" y="17" width="22" height="22" stroke="#E03074" stroke-width="1" stroke-opacity="0.75"/>
      <rect x="17" y="17" width="22" height="22" transform="rotate(45 28 28)" stroke="#D9A74A" stroke-width="1" stroke-opacity="0.75"/>
    </g>
    <path class="gem" d="M28 22l4 6-4 6-4-6Z" fill="#E03074"/>
  </svg>
  <svg x="944" y="0" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMaxYMin meet">
    <g class="sigil" fill="none">
      <circle cx="28" cy="28" r="16" stroke="#D9A74A" stroke-width="1.3" stroke-opacity="0.8"/>
      <rect x="17" y="17" width="22" height="22" stroke="#E03074" stroke-width="1" stroke-opacity="0.75"/>
      <rect x="17" y="17" width="22" height="22" transform="rotate(45 28 28)" stroke="#D9A74A" stroke-width="1" stroke-opacity="0.75"/>
    </g>
    <path class="gem" d="M28 22l4 6-4 6-4-6Z" fill="#E03074"/>
  </svg>
  <svg x="0" y="944" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMinYMax meet">
    <path class="gem" d="M12 44l4-8 4 8-4 8Z" fill="#D9A74A" opacity="0.85"/>
  </svg>
  <svg x="944" y="944" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMaxYMax meet">
    <path class="gem" d="M44 44l-4-8-4 8 4 8Z" fill="#D9A74A" opacity="0.85"/>
  </svg>
</svg>
"""

    # Direction C: Amethyst primary + magenta offset dashed line + sparkling diamond bursts
    svg_c = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" preserveAspectRatio="none">
  <style>
    @keyframes pop { 0%, 100% { opacity: 0.55; } 50% { opacity: 1; } }
    .pop { animation: pop 3.0s ease-in-out infinite; }
    @media (prefers-reduced-motion: reduce) { .pop { animation: none; opacity: 0.85; } }
  </style>
  <g fill="none" stroke-linecap="round">
    <line x1="6" y1="8" x2="6" y2="992" stroke="#7432CC" stroke-width="2.5" stroke-opacity="0.68" vector-effect="non-scaling-stroke"/>
    <line x1="14" y1="16" x2="14" y2="984" stroke="#CC2268" stroke-width="1.5" stroke-dasharray="10 8" stroke-opacity="0.52" vector-effect="non-scaling-stroke"/>
    <line x1="986" y1="16" x2="986" y2="984" stroke="#CC2268" stroke-width="1.5" stroke-dasharray="10 8" stroke-opacity="0.52" vector-effect="non-scaling-stroke"/>
    <line x1="994" y1="8" x2="994" y2="992" stroke="#7432CC" stroke-width="2.5" stroke-opacity="0.68" vector-effect="non-scaling-stroke"/>
  </g>
  <svg x="0" y="0" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMinYMin meet">
    <path d="M4 16h12M16 4v12" stroke="#7432CC" stroke-width="2.2" fill="none"/>
    <path class="pop" d="M28 10l2.8 7.2L38 20l-7.2 2.8L28 30l-2.8-7.2L18 20l7.2-2.8Z" fill="#CC2268"/>
  </svg>
  <svg x="944" y="0" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMaxYMin meet">
    <path d="M52 16H40M40 4v12" stroke="#7432CC" stroke-width="2.2" fill="none"/>
    <path class="pop" d="M28 10l2.8 7.2L38 20l-7.2 2.8L28 30l-2.8-7.2L18 20l7.2-2.8Z" fill="#7432CC"/>
  </svg>
  <svg x="0" y="944" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMinYMax meet">
    <path d="M4 40h12M16 52V40" stroke="#CC2268" stroke-width="2.2" fill="none"/>
  </svg>
  <svg x="944" y="944" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMaxYMax meet">
    <path d="M52 40H40M40 52V40" stroke="#CC2268" stroke-width="2.2" fill="none"/>
  </svg>
</svg>
"""
    (ASSETS_DIR / "manga-a-column.svg").write_text(svg_a, encoding="utf-8")
    (ASSETS_DIR / "manga-b-column.svg").write_text(svg_b, encoding="utf-8")
    (ASSETS_DIR / "manga-c-column.svg").write_text(svg_c, encoding="utf-8")
    print("\nSaved animated chatColumn SVGs (manga-a/b/c-column.svg).")


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    full = np.array(Image.open(SRC_PATH).convert("RGB"), dtype=np.uint8)
    sh, sw = full.shape[:2]
    portrait = full[0:int(sh * 0.405), :]
    eyes = full[int(sh * 0.085):int(sh * 0.228), int(sw * 0.28):int(sw * 0.82)]
    bow = full[int(sh * 0.00):int(sh * 0.145), int(sw * 0.36):int(sw * 0.72)]
    brooch = full[int(sh * 0.20):int(sh * 0.39), int(sw * 0.28):int(sw * 0.72)]

    build_direction_a(portrait, eyes, bow, brooch)
    build_direction_b(portrait, eyes, bow, brooch)
    build_direction_c(portrait, eyes, bow, brooch)
    write_column_svgs()


if __name__ == "__main__":
    main()

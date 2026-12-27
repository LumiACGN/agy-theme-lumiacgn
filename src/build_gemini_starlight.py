#!/usr/bin/env python3
"""
Build ultra-vibrant native 4K (3840x2160) Starry Gemini Constellation Anime Bishoujo
wallpapers & animated vector chatColumn SVGs for LumiACGN Themes.
(Zero Nano Banana quota — pure high-res cutout + procedural prismatic cosmos + constellation art.)

Usage:
  python src/build_gemini_starlight.py --stage qa-cutout
  python src/build_gemini_starlight.py --stage build
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import List, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from common.manga_fx import FONT_CN_BOLD, FONT_JP_BOLD, FONT_MONO_B, apply_vertical_fade

ROOT = Path(r"d:\GitHub\AntigravityTheme")
SRC_PATH = Path(r"C:\Users\admin\.gemini\antigravity\brain\8e3a7561-1f32-4c2a-8eff-c314166ead31\.user_uploaded\media_1798283451869_9d988309.jpg")
ASSETS_DIR = ROOT / "plugins" / "lumiacgn-themes" / "assets" / "gemini"
PREVIEW_DIR = ROOT / "docs" / "previews"
QA_DIR = ROOT / "qa_previews"

W, H = 3840, 2160
MAX_BYTES = 3_900_000

# Gemini signature prismatic palette
PERI = (111, 140, 255)      # #6F8CFF periwinkle hair
ORCHID = (214, 107, 255)    # #D66BFF orchid-lavender hair tips
CYAN = (56, 232, 255)       # #38E8FF prism cyan star
PINK = (255, 77, 158)       # #FF4D9E rose-pink heterochromia eye
GOLD = (255, 209, 92)       # #FFD15C amber-gold heterochromia eye


# ---------------------------------------------------------------------------
# Step 1A: Ultra-Clean Cutout with Enclosed Hair-Pocket Removal & Un-Matting
# ---------------------------------------------------------------------------

def extract_gemini_cutout(rgb: np.ndarray, pad: int = 20) -> Tuple[np.ndarray, Tuple[int, int, int, int]]:
    """
    Extract Gemini cleanly from solid #FFFFFF studio background while keeping her
    white ruffled skirt, white sleeves, white slouch socks, and eye speculars opaque.
    Applies aggressive un-matting + inward color bleed so ZERO white halo appears
    even on deep #0C0B1C cosmic sky!
    """
    h, w = rgb.shape[:2]
    rgb_f = rgb.astype(np.float32)
    min_c = rgb_f.min(axis=2)
    max_c = rgb_f.max(axis=2)
    chroma = max_c - min_c
    luma = 0.2126 * rgb_f[..., 0] + 0.7152 * rgb_f[..., 1] + 0.0722 * rgb_f[..., 2]

    # 1. Border-seeded flood-fill for outer background
    cand_outer = ((min_c >= 242) & (chroma <= 10)) | ((luma >= 238) & (chroma <= 5))
    _, labels = cv2.connectedComponents(cand_outer.astype(np.uint8), connectivity=4)
    border_labels = set()
    border_labels.update(np.unique(labels[0, :]).tolist())
    border_labels.update(np.unique(labels[-1, :]).tolist())
    border_labels.update(np.unique(labels[:, 0]).tolist())
    border_labels.update(np.unique(labels[:, -1]).tolist())
    border_labels.discard(0)
    bg_mask = np.isin(labels, list(border_labels))

    # 2. Remove enclosed pure-#FFFFFF pockets between wavy hair strands, arms & legs
    # Only touch strictly pure white/near-white pixels (min_c >= 246, chroma <= 5)
    # and PROTECT interior white clothing zones (ruffled skirt, sleeves, slouch socks, face/eyes)
    inner_pure = ((min_c >= 246) & (chroma <= 5)) & (~bg_mask)
    n_in, lab_in, stats_in, _ = cv2.connectedComponentsWithStats(inner_pure.astype(np.uint8), connectivity=4)
    k_ring = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    for idx in range(1, n_in):
        area = stats_in[idx, cv2.CC_STAT_AREA]
        if area < 40:
            continue
        bx = stats_in[idx, cv2.CC_STAT_LEFT]
        by = stats_in[idx, cv2.CC_STAT_TOP]
        bw = stats_in[idx, cv2.CC_STAT_WIDTH]
        bh = stats_in[idx, cv2.CC_STAT_HEIGHT]
        cx = (bx + bw * 0.5) / w
        cy = (by + bh * 0.5) / h

        # Never punch holes inside her face/eyes, chest/ruffled skirt, or slouch socks
        if (0.36 <= cx <= 0.64) and (0.12 <= cy <= 0.28):
            continue  # face / eyes / speculars
        if (0.70 <= cx <= 0.84) and (0.13 <= cy <= 0.23):
            continue  # floating right iridescent star facet highlight
        if (0.28 <= cx <= 0.68) and (0.32 <= cy <= 0.49):
            continue  # white ruffled skirt/sleeves
        if (0.30 <= cx <= 0.68) and (0.72 <= cy <= 0.88):
            continue  # white slouch socks

        # Check enclosing neighbor color: hair pockets are bordered by blue/violet hair (B > R*0.95 or high sat)
        # Background pockets between dark navy ribbons or pink skin legs also have strong chromatic borders
        rx0, ry0 = max(0, bx - 6), max(0, by - 6)
        rx1, ry1 = min(w, bx + bw + 6), min(h, by + bh + 6)
        comp_roi = (lab_in[ry0:ry1, rx0:rx1] == idx).astype(np.uint8)
        ring_roi = (cv2.dilate(comp_roi, k_ring) > 0) & (comp_roi == 0)
        if np.count_nonzero(ring_roi) < 15:
            continue
        ring_rgb = rgb_f[ry0:ry1, rx0:rx1][ring_roi]
        non_w = ring_rgb.min(axis=1) < 238
        if np.count_nonzero(non_w) < 8:
            continue
        mean_sat = float((ring_rgb[non_w].max(axis=1) - ring_rgb[non_w].min(axis=1)).mean())
        mean_luma = float(ring_rgb[non_w].mean())
        # White garments have cool pale-gray shading (sat < 26, luma > 180)
        # Real background pockets between hair/skin/ribbons have vivid borders (sat >= 26) or dark navy borders (luma < 165)
        if mean_sat >= 16.0 or mean_luma < 185.0:
            bg_mask[lab_in == idx] = True

    fg_mask = (~bg_mask).astype(np.uint8)
    # Remove any tiny stray dust specks (< 150 px) outside main body
    n_fg, lab_fg, stats_fg, _ = cv2.connectedComponentsWithStats(fg_mask, connectivity=8)
    clean_fg = np.zeros_like(fg_mask)
    for idx in range(1, n_fg):
        if stats_fg[idx, cv2.CC_STAT_AREA] >= 150:
            clean_fg[lab_fg == idx] = 1
    fg_mask = clean_fg

    # Smooth distance-transform alpha tightened by ~0.55 px to erase white JPEG edge halo
    dist_in = cv2.distanceTransform(fg_mask, cv2.DIST_L2, 3)
    alpha = np.clip((dist_in - 0.55) / 1.55, 0.0, 1.0)

    # Extra halo clean on very neutral bright 2-px boundary pixels
    edge_zone = (fg_mask > 0) & (dist_in <= 2.6)
    white_prox = np.clip((255.0 - luma) / 52.0, 0.0, 1.0)
    alpha = np.where(edge_zone & (chroma < 20) & (luma > 228), alpha * white_prox, alpha)

    # Inward RGB color decontamination: replace bright edge pixels with opaque neighbor color
    opaque = (fg_mask > 0) & (dist_in > 2.4)
    weight = opaque.astype(np.float32)
    num = np.stack([cv2.GaussianBlur(rgb_f[..., c] * weight, (9, 9), 2.1) for c in range(3)], axis=2)
    den = cv2.GaussianBlur(weight, (9, 9), 2.1)[..., None] + 1e-5
    bled = num / den

    ring = (fg_mask > 0) & (dist_in <= 2.8)
    bw = np.clip((2.8 - dist_in) / 2.8, 0.0, 1.0)[..., None]
    out_rgb = np.where(ring[..., None], rgb_f * (1.0 - bw * 0.85) + bled * (bw * 0.85), rgb_f)

    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(np.round(out_rgb), 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(np.round(alpha * 255.0), 0, 255).astype(np.uint8)

    ys, xs = np.where(rgba[..., 3] > 20)
    x0 = max(0, int(xs.min()) - pad)
    y0 = max(0, int(ys.min()) - pad)
    x1 = min(w, int(xs.max()) + 1 + pad)
    y1 = min(h, int(ys.max()) + 1 + pad)
    return rgba[y0:y1, x0:x1].copy(), (x0, y0, x1, y1)


# ---------------------------------------------------------------------------
# Prismatic Starry Sky, Nebula & Gemini Constellation Generators
# ---------------------------------------------------------------------------

def build_prismatic_sky(is_dark: bool) -> np.ndarray:
    """Native 4K dazzling multi-hue aurora/nebula starry sky (Gemini signature colors)."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    xn = xx / W
    yn = yy / H

    if is_dark:
        base = np.zeros((H, W, 3), dtype=np.float32)
        base[..., 0], base[..., 1], base[..., 2] = (12.0, 11.0, 28.0)  # #0C0B1C
        # Layered glowing cosmic nebula clouds (richer in outer margins, gentler in center reading column)
        nebulae = [
            (0.10, 0.14, 0.36, 0.42, (98, 92, 255), 0.56),   # top-left electric periwinkle
            (0.20, 0.72, 0.32, 0.44, (214, 88, 255), 0.46),  # left-mid neon orchid
            (0.88, 0.16, 0.36, 0.40, (56, 224, 255), 0.46),  # top-right prism cyan
            (0.82, 0.62, 0.34, 0.46, (255, 77, 158), 0.44),  # right-mid heterochromia rose-pink
            (0.92, 0.86, 0.28, 0.32, (255, 200, 82), 0.38),  # bottom-right amber-gold glow
            (0.50, 0.24, 0.42, 0.30, (142, 108, 255), 0.32), # subtle upper-center aura
        ]
        # Diagonal aurora ribbon sweeping gracefully across top-left -> bottom-right
        ribbon = np.exp(-((yn - (0.15 + 0.58 * xn + 0.08 * np.sin(xn * 5.2))) / 0.16) ** 2)
        r_col = np.zeros((H, W, 3), dtype=np.float32)
        r_col[..., 0] = 60 + 185 * xn
        r_col[..., 1] = 200 - 90 * np.abs(xn - 0.35)
        r_col[..., 2] = 255 - 50 * xn
        base += r_col * (ribbon[..., None] * 0.14)
    else:
        base = np.zeros((H, W, 3), dtype=np.float32)
        base[..., 0], base[..., 1], base[..., 2] = (247.0, 245.0, 255.0)  # #F7F5FF
        nebulae = [
            (0.08, 0.14, 0.38, 0.44, (132, 152, 255), 0.38),  # periwinkle prism
            (0.18, 0.78, 0.34, 0.42, (226, 138, 255), 0.36),  # orchid aurora
            (0.90, 0.14, 0.38, 0.42, (98, 232, 255), 0.38),   # cyan prism
            (0.84, 0.62, 0.36, 0.46, (255, 132, 192), 0.36),  # rose-pink aurora
            (0.93, 0.88, 0.30, 0.34, (255, 222, 128), 0.38),  # honey-gold glow
            (0.50, 0.22, 0.44, 0.30, (176, 158, 255), 0.26),  # gentle halo behind Home hero
        ]
        ribbon = np.exp(-((yn - (0.14 + 0.60 * xn + 0.08 * np.sin(xn * 5.2))) / 0.18) ** 2)
        r_col = np.zeros((H, W, 3), dtype=np.float32)
        r_col[..., 0] = 152 + 95 * xn
        r_col[..., 1] = 225 - 65 * np.abs(xn - 0.35)
        r_col[..., 2] = 255
        base = base * (1.0 - ribbon[..., None] * 0.18) + r_col * (ribbon[..., None] * 0.18)

    for gx, gy, rx, ry, col, s in nebulae:
        d2 = ((xn - gx) / rx) ** 2 + ((yn - gy) / ry) ** 2
        w = np.exp(-d2 * 1.45) * s
        cc = np.array(col, dtype=np.float32)[None, None, :]
        if is_dark:
            base += cc * w[..., None]
        else:
            base = base * (1.0 - w[..., None]) + cc * w[..., None]

    # Sprinkle crisp micro-starfield across sky
    rng = np.random.default_rng(2026)
    img = Image.fromarray(np.clip(np.round(base), 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    star_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(star_layer)
    colors_dark = [(255, 255, 255), (126, 238, 255), (255, 168, 212), (255, 226, 132), (186, 178, 255)]
    colors_light = [(88, 72, 208), (22, 168, 212), (214, 48, 128), (224, 152, 28), (138, 86, 232)]
    pal = colors_dark if is_dark else colors_light
    n_stars = 950 if is_dark else 520
    for _ in range(n_stars):
        sx = int(rng.uniform(0, W))
        sy = int(rng.uniform(0, H))
        r = float(rng.choice([1.2, 1.8, 2.5, 3.6, 4.8], p=[0.42, 0.30, 0.16, 0.08, 0.04]))
        col = pal[int(rng.integers(0, len(pal)))]
        alpha = int(rng.uniform(110, 250) if is_dark else rng.uniform(60, 155))
        sd.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(*col, alpha))
    img.alpha_composite(star_layer)
    return np.array(img.convert("RGB"), dtype=np.uint8)


def draw_prism_star4(
    canvas: Image.Image,
    cx: float,
    cy: float,
    ro: float,
    ri: float,
    c_core: Tuple[int, int, int],
    c_rim: Tuple[int, int, int],
    rot_deg: float = 0.0,
    glow: bool = True,
    alpha: int = 245,
) -> None:
    pad = int(ro * 1.9) + 12
    sz = pad * 2
    layer = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rad = math.radians(rot_deg)
    pts = []
    for k in range(8):
        a = rad + k * math.pi / 4.0
        r = ro if k % 2 == 0 else ri
        pts.append((pad + math.cos(a) * r, pad + math.sin(a) * r))
    if glow:
        gl = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl)
        gd.polygon(pts, fill=(*c_rim, int(alpha * 0.72)))
        gl = gl.filter(ImageFilter.GaussianBlur(radius=max(3.0, ro * 0.24)))
        layer.alpha_composite(gl)
    d = ImageDraw.Draw(layer)
    d.polygon(pts, fill=(*c_rim, alpha))
    # Bright inner facet
    pts_in = []
    for k in range(8):
        a = rad + k * math.pi / 4.0
        r = (ro if k % 2 == 0 else ri) * 0.68
        pts_in.append((pad + math.cos(a) * r, pad + math.sin(a) * r))
    d.polygon(pts_in, fill=(*c_core, alpha))
    canvas.alpha_composite(layer, (int(cx) - pad, int(cy) - pad))


def draw_gemini_constellation(
    canvas: Image.Image,
    box: Tuple[int, int, int, int],
    is_dark: bool,
    with_labels: bool = True,
) -> None:
    """Plot authentic Gemini (双子座) constellation star map: Castor (α) & Pollux (β) twins."""
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    nodes = {
        "castor": (0.28, 0.14),   # α Gem - Rose Pink twin!
        "pollux": (0.72, 0.17),   # β Gem - Amber Gold twin!
        "tau":    (0.42, 0.26),
        "mebsuta":(0.24, 0.36),
        "tejat":  (0.14, 0.56),
        "propush":(0.10, 0.76),
        "kappa":  (0.84, 0.30),
        "wasat":  (0.58, 0.46),
        "mekbuda":(0.74, 0.44),
        "alhena": (0.48, 0.78),
        "alzirr": (0.86, 0.70),
    }
    edges = [
        ("castor", "pollux"),
        ("castor", "tau"),
        ("tau", "mebsuta"),
        ("mebsuta", "tejat"),
        ("tejat", "propush"),
        ("tau", "wasat"),
        ("pollux", "kappa"),
        ("pollux", "mekbuda"),
        ("wasat", "mekbuda"),
        ("wasat", "alhena"),
        ("mekbuda", "alzirr"),
    ]
    line_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(line_layer)
    line_col = (146, 224, 255, 195) if is_dark else (86, 72, 204, 155)
    glow_col = (128, 176, 255, 120) if is_dark else (142, 112, 240, 80)

    def px(key: str) -> Tuple[float, float]:
        nx, ny = nodes[key]
        return (x0 + nx * bw, y0 + ny * bh)

    for a, b in edges:
        ld.line([px(a), px(b)], fill=glow_col, width=9)
    line_layer = line_layer.filter(ImageFilter.GaussianBlur(radius=4.0))
    ld2 = ImageDraw.Draw(line_layer)
    for a, b in edges:
        ld2.line([px(a), px(b)], fill=line_col, width=3)
    canvas.alpha_composite(line_layer)

    # Radiant star nodes (Castor = Rose-Pink, Pollux = Amber-Gold!)
    for name in nodes:
        sx, sy = px(name)
        if name == "castor":
            draw_prism_star4(canvas, sx, sy, 34, 9, (255, 255, 255), PINK, rot_deg=0, glow=True)
        elif name == "pollux":
            draw_prism_star4(canvas, sx, sy, 38, 10, (255, 255, 255), GOLD, rot_deg=12, glow=True)
        elif name in ("alhena", "mebsuta", "wasat", "mekbuda"):
            draw_prism_star4(canvas, sx, sy, 22, 6, (255, 255, 255), CYAN if is_dark else (62, 102, 224), rot_deg=6, glow=True)
        else:
            draw_prism_star4(canvas, sx, sy, 15, 4.5, (255, 255, 255), ORCHID if is_dark else (138, 62, 212), rot_deg=0, glow=True)

    if with_labels:
        td = ImageDraw.Draw(canvas)
        lbl_col = (255, 240, 248) if is_dark else (48, 36, 98)
        cx, cy = px("castor")
        qx, qy = px("pollux")
        td.text((cx - 56, cy - 62), "α CASTOR", font=FONT_MONO_B(24), fill=PINK if is_dark else (188, 28, 96))
        td.text((qx - 54, qy - 64), "β POLLUX", font=FONT_MONO_B(24), fill=GOLD if is_dark else (172, 104, 0))
        # Crisp vector Gemini glyph ♊ + label (avoids missing Unicode glyph boxes!)
        gx, gy = x0 + int(bw * 0.25), y1 - 30
        td.arc([gx - 18, gy - 32, gx + 18, gy - 8], 15, 165, fill=lbl_col, width=4)
        td.arc([gx - 18, gy + 8, gx + 18, gy + 32], 195, 345, fill=lbl_col, width=4)
        td.line([(gx - 7, gy - 11), (gx - 7, gy + 11)], fill=lbl_col, width=4)
        td.line([(gx + 7, gy - 11), (gx + 7, gy + 11)], fill=lbl_col, width=4)
        td.text((gx + 28, gy - 18), "GEMINI", font=FONT_JP_BOLD(30), fill=lbl_col)


def draw_astrolabe_ring(
    canvas: Image.Image,
    cx: int,
    cy: int,
    radius: int,
    is_dark: bool,
    c1: Tuple[int, int, int] = CYAN,
    c2: Tuple[int, int, int] = PINK,
    c3: Tuple[int, int, int] = GOLD,
) -> None:
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    a_main = 155 if is_dark else 118
    for frac, col, w in [(1.00, c1, 4), (0.93, c2, 3), (0.82, c3, 2), (0.64, ORCHID, 2)]:
        r = radius * frac
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*col, a_main), width=w)
    # 12 zodiac tick marks & diamond star nodes
    for k in range(24):
        ang = k * math.pi / 12.0
        r0 = radius * (0.93 if k % 2 == 0 else 0.96)
        r1 = radius * 1.00
        d.line([(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0), (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)], fill=(*c1, a_main), width=3)
    # Twin intersecting squares (symbolic duality of Gemini)
    for off, col in [(0.0, c2), (math.pi / 4.0, c3)]:
        pts = [(cx + math.cos(off + k * math.pi / 2.0) * radius * 0.82, cy + math.sin(off + k * math.pi / 2.0) * radius * 0.82) for k in range(4)]
        d.polygon(pts, outline=(*col, int(a_main * 0.85)), width=2)
    canvas.alpha_composite(layer)


def draw_shooting_star(canvas: Image.Image, p0: Tuple[int, int], p1: Tuple[int, int], col: Tuple[int, int, int], width: int = 6) -> None:
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    steps = 28
    for i in range(steps):
        t0, t1 = i / steps, (i + 1) / steps
        x_a = p0[0] + (p1[0] - p0[0]) * t0
        y_a = p0[1] + (p1[1] - p0[1]) * t0
        x_b = p0[0] + (p1[0] - p0[0]) * t1
        y_b = p0[1] + (p1[1] - p0[1]) * t1
        a = int(220 * (t1 ** 1.8))
        d.line([(x_a, y_a), (x_b, y_b)], fill=(*col, a), width=max(1, round(width * t1)))
    canvas.alpha_composite(layer)
    draw_prism_star4(canvas, p1[0], p1[1], 24, 6, (255, 255, 255), col, rot_deg=18, glow=True)


def paste_prism_card(
    canvas: Image.Image,
    raw_src: np.ndarray,
    box: Tuple[int, int, int, int],
    is_dark: bool,
    border_c1: Tuple[int, int, int] = CYAN,
    border_c2: Tuple[int, int, int] = PINK,
    caption: str = "",
    bias_y: float = 0.5,
) -> None:
    """Glassy prismatic showcase card with cosmic gradient backdrop (RGBA-aware!), rounded frame & CJK-safe badge."""
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    sh, sw = raw_src.shape[:2]
    scale = max(bw / sw, bh / sh)
    nw, nh = max(bw, round(sw * scale)), max(bh, round(sh * scale))
    cx = (nw - bw) // 2
    cy = int((nh - bh) * bias_y)

    # Rich iridescent card background behind transparent RGBA crops
    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
    t = np.clip((xx / max(1, bw)) * 0.6 + (yy / max(1, bh)) * 0.4, 0.0, 1.0)[..., None]
    if is_dark:
        c_a = np.array([34.0, 26.0, 78.0], dtype=np.float32)
        c_b = np.array([84.0, 32.0, 102.0], dtype=np.float32)
    else:
        c_a = np.array([228.0, 234.0, 255.0], dtype=np.float32)
        c_b = np.array([255.0, 224.0, 240.0], dtype=np.float32)
    card_bg = c_a * (1.0 - t) + c_b * t

    if raw_src.shape[2] == 4:
        up = cv2.resize(raw_src, (nw, nh), interpolation=cv2.INTER_LANCZOS4)[cy:cy + bh, cx:cx + bw].astype(np.float32)
        a = up[..., 3:4] / 255.0
        comp = np.clip(np.round(card_bg * (1.0 - a) + up[..., :3] * a), 0, 255).astype(np.uint8)
    else:
        up = cv2.resize(raw_src, (nw, nh), interpolation=cv2.INTER_LANCZOS4)[cy:cy + bh, cx:cx + bw]
        comp = up
    crop = Image.fromarray(comp, "RGB").convert("RGBA")

    # Rounded mask
    rad = 28
    mask = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, bw, bh], radius=rad, fill=255)

    # Outer glowing shadow
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle([x0 - 6, y0 - 6, x1 + 6, y1 + 6], radius=rad + 4, fill=(*border_c1, 105 if is_dark else 75))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=16))
    canvas.alpha_composite(glow)

    canvas.paste(crop, (x0, y0), mask)

    # Gradient-like dual holographic frame
    fd = ImageDraw.Draw(canvas)
    fd.rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=(*border_c1, 235), width=6)
    fd.rounded_rectangle([x0 + 5, y0 + 5, x1 - 5, y1 - 5], radius=max(8, rad - 4), outline=(*border_c2, 185), width=2)
    if caption:
        fnt = FONT_CN_BOLD(20)
        bbox_t = fd.textbbox((0, 0), caption, font=fnt)
        tw = (bbox_t[2] - bbox_t[0]) + 34
        bx0, by0 = x0 + 18, y1 - 54
        bg_pill = (14, 12, 34, 218) if is_dark else (255, 255, 255, 232)
        fg_pill = (242, 238, 255) if is_dark else (38, 28, 88)
        fd.rounded_rectangle([bx0, by0, bx0 + tw, by0 + 38], radius=19, fill=bg_pill, outline=(*border_c2, 215), width=2)
        fd.text((bx0 + 17, by0 + 5), caption, font=fnt, fill=fg_pill)


def paste_hero_with_aura(
    canvas: Image.Image,
    hero_rgba: np.ndarray,
    center_x: int,
    top_y: int,
    target_h: int,
    is_dark: bool,
) -> None:
    """Paste full-sharpness Gemini cutout with dual heterochromia aura (rose-pink left / amber-gold right)."""
    sh, sw = hero_rgba.shape[:2]
    scale = target_h / float(sh)
    tw = round(sw * scale)

    # Premultiplied LANCZOS4 resize for zero fringe
    sf = hero_rgba.astype(np.float32)
    sa = sf[..., 3:4] / 255.0
    pre = np.concatenate([sf[..., :3] * sa, sf[..., 3:4]], axis=2)
    res = cv2.resize(pre, (tw, target_h), interpolation=cv2.INTER_LANCZOS4)
    wa = np.clip(res[..., 3:4], 0.0, 255.0)
    safe_a = np.where(wa > 1.0, wa / 255.0, 1.0)
    rgb = np.clip(np.round(np.where(wa > 1.0, res[..., :3] / safe_a, 0.0)), 0, 255).astype(np.uint8)
    hero_im = Image.fromarray(np.concatenate([rgb, np.round(wa).astype(np.uint8)], axis=2), "RGBA")

    x0 = center_x - tw // 2
    y0 = top_y

    # Dual-color heterochromia back-glow
    pad = 80
    glow_im = Image.new("RGBA", (tw + pad * 2, target_h + pad * 2), (0, 0, 0, 0))
    am = np.array(hero_im.split()[3], dtype=np.float32) / 255.0
    gx = np.linspace(0.0, 1.0, tw, dtype=np.float32)[None, :]
    # Pink left -> Cyan/Orchid center -> Gold right
    g_rgb = np.zeros((target_h, tw, 3), dtype=np.float32)
    g_rgb[..., 0] = PINK[0] * (1 - gx) + GOLD[0] * gx
    g_rgb[..., 1] = PINK[1] * (1 - gx) + GOLD[1] * gx
    g_rgb[..., 2] = PINK[2] * (1 - gx) + GOLD[2] * gx
    g_rgba = np.zeros((target_h, tw, 4), dtype=np.uint8)
    g_rgba[..., :3] = np.clip(np.round(g_rgb), 0, 255).astype(np.uint8)
    g_rgba[..., 3] = np.clip(np.round(am * (195 if is_dark else 135)), 0, 255).astype(np.uint8)
    glow_im.paste(Image.fromarray(g_rgba, "RGBA"), (pad, pad))
    glow_im = glow_im.filter(ImageFilter.GaussianBlur(radius=32))
    canvas.alpha_composite(glow_im, (x0 - pad, y0 - pad))
    canvas.alpha_composite(hero_im, (x0, y0))


def save_4k_webp(img: Image.Image, out_path: Path, preview_path: Path) -> int:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    preview_path.parent.mkdir(parents=True, exist_ok=True)
    rgb = img.convert("RGB")
    rgb.resize((1280, 720), Image.LANCZOS).save(preview_path)
    for q in (94, 92, 89, 85, 80):
        rgb.save(out_path, format="WEBP", quality=q, method=6)
        sz = out_path.stat().st_size
        print(f"  Saved {out_path.name} (q={q}, 3840x2160): {sz:,} bytes ({sz/1024/1024:.2f} MiB)")
        if sz <= MAX_BYTES:
            return sz
    raise RuntimeError(f"{out_path.name} exceeded {MAX_BYTES} bytes even at q=80!")


# ---------------------------------------------------------------------------
# Build Both Suites (Dark Nebula & Light Aurora Prism)
# ---------------------------------------------------------------------------

def build_suite(
    variant: str,
    is_dark: bool,
    bg_hex_rgb: Tuple[int, int, int],
    full_rgba: np.ndarray,
    bust_rgba: np.ndarray,
    eyes_crop: np.ndarray,
    ears_crop: np.ndarray,
) -> None:
    print(f"\n=== Building Gemini {variant.upper()} ({'Dark' if is_dark else 'Light'} 4K) ===")
    sky = build_prismatic_sky(is_dark)

    # --- HOME 4K ---
    home = Image.fromarray(sky, "RGB").convert("RGBA")
    draw_astrolabe_ring(home, W // 2, 490, 560, is_dark)
    draw_shooting_star(home, (320, 120), (1180, 410), CYAN, width=7)
    draw_shooting_star(home, (3560, 180), (2680, 480), GOLD, width=7)

    # Flanking Gemini Constellation + Prismatic Feature Cards
    draw_gemini_constellation(home, (120, 78, 940, 820), is_dark, with_labels=True)
    paste_prism_card(home, eyes_crop, (112, 864, 930, 1246), is_dark, PINK, GOLD, "HETEROCHROMIA · 异瞳", bias_y=0.5)

    draw_astrolabe_ring(home, 3330, 520, 380, is_dark, c1=ORCHID, c2=GOLD, c3=CYAN)
    paste_prism_card(home, ears_crop, (2920, 130, 3728, 690), is_dark, CYAN, ORCHID, "STARLIGHT NEKO · 星猫", bias_y=0.35)
    paste_prism_card(home, eyes_crop, (2900, 742, 3728, 1110), is_dark, GOLD, PINK, "CASTOR × POLLUX", bias_y=0.5)

    # Floating holographic 4-pointed stars framing Home centerpiece
    for (sx, sy, ro, cc, cr, rot) in [
        (1340, 220, 46, (255, 255, 255), PINK, 8),
        (2520, 210, 52, (255, 255, 255), GOLD, -10),
        (1240, 620, 36, (255, 255, 255), CYAN, 14),
        (2600, 610, 38, (255, 255, 255), ORCHID, -6),
        (3340, 1280, 64, (255, 255, 255), CYAN, 10),
        (3540, 1390, 34, (255, 255, 255), GOLD, -16),
        (3120, 1360, 28, (255, 255, 255), PINK, 22),
        (1060, 1120, 30, (255, 255, 255), GOLD, 12),
    ]:
        draw_prism_star4(home, sx, sy, ro, ro * 0.27, cc, cr, rot_deg=rot, glow=True)

    # Centered Gemini waist-up hero (y = 5.5%–39.5%, safely above 41%–46% greeting pill!)
    paste_hero_with_aura(home, bust_rgba, W // 2, int(H * 0.055), int(H * 0.340), is_dark)

    home_final = apply_vertical_fade(home, bg_hex_rgb, y_start=0.66, y_end=0.84)
    if variant == "nebula":
        home_final.crop((1240, 80, 2600, 920)).save(QA_DIR / "gemini_4k_crop.png")
    save_4k_webp(home_final, ASSETS_DIR / f"{variant}-home.webp", PREVIEW_DIR / f"gemini-{variant}-home.png")

    # --- CHAT 4K (object-cover safe, ultra-clean center reading zone 26%–74%) ---
    chat_sky = build_prismatic_sky(is_dark).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    xn = xx / W
    # Gently calm the center reading column (x = 26%..74%) so prose & code pop cleanly!
    center_calm = np.clip(1.0 - np.abs(xn - 0.50) / 0.28, 0.0, 1.0)
    center_calm = center_calm * center_calm * (3.0 - 2.0 * center_calm)
    solid = np.array(bg_hex_rgb, dtype=np.float32)[None, None, :]
    chat_arr = chat_sky * (1.0 - center_calm[..., None] * (0.76 if is_dark else 0.78)) + solid * (center_calm[..., None] * (0.76 if is_dark else 0.78))
    chat = Image.fromarray(np.clip(np.round(chat_arr), 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # Left outer strip (x = 172..888, completely safe under object-cover!)
    draw_gemini_constellation(chat, (172, 90, 888, 760), is_dark, with_labels=True)
    paste_prism_card(chat, eyes_crop, (172, 820, 888, 1140), is_dark, PINK, GOLD, "HETEROCHROMIA · 异瞳", bias_y=0.5)
    paste_prism_card(chat, ears_crop, (172, 1190, 888, 1690), is_dark, CYAN, ORCHID, "GEMINI · 星夜双子", bias_y=0.35)
    draw_prism_star4(chat, 320, 1840, 40, 11, (255, 255, 255), PINK, rot_deg=12, glow=True)
    draw_prism_star4(chat, 720, 1860, 46, 12, (255, 255, 255), GOLD, rot_deg=-8, glow=True)

    # Right outer showcase: tall FULL-BODY transparent Gemini (y = 14%–84%, cleanly above composer y=85%!)
    draw_astrolabe_ring(chat, 3260, 960, 440, is_dark, c1=CYAN, c2=PINK, c3=GOLD)
    draw_shooting_star(chat, (2920, 140), (3580, 390), CYAN, width=6)
    paste_hero_with_aura(chat, full_rgba, 3260, int(H * 0.135), int(H * 0.705), is_dark)

    for (sx, sy, ro, cr, rot) in [
        (2940, 460, 36, PINK, 10),
        (3590, 620, 44, GOLD, -14),
        (2910, 1220, 32, CYAN, 18),
        (3600, 1540, 38, ORCHID, -8),
    ]:
        draw_prism_star4(chat, sx, sy, ro, ro * 0.27, (255, 255, 255), cr, rot_deg=rot, glow=True)

    save_4k_webp(chat, ASSETS_DIR / f"{variant}-chat.webp", PREVIEW_DIR / f"gemini-{variant}-chat.png")


def write_column_svgs() -> None:
    """Animated infinite-4K iridescent chatColumn SVGs with twinkling 4-pt Gemini stars & orbiting twin rings."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    nebula_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" preserveAspectRatio="none">
  <defs>
    <linearGradient id="gemNebulaL" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#38E8FF"/>
      <stop offset="35%" stop-color="#6F8CFF"/>
      <stop offset="70%" stop-color="#D66BFF"/>
      <stop offset="100%" stop-color="#FF4D9E"/>
    </linearGradient>
    <linearGradient id="gemNebulaR" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFD15C"/>
      <stop offset="40%" stop-color="#FF4D9E"/>
      <stop offset="75%" stop-color="#6F8CFF"/>
      <stop offset="100%" stop-color="#38E8FF"/>
    </linearGradient>
  </defs>
  <style>
    @keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
    @keyframes twinkle { 0%, 100% { opacity: 0.55; } 50% { opacity: 1; } }
    .orbit { transform-origin: 28px 28px; animation: spin 26s linear infinite; }
    .tw { animation: twinkle 3.2s ease-in-out infinite; }
    .tw2 { animation: twinkle 4.1s ease-in-out infinite; }
    @media (prefers-reduced-motion: reduce) { .orbit, .tw, .tw2 { animation: none; } }
  </style>
  <g fill="none" stroke-linecap="round">
    <line x1="6" y1="10" x2="6" y2="990" stroke="url(#gemNebulaL)" stroke-width="2" stroke-opacity="0.72" vector-effect="non-scaling-stroke"/>
    <line x1="14" y1="22" x2="14" y2="978" stroke="#38E8FF" stroke-width="1" stroke-dasharray="8 12" stroke-opacity="0.38" vector-effect="non-scaling-stroke"/>
    <line x1="986" y1="22" x2="986" y2="978" stroke="#FFD15C" stroke-width="1" stroke-dasharray="8 12" stroke-opacity="0.38" vector-effect="non-scaling-stroke"/>
    <line x1="994" y1="10" x2="994" y2="990" stroke="url(#gemNebulaR)" stroke-width="2" stroke-opacity="0.72" vector-effect="non-scaling-stroke"/>
  </g>
  <svg x="0" y="0" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMinYMin meet">
    <g class="orbit" fill="none">
      <circle cx="28" cy="28" r="14" stroke="#FF4D9E" stroke-width="1.1" stroke-dasharray="4 4" stroke-opacity="0.8"/>
      <circle cx="28" cy="14" r="2.2" fill="#FFD15C"/>
    </g>
    <path class="tw" d="M28 17l2.8 8.2L39 28l-8.2 2.8L28 39l-2.8-8.2L17 28l8.2-2.8Z" fill="#38E8FF"/>
  </svg>
  <svg x="944" y="0" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMaxYMin meet">
    <g class="orbit" fill="none">
      <circle cx="28" cy="28" r="14" stroke="#38E8FF" stroke-width="1.1" stroke-dasharray="4 4" stroke-opacity="0.8"/>
      <circle cx="28" cy="14" r="2.2" fill="#FF4D9E"/>
    </g>
    <path class="tw2" d="M28 17l2.8 8.2L39 28l-8.2 2.8L28 39l-2.8-8.2L17 28l8.2-2.8Z" fill="#FFD15C"/>
  </svg>
  <svg x="0" y="944" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMinYMax meet">
    <path class="tw2" d="M18 32l2.2 5.8L26 40l-5.8 2.2L18 48l-2.2-5.8L10 40l5.8-2.2Z" fill="#D66BFF"/>
  </svg>
  <svg x="944" y="944" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMaxYMax meet">
    <path class="tw" d="M38 32l2.2 5.8L46 40l-5.8 2.2L38 48l-2.2-5.8L30 40l5.8-2.2Z" fill="#FF4D9E"/>
  </svg>
</svg>
"""

    prism_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" preserveAspectRatio="none">
  <defs>
    <linearGradient id="gemPrismL" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0E9FC4"/>
      <stop offset="38%" stop-color="#5648CC"/>
      <stop offset="72%" stop-color="#A82CD4"/>
      <stop offset="100%" stop-color="#CC1E6A"/>
    </linearGradient>
    <linearGradient id="gemPrismR" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#C88A00"/>
      <stop offset="40%" stop-color="#CC1E6A"/>
      <stop offset="75%" stop-color="#5648CC"/>
      <stop offset="100%" stop-color="#0E9FC4"/>
    </linearGradient>
  </defs>
  <style>
    @keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
    @keyframes twinkle { 0%, 100% { opacity: 0.50; } 50% { opacity: 0.95; } }
    .orbit { transform-origin: 28px 28px; animation: spin 26s linear infinite; }
    .tw { animation: twinkle 3.2s ease-in-out infinite; }
    .tw2 { animation: twinkle 4.1s ease-in-out infinite; }
    @media (prefers-reduced-motion: reduce) { .orbit, .tw, .tw2 { animation: none; } }
  </style>
  <g fill="none" stroke-linecap="round">
    <line x1="6" y1="10" x2="6" y2="990" stroke="url(#gemPrismL)" stroke-width="2" stroke-opacity="0.65" vector-effect="non-scaling-stroke"/>
    <line x1="14" y1="22" x2="14" y2="978" stroke="#5648CC" stroke-width="1" stroke-dasharray="8 12" stroke-opacity="0.34" vector-effect="non-scaling-stroke"/>
    <line x1="986" y1="22" x2="986" y2="978" stroke="#CC1E6A" stroke-width="1" stroke-dasharray="8 12" stroke-opacity="0.34" vector-effect="non-scaling-stroke"/>
    <line x1="994" y1="10" x2="994" y2="990" stroke="url(#gemPrismR)" stroke-width="2" stroke-opacity="0.65" vector-effect="non-scaling-stroke"/>
  </g>
  <svg x="0" y="0" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMinYMin meet">
    <g class="orbit" fill="none">
      <circle cx="28" cy="28" r="14" stroke="#CC1E6A" stroke-width="1.2" stroke-dasharray="4 4" stroke-opacity="0.72"/>
      <circle cx="28" cy="14" r="2.2" fill="#C88A00"/>
    </g>
    <path class="tw" d="M28 17l2.8 8.2L39 28l-8.2 2.8L28 39l-2.8-8.2L17 28l8.2-2.8Z" fill="#0E9FC4"/>
  </svg>
  <svg x="944" y="0" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMaxYMin meet">
    <g class="orbit" fill="none">
      <circle cx="28" cy="28" r="14" stroke="#0E9FC4" stroke-width="1.2" stroke-dasharray="4 4" stroke-opacity="0.72"/>
      <circle cx="28" cy="14" r="2.2" fill="#CC1E6A"/>
    </g>
    <path class="tw2" d="M28 17l2.8 8.2L39 28l-8.2 2.8L28 39l-2.8-8.2L17 28l8.2-2.8Z" fill="#C88A00"/>
  </svg>
  <svg x="0" y="944" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMinYMax meet">
    <path class="tw2" d="M18 32l2.2 5.8L26 40l-5.8 2.2L18 48l-2.2-5.8L10 40l5.8-2.2Z" fill="#7A3CE0"/>
  </svg>
  <svg x="944" y="944" width="56" height="56" viewBox="0 0 56 56" preserveAspectRatio="xMaxYMax meet">
    <path class="tw" d="M38 32l2.2 5.8L46 40l-5.8 2.2L38 48l-2.2-5.8L30 40l5.8-2.2Z" fill="#CC1E6A"/>
  </svg>
</svg>
"""
    (ASSETS_DIR / "nebula-column.svg").write_text(nebula_svg, encoding="utf-8")
    (ASSETS_DIR / "prism-column.svg").write_text(prism_svg, encoding="utf-8")
    print("\nSaved animated chatColumn SVGs (nebula-column.svg, prism-column.svg).")


def run_qa_cutout() -> None:
    QA_DIR.mkdir(parents=True, exist_ok=True)
    src = np.array(Image.open(SRC_PATH).convert("RGB"), dtype=np.uint8)
    full_rgba, bbox = extract_gemini_cutout(src, pad=20)
    print(f"Gemini full cutout: {full_rgba.shape[1]}x{full_rgba.shape[0]}, bbox={bbox}")
    Image.fromarray(full_rgba, "RGBA").save(QA_DIR / "gemini_cutout_raw.png")

    # Render over deep #0C0B1C cosmic sky with dual pink/gold aura to catch ANY halo or hole
    bg = np.full((full_rgba.shape[0] + 80, full_rgba.shape[1] + 80, 3), (12, 11, 28), dtype=np.uint8)
    canvas = Image.fromarray(bg, "RGB").convert("RGBA")
    paste_hero_with_aura(canvas, full_rgba, canvas.width // 2, 40, full_rgba.shape[0], is_dark=True)
    canvas.convert("RGB").resize((800, round(800 * canvas.height / canvas.width)), Image.LANCZOS).save(QA_DIR / "gemini_cutout_check.png")
    print(f"Saved cutout check: {QA_DIR / 'gemini_cutout_check.png'}")


def run_build() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    full_rgba = np.array(Image.open(QA_DIR / "gemini_cutout_raw.png").convert("RGBA"), dtype=np.uint8)
    fh, fw = full_rgba.shape[:2]
    # Waist-up hero cutout for Home centerpiece with smooth bottom alpha fade into astrolabe!
    bust_rgba = full_rgba[0:int(fh * 0.56), :].copy()
    bh = bust_rgba.shape[0]
    fade_y = np.linspace(0.0, 1.0, bh, dtype=np.float32)[:, None]
    bust_fade = np.clip((1.0 - fade_y) / 0.22, 0.0, 1.0)
    bust_fade = bust_fade * bust_fade * (3.0 - 2.0 * bust_fade)
    bust_rgba[..., 3] = np.round(bust_rgba[..., 3].astype(np.float32) * bust_fade).astype(np.uint8)

    # Feature crops directly from transparent full_rgba cutout so cards glow seamlessly on Dark & Light!
    eyes_crop = full_rgba[int(fh * 0.11):int(fh * 0.25), int(fw * 0.30):int(fw * 0.72)].copy()
    ears_crop = full_rgba[int(fh * 0.00):int(fh * 0.23), int(fw * 0.26):int(fw * 0.74)].copy()

    build_suite("nebula", True, (12, 11, 28), full_rgba, bust_rgba, eyes_crop, ears_crop)
    build_suite("prism", False, (247, 245, 255), full_rgba, bust_rgba, eyes_crop, ears_crop)
    write_column_svgs()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--stage", choices=["qa-cutout", "build", "all"], default="all")
    args = p.parse_args()
    if args.stage == "qa-cutout":
        run_qa_cutout()
    elif args.stage == "build":
        run_build()
    else:
        run_qa_cutout()
        run_build()


if __name__ == "__main__":
    main()

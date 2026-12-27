"""Reusable 4K Japanese manga screentone shaders and vector overlay primitives."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def load_font(candidates, size: int) -> ImageFont.FreeTypeFont:
    for name in candidates:
        p = Path(r"C:\Windows\Fonts") / name
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


FONT_JP_BOLD = lambda s: load_font(["meiryob.ttc", "YuGothB.ttc", "msgothic.ttc"], s)
FONT_JP_SERIF = lambda s: load_font(["NotoSerifJP-VF.ttf", "yumindb.ttf", "meiryob.ttc"], s)
FONT_CN = lambda s: load_font(["msyh.ttc", "simhei.ttf"], s)
FONT_CN_BOLD = lambda s: load_font(["msyhbd.ttc", "msyh.ttc"], s)
FONT_MONO = lambda s: load_font(["consola.ttf", "msgothic.ttc"], s)
FONT_MONO_B = lambda s: load_font(["consolab.ttf", "consola.ttf"], s)


def halftone_pattern(
    h: int,
    w: int,
    gray_01: np.ndarray,
    cell: float = 10.0,
    angle_deg: float = 45.0,
    min_r: float = 0.0,
    max_r: float = 0.56,
) -> np.ndarray:
    """Crisp rotated circular halftone dot mask (1.0 = ink dot, 0.0 = paper)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rad = math.radians(angle_deg)
    c, s = math.cos(rad), math.sin(rad)
    u = (xx * c + yy * s) / cell
    v = (-xx * s + yy * c) / cell
    du = np.abs(u - np.round(u))
    dv = np.abs(v - np.round(v))
    dist = np.sqrt(du * du + dv * dv)

    darkness = np.clip(1.0 - gray_01, 0.0, 1.0)
    dot_r = min_r + (max_r - min_r) * np.sqrt(darkness)
    return np.clip((dot_r - dist) / 0.09 + 0.5, 0.0, 1.0)


def extract_ink_lines(rgb: np.ndarray, block: int = 15, c_val: float = 6.5) -> np.ndarray:
    """Extract crisp Japanese G-pen linework (1.0 = ink, 0.0 = paper)."""
    if block % 2 == 0:
        block += 1
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    smooth = cv2.bilateralFilter(gray, 5, 22, 22)
    adapt = cv2.adaptiveThreshold(smooth, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, block, c_val)
    g1 = cv2.GaussianBlur(gray.astype(np.float32), (0, 0), 0.9)
    g2 = cv2.GaussianBlur(gray.astype(np.float32), (0, 0), 2.5)
    dog = np.clip((g2 - g1 - 5.0) / 13.0, 0.0, 1.0)
    ink = np.maximum((adapt.astype(np.float32) / 255.0) * 0.92, dog)
    ink = np.maximum(ink, np.clip((58.0 - gray.astype(np.float32)) / 26.0, 0.0, 1.0))
    return np.clip(ink, 0.0, 1.0)


def selective_gem_mask(rgb: np.ndarray) -> np.ndarray:
    """Isolate luminous amethyst-violet eyes & ruby-magenta heart jewels/hearts."""
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    ruby = (((h >= 145) | (h <= 8)) & (s >= 95) & (v >= 95)).astype(np.float32)
    amethyst = ((h >= 122) & (h <= 155) & (s >= 65) & (v >= 115)).astype(np.float32)
    mask = np.clip(np.maximum(ruby, amethyst), 0.0, 1.0)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    mask = cv2.GaussianBlur(mask, (5, 5), 1.0)
    vivid = np.clip((s - 72.0) / 50.0, 0.0, 1.0)
    return np.clip(mask * vivid, 0.0, 1.0)


def render_manga_bw_classic(rgb: np.ndarray, dot_cell: float = 8.0, line_block: int = 15, with_spot_heart: bool = True) -> np.ndarray:
    """Classic Japanese B&W shoujo manga manuscript: G-pen ink + 45° halftone + optional ruby heart pop."""
    h, w = rgb.shape[:2]
    paper = np.array([247.0, 245.0, 240.0], dtype=np.float32)
    ink_col = np.array([22.0, 19.0, 26.0], dtype=np.float32)

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    tone = np.clip((gray - 0.14) / 0.72, 0.0, 1.0)
    dots = halftone_pattern(h, w, tone, cell=dot_cell, angle_deg=45.0, max_r=0.55)
    dots = np.where(tone > 0.89, 0.0, dots)
    dots = np.where(tone < 0.19, 1.0, dots)
    lines = extract_ink_lines(rgb, block=line_block, c_val=7.0)
    cov = np.clip(np.maximum(dots * 0.82, lines), 0.0, 1.0)

    out = paper[None, None, :] * (1.0 - cov[..., None]) + ink_col[None, None, :] * cov[..., None]
    if with_spot_heart:
        hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
        ruby = (((hsv[..., 0] >= 152) | (hsv[..., 0] <= 6)) & (hsv[..., 1] >= 115) & (hsv[..., 2] >= 110)).astype(np.float32)
        ruby = cv2.GaussianBlur(ruby, (5, 5), 0.9)
        spot_col = np.array([196.0, 32.0, 92.0], dtype=np.float32)
        out = out * (1.0 - ruby[..., None] * 0.88) + spot_col[None, None, :] * (ruby[..., None] * 0.88)
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def render_manga_dark_gothic(rgb: np.ndarray, dot_cell: float = 8.0, line_block: int = 15) -> np.ndarray:
    """Midnight gothic dark manga: obsidian ink + inverted silver screentone + luminous eye/heart pop."""
    h, w = rgb.shape[:2]
    deep_bg = np.array([17.0, 16.0, 22.0], dtype=np.float32)
    silver_ink = np.array([232.0, 226.0, 240.0], dtype=np.float32)
    lilac_shade = np.array([116.0, 102.0, 138.0], dtype=np.float32)

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    is_orig_bg = rgb.min(axis=2) > 244
    tone = np.clip((gray - 0.16) / 0.74, 0.0, 1.0)
    dots_hi = halftone_pattern(h, w, 1.0 - tone, cell=dot_cell, angle_deg=45.0, max_r=0.52)
    dots_hi = np.where(tone < 0.25, 0.0, dots_hi)
    lines = extract_ink_lines(rgb, block=line_block, c_val=6.5)

    out = deep_bg[None, None, :] * (1.0 - dots_hi[..., None] * 0.72) + silver_ink[None, None, :] * (dots_hi[..., None] * 0.72)
    face_lift = np.clip((tone - 0.58) / 0.35, 0.0, 1.0) * (~is_orig_bg).astype(np.float32)
    out = out * (1.0 - face_lift[..., None] * 0.42) + lilac_shade[None, None, :] * (face_lift[..., None] * 0.18) + silver_ink[None, None, :] * (face_lift[..., None] * 0.28)
    out = out * (1.0 - lines[..., None] * 0.88) + np.array([10.0, 8.0, 14.0])[None, None, :] * (lines[..., None] * 0.88)
    out[is_orig_bg] = deep_bg

    gem = selective_gem_mask(rgb) * (~is_orig_bg).astype(np.float32)
    hsv_p = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv_p[..., 1] = np.clip(hsv_p[..., 1] * 1.28, 0, 255)
    hsv_p[..., 2] = np.clip(hsv_p[..., 2] * 1.12, 0, 255)
    pop_rgb = cv2.cvtColor(hsv_p.astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32)
    out = out * (1.0 - gem[..., None] * 0.94) + pop_rgb * (gem[..., None] * 0.94)
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def render_manga_duotone_pop(rgb: np.ndarray, dot_cell: float = 8.0, line_block: int = 15) -> np.ndarray:
    """Japanese magazine 2-color special issue: deep plum ink + 15° amethyst + 75° magenta halftones."""
    h, w = rgb.shape[:2]
    paper = np.array([249.0, 246.0, 251.0], dtype=np.float32)
    ink_col = np.array([30.0, 23.0, 40.0], dtype=np.float32)
    violet = np.array([122.0, 56.0, 212.0], dtype=np.float32)
    magenta = np.array([209.0, 40.0, 110.0], dtype=np.float32)

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    tone = np.clip((gray - 0.14) / 0.72, 0.0, 1.0)

    cool_mask = np.clip(1.0 - np.abs(hsv[..., 0] - 138.0) / 55.0, 0.0, 1.0)
    v_dots = halftone_pattern(h, w, np.clip(tone + 0.10, 0, 1), cell=dot_cell, angle_deg=15.0, max_r=0.52)
    v_cov = np.where(tone > 0.87, 0.0, v_dots * (0.45 + 0.55 * cool_mask))

    warm_mask = np.clip(1.0 - np.minimum(hsv[..., 0], 180.0 - hsv[..., 0]) / 40.0, 0.0, 1.0) * np.clip(hsv[..., 1] / 120.0, 0.0, 1.0)
    m_dots = halftone_pattern(h, w, np.clip(1.0 - warm_mask * 0.82, 0, 1), cell=dot_cell, angle_deg=75.0, max_r=0.52)
    m_cov = np.where(warm_mask < 0.12, 0.0, m_dots * 0.85)

    out = paper[None, None, :].copy()
    out = out * (1.0 - v_cov[..., None] * 0.62) + violet[None, None, :] * (v_cov[..., None] * 0.62)
    out = out * (1.0 - m_cov[..., None] * 0.68) + magenta[None, None, :] * (m_cov[..., None] * 0.68)

    lines = extract_ink_lines(rgb, block=line_block, c_val=7.0)
    out = out * (1.0 - lines[..., None] * 0.94) + ink_col[None, None, :] * (lines[..., None] * 0.94)
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def fill_diagonal_halftone_bg(
    w: int,
    h: int,
    bg_rgb: Tuple[int, int, int],
    dot_rgb: Tuple[int, int, int],
    cell: float = 18.0,
    angle: float = 45.0,
    strength_fn=None,
) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    tone = np.full((h, w), 0.72, dtype=np.float32) if strength_fn is None else strength_fn(xx / w, yy / h)
    dots = halftone_pattern(h, w, tone, cell=cell, angle_deg=angle, max_r=0.45)
    bg = np.array(bg_rgb, dtype=np.float32)[None, None, :]
    dt = np.array(dot_rgb, dtype=np.float32)[None, None, :]
    return np.clip(np.round(bg * (1.0 - dots[..., None]) + dt * dots[..., None]), 0, 255).astype(np.uint8)


def draw_speedlines(
    canvas: Image.Image,
    cx: float,
    cy: float,
    inner_r: float,
    outer_r: float,
    count: int,
    color: Tuple[int, int, int, int],
    seed: int = 7,
    width_max: float = 3.0,
) -> None:
    """Alpha-composited radiating manga speedlines (never overwrites canvas opaquely)."""
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    rng = np.random.default_rng(seed)
    for i in range(count):
        ang = (i / count) * 2.0 * math.pi + rng.uniform(-0.025, 0.025)
        r0 = inner_r * rng.uniform(0.84, 1.32)
        hw = math.radians(rng.uniform(0.18, width_max * 0.24))
        p1 = (cx + math.cos(ang - hw) * outer_r, cy + math.sin(ang - hw) * outer_r)
        p2 = (cx + math.cos(ang + hw) * outer_r, cy + math.sin(ang + hw) * outer_r)
        p3 = (cx + math.cos(ang) * r0, cy + math.sin(ang) * r0)
        draw.polygon([p1, p2, p3], fill=color)
    canvas.alpha_composite(layer)


def draw_star4(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    ro: float,
    ri: float,
    fill: Tuple[int, int, int, int],
    rot: float = 0.0,
) -> None:
    pts = []
    rad = math.radians(rot)
    for k in range(8):
        a = rad + k * math.pi / 4.0
        r = ro if k % 2 == 0 else ri
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    draw.polygon(pts, fill=fill)


def draw_heart(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    size: float,
    fill: Tuple[int, int, int, int],
    outline: Optional[Tuple[int, int, int, int]] = None,
) -> None:
    pts = []
    for k in range(36):
        t = k / 36.0 * 2.0 * math.pi
        x = 16 * (math.sin(t) ** 3)
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * size / 18.0, cy + y * size / 18.0))
    draw.polygon(pts, fill=fill, outline=outline)


def draw_magic_circle(
    canvas: Image.Image,
    cx: int,
    cy: int,
    radius: int,
    color: Tuple[int, int, int, int],
    accent: Tuple[int, int, int, int],
    scale_w: int = 1,
) -> None:
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for frac, w in [(1.00, 3), (0.93, 2), (0.76, 3), (0.72, 1), (0.48, 2), (0.28, 2)]:
        r = radius * frac
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=w * scale_w)
    for offset in (0.0, math.pi / 4.0):
        pts = [
            (cx + math.cos(offset + k * math.pi / 2.0) * radius * 0.76,
             cy + math.sin(offset + k * math.pi / 2.0) * radius * 0.76)
            for k in range(4)
        ]
        d.polygon(pts, outline=accent, width=2 * scale_w)
    for k in range(24):
        ang = k * math.pi / 12.0
        r1 = radius * (0.93 if k % 2 == 0 else 0.95)
        r2 = radius * 1.00
        d.line(
            [(cx + math.cos(ang) * r1, cy + math.sin(ang) * r1),
             (cx + math.cos(ang) * r2, cy + math.sin(ang) * r2)],
            fill=color,
            width=2 * scale_w,
        )
        if k % 3 == 0:
            rm = radius * 0.845
            draw_star4(d, cx + math.cos(ang) * rm, cy + math.sin(ang) * rm, 10 * scale_w, 3 * scale_w, accent, rot=math.degrees(ang))
    for k in range(4):
        ang = k * math.pi / 2.0 + math.pi / 4.0
        draw_heart(d, cx + math.cos(ang) * radius * 0.60, cy + math.sin(ang) * radius * 0.60, 10 * scale_w, accent)
    canvas.alpha_composite(layer)


def draw_manga_sfx(
    img: Image.Image,
    text: str,
    xy: Tuple[int, int],
    size: int,
    fill: Tuple[int, int, int, int],
    stroke: Tuple[int, int, int, int],
    angle: float = -12.0,
    stroke_w: int = 10,
) -> None:
    font = FONT_JP_BOLD(size)
    tmp = Image.new("RGBA", (size * len(text) + 240, size * 2 + 120), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    td.text((120, 60), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke)
    rot = tmp.rotate(angle, resample=Image.BICUBIC, expand=True)
    img.alpha_composite(rot, (xy[0] - rot.width // 2, xy[1] - rot.height // 2))


def crop_cover_rgb(src: np.ndarray, target_w: int, target_h: int, bias_y: float = 0.35) -> np.ndarray:
    """Resize-to-cover crop preserving aspect ratio at target native 4K resolution."""
    sh, sw = src.shape[:2]
    scale = max(target_w / sw, target_h / sh)
    nw, nh = max(target_w, round(sw * scale)), max(target_h, round(sh * scale))
    up = cv2.resize(src, (nw, nh), interpolation=cv2.INTER_LANCZOS4)
    cx = (nw - target_w) // 2
    cy = int((nh - target_h) * bias_y)
    return up[cy:cy + target_h, cx:cx + target_w].copy()


def paste_styled_panel(
    canvas: Image.Image,
    raw_src: np.ndarray,
    shader_fn,
    box: Tuple[int, int, int, int],
    border_col: Tuple[int, int, int, int],
    border_w: int = 9,
    shadow_col: Optional[Tuple[int, int, int, int]] = None,
    shadow_off: Tuple[int, int] = (14, 14),
    bias_y: float = 0.32,
) -> None:
    """Crop-to-cover to exact 4K panel size FIRST, THEN run manga shader for razor-sharp dots & ink."""
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    d = ImageDraw.Draw(canvas)
    if shadow_col is not None:
        d.rectangle([x0 + shadow_off[0], y0 + shadow_off[1], x1 + shadow_off[0], y1 + shadow_off[1]], fill=shadow_col)
    sub_rgb = crop_cover_rgb(raw_src, bw, bh, bias_y=bias_y)
    styled = shader_fn(sub_rgb)
    canvas.paste(Image.fromarray(styled, "RGB").convert("RGBA"), (x0, y0))
    d.rectangle([x0, y0, x1, y1], outline=border_col, width=border_w)


def apply_vertical_fade(canvas: Image.Image, target_rgb: Tuple[int, int, int], y_start: float = 0.65, y_end: float = 0.84) -> Image.Image:
    arr = np.array(canvas.convert("RGB"), dtype=np.float32)
    h = arr.shape[0]
    yn = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    fade = np.clip((yn - y_start) / (y_end - y_start), 0.0, 1.0)
    fade = fade * fade * (3.0 - 2.0 * fade)
    solid = np.array(target_rgb, dtype=np.float32)[None, None, :]
    out = np.clip(np.round(arr * (1.0 - fade) + solid * fade), 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGB")

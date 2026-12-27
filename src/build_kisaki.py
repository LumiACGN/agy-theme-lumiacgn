#!/usr/bin/env python3
"""
Build the Kisaki Tsukiyashiro Fluffy Fumo Light Theme Plugin (Native 27" 4K Spec).

Run with:
  D:\\ClaudeCode\\Live2D\\talking-head-anime-4-demo\\venv\\Scripts\\python.exe scripts/build_kisaki_theme.py --stage qa-blink
  D:\\ClaudeCode\\Live2D\\talking-head-anime-4-demo\\venv\\Scripts\\python.exe scripts/build_kisaki_theme.py --stage build
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw

# ---------------------------------------------------------------------------
# Paths & Constants
# ---------------------------------------------------------------------------

ROOT = Path(r"d:\GitHub\AntigravityTheme")
RAW_DIR = ROOT / "raw_assets"
QA_DIR = ROOT / "qa_previews"
PLUGIN_DIR = ROOT / "plugin"
LIVE_PLUGIN_DIR = Path(os.path.expandvars(r"%USERPROFILE%\.gemini\config\plugins\fumo-plush-themes"))

CANVAS_W, CANVAS_H = 3840, 2160
MAX_WEBP_BYTES = 4 * 1024 * 1024  # 4 MiB hard Antigravity limit

# Kisaki palette (warm morning-ivory wool-felt, wisteria sailor, emerald jade, honey marigold, sakura pink)
BG_HEX = "#FAF9F4"
BG_RGB = (0xFA, 0xF9, 0xF4)

SEEDS = {
    "background": BG_HEX,
    "foreground": "#242938",
    "primary": "#4A58B8",
    "primaryForeground": "#FFFFFF",
    "codeForeground": "#1D7344",
    "sidebar": "#F3EFE2",
    "card": "#FFFEFC",
    "homeGlow": "#B5C0F740",
    "border": "#4A58B822",
    "cardBorder": "#7C89D630",
    "link": "#3948AA",
    "success": "#1C6E42",
    "warning": "#8A5600",
    "error": "#AC2C54",
    "sidebarStrong": "#EBE5D2",
    "cardStrong": "#FFFFFF",
    "borderStrong": "#4A58B844",
    "cardBorderStrong": "#4A58B855",
}

SYNTAX = {
    "comment": "#666C7E",      # >= 4.9:1 on #FAF9F4 & muted code block
    "punctuation": "#484F66",
    "property": "#3447A6",
    "deleted": "#A82A4E",
    "inserted": "#196B40",
    "tag": "#964673",
    "constant": "#8F4A00",
    "number": "#8A4F00",
    "string": "#1B6B46",
    "attrName": "#4A50B5",
    "builtin": "#6D3BA8",
    "operator": "#3B4A82",
    "variable": "#2A3046",
    "attrValue": "#1C6854",
    "keyword": "#5C3AA6",
    "function": "#2D4DA8",
    "className": "#8C4212",
    "regex": "#9E3156",
}

# Dual variable-FPS timelines
SMOOTH_STAGES = [0] * 26 + [1, 2, 3, 2, 1] + [0] * 5
SMOOTH_DURATIONS = [68] * 26 + [40, 40, 120, 40, 40] + [68] * 5

STOPMOTION_STAGES = [0] * 8 + [1, 3, 2, 0]
STOPMOTION_DURATIONS = [210] * 8 + [90, 160, 90, 210]

assert len(SMOOTH_STAGES) == 36 and len(SMOOTH_DURATIONS) == 36
assert len(STOPMOTION_STAGES) == 12 and len(STOPMOTION_DURATIONS) == 12


# ---------------------------------------------------------------------------
# Color & Image Helpers
# ---------------------------------------------------------------------------

def hex_to_rgb(h: str) -> Tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) == 8:
        h = h[:6]
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def relative_luminance(rgb: Tuple[int, int, int]) -> float:
    def ch(v: int) -> float:
        s = v / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast_ratio(c1: str, c2: str) -> float:
    l1 = relative_luminance(hex_to_rgb(c1))
    l2 = relative_luminance(hex_to_rgb(c2))
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def blend_hex(bg: str, fg: str, alpha: float) -> str:
    br, bg_, bb = hex_to_rgb(bg)
    fr, fg_, fb = hex_to_rgb(fg)
    r = round(br * (1 - alpha) + fr * alpha)
    g = round(bg_ * (1 - alpha) + fg_ * alpha)
    b = round(bb * (1 - alpha) + fb * alpha)
    return f"#{r:02X}{g:02X}{b:02X}"


def load_rgb(path: Path) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    return np.array(im, dtype=np.uint8)


def save_rgba(path: Path, rgba: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, mode="RGBA").save(path)


def save_rgb(path: Path, rgb: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb, mode="RGB").save(path)


def find_blink_sheet() -> Path:
    for ext in ("jpg", "jpeg", "png", "webp"):
        p = RAW_DIR / f"kisaki_blink_sheet.{ext}"
        if p.exists():
            return p
    raise FileNotFoundError(f"Could not find kisaki_blink_sheet.* in {RAW_DIR}")


# ---------------------------------------------------------------------------
# Step 2A: Native-Resolution Cutout Extraction (Border-Seeded Flood Fill)
# ---------------------------------------------------------------------------

def extract_fumo_cutout(rgb: np.ndarray, pad: int = 24, keep_white_strict: bool = True) -> Tuple[np.ndarray, Tuple[int, int, int, int]]:
    """
    Extract doll cleanly from a solid pure #FFFFFF studio background using
    border-seeded connected-component flood-fill so interior white sailor
    stripes, sleeves, lace hem, shoes, and eye speculars remain 100% opaque.
    Returns (cropped_rgba, bbox=(x0, y0, x1, y1)).
    """
    h, w = rgb.shape[:2]
    rgb_f = rgb.astype(np.float32)
    min_c = rgb_f.min(axis=2)
    max_c = rgb_f.max(axis=2)
    chroma = max_c - min_c
    luma = 0.2126 * rgb_f[..., 0] + 0.7152 * rgb_f[..., 1] + 0.0722 * rgb_f[..., 2]

    # Candidate near-white / very neutral background pixels
    # Pure #FFFFFF background is (253..255); white shoe uppers sit at (233..244).
    yy_idx = np.arange(h, dtype=np.float32)[:, None] / float(h)
    lower_shoe_zone = yy_idx >= 0.78
    if keep_white_strict:
        cand_upper = ((min_c >= 242) & (chroma <= 9)) | ((luma >= 234) & (chroma <= 4))
        cand_shoe = ((min_c >= 247) & (chroma <= 4))
        cand = np.where(lower_shoe_zone, cand_shoe, cand_upper)
    else:
        cand = ((min_c >= 228) & (chroma <= 14)) | ((luma >= 210) & (chroma <= 7))

    # Keep ONLY background components connected to outer image border
    num_labels, labels = cv2.connectedComponents(cand.astype(np.uint8), connectivity=4)
    border_labels = set()
    border_labels.update(np.unique(labels[0, :]).tolist())
    border_labels.update(np.unique(labels[-1, :]).tolist())
    border_labels.update(np.unique(labels[:, 0]).tolist())
    border_labels.update(np.unique(labels[:, -1]).tolist())
    border_labels.discard(0)

    bg_mask = np.isin(labels, list(border_labels))

    # Remove enclosed pure-#FFFFFF background pockets trapped between waving golden hair strands.
    # Only touch strictly neutral ultra-bright pixels (min_c >= 250, chroma <= 3) whose
    # 5-px neighbor ring is warm golden blonde hair (R - B > 22) and outside core face/shoes.
    inner_pure = ((min_c >= 240) & (chroma <= 9)) & (~bg_mask)
    n_in, lab_in, stats_in, _ = cv2.connectedComponentsWithStats(inner_pure.astype(np.uint8), connectivity=4)
    k_ring = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    for idx in range(1, n_in):
        area = stats_in[idx, cv2.CC_STAT_AREA]
        if area < 35:
            continue
        bx = stats_in[idx, cv2.CC_STAT_LEFT]
        by = stats_in[idx, cv2.CC_STAT_TOP]
        bw = stats_in[idx, cv2.CC_STAT_WIDTH]
        bh = stats_in[idx, cv2.CC_STAT_HEIGHT]
        cx = (bx + bw * 0.5) / w
        cy = (by + bh * 0.5) / h
        if (0.34 <= cx <= 0.66) and (0.14 <= cy <= 0.97):
            continue
        # Crop ROI to inspect surrounding border color quickly
        rx0, ry0 = max(0, bx - 8), max(0, by - 8)
        rx1, ry1 = min(w, bx + bw + 8), min(h, by + bh + 8)
        comp_roi = (lab_in[ry0:ry1, rx0:rx1] == idx).astype(np.uint8)
        ring_roi = (cv2.dilate(comp_roi, k_ring) > 0) & (comp_roi == 0)
        if np.count_nonzero(ring_roi) < 20:
            continue
        ring_rgb = rgb_f[ry0:ry1, rx0:rx1][ring_roi]
        # Exclude pure white ring pixels so we look at the actual enclosing hair/fabric
        non_w = ring_rgb.min(axis=1) < 244
        if np.count_nonzero(non_w) < 10:
            continue
        rb_diff = float((ring_rgb[non_w, 0] - ring_rgb[non_w, 2]).mean())
        if rb_diff > 22.0 or (not (0.20 <= cx <= 0.80) and area >= 80):
            bg_mask[lab_in == idx] = True

    fg_mask = (~bg_mask).astype(np.uint8)

    # Smooth 2px anti-aliased alpha edge from distance transform
    dist_in = cv2.distanceTransform(fg_mask, cv2.DIST_L2, 3)
    alpha = np.clip((dist_in - 0.15) / 1.8, 0.0, 1.0)
    # Softly remove faint white fringe right at the outer 1-2 px border (skip white shoes)
    edge_zone = (fg_mask > 0) & (dist_in <= 2.4) & (~lower_shoe_zone)
    white_prox = np.clip((255.0 - luma) / 34.0, 0.0, 1.0)
    alpha = np.where(edge_zone & (chroma < 10) & (luma > 240), alpha * white_prox, alpha)

    # Slight inward color decontamination for outer boundary pixels
    decontam_rgb = rgb_f.copy()
    opaque = (fg_mask > 0) & (dist_in > 2.2)
    if np.any(opaque):
        _, nearest_idx = cv2.distanceTransformWithLabels((~opaque).astype(np.uint8), cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL)
        # Simpler fast decontamination via normalized Gaussian bleed
        weight = opaque.astype(np.float32)
        num = np.stack([cv2.GaussianBlur(rgb_f[..., c] * weight, (7, 7), 1.6) for c in range(3)], axis=2)
        den = cv2.GaussianBlur(weight, (7, 7), 1.6)[..., None] + 1e-5
        bled = num / den
        ring = (fg_mask > 0) & (dist_in <= 2.4) & (luma > 215) & (chroma < 18)
        blend_w = np.clip((2.4 - dist_in) / 2.4, 0.0, 1.0)[..., None]
        decontam_rgb = np.where(ring[..., None], decontam_rgb * (1 - blend_w * 0.75) + bled * (blend_w * 0.75), decontam_rgb)

    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(np.round(decontam_rgb), 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(np.round(alpha * 255.0), 0, 255).astype(np.uint8)

    ys, xs = np.where(rgba[..., 3] > 20)
    if len(xs) == 0:
        raise RuntimeError("Cutout extraction found no foreground pixels!")
    x0 = max(0, int(xs.min()) - pad)
    y0 = max(0, int(ys.min()) - pad)
    x1 = min(w, int(xs.max()) + 1 + pad)
    y1 = min(h, int(ys.max()) + 1 + pad)
    return rgba[y0:y1, x0:x1].copy(), (x0, y0, x1, y1)


# ---------------------------------------------------------------------------
# Step 2B: 2x2 Blink Sheet Slicing, Masked Sub-Pixel ECC Alignment & Fusion
# ---------------------------------------------------------------------------

def ecc_align_roi(
    ref_gray: np.ndarray,
    mov_gray: np.ndarray,
    mask: np.ndarray,
    motion_type: int = cv2.MOTION_AFFINE,
) -> Tuple[float, np.ndarray, int]:
    if motion_type == cv2.MOTION_AFFINE:
        warp = np.eye(2, 3, dtype=np.float32)
    else:
        warp = np.eye(2, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 300, 1e-6)
    try:
        cc, warp = cv2.findTransformECC(ref_gray, mov_gray, warp, motion_type, criteria, mask, 5)
        return float(cc), warp, motion_type
    except cv2.error:
        # Fallback to Euclidean
        warp_e = np.eye(2, 3, dtype=np.float32)
        cc, warp_e = cv2.findTransformECC(ref_gray, mov_gray, warp_e, cv2.MOTION_EUCLIDEAN, criteria, mask, 5)
        return float(cc), warp_e, cv2.MOTION_EUCLIDEAN


def detect_eye_boxes(hero_rgb: np.ndarray, q3_rgb: np.ndarray) -> List[Tuple[int, int, int, int]]:
    """
    Detect (x0, y0, x1, y1) for left and right eyes by comparing Lab difference
    between hero (open) and aligned stage 3 (closed) inside Kisaki's face zone.
    """
    h, w = hero_rgb.shape[:2]
    fx0, fx1 = int(w * 0.24), int(w * 0.76)
    fy0, fy1 = int(h * 0.22), int(h * 0.50)

    hero_lab = cv2.cvtColor(hero_rgb[fy0:fy1, fx0:fx1], cv2.COLOR_RGB2LAB).astype(np.float32)
    q3_lab = cv2.cvtColor(q3_rgb[fy0:fy1, fx0:fx1], cv2.COLOR_RGB2LAB).astype(np.float32)
    diff = np.linalg.norm(hero_lab - q3_lab, axis=2)
    diff = cv2.GaussianBlur(diff, (11, 11), 3.0)

    # Search separately in left half and right half of face zone
    mid = diff.shape[1] // 2
    boxes: List[Tuple[int, int, int, int]] = []
    for side_idx, (sx0, sx1) in enumerate([(0, mid), (mid, diff.shape[1])]):
        sub = diff[:, sx0:sx1]
        vmax = float(sub.max())
        if vmax < 12.0:
            # Fallback generous standard Fumo eye coordinates
            if side_idx == 0:
                boxes.append((int(w * 0.29), int(h * 0.31), int(w * 0.47), int(h * 0.45)))
            else:
                boxes.append((int(w * 0.53), int(h * 0.31), int(w * 0.71), int(h * 0.45)))
            continue
        thr = max(14.0, vmax * 0.34)
        mask = (sub >= thr).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        n, _, stats, _ = cv2.connectedComponentsWithStats(mask)
        if n <= 1:
            if side_idx == 0:
                boxes.append((int(w * 0.29), int(h * 0.31), int(w * 0.47), int(h * 0.45)))
            else:
                boxes.append((int(w * 0.53), int(h * 0.31), int(w * 0.71), int(h * 0.45)))
            continue
        # Pick largest blob in this half
        areas = stats[1:, cv2.CC_STAT_AREA]
        best = int(np.argmax(areas)) + 1
        bx = stats[best, cv2.CC_STAT_LEFT] + fx0 + sx0
        by = stats[best, cv2.CC_STAT_TOP] + fy0
        bw = stats[best, cv2.CC_STAT_WIDTH]
        bh = stats[best, cv2.CC_STAT_HEIGHT]
        # Generous padding for lashes, lower rim, and upper crease
        px = max(14, int(bw * 0.28))
        py_top = max(14, int(bh * 0.32))
        py_bot = max(14, int(bh * 0.28))
        boxes.append((max(0, bx - px), max(0, by - py_top), min(w, bx + bw + px), min(h, by + bh + py_bot)))
    return boxes


def match_lab_skin_tone(src_rgb: np.ndarray, ref_rgb: np.ndarray, ring_mask: np.ndarray) -> np.ndarray:
    """Match Lab mean/std of src to ref strictly using face-skin pixels in ring_mask."""
    ref_lab = cv2.cvtColor(ref_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    src_lab = cv2.cvtColor(src_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)

    pts = ring_mask > 0
    # Filter to bright warm skin tones (exclude bangs/brows/shadows)
    skin_pts = pts & (ref_lab[..., 0] > 165) & (ref_lab[..., 0] < 245) & (src_lab[..., 0] > 155)
    if np.count_nonzero(skin_pts) < 120:
        skin_pts = pts
    if np.count_nonzero(skin_pts) < 50:
        return src_rgb

    out_lab = src_lab.copy()
    for c in range(3):
        rm = float(ref_lab[..., c][skin_pts].mean())
        rs = float(ref_lab[..., c][skin_pts].std()) + 1e-4
        sm = float(src_lab[..., c][skin_pts].mean())
        ss = float(src_lab[..., c][skin_pts].std()) + 1e-4
        # Damp std ratio slightly so we never over-amplify noise
        ratio = float(np.clip(rs / ss, 0.85, 1.18))
        out_lab[..., c] = np.clip((out_lab[..., c] - sm) * ratio + rm, 0.0, 255.0)
    return cv2.cvtColor(out_lab.astype(np.uint8), cv2.COLOR_LAB2RGB)


def build_blink_stages(hero_rgba: np.ndarray, sheet_rgb: np.ndarray) -> Tuple[List[np.ndarray], List[Tuple[int, int, int, int]]]:
    """Slice 2x2 sheet, align stages 1..3 via masked sub-pixel ECC, feather-blend eyelids onto hero."""
    hh, hw = hero_rgba.shape[:2]
    hero_rgb = hero_rgba[..., :3]
    hero_a = hero_rgba[..., 3]
    hero_gray = cv2.cvtColor(hero_rgb, cv2.COLOR_RGB2GRAY)

    sh, sw = sheet_rgb.shape[:2]
    half_h, half_w = sh // 2, sw // 2
    raw_quads = [
        sheet_rgb[0:half_h, 0:half_w],
        sheet_rgb[0:half_h, half_w:sw],
        sheet_rgb[half_h:sh, 0:half_w],
        sheet_rgb[half_h:sh, half_w:sw],
    ]

    # Cutout + crop + scale each quadrant to exact hero cutout size (with slight padding match)
    quads_rgb: List[np.ndarray] = []
    for idx, q in enumerate(raw_quads):
        # Trim 2% outer margin in case there is any soft shading near quadrant seam
        qh, qw = q.shape[:2]
        m_y, m_x = int(qh * 0.015), int(qw * 0.015)
        q_trim = q[m_y:qh - m_y, m_x:qw - m_x]
        q_rgba, _ = extract_fumo_cutout(q_trim, pad=24, keep_white_strict=True)
        q_scaled = cv2.resize(q_rgba[..., :3], (hw, hh), interpolation=cv2.INTER_LANCZOS4)
        # Composite onto white for clean grayscale ECC matching on doll silhouette
        q_bg = np.full((hh, hw, 3), 255, dtype=np.uint8)
        q_as = cv2.resize(q_rgba[..., 3], (hw, hh), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
        q_comp = np.clip(q_scaled.astype(np.float32) * q_as[..., None] + q_bg.astype(np.float32) * (1 - q_as[..., None]), 0, 255).astype(np.uint8)
        quads_rgb.append(q_comp)
        print(f"  Quadrant {idx}: trimmed={q_trim.shape[1]}x{q_trim.shape[0]} -> cutout={q_rgba.shape[1]}x{q_rgba.shape[0]} -> scaled={hw}x{hh}")

    # Hero composited on white for ECC matching
    ha_f = hero_a.astype(np.float32) / 255.0
    hero_on_w = np.clip(hero_rgb.astype(np.float32) * ha_f[..., None] + 255.0 * (1 - ha_f[..., None]), 0, 255).astype(np.uint8)
    hero_w_gray = cv2.cvtColor(hero_on_w, cv2.COLOR_RGB2GRAY)

    # Coarse align quadrant 3 to locate eye boxes cleanly
    rx0, rx1 = int(hw * 0.14), int(hw * 0.86)
    ry0, ry1 = int(hh * 0.10), int(hh * 0.56)
    coarse_mask = (hero_a[ry0:ry1, rx0:rx1] > 200).astype(np.uint8) * 255
    q3_gray_roi = cv2.cvtColor(quads_rgb[3][ry0:ry1, rx0:rx1], cv2.COLOR_RGB2GRAY)
    cc_c, w_c, mt_c = ecc_align_roi(hero_w_gray[ry0:ry1, rx0:rx1], q3_gray_roi, coarse_mask, cv2.MOTION_AFFINE)
    print(f"  Coarse Q3 alignment (for eye detection): cc={cc_c:.4f}, mode={'AFFINE' if mt_c==cv2.MOTION_AFFINE else 'EUCLIDEAN'}")
    # Convert ROI warp to full-image warp
    full_w_c = w_c.copy()
    full_w_c[0, 2] += rx0 - (w_c[0, 0] * rx0 + w_c[0, 1] * ry0)
    full_w_c[1, 2] += ry0 - (w_c[1, 0] * rx0 + w_c[1, 1] * ry0)
    q3_coarse = cv2.warpAffine(quads_rgb[3], full_w_c, (hw, hh), flags=cv2.INTER_LANCZOS4 | cv2.WARP_INVERSE_MAP, borderValue=(255, 255, 255))

    eye_boxes = detect_eye_boxes(hero_rgb, q3_coarse)
    print(f"  Detected eye boxes (hero coords): {eye_boxes}")

    # Build strict ECC mask: 255 on surrounding bangs/cheeks/contour, 0 inside dilated eye boxes
    ecc_mask = (hero_a[ry0:ry1, rx0:rx1] > 200).astype(np.uint8) * 255
    for (ex0, ey0, ex1, ey1) in eye_boxes:
        pad_m = 14
        mx0 = max(0, ex0 - pad_m - rx0)
        my0 = max(0, ey0 - pad_m - ry0)
        mx1 = min(rx1 - rx0, ex1 + pad_m - rx0)
        my1 = min(ry1 - ry0, ey1 + pad_m - ry0)
        ecc_mask[my0:my1, mx0:mx1] = 0

    # Build smooth elliptical eye blend mask & skin-tone ring mask
    blend_mask = np.zeros((hh, hw), dtype=np.float32)
    outer_ring = np.zeros((hh, hw), dtype=np.uint8)
    inner_eyes = np.zeros((hh, hw), dtype=np.uint8)
    for (ex0, ey0, ex1, ey1) in eye_boxes:
        cx = (ex0 + ex1) * 0.5
        cy = (ey0 + ey1) * 0.5
        ax = max(12.0, (ex1 - ex0) * 0.50)
        ay = max(12.0, (ey1 - ey0) * 0.50)
        cv2.ellipse(blend_mask, (round(cx), round(cy)), (round(ax * 0.88), round(ay * 0.88)), 0, 0, 360, 1.0, -1)
        cv2.ellipse(inner_eyes, (round(cx), round(cy)), (round(ax * 1.02), round(ay * 1.02)), 0, 0, 360, 255, -1)
        cv2.ellipse(outer_ring, (round(cx), round(cy)), (round(ax * 1.48), round(ay * 1.42)), 0, 0, 360, 255, -1)
    skin_ring = ((outer_ring > 0) & (inner_eyes == 0)).astype(np.uint8)

    sigma = max(5.0, hh * 0.013)
    ksize = int(sigma * 6) | 1
    blend_mask = cv2.GaussianBlur(blend_mask, (ksize, ksize), sigma)
    blend_mask = np.clip(blend_mask * 1.12, 0.0, 1.0)
    # Never alter pixels outside hero silhouette
    blend_mask *= ha_f

    stages: List[np.ndarray] = [hero_rgba.copy()]
    for s in (1, 2, 3):
        mov_roi = cv2.cvtColor(quads_rgb[s][ry0:ry1, rx0:rx1], cv2.COLOR_RGB2GRAY)
        cc, w_roi, mt = ecc_align_roi(hero_w_gray[ry0:ry1, rx0:rx1], mov_roi, ecc_mask, cv2.MOTION_AFFINE)
        print(f"  Stage {s} masked ECC: cc={cc:.4f}, mode={'AFFINE' if mt==cv2.MOTION_AFFINE else 'EUCLIDEAN'}, warp={np.round(w_roi, 4).tolist()}")

        full_w = w_roi.copy()
        full_w[0, 2] += rx0 - (w_roi[0, 0] * rx0 + w_roi[0, 1] * ry0)
        full_w[1, 2] += ry0 - (w_roi[1, 0] * rx0 + w_roi[1, 1] * ry0)

        warped = cv2.warpAffine(quads_rgb[s], full_w, (hw, hh), flags=cv2.INTER_LANCZOS4 | cv2.WARP_INVERSE_MAP, borderValue=(255, 255, 255))
        # Match eyelid skin tone seamlessly to untouched hero
        warped_matched = match_lab_skin_tone(warped, hero_rgb, skin_ring)

        # Blend ONLY the feathered eye ellipses onto the untouched full-res hero cutout
        out_rgb = hero_rgb.astype(np.float32) * (1.0 - blend_mask[..., None]) + warped_matched.astype(np.float32) * blend_mask[..., None]
        out_rgba = np.zeros_like(hero_rgba)
        out_rgba[..., :3] = np.clip(np.round(out_rgb), 0, 255).astype(np.uint8)
        out_rgba[..., 3] = hero_a.copy()
        stages.append(out_rgba)

    return stages, eye_boxes


def save_blink_qa_strip(stages: List[np.ndarray], eye_boxes: List[Tuple[int, int, int, int]], out_path: Path) -> None:
    """Save a crisp 1x4 zoomed face/eye contact sheet over #FAF9F4 felt color."""
    ex0 = min(b[0] for b in eye_boxes)
    ey0 = min(b[1] for b in eye_boxes)
    ex1 = max(b[2] for b in eye_boxes)
    ey1 = max(b[3] for b in eye_boxes)
    hh, hw = stages[0].shape[:2]
    px = int((ex1 - ex0) * 0.18)
    py = int((ey1 - ey0) * 0.45)
    cx0, cy0 = max(0, ex0 - px), max(0, ey0 - py)
    cx1, cy1 = min(hw, ex1 + px), min(hh, ey1 + py)

    tiles = []
    for idx, st in enumerate(stages):
        crop = st[cy0:cy1, cx0:cx1]
        a = crop[..., 3:4].astype(np.float32) / 255.0
        bg = np.full((crop.shape[0], crop.shape[1], 3), BG_RGB, dtype=np.float32)
        comp = np.clip(crop[..., :3].astype(np.float32) * a + bg * (1 - a), 0, 255).astype(np.uint8)
        im = Image.fromarray(comp, "RGB")
        draw = ImageDraw.Draw(im)
        draw.text((10, 10), f"Stage {idx}", fill=(36, 41, 56))
        tiles.append(im)

    tw, th = tiles[0].size
    strip = Image.new("RGB", (tw * 4 + 30, th + 20), BG_RGB)
    for i, t in enumerate(tiles):
        strip.paste(t, (10 + i * (tw + 10), 10))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    strip.save(out_path)
    print(f"Saved blink QA strip: {out_path} ({strip.size[0]}x{strip.size[1]})")


# ---------------------------------------------------------------------------
# Step 3: Native 4K Backdrops, Single-Step LANCZOS4 Warp & Sparkles
# ---------------------------------------------------------------------------

def luminance_unsharp(rgb: np.ndarray, amount: float = 0.25, sigma: float = 1.0) -> np.ndarray:
    """Crisp micro-sharpening applied strictly to luminance (zero color halo!)."""
    if amount <= 0:
        return rgb
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    l_ch = lab[..., 0]
    blur = cv2.GaussianBlur(l_ch, (0, 0), sigma)
    lab[..., 0] = np.clip(l_ch + amount * (l_ch - blur), 0.0, 255.0)
    return cv2.cvtColor(lab.astype(np.uint8), cv2.COLOR_LAB2RGB)


def build_home_4k_bg(bg_path: Path) -> np.ndarray:
    raw = load_rgb(bg_path)
    up = cv2.resize(raw, (CANVAS_W, CANVAS_H), interpolation=cv2.INTER_LANCZOS4)
    up = luminance_unsharp(up, amount=0.30, sigma=1.15)

    # Smooth vertical fade into exact seeds.background (#FAF9F4) from 56% to 72%
    # (blends seamlessly into Antigravity's native vertical fade mask)
    y_norm = np.linspace(0.0, 1.0, CANVAS_H, dtype=np.float32)[:, None, None]
    fade = np.clip((y_norm - 0.56) / (0.72 - 0.56), 0.0, 1.0)
    # Smoothstep curve for buttery transition
    fade = fade * fade * (3.0 - 2.0 * fade)

    # Also apply a super gentle clear-veil behind the center greeting band (y=40%–47%, x=32%–68%)
    solid = np.array(BG_RGB, dtype=np.float32)[None, None, :]
    out = up.astype(np.float32) * (1.0 - fade) + solid * fade
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def draw_4pt_star(draw: ImageDraw.ImageDraw, cx: float, cy: float, r_outer: float, r_inner: float, fill: Tuple[int, int, int, int], rot_deg: float = 0.0) -> None:
    pts = []
    rad = math.radians(rot_deg)
    for k in range(8):
        ang = rad + k * math.pi / 4.0
        r = r_outer if k % 2 == 0 else r_inner
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    draw.polygon(pts, fill=fill)


def draw_crescent_moon(size: int, fill: Tuple[int, int, int, int]) -> Image.Image:
    ss = size * 2
    img = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([ss * 0.10, ss * 0.10, ss * 0.90, ss * 0.90], fill=fill)
    # Cut out inner circle to form gentle crescent
    cut = Image.new("L", (ss, ss), 255)
    cd = ImageDraw.Draw(cut)
    cd.ellipse([ss * 0.30, ss * 0.04, ss * 1.00, ss * 0.78], fill=0)
    a = np.array(img.split()[3], dtype=np.float32) * (np.array(cut, dtype=np.float32) / 255.0)
    img.putalpha(Image.fromarray(np.round(a).astype(np.uint8), "L"))
    return img.resize((size, size), Image.LANCZOS)


def draw_sakura_petal(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill: Tuple[int, int, int, int], rot_deg: float = 0.0) -> None:
    rad = math.radians(rot_deg)
    pts = []
    for k in range(16):
        t = k / 16.0 * 2.0 * math.pi
        # Soft teardrop petal shape
        x = r * 0.56 * math.sin(t) * (0.85 + 0.25 * math.cos(t))
        y = -r * math.cos(t)
        # Subtle notch at tip
        if abs(t) < 0.35 or abs(t - 2 * math.pi) < 0.35:
            y *= 0.86
        rx = x * math.cos(rad) - y * math.sin(rad) + cx
        ry = x * math.sin(rad) + y * math.cos(rad) + cy
        pts.append((rx, ry))
    draw.polygon(pts, fill=fill)


def build_chat_4k_bg() -> np.ndarray:
    """
    Native 4K warm morning-ivory wool-felt Chat canvas with:
    - ultra-subtle organic felt micro-grain (<= 1.8/255, preserves WebP size!)
    - 4-corner soft pastel macaron radial glows (center reading column ultra-clean)
    - 2x supersampled crisp static corner floating motifs (crescent, starlight, sakura)
    """
    yy, xx = np.mgrid[0:CANVAS_H, 0:CANVAS_W].astype(np.float32)
    xn = xx / CANVAS_W
    yn = yy / CANVAS_H

    base = np.zeros((CANVAS_H, CANVAS_W, 3), dtype=np.float32)
    base[..., 0], base[..., 1], base[..., 2] = BG_RGB

    # Four-corner pastel macaron radial glows (Kisaki signature colors)
    glows = [
        (0.06, 0.08, 0.36, (186, 198, 245), 0.30),  # top-left: wisteria periwinkle
        (0.94, 0.09, 0.34, (252, 224, 152), 0.26),  # top-right: honey marigold
        (0.08, 0.92, 0.35, (186, 232, 208), 0.24),  # bottom-left: mint emerald
        (0.93, 0.90, 0.36, (248, 196, 214), 0.28),  # bottom-right: sakura pink
    ]
    for gx, gy, rad, col, strength in glows:
        d2 = ((xn - gx) / (rad * 1.15)) ** 2 + ((yn - gy) / (rad * 1.45)) ** 2
        w = np.exp(-d2 * 1.65) * strength
        # Soft clamp out of center reading column (keep x=28%..72% extra airy)
        c_col = np.array(col, dtype=np.float32)[None, None, :]
        base = base * (1.0 - w[..., None]) + c_col * w[..., None]

    # Very subtle organic felt micro-grain (deterministic, low amplitude for crispness & <4MiB)
    rng = np.random.default_rng(42)
    noise_low = cv2.resize(rng.normal(0.0, 1.0, (CANVAS_H // 4, CANVAS_W // 4)).astype(np.float32), (CANVAS_W, CANVAS_H), interpolation=cv2.INTER_LINEAR)
    base = np.clip(base + noise_low[..., None] * 1.15, 0, 255)

    # Static crisp 2x-supersampled corner floating motifs
    overlay = Image.new("RGBA", (CANVAS_W // 2, CANVAS_H // 2), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    ow, oh = overlay.size

    # Stars (scale in half-res overlay, upscaled cleanly? Better: draw at exact 1:1 on a small layer? Actually draw at 2x local or full 4K PIL!)
    del overlay, od
    motif_layer = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    md = ImageDraw.Draw(motif_layer)

    # Subtle top-left & top-right wisteria / marigold starlight glints & sakura petals
    static_stars = [
        (0.045, 0.14, 34, 9, (124, 137, 214, 115), 10),
        (0.115, 0.07, 22, 6, (238, 179, 64, 120), 25),
        (0.085, 0.25, 16, 4.5, (86, 176, 124, 105), 0),
        (0.175, 0.11, 14, 4, (240, 168, 192, 115), 15),
        (0.895, 0.12, 32, 8.5, (232, 174, 58, 122), -12),
        (0.950, 0.22, 20, 5.5, (124, 137, 214, 110), 18),
        (0.835, 0.06, 15, 4, (86, 176, 124, 105), 8),
        (0.055, 0.80, 26, 7, (86, 176, 124, 110), 12),
        (0.130, 0.89, 19, 5, (124, 137, 214, 105), -8),
        (0.195, 0.94, 14, 3.8, (232, 174, 58, 115), 22),
        (0.958, 0.43, 18, 5, (240, 168, 192, 112), 14),
        (0.040, 0.46, 16, 4.5, (240, 168, 192, 100), -18),
    ]
    for sx, sy, ro, ri, col, rot in static_stars:
        draw_4pt_star(md, sx * CANVAS_W, sy * CANVAS_H, ro, ri, col, rot)

    static_petals = [
        (0.072, 0.18, 22, (242, 176, 198, 110), 34),
        (0.145, 0.16, 15, (245, 194, 210, 96), -42),
        (0.925, 0.17, 21, (242, 176, 198, 112), -28),
        (0.865, 0.14, 14, (245, 194, 210, 92), 52),
        (0.095, 0.85, 20, (242, 176, 198, 104), 24),
        (0.160, 0.82, 13, (248, 212, 132, 95), -56),
        (0.945, 0.36, 15, (245, 194, 210, 96), 40),
    ]
    for px, py, r, col, rot in static_petals:
        draw_sakura_petal(md, px * CANVAS_W, py * CANVAS_H, r, col, rot)

    # Soft pastel crescent moon tucked in top-right outer corner
    moon_r = draw_crescent_moon(128, (240, 194, 96, 108)).rotate(18, resample=Image.BICUBIC, expand=True)
    motif_layer.alpha_composite(moon_r, (int(CANVAS_W * 0.912) - moon_r.width // 2, int(CANVAS_H * 0.082) - moon_r.height // 2))

    # Tiny soft pastel pearl dots in corners
    pearls = [
        (0.032, 0.09, 6, (124, 137, 214, 88)),
        (0.100, 0.12, 5, (238, 179, 64, 82)),
        (0.960, 0.13, 6, (86, 176, 124, 88)),
        (0.880, 0.21, 4.5, (124, 137, 214, 78)),
        (0.042, 0.89, 6, (240, 168, 192, 90)),
        (0.172, 0.90, 4.5, (86, 176, 124, 80)),
    ]
    for px, py, r, col in pearls:
        cx, cy = px * CANVAS_W, py * CANVAS_H
        md.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)

    m_arr = np.array(motif_layer, dtype=np.float32)
    ma = m_arr[..., 3:4] / 255.0
    out = base * (1.0 - ma) + m_arr[..., :3] * ma
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def render_doll_frame_patch(
    stage_rgba: np.ndarray,
    target_h: int,
    pad: int,
    phi: float,
    sparkles: List[Tuple[float, float, float, str, float]],
) -> Tuple[np.ndarray, int, int]:
    """
    Single-step LANCZOS4 direct-to-4K-slot elastic warp + animated aura sparkles.
    Returns (patch_rgba, anchor_x_in_patch, anchor_y_in_patch).
    """
    sh, sw = stage_rgba.shape[:2]
    scale = target_h / float(sh)
    target_w = round(sw * scale)
    pw = target_w + pad * 2
    ph = target_h + pad * 2

    # Grid of target coordinates relative to unpadded doll box [0..target_w, 0..target_h]
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float32)
    u = (xx - pad) / float(target_w)  # normalized [0..1]
    v = (yy - pad) / float(target_h)

    # Periodic harmonic deformation strictly closed at phi = 2*pi
    breath = math.sin(phi)
    sway = math.sin(phi + math.pi * 0.25)
    hair_wave = math.sin(phi - math.pi * 0.15)
    bow_flutter = math.sin(2.0 * phi)

    # 1. Breathing (bottom-anchored at v=0.98)
    anchor_u, anchor_v = 0.50, 0.98
    weight_top = np.clip((anchor_v - v) / anchor_v, 0.0, 1.0) ** 1.15
    sy = 1.0 + 0.015 * breath * weight_top
    sx = 1.0 - 0.007 * breath * weight_top

    du = u - anchor_u
    dv = v - anchor_v
    inv_u = du / sx + anchor_u
    inv_v = dv / sy + anchor_v

    # 2. Gentle serene sway around seated base
    theta = math.radians(1.25) * sway * np.clip((0.97 - v) / 0.97, 0.0, 1.0) ** 1.25
    cos_t = np.cos(-theta)
    sin_t = np.sin(-theta)
    dx = (inv_u - anchor_u) * target_w
    dy = (inv_v - 0.96) * target_h
    src_u = (dx * cos_t - dy * sin_t) / target_w + anchor_u
    src_v = (dx * sin_t + dy * cos_t) / target_h + 0.96

    # 3. Kisaki-specific long lower golden hair gentle breeze ripple (outer margins only)
    outer_l = np.clip((0.28 - u) / 0.20, 0.0, 1.0)
    outer_r = np.clip((u - 0.72) / 0.20, 0.0, 1.0)
    hair_y = np.exp(-((v - 0.62) / 0.22) ** 2)
    hair_shift = (outer_l + outer_r) * hair_y * (0.0065 * hair_wave + 0.0032 * np.sin(v * 9.0 + phi))
    src_u -= hair_shift

    # 4. Kisaki right-side braid sakura-pink ribbon bow subtle elastic flutter
    bow_mask = np.exp(-(((u - 0.735) / 0.095) ** 2 + ((v - 0.345) / 0.075) ** 2))
    src_v -= bow_mask * 0.0045 * bow_flutter
    src_u -= bow_mask * 0.0030 * sway

    map_x = (src_u * sw).astype(np.float32)
    map_y = (src_v * sh).astype(np.float32)

    # ONE single-step LANCZOS4 resample directly from native 1024px hero to 4K slot!
    # Premultiply RGB by alpha so edge interpolation never bleeds dark transparent RGB
    src_f = stage_rgba.astype(np.float32)
    src_a = src_f[..., 3:4] / 255.0
    src_pre = np.concatenate([src_f[..., :3] * src_a, src_f[..., 3:4]], axis=2)

    warped_pre = cv2.remap(
        src_pre,
        map_x,
        map_y,
        interpolation=cv2.INTER_LANCZOS4,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0.0, 0.0, 0.0, 0.0),
    )

    wa = np.clip(warped_pre[..., 3:4], 0.0, 255.0)
    safe_a = np.where(wa > 1.0, wa / 255.0, 1.0)
    w_rgb = np.where(wa > 1.0, warped_pre[..., :3] / safe_a, 0.0)
    w_rgb = np.clip(np.round(w_rgb), 0, 255).astype(np.uint8)

    # Very gentle luminance-only unsharp to keep satin embroidery razor-sharp on 27" 4K
    w_rgb = luminance_unsharp(w_rgb, amount=0.18, sigma=0.85)
    patch = np.concatenate([w_rgb, np.clip(np.round(wa), 0, 255).astype(np.uint8)], axis=2)

    # Compact 2x-supersampled animated aura sparkles strictly inside patch
    sparkle_im = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sparkle_im)
    for (su, sv, base_r, kind, phase_off) in sparkles:
        twinkle = 0.55 + 0.45 * math.sin(phi + phase_off)
        drift_y = math.sin(phi + phase_off * 0.7) * 5.0
        cx = pad + su * target_w
        cy = pad + sv * target_h + drift_y
        r = base_r * (0.72 + 0.42 * twinkle)
        alpha = int(np.clip(twinkle * 225.0, 60, 235))
        if kind == "gold":
            draw_4pt_star(sd, cx, cy, r, r * 0.27, (238, 184, 62, alpha), rot_deg=math.sin(phi + phase_off) * 10.0)
        elif kind == "emerald":
            draw_4pt_star(sd, cx, cy, r, r * 0.27, (48, 168, 106, alpha), rot_deg=math.cos(phi + phase_off) * 10.0)
        elif kind == "wisteria":
            draw_4pt_star(sd, cx, cy, r, r * 0.28, (112, 126, 212, alpha), rot_deg=math.sin(phi - phase_off) * 8.0)
        elif kind == "sakura":
            draw_sakura_petal(sd, cx, cy, r * 0.92, (242, 168, 194, alpha), rot_deg=24.0 + math.sin(phi + phase_off) * 16.0)

    sp_arr = np.array(sparkle_im, dtype=np.float32)
    # Composite sparkles around/over patch (behind doll? mostly outside silhouette, over looks magical too)
    pa = patch[..., 3:4].astype(np.float32) / 255.0
    sa = sp_arr[..., 3:4] / 255.0
    out_a = pa + sa * (1.0 - pa)
    safe_oa = np.where(out_a > 1e-4, out_a, 1.0)
    out_rgb = (patch[..., :3].astype(np.float32) * pa + sp_arr[..., :3] * sa * (1.0 - pa)) / safe_oa
    out_patch = np.concatenate([
        np.clip(np.round(out_rgb), 0, 255).astype(np.uint8),
        np.clip(np.round(out_a * 255.0), 0, 255).astype(np.uint8),
    ], axis=2)

    return out_patch, pad + target_w // 2, pad + target_h


def composite_shadow(canvas: np.ndarray, cx: int, cy: int, rx: int, ry: int, strength: float = 0.16) -> np.ndarray:
    """Add soft warm grounded plushie contact shadow under doll."""
    x0, x1 = max(0, cx - rx - 24), min(canvas.shape[1], cx + rx + 24)
    y0, y1 = max(0, cy - ry - 18), min(canvas.shape[0], cy + ry + 18)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d2 = ((xx - cx) / max(1.0, rx)) ** 2 + ((yy - cy) / max(1.0, ry)) ** 2
    w = np.exp(-d2 * 2.2) * strength
    shadow_col = np.array([115.0, 108.0, 128.0], dtype=np.float32)[None, None, :]
    roi = canvas[y0:y1, x0:x1].astype(np.float32)
    canvas[y0:y1, x0:x1] = np.clip(np.round(roi * (1.0 - w[..., None]) + shadow_col * w[..., None]), 0, 255).astype(np.uint8)
    return canvas


def encode_animated_webp(frames: List[np.ndarray], durations: List[int], out_path: Path, quality: int = 93) -> int:
    """Encode native 4K animated WebP with hard 4 MiB verification & method=6 fallback."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pil_frames = [Image.fromarray(f, mode="RGB") for f in frames]
    for method in (4, 6):
        pil_frames[0].save(
            out_path,
            format="WEBP",
            save_all=True,
            append_images=pil_frames[1:],
            duration=durations,
            loop=0,
            quality=quality,
            minimize_size=True,
            method=method,
        )
        sz = out_path.stat().st_size
        print(f"  Encoded {out_path.name} (method={method}, quality={quality}, frames={len(frames)}): {sz:,} bytes ({sz/1024/1024:.2f} MiB)")
        if sz <= MAX_WEBP_BYTES:
            return sz
        print(f"  [WARN] Exceeded 4 MiB ({sz} > {MAX_WEBP_BYTES}), retrying with method=6...")
    raise RuntimeError(f"{out_path.name} still exceeded 4 MiB limit after method=6!")


def render_surface_preset(
    stages: List[np.ndarray],
    base_canvas: np.ndarray,
    center_x: int,
    top_y: int,
    target_h: int,
    shadow_y: int,
    shadow_rx: int,
    shadow_ry: int,
    pad: int,
    sparkles: List[Tuple[float, float, float, str, float]],
    stage_seq: List[int],
    durations: List[int],
    out_webp: Path,
) -> Tuple[np.ndarray, int]:
    """Render all frames for one surface+preset and export native 4K animated WebP."""
    total_ms = float(sum(durations))
    cum_ms = 0.0
    frames: List[np.ndarray] = []

    base_with_shadow = composite_shadow(base_canvas.copy(), center_x, shadow_y, shadow_rx, shadow_ry, strength=0.14)

    for i, (st_idx, dur) in enumerate(zip(stage_seq, durations)):
        phi = 2.0 * math.pi * (cum_ms / total_ms)
        cum_ms += dur

        patch, ax, ay = render_doll_frame_patch(stages[st_idx], target_h, pad, phi, sparkles)
        ph, pw = patch.shape[:2]
        bottom_y = top_y + target_h
        px0 = center_x - ax
        py0 = bottom_y - ay
        px1 = px0 + pw
        py1 = py0 + ph

        frame = base_with_shadow.copy()
        # Safe clip to canvas bounds
        cx0, cy0 = max(0, px0), max(0, py0)
        cx1, cy1 = min(CANVAS_W, px1), min(CANVAS_H, py1)
        sub_p = patch[cy0 - py0:cy1 - py0, cx0 - px0:cx1 - px0]
        pa = sub_p[..., 3:4].astype(np.float32) / 255.0
        roi = frame[cy0:cy1, cx0:cx1].astype(np.float32)
        frame[cy0:cy1, cx0:cx1] = np.clip(np.round(roi * (1.0 - pa) + sub_p[..., :3].astype(np.float32) * pa), 0, 255).astype(np.uint8)
        frames.append(frame)

    sz = encode_animated_webp(frames, durations, out_webp, quality=93)
    return frames[0], sz


# ---------------------------------------------------------------------------
# QA Previews
# ---------------------------------------------------------------------------

def save_home_qa(frame0: np.ndarray, out_path: Path) -> None:
    im = Image.fromarray(frame0, "RGB").resize((1280, 720), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    w, h = im.size
    guides = [
        (0.07, (28, 122, 70), "7% doll top"),
        (0.39, (28, 122, 70), "39% doll bottom"),
        (0.41, (190, 62, 92), "41% greeting pill top"),
        (0.46, (190, 62, 92), "46% greeting pill bottom"),
        (0.72, (74, 88, 184), "72% fade zone"),
    ]
    for yn, col, label in guides:
        y = round(yn * h)
        for x in range(0, w, 16):
            d.line([(x, y), (min(w, x + 9), y)], fill=col, width=1)
        d.text((12, max(2, y - 14)), label, fill=col)
    im.save(out_path)
    print(f"Saved Home QA: {out_path}")


def save_chat_qa(frame0: np.ndarray, out_path: Path) -> None:
    im = Image.fromarray(frame0, "RGB").resize((1280, 720), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    w, h = im.size
    # Reading column 29%-71% (2560x1440 logical viewport)
    for xn, label in [(0.29, "29% text col"), (0.71, "71% text col")]:
        x = round(xn * w)
        for y in range(0, h, 16):
            d.line([(x, y), (x, min(h, y + 9))], fill=(74, 88, 184), width=1)
        d.text((x + 6, 12), label, fill=(74, 88, 184))
    # Composer bar 85%-98%
    for yn, label in [(0.85, "85% composer top"), (0.98, "98% composer bottom")]:
        y = round(yn * h)
        for x in range(0, w, 16):
            d.line([(x, y), (min(w, x + 9), y)], fill=(190, 62, 92), width=1)
        d.text((12, max(2, y - 14)), label, fill=(190, 62, 92))
    im.save(out_path)
    print(f"Saved Chat QA: {out_path}")


def save_4k_crop_qa(frame0: np.ndarray, out_path: Path) -> None:
    """Save native 4K 1:1 pixel crop around the centered Home Fumo doll."""
    crop = frame0[100:900, 1470:2370]
    save_rgb(out_path, crop)
    print(f"Saved 4K 1:1 crop QA: {out_path} ({crop.shape[1]}x{crop.shape[0]})")


# ---------------------------------------------------------------------------
# Step 4: Plugin Files, SVGs, Theme JSONs & WCAG AA Verifier
# ---------------------------------------------------------------------------

def verify_wcag() -> None:
    print("\n=== WCAG 2.1 Contrast Verification (Kisaki Tsukiyashiro) ===")
    bg = SEEDS["background"]
    card = SEEDS["card"]
    sidebar = SEEDS["sidebar"]
    code_bg = blend_hex(bg, SEEDS["foreground"], 0.04)  # ~4% muted code block tint

    checks: List[Tuple[str, str, str, float]] = [
        ("foreground / background", SEEDS["foreground"], bg, 4.5),
        ("foreground / card", SEEDS["foreground"], card, 4.5),
        ("foreground / sidebar", SEEDS["foreground"], sidebar, 4.5),
        ("primaryForeground / primary", SEEDS["primaryForeground"], SEEDS["primary"], 4.5),
        ("codeForeground / background", SEEDS["codeForeground"], bg, 4.5),
        ("codeForeground / card", SEEDS["codeForeground"], card, 4.5),
        ("codeForeground / codeBg(4%)", SEEDS["codeForeground"], code_bg, 4.5),
        ("link / background", SEEDS["link"], bg, 4.5),
        ("link / card", SEEDS["link"], card, 4.5),
        ("success / background", SEEDS["success"], bg, 4.5),
        ("success / card", SEEDS["success"], card, 4.5),
        ("warning / background", SEEDS["warning"], bg, 4.5),
        ("warning / card", SEEDS["warning"], card, 4.5),
        ("error / background", SEEDS["error"], bg, 4.5),
        ("error / card", SEEDS["error"], card, 4.5),
    ]
    for tok, col in SYNTAX.items():
        min_r = 3.5 if tok == "comment" else 4.5
        checks.append((f"syntax.{tok} / background", col, bg, min_r))
        checks.append((f"syntax.{tok} / card", col, card, min_r))
        checks.append((f"syntax.{tok} / codeBg(4%)", col, code_bg, min_r))

    failed = []
    min_body = 999.0
    min_syn = 999.0
    for label, fg, sbg, req in checks:
        r = contrast_ratio(fg, sbg)
        ok = r >= req
        if not label.startswith("syntax."):
            min_body = min(min_body, r)
        else:
            min_syn = min(min_syn, r)
        if not ok:
            failed.append((label, fg, sbg, r, req))
        print(f"  [{'PASS' if ok else 'FAIL'}] {label:32s} {fg} on {sbg} = {r:.2f}:1 (req >= {req:.1f}:1)")

    print(f"Summary: min UI/status contrast = {min_body:.2f}:1, min syntax contrast = {min_syn:.2f}:1")
    if failed:
        raise RuntimeError(f"WCAG AA failed for {len(failed)} pairings: {failed}")


def write_plugin_files() -> None:
    PLUGIN_DIR.mkdir(parents=True, exist_ok=True)
    (PLUGIN_DIR / "assets").mkdir(exist_ok=True)
    (PLUGIN_DIR / "themes").mkdir(exist_ok=True)

    # plugin.json
    plugin_manifest = {
        "name": "fumo-plush-themes",
        "displayName": "Fumo Plush Themes",
        "version": "1.0.0",
        "description": "Soft wool-felt light-mode Fumo plushie themes with native 4K animated blinking wallpapers (Smooth 36-frame & Stop-Motion presets).",
        "logo": "assets/logo.svg",
        "suggestedPrompts": [
            "Switch to Kisaki Tsukiyashiro Fumo Smooth theme",
            "Compare Kisaki Smooth vs Stop-Motion blink presets",
            "Add Gemini and Moria Ruruka Fumo themes later",
        ],
    }
    (PLUGIN_DIR / "plugin.json").write_text(json.dumps(plugin_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # assets/logo.svg (crisp 128x128 plush badge with ~10% margin, high contrast on both modes)
    logo_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
  <rect x="14" y="14" width="100" height="100" rx="28" fill="#FAF9F4" stroke="#4A58B8" stroke-width="5"/>
  <rect x="22" y="22" width="84" height="84" rx="22" fill="none" stroke="#D99B29" stroke-width="2.5" stroke-dasharray="6 5" stroke-linecap="round"/>
  <path d="M74 36a26 26 0 1 0 18 44 22 22 0 1 1-18-44Z" fill="#4A58B8"/>
  <path d="M84 34l3.6 9.4L97 47l-9.4 3.6L84 60l-3.6-9.4L71 47l9.4-3.6Z" fill="#EEB43E"/>
  <circle cx="48" cy="82" r="6" fill="#F29DBB"/>
  <circle cx="62" cy="88" r="4.5" fill="#1D7344"/>
</svg>
"""
    (PLUGIN_DIR / "assets" / "logo.svg").write_text(logo_svg, encoding="utf-8")

    # assets/kisaki-column-stitch.svg (ZERO white fog veil! pure soft dashed plush seams!)
    column_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" preserveAspectRatio="none">
  <g fill="none" stroke-linecap="round">
    <line x1="8" y1="12" x2="8" y2="988" stroke="#7C89D6" stroke-width="2" stroke-dasharray="10 10" stroke-opacity="0.44" vector-effect="non-scaling-stroke"/>
    <line x1="16" y1="18" x2="16" y2="982" stroke="#E0A636" stroke-width="1.5" stroke-dasharray="6 14" stroke-opacity="0.30" vector-effect="non-scaling-stroke"/>
    <line x1="984" y1="18" x2="984" y2="982" stroke="#E0A636" stroke-width="1.5" stroke-dasharray="6 14" stroke-opacity="0.30" vector-effect="non-scaling-stroke"/>
    <line x1="992" y1="12" x2="992" y2="988" stroke="#7C89D6" stroke-width="2" stroke-dasharray="10 10" stroke-opacity="0.44" vector-effect="non-scaling-stroke"/>
  </g>
</svg>
"""
    (PLUGIN_DIR / "assets" / "kisaki-column-stitch.svg").write_text(column_svg, encoding="utf-8")

    # 2 Kisaki Theme JSONs (Smooth & Stop-Motion)
    themes = [
        (
            "01-kisaki-tsukiyashiro-smooth.json",
            {
                "id": "kisaki-tsukiyashiro-fumo-smooth",
                "label": "Kisaki Tsukiyashiro · Fumo Smooth",
                "mode": "light",
                "seeds": SEEDS,
                "syntax": SYNTAX,
                "wallpapers": {
                    "home": {"src": "assets/kisaki-home-smooth.webp", "rendering": "auto", "opacity": 1},
                    "chat": {"src": "assets/kisaki-chat-smooth.webp", "rendering": "auto", "opacity": 1},
                    "chatColumn": {"src": "assets/kisaki-column-stitch.svg", "rendering": "auto", "opacity": 1},
                },
            },
        ),
        (
            "02-kisaki-tsukiyashiro-stopmotion.json",
            {
                "id": "kisaki-tsukiyashiro-fumo-stopmotion",
                "label": "Kisaki Tsukiyashiro · Fumo 定格",
                "mode": "light",
                "seeds": SEEDS,
                "syntax": SYNTAX,
                "wallpapers": {
                    "home": {"src": "assets/kisaki-home-stopmotion.webp", "rendering": "auto", "opacity": 1},
                    "chat": {"src": "assets/kisaki-chat-stopmotion.webp", "rendering": "auto", "opacity": 1},
                    "chatColumn": {"src": "assets/kisaki-column-stitch.svg", "rendering": "auto", "opacity": 1},
                },
            },
        ),
    ]
    for fname, data in themes:
        p = PLUGIN_DIR / "themes" / fname
        txt = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        assert len(txt.encode("utf-8")) <= 64 * 1024, f"{fname} exceeds 64 KiB!"
        p.write_text(txt, encoding="utf-8")

    verify_wcag()

    # Sync cleanly to live Antigravity plugin directory
    if LIVE_PLUGIN_DIR.exists():
        shutil.rmtree(LIVE_PLUGIN_DIR)
    shutil.copytree(PLUGIN_DIR, LIVE_PLUGIN_DIR)
    print(f"\nSynced plugin to live directory: {LIVE_PLUGIN_DIR}")


# ---------------------------------------------------------------------------
# Main CLI
# ---------------------------------------------------------------------------

def run_qa_blink() -> None:
    print("=== Stage: qa-blink ===")
    hero_rgb = load_rgb(RAW_DIR / "kisaki_fumo_base.jpg")
    print(f"Hero base: {hero_rgb.shape[1]}x{hero_rgb.shape[0]}")
    hero_rgba, bbox = extract_fumo_cutout(hero_rgb, pad=24, keep_white_strict=True)
    print(f"Hero cutout: {hero_rgba.shape[1]}x{hero_rgba.shape[0]}, bbox={bbox}")
    save_rgba(QA_DIR / "kisaki_cutout.png", hero_rgba)

    sheet_path = find_blink_sheet()
    sheet_rgb = load_rgb(sheet_path)
    print(f"Blink sheet: {sheet_path.name} ({sheet_rgb.shape[1]}x{sheet_rgb.shape[0]})")

    stages, eye_boxes = build_blink_stages(hero_rgba, sheet_rgb)
    for i, st in enumerate(stages):
        save_rgba(QA_DIR / f"kisaki_stage_{i}.png", st)
    save_blink_qa_strip(stages, eye_boxes, QA_DIR / "kisaki_blink_qa.png")


def run_build() -> None:
    print("=== Stage: build (Native 4K 3840x2160) ===")
    stages = [np.array(Image.open(QA_DIR / f"kisaki_stage_{i}.png").convert("RGBA"), dtype=np.uint8) for i in range(4)]

    print("Preparing 4K Home & Chat backdrops...")
    home_bg = build_home_4k_bg(RAW_DIR / "kisaki_home_bg.jpg")
    chat_bg = build_chat_4k_bg()

    # Compact aura sparkles around doll (normalized to doll box, padded slightly outside silhouette)
    sparkles = [
        (-0.08, 0.14, 24, "gold", 0.0),
        (1.07, 0.18, 22, "emerald", 1.3),
        (-0.05, 0.42, 16, "sakura", 2.4),
        (1.06, 0.44, 19, "wisteria", 3.6),
        (0.06, 0.03, 15, "wisteria", 4.5),
        (0.92, 0.05, 18, "gold", 5.2),
        (1.04, 0.68, 15, "sakura", 1.9),
        (-0.04, 0.72, 14, "emerald", 3.9),
    ]

    # Home safe zone: centered x=50%, spanning y=7%–39% (151..842 px, height=691 px)
    home_top = round(CANVAS_H * 0.07)
    home_h = round(CANVAS_H * (0.39 - 0.07))
    home_cx = CANVAS_W // 2
    home_shadow_y = round(CANVAS_H * 0.388)

    # Chat safe zone: bottom-right x=84.5%, spanning y=56%–84% (1210..1814 px, height=605 px)
    chat_top = round(CANVAS_H * 0.56)
    chat_h = round(CANVAS_H * (0.84 - 0.56))
    chat_cx = round(CANVAS_W * 0.845)
    chat_shadow_y = round(CANVAS_H * 0.838)

    assets_dir = PLUGIN_DIR / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    print("\nRendering Home Smooth (36 frames, variable FPS)...")
    home_f0, _ = render_surface_preset(
        stages, home_bg, home_cx, home_top, home_h, home_shadow_y, 200, 26, 96,
        sparkles, SMOOTH_STAGES, SMOOTH_DURATIONS, assets_dir / "kisaki-home-smooth.webp",
    )
    print("\nRendering Home Stop-Motion (12 frames, low FPS)...")
    render_surface_preset(
        stages, home_bg, home_cx, home_top, home_h, home_shadow_y, 200, 26, 96,
        sparkles, STOPMOTION_STAGES, STOPMOTION_DURATIONS, assets_dir / "kisaki-home-stopmotion.webp",
    )
    print("\nRendering Chat Smooth (36 frames, variable FPS)...")
    chat_f0, _ = render_surface_preset(
        stages, chat_bg, chat_cx, chat_top, chat_h, chat_shadow_y, 175, 24, 88,
        sparkles, SMOOTH_STAGES, SMOOTH_DURATIONS, assets_dir / "kisaki-chat-smooth.webp",
    )
    print("\nRendering Chat Stop-Motion (12 frames, low FPS)...")
    render_surface_preset(
        stages, chat_bg, chat_cx, chat_top, chat_h, chat_shadow_y, 175, 24, 88,
        sparkles, STOPMOTION_STAGES, STOPMOTION_DURATIONS, assets_dir / "kisaki-chat-stopmotion.webp",
    )

    save_home_qa(home_f0, QA_DIR / "kisaki_home_layout_qa.png")
    save_chat_qa(chat_f0, QA_DIR / "kisaki_chat_layout_qa.png")
    save_4k_crop_qa(home_f0, QA_DIR / "kisaki_4k_crop_qa.png")

    write_plugin_files()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["qa-blink", "build", "plugin-only", "all"], default="all")
    args = parser.parse_args()
    if args.stage == "qa-blink":
        run_qa_blink()
    elif args.stage == "build":
        run_build()
    elif args.stage == "plugin-only":
        write_plugin_files()
    else:
        run_qa_blink()
        run_build()


if __name__ == "__main__":
    main()

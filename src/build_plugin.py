#!/usr/bin/env python3
"""
Unified plugin assembler for LumiACGN Themes (`lumiacgn-themes`).

- Generates plugin.json, assets/logo.svg, and all 7 theme JSON presets (Kisaki x2 + Ruruka A/B/C/D-Light/D-Dark)
- Runs full WCAG 2.1 AA verification across every theme
- Audits JSON sizes (<= 64 KiB), WebP sizes (<= 4 MiB), SVG XML validity & sizes (<= 512 KiB)
- Syncs cleanly to %USERPROFILE%\\.gemini\\config\\plugins\\lumiacgn-themes
- Removes obsolete `fumo-plush-themes` directory so zero duplicate presets remain
"""

from __future__ import annotations

import json
import os
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Tuple

from common.wcag import verify_theme_wcag

ROOT = Path(r"d:\GitHub\AntigravityTheme")
PLUGIN_DIR = ROOT / "plugins" / "lumiacgn-themes"
LIVE_DIR = Path(os.path.expandvars(r"%USERPROFILE%\.gemini\config\plugins\lumiacgn-themes"))
OLD_LIVE_DIR = Path(os.path.expandvars(r"%USERPROFILE%\.gemini\config\plugins\fumo-plush-themes"))

# ---------------------------------------------------------------------------
# Theme Palettes (Harmonized Sidebars + Full 18-Token Prism Syntax)
# ---------------------------------------------------------------------------

KISAKI_SEEDS = {
    "background": "#FAF9F4",
    "foreground": "#242938",
    "primary": "#4A58B8",
    "primaryForeground": "#FFFFFF",
    "codeForeground": "#1D7344",
    "sidebar": "#F3EFE2",          # User-chosen warm apricot cream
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

KISAKI_SYNTAX = {
    "comment": "#666C7E",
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

# Direction A — Classic B&W Shoujo Manga Manuscript (Light)
RURUKA_A_SEEDS = {
    "background": "#F7F5F0",
    "foreground": "#16141A",
    "primary": "#B01957",
    "primaryForeground": "#FFFFFF",
    "codeForeground": "#18643D",
    "sidebar": "#ECE7DC",          # Warm vintage manuscript paper
    "card": "#FFFFFF",
    "homeGlow": "#B019571F",
    "border": "#16141A24",
    "cardBorder": "#16141A36",
    "link": "#8F1447",
    "success": "#18643D",
    "warning": "#8A5200",
    "error": "#AD1E47",
    "sidebarStrong": "#E0D9CA",
    "cardStrong": "#FFFFFF",
    "borderStrong": "#16141A48",
    "cardBorderStrong": "#16141A66",
}

RURUKA_A_SYNTAX = {
    "comment": "#666068",
    "punctuation": "#3A3540",
    "property": "#2A4492",
    "deleted": "#A81E47",
    "inserted": "#18643D",
    "tag": "#961E56",
    "constant": "#8A4500",
    "number": "#8A4F00",
    "string": "#1A6440",
    "attrName": "#4C349E",
    "builtin": "#6E289E",
    "operator": "#34304A",
    "variable": "#201C28",
    "attrValue": "#176054",
    "keyword": "#8F1447",
    "function": "#2A4492",
    "className": "#7E3A12",
    "regex": "#9E1F54",
}

# Direction B — Midnight Gothic Selective-Color-Pop Manga (Dark)
RURUKA_B_SEEDS = {
    "background": "#111016",
    "foreground": "#F2EFF7",
    "primary": "#C92464",          # Luminous ruby heart (5.5:1 with #FFFFFF)
    "primaryForeground": "#FFFFFF",
    "codeForeground": "#7CE0B6",
    "sidebar": "#191624",          # Deep obsidian-amethyst
    "card": "#1C1926",
    "homeGlow": "#D9A74A38",
    "border": "#D9A74A30",
    "cardBorder": "#D9A74A46",
    "link": "#F487B4",
    "success": "#74DBA8",
    "warning": "#EAC16A",
    "error": "#F47E9E",
    "sidebarStrong": "#231E34",
    "cardStrong": "#252034",
    "borderStrong": "#D9A74A5A",
    "cardBorderStrong": "#E0307478",
}

RURUKA_B_SYNTAX = {
    "comment": "#A49AB8",
    "punctuation": "#CFC7DE",
    "property": "#BFA4FC",
    "deleted": "#F484A4",
    "inserted": "#7CE0B6",
    "tag": "#F48BB4",
    "constant": "#F0C872",
    "number": "#F0C872",
    "string": "#8CE2BE",
    "attrName": "#D0B4FC",
    "builtin": "#D6A8FF",
    "operator": "#E2D0F4",
    "variable": "#EAE4F4",
    "attrValue": "#8CDAD4",
    "keyword": "#F482B2",
    "function": "#BFA4FC",
    "className": "#F2CA7A",
    "regex": "#F6A2BC",
}

# Direction C — Amethyst × Magenta Duotone Special Issue (Light)
RURUKA_C_SEEDS = {
    "background": "#F9F6FB",
    "foreground": "#1E1728",
    "primary": "#7432CC",
    "primaryForeground": "#FFFFFF",
    "codeForeground": "#B41E5C",
    "sidebar": "#ECE4F7",          # Soft lilac risograph paper
    "card": "#FFFFFF",
    "homeGlow": "#7432CC26",
    "border": "#7432CC28",
    "cardBorder": "#7432CC40",
    "link": "#6024B8",
    "success": "#186442",
    "warning": "#8A5000",
    "error": "#B41E5C",
    "sidebarStrong": "#E0D3F2",
    "cardStrong": "#FFFFFF",
    "borderStrong": "#7432CC52",
    "cardBorderStrong": "#CC226866",
}

RURUKA_C_SYNTAX = {
    "comment": "#695D7A",
    "punctuation": "#403452",
    "property": "#6024B8",
    "deleted": "#B41E5C",
    "inserted": "#186442",
    "tag": "#BA1E60",
    "constant": "#8A4400",
    "number": "#8A4C00",
    "string": "#1A6444",
    "attrName": "#7432CC",
    "builtin": "#542CB0",
    "operator": "#483078",
    "variable": "#261E34",
    "attrValue": "#186058",
    "keyword": "#7432CC",
    "function": "#BA1E60",
    "className": "#863814",
    "regex": "#A81E56",
}

# Gemini Direction 1 — Starlight Nebula (Dark · Prismatic Deep Space)
GEMINI_NEBULA_SEEDS = {
    "background": "#0C0B1C",
    "foreground": "#F0EEFF",
    "primary": "#6A5AE0",
    "primaryForeground": "#FFFFFF",
    "codeForeground": "#5CE8FF",
    "sidebar": "#14122B",          # Harmonized twilight indigo
    "card": "#181633",
    "homeGlow": "#6F8CFF40",
    "border": "#38E8FF2A",
    "cardBorder": "#D66BFF42",
    "link": "#72D8FF",
    "success": "#6EEBA8",
    "warning": "#FFD059",          # Amber-gold heterochromia eye
    "error": "#FF78B0",            # Rose-pink heterochromia eye
    "sidebarStrong": "#1E1A3E",
    "cardStrong": "#221E44",
    "borderStrong": "#38E8FF5C",
    "cardBorderStrong": "#FF4D9E6E",
}

GEMINI_NEBULA_SYNTAX = {
    "comment": "#9C96C2",
    "punctuation": "#CAC4EC",
    "property": "#7CE4FF",
    "deleted": "#FF80B4",
    "inserted": "#6EEBA8",
    "tag": "#FF8CC2",
    "constant": "#FFD059",
    "number": "#FFCF66",
    "string": "#7DF0BA",
    "attrName": "#BFA8FF",
    "builtin": "#DF98FF",
    "operator": "#E2CCFF",
    "variable": "#EAE6FF",
    "attrValue": "#72E6E2",
    "keyword": "#D894FF",
    "function": "#72CCFF",
    "className": "#FFD476",
    "regex": "#FF9CC6",
}

# Gemini Direction 2 — Aurora Prism (Light · Iridescent Starlight Opal)
GEMINI_PRISM_SEEDS = {
    "background": "#F7F5FF",
    "foreground": "#1D1936",
    "primary": "#5648CC",
    "primaryForeground": "#FFFFFF",
    "codeForeground": "#B81D66",
    "sidebar": "#EAE5FA",          # Harmonized lavender mist
    "card": "#FFFFFF",
    "homeGlow": "#6F8CFF2E",
    "border": "#5648CC26",
    "cardBorder": "#B81D6632",
    "link": "#3E38B8",
    "success": "#0E6B4A",
    "warning": "#8A5400",          # Deep amber-gold (WCAG AA)
    "error": "#B81D60",            # Deep rose-magenta (WCAG AA)
    "sidebarStrong": "#DED6F5",
    "cardStrong": "#FFFFFF",
    "borderStrong": "#5648CC50",
    "cardBorderStrong": "#B81D6660",
}

GEMINI_PRISM_SYNTAX = {
    "comment": "#625C82",
    "punctuation": "#3A345C",
    "property": "#3A34B8",
    "deleted": "#B81D60",
    "inserted": "#0E6B4A",
    "tag": "#B41C68",
    "constant": "#8A4A00",
    "number": "#8A5200",
    "string": "#0E6B4A",
    "attrName": "#6E28BE",
    "builtin": "#5430B8",
    "operator": "#343C8A",
    "variable": "#221E40",
    "attrValue": "#0B6678",
    "keyword": "#7428BA",
    "function": "#1460A8",
    "className": "#8A4010",
    "regex": "#AE1A5E",
}


def build_logo_svg() -> str:
    """High-contrast 128x128 LumiACGN brand emblem (~10% margin, clean on Light & Dark UI)."""
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
  <defs>
    <linearGradient id="lumiGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#5E6AD2"/>
      <stop offset="55%" stop-color="#7B3FD4"/>
      <stop offset="100%" stop-color="#D42A6E"/>
    </linearGradient>
  </defs>
  <rect x="14" y="14" width="100" height="100" rx="26" fill="#FAF9F4" stroke="url(#lumiGrad)" stroke-width="5"/>
  <rect x="22" y="22" width="84" height="84" rx="20" fill="none" stroke="#1E1728" stroke-width="1.8" stroke-dasharray="6 5" stroke-opacity="0.35"/>
  <path d="M64 28l8.8 24.2L97 61l-24.2 8.8L64 94l-8.8-24.2L31 61l24.2-8.8Z" fill="url(#lumiGrad)"/>
  <circle cx="64" cy="61" r="7" fill="#FAF9F4"/>
  <circle cx="88" cy="36" r="5" fill="#E0A636"/>
  <circle cx="40" cy="86" r="4.5" fill="#1D7344"/>
</svg>
"""


def write_themes_and_manifest() -> List[Path]:
    themes_dir = PLUGIN_DIR / "themes"
    themes_dir.mkdir(parents=True, exist_ok=True)
    (PLUGIN_DIR / "assets").mkdir(parents=True, exist_ok=True)

    manifest = {
        "name": "lumiacgn-themes",
        "displayName": "LumiACGN Themes",
        "version": "1.0.0",
        "author": {"name": "LumiACGN", "url": "https://github.com/LumiACGN"},
        "homepage": "https://github.com/LumiACGN/agy-theme-lumiacgn",
        "repository": {"type": "git", "url": "https://github.com/LumiACGN/agy-theme-lumiacgn.git"},
        "description": "Handcrafted 4K ACGN themes for Antigravity — fluffy animated Fumo plushies (Kisaki Tsukiyashiro), expressive Magical Girl B&W Manga (Moria Ruruka), and ultra-vibrant starry Gemini constellation themes, calibrated for 27\" 4K displays.",
        "logo": "assets/logo.svg",
        "suggestedPrompts": [
            "Preview Gemini Starlight Nebula dark theme",
            "Switch to Moria Ruruka Gothic Dark manga theme",
            "Compare Kisaki Fumo Smooth vs Stop-Motion presets",
        ],
    }
    (PLUGIN_DIR / "plugin.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (PLUGIN_DIR / "assets" / "logo.svg").write_text(build_logo_svg(), encoding="utf-8")

    # Clean old theme files in source plugin dir before writing fresh 7 presets
    for old_f in themes_dir.glob("*.json"):
        old_f.unlink()

    presets: List[Tuple[str, Dict]] = [
        (
            "01-kisaki-fumo-smooth.json",
            {
                "id": "kisaki-fumo-smooth",
                "label": "Kisaki Tsukiyashiro · Fumo Smooth",
                "mode": "light",
                "seeds": KISAKI_SEEDS,
                "syntax": KISAKI_SYNTAX,
                "wallpapers": {
                    "home": {"src": "assets/kisaki/home-smooth.webp", "rendering": "auto", "opacity": 1},
                    "chat": {"src": "assets/kisaki/chat-smooth.webp", "rendering": "auto", "opacity": 1},
                    "chatColumn": {"src": "assets/kisaki/column-stitch.svg", "rendering": "auto", "opacity": 1},
                },
            },
        ),
        (
            "02-kisaki-fumo-stopmotion.json",
            {
                "id": "kisaki-fumo-stopmotion",
                "label": "Kisaki Tsukiyashiro · Fumo 定格",
                "mode": "light",
                "seeds": KISAKI_SEEDS,
                "syntax": KISAKI_SYNTAX,
                "wallpapers": {
                    "home": {"src": "assets/kisaki/home-stopmotion.webp", "rendering": "auto", "opacity": 1},
                    "chat": {"src": "assets/kisaki/chat-stopmotion.webp", "rendering": "auto", "opacity": 1},
                    "chatColumn": {"src": "assets/kisaki/column-stitch.svg", "rendering": "auto", "opacity": 1},
                },
            },
        ),
        (
            "03-ruruka-manga-manuscript.json",
            {
                "id": "ruruka-manga-manuscript",
                "label": "Moria Ruruka · 漫画原稿刊",
                "mode": "light",
                "seeds": RURUKA_A_SEEDS,
                "syntax": RURUKA_A_SYNTAX,
                "wallpapers": {
                    "home": {"src": "assets/ruruka/manga-a-home.webp", "rendering": "auto", "opacity": 1},
                    "chat": {"src": "assets/ruruka/manga-a-chat.webp", "rendering": "auto", "opacity": 1},
                    "chatColumn": {"src": "assets/ruruka/manga-a-column.svg", "rendering": "auto", "opacity": 1},
                },
            },
        ),
        (
            "04-ruruka-manga-gothic.json",
            {
                "id": "ruruka-manga-gothic",
                "label": "Moria Ruruka · 暗夜哥特漫",
                "mode": "dark",
                "seeds": RURUKA_B_SEEDS,
                "syntax": RURUKA_B_SYNTAX,
                "wallpapers": {
                    "home": {"src": "assets/ruruka/manga-b-home.webp", "rendering": "auto", "opacity": 1},
                    "chat": {"src": "assets/ruruka/manga-b-chat.webp", "rendering": "auto", "opacity": 1},
                    "chatColumn": {"src": "assets/ruruka/manga-b-column.svg", "rendering": "auto", "opacity": 1},
                },
            },
        ),
        (
            "05-ruruka-manga-duotone.json",
            {
                "id": "ruruka-manga-duotone",
                "label": "Moria Ruruka · 双色特装版",
                "mode": "light",
                "seeds": RURUKA_C_SEEDS,
                "syntax": RURUKA_C_SYNTAX,
                "wallpapers": {
                    "home": {"src": "assets/ruruka/manga-c-home.webp", "rendering": "auto", "opacity": 1},
                    "chat": {"src": "assets/ruruka/manga-c-chat.webp", "rendering": "auto", "opacity": 1},
                    "chatColumn": {"src": "assets/ruruka/manga-c-column.svg", "rendering": "auto", "opacity": 1},
                },
            },
        ),
        (
            "06-ruruka-manga-dual-light.json",
            {
                "id": "ruruka-manga-dual-light",
                "label": "Moria Ruruka · 昼夜双生漫",
                "mode": "light",
                "seeds": RURUKA_A_SEEDS,
                "syntax": RURUKA_A_SYNTAX,
                "wallpapers": {
                    "home": {"src": "assets/ruruka/manga-a-home.webp", "rendering": "auto", "opacity": 1},
                    "chat": {"src": "assets/ruruka/manga-a-chat.webp", "rendering": "auto", "opacity": 1},
                    "chatColumn": {"src": "assets/ruruka/manga-a-column.svg", "rendering": "auto", "opacity": 1},
                },
            },
        ),
        (
            "07-ruruka-manga-dual-dark.json",
            {
                "id": "ruruka-manga-dual-dark",
                "label": "Moria Ruruka · 昼夜双生漫",
                "mode": "dark",
                "seeds": RURUKA_B_SEEDS,
                "syntax": RURUKA_B_SYNTAX,
                "wallpapers": {
                    "home": {"src": "assets/ruruka/manga-b-home.webp", "rendering": "auto", "opacity": 1},
                    "chat": {"src": "assets/ruruka/manga-b-chat.webp", "rendering": "auto", "opacity": 1},
                    "chatColumn": {"src": "assets/ruruka/manga-b-column.svg", "rendering": "auto", "opacity": 1},
                },
            },
        ),
        (
            "08-gemini-starlight-nebula.json",
            {
                "id": "gemini-starlight-nebula",
                "label": "Gemini · 霓虹星穹",
                "mode": "dark",
                "seeds": GEMINI_NEBULA_SEEDS,
                "syntax": GEMINI_NEBULA_SYNTAX,
                "wallpapers": {
                    "home": {"src": "assets/gemini/nebula-home.webp", "rendering": "auto", "opacity": 1},
                    "chat": {"src": "assets/gemini/nebula-chat.webp", "rendering": "auto", "opacity": 1},
                    "chatColumn": {"src": "assets/gemini/nebula-column.svg", "rendering": "auto", "opacity": 1},
                },
            },
        ),
        (
            "09-gemini-aurora-prism.json",
            {
                "id": "gemini-aurora-prism",
                "label": "Gemini · 极光棱镜",
                "mode": "light",
                "seeds": GEMINI_PRISM_SEEDS,
                "syntax": GEMINI_PRISM_SYNTAX,
                "wallpapers": {
                    "home": {"src": "assets/gemini/prism-home.webp", "rendering": "auto", "opacity": 1},
                    "chat": {"src": "assets/gemini/prism-chat.webp", "rendering": "auto", "opacity": 1},
                    "chatColumn": {"src": "assets/gemini/prism-column.svg", "rendering": "auto", "opacity": 1},
                },
            },
        ),
        (
            "10-gemini-twin-stars-light.json",
            {
                "id": "gemini-twin-stars-light",
                "label": "Gemini · 双子星辉",
                "mode": "light",
                "seeds": GEMINI_PRISM_SEEDS,
                "syntax": GEMINI_PRISM_SYNTAX,
                "wallpapers": {
                    "home": {"src": "assets/gemini/prism-home.webp", "rendering": "auto", "opacity": 1},
                    "chat": {"src": "assets/gemini/prism-chat.webp", "rendering": "auto", "opacity": 1},
                    "chatColumn": {"src": "assets/gemini/prism-column.svg", "rendering": "auto", "opacity": 1},
                },
            },
        ),
        (
            "11-gemini-twin-stars-dark.json",
            {
                "id": "gemini-twin-stars-dark",
                "label": "Gemini · 双子星辉",
                "mode": "dark",
                "seeds": GEMINI_NEBULA_SEEDS,
                "syntax": GEMINI_NEBULA_SYNTAX,
                "wallpapers": {
                    "home": {"src": "assets/gemini/nebula-home.webp", "rendering": "auto", "opacity": 1},
                    "chat": {"src": "assets/gemini/nebula-chat.webp", "rendering": "auto", "opacity": 1},
                    "chatColumn": {"src": "assets/gemini/nebula-column.svg", "rendering": "auto", "opacity": 1},
                },
            },
        ),
    ]

    print("=== WCAG 2.1 AA Verification ===")
    written: List[Path] = []
    for fname, data in presets:
        verify_theme_wcag(data["label"], data["mode"], data["seeds"], data["syntax"], verbose=False)
        out_p = themes_dir / fname
        txt = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        assert len(txt.encode("utf-8")) <= 64 * 1024, f"{fname} exceeds 64 KiB!"
        out_p.write_text(txt, encoding="utf-8")
        written.append(out_p)
    return written


def audit_bundle(written_themes: List[Path]) -> None:
    print("\n=== Bundle & Asset Integrity Audit ===")
    seen_ids = set()
    seen_label_modes = set()
    for tf in written_themes:
        data = json.loads(tf.read_text(encoding="utf-8"))
        assert data["id"] not in seen_ids, f"Duplicate id: {data['id']}"
        seen_ids.add(data["id"])
        lm = (data["mode"], data["label"])
        assert lm not in seen_label_modes, f"Duplicate (mode, label): {lm}"
        seen_label_modes.add(lm)
        for surf, cfg in data["wallpapers"].items():
            ap = PLUGIN_DIR / cfg["src"]
            assert ap.is_file(), f"Missing asset for {tf.name} {surf}: {ap}"
            sz = ap.stat().st_size
            if ap.suffix.lower() == ".svg":
                assert sz <= 512 * 1024, f"SVG too large: {ap.name} ({sz} B)"
                ET.fromstring(ap.read_text(encoding="utf-8"))
            else:
                assert sz <= 4 * 1024 * 1024, f"Image too large: {ap.name} ({sz} B)"
    # Verify logo.svg too
    logo_p = PLUGIN_DIR / "assets" / "logo.svg"
    ET.fromstring(logo_p.read_text(encoding="utf-8"))
    print(f"Verified {len(written_themes)} theme JSONs, all referenced WebPs <= 4 MiB, all SVGs valid XML <= 512 KiB.")


def sync_live() -> None:
    if LIVE_DIR.exists():
        shutil.rmtree(LIVE_DIR)
    shutil.copytree(PLUGIN_DIR, LIVE_DIR)
    print(f"\nSynced plugin to live directory: {LIVE_DIR}")
    if OLD_LIVE_DIR.exists():
        shutil.rmtree(OLD_LIVE_DIR)
        print(f"Removed legacy plugin directory: {OLD_LIVE_DIR}")


def main() -> None:
    written = write_themes_and_manifest()
    audit_bundle(written)
    sync_live()


if __name__ == "__main__":
    main()

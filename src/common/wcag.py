"""WCAG 2.1 contrast verification utilities for Antigravity light and dark themes."""

from __future__ import annotations

from typing import Dict, List, Tuple


def hex_to_rgb(h: str) -> Tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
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
    r = round(br * (1.0 - alpha) + fr * alpha)
    g = round(bg_ * (1.0 - alpha) + fg_ * alpha)
    b = round(bb * (1.0 - alpha) + fb * alpha)
    return f"#{r:02X}{g:02X}{b:02X}"


def verify_theme_wcag(
    name: str,
    mode: str,
    seeds: Dict[str, str],
    syntax: Dict[str, str],
    verbose: bool = False,
) -> Tuple[float, float]:
    """
    Verify all core UI, status, and Prism syntax pairings meet WCAG 2.1 AA thresholds.
    Returns (min_ui_contrast, min_syntax_contrast). Raises RuntimeError on any failure.
    """
    bg = seeds["background"]
    card = seeds["card"]
    sidebar = seeds["sidebar"]
    sidebar_strong = seeds.get("sidebarStrong", sidebar)
    card_strong = seeds.get("cardStrong", card)
    # Code blocks sit on ~4% translucent muted tint over background
    code_bg = blend_hex(bg, seeds["foreground"], 0.04)

    checks: List[Tuple[str, str, str, float]] = [
        ("foreground / background", seeds["foreground"], bg, 4.5),
        ("foreground / card", seeds["foreground"], card, 4.5),
        ("foreground / cardStrong", seeds["foreground"], card_strong, 4.5),
        ("foreground / sidebar", seeds["foreground"], sidebar, 4.5),
        ("foreground / sidebarStrong", seeds["foreground"], sidebar_strong, 4.5),
        ("primaryForeground / primary", seeds["primaryForeground"], seeds["primary"], 4.5),
        ("codeForeground / background", seeds["codeForeground"], bg, 4.5),
        ("codeForeground / card", seeds["codeForeground"], card, 4.5),
        ("codeForeground / codeBg(4%)", seeds["codeForeground"], code_bg, 4.5),
        ("link / background", seeds["link"], bg, 4.5),
        ("link / card", seeds["link"], card, 4.5),
        ("success / background", seeds["success"], bg, 4.5),
        ("success / card", seeds["success"], card, 4.5),
        ("warning / background", seeds["warning"], bg, 4.5),
        ("warning / card", seeds["warning"], card, 4.5),
        ("error / background", seeds["error"], bg, 4.5),
        ("error / card", seeds["error"], card, 4.5),
    ]
    for tok, col in syntax.items():
        min_r = 3.5 if tok == "comment" else 4.5
        checks.append((f"syntax.{tok} / background", col, bg, min_r))
        checks.append((f"syntax.{tok} / card", col, card, min_r))
        checks.append((f"syntax.{tok} / codeBg(4%)", col, code_bg, min_r))

    failed = []
    min_ui = 999.0
    min_syn = 999.0
    for label, fg, sbg, req in checks:
        r = contrast_ratio(fg, sbg)
        ok = r >= req
        if label.startswith("syntax."):
            min_syn = min(min_syn, r)
        else:
            min_ui = min(min_ui, r)
        if not ok:
            failed.append((label, fg, sbg, round(r, 2), req))
        if verbose or not ok:
            print(f"  [{'PASS' if ok else 'FAIL'}] {label:32s} {fg} on {sbg} = {r:.2f}:1 (req >= {req:.1f}:1)")

    print(f"[WCAG {'PASS' if not failed else 'FAIL'}] {name} ({mode}): min_ui={min_ui:.2f}:1, min_syntax={min_syn:.2f}:1")
    if failed:
        raise RuntimeError(f"WCAG AA failed for {name}: {failed}")
    return min_ui, min_syn

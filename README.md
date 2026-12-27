# LumiACGN Themes for Antigravity

Handcrafted **native 4K (`3840×2160`)** ACGN UI theme plugin for Antigravity, calibrated for 27-inch 4K monitors (`150%` DPI / `2560×1440` logical CSS viewport). Every color palette is verified against **WCAG 2.1 AA** contrast thresholds across body text, sidebars, cards, status tokens, and all 18 Prism syntax tokens.

## Included Themes (11 Presets)

| Preset Label | Mode | Character / Style | Sidebar | Wallpaper / Motion |
| :--- | :---: | :--- | :---: | :--- |
| **Kisaki Tsukiyashiro · Fumo Smooth** | `light` | Fluffy Fumo plushie (warm wool-felt) | `#F3EFE2` (暖杏奶油) | 4K animated WebP (36-frame variable-FPS blink) + dashed stitch SVG |
| **Kisaki Tsukiyashiro · Fumo 定格** | `light` | Fluffy Fumo plushie (stop-motion) | `#F3EFE2` (暖杏奶油) | 4K animated WebP (12-frame stop-motion blink) + dashed stitch SVG |
| **Moria Ruruka · 漫画原稿刊** | `light` | B&W shoujo manga manuscript (G-pen + 45° screentone) | `#ECE7DC` (原稿米纸) | 4K crisp halftone panels + animated SVG crop-mark frame |
| **Moria Ruruka · 暗夜哥特漫** | `dark` | Midnight gothic manga (selective violet/ruby pop + magic circles) | `#191624` (暗夜紫墨) | 4K dark screentone panels + rotating SVG magic sigils |
| **Moria Ruruka · 双色特装版** | `light` | Japanese 2-color risograph (`二色刷り`: amethyst × magenta) | `#ECE4F7` (浅丁香纸) | 4K offset dual-halftone panels + pulsing SVG star bursts |
| **Moria Ruruka · 昼夜双生漫** | `light` + `dark` | Paired day/night registration (Manuscript Light + Gothic Dark) | `#ECE7DC` / `#191624` | Reuses Direction A & B 4K assets with zero duplication |
| **Gemini · 霓虹星穹** | `dark` | Ultra-vibrant starry bishoujo × Gemini constellation (Castor/Pollux) | `#14122B` (深空暮蓝) | 4K prismatic nebula + full-body cutout + orbiting star SVG |
| **Gemini · 极光棱镜** | `light` | Iridescent daylight aurora × Gemini twin stars | `#EAE5FA` (浅薰衣草) | 4K opal aurora + heterochromia cards + twinkling star SVG |
| **Gemini · 双子星辉** | `light` + `dark` | Paired Castor (Light) + Pollux (Dark) twin editions | `#EAE5FA` / `#14122B` | Reuses Aurora Prism & Starlight Nebula 4K assets |

## Previews

| Surface | Home (`3840×2160`) | Chat (`3840×2160`) |
| :--- | :---: | :---: |
| **Kisaki Fumo** | ![Kisaki Home](docs/previews/kisaki-home.png) | ![Kisaki Chat](docs/previews/kisaki-chat.png) |
| **Ruruka · 漫画原稿刊 (A)** | ![Ruruka A Home](docs/previews/ruruka-a-home.png) | ![Ruruka A Chat](docs/previews/ruruka-a-chat.png) |
| **Ruruka · 暗夜哥特漫 (B)** | ![Ruruka B Home](docs/previews/ruruka-b-home.png) | ![Ruruka B Chat](docs/previews/ruruka-b-chat.png) |
| **Ruruka · 双色特装版 (C)** | ![Ruruka C Home](docs/previews/ruruka-c-home.png) | ![Ruruka C Chat](docs/previews/ruruka-c-chat.png) |
| **Gemini · 霓虹星穹 (Dark)** | ![Gemini Nebula Home](docs/previews/gemini-nebula-home.png) | ![Gemini Nebula Chat](docs/previews/gemini-nebula-chat.png) |
| **Gemini · 极光棱镜 (Light)** | ![Gemini Prism Home](docs/previews/gemini-prism-home.png) | ![Gemini Prism Chat](docs/previews/gemini-prism-chat.png) |

## Install

### Windows (PowerShell)
```powershell
git clone https://github.com/LumiACGN/agy-theme-lumiacgn.git
cd agy-theme-lumiacgn
.\install.ps1
```

### macOS / Linux
```bash
git clone https://github.com/LumiACGN/agy-theme-lumiacgn.git
cd agy-theme-lumiacgn
chmod +x install.sh && ./install.sh
```

Then open **Plugins → LumiACGN Themes** and click **Apply** on any theme card (or switch anytime under **Settings > Appearance > Preset**).

## Repository Structure

```text
agy-theme-lumiacgn/
├── install.ps1 / install.sh          # One-step installers (auto-clean legacy fumo-plush-themes)
├── docs/previews/                    # Lightweight 1280×720 README preview renders
├── plugins/lumiacgn-themes/          # Ready-to-install Antigravity plugin bundle
│   ├── plugin.json
│   ├── README.md
│   ├── assets/
│   │   ├── logo.svg
│   │   ├── kisaki/                   # 4K animated WebPs + plush-stitch chatColumn SVG
│   │   ├── ruruka/                   # 4K manga WebPs + animated vector chatColumn SVGs
│   │   └── gemini/                   # 4K starry constellation WebPs + prism orbit SVGs
│   └── themes/                       # 11 theme JSONs (<= 64 KiB each)
└── src/                              # Modular Python build pipeline
    ├── common/
    │   ├── wcag.py                   # Automated WCAG 2.1 AA contrast verifier
    │   └── manga_fx.py               # 4K G-pen ink, 45° halftone, selective pop & vector FX
    ├── build_kisaki.py               # Kisaki Fumo ECC blink-fusion & animated WebP builder
    ├── build_ruruka_manga.py         # Ruruka 4K manga wallpaper & animated SVG generator
    ├── build_gemini_starlight.py     # Gemini 4K starry constellation wallpaper & SVG generator
    └── build_plugin.py               # Manifest, theme JSON generator, WCAG gate & live sync
```

## Rebuild From Source

Requires Python 3.10+ with `pillow` (WebP anim/mux), `opencv-python`, and `numpy`:

```powershell
$env:PYTHONPATH = "src"
python src/build_ruruka_manga.py   # Regenerate Ruruka 4K manga wallpapers & SVGs
python src/build_plugin.py         # Regenerate JSONs, run WCAG AA + integrity audit & sync live
```

## Notes & Design Principles
- **Zero thick fog veils**: `chatColumn` SVGs use `fill="none"` with razor-sharp dashed seams / crop marks / rotating sigils (`vector-effect="non-scaling-stroke"` and nested aspect-locked `<svg>` corners).
- **Safe-zone alignment**: Home hero sits in `y=6.5%–39.5%` (above the `41%–46%` greeting pill) with smooth lower fade by `y=72%–84%`. Chat artwork stays in the outer strips so the reading column (`26%–74%`) and composer (`85%–98%`) stay completely readable.
- **Asset limits respected**: Every `.webp` is `<= 4 MiB`, every `.svg` is valid XML `<= 512 KiB`, and every `.json` is `<= 64 KiB`.
- **Character artwork disclaimer**: Character designs and user-supplied reference illustrations belong to their respective creators; this repository packages personal UI themes and tooling.

## License

MIT + NO CLAUDE License (MITNC-1.0) — see [LICENSE](LICENSE) for plugin manifests, scripts, and tooling. Third-party character designs and artwork remain the property of their respective creators.

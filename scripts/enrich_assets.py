#!/usr/bin/env python3
"""Enrich gallery/<slug>/assets/ with measurement-driven visual assets:
- Env packages: palette-sheet.png, material-ramp.png, ui-kit.svg, ui-kit.png
- Character packages: proportion-guide.svg, proportion-guide.png
Updates skill.json (`files` and `tiers.assets`) accordingly.
"""
from __future__ import annotations

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1] / "gallery"


def _hex_to_rgb(h: str, fallback: tuple[int, int, int] = (128, 128, 128)) -> tuple[int, int, int]:
    if not h or not isinstance(h, str):
        return fallback
    h = h.strip().lstrip("#")
    if len(h) != 6:
        return fallback
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return fallback


def _luminance(rgb: tuple[int, int, int]) -> float:
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


def _blend(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(round(c1[i] * (1.0 - t) + c2[i] * t)) for i in range(3))


def _text_color(bg: tuple[int, int, int]) -> tuple[int, int, int]:
    return (24, 24, 28) if _luminance(bg) > 145 else (245, 245, 248)


def _font(size: int) -> ImageFont.ImageFont:
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def build_palette_sheet(tokens: dict, out_path: Path) -> None:
    pal = tokens.get("palette_hex") or tokens.get("palette") or {}
    if isinstance(pal, list):
        pal = {item.get("role", f"color_{i}"): item.get("hex", "#808080") for i, item in enumerate(pal)}
    items = list(pal.items())[:7]
    if not items:
        return

    w, h = 980, 220
    img = Image.new("RGB", (w, h), (22, 24, 29))
    draw = ImageDraw.Draw(img)
    title_font = _font(18)
    label_font = _font(14)
    hex_font = _font(13)

    game = tokens.get("game") or tokens.get("slug") or "Game Style"
    draw.text((24, 16), f"{game} — Extracted Palette", fill=(240, 242, 246), font=title_font)

    pad = 24
    gap = 12
    card_w = (w - pad * 2 - gap * (len(items) - 1)) // len(items)
    for idx, (role, hex_val) in enumerate(items):
        x0 = pad + idx * (card_w + gap)
        y0 = 54
        y1 = 166
        rgb = _hex_to_rgb(hex_val)
        draw.rounded_rectangle([x0, y0, x0 + card_w, y1], radius=10, fill=rgb, outline=(255, 255, 255, 60), width=1)
        draw.text((x0 + 6, y1 + 10), str(role)[:12], fill=(210, 214, 222), font=label_font)
        draw.text((x0 + 6, y1 + 29), str(hex_val).upper(), fill=(155, 162, 175), font=hex_font)

    img.save(out_path)


def build_material_ramp(lights: dict, tokens: dict, out_path: Path) -> None:
    pal = tokens.get("palette_hex") or {}
    shadow = _hex_to_rgb(pal.get("shadow", "#4a5568"))
    highlight = _hex_to_rgb(pal.get("highlight", "#edf2f7"))
    accent = _hex_to_rgb(pal.get("accent", "#68d391"))
    sky = _hex_to_rgb(pal.get("sky", "#63b3ed"))
    foliage = _hex_to_rgb(pal.get("foliage", "#48bb78"))
    terrain = _hex_to_rgb(pal.get("terrain", "#a0aec0"))

    cel_bands = int((lights.get("shading") or {}).get("cel_bands") or 3)
    cel_bands = max(2, min(6, cel_bands))

    w, h = 840, 320
    img = Image.new("RGB", (w, h), (20, 22, 27))
    draw = ImageDraw.Draw(img)
    f_title = _font(18)
    f_sub = _font(13)

    game = lights.get("meta", {}).get("game") or tokens.get("game") or "Style"
    draw.text((24, 16), f"{game} — {cel_bands}-Band Cel & Material Ramp", fill=(242, 244, 248), font=f_title)

    rows = [
        ("Terrain", terrain),
        ("Foliage", foliage),
        ("Sky", sky),
        ("Accent", accent),
    ]
    bar_x0, bar_x1 = 130, w - 28
    bar_w = bar_x1 - bar_x0
    for r_idx, (label, base) in enumerate(rows):
        y0 = 60 + r_idx * 60
        y1 = y0 + 42
        draw.text((24, y0 + 12), label, fill=(215, 220, 230), font=f_sub)
        step_w = bar_w / cel_bands
        for b in range(cel_bands):
            t = b / max(1, cel_bands - 1)
            if t < 0.5:
                col = _blend(shadow, base, t * 2.0)
            else:
                col = _blend(base, highlight, (t - 0.5) * 2.0)
            sx0 = int(bar_x0 + b * step_w)
            sx1 = int(bar_x0 + (b + 1) * step_w) - 3
            draw.rounded_rectangle([sx0, y0, sx1, y1], radius=6, fill=col)

    img.save(out_path)


def build_ui_kit(lights: dict, tokens: dict, svg_path: Path, png_path: Path) -> None:
    pal = tokens.get("palette_hex") or {}
    bg = pal.get("shadow", "#2b303a")
    panel = pal.get("sky", "#4a6572")
    accent = pal.get("accent", "#7cc47f")
    highlight = pal.get("highlight", "#f4f6f0")
    terrain = pal.get("terrain", "#7d938a")
    foliage = pal.get("foliage", "#99b87c")
    game = lights.get("meta", {}).get("game") or tokens.get("game") or "Game"

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="420" viewBox="0 0 840 420">
  <rect width="840" height="420" rx="16" fill="{bg}"/>
  <rect x="16" y="16" width="808" height="388" rx="12" fill="none" stroke="{highlight}" stroke-opacity="0.25" stroke-width="2"/>
  <text x="36" y="54" fill="{highlight}" font-family="DejaVu Sans, Arial, sans-serif" font-size="20" font-weight="bold">{game} — UI Kit</text>

  <!-- Health & Stamina Bars -->
  <text x="36" y="96" fill="{highlight}" fill-opacity="0.8" font-family="DejaVu Sans, Arial, sans-serif" font-size="13">HP / STAMINA GAUGE</text>
  <rect x="36" y="110" width="340" height="26" rx="13" fill="{bg}" stroke="{highlight}" stroke-width="2"/>
  <rect x="40" y="114" width="265" height="18" rx="9" fill="{accent}"/>
  <rect x="36" y="148" width="260" height="16" rx="8" fill="{bg}" stroke="{highlight}" stroke-opacity="0.7" stroke-width="1.5"/>
  <rect x="39" y="151" width="195" height="10" rx="5" fill="{foliage}"/>

  <!-- Circular Gauge -->
  <circle cx="465" cy="140" r="42" fill="none" stroke="{terrain}" stroke-opacity="0.35" stroke-width="10"/>
  <circle cx="465" cy="140" r="42" fill="none" stroke="{accent}" stroke-width="10" stroke-dasharray="198 264" stroke-linecap="round" transform="rotate(-90 465 140)"/>
  <text x="465" y="145" text-anchor="middle" fill="{highlight}" font-family="DejaVu Sans, Arial, sans-serif" font-size="15" font-weight="bold">75%</text>

  <!-- Primary Action Button -->
  <rect x="560" y="112" width="210" height="52" rx="26" fill="{accent}" stroke="{highlight}" stroke-width="2.5"/>
  <text x="665" y="144" text-anchor="middle" fill="{bg}" font-family="DejaVu Sans, Arial, sans-serif" font-size="16" font-weight="bold">START / ACTION</text>

  <!-- 9-Slice Dialogue / Info Panel -->
  <rect x="36" y="210" width="440" height="164" rx="14" fill="{panel}" fill-opacity="0.88" stroke="{highlight}" stroke-width="2.5"/>
  <rect x="44" y="218" width="424" height="148" rx="10" fill="none" stroke="{accent}" stroke-opacity="0.45" stroke-width="1.5"/>
  <text x="60" y="250" fill="{highlight}" font-family="DejaVu Sans, Arial, sans-serif" font-size="16" font-weight="bold">Dialogue / Quest Panel</text>
  <rect x="60" y="270" width="360" height="12" rx="6" fill="{highlight}" fill-opacity="0.55"/>
  <rect x="60" y="294" width="300" height="12" rx="6" fill="{highlight}" fill-opacity="0.38"/>
  <rect x="60" y="318" width="220" height="12" rx="6" fill="{highlight}" fill-opacity="0.28"/>

  <!-- Inventory Item Slots -->
  <text x="510" y="226" fill="{highlight}" fill-opacity="0.8" font-family="DejaVu Sans, Arial, sans-serif" font-size="13">ITEM SLOTS</text>
  <rect x="510" y="242" width="76" height="76" rx="12" fill="{panel}" stroke="{accent}" stroke-width="3"/>
  <rect x="602" y="242" width="76" height="76" rx="12" fill="{panel}" stroke="{highlight}" stroke-opacity="0.45" stroke-width="2"/>
  <rect x="694" y="242" width="76" height="76" rx="12" fill="{panel}" stroke="{highlight}" stroke-opacity="0.45" stroke-width="2"/>
  <circle cx="548" cy="280" r="18" fill="{accent}"/>
  <polygon points="640,260 658,296 622,296" fill="{foliage}"/>
  <rect x="716" y="264" width="32" height="32" rx="6" fill="{highlight}" fill-opacity="0.8"/>
</svg>
"""
    svg_path.write_text(svg, encoding="utf-8")

    # Also render crisp PNG with Pillow matching the SVG layout
    img = Image.new("RGB", (840, 420), _hex_to_rgb(bg))
    draw = ImageDraw.Draw(img)
    c_hl = _hex_to_rgb(highlight)
    c_acc = _hex_to_rgb(accent)
    c_fol = _hex_to_rgb(foliage)
    c_pan = _hex_to_rgb(panel)
    c_bg = _hex_to_rgb(bg)
    f_t = _font(20)
    f_s = _font(13)
    f_b = _font(16)

    draw.rounded_rectangle([16, 16, 824, 404], radius=12, outline=c_hl, width=2)
    draw.text((36, 32), f"{game} — UI Kit", fill=c_hl, font=f_t)
    draw.text((36, 82), "HP / STAMINA GAUGE", fill=c_hl, font=f_s)
    draw.rounded_rectangle([36, 108, 376, 134], radius=13, fill=c_bg, outline=c_hl, width=2)
    draw.rounded_rectangle([40, 112, 305, 130], radius=9, fill=c_acc)
    draw.rounded_rectangle([36, 146, 296, 162], radius=8, fill=c_bg, outline=c_hl, width=1)
    draw.rounded_rectangle([39, 149, 234, 159], radius=5, fill=c_fol)

    draw.ellipse([423, 98, 507, 182], outline=_hex_to_rgb(terrain), width=10)
    draw.arc([423, 98, 507, 182], start=-90, end=180, fill=c_acc, width=10)
    draw.text((448, 132), "75%", fill=c_hl, font=f_b)

    draw.rounded_rectangle([560, 110, 770, 162], radius=26, fill=c_acc, outline=c_hl, width=2)
    draw.text((602, 127), "START / ACTION", fill=_text_color(c_acc), font=f_b)

    draw.rounded_rectangle([36, 210, 476, 374], radius=14, fill=c_pan, outline=c_hl, width=2)
    draw.text((60, 234), "Dialogue / Quest Panel", fill=_text_color(c_pan), font=f_b)
    draw.rounded_rectangle([60, 268, 420, 280], radius=6, fill=c_hl)
    draw.rounded_rectangle([60, 292, 360, 304], radius=6, fill=_blend(c_pan, c_hl, 0.5))
    draw.rounded_rectangle([60, 316, 280, 328], radius=6, fill=_blend(c_pan, c_hl, 0.35))

    draw.text((510, 214), "ITEM SLOTS", fill=c_hl, font=f_s)
    for idx, x0 in enumerate((510, 602, 694)):
        draw.rounded_rectangle([x0, 240, x0 + 76, 316], radius=12, fill=c_pan, outline=c_acc if idx == 0 else c_hl, width=3 if idx == 0 else 1)
    draw.ellipse([530, 260, 566, 296], fill=c_acc)
    draw.polygon([(640, 258), (658, 294), (622, 294)], fill=c_fol)
    draw.rounded_rectangle([716, 262, 748, 294], radius=6, fill=c_hl)

    img.save(png_path)


def build_character_guide(char_json: dict, tokens: dict, svg_path: Path, png_path: Path) -> None:
    prop = char_json.get("proportions") or {}
    heads = float(prop.get("head_to_body") or 6.5)
    shoulder = float(prop.get("shoulder_to_head") or 1.8)
    outline = char_json.get("outline") or {}
    outline_hex = outline.get("hex") or "#2a2a2e"
    cel = int((char_json.get("shading") or {}).get("cel_bands") or 3)
    char_name = char_json.get("character") or "Character"
    game = char_json.get("game") or ""

    pal = tokens.get("palette_hex") or {}
    skin = pal.get("skin", "#f4cfb4")
    hair = pal.get("hair", "#d89c4e")
    outfit = pal.get("outfit_primary", "#3b82f6")
    trim = pal.get("trim", "#f59e0b")

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="420" viewBox="0 0 840 420">
  <rect width="840" height="420" rx="16" fill="#181a20"/>
  <text x="32" y="44" fill="#f3f4f6" font-family="DejaVu Sans, Arial, sans-serif" font-size="20" font-weight="bold">{game} / {char_name} — Proportion &amp; Style Guide</text>
  <line x1="40" y1="80" x2="260" y2="80" stroke="#4b5563" stroke-dasharray="4 4"/>
  <line x1="40" y1="360" x2="260" y2="360" stroke="#4b5563" stroke-dasharray="4 4"/>
  <circle cx="150" cy="112" r="28" fill="{skin}" stroke="{outline_hex}" stroke-width="3"/>
  <path d="M122 104 Q150 72 178 104" fill="{hair}" stroke="{outline_hex}" stroke-width="3"/>
  <rect x="118" y="148" width="64" height="110" rx="16" fill="{outfit}" stroke="{outline_hex}" stroke-width="3"/>
  <rect x="128" y="258" width="18" height="96" rx="8" fill="{trim}" stroke="{outline_hex}" stroke-width="3"/>
  <rect x="154" y="258" width="18" height="96" rx="8" fill="{trim}" stroke="{outline_hex}" stroke-width="3"/>

  <text x="320" y="110" fill="#e5e7eb" font-family="DejaVu Sans, Arial, sans-serif" font-size="16" font-weight="bold">Measured Proportions</text>
  <text x="320" y="142" fill="#9ca3af" font-family="DejaVu Sans, Arial, sans-serif" font-size="14">Head-to-Body Ratio: {heads:.2f} heads</text>
  <text x="320" y="168" fill="#9ca3af" font-family="DejaVu Sans, Arial, sans-serif" font-size="14">Shoulder / Head Width: {shoulder:.2f}x</text>
  <text x="320" y="194" fill="#9ca3af" font-family="DejaVu Sans, Arial, sans-serif" font-size="14">Cel Shading Bands: {cel}-band ramp</text>
  <text x="320" y="220" fill="#9ca3af" font-family="DejaVu Sans, Arial, sans-serif" font-size="14">Outline Color: {outline_hex}</text>
</svg>
"""
    svg_path.write_text(svg, encoding="utf-8")

    img = Image.new("RGB", (840, 420), (24, 26, 32))
    draw = ImageDraw.Draw(img)
    f_t = _font(19)
    f_b = _font(15)
    f_s = _font(13)

    draw.text((32, 24), f"{game} / {char_name} — Proportion & Style Guide", fill=(243, 244, 246), font=f_t)
    # Head-unit guide lines
    n_lines = max(3, min(8, int(round(heads))))
    y_top, y_bot = 74, 366
    for i in range(n_lines + 1):
        yy = int(y_top + (y_bot - y_top) * i / n_lines)
        draw.line([(40, yy), (260, yy)], fill=(65, 72, 86), width=1)

    c_out = _hex_to_rgb(outline_hex)
    draw.ellipse([122, 82, 178, 138], fill=_hex_to_rgb(skin), outline=c_out, width=3)
    draw.arc([122, 76, 178, 120], start=180, end=360, fill=_hex_to_rgb(hair), width=8)
    draw.rounded_rectangle([118, 144, 182, 258], radius=14, fill=_hex_to_rgb(outfit), outline=c_out, width=3)
    draw.rounded_rectangle([126, 258, 146, 360], radius=6, fill=_hex_to_rgb(trim), outline=c_out, width=3)
    draw.rounded_rectangle([154, 258, 174, 360], radius=6, fill=_hex_to_rgb(trim), outline=c_out, width=3)

    draw.text((320, 96), "Measured Proportions & Shading", fill=(235, 238, 244), font=f_b)
    draw.text((320, 132), f"Head-to-Body Ratio: {heads:.2f} heads", fill=(180, 188, 200), font=f_s)
    draw.text((320, 158), f"Shoulder / Head Width: {shoulder:.2f}x", fill=(180, 188, 200), font=f_s)
    draw.text((320, 184), f"Cel Shading Bands: {cel}-band ramp", fill=(180, 188, 200), font=f_s)
    draw.text((320, 210), f"Outline Color: {outline_hex}", fill=(180, 188, 200), font=f_s)

    # Swatch bar
    draw.text((320, 260), "Character Palette", fill=(235, 238, 244), font=f_b)
    swatches = list(pal.items())[:7]
    for idx, (role, hx) in enumerate(swatches):
        sx = 320 + idx * 70
        draw.rounded_rectangle([sx, 290, sx + 58, 340], radius=8, fill=_hex_to_rgb(hx), outline=(220, 224, 230), width=1)
        draw.text((sx, 348), role[:8], fill=(160, 168, 180), font=_font(11))

    img.save(png_path)


def register_assets(skill_dir: Path, new_rel_paths: list[str]) -> None:
    meta_path = skill_dir / "skill.json"
    if not meta_path.exists():
        return
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    files = set(meta.get("files") or [])
    assets = set((meta.get("tiers") or {}).get("assets") or [])
    for rel in new_rel_paths:
        files.add(rel)
        assets.add(rel)
    meta["files"] = sorted(files)
    meta.setdefault("tiers", {})["assets"] = sorted(assets)
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    count = 0
    for pkg in sorted(ROOT.iterdir()):
        if not pkg.is_dir() or pkg.name.startswith("zelda-botw"):
            continue
        assets_dir = pkg / "assets"
        tokens_path = assets_dir / "tokens.json"
        if not tokens_path.exists():
            continue
        tokens = json.loads(tokens_path.read_text(encoding="utf-8"))

        if pkg.name.endswith("-character"):
            char_json = json.loads((pkg / "references" / "character.json").read_text(encoding="utf-8"))
            build_character_guide(
                char_json,
                tokens,
                assets_dir / "proportion-guide.svg",
                assets_dir / "proportion-guide.png",
            )
            register_assets(pkg, ["assets/proportion-guide.svg", "assets/proportion-guide.png"])
            count += 1
        else:
            lights = json.loads((pkg / "references" / "lights.json").read_text(encoding="utf-8"))
            build_palette_sheet(tokens, assets_dir / "palette-sheet.png")
            build_material_ramp(lights, tokens, assets_dir / "material-ramp.png")
            build_ui_kit(lights, tokens, assets_dir / "ui-kit.svg", assets_dir / "ui-kit.png")
            register_assets(
                pkg,
                [
                    "assets/palette-sheet.png",
                    "assets/material-ramp.png",
                    "assets/ui-kit.svg",
                    "assets/ui-kit.png",
                ],
            )
            count += 1
    print(f"Enriched {count} packages.")


if __name__ == "__main__":
    main()

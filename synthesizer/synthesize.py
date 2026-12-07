"""Synthesize a 4-tier skill package from an analysis.

Output layout (papercraft-style 4 tiers):

    <skill>/
      SKILL.md
      references/  lights.json look.md camera.md ui.md SOURCES.md
      assets/      tokens.json tokens.css shader-tokens.glsl noise-tile.png palette-lut.png
      scripts/     harness.js harness.html measure.py
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parent.parent
TEMPLATES = REPO / "templates" / "skill-4tier"

DEFAULTS = {
    "TH_PAL": 10.0,
    "TH_PAL90": 15.0,
    "TH_REGION": 13.0,
    "TH_LUM": 8.0,
    "TH_SAT": 0.07,
    "TH_HIST": 0.50,
}


def _default(obj):
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, np.bool_):
        return bool(obj)
    return str(obj)


def _rgb01(hexv: str) -> str:
    v = hexv.lstrip("#")
    return ", ".join(f"{int(v[i:i+2], 16) / 255:.4f}" for i in (0, 2, 4))


def _pct(v: float) -> str:
    return f"{round(v * 100)}%"


def _palette_table(palette: list[dict]) -> str:
    lines = ["| role | hex | share | 사용처 |", "| --- | --- | --- | --- |"]
    use = {
        "sky": "하늘 상단, 원경 베이스",
        "haze": "거리 안개, 수평선",
        "foliage": "풀·수관 중간톤",
        "terrain": "지면·바위·길",
        "shadow": "그림자, 접지부",
        "highlight": "역광 하이라이트, 블룸 코어",
        "accent": "HUD·발광 오브젝트",
    }
    for c in palette:
        lines.append(f"| {c['role']} | `{c['hex']}` | {_pct(c['share'])} | {use.get(c['role'], '보조 톤')} |")
    return "\n".join(lines)


def _source_table(analysis: dict) -> str:
    rows = []
    for s in analysis["meta"].get("sources", []):
        res = f"{s.get('width')}x{s.get('height')}" if s.get("width") else "–"
        quality = f"{s['quality']:+.2f}" if isinstance(s.get("quality"), (int, float)) else "–"
        name = (s.get("caption") or "").replace("File:", "").replace("|", "/")[:60]
        link = s.get("source_url", "").split("?")[0]
        rows.append(f"| {s.get('index')} | {s.get('provider', '')} | [{name}]({link}) | {res} | {quality} |")
    return "\n".join(rows) if rows else "| – | – | – | – | – |"


def _placeholder_values(a: dict) -> dict:
    p = {c["role"]: c for c in a["palette"]}
    get = lambda role, default: p.get(role, {}).get("hex", default)
    lum = a["luminance"]
    sat = a["saturation"]
    atm = a["atmosphere"]
    light = a["lighting"]
    cam = a["camera"]
    ui = a["ui"]
    layers = cam["layer_ratios"]

    values = {
        "GAME": a["meta"]["game"],
        "SLUG": a["meta"]["slug"],
        "FAMILY": a["meta"].get("style_family", "mixed"),
        "FRAMES_USED": str(a["meta"]["frames_used"]),
        "GENERATED_AT": a["meta"]["generated_at"],
        "PALETTE_TABLE": _palette_table(a["palette"]),
        "SOURCE_TABLE": _source_table(a),
        "SKY": get("sky", "#84a8b1"),
        "HAZE": get("haze", "#a4aa94"),
        "FOLIAGE": get("foliage", "#aac982"),
        "TERRAIN": get("terrain", "#86ad8d"),
        "SHADOW": get("shadow", "#647970"),
        "HIGHLIGHT": get("highlight", "#d9e4c9"),
        "ACCENT": ui.get("accent_hex", get("accent", "#83ad53")),
        "REGION_SKY": a["regions"]["sky"]["hex"],
        "REGION_MID": a["regions"]["mid"]["hex"],
        "REGION_GROUND": a["regions"]["ground"]["hex"],
        "LUM": f"{lum['mean']:.0f}",
        "SAT": f"{sat['mean']:.2f}",
        "CONTRAST": f"{lum['contrast_ratio']:.1f}",
        "HORIZON": f"{atm['horizon_ratio']:.2f}",
        "HORIZON_PCT": _pct(atm["horizon_ratio"]),
        "FOV": str(cam["fov_deg"]),
        "BANDS": str(light["cel_bands"]),
        "RIM": f"{light['rim_strength']:.2f}",
        "BLOOM_TH": f"{light['bloom_threshold']:.2f}",
        "BLOOM": f"{light['bloom_strength']:.2f}",
        "HAZE_STRENGTH": f"{atm['haze_strength']:.2f}",
        "FOG_K": f"{max(0.008, atm['haze_strength'] * 0.35):.3f}",
        "KEY_AZIMUTH": str(light["key_azimuth_deg"]),
        "HUD": _pct(ui["hud_area_ratio"]),
        "MARGIN": _pct(ui["safe_margin_ratio"]),
        "CAM_X": f"{cam['offset']['x']:.1f}",
        "CAM_Y": f"{cam['offset']['y']:.1f}",
        "CAM_Z": f"{cam['offset']['z']:.1f}",
        "CAM_PITCH": f"{cam['pitch_deg']}",
        "LAYER_FAR": _pct(layers["far"]),
        "LAYER_MID": _pct(layers["mid"]),
        "LAYER_NEAR": _pct(layers["near"]),
        "SUBJECT_PCT": _pct(cam["subject_screen_ratio"]),
        "SKY_RGB": _rgb01(get("sky", "#84a8b1")),
        "HAZE_RGB": _rgb01(get("haze", "#a4aa94")),
        "FOLIAGE_RGB": _rgb01(get("foliage", "#aac982")),
        "TERRAIN_RGB": _rgb01(get("terrain", "#86ad8d")),
        "SHADOW_RGB": _rgb01(get("shadow", "#647970")),
        "HIGHLIGHT_RGB": _rgb01(get("highlight", "#d9e4c9")),
        "ACCENT_RGB": _rgb01(ui.get("accent_hex", get("accent", "#83ad53"))),
    }
    values.update({k: str(v) for k, v in DEFAULTS.items()})
    return values


def render_template(text: str, values: dict) -> str:
    out = text
    for key, value in values.items():
        out = out.replace("{{" + key + "}}", str(value))
    return out


def _noise_tile(seed: str, size: int = 256) -> Image.Image:
    """Tileable fBm value noise — generated, not sampled from the game."""
    rng = np.random.default_rng(abs(hash(seed)) % (2**32))
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 0.6
    for octave in (4, 8, 16, 32):
        base = rng.random((octave, octave)).astype(np.float32)
        # wrap-aware upscale
        up = np.array(
            Image.fromarray((base * 255).astype(np.uint8)).resize((size, size), Image.BICUBIC),
            dtype=np.float32,
        ) / 255.0
        acc += up * amp
        amp *= 0.5
    acc = (acc - acc.min()) / max(acc.max() - acc.min(), 1e-6)
    # distance-field-ish grain for material breakup
    grain = rng.random((size, size)).astype(np.float32) * 0.12
    acc = np.clip(acc + grain, 0, 1)
    return Image.fromarray((acc * 255).astype(np.uint8), mode="L").convert("RGB")


def _palette_lut(palette: list[dict], width: int = 256, height: int = 16) -> Image.Image:
    """Horizontal LUT through shadow → terrain → foliage → highlight → accent."""
    order = ["shadow", "terrain", "foliage", "highlight", "accent"]
    by_role = {c["role"]: c["hex"] for c in palette}
    stops = [by_role.get(r, "#808080") for r in order]
    rgb = []
    for i in range(width):
        t = i / (width - 1) * (len(stops) - 1)
        i0 = int(np.floor(t))
        i1 = min(i0 + 1, len(stops) - 1)
        f = t - i0
        a = np.array([int(stops[i0].lstrip('#')[j:j + 2], 16) for j in (0, 2, 4)], dtype=np.float32)
        b = np.array([int(stops[i1].lstrip('#')[j:j + 2], 16) for j in (0, 2, 4)], dtype=np.float32)
        rgb.append(a + (b - a) * f)
    row = np.array(rgb, dtype=np.uint8)
    img = np.tile(row[None, :, :], (height, 1, 1))
    return Image.fromarray(img, mode="RGB")


def synthesize(analysis: dict, outdir: str | Path, templates: Path = TEMPLATES) -> dict:
    out = Path(outdir)
    (out / "references").mkdir(parents=True, exist_ok=True)
    (out / "assets").mkdir(parents=True, exist_ok=True)
    (out / "scripts").mkdir(parents=True, exist_ok=True)

    values = _placeholder_values(analysis)

    # --- tier 1: SKILL.md
    skill = render_template((templates / "SKILL.md.tmpl").read_text(encoding="utf-8"), values)
    (out / "SKILL.md").write_text(skill, encoding="utf-8")

    # --- tier 2: references
    (out / "references" / "lights.json").write_text(
        json.dumps(analysis, indent=2, ensure_ascii=False, default=_default), encoding="utf-8"
    )
    for name in ("look.md", "camera.md", "ui.md"):
        src = analysis.get("docs", {}).get(name)
        if src is None:
            raise ValueError(f"analysis is missing docs['{name}'] — run the extractor docs step first")
        (out / "references" / name).write_text(src, encoding="utf-8")
    sources_tmpl = (templates / "references" / "SOURCES.md.tmpl").read_text(encoding="utf-8")
    (out / "references" / "SOURCES.md").write_text(render_template(sources_tmpl, values), encoding="utf-8")

    # --- tier 3: assets
    tokens = {
        "meta": {
            "game": analysis["meta"]["game"],
            "slug": analysis["meta"]["slug"],
            "generated_at": analysis["meta"]["generated_at"],
            "style_family": analysis["meta"].get("style_family"),
        },
        "palette": {c["role"]: c["hex"] for c in analysis["palette"]},
        "regions": {k: v["hex"] for k, v in analysis["regions"].items()},
        "lighting": analysis["lighting"],
        "atmosphere": {
            "haze_color": analysis["atmosphere"]["haze_color"],
            "haze_strength": analysis["atmosphere"]["haze_strength"],
            "horizon_ratio": analysis["atmosphere"]["horizon_ratio"],
        },
        "camera": analysis["camera"],
        "ui": {"accent_hex": analysis["ui"]["accent_hex"], "safe_margin_ratio": analysis["ui"]["safe_margin_ratio"]},
        "luminance": analysis["luminance"],
        "saturation": {"mean": analysis["saturation"]["mean"]},
    }
    (out / "assets" / "tokens.json").write_text(json.dumps(tokens, indent=2, ensure_ascii=False, default=_default), encoding="utf-8")
    (out / "assets" / "tokens.css").write_text(
        render_template((templates / "assets" / "tokens.css.tmpl").read_text(encoding="utf-8"), values),
        encoding="utf-8",
    )
    (out / "assets" / "shader-tokens.glsl").write_text(
        render_template((templates / "assets" / "shader-tokens.glsl.tmpl").read_text(encoding="utf-8"), values),
        encoding="utf-8",
    )
    _noise_tile(analysis["meta"]["slug"]).save(out / "assets" / "noise-tile.png")
    _palette_lut(analysis["palette"]).save(out / "assets" / "palette-lut.png")

    # --- tier 4: scripts
    harness_tmpl = (templates / "scripts" / "harness.js.tmpl").read_text(encoding="utf-8")
    harness = harness_tmpl.replace("{{TOKENS_JSON}}", json.dumps(tokens, indent=2, ensure_ascii=False, default=_default))
    harness = harness.replace("{{GAME}}", analysis["meta"]["game"]).replace("{{SLUG}}", analysis["meta"]["slug"])
    (out / "scripts" / "harness.js").write_text(harness, encoding="utf-8")
    (out / "scripts" / "harness.html").write_text(
        render_template((templates / "scripts" / "harness.html.tmpl").read_text(encoding="utf-8"), values),
        encoding="utf-8",
    )
    shutil.copyfile(templates / "scripts" / "measure.py", out / "scripts" / "measure.py")
    (out / "scripts" / "measure.py").chmod(0o755)

    files = sorted(
        str(p.relative_to(out))
        for p in out.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    )
    meta = {
        "slug": analysis["meta"]["slug"],
        "game": analysis["meta"]["game"],
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "files": files,
        "tiers": {
            "skill": "SKILL.md",
            "references": [f for f in files if f.startswith("references/")],
            "assets": [f for f in files if f.startswith("assets/")],
            "scripts": [f for f in files if f.startswith("scripts/")],
        },
    }
    (out / "skill.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False, default=_default), encoding="utf-8")
    return meta


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate a 4-tier style skill package.")
    ap.add_argument("--analysis", required=True, help="lights.json (analysis output)")
    ap.add_argument("--out", required=True, help="Output skill folder, e.g. gallery/zelda-botw")
    args = ap.parse_args(argv)

    analysis = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
    docs_dir = Path(args.analysis).parent
    analysis["docs"] = {}
    for name in ("look.md", "camera.md", "ui.md"):
        p = docs_dir / name
        if p.exists():
            analysis["docs"][name] = p.read_text(encoding="utf-8")

    meta = synthesize(analysis, args.out)
    print(f"{meta['slug']}: {len(meta['files'])} files -> {args.out}")
    for f in meta["files"]:
        print("  " + f)
    return 0


if __name__ == "__main__":
    sys.exit(main())

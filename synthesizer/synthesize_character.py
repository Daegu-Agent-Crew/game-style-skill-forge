"""Synthesize a 4-tier character skill package.

Output layout (character mode):

    <skill>/
      SKILL.md
      references/  character.json character.md lights.json SOURCES.md
      assets/      tokens.json tokens.css shader-tokens.glsl palette-sheet.png
      scripts/     character-harness.html character-harness.js character_measure.py
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parent.parent
TEMPLATES = REPO / "templates" / "skill-4tier-character"
SCRIPTS = Path(__file__).resolve().parent.parent / "templates" / "skill-4tier-character" / "scripts"

ROLE_ORDER = (
    "skin_lit",
    "skin_shadow",
    "hair",
    "outfit_primary",
    "outfit_secondary",
    "trim_accent",
    "eye_accent",
)

ROLE_KR = {
    "skin_lit": "피부 밝음",
    "skin_shadow": "피부 그림자",
    "hair": "머리카락",
    "outfit_primary": "의상 주색",
    "outfit_secondary": "의상 보조",
    "trim_accent": "장식·금속",
    "eye_accent": "눈(홍채)",
}

THRESHOLDS = {
    "palette_de_mean": 12.0,
    "skin_de": 10.0,
    "hair_de": 14.0,
    "head_to_body_err": 0.9,
    "shoulder_err": 0.55,
    "bands_diff": 1,
    "outline_px_err": 1.5,
    "max_errors": 0,
}


def _rgb01(hexv: str) -> str:
    v = hexv.lstrip("#")
    return ", ".join(f"{int(v[i:i + 2], 16) / 255:.4f}" for i in (0, 2, 4))


def _pct(v: float, digits: int = 0) -> str:
    return f"{round(v * 100, digits)}%"


def _palette_table(palette: dict, detail: dict | None = None) -> str:
    lines = ["| role | hex | 신뢰도 | 쓰임 |", "| --- | --- | --- | --- |"]
    for role in ROLE_ORDER:
        if role not in palette:
            continue
        conf = ""
        if detail and role in detail:
            conf = f"{detail[role].get('confidence', 0):.2f}"
        lines.append(f"| {role} | `{palette[role]}` | {conf} | {ROLE_KR[role]} |")
    return "\n".join(lines)


def _source_table(body: dict) -> str:
    rows = []
    for s in body["meta"].get("sources", []):
        name = (s.get("caption") or "").replace("File:", "").replace("|", "/")[:56]
        link = (s.get("source_url") or "").split("?")[0]
        rows.append(
            f"| {s.get('frame', '')} | {s.get('provider', '')} | [{name}]({link}) | {s.get('height_px', '')} px | "
            f"{s.get('head_to_body', '')} |"
        )
    return "\n".join(rows) if rows else "| – | – | – | – | – |"


def _values(body: dict, lights: dict) -> dict:
    p = body["palette"]
    prop = body["proportions"]
    out = body["outline"]
    shade = body["shading"]
    rim = body["rim_light"]
    bg = lights["background"]

    values = {
        "GAME": body["meta"]["game"],
        "CHARACTER": body["meta"]["character"],
        "SLUG": body["meta"]["slug"],
        "FRAMES_USED": str(body["meta"]["frames_used"]),
        "GENERATED_AT": body["meta"]["generated_at"],
        "PALETTE_TABLE": _palette_table(p, body.get("palette_detail")),
        "SOURCE_TABLE": _source_table(body),
        "H2B": f"{prop['head_to_body']:.2f}",
        "H2B_RAW": f"{prop['head_to_body']:.2f}",
        "HEAD_PCT": _pct(prop["head_height_ratio"], 1),
        "SHOULDER": f"{prop['shoulder_head_ratio']:.2f}",
        "SHOULDER_RAW": f"{prop['shoulder_head_ratio']:.2f}",
        "SEG_HEAD": _pct(prop["segment_ratios"]["head"]),
        "SEG_TORSO": _pct(prop["segment_ratios"]["torso"]),
        "SEG_LEGS": _pct(prop["segment_ratios"]["legs"]),
        "OUTLINE_PRESENT": "있음" if out["present"] else "없음",
        "OUTLINE_HEX": out["tone_hex"],
        "OUTLINE_PX": f"{out['thickness_px']:.1f}",
        "OUTLINE_RATIO": _pct(out["thickness_ratio"], 2),
        "BANDS": str(lights["cel"]["bands"]),
        "BANDS_MEASURED": str(shade["cel_bands"]),
        "SHADOW_LIFT": f"{shade['shadow_lift']:.2f}",
        "SHADOW_HEX": shade.get("shadow_hex") or p.get("skin_shadow", "#6b5a4e"),
        "RIM_STRENGTH": f"{rim['strength']:.2f}",
        "RIM_COLOR": rim["color"],
        "RIM_SIDE": "왼쪽" if rim["side"] == "left" else "오른쪽",
        "KEY_AZIMUTH": str(lights["key"]["azimuth_deg"]),
        "BACKGROUND_TOP": bg["top"],
        "BACKGROUND_BOTTOM": bg["bottom"],
        "SKIN_LIT": p.get("skin_lit", "#e0c0a0"),
        "SKIN_SHADOW": p.get("skin_shadow", "#a07850"),
        "HAIR": p.get("hair", "#d0b070"),
        "OUTFIT_PRIMARY": p.get("outfit_primary", "#3a6ea5"),
        "OUTFIT_SECONDARY": p.get("outfit_secondary", "#b0a080"),
        "TRIM_ACCENT": p.get("trim_accent", "#d0b060"),
        "EYE_ACCENT": p.get("eye_accent", "#2f8f6a"),
        "SKIN_LIT_RGB": _rgb01(p.get("skin_lit", "#e0c0a0")),
        "SKIN_SHADOW_RGB": _rgb01(p.get("skin_shadow", "#a07850")),
        "HAIR_RGB": _rgb01(p.get("hair", "#d0b070")),
        "OUTFIT_PRIMARY_RGB": _rgb01(p.get("outfit_primary", "#3a6ea5")),
        "OUTFIT_SECONDARY_RGB": _rgb01(p.get("outfit_secondary", "#b0a080")),
        "TRIM_ACCENT_RGB": _rgb01(p.get("trim_accent", "#d0b060")),
        "EYE_ACCENT_RGB": _rgb01(p.get("eye_accent", "#2f8f6a")),
        "OUTLINE_RGB": _rgb01(out["tone_hex"]),
        "RIM_RGB": _rgb01(rim["color"]),
        "BG_TOP_RGB": _rgb01(bg["top"]),
        "BG_BOTTOM_RGB": _rgb01(bg["bottom"]),
        "TH_PAL": f"{THRESHOLDS['palette_de_mean']:.0f}",
        "TH_SKIN": f"{THRESHOLDS['skin_de']:.0f}",
        "TH_H2B": f"{THRESHOLDS['head_to_body_err']:.1f}",
        "TH_SHOULDER": f"{THRESHOLDS['shoulder_err']:.2f}",
        "TH_BANDS": str(THRESHOLDS["bands_diff"]),
        "TH_OUTLINE": f"{THRESHOLDS['outline_px_err']:.1f}",
    }
    return values


def render_template(text: str, values: dict) -> str:
    out = text
    for key, value in values.items():
        out = out.replace("{{" + key + "}}", str(value))
    return out


def _shader_tokens(body: dict) -> str:
    p = body["palette"]
    shade = body["shading"]
    out = body["outline"]
    rim = body["rim_light"]
    return f"""// {body['meta']['game']} — {body['meta']['character']} cel-shading tokens
// Generated from measured reference frames. Feed these into your own shader.

const vec3 SKIN_LIT          = vec3({_rgb01(p.get('skin_lit', '#e0c0a0'))});
const vec3 SKIN_SHADOW       = vec3({_rgb01(p.get('skin_shadow', '#a07850'))});
const vec3 HAIR              = vec3({_rgb01(p.get('hair', '#d0b070'))});
const vec3 OUTFIT_PRIMARY    = vec3({_rgb01(p.get('outfit_primary', '#3a6ea5'))});
const vec3 OUTFIT_SECONDARY  = vec3({_rgb01(p.get('outfit_secondary', '#b0a080'))});
const vec3 TRIM_ACCENT       = vec3({_rgb01(p.get('trim_accent', '#d0b060'))});
const vec3 EYE_ACCENT        = vec3({_rgb01(p.get('eye_accent', '#2f8f6a'))});
const vec3 OUTLINE_COLOR     = vec3({_rgb01(out['tone_hex'])});
const vec3 RIM_COLOR         = vec3({_rgb01(rim['color'])});

const float CEL_BANDS        = {float(shade['cel_bands']):.1f};   // measured steps
const float SHADOW_LIFT      = {float(shade['shadow_lift']):.2f}; // shadow L* / lit L*
const float RIM_STRENGTH     = {float(rim['strength']):.2f};
const float OUTLINE_WIDTH    = {float(out['thickness_ratio']):.4f}; // fraction of figure width

// Stepped ramp: t = dot(N, L) remapped, then quantised to CEL_BANDS steps.
vec3 celShade(vec3 base, vec3 shadowTint, float ndl, float bands) {{
    float t = ndl * 0.5 + 0.5;
    float q = floor(t * bands) / max(bands - 1.0, 1.0);
    vec3 shadow = mix(base, shadowTint, 0.55) * 0.82;
    return mix(shadow, base, clamp(q, 0.0, 1.0));
}}

// Rim: thin, only on the side that turns away from camera.
float rimTerm(vec3 N, vec3 V, vec3 rimDir) {{
    float fres = pow(1.0 - max(dot(N, V), 0.0), 2.0);
    return fres * smoothstep(0.0, 0.45, dot(N, normalize(rimDir))) * RIM_STRENGTH;
}}
"""


def _palette_sheet(body: dict, width: int = 720, height: int = 140) -> Image.Image:
    """Seven swatches with labels — the palette at a glance."""
    im = Image.new("RGB", (width, height), "#14161a")
    d = ImageDraw.Draw(im)
    roles = [r for r in ROLE_ORDER if r in body["palette"]]
    if not roles:
        return im
    slot = width / len(roles)
    for i, role in enumerate(roles):
        hexv = body["palette"][role]
        rgb = tuple(int(hexv.lstrip("#")[j:j + 2], 16) for j in (0, 2, 4))
        x0 = int(i * slot) + 8
        x1 = int((i + 1) * slot) - 8
        d.rectangle([x0, 26, x1, 92], fill=rgb, outline="#3a3f46")
        d.text((x0 + 4, 100), role.replace("_", " "), fill="#d7dbe0")
        d.text((x0 + 4, 114), hexv, fill="#8b93a0")
    return im


def synthesize_character(body: dict, lights: dict, outdir: str | Path, templates: Path = TEMPLATES) -> dict:
    out = Path(outdir)
    for sub in ("references", "assets", "scripts"):
        (out / sub).mkdir(parents=True, exist_ok=True)

    values = _values(body, lights)

    (out / "SKILL.md").write_text(
        render_template((templates / "SKILL.md.tmpl").read_text(encoding="utf-8"), values), encoding="utf-8"
    )

    # --- references
    (out / "references" / "character.json").write_text(
        json.dumps(body, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )
    if body.get("doc"):
        character_md = body["doc"]
    else:
        from extractor.character_decomposer import build_character_md

        character_md = build_character_md(body)
    (out / "references" / "character.md").write_text(character_md, encoding="utf-8")
    (out / "references" / "lights.json").write_text(
        json.dumps(lights, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )
    (out / "references" / "SOURCES.md").write_text(
        render_template((templates / "references" / "SOURCES.md.tmpl").read_text(encoding="utf-8"), values),
        encoding="utf-8",
    )

    # --- assets
    tokens = {
        "meta": {
            "game": body["meta"]["game"],
            "character": body["meta"]["character"],
            "slug": body["meta"]["slug"],
            "generated_at": body["meta"]["generated_at"],
            "mode": "character",
        },
        "palette": body["palette"],
        "proportions": body["proportions"],
        "outline": body["outline"],
        "shading": body["shading"],
        "rim_light": body["rim_light"],
        "background": lights["background"],
        "key": lights["key"],
        "cel": lights["cel"],
        "signature": body["signature"],
    }
    (out / "assets" / "tokens.json").write_text(
        json.dumps(tokens, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )
    (out / "assets" / "tokens.css").write_text(
        render_template((templates / "assets" / "tokens.css.tmpl").read_text(encoding="utf-8"), values),
        encoding="utf-8",
    )
    (out / "assets" / "shader-tokens.glsl").write_text(_shader_tokens(body), encoding="utf-8")
    _palette_sheet(body).save(out / "assets" / "palette-sheet.png")

    # --- scripts
    harness_tmpl = (templates / "scripts" / "character-harness.js.tmpl").read_text(encoding="utf-8")
    harness = harness_tmpl.replace("{{TOKENS_JSON}}", json.dumps(tokens, indent=2, ensure_ascii=False, default=float))
    harness = harness.replace("{{GAME}}", body["meta"]["game"]).replace("{{CHARACTER}}", body["meta"]["character"])
    (out / "scripts" / "character-harness.js").write_text(harness, encoding="utf-8")
    (out / "scripts" / "character-harness.html").write_text(
        render_template((templates / "scripts" / "character-harness.html.tmpl").read_text(encoding="utf-8"), values),
        encoding="utf-8",
    )
    shutil.copyfile(SCRIPTS / "character_measure.py", out / "scripts" / "character_measure.py")
    (out / "scripts" / "character_measure.py").chmod(0o755)

    files = sorted(
        str(p.relative_to(out))
        for p in out.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    )
    meta = {
        "slug": body["meta"]["slug"],
        "game": body["meta"]["game"],
        "character": body["meta"]["character"],
        "mode": "character",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "files": files,
        "tiers": {
            "skill": "SKILL.md",
            "references": [f for f in files if f.startswith("references/")],
            "assets": [f for f in files if f.startswith("assets/")],
            "scripts": [f for f in files if f.startswith("scripts/")],
        },
    }
    (out / "skill.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    return meta


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Generate a 4-tier character skill package.")
    ap.add_argument("--analysis", required=True, help="character.json from the extractor")
    ap.add_argument("--lights", required=True, help="lights.json from the extractor")
    ap.add_argument("--out", required=True, help="Output skill folder")
    args = ap.parse_args(argv)

    body = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
    lights = json.loads(Path(args.lights).read_text(encoding="utf-8"))
    meta = synthesize_character(body, lights, args.out)
    print(f"{meta['slug']}: {len(meta['files'])} files -> {args.out}")
    for f in meta["files"]:
        print("  " + f)
    return 0


if __name__ == "__main__":
    sys.exit(main())

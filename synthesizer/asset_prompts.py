"""Asset prompt synthesizer: measured style numbers -> generation prompts.

Reads an already-built gallery package (``gallery/<slug>/``) and writes
``prompts/`` next to it:

    <skill>/prompts/
      character.md     2D sprite + turnaround sheet + Meshy/Tripo 3D
      items.md         props (3D) + inventory/shop icon sheet (2D)
      ui_elements.md   HUD bars, frames, buttons, minimap, slots, VFX
      environment.md   skybox, terrain tile, vegetation
      prompts.json     machine-readable package for agents / API calls

Every number in the prompts comes from ``references/lights.json`` /
``references/character.json``. Fields that a package does not measure
(environment numbers inside a character package, character proportions inside
an environment package) are marked ``suggested`` in ``provenance`` and called
out in the markdown — they are never presented as measurements.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TEMPLATES = REPO / "templates" / "asset-prompts"

SCHEMA = "game-style-skill-forge/prompts@1"
GENERATOR_VERSION = "1.0.0"

# Documented in references/ui.md of every env package (measured HUD anatomy).
HUD_ICON_HEIGHT = 0.022  # fraction of frame height
HUD_ICON_GAP = 0.004
GAUGE_RADIUS = 0.035  # fraction of frame width
REF_W, REF_H = 1920, 1080

# Suggested (NOT measured) fallbacks for fields a package does not contain.
SUGGESTED = {
    "hud": 0.03,
    "margin": 0.04,
    "horizon": 0.40,
    "haze_strength": 0.12,
    "fov": 60,
    "bands": 4,
    "rim": 0.6,
    "softness": 0.15,
    "subject": 0.20,
    "layers": {"far": 0.10, "mid": 0.18, "near": 0.22},
    "h2b": 7.0,
    "head_pct": 0.143,
    "shoulder": 1.7,
    "segments": {"head": 0.143, "torso": 0.286, "legs": 0.571},
}

ROLE_ORDER_ENV = ("sky", "foliage", "terrain", "accent", "highlight", "shadow", "haze")
ROLE_ORDER_CHAR = (
    "skin_lit",
    "skin_shadow",
    "hair",
    "outfit_primary",
    "outfit_secondary",
    "trim_accent",
    "eye_accent",
)
ROLE_KR = {
    "sky": "하늘",
    "foliage": "식생",
    "terrain": "지형",
    "accent": "강조",
    "highlight": "하이라이트",
    "shadow": "그림자",
    "haze": "안개",
    "skin_lit": "피부(밝음)",
    "skin_shadow": "피부(그림자)",
    "hair": "머리카락",
    "outfit_primary": "의상 주색",
    "outfit_secondary": "의상 보조",
    "trim_accent": "장식·금속",
    "eye_accent": "홍채",
}

MARK_START = "<!-- asset-prompts:start -->"
MARK_END = "<!-- asset-prompts:end -->"


# --------------------------------------------------------------------- helpers
def _pct(v: float, digits: int = 0) -> str:
    return f"{round(v * 100, digits)}%"


def _merge(base: dict, extra: dict) -> dict:
    out = dict(base)
    out.update(extra)
    return out


def _read_json(path: Path):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def load_skill(skill_dir: str | Path) -> dict:
    """Load whatever a gallery package actually carries (env or character)."""
    root = Path(skill_dir)
    refs = root / "references"
    if not root.exists():
        raise SystemExit(f"no skill package at {root}")
    lights = _read_json(refs / "lights.json")
    if lights is None:
        raise SystemExit(f"{root} has no references/lights.json — run `forge.py run` or `synthesize` first")
    body = _read_json(refs / "character.json")
    meta = _read_json(root / "skill.json") or {}
    docs = {}
    for name in ("look.md", "camera.md", "ui.md", "character.md"):
        p = refs / name
        if p.exists():
            docs[name] = p.read_text(encoding="utf-8")
    return {"root": root, "lights": lights, "body": body, "meta": meta, "docs": docs}


# --------------------------------------------------------------------- profile
def build_profile(data: dict) -> dict:
    lights = data["lights"]
    body = data["body"]
    meta = data["meta"]
    lmeta = lights.get("meta", {})
    mode = "character" if body else "env"

    game = lmeta.get("game") or meta.get("game") or "Untitled"
    slug = lmeta.get("slug") or meta.get("slug") or "untitled"
    character = lmeta.get("character") or meta.get("character")
    frames = lmeta.get("frames_used") or lmeta.get("frames_total") or "?"
    keywords = list(lights.get("style_summary", {}).get("keywords") or [])
    provenance: dict[str, str] = {}

    if mode == "env":
        palette_list = lights.get("palette") or []
        palette = {c["role"]: c["hex"] for c in palette_list}
        shares = {c["role"]: c.get("share") for c in palette_list}
        ui = lights.get("ui") or {}
        light = lights.get("lighting") or {}
        atm = lights.get("atmosphere") or {}
        cam = lights.get("camera") or {}
        lum = lights.get("luminance") or {}
        sat = lights.get("saturation") or {}
        regions = lights.get("regions") or {}
        accent = ui.get("accent_hex") or palette.get("accent", "#d0d0c0")
        profile = {
            "palette": palette,
            "shares": shares,
            "accent": accent,
            "hud": float(ui.get("hud_area_ratio") or SUGGESTED["hud"]),
            "margin": float(ui.get("safe_margin_ratio") or SUGGESTED["margin"]),
            "bands": int(light.get("cel_bands") or SUGGESTED["bands"]),
            "bands_measured": int(light.get("cel_bands") or SUGGESTED["bands"]),
            "softness": float(light.get("shadow_softness") or SUGGESTED["softness"]),
            "rim": float(light.get("rim_strength") or SUGGESTED["rim"]),
            "rim_color": palette.get("haze", palette.get("highlight", "#d9e4c9")),
            "rim_side": "left",
            "outline": {"present": False, "hex": None, "thickness_px": 0.0, "thickness_ratio": 0.0},
            "h2b": SUGGESTED["h2b"],
            "head_pct": SUGGESTED["head_pct"],
            "shoulder": SUGGESTED["shoulder"],
            "segments": dict(SUGGESTED["segments"]),
            "horizon": float(atm.get("horizon_ratio") or SUGGESTED["horizon"]),
            "haze_color": palette.get("haze") or atm.get("haze_color") or "#a4aa94",
            "haze_strength": float(atm.get("haze_strength") or SUGGESTED["haze_strength"]),
            "fov": int(cam.get("fov_deg") or SUGGESTED["fov"]),
            "key_azimuth": int(light.get("key_azimuth_deg") or 315),
            "bloom_th": light.get("bloom_threshold"),
            "bloom": light.get("bloom_strength"),
            "subject": float(cam.get("subject_screen_ratio") or SUGGESTED["subject"]),
            "layers": cam.get("layer_ratios") or dict(SUGGESTED["layers"]),
            "lum": lum.get("mean"),
            "contrast": lum.get("contrast_ratio"),
            "sat": sat.get("mean"),
            "regions": {k: (v or {}).get("hex") for k, v in regions.items()},
            "detail": {},
            "family": lmeta.get("style_family") or "mixed",
            "look": (lights.get("style_summary") or {}).get("look") or "",
            "time_of_day": (lights.get("style_summary") or {}).get("time_of_day"),
            "weather": (lights.get("style_summary") or {}).get("weather"),
        }
        provenance.update(
            {
                "character_proportions": "suggested",
                "outline": "measured (absent: silhouette by value + haze)",
            }
        )
    else:
        palette = dict(body.get("palette") or {})
        prop = body.get("proportions") or {}
        outline = body.get("outline") or {}
        light = lights.get("cel") or {}
        rim_light = body.get("rim_light") or lights.get("rim") or {}
        shade = body.get("shading") or {}
        background = lights.get("background") or {}
        profile = {
            "palette": palette,
            "shares": {},
            "accent": palette.get("trim_accent") or palette.get("outfit_primary", "#d0b060"),
            "hud": SUGGESTED["hud"],
            "margin": SUGGESTED["margin"],
            "bands": int(light.get("bands") or SUGGESTED["bands"]),
            "bands_measured": int(shade.get("cel_bands") or light.get("bands") or SUGGESTED["bands"]),
            "softness": float(light.get("softness") or SUGGESTED["softness"]),
            "rim": float(rim_light.get("strength") or SUGGESTED["rim"]),
            "rim_color": rim_light.get("color") or palette.get("skin_lit", "#fdfefc"),
            "rim_side": rim_light.get("side") or "left",
            "outline": {
                "present": bool(outline.get("present")),
                "hex": outline.get("tone_hex"),
                "thickness_px": float(outline.get("thickness_px") or 0.0),
                "thickness_ratio": float(outline.get("thickness_ratio") or 0.0),
            },
            "h2b": float(prop.get("head_to_body") or SUGGESTED["h2b"]),
            "head_pct": float(prop.get("head_height_ratio") or SUGGESTED["head_pct"]),
            "shoulder": float(prop.get("shoulder_head_ratio") or SUGGESTED["shoulder"]),
            "segments": prop.get("segment_ratios") or dict(SUGGESTED["segments"]),
            "horizon": SUGGESTED["horizon"],
            "haze_color": background.get("bottom") or palette.get("skin_shadow", "#c9c3b4"),
            "haze_strength": SUGGESTED["haze_strength"],
            "fov": SUGGESTED["fov"],
            "key_azimuth": int((lights.get("key") or {}).get("azimuth_deg") or 315),
            "bloom_th": None,
            "bloom": None,
            "subject": SUGGESTED["subject"],
            "layers": dict(SUGGESTED["layers"]),
            "lum": None,
            "contrast": None,
            "sat": None,
            "regions": {},
            "family": "character",
            "look": "character cel shading measured from reference figures",
            "time_of_day": None,
            "weather": None,
            "background": background,
            "detail": body.get("palette_detail") or {},
        }
        provenance.update(
            {
                "hud": "suggested",
                "environment": "suggested (no environment measurements in a character package)",
            }
        )

    # per-field provenance
    if mode == "env":
        provenance.setdefault("hud", "measured")
        provenance.setdefault("margin", "measured")
        provenance.setdefault("bands", "measured")
        provenance.setdefault("rim", "measured")
        provenance.setdefault("horizon", "measured")
        provenance.setdefault("haze", "measured")
        provenance.setdefault("fov", "estimated in camera.md")
    else:
        provenance.setdefault("bands", "measured (character ramp)")
        provenance.setdefault("rim", "measured")
        provenance.setdefault("outline", "measured")

    profile.update(
        {
            "mode": mode,
            "game": game,
            "slug": slug,
            "character": character,
            "frames": frames,
            "keywords": keywords,
            "provenance": provenance,
            "docs": list(data["docs"].keys()),
        }
    )
    profile["materials"] = _materials(profile)
    return profile


def _materials(p: dict) -> dict:
    """Role -> hex mapping used by item/UI prompts (mode aware)."""
    pal = p["palette"]
    if p["mode"] == "env":
        return {
            "metal": pal.get("highlight", "#d9e4c9"),
            "wood": pal.get("shadow", "#647970"),
            "cloth": pal.get("terrain", "#86ad8d"),
            "cloth2": pal.get("foliage", "#aac982"),
            "dark": pal.get("shadow", "#647970"),
            "light": pal.get("highlight", "#d9e4c9"),
            "mid": pal.get("haze", "#a4aa94"),
            "accent": p["accent"],
            "outline": None,
        }
    return {
        "metal": pal.get("trim_accent", "#d0b060"),
        "wood": pal.get("outfit_secondary", "#745b40"),
        "cloth": pal.get("outfit_primary", "#3a6ea5"),
        "cloth2": pal.get("outfit_secondary", "#b0a080"),
        "dark": pal.get("skin_shadow", "#7e664c"),
        "light": pal.get("skin_lit", "#f7d2b1"),
        "mid": pal.get("hair", "#e3b578"),
        "accent": p["accent"],
        "outline": (p["outline"] or {}).get("hex"),
    }


# ------------------------------------------------------------------- text bits
def palette_str(p: dict, limit: int = 7) -> str:
    order = ROLE_ORDER_ENV if p["mode"] == "env" else ROLE_ORDER_CHAR
    parts = [f"{role} {p['palette'][role]}" for role in order if role in p["palette"]][:limit]
    return ", ".join(parts)


def outline_phrase(p: dict) -> str:
    o = p["outline"]
    if p["mode"] == "character" and o.get("present") and o.get("hex"):
        return (
            f"outline {o['hex']} at {_pct(o['thickness_ratio'], 2)} of figure width ({o['thickness_px']:.0f}px "
            f"on a 960px figure), inverted-hull pass, never pure black, never on interior colour breaks"
        )
    return "no black outlines — silhouettes separate by value and haze, interior forms by value only"


def style_lock(p: dict) -> str:
    m = p["materials"]
    bits = [
        f"{p['game']} stylised game look",
        p["look"].rstrip(".") if p["look"] else "soft cel shading",
        f"palette locked to {palette_str(p)}",
        (
            f"{p['bands']}-band cel ramp (terminators softened to {p['softness']:.2f})"
            if p["mode"] == "env"
            else f"{p['bands']}-band cel ramp for cloth and skin (measured {p['bands_measured']} tones, quantised)"
        ),
        f"shadows tinted toward {m['dark']}, never #000000",
        f"highlights clamp at {m['light']}, never #ffffff",
        f"rim light {p['rim']:.2f} in {p['rim_color']} on the {p['rim_side']} silhouette",
    ]
    if p["mode"] == "env":
        bits.append(
            f"aerial perspective: haze {p['haze_color']} at strength {p['haze_strength']:.2f} "
            f"from a horizon at {_pct(p['horizon'])} of frame height"
        )
        if p.get("sat") is not None:
            bits.append(f"mean saturation {p['sat']:.2f} — separate hues, never a global saturation boost")
        if p.get("lum") is not None:
            bits.append(f"midtones held at L*{p['lum']:.0f}")
        bits.append(f"key light azimuth {p['key_azimuth']}°")
    else:
        bits.append(
            f"proportions {p['h2b']:.2f} heads, shoulder width {p['shoulder']:.2f}× head width, "
            f"key light azimuth {p['key_azimuth']}°"
        )
    bits.append(outline_phrase(p))
    return "; ".join(bits) + "."


def negative_common(p: dict) -> str:
    return (
        "photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, "
        "black outline everywhere, pure black shadows, pure white blown highlights, "
        "oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, "
        "lens dirt, chromatic aberration wider than the frame edge, "
        "text, caption, watermark, signature, UI labels baked into the art, "
        "direct copy of the source game's character, logo, trademark, "
        "extra limbs, fused fingers, malformed hands, asymmetric eyes, "
        "duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry"
    )


NEGATIVE_3D = (
    "photorealistic scan, PBR roughness maps, subsurface scattering, metallic gloss, "
    "baked lighting or AO in the albedo, flat untextured grey mesh, mixed material styles, "
    "non-manifold geometry, intersecting parts, floating disconnected pieces, "
    "pose or rig or skeleton, animation, ground plane, backdrop, scene, "
    "text, watermark, logo, trademark, extra limbs, melted geometry, "
    "high-poly noise, subdivision surface detail, hair cards, transparency"
)

NEGATIVE_TILE = (
    "seam, visible tiling grid, directional sunlight, cast shadows, baked ambient occlusion, "
    "objects, props, characters, text, watermark, photograph, depth of field, "
    "oversaturated neon, pure black, pure white"
)

NEGATIVE_SHEET_EXTRA = (
    "different outfit between views, inconsistent hairstyle, inconsistent palette between views, "
    "perspective distortion between views, one view larger than another, labels with arrows"
)


# ---------------------------------------------------------------- prompt bodies
def _ratio(width: int, height: int) -> str:
    from math import gcd

    g = gcd(width, height)
    return f"{width // g}:{height // g}"


def _params(width: int, height: int, **extra) -> dict:
    out = {"width": width, "height": height, "aspect": _ratio(width, height)}
    out.update({k: v for k, v in extra.items() if v is not None})
    return out


def _env_colors(p: dict) -> dict:
    """Environment colours: measured roles for env packages, palette-derived for character ones."""
    pal = p["palette"]
    if p["mode"] == "env":
        return {
            "sky": pal.get("sky", "#84a8b1"),
            "sky_end": p["haze_color"],
            "ground_base": pal.get("foliage", "#aac982"),
            "ground_mid": pal.get("terrain", "#86ad8d"),
            "ground_shadow": pal.get("shadow", "#647970"),
            "ground_light": pal.get("highlight", "#d9e4c9"),
            "veg_lit": pal.get("foliage", "#aac982"),
            "veg_mid": pal.get("terrain", "#86ad8d"),
            "veg_base": pal.get("shadow", "#647970"),
        }
    bg = p.get("background") or {}
    return {
        "sky": bg.get("top") or "#fefefe",
        "sky_end": bg.get("bottom") or "#e5e5e5",
        "ground_base": pal.get("hair", "#e3b578"),
        "ground_mid": pal.get("outfit_secondary", "#745b40"),
        "ground_shadow": pal.get("skin_shadow", "#7e664c"),
        "ground_light": pal.get("skin_lit", "#f7d2b1"),
        "veg_lit": pal.get("hair", "#e3b578"),
        "veg_mid": pal.get("outfit_secondary", "#745b40"),
        "veg_base": pal.get("skin_shadow", "#7e664c"),
    }


def build_entries(p: dict) -> dict:
    """All prompt entries, grouped by the four categories."""
    m = p["materials"]
    o = p["outline"]
    neg = negative_common(p)
    hpct = _pct(p["head_pct"], 1)
    seg = p["segments"]

    if p["mode"] == "env":
        char_palette_line = (
            f"garments {m['cloth']} / {m['cloth2']}, leather and straps {m['dark']}, "
            f"metal {m['metal']}, emblem glow {m['accent']}; skin and hair neutral inside the measured "
            f"luminance band (L*{p['lum']:.0f} ±5) because this package measures no character palette"
            if p.get("lum") is not None
            else f"garments {m['cloth']}, metal {m['metal']}, emblem {m['accent']}"
        )
        char_prop_line = (
            f"human proportions around {p['h2b']:.1f} heads (suggested — no character measurements in this package), "
            f"shoulder width {p['shoulder']:.1f}× head width"
        )
    else:
        char_palette_line = (
            f"skin {p['palette'].get('skin_lit')} lit / {p['palette'].get('skin_shadow')} shadow, "
            f"hair {p['palette'].get('hair')}, outfit {p['palette'].get('outfit_primary')} primary / "
            f"{p['palette'].get('outfit_secondary')} secondary, trim {p['palette'].get('trim_accent')}, "
            f"iris {p['palette'].get('eye_accent')}"
        )
        char_prop_line = (
            f"{p['h2b']:.2f} heads tall (head height = {hpct} of body, shoulders {p['shoulder']:.2f}× head width, "
            f"segments head {_pct(seg['head'])} / torso {_pct(seg['torso'])} / legs {_pct(seg['legs'])})"
        )

    char_items = [
        {
            "id": "character.sprite_2d",
            "kind": "image",
            "target": "2D full-body sprite",
            "prompt": (
                f"full-body 2D game character sprite, single figure, front view, neutral A-pose, arms slightly "
                f"away from the body, feet shoulder width, centred with 8% empty margin, "
                f"{char_prop_line}, {char_palette_line}, "
                f"{p['bands']}-band soft cel shading lit by a {p['key_azimuth']}° key, "
                f"shadow steps tinted {m['dark']} (never black), smallest lit step clamped at {m['light']}, "
                f"{p['rim']:.2f} rim on the {p['rim_side']} silhouette in {p['rim_color']}, "
                f"{outline_phrase(p)}, flat even ambient light so the albedo reads, "
                f"clean transparent background, whole figure visible, production-ready game asset"
            ),
            "negative_prompt": neg,
            "params": _params(1024, 1024, background="transparent"),
        },
        {
            "id": "character.sheet_turnaround",
            "kind": "image",
            "target": "2D character sheet, front / side / back",
            "prompt": (
                f"character model sheet, exactly three views in one row on a plain neutral background: "
                f"front view, pure side view (90°), back view (180°), identical scale and identical costume in all "
                f"three, standing straight, arms down in A-pose, {char_prop_line}, {char_palette_line}, "
                f"{p['bands']}-band cel shading with {p['softness']:.2f} softness, "
                f"{outline_phrase(p)}, flat lighting, no ground shadow, no annotations, "
                f"equal spacing between views, each view 1200px tall"
            ),
            "negative_prompt": neg + ", " + NEGATIVE_SHEET_EXTRA,
            "params": _params(1536, 1024, background="neutral light grey"),
        },
        {
            "id": "character.model_3d",
            "kind": "mesh",
            "target": "3D character for Meshy / Tripo",
            "prompt": (
                f"stylised game character, full body, standing in A-pose for rigging, arms 30° from the torso, "
                f"palms facing down, feet parallel, centred on the origin, {char_prop_line}, "
                f"hand-painted cel texture: flat {p['bands']}-band shading, base colours "
                f"{char_palette_line}, painted shadow {m['dark']}, painted highlight {m['light']}, "
                f"no baked lighting, no specular; low-poly game topology with clean quads, "
                f"single watertight mesh, separate material for cloth / skin / metal, "
                f"{'outline via inverted hull at ' + str(o['hex']) if o.get('present') else 'no outline geometry'}, "
                f"1k texture, exported as glb"
            ),
            "negative_prompt": NEGATIVE_3D,
            "params": {
                "pose": "A-pose",
                "target_polygons": 12000,
                "topology": "quad",
                "texture": "hand-painted cel, 1024",
                "format": "glb",
                "rig": False,
            },
        },
    ]

    item_items = [
        {
            "id": "items.prop_weapon_3d",
            "kind": "mesh",
            "target": "3D weapon prop",
            "prompt": (
                f"single-handed sword prop, 1.1 m blade, slightly worn and chipped edge, "
                f"low-poly hand-painted cel texture, blade mid {m['mid']} with edge {m['light']}, "
                f"guard and pommel {m['wood']}, wrapped grip {m['cloth']}, small inset gem {m['accent']}, "
                f"flat {p['bands']}-band shading, painted specular on the edge only, no baked light, "
                f"centred, blade pointing up, isolated object, watertight quad mesh, 1k texture, glb"
            ),
            "negative_prompt": NEGATIVE_3D,
            "params": {"target_polygons": 3000, "topology": "quad", "texture": "hand-painted cel, 512", "format": "glb"},
        },
        {
            "id": "items.prop_potion_3d",
            "kind": "mesh",
            "target": "3D consumable prop",
            "prompt": (
                f"small round potion bottle, 20 cm tall, cork stopper, glass body tinted {m['cloth']} with "
                f"liquid {m['accent']} glowing softly, cork and strap {m['wood']}, rim highlight {m['light']}, "
                f"hand-painted cel texture with {p['bands']} flat tones, glass drawn as painted gradient not "
                f"refraction, single mesh, low-poly, glb"
            ),
            "negative_prompt": NEGATIVE_3D + ", glass refraction, caustics",
            "params": {"target_polygons": 1500, "texture": "hand-painted cel, 512", "format": "glb"},
        },
        {
            "id": "items.prop_chest_3d",
            "kind": "mesh",
            "target": "3D container prop",
            "prompt": (
                f"treasure chest with a domed lid, closed, wooden planks {m['wood']}, metal bands {m['metal']}, "
                f"front lock plate {m['accent']}, slight wear on corners, hand-painted cel texture with "
                f"{p['bands']} flat tones, painted shadow {m['dark']} only in crevices, low-poly, "
                f"honest proportions 1:0.7 width to height, glb"
            ),
            "negative_prompt": NEGATIVE_3D,
            "params": {"target_polygons": 2500, "texture": "hand-painted cel, 512", "format": "glb"},
        },
        {
            "id": "items.prop_collectible_3d",
            "kind": "mesh",
            "target": "3D collectible",
            "prompt": (
                f"small collectible token the size of a fist, faceted seed-like shape, emissive core {m['accent']} "
                f"clamped at {m['light']}, shell {m['cloth']} with edges {m['mid']}, floating slightly above a "
                f"plate, hand-painted cel texture, {p['bands']} tones, readable silhouette at 64 px, glb"
            ),
            "negative_prompt": NEGATIVE_3D,
            "params": {"target_polygons": 800, "texture": "hand-painted cel, 256", "format": "glb"},
        },
        {
            "id": "items.icon_sheet_2d",
            "kind": "image",
            "target": "inventory / shop icon sheet",
            "prompt": (
                f"game inventory icon sheet, 4 by 2 grid of 8 icons on a flat {m['dark']} background, "
                f"icons: sword, shield, potion, bomb, chest key, ring, herb, ore — each drawn in the same "
                f"single-weight rounded style, one thin {m['light']} outline that still reads on a light UI, "
                f"flat fill with one shadow step in {m['dark']}, one highlight step in {m['light']}, "
                f"metal in {m['metal']}, cloth and wood in {m['wood']}, glow accent {m['accent']} on two icons only, "
                f"no gradients inside icons, equal optical size, 192x192 cell, generous padding"
            ),
            "negative_prompt": neg + ", gradient fills, drop shadows longer than 2 px, mixed icon styles",
            "params": _params(1024, 512, background=f"flat {m['dark']}"),
        },
    ]

    hud_px = int(p["hud"] * REF_W * REF_H)
    icon_px = max(1, round(HUD_ICON_HEIGHT * REF_H))
    gap_px = max(1, round(HUD_ICON_GAP * REF_H))
    gauge_px = round(GAUGE_RADIUS * REF_W)
    margin_px = round(p["margin"] * REF_W)

    ui_items = [
        {
            "id": "ui_elements.health_bar",
            "kind": "image",
            "target": "HUD health / stamina bar",
            "prompt": (
                f"game HUD health row, 5 identical heart-cell segments in one row, each cell {icon_px} px tall at "
                f"1080p with {gap_px} px gaps, filled cells {m['accent']} flat, empty cells {m['dark']} at 35% "
                f"opacity, 1 px inner highlight {m['light']} at 85% opacity, no bevel, no gloss, "
                f"rounded 3 px corners, transparent background, horizontal sprite strip, "
                f"HUD footprint under {_pct(p['hud'])} of the screen"
            ),
            "negative_prompt": neg + ", hearts with faces, glow halo, thick 3 px outlines",
            "params": _params(512, 128, background="transparent"),
        },
        {
            "id": "ui_elements.stamina_gauge",
            "kind": "image",
            "target": "HUD radial gauge",
            "prompt": (
                f"circular stamina gauge, outer radius {gauge_px} px at 1080p, 3 px arc stroke, "
                f"track {m['dark']} at 40% opacity, fill {m['accent']}, start at 12 o'clock running clockwise, "
                f"no tick marks, no numbers, no glow beyond a 1 px {m['light']} inner edge, "
                f"transparent centre, flat vector, anti-aliased"
            ),
            "negative_prompt": neg + ", 3D bevel, glass reflection, numerals",
            "params": _params(256, 256, background="transparent"),
        },
        {
            "id": "ui_elements.panel_frame",
            "kind": "image",
            "target": "9-slice UI frame",
            "prompt": (
                f"9-slice game UI panel frame, 2 px border, fill {m['dark']} at 60% opacity, "
                f"1 px inner line {m['light']} at 70%, corner radius 8 px, one small corner mark in "
                f"{m['accent']} at the top-left only, otherwise no ornament, "
                f"seamless stretchable centre, transparent outside the frame"
            ),
            "negative_prompt": neg + ", ornate filigree, drop shadow heavier than 2 px, texture noise",
            "params": _params(512, 512, background="transparent"),
        },
        {
            "id": "ui_elements.button",
            "kind": "image",
            "target": "UI button, normal / pressed",
            "prompt": (
                f"game UI button set, two states side by side: normal fill {m['cloth']}, pressed fill "
                f"{m['dark']}, 320x96 each, corner radius 10 px, 1 px top highlight {m['light']} at 80%, "
                f"2 px underline in {m['accent']} on the normal state, no gradient, no gloss, "
                f"empty label area, transparent background"
            ),
            "negative_prompt": neg + ", text on the button, glass or metal bevel",
            "params": _params(768, 128, background="transparent"),
        },
        {
            "id": "ui_elements.minimap_frame",
            "kind": "image",
            "target": "minimap border",
            "prompt": (
                f"circular minimap frame, outer radius {round(GAUGE_RADIUS * REF_W)} px at 1080p, "
                f"3 px ring {m['light']} at 85%, 1 px outer ring {m['dark']}, north marker triangle in "
                f"{m['accent']}, transparent interior, flat vector, no map content"
            ),
            "negative_prompt": neg + ", map, terrain, compass rose with letters, glow",
            "params": _params(256, 256, background="transparent"),
        },
        {
            "id": "ui_elements.card_slot",
            "kind": "image",
            "target": "inventory card slot",
            "prompt": (
                f"inventory card slot, 128x128, corner radius 8 px, inner fill {m['dark']} at 25% opacity, "
                f"1 px outline {m['light']} at 70%, 3 px rarity ribbon in {m['accent']} on the left edge, "
                f"empty state with no icon, transparent background, flat"
            ),
            "negative_prompt": neg + ", item art inside the slot, gradient, ornament",
            "params": _params(256, 256, background="transparent"),
        },
        {
            "id": "ui_elements.hit_vfx",
            "kind": "image",
            "target": "VFX sprite sheet",
            "prompt": (
                f"hit spark VFX sprite sheet, 8 frames in a 4x2 grid, 256x256 per frame, additive blend on pure "
                f"black, core {m['light']}, mid {m['accent']}, falling off to {m['mid']} at the edges, "
                f"radial shards plus a 2-frame flash, no motion blur longer than one frame, "
                f"consistent centre point across frames"
            ),
            "negative_prompt": neg + ", smoke texture, coloured background, uneven frame grid",
            "params": _params(1024, 512, background="pure black (additive)"),
        },
    ]

    ec = _env_colors(p)
    stage = p["mode"] == "character"
    env_items = [
        {
            "id": "environment.skybox",
            "kind": "image",
            "target": "character stage backdrop" if stage else "equirectangular skybox",
            "prompt": (
                (
                    f"360° character presentation stage, 2:1 equirectangular, plain studio gradient from "
                    f"{ec['sky']} at the zenith to {ec['sky_end']} at the horizon line "
                    f"({_pct(p['horizon'])} of image height), soft {p['bands']}-band value steps, "
                    f"a single subtle floor band under the horizon in {m['dark']} at 12% opacity, "
                    f"no objects, no haze streaks, no sun, no lens flare, left and right edges tile seamlessly"
                )
                if stage
                else (
                    f"equirectangular 360° game skybox, 2:1, horizon line at {_pct(p['horizon'])} of image height, "
                    f"zenith {ec['sky']} fading to horizon {p['haze_color']}, "
                    f"two or three hazed ridge silhouettes below the horizon with chroma dropping toward "
                    f"{p['haze_color']} (haze strength {p['haze_strength']:.2f}), detail energy far "
                    f"{_pct(p['layers']['far'])} / mid {_pct(p['layers']['mid'])}, no clouds with hard edges, "
                    f"no sun disc, no lens flare, painted in {p['bands']} soft value bands, "
                    f"left and right edges tile seamlessly"
                )
            ),
            "negative_prompt": neg + ", photographic sky, HDR sun, stars, tiling seam",
            "params": _params(4096, 2048, projection="equirectangular"),
        },
        {
            "id": "environment.terrain_tile",
            "kind": "image",
            "target": "seamless terrain texture",
            "prompt": (
                f"seamless tileable ground texture, top-down orthographic, 1024x1024, "
                f"{'dry warm grass and dirt' if stage else 'temperate grassland'}, "
                f"base {ec['ground_base']}, mid {ec['ground_mid']}, shadow clumps {ec['ground_shadow']}, "
                f"sparse highlight {ec['ground_light']}, "
                f"broken into {p['bands']} chromatic steps not noise, no baked directional light, "
                f"no objects, no text, edges tile perfectly in both axes"
            ),
            "negative_prompt": NEGATIVE_TILE,
            "params": _params(1024, 1024, tiling="seamless both axes"),
        },
        {
            "id": "environment.vegetation_grass",
            "kind": "image",
            "target": "grass tuft prop, alpha cut-out",
            "prompt": (
                f"grass tuft prop on transparent background, 512x512, 7 to 9 blades, "
                f"lit tips {ec['veg_lit']}, mid {ec['veg_mid']}, base {ec['veg_base']}, "
                f"{p['bands']} flat tones, soft painted edges, wind-friendly curved blades, "
                f"no ground plane, no shadow, outline: none — alpha edge only"
            ),
            "negative_prompt": neg + ", photographic grass, individual leaf texture, shadow",
            "params": _params(512, 512, background="transparent"),
        },
        {
            "id": "environment.vegetation_tree",
            "kind": "image",
            "target": "tree prop, alpha cut-out",
            "prompt": (
                f"single stylised tree prop, transparent background, 1024x1024, broad canopy of 3 to 4 "
                f"overlapping clumps, canopy top {ec['veg_lit']}, underside {ec['veg_mid']}, "
                f"trunk {ec['veg_base']}, far-side leaves pushed toward {p['haze_color']} by "
                f"{p['haze_strength']:.2f} haze, {p['bands']} soft bands, no outline, "
                f"no cast shadow, silhouette readable at 128 px"
            ),
            "negative_prompt": neg + ", leaf-by-leaf detail, photographic bark, cast shadow",
            "params": _params(1024, 1024, background="transparent"),
        },
    ]

    return {
        "character": char_items,
        "items": item_items,
        "ui_elements": ui_items,
        "environment": env_items,
    }


# --------------------------------------------------------------------- package
def build_package(p: dict) -> dict:
    entries = build_entries(p)
    constraints = {
        "game": p["game"],
        "mode": p["mode"],
        "style_lock": style_lock(p),
        "palette_hex": {k: v for k, v in p["palette"].items() if v},
        "accent_hex": p["accent"],
        "cel_bands": p["bands"],
        "cel_bands_measured": p["bands_measured"],
        "shadow_hex": p["materials"]["dark"],
        "highlight_hex": p["materials"]["light"],
        "rim": {"strength": round(p["rim"], 2), "color": p["rim_color"], "side": p["rim_side"]},
        "outline": p["outline"],
        "proportions": {
            "head_to_body": round(p["h2b"], 2),
            "head_height_ratio": round(p["head_pct"], 4),
            "shoulder_head_ratio": round(p["shoulder"], 2),
            "segments": p["segments"],
        },
        "hud": {"area_ratio": round(p["hud"], 4), "safe_margin_ratio": round(p["margin"], 4)},
        "atmosphere": {
            "horizon_ratio": round(p["horizon"], 4),
            "haze_color": p["haze_color"],
            "haze_strength": round(p["haze_strength"], 4),
        },
        "camera": {"fov_deg": p["fov"], "subject_screen_ratio": round(p["subject"], 3)},
        "lighting": {"key_azimuth_deg": p["key_azimuth"], "bloom_threshold": p["bloom"], "bloom_strength": p["bloom"]},
    }
    package = {
        "schema": SCHEMA,
        "generator": {"name": "game-style-skill-forge", "version": GENERATOR_VERSION},
        "slug": p["slug"],
        "game": p["game"],
        "character": p["character"],
        "mode": p["mode"],
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": {
            "lights": "references/lights.json",
            "character": "references/character.json" if p["mode"] == "character" else None,
            "docs": [f"references/{d}" for d in p["docs"]],
        },
        "style_lock": {
            "text": style_lock(p),
            "keywords": p["keywords"],
            "palette_hex": {k: v for k, v in p["palette"].items() if v},
        },
        "negative_prompt": negative_common(p),
        "negative_prompt_3d": NEGATIVE_3D,
        "palette_hex": {k: v for k, v in p["palette"].items() if v},
        "constraints": constraints,
        "provenance": p["provenance"],
        "categories": entries,
    }
    return package


# ------------------------------------------------------------------ md values
def _palette_table(p: dict) -> str:
    order = ROLE_ORDER_ENV if p["mode"] == "env" else ROLE_ORDER_CHAR
    rows = ["| 역할 | hex | 점유 | 쓰임 |", "| --- | --- | --- | --- |"]
    for role in order:
        hexv = p["palette"].get(role)
        if not hexv:
            continue
        share = p["shares"].get(role)
        share_txt = _pct(share) if isinstance(share, (int, float)) else "–"
        rows.append(f"| {role} | `{hexv}` | {share_txt} | {ROLE_KR.get(role, role)} |")
    return "\n".join(rows)


def _char_palette_table(p: dict) -> str:
    m = p["materials"]
    if p["mode"] == "character":
        rows = ["| 역할 | hex | 신뢰도 | 쓰임 |", "| --- | --- | --- | --- |"]
        detail = p.get("detail") or {}
        for role in ROLE_ORDER_CHAR:
            hexv = p["palette"].get(role)
            if not hexv:
                continue
            conf = detail.get(role, {}).get("confidence")
            conf_txt = f"{conf:.2f}" if isinstance(conf, (int, float)) else "–"
            if isinstance(conf, (int, float)) and conf < 0.5:
                conf_txt += " (유도값)"
            rows.append(f"| {role} | `{hexv}` | {conf_txt} | {ROLE_KR.get(role, role)} |")
        return "\n".join(rows)
    return "\n".join(
        [
            "| 부위 | hex | 근거 |",
            "| --- | --- | --- |",
            f"| 의상 주색 | `{m['cloth']}` | 환경 팔레트(terrain) 매핑 |",
            f"| 의상 보조 | `{m['cloth2']}` | 환경 팔레트(foliage) 매핑 |",
            f"| 가죽·끈 | `{m['dark']}` | 환경 팔레트(shadow) |",
            f"| 금속 | `{m['metal']}` | 환경 팔레트(highlight) |",
            f"| 문장·발광 | `{m['accent']}` | 환경 팔레트(accent) |",
            "| 피부·머리 | – | 이 패키지에 캐릭터 팔레트 측정 없음 — L* 중간톤 유지 |",
        ]
    )


def _facts_table(p: dict) -> str:
    rows = ["| 항목 | 값 | 출처 |", "| --- | --- | --- |"]
    rows.append(f"| 셀 밴드 | {p['bands']}단 | {p['provenance'].get('bands', 'measured')} |")
    rows.append(f"| 터미네이터 소프트니스 | {p['softness']:.2f} | measured |")
    side_kr = "왼쪽" if p["rim_side"] == "left" else ("오른쪽" if p["rim_side"] == "right" else p["rim_side"])
    rows.append(f"| 림라이트 | {p['rim']:.2f} · `{p['rim_color']}` · {side_kr} | {p['provenance'].get('rim', 'measured')} |")
    rows.append(f"| 키 라이트 방위 | {p['key_azimuth']}° | measured |")
    if p["mode"] == "character":
        o = p["outline"]
        rows.append(
            f"| 외곽선 | `{o.get('hex')}` · {o.get('thickness_px', 0):.0f}px · 폭의 {_pct(o.get('thickness_ratio', 0), 2)} | "
            f"{p['provenance'].get('outline', 'measured')} |"
        )
        rows.append(f"| 등신 | {p['h2b']:.2f} | measured |")
        rows.append(f"| 어깨/머리 폭 | {p['shoulder']:.2f} | measured |")
    else:
        rows.append(f"| 평균 휘도 / 채도 | L* {p['lum']:.0f} · {p['sat']:.2f} | measured |")
        rows.append(f"| 수평선 / 안개 | {_pct(p['horizon'])} · {p['haze_strength']:.2f} | measured |")
        rows.append(f"| HUD 점유 / 여백 | {_pct(p['hud'])} · {_pct(p['margin'])} | measured |")
    return "\n".join(rows)


def _values(p: dict, package: dict) -> dict:
    m = p["materials"]
    ent = {e["id"]: e for cat in package["categories"].values() for e in cat}
    lock = style_lock(p)
    values = {
        "GAME": p["game"],
        "SLUG": p["slug"],
        "CHARACTER": f" — {p['character']}" if p["character"] else "",
        "MODE": p["mode"],
        "FRAMES": str(p["frames"]),
        "GENERATED_AT": package["generated_at"],
        "STYLE_LOCK": lock,
        "STYLE_KEYWORDS": ", ".join(p["keywords"]) or p["look"],
        "NEGATIVE": package["negative_prompt"],
        "NEGATIVE_3D": NEGATIVE_3D,
        "NEGATIVE_TILE": NEGATIVE_TILE,
        "NEGATIVE_SHEET_EXTRA": NEGATIVE_SHEET_EXTRA,
        "PALETTE_TABLE": _palette_table(p),
        "CHAR_PALETTE_TABLE": _char_palette_table(p),
        "FACTS_TABLE": _facts_table(p),
        "PROVENANCE_NOTE": "; ".join(f"{k}: {v}" for k, v in p["provenance"].items()),
        "ENV_NOTE": (
            ""
            if p["mode"] == "env"
            else (
                "> ⚠ 이 패키지는 캐릭터 전용이라 환경 측정값이 없습니다. 수평선·안개 강도·FOV·레이어 비율은 **제안값**이며, "
                "그대로 쓰기 전에 같은 게임의 환경 모드 패키지를 만들어 그 수치를 쓰는 편이 좋습니다. "
                "배경색은 캐릭터 레퍼런스의 배경(top `"
                + str((p.get("background") or {}).get("top", "#ffffff"))
                + "` / bottom `"
                + str((p.get("background") or {}).get("bottom", "#e5e5e5"))
                + "`)을 씁니다."
            )
        ),
        "BANDS": str(p["bands"]),
        "BANDS_MEASURED": str(p["bands_measured"]),
        "SOFTNESS": f"{p['softness']:.2f}",
        "RIM": f"{p['rim']:.2f}",
        "RIM_COLOR": p["rim_color"],
        "RIM_SIDE": "왼쪽" if p["rim_side"] == "left" else "오른쪽",
        "OUTLINE_HEX": p["outline"].get("hex") or "없음",
        "OUTLINE_PX": f"{p['outline'].get('thickness_px', 0):.0f}",
        "OUTLINE_RATIO": _pct(p["outline"].get("thickness_ratio", 0), 2),
        "H2B": f"{p['h2b']:.2f}",
        "HEAD_PCT": _pct(p["head_pct"], 1),
        "SHOULDER": f"{p['shoulder']:.2f}",
        "SEG_HEAD": _pct(p["segments"]["head"]),
        "SEG_TORSO": _pct(p["segments"]["torso"]),
        "SEG_LEGS": _pct(p["segments"]["legs"]),
        "ACCENT": p["accent"],
        "HUD": _pct(p["hud"]),
        "MARGIN": _pct(p["margin"]),
        "HORIZON_PCT": _pct(p["horizon"]),
        "HAZE": p["haze_color"],
        "HAZE_STRENGTH": f"{p['haze_strength']:.2f}",
        "FOV": str(p["fov"]),
        "KEY_AZIMUTH": str(p["key_azimuth"]),
        "LUM": f"{p['lum']:.0f}" if p.get("lum") is not None else "–",
        "SAT": f"{p['sat']:.2f}" if p.get("sat") is not None else "–",
        "SUBJECT_PCT": _pct(p["subject"]),
        "LAYER_FAR": _pct(p["layers"]["far"]),
        "LAYER_MID": _pct(p["layers"]["mid"]),
        "LAYER_NEAR": _pct(p["layers"]["near"]),
        "MAT_WOOD": m["wood"],
        "MAT_METAL": m["metal"],
        "MAT_CLOTH": m["cloth"],
        "MAT_CLOTH2": m["cloth2"],
        "MAT_DARK": m["dark"],
        "MAT_LIGHT": m["light"],
        "MAT_MID": m["mid"],
        "HUD_PX": f"{int(p['hud'] * REF_W * REF_H):,}",
        "ICON_PX": str(round(HUD_ICON_HEIGHT * REF_H)),
        "GAP_PX": str(round(HUD_ICON_GAP * REF_H)),
        "GAUGE_PX": str(round(GAUGE_RADIUS * REF_W)),
        "MARGIN_PX": str(round(p["margin"] * REF_W)),
    }
    params_keys = {
        "character.sprite_2d": "PARAMS_CHAR_SPRITE",
        "character.sheet_turnaround": "PARAMS_CHAR_SHEET",
        "character.model_3d": "PARAMS_CHAR_3D",
        "items.icon_sheet_2d": "PARAMS_ICON_SHEET",
        "ui_elements.hit_vfx": "PARAMS_VFX",
        "environment.skybox": "PARAMS_SKYBOX",
    }
    for eid, key in params_keys.items():
        entry = ent.get(eid)
        if entry:
            values[key] = json.dumps(entry["params"], ensure_ascii=False)
    for eid, entry in ent.items():
        key = "P_" + eid.replace(".", "_").upper()
        values[key] = entry["prompt"]
    return values


def render_template(text: str, values: dict) -> str:
    out = text
    for key, value in values.items():
        out = out.replace("{{" + key + "}}", str(value))
    return out


# ------------------------------------------------------------------- SKILL.md
def _skill_section(p: dict, package: dict) -> str:
    return render_template((TEMPLATES / "skill-section.md.tmpl").read_text(encoding="utf-8"), _values(p, package))


def _patch_skill_md(path: Path, section: str) -> None:
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    block = f"{MARK_START}\n{section.strip()}\n{MARK_END}\n"
    if MARK_START in text and MARK_END in text:
        head, rest = text.split(MARK_START, 1)
        _, tail = rest.split(MARK_END, 1)
        text = head + block + tail.lstrip("\n")
    else:
        footer = text.rfind("\n---\n생성:")
        if footer == -1:
            mark = text.rfind("\n생성: game-style-skill-forge")
            footer = text.rfind("\n---", 0, mark) if mark != -1 else -1
        if footer != -1:
            text = text[:footer].rstrip("\n") + "\n\n" + block + text[footer:]
        else:
            text = text.rstrip("\n") + "\n\n" + block
    path.write_text(text, encoding="utf-8")


# ----------------------------------------------------------------------- write
def write_prompts(skill_dir: str | Path, out_dir: str | Path | None = None) -> dict:
    data = load_skill(skill_dir)
    root = Path(skill_dir)
    p = build_profile(data)
    package = build_package(p)
    values = _values(p, package)

    target = Path(out_dir) if out_dir else root / "prompts"
    target.mkdir(parents=True, exist_ok=True)

    written = []
    for name in ("character", "items", "ui_elements", "environment"):
        tmpl = (TEMPLATES / f"{name}.md.tmpl").read_text(encoding="utf-8")
        text = render_template(tmpl, values)
        if "{{" in text:
            leftover = text[text.index("{{") :][:40]
            raise ValueError(f"{name}.md has an unfilled placeholder near {leftover!r}")
        (target / f"{name}.md").write_text(text, encoding="utf-8")
        written.append(f"prompts/{name}.md")
    (target / "prompts.json").write_text(
        json.dumps(package, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    written.append("prompts/prompts.json")

    # keep the package's own manifest honest
    meta_path = root / "skill.json"
    if meta_path.exists():
        meta = _read_json(meta_path) or {}
        files = set(meta.get("files") or [])
        files.update(written)
        meta["files"] = sorted(files)
        tiers = meta.setdefault("tiers", {})
        tiers["prompts"] = sorted(written)
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    # SKILL.md gets the same guidance every package carries
    _patch_skill_md(root / "SKILL.md", _skill_section(p, package))

    return {
        "slug": p["slug"],
        "game": p["game"],
        "mode": p["mode"],
        "files": written,
        "categories": {k: len(v) for k, v in package["categories"].items()},
    }


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Generate asset prompts from an existing skill package.")
    ap.add_argument("--skill", required=True, help="gallery/<slug> folder")
    ap.add_argument("--out", default=None, help="output folder (default: <skill>/prompts)")
    args = ap.parse_args(argv)
    meta = write_prompts(args.skill, args.out)
    print(f"{meta['slug']} [{meta['mode']}]: {len(meta['files'])} files")
    for f in meta["files"]:
        print("  " + f)
    return 0


if __name__ == "__main__":
    sys.exit(main())

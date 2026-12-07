"""Turn measured numbers into the three reference documents."""
from __future__ import annotations

from .analyze import REGION_BANDS


def _pct(value: float) -> str:
    return f"{value * 100:.0f}%"


def _row(palette: list[dict]) -> str:
    lines = ["| role | hex | share | L* | chroma | where it lives |", "| --- | --- | --- | --- | --- | --- |"]
    hints = {
        "sky": "upper band, gradient base",
        "haze": "distance fog, horizon band",
        "foliage": "grass and canopy mid tones",
        "terrain": "ground plane, rock, path",
        "shadow": "form shadows, contact areas",
        "highlight": "sun-lit edges, bloom core",
        "accent": "HUD marks, luminous props",
    }
    for c in palette:
        lines.append(
            f"| {c['role']} | `{c['hex']}` | {_pct(c['share'])} | {c['lab'][0]:.0f} | {c['chroma']:.0f} | "
            f"{hints.get(c['role'], 'secondary tone')} |"
        )
    return "\n".join(lines)


def build_look_md(a: dict) -> str:
    p = {c["role"]: c for c in a["palette"]}
    sky = p.get("sky", {"hex": "#888888"})
    foliage = p.get("foliage", {"hex": "#889966"})
    terrain = p.get("terrain", {"hex": "#999977"})
    shadow = p.get("shadow", {"hex": "#334433"})
    highlight = p.get("highlight", {"hex": "#ffffff"})
    haze = p.get("haze", {"hex": "#cccccc"})
    accent = p.get("accent", {"hex": "#dd8844"})
    light = a["lighting"]
    atm = a["atmosphere"]
    lum = a["luminance"]
    sat = a["saturation"]

    return f"""# Look — material & shader rules

Derived from {a['meta']['frames_used']} reference frames of **{a['meta']['game']}**
(style family: `{a['meta']['style_family']}`). Numbers are measured, not invented;
re-measure after changes with `scripts/measure.py`.

## 1. Palette targets

{_row(a['palette'])}

- The image sits at **L* {lum['mean']:.0f}** on average (`p05 {lum['p05']:.0f}` / `p50 {lum['p50']:.0f}` / `p95 {lum['p95']:.0f}`).
  Keep the midtone mass in that band; do not crush it with a global multiply.
- Mean saturation **{sat['mean']:.2f}** (p10 {sat['p10']:.2f}, p90 {sat['p90']:.2f}). Colour is carried by
  local hue shifts, not by global saturation boosts.
- Absolute white for highlights: `{highlight['hex']}` — bloom and speculars clamp here, never pure `#ffffff`.
- Darkest meaningful tone: `{shadow['hex']}` (shadow temperature ≈ {a['shadow']['temperature_k']} K, i.e. cool/blue-leaning
  relative to the key light). Shadows shift **toward `{sky['hex']}` and away from black**.

## 2. Shading model

- **Cel banding: {light['cel_bands']} steps** across the lit hemisphere. Implement as a stepped
  `dot(N, L)` ramp, not as a texture: `t = floor(t * {light['cel_bands']}) / ({light['cel_bands']} - 1)`,
  then smooth only the terminator with a 2-3 px equivalent of `smoothstep`.
- **Shadow softness {light['shadow_softness']:.2f}** — terminators are soft; hard 1-bit cel outlines are wrong for this look.
- **Rim light strength {light['rim_strength']:.2f}** on silhouettes facing away from the key, tinted with
  `{haze['hex']}` at 30-50% opacity.
- **Key direction** ≈ {light['key_azimuth_deg']}° azimuth (0 = straight ahead). Keep one dominant key;
  fill comes from the sky colour `{sky['hex']}`.
- **Bloom threshold {light['bloom_threshold']:.2f}** of the luma range, **strength {light['bloom_strength']:.2f}**.
  Bloom only the highlight/sky boundary; the ground plane must stay clean.
- **Local contrast {light['contrast']:.2f}** (measured global contrast ratio ≈ {lum['contrast_ratio']:.1f}:1).
  Prefer gentle S-curve grading over strong vignettes.

## 3. Atmospheric perspective (the signature move)

- Horizon sits at **{_pct(atm['horizon_ratio'])}** of frame height; haze colour `{haze['hex']}`.
- **Haze strength {atm['haze_strength']:.2f}**: distance fog is present but light — far geometry keeps
  readable silhouettes. Fade factor by depth: `f = 1 - exp(-d * {max(0.01, atm['haze_strength'] * 0.35):.3f})`.
- Depth layers measured (detail energy): far **{_pct(atm['depth_layers']['far'])}**, mid **{_pct(atm['depth_layers']['mid'])}**,
  near **{_pct(atm['depth_layers']['near'])}**. Distant layers lose saturation and contrast before they lose luminance.
- Rule: **far = low chroma + high value**, **near = higher chroma + darker shadows**. Never draw a far ridge at
  the same saturation as the foreground.

## 4. Material recipes

- **Grass / ground**: base `{foliage['hex']}`, lit side toward `{terrain['hex']}`, shadowed clumps toward
  `{shadow['hex']}`. Break the surface with 2-3 chromatic steps, not with noise; add wind only in the near
  third of the frame.
- **Rock**: `{terrain['hex']}` desaturated 10-15%, top faces pick up `{highlight['hex']}`, undersides fall to
  `{shadow['hex']}`.
- **Water**: hue between `{sky['hex']}` and `{terrain['hex']}`, high roughness variance, foam only near
  intersections.
- **Luminous props** (shrine, HUD, malice): `{accent['hex']}` with bloom at threshold {light['bloom_threshold']:.2f}.
  This is the only place saturated colour is allowed to dominate a small area.

## 5. Post

1. Render with the {light['cel_bands']}-band ramp.
2. Apply distance fog toward `{haze['hex']}`.
3. Bloom at {light['bloom_threshold']:.2f} / {light['bloom_strength']:.2f}.
4. Gentle grade: lift shadows toward `{shadow['hex']}`, keep highlights under `{highlight['hex']}`.
5. Optional 0.5-1.0 px chromatic aberration at frame edges only; vignette ≤ 5%.

## 6. Don't

- Don't crush blacks to `#000` or push whites to `#fff`.
- Don't apply uniform saturation; hue separation does the work.
- Don't outline objects with black — silhouettes are separated by value and haze instead.
- Don't let the HUD use more than the accent colour above; see `ui.md`.
"""


def build_camera_md(a: dict) -> str:
    cam = a["camera"]
    atm = a["atmosphere"]
    return f"""# Camera — framing rules

- **FOV ≈ {cam['fov_deg']}°** horizontal. Wider than 80° flattens the mountains; narrower than 60° turns the
  scene into a corridor. Keep it in 65-75°.
- **Third-person rig**: target offset `(x {cam['offset']['x']:.1f}, y {cam['offset']['y']:.1f}, z {cam['offset']['z']:.1f})`,
  pitch **{cam['pitch_deg']}°**. The camera looks slightly down so the ground plane owns the lower half.
- **Horizon at {_pct(cam['horizon_ratio'])} of frame height** (measured). Compose the sky band to
  {_pct(REGION_BANDS['sky'][1])}, the horizon band to {_pct(REGION_BANDS['mid'][0])}-{_pct(REGION_BANDS['mid'][1])},
  foreground ground to the bottom {_pct(1 - REGION_BANDS['ground'][0])}.
- **Depth layers**: far {_pct(cam['layer_ratios']['far'])}, mid {_pct(cam['layer_ratios']['mid'])},
  near {_pct(cam['layer_ratios']['near'])} of visual detail energy. Every frame should read as three planes:
  a hazed silhouette, a readable middle, a detailed foreground.
- **Subject scale**: character occupies ~{_pct(cam['subject_screen_ratio'])} of frame height, placed on the
  lower-left or lower-right third — never dead centre unless it is a story beat.
- **Height**: camera eye ~1.7 m, looking at terrain that rises into the distance; keep the far ridge line
  inside the upper third.
- Near plane 0.1 m, far plane ≥ 2000 m so the fog curve has room.
- For cutaways: tilt to keep the horizon stable; the horizon line is the anchor, not the subject.
"""


def build_ui_md(a: dict) -> str:
    ui = a["ui"]
    p = {c["role"]: c for c in a["palette"]}
    accent = ui["accent_hex"]
    highlight = p.get("highlight", {"hex": "#f2f2f2"})["hex"]
    return f"""# UI — HUD rules

- **HUD footprint {_pct(ui['hud_area_ratio'])}** of the frame; minimalism is `{ui['minimalism']}`.
  If the HUD covers more than ~5% of the frame, it is not this style.
- **Safe margin {_pct(ui['safe_margin_ratio'])}** on every edge. Nothing anchors closer.
- **Accent colour `{accent}`** (source: `{ui['accent_source']}`). Use it for one thing at a time:
  hearts/health, stamina, or an objective marker — not two of them in the same corner.
- **Icon language**: rounded, single-weight, no gradients inside icons; a thin `{highlight}` outline
  keeps them legible over grass and sky.
- **Health row**: top-left, icon height ≈ 2.2% of frame height, 0.4% gaps, max one row.
- **Gauges**: bottom-centre, radius ≈ 3.5% of frame width, arc stroke 3-4 px, fill colour = accent.
- **Typography**: sentence case, 12-16 px equivalent, `{highlight}` at 85% opacity, no drop shadows
  heavier than 1 px.
- **Motion**: fade in over 150-250 ms, never bounce. HUD is present only when it changes state.
"""


def build_docs(a: dict) -> dict[str, str]:
    return {
        "look.md": build_look_md(a),
        "camera.md": build_camera_md(a),
        "ui.md": build_ui_md(a),
    }

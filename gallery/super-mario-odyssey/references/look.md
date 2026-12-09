# Look — material & shader rules

Derived from 3 reference frames of **Super Mario Odyssey**
(style family: `temperate-grassland`). Numbers are measured, not invented;
re-measure after changes with `scripts/measure.py`.

## 1. Palette targets

| role | hex | share | L* | chroma | where it lives |
| --- | --- | --- | --- | --- | --- |
| sky | `#bfe3dd` | 22% | 88 | 13 | upper band, gradient base |
| foliage | `#8cbe55` | 25% | 72 | 58 | grass and canopy mid tones |
| terrain | `#a5cf8e` | 13% | 79 | 38 | ground plane, rock, path |
| accent | `#5e8642` | 9% | 52 | 41 | HUD marks, luminous props |
| highlight | `#e3f3ea` | 6% | 94 | 7 | sun-lit edges, bloom core |
| shadow | `#4e7765` | 8% | 47 | 19 | form shadows, contact areas |
| haze | `#94c4d6` | 18% | 76 | 18 | distance fog, horizon band |

- The image sits at **L* 73** on average (`p05 46` / `p50 73` / `p95 93`).
  Keep the midtone mass in that band; do not crush it with a global multiply.
- Mean saturation **0.34** (p10 0.14, p90 0.58). Colour is carried by
  local hue shifts, not by global saturation boosts.
- Absolute white for highlights: `#e3f3ea` — bloom and speculars clamp here, never pure `#ffffff`.
- Darkest meaningful tone: `#4e7765` (shadow temperature ≈ 9933 K, i.e. cool/blue-leaning
  relative to the key light). Shadows shift **toward `#bfe3dd` and away from black**.

## 2. Shading model

- **Cel banding: 3 steps** across the lit hemisphere. Implement as a stepped
  `dot(N, L)` ramp, not as a texture: `t = floor(t * 3) / (3 - 1)`,
  then smooth only the terminator with a 2-3 px equivalent of `smoothstep`.
- **Shadow softness 0.76** — terminators are soft; hard 1-bit cel outlines are wrong for this look.
- **Rim light strength 0.52** on silhouettes facing away from the key, tinted with
  `#94c4d6` at 30-50% opacity.
- **Key direction** ≈ 45° azimuth (0 = straight ahead). Keep one dominant key;
  fill comes from the sky colour `#bfe3dd`.
- **Bloom threshold 0.76** of the luma range, **strength 0.51**.
  Bloom only the highlight/sky boundary; the ground plane must stay clean.
- **Local contrast 0.83** (measured global contrast ratio ≈ 6.6:1).
  Prefer gentle S-curve grading over strong vignettes.

## 3. Atmospheric perspective (the signature move)

- Horizon sits at **41%** of frame height; haze colour `#94c4d6`.
- **Haze strength 0.65**: distance fog is present but light — far geometry keeps
  readable silhouettes. Fade factor by depth: `f = 1 - exp(-d * 0.226)`.
- Depth layers measured (detail energy): far **2%**, mid **7%**,
  near **21%**. Distant layers lose saturation and contrast before they lose luminance.
- Rule: **far = low chroma + high value**, **near = higher chroma + darker shadows**. Never draw a far ridge at
  the same saturation as the foreground.

## 4. Material recipes

- **Grass / ground**: base `#8cbe55`, lit side toward `#a5cf8e`, shadowed clumps toward
  `#4e7765`. Break the surface with 2-3 chromatic steps, not with noise; add wind only in the near
  third of the frame.
- **Rock**: `#a5cf8e` desaturated 10-15%, top faces pick up `#e3f3ea`, undersides fall to
  `#4e7765`.
- **Water**: hue between `#bfe3dd` and `#a5cf8e`, high roughness variance, foam only near
  intersections.
- **Luminous props** (shrine, HUD, malice): `#5e8642` with bloom at threshold 0.76.
  This is the only place saturated colour is allowed to dominate a small area.

## 5. Post

1. Render with the 3-band ramp.
2. Apply distance fog toward `#94c4d6`.
3. Bloom at 0.76 / 0.51.
4. Gentle grade: lift shadows toward `#4e7765`, keep highlights under `#e3f3ea`.
5. Optional 0.5-1.0 px chromatic aberration at frame edges only; vignette ≤ 5%.

## 6. Don't

- Don't crush blacks to `#000` or push whites to `#fff`.
- Don't apply uniform saturation; hue separation does the work.
- Don't outline objects with black — silhouettes are separated by value and haze instead.
- Don't let the HUD use more than the accent colour above; see `ui.md`.

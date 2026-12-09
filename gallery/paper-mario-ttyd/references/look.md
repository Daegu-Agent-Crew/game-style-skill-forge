# Look — material & shader rules

Derived from 5 reference frames of **Paper Mario: The Thousand-Year Door**
(style family: `temperate-grassland`). Numbers are measured, not invented;
re-measure after changes with `scripts/measure.py`.

## 1. Palette targets

| role | hex | share | L* | chroma | where it lives |
| --- | --- | --- | --- | --- | --- |
| sky | `#809c96` | 16% | 62 | 11 | upper band, gradient base |
| foliage | `#b2b496` | 13% | 73 | 16 | grass and canopy mid tones |
| terrain | `#87aec4` | 11% | 69 | 18 | ground plane, rock, path |
| accent | `#b9d385` | 9% | 81 | 42 | HUD marks, luminous props |
| highlight | `#cce2bd` | 6% | 87 | 21 | sun-lit edges, bloom core |
| shadow | `#769383` | 11% | 58 | 15 | form shadows, contact areas |
| haze | `#8cac8d` | 33% | 67 | 21 | distance fog, horizon band |

- The image sits at **L* 70** on average (`p05 61` / `p50 69` / `p95 87`).
  Keep the midtone mass in that band; do not crush it with a global multiply.
- Mean saturation **0.27** (p10 0.16, p90 0.39). Colour is carried by
  local hue shifts, not by global saturation boosts.
- Absolute white for highlights: `#cce2bd` — bloom and speculars clamp here, never pure `#ffffff`.
- Darkest meaningful tone: `#769383` (shadow temperature ≈ 7790 K, i.e. cool/blue-leaning
  relative to the key light). Shadows shift **toward `#809c96` and away from black**.

## 2. Shading model

- **Cel banding: 3 steps** across the lit hemisphere. Implement as a stepped
  `dot(N, L)` ramp, not as a texture: `t = floor(t * 3) / (3 - 1)`,
  then smooth only the terminator with a 2-3 px equivalent of `smoothstep`.
- **Shadow softness 0.65** — terminators are soft; hard 1-bit cel outlines are wrong for this look.
- **Rim light strength 0.54** on silhouettes facing away from the key, tinted with
  `#8cac8d` at 30-50% opacity.
- **Key direction** ≈ 315° azimuth (0 = straight ahead). Keep one dominant key;
  fill comes from the sky colour `#809c96`.
- **Bloom threshold 0.71** of the luma range, **strength 0.40**.
  Bloom only the highlight/sky boundary; the ground plane must stay clean.
- **Local contrast 0.34** (measured global contrast ratio ≈ 2.7:1).
  Prefer gentle S-curve grading over strong vignettes.

## 3. Atmospheric perspective (the signature move)

- Horizon sits at **41%** of frame height; haze colour `#8cac8d`.
- **Haze strength 0.38**: distance fog is present but light — far geometry keeps
  readable silhouettes. Fade factor by depth: `f = 1 - exp(-d * 0.134)`.
- Depth layers measured (detail energy): far **7%**, mid **8%**,
  near **16%**. Distant layers lose saturation and contrast before they lose luminance.
- Rule: **far = low chroma + high value**, **near = higher chroma + darker shadows**. Never draw a far ridge at
  the same saturation as the foreground.

## 4. Material recipes

- **Grass / ground**: base `#b2b496`, lit side toward `#87aec4`, shadowed clumps toward
  `#769383`. Break the surface with 2-3 chromatic steps, not with noise; add wind only in the near
  third of the frame.
- **Rock**: `#87aec4` desaturated 10-15%, top faces pick up `#cce2bd`, undersides fall to
  `#769383`.
- **Water**: hue between `#809c96` and `#87aec4`, high roughness variance, foam only near
  intersections.
- **Luminous props** (shrine, HUD, malice): `#b9d385` with bloom at threshold 0.71.
  This is the only place saturated colour is allowed to dominate a small area.

## 5. Post

1. Render with the 3-band ramp.
2. Apply distance fog toward `#8cac8d`.
3. Bloom at 0.71 / 0.40.
4. Gentle grade: lift shadows toward `#769383`, keep highlights under `#cce2bd`.
5. Optional 0.5-1.0 px chromatic aberration at frame edges only; vignette ≤ 5%.

## 6. Don't

- Don't crush blacks to `#000` or push whites to `#fff`.
- Don't apply uniform saturation; hue separation does the work.
- Don't outline objects with black — silhouettes are separated by value and haze instead.
- Don't let the HUD use more than the accent colour above; see `ui.md`.

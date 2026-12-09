# Look — material & shader rules

Derived from 4 reference frames of **Pikmin 4**
(style family: `temperate-grassland`). Numbers are measured, not invented;
re-measure after changes with `scripts/measure.py`.

## 1. Palette targets

| role | hex | share | L* | chroma | where it lives |
| --- | --- | --- | --- | --- | --- |
| sky | `#83acc8` | 16% | 68 | 20 | upper band, gradient base |
| foliage | `#83ad91` | 18% | 67 | 23 | grass and canopy mid tones |
| terrain | `#bac4ab` | 16% | 78 | 13 | ground plane, rock, path |
| accent | `#97c459` | 15% | 74 | 58 | HUD marks, luminous props |
| highlight | `#d0e2b4` | 15% | 88 | 25 | sun-lit edges, bloom core |
| shadow | `#71897c` | 8% | 55 | 12 | form shadows, contact areas |
| haze | `#99bcc1` | 13% | 74 | 12 | distance fog, horizon band |

- The image sits at **L* 71** on average (`p05 59` / `p50 70` / `p95 86`).
  Keep the midtone mass in that band; do not crush it with a global multiply.
- Mean saturation **0.30** (p10 0.13, p90 0.47). Colour is carried by
  local hue shifts, not by global saturation boosts.
- Absolute white for highlights: `#d0e2b4` — bloom and speculars clamp here, never pure `#ffffff`.
- Darkest meaningful tone: `#71897c` (shadow temperature ≈ 7648 K, i.e. cool/blue-leaning
  relative to the key light). Shadows shift **toward `#83acc8` and away from black**.

## 2. Shading model

- **Cel banding: 4 steps** across the lit hemisphere. Implement as a stepped
  `dot(N, L)` ramp, not as a texture: `t = floor(t * 4) / (4 - 1)`,
  then smooth only the terminator with a 2-3 px equivalent of `smoothstep`.
- **Shadow softness 0.61** — terminators are soft; hard 1-bit cel outlines are wrong for this look.
- **Rim light strength 0.53** on silhouettes facing away from the key, tinted with
  `#99bcc1` at 30-50% opacity.
- **Key direction** ≈ 180° azimuth (0 = straight ahead). Keep one dominant key;
  fill comes from the sky colour `#83acc8`.
- **Bloom threshold 0.70** of the luma range, **strength 0.36**.
  Bloom only the highlight/sky boundary; the ground plane must stay clean.
- **Local contrast 0.51** (measured global contrast ratio ≈ 4.1:1).
  Prefer gentle S-curve grading over strong vignettes.

## 3. Atmospheric perspective (the signature move)

- Horizon sits at **25%** of frame height; haze colour `#99bcc1`.
- **Haze strength 0.27**: distance fog is present but light — far geometry keeps
  readable silhouettes. Fade factor by depth: `f = 1 - exp(-d * 0.095)`.
- Depth layers measured (detail energy): far **6%**, mid **15%**,
  near **23%**. Distant layers lose saturation and contrast before they lose luminance.
- Rule: **far = low chroma + high value**, **near = higher chroma + darker shadows**. Never draw a far ridge at
  the same saturation as the foreground.

## 4. Material recipes

- **Grass / ground**: base `#83ad91`, lit side toward `#bac4ab`, shadowed clumps toward
  `#71897c`. Break the surface with 2-3 chromatic steps, not with noise; add wind only in the near
  third of the frame.
- **Rock**: `#bac4ab` desaturated 10-15%, top faces pick up `#d0e2b4`, undersides fall to
  `#71897c`.
- **Water**: hue between `#83acc8` and `#bac4ab`, high roughness variance, foam only near
  intersections.
- **Luminous props** (shrine, HUD, malice): `#97c459` with bloom at threshold 0.70.
  This is the only place saturated colour is allowed to dominate a small area.

## 5. Post

1. Render with the 4-band ramp.
2. Apply distance fog toward `#99bcc1`.
3. Bloom at 0.70 / 0.36.
4. Gentle grade: lift shadows toward `#71897c`, keep highlights under `#d0e2b4`.
5. Optional 0.5-1.0 px chromatic aberration at frame edges only; vignette ≤ 5%.

## 6. Don't

- Don't crush blacks to `#000` or push whites to `#fff`.
- Don't apply uniform saturation; hue separation does the work.
- Don't outline objects with black — silhouettes are separated by value and haze instead.
- Don't let the HUD use more than the accent colour above; see `ui.md`.

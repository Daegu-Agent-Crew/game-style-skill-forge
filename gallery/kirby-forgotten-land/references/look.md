# Look — material & shader rules

Derived from 5 reference frames of **Kirby and the Forgotten Land**
(style family: `temperate-grassland`). Numbers are measured, not invented;
re-measure after changes with `scripts/measure.py`.

## 1. Palette targets

| role | hex | share | L* | chroma | where it lives |
| --- | --- | --- | --- | --- | --- |
| sky | `#95b3b7` | 23% | 71 | 11 | upper band, gradient base |
| foliage | `#556748` | 22% | 41 | 20 | grass and canopy mid tones |
| terrain | `#91b553` | 9% | 69 | 53 | ground plane, rock, path |
| accent | `#bea350` | 3% | 68 | 46 | HUD marks, luminous props |
| highlight | `#dee5c5` | 15% | 90 | 17 | sun-lit edges, bloom core |
| shadow | `#4c5543` | 7% | 35 | 12 | form shadows, contact areas |
| haze | `#b4b887` | 17% | 73 | 27 | distance fog, horizon band |

- The image sits at **L* 61** on average (`p05 33` / `p50 67` / `p95 85`).
  Keep the midtone mass in that band; do not crush it with a global multiply.
- Mean saturation **0.28** (p10 0.09, p90 0.43). Colour is carried by
  local hue shifts, not by global saturation boosts.
- Absolute white for highlights: `#dee5c5` — bloom and speculars clamp here, never pure `#ffffff`.
- Darkest meaningful tone: `#4c5543` (shadow temperature ≈ 5409 K, i.e. cool/blue-leaning
  relative to the key light). Shadows shift **toward `#95b3b7` and away from black**.

## 2. Shading model

- **Cel banding: 5 steps** across the lit hemisphere. Implement as a stepped
  `dot(N, L)` ramp, not as a texture: `t = floor(t * 5) / (5 - 1)`,
  then smooth only the terminator with a 2-3 px equivalent of `smoothstep`.
- **Shadow softness 0.61** — terminators are soft; hard 1-bit cel outlines are wrong for this look.
- **Rim light strength 0.60** on silhouettes facing away from the key, tinted with
  `#b4b887` at 30-50% opacity.
- **Key direction** ≈ 315° azimuth (0 = straight ahead). Keep one dominant key;
  fill comes from the sky colour `#95b3b7`.
- **Bloom threshold 0.69** of the luma range, **strength 0.36**.
  Bloom only the highlight/sky boundary; the ground plane must stay clean.
- **Local contrast 1.00** (measured global contrast ratio ≈ 12.0:1).
  Prefer gentle S-curve grading over strong vignettes.

## 3. Atmospheric perspective (the signature move)

- Horizon sits at **36%** of frame height; haze colour `#b4b887`.
- **Haze strength 0.28**: distance fog is present but light — far geometry keeps
  readable silhouettes. Fade factor by depth: `f = 1 - exp(-d * 0.099)`.
- Depth layers measured (detail energy): far **8%**, mid **16%**,
  near **28%**. Distant layers lose saturation and contrast before they lose luminance.
- Rule: **far = low chroma + high value**, **near = higher chroma + darker shadows**. Never draw a far ridge at
  the same saturation as the foreground.

## 4. Material recipes

- **Grass / ground**: base `#556748`, lit side toward `#91b553`, shadowed clumps toward
  `#4c5543`. Break the surface with 2-3 chromatic steps, not with noise; add wind only in the near
  third of the frame.
- **Rock**: `#91b553` desaturated 10-15%, top faces pick up `#dee5c5`, undersides fall to
  `#4c5543`.
- **Water**: hue between `#95b3b7` and `#91b553`, high roughness variance, foam only near
  intersections.
- **Luminous props** (shrine, HUD, malice): `#bea350` with bloom at threshold 0.69.
  This is the only place saturated colour is allowed to dominate a small area.

## 5. Post

1. Render with the 5-band ramp.
2. Apply distance fog toward `#b4b887`.
3. Bloom at 0.69 / 0.36.
4. Gentle grade: lift shadows toward `#4c5543`, keep highlights under `#dee5c5`.
5. Optional 0.5-1.0 px chromatic aberration at frame edges only; vignette ≤ 5%.

## 6. Don't

- Don't crush blacks to `#000` or push whites to `#fff`.
- Don't apply uniform saturation; hue separation does the work.
- Don't outline objects with black — silhouettes are separated by value and haze instead.
- Don't let the HUD use more than the accent colour above; see `ui.md`.

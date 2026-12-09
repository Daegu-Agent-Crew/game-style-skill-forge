# Look — material & shader rules

Derived from 3 reference frames of **Splatoon 3**
(style family: `temperate-grassland`). Numbers are measured, not invented;
re-measure after changes with `scripts/measure.py`.

## 1. Palette targets

| role | hex | share | L* | chroma | where it lives |
| --- | --- | --- | --- | --- | --- |
| sky | `#d7efea` | 12% | 93 | 9 | upper band, gradient base |
| foliage | `#86a55c` | 24% | 64 | 41 | grass and canopy mid tones |
| terrain | `#9ec655` | 15% | 75 | 60 | ground plane, rock, path |
| accent | `#88adc9` | 11% | 69 | 19 | HUD marks, luminous props |
| highlight | `#dfe2cd` | 10% | 89 | 11 | sun-lit edges, bloom core |
| shadow | `#4c5f50` | 16% | 38 | 12 | form shadows, contact areas |
| haze | `#969c8e` | 12% | 63 | 8 | distance fog, horizon band |

- The image sits at **L* 67** on average (`p05 41` / `p50 70` / `p95 80`).
  Keep the midtone mass in that band; do not crush it with a global multiply.
- Mean saturation **0.31** (p10 0.09, p90 0.58). Colour is carried by
  local hue shifts, not by global saturation boosts.
- Absolute white for highlights: `#dfe2cd` — bloom and speculars clamp here, never pure `#ffffff`.
- Darkest meaningful tone: `#4c5f50` (shadow temperature ≈ 7157 K, i.e. cool/blue-leaning
  relative to the key light). Shadows shift **toward `#d7efea` and away from black**.

## 2. Shading model

- **Cel banding: 4 steps** across the lit hemisphere. Implement as a stepped
  `dot(N, L)` ramp, not as a texture: `t = floor(t * 4) / (4 - 1)`,
  then smooth only the terminator with a 2-3 px equivalent of `smoothstep`.
- **Shadow softness 0.74** — terminators are soft; hard 1-bit cel outlines are wrong for this look.
- **Rim light strength 0.56** on silhouettes facing away from the key, tinted with
  `#969c8e` at 30-50% opacity.
- **Key direction** ≈ 45° azimuth (0 = straight ahead). Keep one dominant key;
  fill comes from the sky colour `#d7efea`.
- **Bloom threshold 0.66** of the luma range, **strength 0.49**.
  Bloom only the highlight/sky boundary; the ground plane must stay clean.
- **Local contrast 0.90** (measured global contrast ratio ≈ 7.2:1).
  Prefer gentle S-curve grading over strong vignettes.

## 3. Atmospheric perspective (the signature move)

- Horizon sits at **20%** of frame height; haze colour `#969c8e`.
- **Haze strength 0.61**: distance fog is present but light — far geometry keeps
  readable silhouettes. Fade factor by depth: `f = 1 - exp(-d * 0.213)`.
- Depth layers measured (detail energy): far **5%**, mid **14%**,
  near **26%**. Distant layers lose saturation and contrast before they lose luminance.
- Rule: **far = low chroma + high value**, **near = higher chroma + darker shadows**. Never draw a far ridge at
  the same saturation as the foreground.

## 4. Material recipes

- **Grass / ground**: base `#86a55c`, lit side toward `#9ec655`, shadowed clumps toward
  `#4c5f50`. Break the surface with 2-3 chromatic steps, not with noise; add wind only in the near
  third of the frame.
- **Rock**: `#9ec655` desaturated 10-15%, top faces pick up `#dfe2cd`, undersides fall to
  `#4c5f50`.
- **Water**: hue between `#d7efea` and `#9ec655`, high roughness variance, foam only near
  intersections.
- **Luminous props** (shrine, HUD, malice): `#88adc9` with bloom at threshold 0.66.
  This is the only place saturated colour is allowed to dominate a small area.

## 5. Post

1. Render with the 4-band ramp.
2. Apply distance fog toward `#969c8e`.
3. Bloom at 0.66 / 0.49.
4. Gentle grade: lift shadows toward `#4c5f50`, keep highlights under `#dfe2cd`.
5. Optional 0.5-1.0 px chromatic aberration at frame edges only; vignette ≤ 5%.

## 6. Don't

- Don't crush blacks to `#000` or push whites to `#fff`.
- Don't apply uniform saturation; hue separation does the work.
- Don't outline objects with black — silhouettes are separated by value and haze instead.
- Don't let the HUD use more than the accent colour above; see `ui.md`.

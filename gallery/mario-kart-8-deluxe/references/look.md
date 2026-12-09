# Look — material & shader rules

Derived from 4 reference frames of **Mario Kart 8 Deluxe**
(style family: `temperate-grassland`). Numbers are measured, not invented;
re-measure after changes with `scripts/measure.py`.

## 1. Palette targets

| role | hex | share | L* | chroma | where it lives |
| --- | --- | --- | --- | --- | --- |
| sky | `#93c7c6` | 19% | 77 | 18 | upper band, gradient base |
| foliage | `#778240` | 4% | 52 | 37 | grass and canopy mid tones |
| terrain | `#789b9a` | 14% | 61 | 13 | ground plane, rock, path |
| accent | `#be9e5d` | 2% | 67 | 38 | HUD marks, luminous props |
| highlight | `#b6d6be` | 11% | 83 | 17 | sun-lit edges, bloom core |
| shadow | `#6a826a` | 3% | 52 | 17 | form shadows, contact areas |
| haze | `#94ac8d` | 47% | 68 | 20 | distance fog, horizon band |

- The image sits at **L* 67** on average (`p05 58` / `p50 67` / `p95 79`).
  Keep the midtone mass in that band; do not crush it with a global multiply.
- Mean saturation **0.26** (p10 0.17, p90 0.36). Colour is carried by
  local hue shifts, not by global saturation boosts.
- Absolute white for highlights: `#b6d6be` — bloom and speculars clamp here, never pure `#ffffff`.
- Darkest meaningful tone: `#6a826a` (shadow temperature ≈ 6600 K, i.e. cool/blue-leaning
  relative to the key light). Shadows shift **toward `#93c7c6` and away from black**.

## 2. Shading model

- **Cel banding: 4 steps** across the lit hemisphere. Implement as a stepped
  `dot(N, L)` ramp, not as a texture: `t = floor(t * 4) / (4 - 1)`,
  then smooth only the terminator with a 2-3 px equivalent of `smoothstep`.
- **Shadow softness 0.58** — terminators are soft; hard 1-bit cel outlines are wrong for this look.
- **Rim light strength 0.55** on silhouettes facing away from the key, tinted with
  `#94ac8d` at 30-50% opacity.
- **Key direction** ≈ 158° azimuth (0 = straight ahead). Keep one dominant key;
  fill comes from the sky colour `#93c7c6`.
- **Bloom threshold 0.65** of the luma range, **strength 0.33**.
  Bloom only the highlight/sky boundary; the ground plane must stay clean.
- **Local contrast 0.54** (measured global contrast ratio ≈ 4.3:1).
  Prefer gentle S-curve grading over strong vignettes.

## 3. Atmospheric perspective (the signature move)

- Horizon sits at **32%** of frame height; haze colour `#94ac8d`.
- **Haze strength 0.19**: distance fog is present but light — far geometry keeps
  readable silhouettes. Fade factor by depth: `f = 1 - exp(-d * 0.067)`.
- Depth layers measured (detail energy): far **9%**, mid **14%**,
  near **18%**. Distant layers lose saturation and contrast before they lose luminance.
- Rule: **far = low chroma + high value**, **near = higher chroma + darker shadows**. Never draw a far ridge at
  the same saturation as the foreground.

## 4. Material recipes

- **Grass / ground**: base `#778240`, lit side toward `#789b9a`, shadowed clumps toward
  `#6a826a`. Break the surface with 2-3 chromatic steps, not with noise; add wind only in the near
  third of the frame.
- **Rock**: `#789b9a` desaturated 10-15%, top faces pick up `#b6d6be`, undersides fall to
  `#6a826a`.
- **Water**: hue between `#93c7c6` and `#789b9a`, high roughness variance, foam only near
  intersections.
- **Luminous props** (shrine, HUD, malice): `#be9e5d` with bloom at threshold 0.65.
  This is the only place saturated colour is allowed to dominate a small area.

## 5. Post

1. Render with the 4-band ramp.
2. Apply distance fog toward `#94ac8d`.
3. Bloom at 0.65 / 0.33.
4. Gentle grade: lift shadows toward `#6a826a`, keep highlights under `#b6d6be`.
5. Optional 0.5-1.0 px chromatic aberration at frame edges only; vignette ≤ 5%.

## 6. Don't

- Don't crush blacks to `#000` or push whites to `#fff`.
- Don't apply uniform saturation; hue separation does the work.
- Don't outline objects with black — silhouettes are separated by value and haze instead.
- Don't let the HUD use more than the accent colour above; see `ui.md`.

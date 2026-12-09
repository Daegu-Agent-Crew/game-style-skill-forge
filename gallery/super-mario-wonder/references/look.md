# Look — material & shader rules

Derived from 6 reference frames of **Super Mario Bros. Wonder**
(style family: `temperate-grassland`). Numbers are measured, not invented;
re-measure after changes with `scripts/measure.py`.

## 1. Palette targets

| role | hex | share | L* | chroma | where it lives |
| --- | --- | --- | --- | --- | --- |
| sky | `#84b2b6` | 22% | 70 | 16 | upper band, gradient base |
| foliage | `#95c56d` | 13% | 74 | 50 | grass and canopy mid tones |
| terrain | `#84a36b` | 12% | 63 | 33 | ground plane, rock, path |
| accent | `#aecf9a` | 9% | 80 | 31 | HUD marks, luminous props |
| highlight | `#c6e1c4` | 21% | 87 | 18 | sun-lit edges, bloom core |
| shadow | `#709281` | 0% | 58 | 16 | form shadows, contact areas |
| haze | `#7ea48a` | 23% | 64 | 20 | distance fog, horizon band |

- The image sits at **L* 72** on average (`p05 61` / `p50 72` / `p95 87`).
  Keep the midtone mass in that band; do not crush it with a global multiply.
- Mean saturation **0.27** (p10 0.17, p90 0.41). Colour is carried by
  local hue shifts, not by global saturation boosts.
- Absolute white for highlights: `#c6e1c4` — bloom and speculars clamp here, never pure `#ffffff`.
- Darkest meaningful tone: `#709281` (shadow temperature ≈ 8259 K, i.e. cool/blue-leaning
  relative to the key light). Shadows shift **toward `#84b2b6` and away from black**.

## 2. Shading model

- **Cel banding: 4 steps** across the lit hemisphere. Implement as a stepped
  `dot(N, L)` ramp, not as a texture: `t = floor(t * 4) / (4 - 1)`,
  then smooth only the terminator with a 2-3 px equivalent of `smoothstep`.
- **Shadow softness 0.65** — terminators are soft; hard 1-bit cel outlines are wrong for this look.
- **Rim light strength 0.53** on silhouettes facing away from the key, tinted with
  `#7ea48a` at 30-50% opacity.
- **Key direction** ≈ 22° azimuth (0 = straight ahead). Keep one dominant key;
  fill comes from the sky colour `#84b2b6`.
- **Bloom threshold 0.71** of the luma range, **strength 0.40**.
  Bloom only the highlight/sky boundary; the ground plane must stay clean.
- **Local contrast 0.42** (measured global contrast ratio ≈ 3.4:1).
  Prefer gentle S-curve grading over strong vignettes.

## 3. Atmospheric perspective (the signature move)

- Horizon sits at **42%** of frame height; haze colour `#7ea48a`.
- **Haze strength 0.38**: distance fog is present but light — far geometry keeps
  readable silhouettes. Fade factor by depth: `f = 1 - exp(-d * 0.134)`.
- Depth layers measured (detail energy): far **6%**, mid **10%**,
  near **16%**. Distant layers lose saturation and contrast before they lose luminance.
- Rule: **far = low chroma + high value**, **near = higher chroma + darker shadows**. Never draw a far ridge at
  the same saturation as the foreground.

## 4. Material recipes

- **Grass / ground**: base `#95c56d`, lit side toward `#84a36b`, shadowed clumps toward
  `#709281`. Break the surface with 2-3 chromatic steps, not with noise; add wind only in the near
  third of the frame.
- **Rock**: `#84a36b` desaturated 10-15%, top faces pick up `#c6e1c4`, undersides fall to
  `#709281`.
- **Water**: hue between `#84b2b6` and `#84a36b`, high roughness variance, foam only near
  intersections.
- **Luminous props** (shrine, HUD, malice): `#aecf9a` with bloom at threshold 0.71.
  This is the only place saturated colour is allowed to dominate a small area.

## 5. Post

1. Render with the 4-band ramp.
2. Apply distance fog toward `#7ea48a`.
3. Bloom at 0.71 / 0.40.
4. Gentle grade: lift shadows toward `#709281`, keep highlights under `#c6e1c4`.
5. Optional 0.5-1.0 px chromatic aberration at frame edges only; vignette ≤ 5%.

## 6. Don't

- Don't crush blacks to `#000` or push whites to `#fff`.
- Don't apply uniform saturation; hue separation does the work.
- Don't outline objects with black — silhouettes are separated by value and haze instead.
- Don't let the HUD use more than the accent colour above; see `ui.md`.

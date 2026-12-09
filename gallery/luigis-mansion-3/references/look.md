# Look — material & shader rules

Derived from 5 reference frames of **Luigi's Mansion 3**
(style family: `temperate-grassland`). Numbers are measured, not invented;
re-measure after changes with `scripts/measure.py`.

## 1. Palette targets

| role | hex | share | L* | chroma | where it lives |
| --- | --- | --- | --- | --- | --- |
| sky | `#5b6668` | 18% | 42 | 5 | upper band, gradient base |
| foliage | `#2d533e` | 32% | 32 | 21 | grass and canopy mid tones |
| terrain | `#442514` | 14% | 18 | 22 | ground plane, rock, path |
| accent | `#337657` | 2% | 45 | 31 | HUD marks, luminous props |
| highlight | `#aba774` | 2% | 68 | 28 | sun-lit edges, bloom core |
| shadow | `#171715` | 17% | 8 | 1 | form shadows, contact areas |
| haze | `#a99436` | 6% | 62 | 51 | distance fog, horizon band |

- The image sits at **L* 32** on average (`p05 9` / `p50 31` / `p95 66`).
  Keep the midtone mass in that band; do not crush it with a global multiply.
- Mean saturation **0.62** (p10 0.21, p90 0.87). Colour is carried by
  local hue shifts, not by global saturation boosts.
- Absolute white for highlights: `#aba774` — bloom and speculars clamp here, never pure `#ffffff`.
- Darkest meaningful tone: `#171715` (shadow temperature ≈ 5742 K, i.e. cool/blue-leaning
  relative to the key light). Shadows shift **toward `#5b6668` and away from black**.

## 2. Shading model

- **Cel banding: 3 steps** across the lit hemisphere. Implement as a stepped
  `dot(N, L)` ramp, not as a texture: `t = floor(t * 3) / (3 - 1)`,
  then smooth only the terminator with a 2-3 px equivalent of `smoothstep`.
- **Shadow softness 0.50** — terminators are soft; hard 1-bit cel outlines are wrong for this look.
- **Rim light strength 0.75** on silhouettes facing away from the key, tinted with
  `#a99436` at 30-50% opacity.
- **Key direction** ≈ 0° azimuth (0 = straight ahead). Keep one dominant key;
  fill comes from the sky colour `#5b6668`.
- **Bloom threshold 0.54** of the luma range, **strength 0.25**.
  Bloom only the highlight/sky boundary; the ground plane must stay clean.
- **Local contrast 1.00** (measured global contrast ratio ≈ 9.2:1).
  Prefer gentle S-curve grading over strong vignettes.

## 3. Atmospheric perspective (the signature move)

- Horizon sits at **17%** of frame height; haze colour `#a99436`.
- **Haze strength 0.00**: distance fog is present but light — far geometry keeps
  readable silhouettes. Fade factor by depth: `f = 1 - exp(-d * 0.010)`.
- Depth layers measured (detail energy): far **23%**, mid **19%**,
  near **20%**. Distant layers lose saturation and contrast before they lose luminance.
- Rule: **far = low chroma + high value**, **near = higher chroma + darker shadows**. Never draw a far ridge at
  the same saturation as the foreground.

## 4. Material recipes

- **Grass / ground**: base `#2d533e`, lit side toward `#442514`, shadowed clumps toward
  `#171715`. Break the surface with 2-3 chromatic steps, not with noise; add wind only in the near
  third of the frame.
- **Rock**: `#442514` desaturated 10-15%, top faces pick up `#aba774`, undersides fall to
  `#171715`.
- **Water**: hue between `#5b6668` and `#442514`, high roughness variance, foam only near
  intersections.
- **Luminous props** (shrine, HUD, malice): `#337657` with bloom at threshold 0.54.
  This is the only place saturated colour is allowed to dominate a small area.

## 5. Post

1. Render with the 3-band ramp.
2. Apply distance fog toward `#a99436`.
3. Bloom at 0.54 / 0.25.
4. Gentle grade: lift shadows toward `#171715`, keep highlights under `#aba774`.
5. Optional 0.5-1.0 px chromatic aberration at frame edges only; vignette ≤ 5%.

## 6. Don't

- Don't crush blacks to `#000` or push whites to `#fff`.
- Don't apply uniform saturation; hue separation does the work.
- Don't outline objects with black — silhouettes are separated by value and haze instead.
- Don't let the HUD use more than the accent colour above; see `ui.md`.

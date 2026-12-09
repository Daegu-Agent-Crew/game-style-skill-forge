# Look — material & shader rules

Derived from 4 reference frames of **Yoshi's Crafted World**
(style family: `temperate-grassland`). Numbers are measured, not invented;
re-measure after changes with `scripts/measure.py`.

## 1. Palette targets

| role | hex | share | L* | chroma | where it lives |
| --- | --- | --- | --- | --- | --- |
| sky | `#79a2a1` | 13% | 64 | 14 | upper band, gradient base |
| foliage | `#accd90` | 10% | 79 | 35 | grass and canopy mid tones |
| terrain | `#b5b692` | 8% | 73 | 20 | ground plane, rock, path |
| accent | `#83ad53` | 5% | 66 | 51 | HUD marks, luminous props |
| highlight | `#cde4c6` | 15% | 88 | 18 | sun-lit edges, bloom core |
| shadow | `#729382` | 14% | 58 | 16 | form shadows, contact areas |
| haze | `#89a88a` | 33% | 66 | 21 | distance fog, horizon band |

- The image sits at **L* 72** on average (`p05 62` / `p50 72` / `p95 87`).
  Keep the midtone mass in that band; do not crush it with a global multiply.
- Mean saturation **0.25** (p10 0.16, p90 0.38). Colour is carried by
  local hue shifts, not by global saturation boosts.
- Absolute white for highlights: `#cde4c6` — bloom and speculars clamp here, never pure `#ffffff`.
- Darkest meaningful tone: `#729382` (shadow temperature ≈ 8129 K, i.e. cool/blue-leaning
  relative to the key light). Shadows shift **toward `#79a2a1` and away from black**.

## 2. Shading model

- **Cel banding: 3 steps** across the lit hemisphere. Implement as a stepped
  `dot(N, L)` ramp, not as a texture: `t = floor(t * 3) / (3 - 1)`,
  then smooth only the terminator with a 2-3 px equivalent of `smoothstep`.
- **Shadow softness 0.68** — terminators are soft; hard 1-bit cel outlines are wrong for this look.
- **Rim light strength 0.53** on silhouettes facing away from the key, tinted with
  `#89a88a` at 30-50% opacity.
- **Key direction** ≈ 22° azimuth (0 = straight ahead). Keep one dominant key;
  fill comes from the sky colour `#79a2a1`.
- **Bloom threshold 0.71** of the luma range, **strength 0.42**.
  Bloom only the highlight/sky boundary; the ground plane must stay clean.
- **Local contrast 0.38** (measured global contrast ratio ≈ 3.0:1).
  Prefer gentle S-curve grading over strong vignettes.

## 3. Atmospheric perspective (the signature move)

- Horizon sits at **42%** of frame height; haze colour `#89a88a`.
- **Haze strength 0.44**: distance fog is present but light — far geometry keeps
  readable silhouettes. Fade factor by depth: `f = 1 - exp(-d * 0.153)`.
- Depth layers measured (detail energy): far **7%**, mid **10%**,
  near **15%**. Distant layers lose saturation and contrast before they lose luminance.
- Rule: **far = low chroma + high value**, **near = higher chroma + darker shadows**. Never draw a far ridge at
  the same saturation as the foreground.

## 4. Material recipes

- **Grass / ground**: base `#accd90`, lit side toward `#b5b692`, shadowed clumps toward
  `#729382`. Break the surface with 2-3 chromatic steps, not with noise; add wind only in the near
  third of the frame.
- **Rock**: `#b5b692` desaturated 10-15%, top faces pick up `#cde4c6`, undersides fall to
  `#729382`.
- **Water**: hue between `#79a2a1` and `#b5b692`, high roughness variance, foam only near
  intersections.
- **Luminous props** (shrine, HUD, malice): `#83ad53` with bloom at threshold 0.71.
  This is the only place saturated colour is allowed to dominate a small area.

## 5. Post

1. Render with the 3-band ramp.
2. Apply distance fog toward `#89a88a`.
3. Bloom at 0.71 / 0.42.
4. Gentle grade: lift shadows toward `#729382`, keep highlights under `#cde4c6`.
5. Optional 0.5-1.0 px chromatic aberration at frame edges only; vignette ≤ 5%.

## 6. Don't

- Don't crush blacks to `#000` or push whites to `#fff`.
- Don't apply uniform saturation; hue separation does the work.
- Don't outline objects with black — silhouettes are separated by value and haze instead.
- Don't let the HUD use more than the accent colour above; see `ui.md`.

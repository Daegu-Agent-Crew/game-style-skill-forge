# Look — material & shader rules

Derived from 6 reference frames of **The Legend of Zelda: Breath of the Wild**
(style family: `temperate-grassland`). Numbers are measured, not invented;
re-measure after changes with `scripts/measure.py`.

## 1. Palette targets

| role | hex | share | L* | chroma | where it lives |
| --- | --- | --- | --- | --- | --- |
| sky | `#84a8b1` | 11% | 67 | 13 | upper band, gradient base |
| foliage | `#aac982` | 22% | 77 | 39 | grass and canopy mid tones |
| terrain | `#86ad8d` | 21% | 67 | 24 | ground plane, rock, path |
| accent | `#83ad53` | 5% | 66 | 51 | HUD marks, luminous props |
| highlight | `#d9e4c9` | 12% | 89 | 15 | sun-lit edges, bloom core |
| shadow | `#647970` | 18% | 49 | 10 | form shadows, contact areas |
| haze | `#a4aa94` | 7% | 69 | 12 | distance fog, horizon band |

- The image sits at **L* 70** on average (`p05 54` / `p50 70` / `p95 87`).
  Keep the midtone mass in that band; do not crush it with a global multiply.
- Mean saturation **0.23** (p10 0.11, p90 0.36). Colour is carried by
  local hue shifts, not by global saturation boosts.
- Absolute white for highlights: `#d9e4c9` — bloom and speculars clamp here, never pure `#ffffff`.
- Darkest meaningful tone: `#647970` (shadow temperature ≈ 7898 K, i.e. cool/blue-leaning
  relative to the key light). Shadows shift **toward `#84a8b1` and away from black**.

## 2. Shading model

- **Cel banding: 4 steps** across the lit hemisphere. Implement as a stepped
  `dot(N, L)` ramp, not as a texture: `t = floor(t * 4) / (4 - 1)`,
  then smooth only the terminator with a 2-3 px equivalent of `smoothstep`.
- **Shadow softness 0.57** — terminators are soft; hard 1-bit cel outlines are wrong for this look.
- **Rim light strength 0.54** on silhouettes facing away from the key, tinted with
  `#a4aa94` at 30-50% opacity.
- **Key direction** ≈ 315° azimuth (0 = straight ahead). Keep one dominant key;
  fill comes from the sky colour `#84a8b1`.
- **Bloom threshold 0.71** of the luma range, **strength 0.33**.
  Bloom only the highlight/sky boundary; the ground plane must stay clean.
- **Local contrast 0.40** (measured global contrast ratio ≈ 3.2:1).
  Prefer gentle S-curve grading over strong vignettes.

## 3. Atmospheric perspective (the signature move)

- Horizon sits at **37%** of frame height; haze colour `#a4aa94`.
- **Haze strength 0.19**: distance fog is present but light — far geometry keeps
  readable silhouettes. Fade factor by depth: `f = 1 - exp(-d * 0.065)`.
- Depth layers measured (detail energy): far **8%**, mid **17%**,
  near **22%**. Distant layers lose saturation and contrast before they lose luminance.
- Rule: **far = low chroma + high value**, **near = higher chroma + darker shadows**. Never draw a far ridge at
  the same saturation as the foreground.

## 4. Material recipes

- **Grass / ground**: base `#aac982`, lit side toward `#86ad8d`, shadowed clumps toward
  `#647970`. Break the surface with 2-3 chromatic steps, not with noise; add wind only in the near
  third of the frame.
- **Rock**: `#86ad8d` desaturated 10-15%, top faces pick up `#d9e4c9`, undersides fall to
  `#647970`.
- **Water**: hue between `#84a8b1` and `#86ad8d`, high roughness variance, foam only near
  intersections.
- **Luminous props** (shrine, HUD, malice): `#83ad53` with bloom at threshold 0.71.
  This is the only place saturated colour is allowed to dominate a small area.

## 5. Post

1. Render with the 4-band ramp.
2. Apply distance fog toward `#a4aa94`.
3. Bloom at 0.71 / 0.33.
4. Gentle grade: lift shadows toward `#647970`, keep highlights under `#d9e4c9`.
5. Optional 0.5-1.0 px chromatic aberration at frame edges only; vignette ≤ 5%.

## 6. Don't

- Don't crush blacks to `#000` or push whites to `#fff`.
- Don't apply uniform saturation; hue separation does the work.
- Don't outline objects with black — silhouettes are separated by value and haze instead.
- Don't let the HUD use more than the accent colour above; see `ui.md`.

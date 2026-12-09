# Character — Kirby (Kirby and the Forgotten Land)

Measured from **8** reference frames by silhouette
segmentation. These are pixel measurements, not estimates: re-run
`scripts/measure_character.py` after any change to the harness.

## 1. Proportions

- **Head-to-body (등신): 7.00 heads.** That is the anchor;
  a figure that reads at 6.0 or 7.8 heads is a different character.
- Head height = **14.3%** of total height.
- Shoulder width = **1.29 × head width** — shoulders
  are the second read; narrow them and the figure turns childlike.
- Segments: head **14%**, torso
  **38%**, legs **48%** of the height.
- Silhouette margin (how much air the reference leaves): top 19%,
  bottom 17%, left 2%,
  right 1% of the frame.
- Measurement confidence **0.00** (neck detection on
  1/8 frames).

| frame | subject height px | heads | confidence |
| --- | --- | --- | --- |
| frame-06.png | 484 | 7.00 | 0.00 |
| frame-08.png | 888 | 7.00 | 0.00 |
| frame-01.png | 720 | 6.15 | 1.00 |
| frame-03.png | 580 | 7.00 | 0.00 |
| frame-02.png | 804 | 7.00 | 0.00 |
| frame-07.png | 644 | 7.00 | 0.00 |
| frame-04.png | 532 | 7.00 | 0.00 |
| frame-05.png | 532 | 7.00 | 0.00 |

## 2. Palette

| role | hex | confidence | where it lives |
| --- | --- | --- | --- |
| skin_lit | `#f5b2c8` | 1.00 | face, hands, forearms — the lit side of skin |
| skin_shadow | `#a08889` | 1.00 | under-jaw, under-hair, inner arm — skin in shadow |
| hair | `#ed87b4` | 1.00 | hair mass, fringe, ponytail |
| outfit_primary | `#e85076` | 1.00 | tunic / jacket / armour main panels |
| outfit_secondary | `#ffe43b` | 1.00 | trousers, boots, sleeves of the second fabric |
| trim_accent | `#ffe635` | 1.00 | belt, straps, buckles, embroidery |
| eye_accent | `#5e504f` | 0.00 | iris — the smallest saturated note on the figure |

Rules:

- Skin is **two tokens**, never one: lit `#f5b2c8` and shadow
  `#a08889` (74% of the lit L\*). The
  shadow is warmer and more saturated, not blackened.
- Hair `#ed87b4` separates the head from the face; keep it lighter than
  the outline and darker than the skin highlight.
- Outfit is a two-tone fabric pair: `#e85076` /
  `#ffe43b`. Trim `#ffe635` is the only warm
  metal allowed on the body.
- Eye accent `#5e504f` is the smallest saturated note — iris only,
  never a glow.

## 3. Outline

- **Present**, 3.5 px
  (0.5% of figure width) — `#6d5e61`.
- Tint: **tinted** — a warm near-black, not #000.
- Implement as an inverted-hull pass: scale the mesh along its normals by
  `1.007`, render back faces only, depth-test on, colour
  `#6d5e61`. A Sobel post pass is acceptable only if thickness is kept
  within ±0.5 px of the measured value.
- Outline must not appear on interior colour boundaries (belt, sash): those are
  separated by value, not by line.

## 4. Cel shading

- **2 bands** across the lit hemisphere; measured band centres
  at L\* 5, 23, 34, 38, 52, 59.
- Shadow tone = ambient `#a08889` at **74%** of the lit
  L\*, i.e. shadows are tinted, never crushed.
- Terminator: 2-3 px soft edge (`smoothstep`), not a hard 1-bit cut.
- Do not add a third "deep shadow": the figure reads as 2 steps
  and the darkest step is the outline, which is separate.

## 5. Rim light

- Strength **0.87**, colour `#ffffff`, from the **right**
  silhouette edge (opposite the key light).
- Rim is thin (≈5.2 px at figure scale) and
  appears only where the surface turns away from camera — plain `pow(1-N·V, 2)`.
- The rim never crosses the face front; if it does, it is a fill light, not a rim.

## 6. Build checklist

1. Block the figure at **7.00 heads**, shoulders
   **1.29 × head width**.
2. Assign the seven palette tokens; no extra colours on the body.
3. Apply the 2-step ramp with `#a08889` shadows.
4. Draw the `#6d5e61` hull outline.
5. Add the right-side rim at strength 0.87.
6. Verify: `python scripts/measure_character.py --render shot.png --target references/character.json`

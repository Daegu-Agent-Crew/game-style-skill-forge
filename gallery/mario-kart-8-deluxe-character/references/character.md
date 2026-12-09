# Character — Princess Peach (Mario Kart 8 Deluxe)

Measured from **8** reference frames by silhouette
segmentation. These are pixel measurements, not estimates: re-run
`scripts/measure_character.py` after any change to the harness.

## 1. Proportions

- **Head-to-body (등신): 5.12 heads.** That is the anchor;
  a figure that reads at 6.0 or 7.8 heads is a different character.
- Head height = **19.5%** of total height.
- Shoulder width = **1.12 × head width** — shoulders
  are the second read; narrow them and the figure turns childlike.
- Segments: head **20%**, torso
  **32%**, legs **48%** of the height.
- Silhouette margin (how much air the reference leaves): top 2%,
  bottom 0%, left 17%,
  right 12% of the frame.
- Measurement confidence **1.00** (neck detection on
  5/8 frames).

| frame | subject height px | heads | confidence |
| --- | --- | --- | --- |
| frame-03.png | 948 | 5.12 | 1.00 |
| frame-02.png | 960 | 5.19 | 1.00 |
| frame-07.png | 908 | 4.52 | 0.35 |
| frame-08.png | 896 | 7.93 | 1.00 |
| frame-05.png | 864 | 4.48 | 0.35 |
| frame-01.png | 960 | 7.00 | 0.00 |
| frame-06.png | 952 | 5.91 | 1.00 |
| frame-04.png | 916 | 4.75 | 1.00 |

## 2. Palette

| role | hex | confidence | where it lives |
| --- | --- | --- | --- |
| skin_lit | `#e7b220` | 0.67 | face, hands, forearms — the lit side of skin |
| skin_shadow | `#8a431b` | 0.50 | under-jaw, under-hair, inner arm — skin in shadow |
| hair | `#909090` | 1.00 | hair mass, fringe, ponytail |
| outfit_primary | `#eb91b7` | 1.00 | tunic / jacket / armour main panels |
| outfit_secondary | `#362c2c` | 1.00 | trousers, boots, sleeves of the second fabric |
| trim_accent | `#f8ca3d` | 1.00 | belt, straps, buckles, embroidery |
| eye_accent | `#fede36` | 0.33 | iris — the smallest saturated note on the figure |

Rules:

- Skin is **two tokens**, never one: lit `#e7b220` and shadow
  `#8a431b` (49% of the lit L\*). The
  shadow is warmer and more saturated, not blackened.
- Hair `#909090` separates the head from the face; keep it lighter than
  the outline and darker than the skin highlight.
- Outfit is a two-tone fabric pair: `#eb91b7` /
  `#362c2c`. Trim `#f8ca3d` is the only warm
  metal allowed on the body.
- Eye accent `#fede36` is the smallest saturated note — iris only,
  never a glow.

## 3. Outline

- **Present**, 6.0 px
  (1.2% of figure width) — `#654146`.
- Tint: **tinted** — a warm near-black, not #000.
- Implement as an inverted-hull pass: scale the mesh along its normals by
  `1.017`, render back faces only, depth-test on, colour
  `#654146`. A Sobel post pass is acceptable only if thickness is kept
  within ±0.5 px of the measured value.
- Outline must not appear on interior colour boundaries (belt, sash): those are
  separated by value, not by line.

## 4. Cel shading

- **2 bands** across the lit hemisphere; measured band centres
  at L\* 5, 5, 38, 41, 55, 55.
- Shadow tone = ambient `#8a431b` at **49%** of the lit
  L\*, i.e. shadows are tinted, never crushed.
- Terminator: 2-3 px soft edge (`smoothstep`), not a hard 1-bit cut.
- Do not add a third "deep shadow": the figure reads as 2 steps
  and the darkest step is the outline, which is separate.

## 5. Rim light

- Strength **0.65**, colour `#fffefe`, from the **left**
  silhouette edge (opposite the key light).
- Rim is thin (≈9.0 px at figure scale) and
  appears only where the surface turns away from camera — plain `pow(1-N·V, 2)`.
- The rim never crosses the face front; if it does, it is a fill light, not a rim.

## 6. Build checklist

1. Block the figure at **5.12 heads**, shoulders
   **1.12 × head width**.
2. Assign the seven palette tokens; no extra colours on the body.
3. Apply the 2-step ramp with `#8a431b` shadows.
4. Draw the `#654146` hull outline.
5. Add the left-side rim at strength 0.65.
6. Verify: `python scripts/measure_character.py --render shot.png --target references/character.json`

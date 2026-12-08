# Character — Link (The Legend of Zelda: Breath of the Wild)

Measured from **8** reference frames by silhouette
segmentation. These are pixel measurements, not estimates: re-run
`scripts/measure_character.py` after any change to the harness.

## 1. Proportions

- **Head-to-body (등신): 6.51 heads.** That is the anchor;
  a figure that reads at 6.0 or 7.8 heads is a different character.
- Head height = **15.4%** of total height.
- Shoulder width = **1.91 × head width** — shoulders
  are the second read; narrow them and the figure turns childlike.
- Segments: head **15%**, torso
  **29%**, legs **56%** of the height.
- Silhouette margin (how much air the reference leaves): top 6%,
  bottom 7%, left 12%,
  right 13% of the frame.
- Measurement confidence **1.00** (neck detection on
  6/8 frames).

| frame | subject height px | heads | confidence |
| --- | --- | --- | --- |
| frame-08.png | 960 | 7.01 | 1.00 |
| frame-03.png | 800 | 5.67 | 1.00 |
| frame-02.png | 816 | 5.20 | 1.00 |
| frame-04.png | 840 | 6.51 | 1.00 |
| frame-05.png | 764 | 7.56 | 1.00 |
| frame-01.png | 940 | 4.03 | 1.00 |
| frame-06.png | 824 | 7.00 | 0.00 |
| frame-07.png | 928 | 7.00 | 0.00 |

## 2. Palette

| role | hex | confidence | where it lives |
| --- | --- | --- | --- |
| skin_lit | `#f7d2b1` | 1.00 | face, hands, forearms — the lit side of skin |
| skin_shadow | `#7e664c` | 1.00 | under-jaw, under-hair, inner arm — skin in shadow |
| hair | `#e3b578` | 1.00 | hair mass, fringe, ponytail |
| outfit_primary | `#009ed1` | 1.00 | tunic / jacket / armour main panels |
| outfit_secondary | `#745b40` | 1.00 | trousers, boots, sleeves of the second fabric |
| trim_accent | `#ce901a` | 1.00 | belt, straps, buckles, embroidery |
| eye_accent | `#4b3d2d` | 0.00 | iris — the smallest saturated note on the figure |

Rules:

- Skin is **two tokens**, never one: lit `#f7d2b1` and shadow
  `#7e664c` (52% of the lit L\*). The
  shadow is warmer and more saturated, not blackened.
- Hair `#e3b578` separates the head from the face; keep it lighter than
  the outline and darker than the skin highlight.
- Outfit is a two-tone fabric pair: `#009ed1` /
  `#745b40`. Trim `#ce901a` is the only warm
  metal allowed on the body.
- Eye accent `#4b3d2d` is the smallest saturated note — iris only,
  never a glow.

## 3. Outline

- **Present**, 7.0 px
  (1.3% of figure width) — `#4a4843`.
- Tint: **tinted** — a warm near-black, not #000.
- Implement as an inverted-hull pass: scale the mesh along its normals by
  `1.018`, render back faces only, depth-test on, colour
  `#4a4843`. A Sobel post pass is acceptable only if thickness is kept
  within ±0.5 px of the measured value.
- Outline must not appear on interior colour boundaries (belt, sash): those are
  separated by value, not by line.

## 4. Cel shading

- **2 bands** across the lit hemisphere; measured band centres
  at L\* 38, 48, 55, 59, 62, 66.
- Shadow tone = ambient `#7e664c` at **52%** of the lit
  L\*, i.e. shadows are tinted, never crushed.
- Terminator: 2-3 px soft edge (`smoothstep`), not a hard 1-bit cut.
- Do not add a third "deep shadow": the figure reads as 2 steps
  and the darkest step is the outline, which is separate.

## 5. Rim light

- Strength **1.00**, colour `#fdfefc`, from the **left**
  silhouette edge (opposite the key light).
- Rim is thin (≈10.5 px at figure scale) and
  appears only where the surface turns away from camera — plain `pow(1-N·V, 2)`.
- The rim never crosses the face front; if it does, it is a fill light, not a rim.

## 6. Build checklist

1. Block the figure at **6.51 heads**, shoulders
   **1.91 × head width**.
2. Assign the seven palette tokens; no extra colours on the body.
3. Apply the 2-step ramp with `#7e664c` shadows.
4. Draw the `#4a4843` hull outline.
5. Add the left-side rim at strength 1.00.
6. Verify: `python scripts/measure_character.py --render shot.png --target references/character.json`

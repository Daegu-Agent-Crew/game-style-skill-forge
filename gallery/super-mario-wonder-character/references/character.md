# Character — Luigi (Super Mario Bros. Wonder)

Measured from **7** reference frames by silhouette
segmentation. These are pixel measurements, not estimates: re-run
`scripts/measure_character.py` after any change to the harness.

## 1. Proportions

- **Head-to-body (등신): 3.19 heads.** That is the anchor;
  a figure that reads at 6.0 or 7.8 heads is a different character.
- Head height = **31.4%** of total height.
- Shoulder width = **1.28 × head width** — shoulders
  are the second read; narrow them and the figure turns childlike.
- Segments: head **31%**, torso
  **21%**, legs **48%** of the height.
- Silhouette margin (how much air the reference leaves): top 0%,
  bottom 0%, left 19%,
  right 19% of the frame.
- Measurement confidence **0.00** (neck detection on
  2/7 frames).

| frame | subject height px | heads | confidence |
| --- | --- | --- | --- |
| frame-01.png | 960 | 3.92 | 1.00 |
| frame-02.png | 956 | 2.95 | 0.35 |
| frame-06.png | 940 | 7.00 | 0.00 |
| frame-05.png | 960 | 7.00 | 0.00 |
| frame-07.png | 960 | 7.00 | 0.00 |
| frame-04.png | 960 | 7.00 | 0.00 |
| frame-03.png | 960 | 3.19 | 1.00 |

## 2. Palette

| role | hex | confidence | where it lives |
| --- | --- | --- | --- |
| skin_lit | `#febf1e` | 0.50 | face, hands, forearms — the lit side of skin |
| skin_shadow | `#b67709` | 0.50 | under-jaw, under-hair, inner arm — skin in shadow |
| hair | `#1a7a09` | 1.00 | hair mass, fringe, ponytail |
| outfit_primary | `#272c4e` | 1.00 | tunic / jacket / armour main panels |
| outfit_secondary | `#1c8d09` | 1.00 | trousers, boots, sleeves of the second fabric |
| trim_accent | `#2cc312` | 1.00 | belt, straps, buckles, embroidery |
| eye_accent | `#208f0c` | 0.50 | iris — the smallest saturated note on the figure |

Rules:

- Skin is **two tokens**, never one: lit `#febf1e` and shadow
  `#b67709` (68% of the lit L\*). The
  shadow is warmer and more saturated, not blackened.
- Hair `#1a7a09` separates the head from the face; keep it lighter than
  the outline and darker than the skin highlight.
- Outfit is a two-tone fabric pair: `#272c4e` /
  `#1c8d09`. Trim `#2cc312` is the only warm
  metal allowed on the body.
- Eye accent `#208f0c` is the smallest saturated note — iris only,
  never a glow.

## 3. Outline

- **Present**, 7.0 px
  (1.5% of figure width) — `#2d4027`.
- Tint: **tinted** — a warm near-black, not #000.
- Implement as an inverted-hull pass: scale the mesh along its normals by
  `1.021`, render back faces only, depth-test on, colour
  `#2d4027`. A Sobel post pass is acceptable only if thickness is kept
  within ±0.5 px of the measured value.
- Outline must not appear on interior colour boundaries (belt, sash): those are
  separated by value, not by line.

## 4. Cel shading

- **2 bands** across the lit hemisphere; measured band centres
  at L\* 27, 34, 48, 52, 70, 91.
- Shadow tone = ambient `#b67709` at **68%** of the lit
  L\*, i.e. shadows are tinted, never crushed.
- Terminator: 2-3 px soft edge (`smoothstep`), not a hard 1-bit cut.
- Do not add a third "deep shadow": the figure reads as 2 steps
  and the darkest step is the outline, which is separate.

## 5. Rim light

- Strength **1.00**, colour `#ffffff`, from the **right**
  silhouette edge (opposite the key light).
- Rim is thin (≈10.5 px at figure scale) and
  appears only where the surface turns away from camera — plain `pow(1-N·V, 2)`.
- The rim never crosses the face front; if it does, it is a fill light, not a rim.

## 6. Build checklist

1. Block the figure at **3.19 heads**, shoulders
   **1.28 × head width**.
2. Assign the seven palette tokens; no extra colours on the body.
3. Apply the 2-step ramp with `#b67709` shadows.
4. Draw the `#2d4027` hull outline.
5. Add the right-side rim at strength 1.00.
6. Verify: `python scripts/measure_character.py --render shot.png --target references/character.json`

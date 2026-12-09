# Character — Mario (Super Mario Odyssey)

Measured from **8** reference frames by silhouette
segmentation. These are pixel measurements, not estimates: re-run
`scripts/measure_character.py` after any change to the harness.

## 1. Proportions

- **Head-to-body (등신): 6.54 heads.** That is the anchor;
  a figure that reads at 6.0 or 7.8 heads is a different character.
- Head height = **15.3%** of total height.
- Shoulder width = **1.11 × head width** — shoulders
  are the second read; narrow them and the figure turns childlike.
- Segments: head **15%**, torso
  **43%**, legs **42%** of the height.
- Silhouette margin (how much air the reference leaves): top 5%,
  bottom 4%, left 32%,
  right 26% of the frame.
- Measurement confidence **0.50** (neck detection on
  4/8 frames).

| frame | subject height px | heads | confidence |
| --- | --- | --- | --- |
| frame-06.png | 852 | 6.60 | 1.00 |
| frame-07.png | 852 | 6.60 | 1.00 |
| frame-05.png | 844 | 6.54 | 1.00 |
| frame-08.png | 864 | 6.50 | 1.00 |
| frame-02.png | 884 | 7.00 | 0.00 |
| frame-03.png | 940 | 7.00 | 0.00 |
| frame-04.png | 960 | 7.00 | 0.00 |
| frame-01.png | 960 | 7.00 | 0.00 |

## 2. Palette

| role | hex | confidence | where it lives |
| --- | --- | --- | --- |
| skin_lit | `#e7c39d` | 1.00 | face, hands, forearms — the lit side of skin |
| skin_shadow | `#34896b` | 1.00 | under-jaw, under-hair, inner arm — skin in shadow |
| hair | `#e1c367` | 1.00 | hair mass, fringe, ponytail |
| outfit_primary | `#3868a8` | 1.00 | tunic / jacket / armour main panels |
| outfit_secondary | `#bb8e6c` | 1.00 | trousers, boots, sleeves of the second fabric |
| trim_accent | `#d8b053` | 1.00 | belt, straps, buckles, embroidery |
| eye_accent | `#22503e` | 0.00 | iris — the smallest saturated note on the figure |

Rules:

- Skin is **two tokens**, never one: lit `#e7c39d` and shadow
  `#34896b` (64% of the lit L\*). The
  shadow is warmer and more saturated, not blackened.
- Hair `#e1c367` separates the head from the face; keep it lighter than
  the outline and darker than the skin highlight.
- Outfit is a two-tone fabric pair: `#3868a8` /
  `#bb8e6c`. Trim `#d8b053` is the only warm
  metal allowed on the body.
- Eye accent `#22503e` is the smallest saturated note — iris only,
  never a glow.

## 3. Outline

- **Present**, 3.0 px
  (1.4% of figure width) — `#3a302c`.
- Tint: **tinted** — a warm near-black, not #000.
- Implement as an inverted-hull pass: scale the mesh along its normals by
  `1.020`, render back faces only, depth-test on, colour
  `#3a302c`. A Sobel post pass is acceptable only if thickness is kept
  within ±0.5 px of the measured value.
- Outline must not appear on interior colour boundaries (belt, sash): those are
  separated by value, not by line.

## 4. Cel shading

- **3 bands** across the lit hemisphere; measured band centres
  at L\* 30, 30, 30, 30, 59, 59.
- Shadow tone = ambient `#34896b` at **64%** of the lit
  L\*, i.e. shadows are tinted, never crushed.
- Terminator: 2-3 px soft edge (`smoothstep`), not a hard 1-bit cut.
- Do not add a third "deep shadow": the figure reads as 3 steps
  and the darkest step is the outline, which is separate.

## 5. Rim light

- Strength **1.00**, colour `#f3f0e7`, from the **right**
  silhouette edge (opposite the key light).
- Rim is thin (≈4.5 px at figure scale) and
  appears only where the surface turns away from camera — plain `pow(1-N·V, 2)`.
- The rim never crosses the face front; if it does, it is a fill light, not a rim.

## 6. Build checklist

1. Block the figure at **6.54 heads**, shoulders
   **1.11 × head width**.
2. Assign the seven palette tokens; no extra colours on the body.
3. Apply the 3-step ramp with `#34896b` shadows.
4. Draw the `#3a302c` hull outline.
5. Add the right-side rim at strength 1.00.
6. Verify: `python scripts/measure_character.py --render shot.png --target references/character.json`

# Character — Isabelle (Animal Crossing: New Horizons)

Measured from **6** reference frames by silhouette
segmentation. These are pixel measurements, not estimates: re-run
`scripts/measure_character.py` after any change to the harness.

## 1. Proportions

- **Head-to-body (등신): 6.50 heads.** That is the anchor;
  a figure that reads at 6.0 or 7.8 heads is a different character.
- Head height = **15.4%** of total height.
- Shoulder width = **1.11 × head width** — shoulders
  are the second read; narrow them and the figure turns childlike.
- Segments: head **15%**, torso
  **43%**, legs **41%** of the height.
- Silhouette margin (how much air the reference leaves): top 7%,
  bottom 4%, left 32%,
  right 31% of the frame.
- Measurement confidence **1.00** (neck detection on
  6/6 frames).

| frame | subject height px | heads | confidence |
| --- | --- | --- | --- |
| frame-04.png | 852 | 6.60 | 1.00 |
| frame-05.png | 852 | 6.60 | 1.00 |
| frame-03.png | 844 | 6.54 | 1.00 |
| frame-06.png | 864 | 6.50 | 1.00 |
| frame-01.png | 932 | 5.39 | 1.00 |
| frame-02.png | 960 | 5.82 | 1.00 |

## 2. Palette

| role | hex | confidence | where it lives |
| --- | --- | --- | --- |
| skin_lit | `#fec61d` | 1.00 | face, hands, forearms — the lit side of skin |
| skin_shadow | `#ff4762` | 1.00 | under-jaw, under-hair, inner arm — skin in shadow |
| hair | `#ffe926` | 1.00 | hair mass, fringe, ponytail |
| outfit_primary | `#f5f2ca` | 1.00 | tunic / jacket / armour main panels |
| outfit_secondary | `#fffe8d` | 1.00 | trousers, boots, sleeves of the second fabric |
| trim_accent | `#ffe225` | 1.00 | belt, straps, buckles, embroidery |
| eye_accent | `#922c3a` | 0.00 | iris — the smallest saturated note on the figure |

Rules:

- Skin is **two tokens**, never one: lit `#fec61d` and shadow
  `#ff4762` (71% of the lit L\*). The
  shadow is warmer and more saturated, not blackened.
- Hair `#ffe926` separates the head from the face; keep it lighter than
  the outline and darker than the skin highlight.
- Outfit is a two-tone fabric pair: `#f5f2ca` /
  `#fffe8d`. Trim `#ffe225` is the only warm
  metal allowed on the body.
- Eye accent `#922c3a` is the smallest saturated note — iris only,
  never a glow.

## 3. Outline

- **Present**, 3.0 px
  (1.4% of figure width) — `#3f3732`.
- Tint: **tinted** — a warm near-black, not #000.
- Implement as an inverted-hull pass: scale the mesh along its normals by
  `1.019`, render back faces only, depth-test on, colour
  `#3f3732`. A Sobel post pass is acceptable only if thickness is kept
  within ±0.5 px of the measured value.
- Outline must not appear on interior colour boundaries (belt, sash): those are
  separated by value, not by line.

## 4. Cel shading

- **2 bands** across the lit hemisphere; measured band centres
  at L\* 5, 30, 30, 30, 30, 41.
- Shadow tone = ambient `#ff4762` at **71%** of the lit
  L\*, i.e. shadows are tinted, never crushed.
- Terminator: 2-3 px soft edge (`smoothstep`), not a hard 1-bit cut.
- Do not add a third "deep shadow": the figure reads as 2 steps
  and the darkest step is the outline, which is separate.

## 5. Rim light

- Strength **1.00**, colour `#f3f0e7`, from the **right**
  silhouette edge (opposite the key light).
- Rim is thin (≈4.5 px at figure scale) and
  appears only where the surface turns away from camera — plain `pow(1-N·V, 2)`.
- The rim never crosses the face front; if it does, it is a fill light, not a rim.

## 6. Build checklist

1. Block the figure at **6.50 heads**, shoulders
   **1.11 × head width**.
2. Assign the seven palette tokens; no extra colours on the body.
3. Apply the 2-step ramp with `#ff4762` shadows.
4. Draw the `#3f3732` hull outline.
5. Add the right-side rim at strength 1.00.
6. Verify: `python scripts/measure_character.py --render shot.png --target references/character.json`

# Character — Inkling (Splatoon 3)

Measured from **6** reference frames by silhouette
segmentation. These are pixel measurements, not estimates: re-run
`scripts/measure_character.py` after any change to the harness.

## 1. Proportions

- **Head-to-body (등신): 5.42 heads.** That is the anchor;
  a figure that reads at 6.0 or 7.8 heads is a different character.
- Head height = **18.5%** of total height.
- Shoulder width = **1.48 × head width** — shoulders
  are the second read; narrow them and the figure turns childlike.
- Segments: head **18%**, torso
  **29%**, legs **52%** of the height.
- Silhouette margin (how much air the reference leaves): top 19%,
  bottom 19%, left 25%,
  right 24% of the frame.
- Measurement confidence **1.00** (neck detection on
  4/6 frames).

| frame | subject height px | heads | confidence |
| --- | --- | --- | --- |
| frame-05.png | 612 | 5.42 | 1.00 |
| frame-02.png | 564 | 6.06 | 1.00 |
| frame-04.png | 572 | 5.06 | 1.00 |
| frame-03.png | 816 | 7.00 | 0.00 |
| frame-06.png | 808 | 7.00 | 0.00 |
| frame-01.png | 536 | 6.62 | 1.00 |

## 2. Palette

| role | hex | confidence | where it lives |
| --- | --- | --- | --- |
| skin_lit | `#4363bc` | 1.00 | face, hands, forearms — the lit side of skin |
| skin_shadow | `#022a86` | 1.00 | under-jaw, under-hair, inner arm — skin in shadow |
| hair | `#1c3288` | 1.00 | hair mass, fringe, ponytail |
| outfit_primary | `#d1bfb1` | 1.00 | tunic / jacket / armour main panels |
| outfit_secondary | `#4c67b6` | 1.00 | trousers, boots, sleeves of the second fabric |
| trim_accent | `#0130c6` | 1.00 | belt, straps, buckles, embroidery |
| eye_accent | `#071c4d` | 0.00 | iris — the smallest saturated note on the figure |

Rules:

- Skin is **two tokens**, never one: lit `#4363bc` and shadow
  `#022a86` (49% of the lit L\*). The
  shadow is warmer and more saturated, not blackened.
- Hair `#1c3288` separates the head from the face; keep it lighter than
  the outline and darker than the skin highlight.
- Outfit is a two-tone fabric pair: `#d1bfb1` /
  `#4c67b6`. Trim `#0130c6` is the only warm
  metal allowed on the body.
- Eye accent `#071c4d` is the smallest saturated note — iris only,
  never a glow.

## 3. Outline

- **Present**, 7.0 px
  (2.0% of figure width) — `#856360`.
- Tint: **tinted** — a warm near-black, not #000.
- Implement as an inverted-hull pass: scale the mesh along its normals by
  `1.028`, render back faces only, depth-test on, colour
  `#856360`. A Sobel post pass is acceptable only if thickness is kept
  within ±0.5 px of the measured value.
- Outline must not appear on interior colour boundaries (belt, sash): those are
  separated by value, not by line.

## 4. Cel shading

- **2 bands** across the lit hemisphere; measured band centres
  at L\* 48, 52, 62, 70, 77, 80.
- Shadow tone = ambient `#022a86` at **49%** of the lit
  L\*, i.e. shadows are tinted, never crushed.
- Terminator: 2-3 px soft edge (`smoothstep`), not a hard 1-bit cut.
- Do not add a third "deep shadow": the figure reads as 2 steps
  and the darkest step is the outline, which is separate.

## 5. Rim light

- Strength **1.00**, colour `#fefffd`, from the **right**
  silhouette edge (opposite the key light).
- Rim is thin (≈10.5 px at figure scale) and
  appears only where the surface turns away from camera — plain `pow(1-N·V, 2)`.
- The rim never crosses the face front; if it does, it is a fill light, not a rim.

## 6. Build checklist

1. Block the figure at **5.42 heads**, shoulders
   **1.48 × head width**.
2. Assign the seven palette tokens; no extra colours on the body.
3. Apply the 2-step ramp with `#022a86` shadows.
4. Draw the `#856360` hull outline.
5. Add the right-side rim at strength 1.00.
6. Verify: `python scripts/measure_character.py --render shot.png --target references/character.json`

# UI — HUD rules

- **HUD footprint 6%** of the frame; minimalism is `high`.
  If the HUD covers more than ~5% of the frame, it is not this style.
- **Safe margin 4%** on every edge. Nothing anchors closer.
- **Accent colour `#aecf9a`** (source: `cluster`). Use it for one thing at a time:
  hearts/health, stamina, or an objective marker — not two of them in the same corner.
- **Icon language**: rounded, single-weight, no gradients inside icons; a thin `#c6e1c4` outline
  keeps them legible over grass and sky.
- **Health row**: top-left, icon height ≈ 2.2% of frame height, 0.4% gaps, max one row.
- **Gauges**: bottom-centre, radius ≈ 3.5% of frame width, arc stroke 3-4 px, fill colour = accent.
- **Typography**: sentence case, 12-16 px equivalent, `#c6e1c4` at 85% opacity, no drop shadows
  heavier than 1 px.
- **Motion**: fade in over 150-250 ms, never bounce. HUD is present only when it changes state.

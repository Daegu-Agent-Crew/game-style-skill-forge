"""Procedural character stand-in frames.

Used when the network is blocked (CI, offline machines) so the character mode
can be exercised end-to-end without third-party pixels: a stylised standing
figure with a *known* construction (7 heads tall, dark warm outline, a blond
head, blue tunic, tan trousers, gold belt, green eyes, three shading steps and
a rim light on the key side).

The numbers the decomposer extracts from these frames are asserted in the unit
tests, which is what makes the synthesizer verifiable offline.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SIZE = (720, 960)

PALETTE = {
    "background": (243, 239, 230),
    "skin_lit": (232, 196, 158),
    "skin_shadow": (188, 142, 108),
    "hair": (226, 196, 104),
    "hair_shadow": (176, 140, 62),
    "outfit_primary": (56, 104, 168),
    "outfit_primary_shadow": (32, 62, 116),
    "outfit_secondary": (198, 178, 138),
    "outfit_secondary_shadow": (150, 128, 92),
    "trim_accent": (216, 176, 84),
    "eye_accent": (52, 138, 108),
    "outline": (38, 26, 20),
    "rim": (255, 240, 198),
}

HEADS = 7.0  # deliberately a clean number: the extractor should recover ~7


def _mix(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


def _figure(index: int, size: tuple[int, int] = SIZE) -> Image.Image:
    w, h = size
    rng = np.random.default_rng(700 + index)
    im = Image.new("RGB", size, PALETTE["background"])
    d = ImageDraw.Draw(im, "RGBA")

    lean = (index - 2.5) * 0.012  # small pose variation between frames
    top = int(h * 0.075)
    body_h = h * (0.855 + (index % 3) * 0.012)
    head_h = body_h / HEADS
    head_w = head_h * 0.74
    cx = w * 0.5 + (index - 2.5) * 14  # shift so near-duplicate hashes stay distinct

    def poly(points, fill, outline=True):
        d.polygon(points, fill=fill)
        if outline:
            d.line(list(points) + [points[0]], fill=PALETTE["outline"], width=4, joint="curve")

    def capsule(x0, y0, x1, y1, r, fill, outline=True):
        d.line([(x0, y0), (x1, y1)], fill=fill, width=int(r * 2))
        d.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], fill=fill)
        d.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=fill)
        if outline:
            d.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], outline=PALETTE["outline"], width=3)
            d.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], outline=PALETTE["outline"], width=3)

    shoulder_y = top + head_h * 1.32
    hip_y = top + head_h * 3.55
    knee_y = top + head_h * 5.25
    ankle_y = top + head_h * 6.85
    shoulder_w = head_w * 1.18
    hip_w = head_w * 0.78

    # legs (trousers + boots)
    for side in (-1, 1):
        lx = cx + side * hip_w * (0.30 + 0.05 * (index % 3))
        capsule(lx, hip_y, lx + side * 8, knee_y, head_w * 0.19, PALETTE["outfit_secondary"])
        capsule(lx + side * 8, knee_y, lx + side * 10, ankle_y, head_w * 0.16, PALETTE["outfit_secondary_shadow"])
        capsule(lx + side * 10, ankle_y, lx + side * 14, ankle_y + head_h * 0.10, head_w * 0.20, PALETTE["outline"])

    # tunic / torso
    torso = [
        (cx - shoulder_w / 2 + lean * 20, shoulder_y),
        (cx + shoulder_w / 2 + lean * 20, shoulder_y),
        (cx + hip_w * 0.95, hip_y + head_h * 0.55),
        (cx - hip_w * 0.95, hip_y + head_h * 0.55),
    ]
    poly(torso, PALETTE["outfit_primary"])

    # tunic shadow on the away-from-key side
    shadow = [
        (cx + shoulder_w * 0.10, shoulder_y + 2),
        (cx + shoulder_w / 2, shoulder_y),
        (cx + hip_w * 0.95, hip_y + head_h * 0.55),
        (cx + hip_w * 0.20, hip_y + head_h * 0.55),
    ]
    poly(shadow, PALETTE["outfit_primary_shadow"], outline=False)
    # a soft lit band on the key side (three-step ramp, not a gradient)
    lit = [
        (cx - shoulder_w * 0.46, shoulder_y + 3),
        (cx - shoulder_w * 0.12, shoulder_y + 3),
        (cx - hip_w * 0.18, hip_y + head_h * 0.5),
        (cx - hip_w * 0.78, hip_y + head_h * 0.5),
    ]
    poly(lit, _mix(PALETTE["outfit_primary"], PALETTE["rim"], 0.22), outline=False)

    # belt
    d.rectangle(
        [cx - hip_w * 0.86, hip_y + head_h * 0.30, cx + hip_w * 0.86, hip_y + head_h * 0.52],
        fill=PALETTE["trim_accent"],
        outline=PALETTE["outline"],
        width=3,
    )

    # arms (skin from the elbow down, sleeves over the upper arm)
    for side in (-1, 1):
        sx = cx + side * (shoulder_w / 2 - head_w * 0.08)
        swing = 0.06 + 0.05 * math.sin(index * 1.7)
        ex = cx + side * (shoulder_w / 2 + head_w * (0.32 + swing) + lean * 30)
        ey = shoulder_y + head_h * (1.9 + 0.25 * math.cos(index * 1.3))
        capsule(sx, shoulder_y + head_h * 0.1, cx + side * (shoulder_w / 2 + head_w * 0.16), shoulder_y + head_h * 1.0, head_w * 0.20, PALETTE["outfit_primary"])
        capsule(cx + side * (shoulder_w / 2 + head_w * 0.16), shoulder_y + head_h * 1.0, ex, ey, head_w * 0.15, PALETTE["skin_shadow"] if side > 0 else PALETTE["skin_lit"])
        d.ellipse([ex - head_w * 0.2, ey - head_w * 0.2, ex + head_w * 0.2, ey + head_w * 0.2], fill=PALETTE["skin_lit"], outline=PALETTE["outline"], width=3)

    # neck
    d.rectangle(
        [cx - head_w * 0.16, shoulder_y - head_h * 0.28, cx + head_w * 0.16, shoulder_y + head_h * 0.06],
        fill=PALETTE["skin_shadow"],
        outline=PALETTE["outline"],
        width=3,
    )

    # head
    hx0, hy0 = cx - head_w / 2, top
    hx1, hy1 = cx + head_w / 2, top + head_h * 0.94
    d.ellipse([hx0, hy0, hx1, hy1], fill=PALETTE["skin_lit"], outline=PALETTE["outline"], width=4)
    # jaw shadow
    d.pieslice([hx0 + 3, hy1 - head_h * 0.34, hx1 - 3, hy1 + head_h * 0.08], 0, 180, fill=PALETTE["skin_shadow"])
    # ears (pointed, a small but readable silhouette feature)
    for side in (-1, 1):
        ex = cx + side * head_w * 0.52
        d.polygon(
            [
                (ex, hy0 + head_h * 0.30),
                (ex + side * head_w * 0.30, hy0 + head_h * 0.20),
                (ex + side * head_w * 0.02, hy0 + head_h * 0.52),
            ],
            fill=PALETTE["skin_lit"],
            outline=PALETTE["outline"],
            width=3,
        )

    # hair: cap, fringe, two side strands and a small ponytail
    d.chord([hx0 - head_w * 0.06, hy0 - head_h * 0.08, hx1 + head_w * 0.06, hy1 - head_h * 0.28], 180, 360, fill=PALETTE["hair"], outline=PALETTE["outline"], width=4)
    d.polygon(
        [(hx0 - head_w * 0.02, hy0 + head_h * 0.22), (cx - head_w * 0.10, hy0 - head_h * 0.02), (cx + head_w * 0.16, hy0 + head_h * 0.18)],
        fill=PALETTE["hair_shadow"],
        outline=PALETTE["outline"],
        width=3,
    )
    for side in (-1, 1):
        d.polygon(
            [
                (cx + side * head_w * 0.46, hy0 + head_h * 0.12),
                (cx + side * head_w * 0.62, hy0 + head_h * 0.62),
                (cx + side * head_w * 0.34, hy0 + head_h * 0.58),
            ],
            fill=PALETTE["hair"],
            outline=PALETTE["outline"],
            width=3,
        )
    d.polygon(
        [(cx - head_w * 0.12, hy1 - head_h * 0.10), (cx + head_w * 0.14, hy1 - head_h * 0.06), (cx + head_w * 0.02, hy1 + head_h * 0.22)],
        fill=PALETTE["hair_shadow"],
        outline=PALETTE["outline"],
        width=3,
    )

    # eyes: the only saturated green in the figure
    for side in (-1, 1):
        ex = cx + side * head_w * 0.20
        ey = top + head_h * 0.52
        d.ellipse([ex - head_w * 0.10, ey - head_h * 0.06, ex + head_w * 0.10, ey + head_h * 0.06], fill="#ffffff", outline=PALETTE["outline"], width=2)
        d.ellipse([ex - head_w * 0.05, ey - head_h * 0.05, ex + head_w * 0.05, ey + head_h * 0.05], fill=PALETTE["eye_accent"])
        d.line([(ex - head_w * 0.12, ey - head_h * 0.10), (ex + head_w * 0.12, ey - head_h * 0.10)], fill=PALETTE["hair_shadow"], width=4)

    # rim light on the key side (left), hugging the silhouette
    rim = Image.new("RGBA", size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim)
    for side in (-1,):
        rd.line(
            [
                (hx0 + 2, hy0 + head_h * 0.25),
                (hx0 + 1, hy0 + head_h * 0.70),
                (cx - shoulder_w * 0.52, shoulder_y + head_h * 0.05),
                (cx - hip_w * 0.92, hip_y + head_h * 0.5),
            ],
            fill=PALETTE["rim"] + (210,),
            width=max(3, int(head_w * 0.09)),
            joint="curve",
        )
    rd.arc([hx0, hy0, hx1, hy1], 150, 250, fill=PALETTE["rim"] + (200,), width=5)
    rim = rim.filter(ImageFilter.GaussianBlur(1.2))
    im = Image.alpha_composite(im.convert("RGBA"), rim).convert("RGB")

    # contact shadow on the ground, never touching the figure's silhouette
    shadow_ground = Image.new("L", size, 0)
    sd = ImageDraw.Draw(shadow_ground)
    sd.ellipse(
        [cx - head_w * 1.6, top + body_h - head_h * 0.10, cx + head_w * 1.6, top + body_h + head_h * 0.18],
        fill=90,
    )
    shadow_ground = shadow_ground.filter(ImageFilter.GaussianBlur(12))
    shade = Image.new("RGB", size, (120, 112, 96))
    im = Image.composite(shade, im, shadow_ground.point(lambda v: int(v * 0.55)))

    # a couple of pixels of sensor noise so dhash does not collapse frames
    arr = np.asarray(im, dtype=np.float32)
    noise = rng.normal(0, 0.9, arr.shape).astype(np.float32)
    return Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8))


def generate(count: int = 6, outdir: str | Path = "synthetic-character") -> list:
    from collector.providers.base import Candidate

    root = Path(outdir)
    root.mkdir(parents=True, exist_ok=True)
    out = []
    for i in range(count):
        path = root / f"synthetic-character-{i + 1:02d}.png"
        _figure(i).save(path, format="PNG", optimize=True)
        out.append(
            Candidate(
                provider="synthetic",
                page_url=str(path),
                caption=f"procedural character stand-in {i + 1}",
                license="generated in-repo — no third-party pixels",
                local_path=str(path),
                width=SIZE[0],
                height=SIZE[1],
            )
        )
    return out

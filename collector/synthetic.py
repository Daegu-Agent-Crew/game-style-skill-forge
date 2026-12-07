"""Procedural stand-in frames.

Used when the network is blocked (CI, offline laptops) so the whole
collect -> extract -> synthesize -> verify loop can still be exercised.
These frames are generated here from scratch — no third-party pixels.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SIZE = (1280, 720)

# A stylised open-air reference palette, deliberately close to a bright
# third-person adventure look so offline tests exercise realistic numbers.
PALETTE = {
    "sky_top": (86, 156, 199),
    "sky_horizon": (176, 208, 216),
    "haze": (168, 195, 197),
    "ridge_far": (122, 158, 158),
    "ridge_mid": (94, 128, 118),
    "ridge_near": (74, 104, 84),
    "grass": (104, 145, 70),
    "grass_light": (142, 176, 88),
    "ground": (120, 140, 88),
    "rock": (136, 133, 118),
    "shadow": (44, 66, 60),
    "highlight": (236, 244, 226),
    "accent": (226, 178, 74),
}


def _gradient(w: int, h: int, top: tuple, bottom: tuple) -> np.ndarray:
    t = np.linspace(0.0, 1.0, h)[:, None, None]
    arr = (1 - t) * np.array(top, dtype=np.float32) + t * np.array(bottom, dtype=np.float32)
    return np.repeat(arr, w, axis=1)


def _ridge(width: int, height: int, base_y: float, amp: float, phase: float, seed: int) -> list[tuple]:
    rng = np.random.default_rng(seed)
    pts = []
    for i in range(9):
        x = width * i / 8
        y = base_y - amp * (0.4 + 0.6 * abs(math.sin(i * 0.8 + phase))) - rng.uniform(0, amp * 0.35)
        pts.append((x, y))
    # Smooth with a simple midpoint subdivision.
    smooth = []
    for i in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2 - abs(y0 - y1) * 0.12
        smooth.extend([(x0, y0), (mx, my)])
    smooth.append(pts[-1])
    smooth.extend([(width, height), (0, height)])
    return smooth


def _frame(index: int, size: tuple[int, int] = SIZE) -> Image.Image:
    w, h = size
    rng = np.random.default_rng(1000 + index)
    dusk = 0.16 * (index % 3)  # a little time-of-day variation across frames

    sky_top = tuple(int(c * (1 - dusk * 0.35)) for c in PALETTE["sky_top"])
    sky_bottom = tuple(min(255, int(c * (1 + dusk * 0.08))) for c in PALETTE["sky_horizon"])
    arr = _gradient(w, h, sky_top, sky_bottom)
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    # Sun glow in the upper third, off-centre.
    sun = Image.new("L", size, 0)
    sd = ImageDraw.Draw(sun)
    sx, sy = w * (0.72 + 0.04 * math.sin(index)), h * 0.16
    sd.ellipse([sx - 420, sy - 420, sx + 420, sy + 420], fill=70)
    sd.ellipse([sx - 90, sy - 90, sx + 90, sy + 90], fill=235)
    sun = sun.filter(ImageFilter.GaussianBlur(40))
    glow = Image.new("RGB", size, PALETTE["highlight"])
    im = Image.composite(Image.blend(im, glow, 0.55), im, sun.point(lambda v: v // 2))

    draw = ImageDraw.Draw(im, "RGBA")
    horizon = h * 0.52

    # Far ridges with atmospheric perspective.
    layers = [
        (horizon - h * 0.10, h * 0.16, 0.35, PALETTE["haze"], 11),
        (horizon - h * 0.04, h * 0.12, 0.55, PALETTE["ridge_far"], 23),
        (horizon + h * 0.01, h * 0.09, 0.80, PALETTE["ridge_mid"], 37),
    ]
    for base_y, amp, alpha, colour, seed in layers:
        pts = _ridge(w, h, base_y, amp, seed * 0.7, seed)
        draw.polygon(pts, fill=colour + (int(200 * alpha),))

    # Near hill silhouette.
    pts = _ridge(w, h, horizon + h * 0.10, h * 0.06, 2.1, 51)
    draw.polygon(pts, fill=PALETTE["ridge_near"] + (255,))

    # Ground with posterised light bands (broad cel-style patches).
    ground = np.zeros((h, w, 3), dtype=np.float32)
    yy = np.arange(h)[:, None]
    fade = np.clip((yy - horizon) / (h - horizon), 0, 1)
    base = np.array(PALETTE["grass"], dtype=np.float32)
    base = (1 - fade[..., None]) * np.array(PALETTE["grass_light"], dtype=np.float32) + fade[..., None] * base
    band = np.floor(((yy - horizon) / (h - horizon)) * 4) / 4.0
    base = base * (1 - 0.18 * band[..., None])
    ground[:, :, :] = base
    ground[yy[:, 0] < horizon] = 0
    mask = np.repeat((np.arange(h)[:, None] >= horizon).astype(np.uint8), w, axis=1)
    gimg = Image.fromarray(np.clip(ground, 0, 255).astype(np.uint8))
    im.paste(gimg, (0, 0), Image.fromarray(mask * 255).convert("L"))

    # Grass tufts (short vertical strokes), denser near the camera.
    for _ in range(2600):
        gy = int(rng.uniform(horizon + 6, h))
        depth = (gy - horizon) / (h - horizon)
        gx = int(rng.uniform(0, w))
        length = 2 + depth * 12 * rng.uniform(0.5, 1.4)
        shade = rng.uniform(0.72, 1.18)
        colour = tuple(int(min(255, c * shade)) for c in (PALETTE["grass_light"] if rng.random() < 0.4 else PALETTE["grass"]))
        draw.line([(gx, gy), (gx + rng.uniform(-1.5, 1.5), gy - length)], fill=colour + (220,), width=1)

    # Tree clumps on the horizon line.
    for _ in range(14):
        tx = rng.uniform(0, w)
        ty = horizon + rng.uniform(-8, 18)
        scale = rng.uniform(0.5, 1.4)
        r = 22 * scale
        draw.ellipse([tx - r, ty - r * 1.4, tx + r, ty + r * 0.4], fill=PALETTE["ridge_near"] + (230,))
        draw.ellipse([tx - r * 0.7, ty - r * 1.9, tx + r * 0.2, ty - r * 0.4], fill=(96, 132, 88, 210))

    # Rim light: thin bright edge on the sun-facing side of the tree line.
    rim = Image.new("RGBA", size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim)
    for _ in range(5):
        rx = rng.uniform(0, w)
        rd.line([(rx, horizon - 10), (rx + rng.uniform(6, 20), horizon + 4)], fill=PALETTE["highlight"] + (110,), width=1)
    im = Image.alpha_composite(im.convert("RGBA"), rim).convert("RGB")

    # Minimal HUD: heart row top-left, small stamina arc bottom-centre.
    hud = ImageDraw.Draw(im, "RGBA")
    for i in range(5):
        cx, cy = 40 + i * 30, 34
        hud.polygon(
            [(cx, cy + 6), (cx - 9, cy - 3), (cx - 4, cy - 10), (cx, cy - 5), (cx + 4, cy - 10), (cx + 9, cy - 3)],
            fill=PALETTE["accent"] + (235,),
            outline=(255, 255, 255, 200),
        )
    hud.arc([w * 0.5 - 26, h - 46, w * 0.5 + 26, h + 6], 200, 340, fill=(255, 255, 255, 190), width=4)

    # Light grain so JPEG-like texture statistics are realistic.
    noise = rng.normal(0, 3.2, (h, w, 1))
    out = np.clip(np.asarray(im, dtype=np.float32) + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def generate(count: int = 6, outdir: str | Path = ".cache/synthetic/frames", size: tuple[int, int] = SIZE) -> list:
    from .providers.base import Candidate

    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    frames = []
    for i in range(count):
        path = out / f"synthetic-{i + 1:02d}.png"
        _frame(i, size).save(path, format="PNG")
        frames.append(
            Candidate(
                provider="synthetic",
                page_url=str(path),
                caption=f"procedural test frame {i + 1}",
                license="generated in-repo (CC0)",
                local_path=str(path),
                width=size[0],
                height=size[1],
            )
        )
    return frames

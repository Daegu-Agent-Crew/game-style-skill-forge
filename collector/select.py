"""Frame suitability scoring ("선별").

Not every image on a store page is a gameplay frame: key art, logo cards,
cutscene close-ups and menus all appear in the same gallery. Before analysis we
rank normalized frames by how much they look like an in-game outdoor view and
drop the ones that carry baked-in logos/text.

The signals are deliberately structural (sky/ground split, detail distribution,
flat bright blocks) rather than title specific, so they work for any game.
"""
from __future__ import annotations

import numpy as np

from pipeline import color as C


def _blocks(values: np.ndarray, block: int = 8) -> np.ndarray:
    h, w = values.shape
    bh, bw = h // block * block, w // block * block
    if bh == 0 or bw == 0:
        return np.zeros((0, block * block), dtype=np.float32)
    return values[:bh, :bw].reshape(bh // block, block, bw // block, block).transpose(0, 2, 1, 3).reshape(
        -1, block * block
    )


def flat_bright_fraction(rgb: np.ndarray, box=(0.35, 0.45, 1.0, 1.0)) -> float:
    """Fraction of flat, near-white blocks — logos and caption bars."""
    h, w = rgb.shape[:2]
    x0, y0, x1, y1 = box
    crop = rgb[int(y0 * h) : int(y1 * h), int(x0 * w) : int(x1 * w)]
    lum = C.luma(crop)
    blocks = _blocks(lum)
    if len(blocks) == 0:
        return 0.0
    means = blocks.mean(axis=1)
    stds = blocks.std(axis=1)
    return float(np.mean((means > 200) & (stds < 10)))


def sky_fraction(rgb: np.ndarray, top: float = 0.28) -> float:
    h = rgb.shape[0]
    band = rgb[: max(int(h * top), 1)]
    hsv = C.rgb_to_hsv(band)
    hue, sat, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    blue_sky = (hue > 170) & (hue < 270) & (sat > 0.08) & (val > 0.4)
    pale_sky = (sat < 0.12) & (val > 0.72)
    warm_sky = ((hue < 70) | (hue > 330)) & (val > 0.62) & (sat < 0.45)
    return float(np.clip((blue_sky | pale_sky | warm_sky).mean() * 1.6, 0, 1))


def horizon_confidence(rgb: np.ndarray) -> float:
    """Sharpness of the strongest vertical colour/luminance transition."""
    gray = C.luma(rgb)
    rows = gray.mean(axis=1)
    blue = (rgb[..., 2].astype(np.float32) - rgb[..., 0].astype(np.float32)).mean(axis=1)
    dg = np.abs(np.diff(rows))
    db = np.abs(np.diff(blue))
    if len(dg) < 8:
        return 0.0
    k = max(3, len(dg) // 60)
    kernel = np.ones(k, dtype=np.float32) / k
    dg = np.convolve(dg, kernel, mode="same")
    db = np.convolve(db, kernel, mode="same")
    peak = float(max(dg.max() / 8.0, db.max() / 12.0))
    return float(np.clip(peak, 0, 1))


def detail_balance(rgb: np.ndarray) -> float:
    """Both a calmer sky band and a detailed ground band => landscape framing."""
    gray = C.luma(rgb)
    h = gray.shape[0]
    top = gray[: int(h * 0.25)]
    bottom = gray[int(h * 0.65) :]
    top_detail = float(np.abs(np.diff(top, axis=1)).mean())
    bottom_detail = float(np.abs(np.diff(bottom, axis=1)).mean())
    if bottom_detail < 1e-3:
        return 0.0
    ratio = np.clip(bottom_detail / max(top_detail, 1e-3), 0, 6) / 6.0
    return float(ratio * np.clip(bottom_detail / 12.0, 0, 1))


def score_frame(rgb: np.ndarray) -> dict:
    hsv = C.rgb_to_hsv(rgb)
    lum = C.luma(rgb)
    mean_luma = float(lum.mean())
    sky = sky_fraction(rgb)
    horizon = horizon_confidence(rgb)
    detail = detail_balance(rgb)
    banner = flat_bright_fraction(rgb)
    night = float(np.clip((45 - mean_luma) / 45, 0, 1))
    overexposed = float(np.clip((mean_luma - 205) / 50, 0, 1))
    sat = float(hsv[..., 1].mean())

    score = (
        0.38 * sky
        + 0.22 * horizon
        + 0.22 * detail
        + 0.18 * float(np.clip(1 - abs(mean_luma - 120) / 120, 0, 1))
        - 0.9 * banner
        - 0.6 * night
        - 0.5 * overexposed
    )
    return {
        "score": round(float(np.clip(score, -1, 1.5)), 4),
        "sky_fraction": round(sky, 4),
        "horizon_confidence": round(horizon, 4),
        "detail_balance": round(detail, 4),
        "flat_bright_fraction": round(banner, 4),
        "mean_luma": round(mean_luma, 2),
        "mean_saturation": round(sat, 4),
    }

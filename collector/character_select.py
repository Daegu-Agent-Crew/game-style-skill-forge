"""Character-frame suitability scoring ("캐릭터 중심 프레임 선별").

A character gallery mixes official full-body art, close-up portraits, group
key art, logo cards and gameplay shots where the hero is a 40-pixel blob. The
decomposer needs figures it can actually segment and measure, so frames are
ranked by four structural signals:

  * **central foreground separation** — how cleanly the middle of the frame
    separates from the border colour (flat-field art scores high),
  * **full-body / half-body ratio** — subject height relative to the frame and
    the subject's own aspect (tall and narrow reads as a standing figure),
  * **single-subject dominance** — the largest blob's share of the foreground,
    which drops for groups, collages and scenery with tiny characters,
  * **logo / text exclusion** — flat bright blocks and dense straight edges
    near the frame border (title cards, captions, watermarks).

The scoring is title-agnostic: no character or game names are hard-coded.
"""
from __future__ import annotations

import numpy as np

from pipeline import color as C
from pipeline import segment as S


def _text_energy(rgb: np.ndarray) -> float:
    """Edge density in the border bands — captions, logos and watermarks."""
    h, w = rgb.shape[:2]
    gray = C.luma(rgb)
    boxes = [(0.0, 0.0, 1.0, 0.10), (0.0, 0.90, 1.0, 1.0), (0.0, 0.0, 0.12, 1.0), (0.88, 0.0, 1.0, 1.0)]
    values = []
    for x0, y0, x1, y1 in boxes:
        sub = gray[int(y0 * h) : int(y1 * h), int(x0 * w) : int(x1 * w)]
        if sub.size < 16:
            continue
        gx = np.abs(np.diff(sub, axis=1)).mean()
        gy = np.abs(np.diff(sub, axis=0)).mean()
        values.append(gx + gy)
    return float(np.mean(values)) if values else 0.0


def _flat_bright(rgb: np.ndarray) -> float:
    """Share of flat, near-white blocks that are *not* the background field.

    Character art is usually drawn on white, so brightness alone would brand
    every frame a logo card. Blocks matching the border colour are excluded;
    what remains bright and flat is a caption bar, watermark or logo plate.
    """
    h, w = rgb.shape[:2]
    gray = C.luma(rgb)
    block = 8
    bh, bw = h // block * block, w // block * block
    if bh == 0 or bw == 0:
        return 0.0
    bg = S.border_color(rgb)
    blocks = rgb[:bh, :bw].reshape(bh // block, block, bw // block, block, 3).transpose(0, 2, 1, 3, 4).reshape(-1, block * block, 3)
    flat_gray = gray[:bh, :bw].reshape(bh // block, block, bw // block, block).transpose(0, 2, 1, 3).reshape(-1, block * block)
    means = blocks.mean(axis=1)
    stds = flat_gray.std(axis=1)
    de = np.sqrt(((C.rgb_to_lab(means) - C.rgb_to_lab(bg[None, :])) ** 2).sum(-1))
    return float(np.mean((means.mean(axis=1) > 205) & (stds < 8) & (de > 10)))


def score_character_frame(rgb: np.ndarray) -> dict:
    h, w = rgb.shape[:2]
    mask, info = S.subject_mask(rgb, tol=10.0, min_coverage=0.015)
    if not mask.any() or info["bbox"] is None:
        return {
            "score": -1.0,
            "coverage": info["coverage"],
            "height_ratio": 0.0,
            "aspect": 0.0,
            "dominance": 0.0,
            "centered": 0.0,
            "separation": 0.0,
            "text_energy": round(_text_energy(rgb), 3),
            "flat_bright_fraction": round(_flat_bright(rgb), 4),
            "reason": "no foreground",
        }

    x0, y0, x1, y1 = info["bbox"]
    bw, bh = x1 - x0, y1 - y0
    coverage = float(mask.sum()) / float(h * w)
    height_ratio = bh / h
    aspect = bw / max(bh, 1)

    # Foreground dominance: subject vs every non-background pixel.
    bg = S.background_mask(rgb, tol=10.0)
    fg_total = max(int((~bg).sum()), 1)
    dominance = float(mask.sum()) / fg_total

    # Central separation: mean distance from the background colour inside the
    # middle band, where the character has to be.
    de = S.delta_e_map(rgb, S.border_color(rgb))
    centre = de[int(0.12 * h) : int(0.92 * h), int(0.18 * w) : int(0.82 * w)]
    # Median would just re-measure the empty field around a narrow figure;
    # the upper tail is where the character actually is.
    separation = float(np.clip(np.percentile(centre, 85) / 35.0, 0, 1))

    cx = (x0 + x1) / 2 / w
    centered = float(np.clip(1 - abs(cx - 0.5) / 0.35, 0, 1))

    text = _text_energy(rgb)
    flat = _flat_bright(rgb)

    # Ideal: a single standing figure filling 45-92% of the frame height, at a
    # plausible human aspect, cleanly separated and centred.
    height_score = float(
        np.clip(1 - abs(height_ratio - 0.72) / 0.40, 0, 1) if height_ratio >= 0.35 else height_ratio / 0.35 * 0.4
    )
    aspect_score = float(np.clip(1 - abs(aspect - 0.38) / 0.42, 0, 1))
    coverage_ok = float(np.clip(1 - abs(coverage - 0.24) / 0.30, 0, 1))

    score = (
        0.30 * height_score
        + 0.20 * aspect_score
        + 0.18 * separation
        + 0.14 * centered
        + 0.10 * dominance
        + 0.08 * coverage_ok
        - 1.1 * float(np.clip((text - 6.0) / 12.0, 0, 1))
        - 0.9 * float(np.clip((flat - 0.04) / 0.20, 0, 1))
    )
    return {
        "score": round(float(np.clip(score, -1, 1.2)), 4),
        "coverage": round(coverage, 4),
        "height_ratio": round(height_ratio, 3),
        "aspect": round(aspect, 3),
        "dominance": round(dominance, 3),
        "centered": round(centered, 3),
        "separation": round(separation, 3),
        "text_energy": round(text, 3),
        "flat_bright_fraction": round(flat, 4),
        "bbox": [int(v) for v in info["bbox"]],
        "background_hex": info.get("background_hex"),
    }


def is_measurable(quality: dict, frame_width: float | None = None) -> bool:
    """A frame the decomposer can trust: one tall, clean figure.

    Group sheets, close-up portraits and landscape shots with a human in them
    all fail here — they make head-to-body measurement meaningless.
    """
    if quality.get("bbox") is None:
        return False
    if quality["height_ratio"] < 0.50:
        return False
    if not (0.12 <= quality["aspect"] <= 0.80):
        return False
    if quality["coverage"] < 0.04 or quality["coverage"] > 0.45:
        return False
    if quality["dominance"] < 0.45:
        return False
    if quality["separation"] < 0.4:
        return False
    if frame_width:
        bbox = quality["bbox"]
        if (bbox[2] - bbox[0]) > frame_width * 0.90:
            return False
    return True

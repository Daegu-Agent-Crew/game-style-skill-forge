"""Silhouette segmentation shared by the character collector and extractor.

Character references (official art, model renders, outfit screenshots) put one
figure against a flat or near-flat field. That lets us segment the subject by
colour distance from the border colour instead of shipping a segmentation
model, and everything downstream (head-to-body ratio, outline, palette,
silhouette margins) is measured on that mask.

Only numpy is used — no scipy, so the repo stays installable anywhere.
"""
from __future__ import annotations

from collections import deque

import numpy as np

from . import color as C


def border_color(rgb: np.ndarray, band: float = 0.02) -> np.ndarray:
    """Median colour of a thin frame around the image."""
    h, w = rgb.shape[:2]
    b = max(1, int(round(min(h, w) * band)))
    strips = [
        rgb[:b].reshape(-1, 3),
        rgb[-b:].reshape(-1, 3),
        rgb[:, :b].reshape(-1, 3),
        rgb[:, -b:].reshape(-1, 3),
    ]
    return np.median(np.concatenate(strips, axis=0), axis=0)


def delta_e_map(rgb: np.ndarray, colour: np.ndarray) -> np.ndarray:
    """Per-pixel CIE76 distance to one reference colour."""
    lab = C.rgb_to_lab(rgb)
    ref = C.rgb_to_lab(np.asarray(colour, dtype=np.float32)[None, :])[0]
    return np.sqrt(((lab - ref) ** 2).sum(-1))


def background_mask(rgb: np.ndarray, tol: float = 10.0, band: float = 0.02) -> np.ndarray:
    """Pixels that look like the background (colour distance below ``tol``)."""
    return delta_e_map(rgb, border_color(rgb, band)) <= tol


def erode(mask: np.ndarray, steps: int = 1) -> np.ndarray:
    out = mask
    for _ in range(steps):
        p = np.pad(out, 1, mode="constant", constant_values=False)
        out = (
            p[1:-1, 1:-1]
            & p[:-2, 1:-1]
            & p[2:, 1:-1]
            & p[1:-1, :-2]
            & p[1:-1, 2:]
        )
    return out


def dilate(mask: np.ndarray, steps: int = 1) -> np.ndarray:
    out = mask
    for _ in range(steps):
        p = np.pad(out, 1, mode="constant", constant_values=False)
        out = (
            p[1:-1, 1:-1]
            | p[:-2, 1:-1]
            | p[2:, 1:-1]
            | p[1:-1, :-2]
            | p[1:-1, 2:]
        )
    return out


def rings(mask: np.ndarray, count: int = 5) -> list[np.ndarray]:
    """Successive 1-pixel boundary rings, outermost first."""
    out = []
    inner = mask
    for _ in range(count):
        nxt = erode(inner, 1)
        out.append(inner & ~nxt)
        inner = nxt
    out.append(inner)  # the core, for reference
    return out


def label_components(mask: np.ndarray, downsample_to: int = 240) -> tuple[np.ndarray, list[dict]]:
    """4-connected component labels on a downsampled grid.

    Returns ``(labels, stats)`` where labels is the full-resolution component
    image (0 = background) and stats carry size / bbox / centroid per label.
    """
    h, w = mask.shape
    step = max(1, int(round(max(h, w) / float(downsample_to))))
    small = mask[::step, ::step]
    sh, sw = small.shape
    labels = np.zeros((sh, sw), dtype=np.int32)
    stats: list[dict] = []
    current = 0
    for y0 in range(sh):
        row = small[y0]
        if not row.any():
            continue
        for x0 in range(sw):
            if not row[x0] or labels[y0, x0]:
                continue
            current += 1
            q = deque([(y0, x0)])
            labels[y0, x0] = current
            ys, xs = [], []
            while q:
                y, x = q.popleft()
                ys.append(y)
                xs.append(x)
                for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= ny < sh and 0 <= nx < sw and small[ny, nx] and not labels[ny, nx]:
                        labels[ny, nx] = current
                        q.append((ny, nx))
            stats.append(
                {
                    "label": current,
                    "size": len(ys),
                    "bbox": (min(xs) * step, min(ys) * step, (max(xs) + 1) * step, (max(ys) + 1) * step),
                    "centroid": (float(np.mean(xs) * step), float(np.mean(ys) * step)),
                }
            )
    if not stats:
        return np.zeros_like(mask, dtype=np.int32), []

    big = np.zeros_like(mask, dtype=np.int32)
    up = np.repeat(np.repeat(labels, step, axis=0), step, axis=1)[:h, :w]
    big[: up.shape[0], : up.shape[1]] = up
    return big, stats


def subject_mask(
    rgb: np.ndarray,
    tol: float = 10.0,
    downsample_to: int = 240,
    min_coverage: float = 0.01,
) -> tuple[np.ndarray, dict]:
    """Largest, most central foreground blob — the character silhouette.

    Returns ``(mask, info)``; ``info["coverage"]`` is the subject's share of the
    frame and ``info["bbox"]`` its full-resolution bounding box.
    """
    bg = background_mask(rgb, tol=tol)
    raw = ~bg
    labels, stats = label_components(raw, downsample_to=downsample_to)
    h, w = rgb.shape[:2]
    if not stats:
        return np.zeros((h, w), dtype=bool), {"coverage": 0.0, "bbox": None, "components": 0}

    def score(entry: dict) -> float:
        cx, cy = entry["centroid"]
        centrality = 1.0 - 0.6 * abs(cx - w / 2) / max(w / 2, 1)
        return entry["size"] * centrality

    best = max(stats, key=score)
    mask = labels == best["label"]
    # Fill pinholes (eyes, buckles, highlights that matched the background).
    filled = ~erode(~dilate(mask, 2), 2) & mask
    mask = mask | (filled & mask)
    coverage = float(mask.sum()) / float(h * w)
    if coverage < min_coverage:
        return np.zeros((h, w), dtype=bool), {"coverage": coverage, "bbox": None, "components": len(stats)}
    x0, y0, x1, y1 = best["bbox"]
    return mask, {
        "coverage": round(coverage, 4),
        "bbox": (int(x0), int(y0), int(x1), int(y1)),
        "components": len(stats),
        "background_hex": C.rgb_to_hex(border_color(rgb)),
    }


def row_extents(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Per-row (count, min_x, max_x). Rows without pixels report count 0."""
    h, w = mask.shape
    counts = mask.sum(axis=1).astype(np.float32)
    xs = np.where(mask, np.arange(w)[None, :], w)
    left = xs.min(axis=1)
    xs2 = np.where(mask, np.arange(w)[None, :], -1)
    right = xs2.max(axis=1)
    return counts, left, right


def runs(row: np.ndarray) -> list[tuple[int, int]]:
    """Horizontal runs of True in one row."""
    idx = np.flatnonzero(row)
    if idx.size == 0:
        return []
    breaks = np.flatnonzero(np.diff(idx) > 1)
    starts = np.concatenate([[idx[0]], idx[breaks + 1]])
    ends = np.concatenate([idx[breaks], [idx[-1]]])
    return [(int(a), int(b)) for a, b in zip(starts, ends)]


def smooth(values: np.ndarray, k: int = 5) -> np.ndarray:
    if len(values) < k or k <= 1:
        return values
    kernel = np.ones(k, dtype=np.float32) / k
    return np.convolve(values.astype(np.float32), kernel, mode="same")


def outline_scan(mask: np.ndarray, rgb: np.ndarray, rows: int = 48, min_run: int = 16) -> dict:
    """Contour line detection by scanning inward from the silhouette edge.

    Erosion rings read thin limbs as one big outline, so the measurement walks
    horizontal runs instead: at each run edge it compares the first pixels with
    the run's interior. Returns presence, median thickness, tone and the share
    of edges that carried a line.
    """
    lum = C.luma(rgb)
    ys, _ = np.nonzero(mask)
    if len(ys) == 0:
        return {"present": False, "thickness_px": 0.0, "coverage": 0.0, "tone_hex": "#000000"}
    y0, y1 = int(ys.min()), int(ys.max())
    step = max(1, (y1 - y0) // max(rows, 1))
    hits = 0
    total = 0
    thickness_samples = []
    tone_pixels = []

    for y in range(y0, y1 + 1, step):
        row = mask[y]
        idx = np.flatnonzero(row)
        if idx.size == 0:
            continue
        breaks = np.flatnonzero(np.diff(idx) > 1)
        starts = np.concatenate([[idx[0]], idx[breaks + 1]])
        ends = np.concatenate([idx[breaks], [idx[-1]]])
        for a, b in zip(starts, ends):
            length = b - a + 1
            if length < min_run:
                continue
            inner = float(np.mean(lum[y, a + 9 : a + 14]))
            for edge, direction in ((a, 1), (b, -1)):
                total += 1
                window = lum[y, edge : edge + direction * 4 : direction] if direction > 0 else lum[y, edge - 3 : edge + 1][::-1]
                edge_l = float(np.mean(window))
                if inner - edge_l <= 5.0:
                    continue
                hits += 1
                # The line's own colour is the darkest of the first pixels
                # inward; the outermost pixel is a blend with the background.
                window_px = [rgb[y, edge + direction * k] for k in (1, 2, 3) if 0 <= edge + direction * k < mask.shape[1]]
                if window_px:
                    tone_pixels.append(min(window_px, key=lambda c: float(C.luma(c))))
                t = 0
                for k in range(1, 8):
                    x = edge + direction * k
                    if x < 0 or x >= mask.shape[1] or not mask[y, x]:
                        break
                    if lum[y, x] > inner - 2.5:
                        break
                    t += 1
                thickness_samples.append(max(1, t))

    coverage = hits / max(total, 1)
    tone = np.mean(tone_pixels, axis=0) if tone_pixels else np.zeros(3, dtype=np.float32)
    thickness = float(np.median(thickness_samples)) if thickness_samples else 0.0
    return {
        "present": bool(hits >= 8 and coverage >= 0.20),
        "thickness_px": thickness,
        "coverage": coverage,
        "tone_hex": C.rgb_to_hex(tone),
    }

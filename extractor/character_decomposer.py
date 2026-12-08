"""Character mode: quantitative decomposition of a character reference set.

Environment mode measures a landscape; a character skill needs a different set
of numbers, all of them measured from pixels:

  * **proportions** — head height vs total height (등신), shoulder-to-head
    ratio, head/torso/leg segment shares and the silhouette margin,
  * **palette** — skin (lit + shadow), hair, outfit (primary + secondary),
    trim and eye accent, sampled in body bands, not guessed from a global
    cluster,
  * **outline** — present/absent, thickness in pixels and relative to the
    figure, and whether the line is pure black or a tinted dark,
  * **shading** — how many cel steps the figure reads as, and how far the
    shadow tone sits below the lit tone,
  * **rim light** — strength, colour and which side the key light comes from.

Everything is written to ``character.json`` (machine) and ``character.md``
(human rules). The same signature block later scores a 3D harness render.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image

from extractor.analyze import kmeans_lab
from pipeline import color as C
from pipeline import segment as S

EXTRACTOR_VERSION = "1.0.0"

PALETTE_ROLES = (
    "skin_lit",
    "skin_shadow",
    "hair",
    "outfit_primary",
    "outfit_secondary",
    "trim_accent",
    "eye_accent",
)

ROLE_USE = {
    "skin_lit": "face, hands, forearms — the lit side of skin",
    "skin_shadow": "under-jaw, under-hair, inner arm — skin in shadow",
    "hair": "hair mass, fringe, ponytail",
    "outfit_primary": "tunic / jacket / armour main panels",
    "outfit_secondary": "trousers, boots, sleeves of the second fabric",
    "trim_accent": "belt, straps, buckles, embroidery",
    "eye_accent": "iris — the smallest saturated note on the figure",
}


def load(path: str | Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)


def _hex(rgb) -> str:
    return C.rgb_to_hex(np.asarray(rgb, dtype=np.float32))


def _lab(hexv: str) -> np.ndarray:
    return C.rgb_to_lab(C.hex_to_rgb(hexv))


def _de(a: str | np.ndarray, b: str | np.ndarray) -> float:
    la = _lab(a) if isinstance(a, str) else np.asarray(a, dtype=np.float32)
    lb = _lab(b) if isinstance(b, str) else np.asarray(b, dtype=np.float32)
    return float(np.linalg.norm(la - lb))


def _mix(a: str, b: str, t: float) -> str:
    A = C.hex_to_rgb(a)
    B = C.hex_to_rgb(b)
    return _hex(A + (B - A) * float(np.clip(t, 0, 1)))


def _shade(hexv: str, amount: float = 0.3) -> str:
    return _mix(hexv, "#000000", amount)


# --------------------------------------------------------------- proportions
def _head_metrics(mask: np.ndarray, bbox: tuple[int, int, int, int]) -> dict:
    """Find the head as the first wide mass, then the neck as the pinch after it.

    Searching for a global width maximum fails on archers and on figures with
    props: the widest row is a bow or shoulder pad. The head is instead the
    first local maximum from the top, and the neck the first local minimum that
    is followed by a widening (the shoulders).
    """
    x0, y0, x1, y1 = bbox
    total_h = y1 - y0
    counts, left, right = S.row_extents(mask)
    widths = np.where(counts > 0, right - left + 1, 0).astype(np.float32)[y0:y1]
    widths = S.smooth(widths, 3)
    fallback = {"head_px": total_h / 7.0, "confidence": 0.0, "neck_ratio": 1.0 / 7.0, "head_width": total_h / 9.0, "shoulder_px": total_h / 7.0}
    if len(widths) < 16:
        return fallback

    n = len(widths)
    lo, hi = max(2, int(n * 0.03)), max(8, int(n * 0.15))
    # The widest row in the top 15% is the head/hair mass. A 7-head figure puts
    # the chin at ~14% of height, so widening this window lets the shoulders win.
    head_peak = int(np.argmax(widths[lo:hi])) + lo
    if float(widths[head_peak]) <= 1.0:
        return fallback

    neck = None
    window_end = max(head_peak + 3, min(n - 2, int(n * 0.34)))
    if window_end > head_peak + 2:
        # The neck is the narrowest row between the head and the shoulders, not
        # merely "a" local minimum: hair and ears create many small dips.
        segment = widths[head_peak + 2 : window_end]
        neck_candidate = head_peak + 2 + int(np.argmin(segment))
        pinch = widths[neck_candidate] < 0.95 * max(widths[head_peak], 1.0)
        after = widths[neck_candidate : min(n, neck_candidate + max(4, int(n * 0.07)) + 1)]
        widens = bool(after.size) and float(after.max()) > widths[neck_candidate] * 1.08
        if pinch and widens and float(segment.min()) < float(widths[head_peak]):
            neck = neck_candidate
    if neck is None:
        return fallback

    head_px = float(neck)
    head_w = float(np.max(widths[: max(neck, 2)]))
    shoulder_slice = widths[neck : min(n, neck + max(4, int(n * 0.15)))]
    shoulder = float(np.max(shoulder_slice)) if shoulder_slice.size else head_w
    ratio = total_h / max(head_px, 1.0)
    conf = 1.0
    if not (2.8 <= ratio <= 9.5):
        conf = 0.2
    if shoulder < head_w * 1.04:
        conf = min(conf, 0.35)
    return {
        "head_px": head_px,
        "head_width": head_w,
        "shoulder_px": shoulder,
        "confidence": conf,
        "neck_ratio": float(head_px / total_h),
        "ratio_valid": bool(2.8 <= ratio <= 9.5),
    }


def _crotch_row(mask: np.ndarray, bbox: tuple[int, int, int, int], head_ratio: float) -> float:
    """Row where the silhouette first splits into two legs, as a height ratio.

    Scanning has to go top-down: from the bottom, the gap between the feet is
    always the first split found and the figure measures as all-legs.
    """
    x0, y0, x1, y1 = bbox
    total_h = y1 - y0
    width = x1 - x0
    centre = (x0 + x1) / 2
    start = int(y0 + total_h * max(0.42, head_ratio * 2.2))
    end = int(y1 - total_h * 0.04)
    min_run = max(4, int(width * 0.05))
    for y in range(start, end):
        parts = S.runs(mask[y])
        if len(parts) < 2:
            continue
        for i in range(len(parts) - 1):
            gap = parts[i + 1][0] - parts[i][1]
            mid = (parts[i][1] + parts[i + 1][0]) / 2
            if gap < max(3, int(width * 0.03)) or abs(mid - centre) > width * 0.22:
                continue
            if parts[i][1] - parts[i][0] < min_run or parts[i + 1][1] - parts[i + 1][0] < min_run:
                continue
            # The split has to persist, or it is just a hand/belt gap.
            persist = True
            for dy in range(1, max(2, int(total_h * 0.04))):
                if y + dy >= end or len(S.runs(mask[y + dy])) < 2:
                    persist = False
                    break
            if persist:
                return float((y - y0) / total_h)
    return 0.52


def _outline_metrics(mask: np.ndarray, rgb: np.ndarray, bbox: tuple[int, int, int, int]) -> dict:
    scan = S.outline_scan(mask, rgb)
    tone_hex = scan["tone_hex"]
    tone_lab = C.rgb_to_lab(C.hex_to_rgb(tone_hex))
    present = bool(scan["present"])
    thickness = float(scan["thickness_px"]) if present else 0.0
    return {
        "present": present,
        "thickness_px": round(max(1.0, thickness), 2) if present else 0.0,
        "thickness_ratio": round(max(1.0, thickness) / max(bbox[2] - bbox[0], 1), 4) if present else 0.0,
        "tone_hex": tone_hex,
        "tint": "pure" if tone_lab[0] < 16 and float(np.hypot(tone_lab[1], tone_lab[2])) < 8 else "tinted",
        "coverage": round(float(scan["coverage"]), 3),
    }


def _rim_metrics(mask: np.ndarray, rgb: np.ndarray, bbox: tuple[int, int, int, int]) -> dict:
    layers = S.rings(mask, 5)
    outer, inner = layers[0], layers[3]
    if not outer.any() or not inner.any():
        return {"strength": 0.0, "color": "#ffffff", "side": "none", "coverage": 0.0}
    lum = C.luma(rgb)
    l_out, l_in = lum[outer], lum[inner]
    threshold = float(np.percentile(l_in, 75)) + 8.0
    bright = outer & (lum > threshold)
    coverage = float(bright.sum()) / max(int(outer.sum()), 1)
    if coverage <= 0.01:
        return {"strength": 0.0, "color": _hex(rgb[outer].mean(axis=0)), "side": "none", "coverage": round(coverage, 3)}
    pixels = rgb[bright]
    top = pixels[np.argsort(lum[bright])[-max(1, len(pixels) // 3) :]]
    colour = top.mean(axis=0)
    inner_mean = float(np.median(l_in))
    lift = float(np.median(lum[bright]) - inner_mean)
    strength = float(np.clip(coverage * 2.0 * np.clip(lift / 22.0, 0, 1.2), 0, 1))
    ys, xs = np.nonzero(bright)
    centre_x = (bbox[0] + bbox[2]) / 2
    side = "left" if xs.mean() < centre_x else "right"
    return {
        "strength": round(strength, 3),
        "color": _hex(colour),
        "side": side,
        "coverage": round(coverage, 3),
        "lift": round(lift, 2),
    }


def _cel_bands(lum: np.ndarray) -> tuple[int, list[float]]:
    hist, edges = np.histogram(lum, bins=28, range=(0, 100))
    hist = hist.astype(np.float32)
    if hist.sum() <= 0:
        return 3, []
    hist /= hist.sum()
    smooth = S.smooth(hist, 3)
    smooth = np.clip(smooth, 0, None)
    peaks = []
    for i in range(1, len(smooth) - 1):
        if smooth[i] >= smooth[i - 1] and smooth[i] > smooth[i + 1] and smooth[i] > 0.022:
            peaks.append((float(smooth[i]), float((edges[i] + edges[i + 1]) / 2)))
    # Merge peaks closer than ~7 L*: one shading band can span a few bins.
    merged: list[tuple[float, float]] = []
    for mass, pos in peaks:
        if merged and abs(pos - merged[-1][1]) < 7.0:
            if mass > merged[-1][0]:
                merged[-1] = (mass, pos)
            continue
        merged.append((mass, pos))
    bands = int(np.clip(len(merged), 2, 5))
    return bands, [round(p, 1) for _, p in merged]


# ------------------------------------------------------------------- palette
def _dominant(pixels: np.ndarray, k: int = 3) -> list[dict]:
    """K-means over a small pixel patch; returns clusters by share, medians as colour."""
    if len(pixels) < 8:
        return []
    lab = C.rgb_to_lab(pixels)
    k = max(1, min(k, len(pixels)))
    centres, counts = kmeans_lab(lab, k=k, seed=4)
    dist = ((lab[:, None, :] - centres[None, :, :]) ** 2).sum(-1)
    labels = np.argmin(dist, axis=1)
    out = []
    total = float(len(labels))
    for i in range(k):
        sel = labels == i
        n = int(sel.sum())
        if n < 4:
            continue
        members = pixels[sel]
        colour = np.median(members, axis=0)
        cl = C.rgb_to_lab(colour)
        out.append(
            {
                "hex": _hex(colour),
                "lab": [round(float(v), 2) for v in cl],
                "share": round(n / total, 4),
                "L": float(cl[0]),
                "a": float(cl[1]),
                "b": float(cl[2]),
                "chroma": round(float(np.hypot(cl[1], cl[2])), 2),
            }
        )
    out.sort(key=lambda c: -c["share"])
    return out


def _chroma_tail(pixels: np.ndarray, quantile: float = 99.2, floor: float = 12.0) -> np.ndarray | None:
    if len(pixels) < 24:
        return None
    lab = C.rgb_to_lab(pixels)
    chroma = np.hypot(lab[:, 1], lab[:, 2])
    threshold = max(floor, float(np.percentile(chroma, quantile)))
    keep = chroma >= threshold
    if keep.sum() < 8:
        return None
    return pixels[keep]


def _cluster_palette(rgb: np.ndarray, mask: np.ndarray, bbox: tuple[int, int, int, int], head_ratio: float, hip_ratio: float, k: int = 9) -> dict:
    """Region-sampled palette: face, crown, torso, belt and eye bands.

    A single global k-means is too coarse — a 1% gold belt disappears into a
    neighbouring cluster and a small cyan highlight can win a whole role. So
    each token is taken from the band where it physically lives.
    """
    x0, y0, x1, y1 = bbox
    total_h = max(y1 - y0, 1)
    total_w = max(x1 - x0, 1)
    h, w = rgb.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    rel_y = (yy - y0) / total_h
    rel_x = (xx - (x0 + x1) / 2) / total_w

    def band(y_lo, y_hi, x_half=0.30):
        sel = mask & (rel_y >= y_lo) & (rel_y < y_hi) & (np.abs(rel_x) <= x_half)
        return rgb[sel]

    palette: dict[str, dict] = {}
    head_hi = max(head_ratio, 0.08)

    face_px = band(head_hi * 0.32, head_hi * 0.66, 0.17)
    face_clusters = _dominant(face_px, k=3)
    # Skin is warm in every real reference; a grey "brightest face cluster" is
    # a hood, a highlight or a piece of background that slipped into the band.
    warm = [c for c in face_clusters if c["L"] > 42 and c["a"] > 1.5]
    skin = max(warm, key=lambda c: c["L"]) if warm else None
    if skin is not None:
        palette["skin_lit"] = {**skin, "source": "face band (median)", "confidence": 0.85, "n_px": int(len(face_px))}

    if skin is not None:
        darker = [
            c for c in face_clusters
            if c["hex"] != skin["hex"] and 8 < (skin["L"] - c["L"]) < 45 and c["share"] > 0.05
        ]
        if not darker:
            # jaw/neck shadow is below the face box in most references
            jaw_px = band(head_hi * 0.70, min(head_hi * 1.05, 0.95), 0.20)
            jaw_clusters = _dominant(jaw_px, k=3)
            darker = [c for c in jaw_clusters if 8 < (skin["L"] - c["L"]) < 45]
        if darker:
            shadow = max(darker, key=lambda c: c["share"])
            palette["skin_shadow"] = {**shadow, "source": "face/jaw band (median)", "confidence": 0.7, "n_px": int(len(face_px))}

    crown_px = band(0.01, max(head_hi * 0.34, 0.04), 0.36)
    crown_clusters = _dominant(crown_px, k=3)
    hair = None
    for c in crown_clusters:
        if "skin_lit" in palette and _de(c["hex"], palette["skin_lit"]["hex"]) < 10:
            continue
        hair = c
        break
    if hair is None and crown_clusters:
        hair = crown_clusters[0]
    if hair is not None:
        palette["hair"] = {**hair, "source": "crown band (median)", "confidence": 0.8, "n_px": int(len(crown_px))}

    torso_px = band(head_hi, min(hip_ratio, 0.98), 0.34)
    torso_clusters = _dominant(torso_px, k=4)

    def skin_like(c) -> bool:
        return _de(c["hex"], palette.get("skin_lit", {"hex": "#000000"})["hex"]) < 9 or (
            "skin_shadow" in palette and _de(c["hex"], palette["skin_shadow"]["hex"]) < 7
        )

    garment = [c for c in torso_clusters if not skin_like(c)]
    if garment:
        primary = max(garment, key=lambda c: c["share"])
        palette["outfit_primary"] = {**primary, "source": "torso band (median)", "confidence": 0.85, "n_px": int(len(torso_px))}
        rest = [c for c in garment if c["hex"] != primary["hex"] and _de(c["hex"], primary["hex"]) > 10]
        if rest:
            secondary = max(rest, key=lambda c: c["share"])
            palette["outfit_secondary"] = {**secondary, "source": "torso band (median)", "confidence": 0.7, "n_px": int(len(torso_px))}
    if "outfit_secondary" not in palette:
        leg_clusters = _dominant(band(min(hip_ratio, 0.98), 0.995, 0.25), k=3)
        leg = next((c for c in leg_clusters if not skin_like(c)), None)
        if leg is not None:
            palette["outfit_secondary"] = {**leg, "source": "leg band (median)", "confidence": 0.6, "n_px": int(len(torso_px) // 2)}

    # Gold buckles and trim are ~1% of the torso: sample the chroma tail instead
    # of hoping a cluster lands on them.
    accent_px = _chroma_tail(torso_px, quantile=99.0, floor=13.0)
    if accent_px is not None:
        colour = np.median(accent_px, axis=0)
        cl = C.rgb_to_lab(colour)
        palette["trim_accent"] = {
            "hex": _hex(colour),
            "lab": [round(float(v), 2) for v in cl],
            "share": round(len(accent_px) / max(len(torso_px), 1), 4),
            "chroma": round(float(np.hypot(cl[1], cl[2])), 2),
            "source": "torso chroma tail",
            "confidence": 0.6,
            "n_px": int(len(accent_px)),
        }

    eye_px = band(head_hi * 0.40, head_hi * 0.60, 0.16)
    eye_pixels = None
    if len(eye_px) >= 30:
        eye_lab = C.rgb_to_lab(eye_px)
        chroma = np.hypot(eye_lab[:, 1], eye_lab[:, 2])
        skin_hue = 60.0
        if "skin_lit" in palette:
            sl = C.rgb_to_lab(C.hex_to_rgb(palette["skin_lit"]["hex"]))
            skin_hue = float(np.degrees(np.arctan2(sl[2], sl[1])) % 360)
        hue = (np.degrees(np.arctan2(eye_lab[:, 2], eye_lab[:, 1])) % 360)
        hue_gap = np.abs(((hue - skin_hue + 180) % 360) - 180)
        keep = (chroma >= max(15.0, float(np.percentile(chroma, 99.0)))) & (hue_gap > 28.0)
        if keep.sum() >= 8:
            eye_pixels = eye_px[keep]
    if eye_pixels is not None:
        colour = np.median(eye_pixels, axis=0)
        cl = C.rgb_to_lab(colour)
        palette["eye_accent"] = {
            "hex": _hex(colour),
            "lab": [round(float(v), 2) for v in cl],
            "share": round(len(eye_pixels) / max(len(eye_px), 1), 4),
            "chroma": round(float(np.hypot(cl[1], cl[2])), 2),
            "source": "eye band chroma tail",
            "confidence": 0.55,
            "n_px": int(len(eye_pixels)),
        }
    return palette


def analyze_frame(rgb: np.ndarray) -> dict | None:
    mask, info = S.subject_mask(rgb, tol=10.0, min_coverage=0.02)
    if not mask.any() or info["bbox"] is None:
        return None
    bbox = info["bbox"]
    x0, y0, x1, y1 = bbox
    total_h = max(y1 - y0, 1)
    head = _head_metrics(mask, bbox)
    head_ratio = head["head_px"] / total_h
    hip_ratio = _crotch_row(mask, bbox, head_ratio)
    outline = _outline_metrics(mask, rgb, bbox)
    rim = _rim_metrics(mask, rgb, bbox)

    layers = S.rings(mask, 4)
    interior = mask & ~layers[0]
    lum = C.luma(rgb)[interior]
    bands, band_positions = _cel_bands(lum)

    palette = _cluster_palette(rgb, mask, bbox, head_ratio, hip_ratio)

    h, w = rgb.shape[:2]
    return {
        "bbox": [int(x0), int(y0), int(x1), int(y1)],
        "subject_height_px": int(total_h),
        "head_px": round(head["head_px"], 2),
        "head_width_px": round(head.get("head_width", 0.0), 2),
        "shoulder_px": round(head.get("shoulder_px", mask.any() and 0.0), 2),
        "head_to_body": round(total_h / max(head["head_px"], 1e-3), 2),
        "head_width_ratio": round(float(head.get("head_width", 0.0)) / max(head["head_px"], 1e-3), 3),
        "ratio_valid": bool(head.get("ratio_valid", False)),
        "head_height_ratio": round(head_ratio, 4),
        "shoulder_head_ratio": round(head.get("shoulder_px", 0.0) / max(head.get("head_width", 1.0), 1e-3), 3),
        "hip_ratio": round(hip_ratio, 4),
        "segment_ratios": {
            "head": round(head_ratio, 4),
            "torso": round(max(hip_ratio - head_ratio, 0.0), 4),
            "legs": round(max(1.0 - hip_ratio, 0.0), 4),
        },
        "silhouette_margin": {
            "top": round(y0 / h, 4),
            "bottom": round((h - y1) / h, 4),
            "left": round(x0 / w, 4),
            "right": round((w - x1) / w, 4),
        },
        "proportion_confidence": round(float(head.get("confidence", 0.5)), 3),
        "outline": outline,
        "rim_light": rim,
        "cel_bands": bands,
        "band_positions": band_positions,
        "palette": palette,
        "coverage": info["coverage"],
        "background_hex": info.get("background_hex"),
    }


def _median_hex(values: list[str]) -> str:
    labs = np.array([_lab(v) for v in values], dtype=np.float32)
    return _hex(C.lab_to_rgb(np.median(labs, axis=0)))


def _aggregate(frames: list[dict], min_confidence_share: float = 0.4) -> dict:
    used = [f for f in frames]
    # Proportions only from frames where the neck was actually found and the
    # resulting ratio is anatomically plausible. Close-ups would otherwise drag
    # the median toward "3 heads tall" and the harness would build a chibi.
    geometry = [f for f in used if f.get("ratio_valid")]
    if len(geometry) < 2:
        geometry = used
    weights = np.array([max(f["subject_height_px"], 1) for f in used], dtype=np.float32)
    weights = weights / weights.sum()
    geo_w = np.array([max(f["subject_height_px"], 1) for f in geometry], dtype=np.float32)
    geo_w = geo_w / geo_w.sum()

    def wmedian(values, w):
        order = np.argsort(values)
        values = np.asarray(values)[order]
        cw = np.cumsum(np.asarray(w)[order])
        return float(values[np.searchsorted(cw, 0.5)])

    head_to_body = wmedian([f["head_to_body"] for f in geometry], geo_w)
    head_width_ratio = wmedian([float(f.get("head_width_ratio") or 1.15) for f in geometry], geo_w)
    # One badly-detected frame (a hood, a cape) must not shift the figure's
    # build: drop ratios more than a head away from the median and re-run.
    if len(geometry) >= 4:
        keep = [f for f in geometry if abs(f["head_to_body"] - head_to_body) <= 1.4]
        if len(keep) >= max(3, len(geometry) // 2):
            geometry = keep
            geo_w = np.array([max(f["subject_height_px"], 1) for f in geometry], dtype=np.float32)
            geo_w = geo_w / geo_w.sum()
            head_to_body = wmedian([f["head_to_body"] for f in geometry], geo_w)
    head_width_ratio = wmedian([float(f.get("head_width_ratio") or 1.15) for f in geometry], geo_w)
    head_ratio = wmedian([f["head_height_ratio"] for f in geometry], geo_w)
    shoulder_ratio = wmedian([f["shoulder_head_ratio"] for f in geometry], geo_w)
    hip_ratio = wmedian([f["hip_ratio"] for f in geometry], geo_w)

    # Palette frames are weighted toward figures that fill the frame and whose
    # head band is trustworthy, so props and backdrops vote less.
    # Palette frames must also agree with the consensus build: a frame whose
    # head band sits on the chest (bad neck detection) samples the wrong bands.
    palette_frames = [
        f
        for f in used
        if f.get("ratio_valid")
        and abs(f["head_to_body"] - head_to_body) <= 1.0
        and f.get("resolution", 600) >= 300
    ]
    if not palette_frames:
        palette_frames = [f for f in used if f.get("ratio_valid")] or used
    palette = {}
    palette_detail: dict[str, dict] = {}
    for role in PALETTE_ROLES:
        hits = [
            (f, {**f["palette"][role], "evidence": f["palette"][role].get("n_px", 0) * min(1.0, f.get("resolution", 600) / 600.0)})
            for f in palette_frames
            if role in f["palette"]
        ]
        if not hits:
            continue
        # Best evidence wins per role: the frame that sampled the band with the
        # most pixels, down-weighted when it is a small image blown up to the
        # analysis canvas (its clusters are blurrier and noisier).
        hits.sort(key=lambda item: -float(item[1].get("evidence", item[1].get("n_px", 0))))
        best = hits[0][1]
        runner_up = hits[1][1] if len(hits) > 1 else None
        chosen = best["hex"]
        if runner_up is not None and float(runner_up.get("evidence", 0)) >= float(best.get("evidence", 0)) * 0.8:
            if _de(best["hex"], runner_up["hex"]) < 12:
                chosen = _median_hex([best["hex"], runner_up["hex"]])
        palette[role] = chosen
        palette_detail[role] = {
            "hex": chosen,
            "frames_found": len(hits),
            "confidence": round(len(hits) / max(len(palette_frames), 1), 2),
            "sample": [h["hex"] for _, h in hits[:4]],
            "source": best.get("source", "cluster"),
            "n_px": int(best.get("n_px", 0)),
        }

    # Roles the sampler could not see are derived from their neighbours and
    # flagged — never silently invented.
    if "skin_shadow" not in palette and "skin_lit" in palette:
        palette["skin_shadow"] = _mix(palette["skin_lit"], "#2a1a12", 0.32)
        palette_detail["skin_shadow"] = {"hex": palette["skin_shadow"], "frames_found": 0, "confidence": 0.0, "source": "derived from skin_lit"}
    if "outfit_secondary" not in palette and "outfit_primary" in palette:
        palette["outfit_secondary"] = _mix(palette["outfit_primary"], "#000000", 0.28)
        palette_detail["outfit_secondary"] = {"hex": palette["outfit_secondary"], "frames_found": 0, "confidence": 0.0, "source": "derived from outfit_primary"}
    if "trim_accent" not in palette and "outfit_primary" in palette:
        palette["trim_accent"] = _mix(palette["outfit_primary"], "#f2d27a", 0.45)
        palette_detail["trim_accent"] = {"hex": palette["trim_accent"], "frames_found": 0, "confidence": 0.0, "source": "derived"}
    if "eye_accent" not in palette and "skin_lit" in palette:
        palette["eye_accent"] = _mix(palette.get("skin_shadow", palette["skin_lit"]), "#0d0b08", 0.45)
        palette_detail["eye_accent"] = {"hex": palette["eye_accent"], "frames_found": 0, "confidence": 0.0, "source": "derived (no iris sample)"}
    if "hair" not in palette and "skin_lit" in palette:
        palette["hair"] = _shade(palette.get("skin_lit", "#c8a070"), 0.35)
        palette_detail["hair"] = {"hex": palette["hair"], "frames_found": 0, "confidence": 0.0, "source": "derived"}

    # Sanity: an "eye" or "hair" token that equals the tunic is a sampling
    # mistake, not a colour. Derived fallbacks are flagged, never silent.
    if "eye_accent" in palette:
        clash = [
            role
            for role in ("outfit_primary", "trim_accent", "skin_lit", "hair")
            if role in palette and _de(palette["eye_accent"], palette[role]) < 8
        ]
        if clash:
            palette["eye_accent"] = _mix(palette.get("skin_shadow", palette.get("skin_lit", "#b08060")), "#0d0b08", 0.45)
            palette_detail["eye_accent"] = {
                "hex": palette["eye_accent"],
                "frames_found": 0,
                "confidence": 0.0,
                "source": "derived (sampled eye tone matched the outfit)",
            }
    if "hair" in palette and "skin_lit" in palette and _de(palette["hair"], palette["skin_lit"]) < 6:
        palette["hair"] = _shade(palette["skin_lit"], 0.42)
        palette_detail["hair"] = {"hex": palette["hair"], "frames_found": 0, "confidence": 0.0, "source": "derived (sampled hair matched skin)"}

    outline_frames = geometry if len(geometry) >= 3 else used
    outlines = [f["outline"] for f in outline_frames if f["outline"]["present"]]
    outline_present = len(outlines) >= max(1, int(len(outline_frames) * min_confidence_share))
    thickness = float(np.median([o["thickness_px"] for o in outlines])) if outlines else 0.0
    width_px = float(np.median([f["bbox"][2] - f["bbox"][0] for f in geometry]))
    tone = _median_hex([o["tone_hex"] for o in outlines]) if outlines else "#1a120c"
    tint = "pure" if _lab(tone)[0] < 18 and np.hypot(*_lab(tone)[1:]) < 9 else "tinted"

    bands = int(np.clip(wmedian([f["cel_bands"] for f in geometry], np.ones(len(geometry))), 2, 5))
    positions = [p for f in geometry for p in f["band_positions"]]
    positions = sorted(positions)

    rims = [f["rim_light"] for f in geometry]
    strength = float(np.median([r["strength"] for r in rims]))
    rim_color = _median_hex([r["color"] for r in rims]) if any(r["strength"] > 0.02 for r in rims) else "#ffffff"
    sides = [r["side"] for r in rims if r["side"] != "none"]
    side = max(set(sides), key=sides.count) if sides else "right"

    margins = {
        edge: round(float(np.median([f["silhouette_margin"][edge] for f in used])), 4)
        for edge in ("top", "bottom", "left", "right")
    }

    sk_lit = palette.get("skin_lit", "#d8b48c")
    sk_shadow = palette.get("skin_shadow", _shade(sk_lit, 0.3))
    shadow_lift = round(float(_lab(sk_shadow)[0] / max(_lab(sk_lit)[0], 1.0)), 3)

    return {
        "proportions": {
            "head_to_body": round(head_to_body, 2),
            "head_height_ratio": round(head_ratio, 4),
            "head_width_ratio": round(float(head_width_ratio), 3),
            "shoulder_head_ratio": round(shoulder_ratio, 3),
            "segment_ratios": {
                "head": round(head_ratio, 4),
                "torso": round(max(hip_ratio - head_ratio, 0.0), 4),
                "legs": round(max(1.0 - hip_ratio, 0.0), 4),
            },
            "silhouette_margin": margins,
            "confidence": round(float(np.median([f["proportion_confidence"] for f in used])), 3),
            "per_frame": [
                {
                    "frame": f.get("frame"),
                    "head_to_body": f["head_to_body"],
                    "ratio_valid": f.get("ratio_valid"),
                    "confidence": f["proportion_confidence"],
                    "height_px": f["subject_height_px"],
                }
                for f in used
            ],
            "geometry_frames": [f.get("frame") for f in geometry],
        },
        "outline": {
            "present": bool(outline_present),
            "thickness_px": round(thickness, 2),
            "thickness_ratio": round(thickness / max(width_px, 1.0), 4),
            "tone_hex": tone,
            "tint": tint,
            "frames_with_outline": len(outlines),
            "hull_scale": round(1.0 + max(thickness, 1.0) / max(width_px, 1.0) * 1.4, 4),
        },
        "palette": palette,
        "palette_detail": palette_detail,
        "shading": {
            "cel_bands": bands,
            "band_positions": positions[:8],
            "shadow_lift": shadow_lift,
            "shadow_hex": palette.get("skin_shadow"),
        },
        "rim_light": {
            "strength": round(strength, 3),
            "color": rim_color,
            "side": side,
            "frames_with_rim": sum(1 for r in rims if r["strength"] > 0.02),
        },
    }


def analyze_character(frame_paths: list[str | Path], game: str, character: str, slug: str, manifest: dict | None = None) -> dict:
    paths = [Path(p) for p in frame_paths]
    if not paths:
        raise ValueError("no frames to analyze")
    manifest_frames = {Path(r.get("file", "")).name: r for r in (manifest or {}).get("frames", [])}
    per_frame: list[dict] = []
    skipped: list[dict] = []
    for path in paths:
        try:
            result = analyze_frame(load(path))
        except Exception as exc:
            skipped.append({"file": str(path), "reason": f"{type(exc).__name__}: {exc}"})
            continue
        if result is None:
            skipped.append({"file": str(path), "reason": "no measurable figure"})
            continue
        result["frame"] = path.name
        original = (manifest_frames.get(path.name, {}).get("original") or {})
        result["resolution"] = int(min(original.get("width") or 720, original.get("height") or 960))
        per_frame.append(result)
    if not per_frame:
        raise ValueError("no frame held a measurable character silhouette")

    agg = _aggregate(per_frame)
    rows = (manifest or {}).get("frames", [])
    by_name = {Path(r.get("file", "")).name: r for r in rows}
    sources = []
    for f in per_frame:
        meta = by_name.get(f["frame"], {})
        sources.append(
            {
                "frame": f["frame"],
                "provider": meta.get("provider", ""),
                "source_url": meta.get("source_url", ""),
                "page_url": meta.get("page_url", ""),
                "caption": meta.get("caption", ""),
                "license": meta.get("license", ""),
                "height_px": f["subject_height_px"],
                "head_to_body": f["head_to_body"],
                "ratio_valid": f.get("ratio_valid"),
                "coverage": f["coverage"],
                "background_hex": f.get("background_hex"),
            }
        )

    body = {
        "meta": {
            "game": game,
            "character": character,
            "slug": slug,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "extractor_version": EXTRACTOR_VERSION,
            "method": "border-colour silhouette segmentation + band-restricted CIELAB k-means + ring/depth analysis",
            "frames_total": len(paths),
            "frames_used": len(per_frame),
            "skipped": skipped,
            "sources": sources,
        },
        **agg,
    }
    body["signature"] = build_signature(body)
    return body


def build_signature(body: dict) -> dict:
    """Compact block the render verifier scores against."""
    return {
        "palette": {role: body["palette"].get(role) for role in PALETTE_ROLES},
        "head_to_body": body["proportions"]["head_to_body"],
        "head_height_ratio": body["proportions"]["head_height_ratio"],
        "head_width_ratio": body["proportions"].get("head_width_ratio"),
        "shoulder_head_ratio": body["proportions"]["shoulder_head_ratio"],
        "outline": {
            "present": body["outline"]["present"],
            "thickness_ratio": body["outline"]["thickness_ratio"],
            "tone_hex": body["outline"]["tone_hex"],
        },
        "cel_bands": body["shading"]["cel_bands"],
        "rim": {"strength": body["rim_light"]["strength"], "color": body["rim_light"]["color"], "side": body["rim_light"]["side"]},
    }


def build_lights(body: dict) -> dict:
    """Scene lighting + background for the 3D harness, derived from the data."""
    rim_side = body["rim_light"]["side"]
    key_azimuth = 315 if rim_side == "left" else 45  # rim sits opposite the key
    sampled = [s.get("background_hex") for s in body["meta"].get("sources", []) if s.get("background_hex")]
    # Most reference art sits on a light field; mixing that with black model
    # renders would give a muddy mid-grey studio. Prefer the light half.
    light = [b for b in sampled if _lab(b)[0] > 70]
    bg = _median_hex(light if light else sampled) if sampled else "#ece8df"
    # A model render on a black field would give a black studio and swallow the
    # outline; turn that into a light neutral turntable instead.
    if _lab(bg)[0] < 32:
        bg = _mix(bg, "#f3f0ea", 0.87)
    palette = body["palette"]
    ambient = palette.get("skin_shadow") or "#6b5a4e"
    return {
        "meta": {
            "game": body["meta"]["game"],
            "character": body["meta"]["character"],
            "slug": body["meta"]["slug"],
            "generated_at": body["meta"]["generated_at"],
        },
        "key": {
            "azimuth_deg": key_azimuth,
            "elevation_deg": 32,
            "color": "#fff3d8",
            "intensity": 1.0,
        },
        "fill": {"color": palette.get("skin_lit", "#e0c8a8"), "intensity": 0.22},
        "ambient": {"color": ambient, "intensity": 0.34},
        "rim": {
            "color": body["rim_light"]["color"],
            "strength": round(min(0.9, max(0.25, body["rim_light"]["strength"])), 3),
            "width": 0.42,
            "side": rim_side,
        },
        "cel": {
            "bands": int(min(5, max(4, body["shading"]["cel_bands"]))),
            "measured_bands": body["shading"]["cel_bands"],
            "softness": 0.055,
            "shadow_hex": ambient,
        },
        "outline": {
            "color": body["outline"]["tone_hex"],
            "thickness_ratio": body["outline"]["thickness_ratio"],
            "enabled": body["outline"]["present"],
        },
        "background": {"top": _mix(bg, "#ffffff", 0.35), "bottom": _mix(bg, "#000000", 0.10)},
        "palette": palette,
        "proportions": body["proportions"],
        "signature": body["signature"],
    }


def build_character_md(body: dict) -> str:
    p = body["palette"]
    prop = body["proportions"]
    out = body["outline"]
    shade = body["shading"]
    rim = body["rim_light"]
    detail = body["palette_detail"]

    rows = ["| role | hex | confidence | where it lives |", "| --- | --- | --- | --- |"]
    for role in PALETTE_ROLES:
        if role in p:
            rows.append(
                f"| {role} | `{p[role]}` | {detail.get(role, {}).get('confidence', 0):.2f} | {ROLE_USE[role]} |"
            )

    per_frame = prop["per_frame"]
    frame_rows = ["| frame | subject height px | heads | confidence |", "| --- | --- | --- | --- |"]
    for f in per_frame:
        frame_rows.append(f"| {f['frame']} | {f['height_px']} | {f['head_to_body']:.2f} | {f['confidence']:.2f} |")

    return f"""# Character — {body['meta']['character']} ({body['meta']['game']})

Measured from **{body['meta']['frames_used']}** reference frames by silhouette
segmentation. These are pixel measurements, not estimates: re-run
`scripts/measure_character.py` after any change to the harness.

## 1. Proportions

- **Head-to-body (등신): {prop['head_to_body']:.2f} heads.** That is the anchor;
  a figure that reads at 6.0 or 7.8 heads is a different character.
- Head height = **{prop['head_height_ratio'] * 100:.1f}%** of total height.
- Shoulder width = **{prop['shoulder_head_ratio']:.2f} × head width** — shoulders
  are the second read; narrow them and the figure turns childlike.
- Segments: head **{prop['segment_ratios']['head'] * 100:.0f}%**, torso
  **{prop['segment_ratios']['torso'] * 100:.0f}%**, legs **{prop['segment_ratios']['legs'] * 100:.0f}%** of the height.
- Silhouette margin (how much air the reference leaves): top {prop['silhouette_margin']['top'] * 100:.0f}%,
  bottom {prop['silhouette_margin']['bottom'] * 100:.0f}%, left {prop['silhouette_margin']['left'] * 100:.0f}%,
  right {prop['silhouette_margin']['right'] * 100:.0f}% of the frame.
- Measurement confidence **{prop['confidence']:.2f}** (neck detection on
  {sum(1 for f in per_frame if f['confidence'] >= 0.5)}/{len(per_frame)} frames).

{chr(10).join(frame_rows)}

## 2. Palette

{chr(10).join(rows)}

Rules:

- Skin is **two tokens**, never one: lit `{p.get('skin_lit')}` and shadow
  `{p.get('skin_shadow')}` ({shade['shadow_lift'] * 100:.0f}% of the lit L\\*). The
  shadow is warmer and more saturated, not blackened.
- Hair `{p.get('hair')}` separates the head from the face; keep it lighter than
  the outline and darker than the skin highlight.
- Outfit is a two-tone fabric pair: `{p.get('outfit_primary')}` /
  `{p.get('outfit_secondary')}`. Trim `{p.get('trim_accent')}` is the only warm
  metal allowed on the body.
- Eye accent `{p.get('eye_accent')}` is the smallest saturated note — iris only,
  never a glow.

## 3. Outline

- **{'Present' if out['present'] else 'Absent'}**, {out['thickness_px']:.1f} px
  ({out['thickness_ratio'] * 100:.1f}% of figure width) — `{out['tone_hex']}`.
- Tint: **{out['tint']}** — {'a warm near-black, not #000' if out['tint'] == 'tinted' else 'a near-neutral black'}.
- Implement as an inverted-hull pass: scale the mesh along its normals by
  `{out['hull_scale']:.3f}`, render back faces only, depth-test on, colour
  `{out['tone_hex']}`. A Sobel post pass is acceptable only if thickness is kept
  within ±0.5 px of the measured value.
- Outline must not appear on interior colour boundaries (belt, sash): those are
  separated by value, not by line.

## 4. Cel shading

- **{shade['cel_bands']} bands** across the lit hemisphere; measured band centres
  at L\\* {', '.join(f'{v:.0f}' for v in shade['band_positions'][:6]) or 'n/a'}.
- Shadow tone = ambient `{shade['shadow_hex']}` at **{shade['shadow_lift'] * 100:.0f}%** of the lit
  L\\*, i.e. shadows are tinted, never crushed.
- Terminator: 2-3 px soft edge (`smoothstep`), not a hard 1-bit cut.
- Do not add a third "deep shadow": the figure reads as {shade['cel_bands']} steps
  and the darkest step is the outline, which is separate.

## 5. Rim light

- Strength **{rim['strength']:.2f}**, colour `{rim['color']}`, from the **{rim['side']}**
  silhouette edge (opposite the key light).
- Rim is thin (≈{max(1.0, out['thickness_px'] * 1.5):.1f} px at figure scale) and
  appears only where the surface turns away from camera — plain `pow(1-N·V, 2)`.
- The rim never crosses the face front; if it does, it is a fill light, not a rim.

## 6. Build checklist

1. Block the figure at **{prop['head_to_body']:.2f} heads**, shoulders
   **{prop['shoulder_head_ratio']:.2f} × head width**.
2. Assign the seven palette tokens; no extra colours on the body.
3. Apply the {shade['cel_bands']}-step ramp with `{shade['shadow_hex']}` shadows.
4. Draw the `{out['tone_hex']}` hull outline.
5. Add the {rim['side']}-side rim at strength {rim['strength']:.2f}.
6. Verify: `python scripts/measure_character.py --render shot.png --target references/character.json`
"""


def write_outputs(body: dict, outdir: str | Path) -> dict:
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    character_json = out / "character.json"
    character_md = out / "character.md"
    lights_json = out / "lights.json"
    character_json.write_text(json.dumps(body, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    character_md.write_text(build_character_md(body), encoding="utf-8")
    lights_json.write_text(json.dumps(build_lights(body), indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    return {"character.json": str(character_json), "character.md": str(character_md), "lights.json": str(lights_json)}

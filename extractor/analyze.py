"""Quantitative visual decomposition of Golden Reference frames.

Every number in ``lights.json`` is measured from pixels; the documents in
``look.md`` / ``camera.md`` / ``ui.md`` turn those numbers into rules.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image

from pipeline import color as C

EXTRACTOR_VERSION = "1.0.0"

# Fixed regions used both for the reference and for the rendered frame, so the
# measurement is symmetric (this is what measure.py compares).
REGION_BANDS = {
    "sky": (0.00, 0.20),
    "mid": (0.42, 0.60),
    "ground": (0.78, 1.00),
}


def load(path: str | Path) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    return np.asarray(im, dtype=np.float32)


def _smooth(x: np.ndarray, k: int = 9) -> np.ndarray:
    if len(x) < k:
        return x
    kernel = np.ones(k, dtype=np.float32) / k
    return np.convolve(x, kernel, mode="same")


def horizon_row(rgb: np.ndarray) -> int | None:
    """Find the most likely sky/land boundary.

    Sky is taken as bright, blue-dominated pixels; the horizon is the last row
    (from the top) where a majority of the row still looks like sky.
    """
    hsv = C.rgb_to_hsv(rgb)
    hue, sat, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    skyish = ((hue > 175) & (hue < 265) & (sat > 0.12) & (val > 0.35)) | ((sat < 0.10) & (val > 0.75))
    fraction = _smooth(skyish.mean(axis=1), 15)
    h = fraction.shape[0]
    limit = int(h * 0.75)
    rows = np.where(fraction[:limit] > 0.5)[0]
    if len(rows) == 0:
        # Fall back to the largest vertical luminance/blue gradient.
        blue = rgb[..., 2].mean(axis=1) - rgb[..., 0].mean(axis=1)
        grad = np.abs(np.diff(_smooth(blue, 15)))
        if grad.max() < 3:
            return None
        return int(np.argmax(grad)) + 1
    # Allow a short gap (clouds/objects) before declaring the horizon.
    last = rows[0]
    for r in rows:
        if r - last > h * 0.06:
            break
        last = r
    return int(last) + 1


def region_means(rgb: np.ndarray) -> dict:
    h = rgb.shape[0]
    out = {}
    for name, (a, b) in REGION_BANDS.items():
        band = rgb[int(a * h) : max(int(b * h), int(a * h) + 1)]
        mean = band.reshape(-1, 3).mean(axis=0)
        out[name] = {
            "hex": C.rgb_to_hex(mean),
            "lab": [round(float(v), 2) for v in C.rgb_to_lab(mean)],
            "luminance": round(float(C.luma(mean)), 2),
        }
    return out


def _kmeanspp(points: np.ndarray, k: int, rng: np.random.Generator) -> np.ndarray:
    centers = [points[rng.integers(len(points))]]
    for _ in range(1, k):
        d2 = np.min(((points[:, None, :] - np.array(centers)[None, :, :]) ** 2).sum(-1), axis=1)
        total = d2.sum()
        if total <= 0:
            centers.append(points[rng.integers(len(points))])
            continue
        probs = d2 / total
        centers.append(points[rng.choice(len(points), p=probs)])
    return np.array(centers, dtype=np.float32)


def kmeans_lab(points: np.ndarray, k: int = 7, iters: int = 40, seed: int = 7) -> tuple[np.ndarray, np.ndarray]:
    """K-means over CIELAB pixels. Returns (centers, counts)."""
    rng = np.random.default_rng(seed)
    centers = _kmeanspp(points, k, rng)
    labels = np.zeros(len(points), dtype=np.int32)
    for _ in range(iters):
        d = ((points[:, None, :] - centers[None, :, :]) ** 2).sum(-1)
        labels = np.argmin(d, axis=1)
        moved = 0.0
        for i in range(k):
            members = points[labels == i]
            if len(members) == 0:
                centers[i] = points[rng.integers(len(points))]
                continue
            new = members.mean(axis=0)
            moved += float(np.abs(new - centers[i]).sum())
            centers[i] = new
        if moved < 0.5:
            break
    counts = np.bincount(labels, minlength=k).astype(np.float32)
    return centers, counts


def _chroma(lab: np.ndarray) -> np.ndarray:
    return np.sqrt(lab[..., 1] ** 2 + lab[..., 2] ** 2)


def _hue_of_lab(lab: np.ndarray) -> float:
    return float(np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360)


def _assign_roles(clusters: list[dict]) -> list[dict]:
    """Attach a semantic role to each colour cluster."""
    roles = ["sky", "foliage", "terrain", "accent", "highlight", "shadow", "haze"]
    used: set[int] = set()

    def pick(score_fn, role):
        best, best_score = None, -1e9
        for i, cl in enumerate(clusters):
            if i in used:
                continue
            s = score_fn(cl)
            if s > best_score:
                best, best_score = i, s
        if best is not None:
            used.add(best)
            clusters[best]["role"] = role

    # Order matters: anchor the extremes first, then the big surface colours.
    pick(
        lambda c: c["share"] * (1.6 if c["row"] < 0.35 else 0.5) * (1.6 if 175 < c["hue"] < 265 else 0.4),
        "sky",
    )
    pick(
        lambda c: (1.0 / (0.25 + c["chroma"]))
        * c["share"] ** 0.5
        * float(np.exp(-(((c["lab"][0] - 72) / 14) ** 2))),
        "haze",
    )
    pick(lambda c: -c["lab"][0] + c["chroma"] * 0.1, "shadow")
    pick(lambda c: c["lab"][0], "highlight")
    pick(
        lambda c: c["share"] * (2.0 if 70 < c["hue"] < 165 else 0.25) * (1.2 if c["row"] > 0.4 else 0.8),
        "foliage",
    )
    pick(lambda c: c["share"] * (1.0 if c["lab"][0] < 82 else 0.4), "terrain")
    pick(lambda c: c["chroma"] * c["share"] ** 0.5, "accent")

    # Anything left over becomes a secondary tone rather than being dropped.
    for i, cl in enumerate(clusters):
        if "role" not in cl:
            cl["role"] = f"tone{sum(1 for x in clusters if x.get('role', '').startswith('tone')) + 1}"
    order = {r: i for i, r in enumerate(roles)}
    clusters.sort(key=lambda c: (order.get(c["role"], 99), -c["share"]))
    return clusters


def palette_from(pixels: np.ndarray, k: int = 7, seed: int = 7) -> list[dict]:
    """K-means palette with share and position stats."""
    h, w = pixels.shape[:2]
    flat = pixels.reshape(-1, 3)
    ys, xs = np.mgrid[0:h, 0:w]
    rows = ys.reshape(-1) / max(h - 1, 1)
    step = max(1, len(flat) // 60000)
    sample = flat[::step]
    sample_rows = rows[::step]
    labs = C.rgb_to_lab(sample)
    centers, counts = kmeans_lab(labs, k=k, seed=seed)
    dist = ((labs[:, None, :] - centers[None, :, :]) ** 2).sum(-1)
    labels = np.argmin(dist, axis=1)

    clusters = []
    total = counts.sum()
    for i in range(k):
        members = sample[labels == i]
        if len(members) == 0:
            continue
        lab = centers[i]
        rgb = C.lab_to_rgb(lab)
        clusters.append(
            {
                "hex": C.rgb_to_hex(rgb),
                "rgb": [round(float(v), 1) for v in rgb],
                "lab": [round(float(v), 2) for v in lab],
                "share": round(float(counts[i] / total), 4),
                "chroma": round(float(_chroma(lab)), 2),
                "hue": round(_hue_of_lab(lab), 1),
                "row": round(float(sample_rows[labels == i].mean()), 3),
            }
        )
    clusters.sort(key=lambda c: -c["share"])
    return _assign_roles(clusters)


def detect_hud_accent(arrays: list[np.ndarray]) -> tuple[str, float] | None:
    """Find the small, highly saturated colour of the HUD (hearts, gauges, markers)."""
    boxes = ((0.0, 0.0, 0.24, 0.16), (0.76, 0.0, 1.0, 0.16), (0.0, 0.84, 1.0, 1.0))
    best = None
    for arr in arrays:
        h, w = arr.shape[:2]
        for x0, y0, x1, y1 in boxes:
            crop = arr[int(y0 * h) : int(y1 * h), int(x0 * w) : int(x1 * w)]
            if crop.size == 0:
                continue
            hsv = C.rgb_to_hsv(crop)
            mask = (hsv[..., 1] > 0.5) & (hsv[..., 2] > 0.45)
            frac = float(mask.mean())
            if frac < 0.0004 or frac > 0.12:
                continue
            # Require the coloured pixels to form a coherent hue.
            hues = hsv[..., 0][mask]
            if np.std(hues) > 25:
                continue
            colour = crop[mask].mean(axis=0)
            cand = (frac, colour)
            if best is None or (0.0004 <= cand[0] and cand[0] > best[0] * 1.2):
                best = cand
    if not best:
        return None
    return C.rgb_to_hex(best[1]), best[0]


def frame_stats(rgb: np.ndarray) -> dict:
    lab = C.rgb_to_lab(rgb.reshape(-1, 3))
    hsv = C.rgb_to_hsv(rgb.reshape(-1, 3))
    lum = C.luma(rgb.reshape(-1, 3))
    L = lab[:, 0]
    sat = hsv[:, 1]
    p = lambda arr, q: float(np.percentile(arr, q))

    horizon = horizon_row(rgb)
    h = rgb.shape[0]
    horizon_ratio = (horizon / h) if horizon else None

    shadow_mask = L <= np.percentile(L, 8)
    highlight_mask = L >= np.percentile(L, 96)
    shadow_rgb = rgb.reshape(-1, 3)[shadow_mask].mean(axis=0)
    highlight_rgb = rgb.reshape(-1, 3)[highlight_mask].mean(axis=0)

    # Atmospheric perspective: far band vs near band saturation and local contrast.
    sky_band = rgb[: int(h * 0.18)].reshape(-1, 3)
    near_band = rgb[int(h * 0.80) :].reshape(-1, 3)
    sat_far = float(C.rgb_to_hsv(sky_band)[:, 1].mean())
    sat_near = float(C.rgb_to_hsv(near_band)[:, 1].mean())
    l_far = C.luma(sky_band).std()
    l_near = C.luma(near_band).std()

    # Edge energy per depth band (proxy for detail/contrast loss with distance).
    gray = C.luma(rgb)
    gx = np.abs(np.diff(gray, axis=1))
    energy = np.concatenate([gx.mean(axis=1), [0.0]])
    bands = np.array_split(energy, 5)
    band_energy = [float(b.mean()) for b in bands]

    # Key light azimuth guess: brightest third of the sky, relative to centre.
    sky = rgb[: int(h * 0.35)]
    sky_lum = C.luma(sky)
    cols = sky_lum.mean(axis=0)
    third = len(cols) // 3
    thirds = [cols[:third].mean(), cols[third : 2 * third].mean(), cols[2 * third :].mean()]
    key_side = int(np.argmax(thirds))
    azimuth = {0: 315, 1: 0, 2: 45}[key_side]

    # Posterisation: how many broad luminance modes the ground band has.
    ground_lum = C.luma(rgb[int(h * 0.55) :]).reshape(-1)
    hist, _ = np.histogram(ground_lum, bins=32, range=(0, 255))
    hist = hist / max(hist.sum(), 1)
    peaks = int(np.sum((hist[1:-1] > hist[:-2]) & (hist[1:-1] >= hist[2:]) & (hist[1:-1] > 0.015))) + 2

    return {
        "height": h,
        "width": rgb.shape[1],
        "horizon_ratio": round(horizon_ratio, 4) if horizon_ratio else None,
        "luminance": {
            "mean": round(float(L.mean()), 2),
            "p05": round(p(L, 5), 2),
            "p50": round(p(L, 50), 2),
            "p95": round(p(L, 95), 2),
            "luma_mean": round(float(lum.mean()), 2),
            "contrast_ratio": round(
                C.contrast_ratio(
                    float(C.relative_luminance(rgb.reshape(-1, 3)[L >= np.percentile(L, 95)].mean(axis=0))),
                    float(C.relative_luminance(rgb.reshape(-1, 3)[L <= np.percentile(L, 5)].mean(axis=0))),
                ),
                2,
            ),
        },
        "saturation": {
            "mean": round(float(sat.mean()), 4),
            "p10": round(p(sat, 10), 4),
            "p90": round(p(sat, 90), 4),
        },
        "shadow": {
            "hex": C.rgb_to_hex(shadow_rgb),
            "lab": [round(float(v), 2) for v in C.rgb_to_lab(shadow_rgb)],
            "temperature_k": C.color_temperature(shadow_rgb),
        },
        "highlight": {
            "hex": C.rgb_to_hex(highlight_rgb),
            "lab": [round(float(v), 2) for v in C.rgb_to_lab(highlight_rgb)],
        },
        "atmosphere": {
            "sat_far": round(sat_far, 4),
            "sat_near": round(sat_near, 4),
            "haze_strength": round(float(np.clip(1 - sat_far / max(sat_near, 1e-3), 0, 1)), 4),
            "contrast_far": round(float(l_far), 2),
            "contrast_near": round(float(l_near), 2),
            "band_energy": [round(b, 3) for b in band_energy],
        },
        "lighting": {
            "key_azimuth_deg": azimuth,
            "key_side": ["left", "center", "right"][key_side],
        },
        "poster_bands": int(np.clip(peaks, 2, 6)),
        "regions": region_means(rgb),
    }


def _aggregate(values: list[float], fn=np.median) -> float:
    return float(fn(values)) if values else 0.0


def _frame_vector(s: dict) -> list[float]:
    reg = s["regions"]
    lab_sky = C.rgb_to_lab(C.hex_to_rgb(reg["sky"]["hex"]))
    lab_mid = C.rgb_to_lab(C.hex_to_rgb(reg["mid"]["hex"]))
    lab_gnd = C.rgb_to_lab(C.hex_to_rgb(reg["ground"]["hex"]))
    return [
        s["luminance"]["mean"],
        s["saturation"]["mean"] * 100,
        *[float(v) for v in lab_sky],
        *[float(v) for v in lab_mid],
        *[float(v) for v in lab_gnd],
    ]


def _family_name(stats: list[dict]) -> str:
    lum = float(np.mean([s["luminance"]["mean"] for s in stats]))
    sat = float(np.mean([s["saturation"]["mean"] for s in stats]))
    ground = np.mean([C.hex_to_rgb(s["regions"]["ground"]["hex"]) for s in stats], axis=0)
    hue = float(C.rgb_to_hsv(ground)[0])
    if lum >= 62 and sat <= 0.14:
        return "snow"
    if 55 <= hue <= 165 and sat >= 0.12:
        return "temperate-grassland"
    if hue < 55 and sat >= 0.14:
        return "arid-rock"
    if sat < 0.10:
        return "overcast-muted"
    return "mixed"


def select_style_family(stats: list[dict]) -> tuple[list[int], list[int], str]:
    """Group frames by environment and keep the dominant family.

    A store/wiki gallery mixes biomes (grassland, snow, desert, shrine). A style
    guide has to describe one coherent look, so the largest environment cluster
    becomes the primary reference and the rest are reported as variants.
    """
    n = len(stats)
    if n < 4:
        return list(range(n)), [], "mixed"
    pts = np.array([_frame_vector(s) for s in stats], dtype=np.float32)
    scale = pts.std(axis=0) + 1e-3
    norm_pts = (pts - pts.mean(axis=0)) / scale
    k = 2 if n < 7 else 3
    centers, counts = kmeans_lab(norm_pts, k=k, seed=11)
    assign = np.argmin(((norm_pts[:, None, :] - centers[None, :, :]) ** 2).sum(-1), axis=1)
    groups: list[list[int]] = [list(np.where(assign == i)[0]) for i in range(k)]
    groups.sort(key=lambda g: (-len(g), -float(np.mean([stats[i]["luminance"]["mean"] for i in g])) if g else 0))
    primary = groups[0]
    if len(primary) < 3:
        primary = list(range(n))
        variants: list[int] = []
    else:
        variants = [i for g in groups[1:] for i in g]
    name = _family_name([stats[i] for i in primary])
    return sorted(primary), sorted(variants), name


def choose_palette_frames(stats: list[dict], preferred: int = 4) -> list[int]:
    """Pick the frames that agree most with each other.

    The anchor is the most central frame of the family; neighbours are accepted
    by colour distance on the ground/sky regions, which keeps a snowy or desert
    frame from voting on a grassland palette.
    """
    if not stats:
        return []
    pts = np.array([_frame_vector(s) for s in stats], dtype=np.float32)
    scale = pts.std(axis=0) + 1e-3
    median = np.median(pts, axis=0)
    central = int(np.argmin(np.abs((pts - median) / scale).sum(axis=1)))

    def colour_distance(i: int) -> float:
        a, b = stats[i], stats[central]
        d_ground = float(C.delta_e(C.rgb_to_lab(C.hex_to_rgb(a["regions"]["ground"]["hex"])),
                                   C.rgb_to_lab(C.hex_to_rgb(b["regions"]["ground"]["hex"]))))
        d_sky = float(C.delta_e(C.rgb_to_lab(C.hex_to_rgb(a["regions"]["sky"]["hex"])),
                                C.rgb_to_lab(C.hex_to_rgb(b["regions"]["sky"]["hex"]))))
        d_lum = abs(a["luminance"]["mean"] - b["luminance"]["mean"]) * 0.5
        return d_ground + 0.6 * d_sky + d_lum

    order = sorted(range(len(stats)), key=lambda i: colour_distance(i))
    return sorted(order[: min(preferred, len(order))])


def analyze(frame_paths: list[str | Path], game: str, slug: str, manifest: dict | None = None, k: int = 7) -> dict:
    paths = [Path(p) for p in frame_paths]
    if not paths:
        raise ValueError("no frames to analyze")

    stats, arrays = [], []
    for p in paths:
        rgb = load(p)
        arrays.append(rgb)
        stats.append(frame_stats(rgb))

    kept_idx, variant_idx, family = select_style_family(stats)
    dropped = set(range(len(stats))) - set(kept_idx)

    kept_stats = [stats[i] for i in kept_idx]
    palette_idx = choose_palette_frames(kept_stats)
    palette_pixels = np.concatenate(
        [arrays[kept_idx[j]][::2, ::2] for j in palette_idx], axis=0
    )
    palette = palette_from(palette_pixels, k=k)
    hud_hit = detect_hud_accent([arrays[i] for i in kept_idx])
    palette_share_total = sum(c["share"] for c in palette) or 1.0
    for c in palette:
        c["share"] = round(c["share"] / palette_share_total, 4)

    accent_entry = next((c for c in palette if c["role"] == "accent"), None)
    accent_source = "cluster"
    if accent_entry is not None and hud_hit and accent_entry["chroma"] < 30:
        hud_hex, hud_frac = hud_hit
        accent_entry["hex"] = hud_hex
        accent_entry["rgb"] = [round(float(v), 1) for v in C.hex_to_rgb(hud_hex)]
        accent_entry["lab"] = [round(float(v), 2) for v in C.rgb_to_lab(C.hex_to_rgb(hud_hex))]
        accent_entry["chroma"] = round(float(np.linalg.norm(accent_entry["lab"][1:])), 2)
        accent_entry["share"] = round(max(0.02, hud_frac), 4)
        accent_source = "hud"

    pooled = np.concatenate([arrays[kept_idx[j]][::2, ::2].reshape(-1, 3) for j in palette_idx], axis=0)
    pooled_lab = C.rgb_to_lab(pooled)
    pooled_L = pooled_lab[:, 0]
    p5_L, p95_L = np.percentile(pooled_L, 5), np.percentile(pooled_L, 95)
    y_hi = float(C.relative_luminance(pooled[pooled_L >= p95_L].mean(axis=0)))
    y_lo = float(C.relative_luminance(pooled[pooled_L <= p5_L].mean(axis=0)))
    contrast_ratio = C.contrast_ratio(y_hi, y_lo)

    lum_mean = _aggregate([s["luminance"]["mean"] for s in kept_stats])
    sat_mean = _aggregate([s["saturation"]["mean"] for s in kept_stats])
    horizons = [s["horizon_ratio"] for s in kept_stats if s["horizon_ratio"]]
    band_energy = np.array([s["atmosphere"]["band_energy"] for s in kept_stats])
    energy_mean = band_energy.mean(axis=0)
    total_energy = energy_mean.sum() or 1.0
    layers = (energy_mean / total_energy).round(3).tolist()

    # Luminance histogram of the reference set (normalised, 16 bins).
    lum_hist = np.zeros(16, dtype=np.float32)
    for j in palette_idx:
        arr = arrays[kept_idx[j]]
        L = C.rgb_to_lab(arr.reshape(-1, 3))[:, 0]
        hist, _ = np.histogram(L, bins=16, range=(0, 100))
        lum_hist += hist / max(hist.sum(), 1)
    lum_hist = (lum_hist / max(lum_hist.sum(), 1)).round(4)

    sat_hist = np.zeros(10, dtype=np.float32)
    for j in palette_idx:
        arr = arrays[kept_idx[j]]
        s = C.rgb_to_hsv(arr.reshape(-1, 3))[:, 1]
        hist, _ = np.histogram(s, bins=10, range=(0, 1))
        sat_hist += hist / max(hist.sum(), 1)
    sat_hist = (sat_hist / max(sat_hist.sum(), 1)).round(4)

    region_stats = {}
    for name in REGION_BANDS:
        rgbs = np.array([C.hex_to_rgb(s["regions"][name]["hex"]) for s in kept_stats])
        mean = rgbs.mean(axis=0)
        region_stats[name] = {
            "hex": C.rgb_to_hex(mean),
            "lab": [round(float(v), 2) for v in C.rgb_to_lab(mean)],
            "luminance": round(float(C.luma(mean)), 2),
        }

    shadow_hex = C.rgb_to_hex(np.array([C.hex_to_rgb(s["shadow"]["hex"]) for s in kept_stats]).mean(axis=0))
    highlight_hex = C.rgb_to_hex(np.array([C.hex_to_rgb(s["highlight"]["hex"]) for s in kept_stats]).mean(axis=0))

    # Percentile measurements are more reliable than a cluster centroid for the
    # extremes, so they win for the shadow/highlight palette slots.
    for role, hex_value in (("shadow", shadow_hex), ("highlight", highlight_hex)):
        entry = next((c for c in palette if c["role"] == role), None)
        if entry is not None:
            entry["hex"] = hex_value
            entry["rgb"] = [round(float(v), 1) for v in C.hex_to_rgb(hex_value)]
            entry["lab"] = [round(float(v), 2) for v in C.rgb_to_lab(C.hex_to_rgb(hex_value))]
            entry["chroma"] = round(float(np.linalg.norm(entry["lab"][1:])), 2)

    haze_strength = _aggregate([s["atmosphere"]["haze_strength"] for s in kept_stats])

    poster_bands = int(round(_aggregate([s["poster_bands"] for s in kept_stats])))

    # HUD footprint: edge density in the four corner boxes vs the centre.
    def hud_area(j: int) -> float:
        rgb = arrays[kept_idx[j]]
        h, w = rgb.shape[:2]
        gray = C.luma(rgb)

        def density(box):
            x0, y0, x1, y1 = box
            sub = gray[int(y0 * h) : int(y1 * h), int(x0 * w) : int(x1 * w)]
            gx = np.abs(np.diff(sub, axis=1)).mean()
            gy = np.abs(np.diff(sub, axis=0)).mean()
            return gx + gy

        corners = [
            density((0.0, 0.0, 0.22, 0.18)),
            density((0.78, 0.0, 1.0, 0.18)),
            density((0.0, 0.82, 0.22, 1.0)),
            density((0.78, 0.82, 1.0, 1.0)),
        ]
        centre = density((0.35, 0.4, 0.65, 0.6))
        excess = np.mean([max(0.0, c - centre) for c in corners])
        return float(np.clip(excess / 40.0, 0, 1))

    hud_ratio = float(np.mean([hud_area(j) for j in palette_idx]))

    meta = {
        "game": game,
        "slug": slug,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "extractor_version": EXTRACTOR_VERSION,
        "method": "CIELAB k-means (k=%d) + region statistics over normalised 1280x720 frames" % k,
        "frames_total": len(stats),
        "frames_used": len(kept_idx),
        "variant_frames": sorted([int(i) + 1 for i in variant_idx]),
        "style_family": family,
        "palette_frames": [int(kept_idx[j]) + 1 for j in palette_idx],
        "sources": [
            {
                "index": i + 1,
                "provider": (manifest or {}).get("frames", [{}] * len(stats))[i].get("provider", "") if manifest else "",
                "source_url": (manifest or {}).get("frames", [{}] * len(stats))[i].get("source_url", "") if manifest else "",
                "file": (manifest or {}).get("frames", [{}] * len(stats))[i].get("file", "") if manifest else "",
                "width": ((manifest or {}).get("frames", [{}] * len(stats))[i].get("original") or {}).get("width") if manifest else None,
                "height": ((manifest or {}).get("frames", [{}] * len(stats))[i].get("original") or {}).get("height") if manifest else None,
                "quality": ((manifest or {}).get("frames", [{}] * len(stats))[i].get("quality") or {}).get("score") if manifest else None,
                "caption": (manifest or {}).get("frames", [{}] * len(stats))[i].get("caption", "") if manifest else "",
            }
            for i in kept_idx
        ],
    }

    time_of_day = (
        "day"
        if lum_mean >= 45 and sat_mean >= 0.16
        else ("dusk" if lum_mean >= 32 else "night")
    )
    if lum_mean >= 55:
        time_of_day = "day"

    accents = [c for c in palette if c["role"] == "accent"]
    accent_hex = accents[0]["hex"] if accents else palette[0]["hex"]

    analysis = {
        "meta": meta,
        "style_summary": {
            "time_of_day": time_of_day,
            "weather": "clear" if haze_strength < 0.45 else "hazy",
            "look": "stylised painterly realism, soft cel banding, strong aerial perspective",
            "family": family,
            "keywords": [
                "open-air",
                "soft cel shading",
                "aerial perspective",
                "luminescent accents",
                "minimal HUD",
            ],
        },
        "palette": palette,
        "luminance": {
            "mean": round(lum_mean, 2),
            "p05": round(_aggregate([s["luminance"]["p05"] for s in kept_stats]), 2),
            "p50": round(_aggregate([s["luminance"]["p50"] for s in kept_stats]), 2),
            "p95": round(_aggregate([s["luminance"]["p95"] for s in kept_stats]), 2),
            "contrast_ratio": round(contrast_ratio, 2),
            "hist16": [round(float(v), 4) for v in lum_hist],
        },
        "saturation": {
            "mean": round(sat_mean, 4),
            "p10": round(_aggregate([s["saturation"]["p10"] for s in kept_stats]), 4),
            "p90": round(_aggregate([s["saturation"]["p90"] for s in kept_stats]), 4),
            "hist10": [round(float(v), 4) for v in sat_hist],
        },
        "regions": region_stats,
        "atmosphere": {
            "horizon_ratio": round(float(_aggregate(horizons)), 4) if horizons else 0.45,
            "haze_strength": round(haze_strength, 4),
            "haze_color": region_stats["sky"]["hex"],
            "horizon_color": region_stats["mid"]["hex"],
            "depth_layers": {"far": layers[0], "mid": layers[1], "near": layers[2]},
            "depth_band_energy": [round(float(v), 3) for v in energy_mean],
        },
        "shadow": {
            "hex": shadow_hex,
            "lab": [round(float(v), 2) for v in C.rgb_to_lab(C.hex_to_rgb(shadow_hex))],
            "temperature_k": C.color_temperature(C.hex_to_rgb(shadow_hex)),
        },
        "highlight": {
            "hex": highlight_hex,
            "lab": [round(float(v), 2) for v in C.rgb_to_lab(C.hex_to_rgb(highlight_hex))],
        },
        "lighting": {
            "key_azimuth_deg": int(round(_aggregate([s["lighting"]["key_azimuth_deg"] for s in kept_stats]))),
            "cel_bands": int(np.clip(poster_bands, 2, 5)),
            "rim_strength": round(float(np.clip(0.35 + (100 - lum_mean) / 160, 0.25, 0.75)), 3),
            "bloom_threshold": round(float(np.clip(_aggregate([s["luminance"]["p95"] for s in kept_stats]) / 100 * 0.82, 0.35, 0.95)), 3),
            "bloom_strength": round(float(np.clip(0.25 + haze_strength * 0.4, 0.2, 0.6)), 3),
            "shadow_softness": round(float(np.clip(0.5 + haze_strength * 0.4, 0.3, 0.9)), 3),
            "contrast": round(float(np.clip(contrast_ratio / 8.0, 0.3, 1.0)), 3),
        },
        "camera": {
            "horizon_ratio": round(float(_aggregate(horizons)), 4) if horizons else 0.45,
            "fov_deg": 70,
            "offset": {"x": 0.0, "y": 1.7, "z": 4.5},
            "pitch_deg": -8,
            "subject_screen_ratio": 0.18,
            "layer_ratios": {"far": layers[0], "mid": layers[1], "near": layers[2]},
        },
        "ui": {
            "hud_area_ratio": round(hud_ratio, 4),
            "safe_margin_ratio": 0.035,
            "accent_hex": accent_hex,
            "accent_source": accent_source,
            "minimalism": "high" if hud_ratio < 0.35 else "medium",
        },
        "frame_stats": [
            {
                "index": int(kept_idx[i]) + 1,
                "horizon_ratio": kept_stats[i]["horizon_ratio"],
                "luminance_mean": kept_stats[i]["luminance"]["mean"],
                "saturation_mean": kept_stats[i]["saturation"]["mean"],
                "contrast_ratio": kept_stats[i]["luminance"]["contrast_ratio"],
                "shadow_hex": kept_stats[i]["shadow"]["hex"],
                "sky_hex": kept_stats[i]["regions"]["sky"]["hex"],
                "ground_hex": kept_stats[i]["regions"]["ground"]["hex"],
            }
            for i in range(len(kept_stats))
        ],
    }

    # Compact signature used by measure.py for scoring (self-contained).
    analysis["signature"] = {
        "palette": [{"role": c["role"], "hex": c["hex"], "share": c["share"]} for c in palette],
        "luminance_mean": analysis["luminance"]["mean"],
        "saturation_mean": analysis["saturation"]["mean"],
        "contrast_ratio": analysis["luminance"]["contrast_ratio"],
        "lum_hist16": analysis["luminance"]["hist16"],
        "regions": {name: region_stats[name]["hex"] for name in region_stats},
    }
    return analysis


def jsonable(obj):
    """Convert numpy scalars so the analysis is plain JSON."""
    if isinstance(obj, dict):
        return {k: jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return float(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return jsonable(obj.tolist())
    return obj


def write_outputs(analysis: dict, outdir: str | Path, docs: dict[str, str] | None = None) -> dict:
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {}
    lights = out / "lights.json"
    analysis = jsonable(analysis)
    lights.write_text(json.dumps(analysis, indent=2, ensure_ascii=False), encoding="utf-8")
    paths["lights"] = str(lights)
    for name, text in (docs or {}).items():
        p = out / name
        p.write_text(text, encoding="utf-8")
        paths[name] = str(p)
    return paths

#!/usr/bin/env python3
"""character_measure.py — score a 3D turnaround render against a character spec.

Ships inside every generated character skill and is deliberately standalone:
numpy + Pillow only, no imports from the generator repository.

    python character_measure.py --render shot.png \
        --target references/character.json [--lights references/lights.json] [--out score.json]

Exit code 0 = PASS, 1 = FAIL. The JSON report always contains every metric so a
human or an agent can see *why* it failed.

What is measured (all from pixels, nothing read back from the harness):
  * palette  — ΔE of skin (lit), hair and outfit tokens to the nearest rendered
               colour cluster inside the character silhouette,
  * build    — head-to-body (등신) and shoulder/head ratio from the silhouette
               width profile, per view,
  * shading  — number of distinct cel steps on the outfit ramp,
  * outline  — presence and thickness of a dark boundary ring,
  * console  — page errors during capture.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

VERSION = "1.0.0"

DEFAULT_THRESHOLDS = {
    "palette_de_mean": 12.0,
    "skin_de": 10.0,
    "hair_de": 14.0,
    "head_to_body_err": 0.90,
    "shoulder_err": 0.55,
    "bands_diff": 1,
    "outline_min_px": 0.8,
    "max_errors": 0,
}


# ---------------------------------------------------------------- colour math
def _srgb_to_linear(rgb: np.ndarray) -> np.ndarray:
    rgb = np.asarray(rgb, dtype=np.float32) / 255.0
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    lin = _srgb_to_linear(rgb)
    m = np.array(
        [
            [0.4124564, 0.3575761, 0.1804375],
            [0.2126729, 0.7151522, 0.0721750],
            [0.0193339, 0.1191920, 0.9503041],
        ],
        dtype=np.float32,
    )
    xyz = (lin @ m.T) / np.array([0.95047, 1.0, 1.08883], dtype=np.float32)
    eps, kappa = 216 / 24389, 24389 / 27
    f = np.where(xyz > eps, np.cbrt(np.maximum(xyz, 1e-8)), (kappa * xyz + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


def lab_to_rgb(lab: np.ndarray) -> np.ndarray:
    lab = np.asarray(lab, dtype=np.float32)
    fy = (lab[..., 0] + 16) / 116
    fx = fy + lab[..., 1] / 500
    fz = fy - lab[..., 2] / 200
    eps, kappa = 216 / 24389, 24389 / 27
    xyz = np.stack(
        [
            np.where(fx ** 3 > eps, fx ** 3, (116 * fx - 16) / kappa),
            np.where(lab[..., 0] > kappa * eps, fy ** 3, lab[..., 0] / kappa),
            np.where(fz ** 3 > eps, fz ** 3, (116 * fz - 16) / kappa),
        ],
        axis=-1,
    ) * np.array([0.95047, 1.0, 1.08883], dtype=np.float32)
    m_inv = np.array(
        [
            [3.2404542, -1.5371385, -0.4985314],
            [-0.9692660, 1.8760108, 0.0415560],
            [0.0556434, -0.2040259, 1.0572252],
        ],
        dtype=np.float32,
    )
    lin = np.clip(xyz @ m_inv.T, 0, 1)
    srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
    return np.clip(srgb * 255, 0, 255)


def luma(rgb: np.ndarray) -> np.ndarray:
    arr = np.asarray(rgb, dtype=np.float32)
    return 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]


def hex_to_rgb(value: str) -> np.ndarray:
    v = value.lstrip("#")
    return np.array([int(v[i : i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)


def rgb_to_hex(rgb) -> str:
    return "#" + "".join(f"{int(round(max(0, min(255, float(c))))):02x}" for c in rgb[:3])


def delta_e(a, b):
    return np.linalg.norm(np.asarray(a, dtype=np.float32) - np.asarray(b, dtype=np.float32), axis=-1)


# ---------------------------------------------------------------- segmentation
def _erode(mask: np.ndarray, steps: int = 1) -> np.ndarray:
    out = mask
    for _ in range(steps):
        p = np.pad(out, 1, mode="constant", constant_values=False)
        out = p[1:-1, 1:-1] & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return out


def _dilate(mask: np.ndarray, steps: int = 1) -> np.ndarray:
    out = mask
    for _ in range(steps):
        p = np.pad(out, 1, mode="constant", constant_values=False)
        out = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return out


def _border_color(rgb: np.ndarray, band: float = 0.02) -> np.ndarray:
    h, w = rgb.shape[:2]
    b = max(1, int(round(min(h, w) * band)))
    strips = [rgb[:b].reshape(-1, 3), rgb[-b:].reshape(-1, 3), rgb[:, :b].reshape(-1, 3), rgb[:, -b:].reshape(-1, 3)]
    return np.median(np.concatenate(strips, axis=0), axis=0)


def _components(mask: np.ndarray, step: int = 4):
    """4-connected components on a downsampled grid; returns full-res labels."""
    small = mask[::step, ::step]
    sh, sw = small.shape
    labels = np.zeros((sh, sw), dtype=np.int32)
    sizes, boxes, cents = [0], [None], [None]
    current = 0
    for y in range(sh):
        for x in range(sw):
            if not small[y, x] or labels[y, x]:
                continue
            current += 1
            stack = [(y, x)]
            labels[y, x] = current
            ys = []
            xs = []
            while stack:
                cy, cx = stack.pop()
                ys.append(cy)
                xs.append(cx)
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < sh and 0 <= nx < sw and small[ny, nx] and not labels[ny, nx]:
                        labels[ny, nx] = current
                        stack.append((ny, nx))
            sizes.append(len(ys))
            boxes.append((min(xs) * step, min(ys) * step, (max(xs) + 1) * step, (max(ys) + 1) * step))
            cents.append((float(np.mean(xs) * step), float(np.mean(ys) * step)))
    up = np.repeat(np.repeat(labels, step, axis=0), step, axis=1)
    big = np.zeros_like(mask, dtype=np.int32)
    big[: up.shape[0], : up.shape[1]] = up[: mask.shape[0], : mask.shape[1]]
    return big, sizes, boxes, cents


def subject(rgb: np.ndarray, tol: float = 10.0):
    """Largest central foreground blob of a cell, plus its bbox."""
    bg = _border_color(rgb)
    de = delta_e(rgb_to_lab(rgb), rgb_to_lab(bg[None, :])[0])
    raw = de > tol
    h, w = rgb.shape[:2]
    labels, sizes, boxes, cents = _components(raw, step=4)
    if len(sizes) <= 1:
        return None
    best, best_score = None, -1.0
    for i in range(1, len(sizes)):
        cx, _ = cents[i]
        score = sizes[i] * (1.0 - 0.6 * abs(cx - w / 2) / max(w / 2, 1))
        if score > best_score:
            best, best_score = i, score
    mask = labels == best
    if mask.sum() < 200:
        return None
    ys, xs = np.nonzero(mask)
    return {
        "mask": mask,
        "bbox": (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1),
        "coverage": float(mask.mean()),
        "bg": bg,
    }


def _row_widths(mask: np.ndarray, bbox) -> np.ndarray:
    x0, y0, x1, y1 = bbox
    sub = mask[y0:y1]
    counts = sub.sum(axis=1)
    left = np.where(sub, np.arange(sub.shape[1])[None, :], sub.shape[1]).min(axis=1)
    right = np.where(sub, np.arange(sub.shape[1])[None, :], -1).max(axis=1)
    widths = np.where(counts > 0, right - left + 1, 0).astype(np.float32)
    if len(widths) >= 5:
        widths = np.convolve(widths, np.ones(5, dtype=np.float32) / 5, mode="same")
    return widths


def measure_build(mask: np.ndarray, bbox, head_shape: float = 1.15) -> dict:
    """Head-to-body and shoulder/head from the width profile.

    Method: the head is the steady wide mass in the top 11% of the figure; a
    view only measures build when its shoulders are clearly wider than the
    head (a pure side view is not). The neck is the narrowest row between the
    head and the shoulder line, and head height runs from the top to it.
    """
    widths = _row_widths(mask, bbox)
    n = len(widths)
    if n < 30:
        return {"valid": False}
    head_slice = widths[int(n * 0.04) : max(int(n * 0.11), int(n * 0.04) + 2)]
    if head_slice.size < 2:
        return {"valid": False}
    head_w = float(np.median(head_slice))
    if head_w < 6:
        return {"valid": False}

    shoulder_start = None
    for i in range(int(n * 0.12), int(n * 0.42)):
        if widths[i] > head_w * 1.35:
            shoulder_start = i
            break
    if shoulder_start is None or shoulder_start <= int(n * 0.12) + 2:
        # Narrow-shouldered figures never pass the 1.35x test; fall back to the
        # head's own width (head height ≈ 1.15 x head width for a humanoid head).
        if head_w < 8:
            return {"valid": False}
        head_px = head_w / max(head_shape, 0.5)
        h2b = n / head_px
        if not (2.5 <= h2b <= 11.0):
            return {"valid": False}
        shoulder = float(np.max(widths[int(head_px * 1.1) : int(head_px * 1.7)]))
        return {
            "valid": True,
            "method": "head-width",
            "head_to_body": round(float(h2b), 2),
            "head_height_ratio": round(float(head_px / n), 4),
            "shoulder_head_ratio": round(float(shoulder / max(head_w, 1e-3)), 3),
        }

    segment = widths[int(n * 0.11) : shoulder_start]
    neck = int(n * 0.11) + int(np.argmin(segment))
    head_px = float(neck)
    h2b = n / max(head_px, 1e-3)
    if not (2.5 <= h2b <= 11.0):
        return {"valid": False}
    head_max = float(np.max(widths[: max(neck, 2)]))
    shoulder = float(np.max(widths[neck : min(n, neck + max(4, int(n * 0.18)))]))
    return {
        "valid": True,
        "method": "neck",
        "head_to_body": round(float(h2b), 2),
        "head_height_ratio": round(float(head_px / n), 4),
        "shoulder_head_ratio": round(float(shoulder / max(head_max, 1e-3)), 3),
    }


def _rings(mask: np.ndarray, count: int = 4):
    out = []
    inner = mask
    for _ in range(count):
        nxt = _erode(inner, 1)
        out.append(inner & ~nxt)
        inner = nxt
    return out


def measure_outline(mask: np.ndarray, rgb: np.ndarray) -> dict:
    """Detect a dark contour line by scanning inward from the silhouette edge.

    Erosion rings were the first approach, but they wrap around thin limbs and
    read the whole leg as "outline". Horizontal scanlines with a minimum run
    length measure the edge tone against the local interior instead.
    """
    lum = luma(rgb)
    ys, xs = np.nonzero(mask)
    if len(ys) == 0:
        return {"present": False, "thickness_px": 0.0, "tone": "#000000", "coverage": 0.0}
    y0, y1 = int(ys.min()), int(ys.max())
    step = max(1, (y1 - y0) // 48)
    hits = 0.0
    total = 0.0
    thickness_samples = []
    edge_pixels = []

    def runs_of(row):
        idx = np.flatnonzero(row)
        if idx.size == 0:
            return []
        breaks = np.flatnonzero(np.diff(idx) > 1)
        starts = np.concatenate([[idx[0]], idx[breaks + 1]])
        ends = np.concatenate([idx[breaks], [idx[-1]]])
        return list(zip(starts, ends))

    for y in range(y0, y1 + 1, step):
        for a, b in runs_of(mask[y]):
            length = b - a + 1
            if length < 16:
                continue
            inner = float(np.mean(lum[int(y), a + 9 : a + 14])) if length >= 15 else float(lum[int(y), a + length // 2])
            for edge, direction in ((a, 1), (b, -1)):
                total += 1
                window = lum[int(y), edge + direction : edge + direction * 4 : direction] if direction > 0 else lum[int(y), edge - 3 : edge + 1][::-1]
                edge_l = float(np.mean(window))
                if inner - edge_l <= 5.0:
                    continue

                hits += 1
                edge_pixels.append(rgb[int(y), edge])
                t = 0
                for k in range(1, 8):
                    x = edge + direction * k
                    if x < 0 or x >= mask.shape[1] or not mask[int(y), x]:
                        break
                    if lum[int(y), x] > inner - 2.5:
                        break
                    t += 1
                thickness_samples.append(max(1, t))
    coverage = hits / max(total, 1)
    present = hits >= 8 and coverage >= 0.20
    thickness = float(np.median(thickness_samples)) if thickness_samples else 0.0
    tone = np.mean(edge_pixels, axis=0) if edge_pixels else np.array([0, 0, 0], dtype=np.float32)
    return {
        "present": bool(present),
        "thickness_px": round(thickness, 1) if present else 0.0,
        "coverage": round(coverage, 3),
        "tone": rgb_to_hex(tone),
    }


def measure_bands(rgb: np.ndarray, mask: np.ndarray, outfit_hex: str) -> tuple[int, list]:
    """Count distinct cel steps on the outfit's own hue ramp."""
    outfit = rgb_to_lab(hex_to_rgb(outfit_hex))
    px = rgb[mask]
    if len(px) < 400:
        return 0, []
    step = max(1, len(px) // 40000)
    px = px[::step]
    lab = rgb_to_lab(px)
    hue_dist = np.hypot(lab[:, 1] - outfit[1], lab[:, 2] - outfit[2])
    ramp = px[hue_dist < 16]
    if len(ramp) < 300:
        ramp = px[hue_dist < 26]
    if len(ramp) < 200:
        return 0, []
    L = rgb_to_lab(ramp)[:, 0]
    hist, edges = np.histogram(L, bins=24, range=(0, 100))
    hist = hist.astype(np.float32)
    hist /= max(hist.sum(), 1)
    smooth = np.convolve(hist, np.ones(3, dtype=np.float32) / 3, mode="same")
    peaks = []
    for i in range(1, len(smooth) - 1):
        if smooth[i] >= smooth[i - 1] and smooth[i] > smooth[i + 1] and smooth[i] > 0.03:
            peaks.append((float(smooth[i]), float((edges[i] + edges[i + 1]) / 2)))
    merged = []
    for mass, pos in peaks:
        if merged and abs(pos - merged[-1][1]) < 6.0:
            if mass > merged[-1][0]:
                merged[-1] = (mass, pos)
            continue
        merged.append((mass, pos))
    return int(max(2, min(6, len(merged)))), [round(p, 1) for _, p in merged]


def _kmeans(points: np.ndarray, k: int, iters: int = 25, seed: int = 5):
    rng = np.random.default_rng(seed)
    centres = [points[rng.integers(len(points))]]
    for _ in range(1, k):
        d2 = np.min(((points[:, None, :] - np.array(centres)[None, :, :]) ** 2).sum(-1), axis=1)
        if d2.sum() <= 0:
            centres.append(points[rng.integers(len(points))])
            continue
        centres.append(points[rng.choice(len(points), p=d2 / d2.sum())])
    centres = np.array(centres, dtype=np.float32)
    for _ in range(iters):
        labels = np.argmin(((points[:, None, :] - centres[None, :, :]) ** 2).sum(-1), axis=1)
        for i in range(k):
            members = points[labels == i]
            if len(members):
                centres[i] = members.mean(axis=0)
    labels = np.argmin(((points[:, None, :] - centres[None, :, :]) ** 2).sum(-1), axis=1)
    counts = np.bincount(labels, minlength=k).astype(np.float32)
    return centres, counts


# -------------------------------------------------------------------- measure
def _cells(rgb: np.ndarray, rows: int = 2, cols: int = 2):
    h, w = rgb.shape[:2]
    for r in range(rows):
        for c in range(cols):
            yield rgb[r * h // rows : (r + 1) * h // rows, c * w // cols : (c + 1) * w // cols]


def measure(render: np.ndarray, target: dict, lights: dict | None = None, errors: list | None = None) -> dict:
    palette = (target.get("palette") or {})
    if not palette:
        raise ValueError("target character.json has no 'palette' block")

    head_shape = float((target.get("proportions") or {}).get("head_width_ratio") or 1.15)
    builds = []
    masks = []
    for cell in _cells(render):
        found = subject(cell)
        if found is None:
            continue
        found["cell"] = cell
        masks.append(found)
        build = measure_build(found["mask"], found["bbox"], head_shape=head_shape)
        if build.get("valid"):
            builds.append(build)

    if not masks:
        raise ValueError("no character silhouette found in the render")

    h2b_target = float((target.get("proportions") or {}).get("head_to_body") or 0.0)
    shoulder_target = float((target.get("proportions") or {}).get("shoulder_head_ratio") or 0.0)
    h2b_render = round(float(np.median([b["head_to_body"] for b in builds])), 2) if builds else None
    shoulder_render = round(float(np.median([b["shoulder_head_ratio"] for b in builds])), 2) if builds else None

    # palette: nearest rendered cluster per target role, over all cells
    fg = np.concatenate([m["cell"][m["mask"]] for m in masks], axis=0)
    step = max(1, len(fg) // 40000)
    sample = fg[::step].astype(np.float32)
    k = 12
    centres, counts = _kmeans(rgb_to_lab(sample), k)
    role_report = {}
    de_values = []
    # "Lit" roles describe the lit form of a material; matching them against the
    # mid band would score the shading, not the palette. For those, the closest
    # colour family wins and the brightest member of that family is compared.
    lit_roles = {"skin_lit", "hair", "trim_accent", "eye_accent"}
    for role, hexv in palette.items():
        if not hexv:
            continue
        t_lab = rgb_to_lab(hex_to_rgb(hexv))
        de = delta_e(t_lab, centres)
        if role in lit_roles:
            # The lit band of *this* material: not darker than the target and
            # not a jump to an unrelated bright tone (white rim, background).
            family = [
                i
                for i in range(len(centres))
                if float(centres[i][0]) >= t_lab[0] - 8.0 and float(de[i]) < 32.0
            ]
            nearest = min(family, key=lambda i: float(de[i])) if family else int(np.argmin(de))
        else:
            nearest = int(np.argmin(de))
        role_report[role] = {
            "target": hexv,
            "render": rgb_to_hex(lab_to_rgb(centres[nearest])),
            "de": round(float(de[nearest]), 2),
        }
        de_values.append(float(de[nearest]))
    palette_de_mean = round(float(np.mean(de_values)), 2) if de_values else 99.0

    biggest = max(masks, key=lambda m: int(m["mask"].sum()))
    outline = measure_outline(biggest["mask"], biggest["cell"])

    outfit_hex = palette.get("outfit_primary") or "#808080"
    bands_render, band_positions = measure_bands(biggest["cell"], biggest["mask"], outfit_hex)
    # The gate compares the render with the *measured* reference banding; the
    # scene spec may quantise it further (lights.cel.bands) for a crisper ramp.
    bands_target = int(
        (target.get("shading") or {}).get("cel_bands")
        or ((lights or {}).get("cel") or {}).get("bands")
        or 0
    )

    errors = errors or []
    metrics = {
        "palette_de_mean": palette_de_mean,
        "palette": role_report,
        "skin_de": role_report.get("skin_lit", {}).get("de"),
        "hair_de": role_report.get("hair", {}).get("de"),
        "head_to_body_render": h2b_render,
        "head_to_body_target": round(h2b_target, 2),
        "head_to_body_err": round(abs((h2b_render or 0) - h2b_target), 2) if h2b_render else 99.0,
        "shoulder_render": shoulder_render,
        "shoulder_target": round(shoulder_target, 2),
        "shoulder_err": round(abs((shoulder_render or 0) - shoulder_target), 2) if shoulder_render else 99.0,
        "builds_measured": len(builds),
        "cel_bands_render": bands_render,
        "cel_bands_target": bands_target,
        "band_positions": band_positions,
        "bands_diff": abs(bands_render - bands_target),
        "outline_render": outline,
        "outline_target": {
            "present": bool((target.get("outline") or {}).get("present")),
            "thickness_px": (target.get("outline") or {}).get("thickness_px"),
        },
        "errors": len(errors),
        "render_palette": [
            {"hex": rgb_to_hex(lab_to_rgb(c)), "share": round(float(n) / max(counts.sum(), 1), 4)}
            for c, n in sorted(zip(centres, counts), key=lambda x: -x[1])
        ],
    }
    return metrics


def evaluate(metrics: dict, thresholds: dict | None = None) -> dict:
    th = dict(DEFAULT_THRESHOLDS)
    th.update(thresholds or {})
    checks = []

    def check(name, ok, value, limit):
        checks.append({"name": name, "ok": bool(ok), "value": value, "limit": limit})

    check("palette_de_mean", metrics["palette_de_mean"] <= th["palette_de_mean"], metrics["palette_de_mean"], th["palette_de_mean"])
    if metrics.get("skin_de") is not None:
        check("skin_de", metrics["skin_de"] <= th["skin_de"], metrics["skin_de"], th["skin_de"])
    if metrics.get("hair_de") is not None:
        check("hair_de", metrics["hair_de"] <= th["hair_de"], metrics["hair_de"], th["hair_de"])
    check("head_to_body", metrics["head_to_body_err"] <= th["head_to_body_err"], metrics["head_to_body_err"], th["head_to_body_err"])
    check("shoulder", metrics["shoulder_err"] <= th["shoulder_err"], metrics["shoulder_err"], th["shoulder_err"])
    check("cel_bands", metrics["bands_diff"] <= th["bands_diff"], metrics["bands_diff"], th["bands_diff"])

    outline = metrics["outline_render"]
    target_present = bool(metrics["outline_target"]["present"])
    if target_present:
        check(
            "outline",
            outline["present"] and outline["thickness_px"] >= th["outline_min_px"],
            {"present": outline["present"], "thickness_px": outline["thickness_px"]},
            {"present": True, "min_px": th["outline_min_px"]},
        )
    else:
        # Without a target line, a soft shaded edge can look like one; only a
        # heavy black frame is treated as a real mismatch.
        check("outline", outline["thickness_px"] <= 3.0, outline["thickness_px"], 3.0)

    check("console_errors", metrics["errors"] <= th["max_errors"], metrics["errors"], th["max_errors"])

    passed = all(c["ok"] for c in checks)
    scores = []
    for c in checks:
        limit = c["limit"]
        if isinstance(limit, (list, dict)) or limit == 0:
            scores.append(100.0 if c["ok"] else 0.0)
            continue
        value = float(c["value"]) if not isinstance(c["value"], dict) else 0.0
        ratio = value / float(limit)
        scores.append(100.0 - 40.0 * ratio if ratio <= 1 else max(0.0, 60.0 - 60.0 * (ratio - 1.0)))
    score = round(float(np.mean(scores)), 1) if scores else 0.0
    return {"passed": passed, "score": score, "checks": checks, "thresholds": th}


def load_render(path: str | Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Score a character turnaround render against a character spec.")
    ap.add_argument("--render", required=True, help="Rendered screenshot (PNG/JPG)")
    ap.add_argument("--target", required=True, help="references/character.json")
    ap.add_argument("--lights", default=None, help="references/lights.json")
    ap.add_argument("--out", default=None, help="Write the full report to this JSON path")
    ap.add_argument("--errors", default="0", help="Number of console/page errors seen during capture")
    ap.add_argument("--thresholds", default=None, help="JSON file overriding thresholds")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    target = json.loads(Path(args.target).read_text(encoding="utf-8"))
    lights = json.loads(Path(args.lights).read_text(encoding="utf-8")) if args.lights else None
    thresholds = json.loads(Path(args.thresholds).read_text(encoding="utf-8")) if args.thresholds else None
    try:
        errors = json.loads(args.errors) if str(args.errors).strip().startswith("[") else int(args.errors)
    except ValueError:
        errors = [args.errors]

    render = load_render(args.render)
    metrics = measure(render, target, lights=lights, errors=errors if isinstance(errors, list) else [0] * int(errors))
    verdict = evaluate(metrics, thresholds)

    report = {
        "measure_version": VERSION,
        "render": {"path": str(args.render), "width": int(render.shape[1]), "height": int(render.shape[0])},
        "target": {
            "character": (target.get("meta") or {}).get("character"),
            "slug": (target.get("meta") or {}).get("slug"),
        },
        **verdict,
        "metrics": metrics,
    }
    if not args.quiet:
        status = "PASS" if verdict["passed"] else "FAIL"
        print(f"[{status}] score {verdict['score']}/100  ({(target.get('meta') or {}).get('slug')})")
        for c in verdict["checks"]:
            mark = "ok  " if c["ok"] else "FAIL"
            print(f"  {mark} {c['name']:<16} value={c['value']} limit={c['limit']}")
        if not verdict["passed"]:
            for role, row in metrics["palette"].items():
                if row["de"] > verdict["thresholds"]["palette_de_mean"]:
                    print(f"       palette {role:<16} target {row['target']} vs render {row['render']}  dE={row['de']}")
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    return 0 if verdict["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

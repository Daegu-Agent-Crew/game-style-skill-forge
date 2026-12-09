#!/usr/bin/env python3
"""measure.py — score a render against a style target.

This file ships inside every generated skill and is deliberately standalone:
numpy + Pillow only, no imports from the generator repository.

    python measure.py --render shot.png --target references/lights.json [--out score.json]

Exit code 0 = PASS, 1 = FAIL. The JSON report always contains every metric so a
human or an agent can see *why* it failed.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

VERSION = "1.0.0"

REGION_BANDS = {"sky": (0.00, 0.20), "mid": (0.42, 0.60), "ground": (0.78, 1.00)}

DEFAULT_THRESHOLDS = {
    "palette_de_mean": 10.0,
    "palette_de_p90": 15.0,
    "region_de_max": 13.0,
    "accent_de": 18.0,
    "lum_diff": 8.0,
    "sat_diff": 0.07,
    "hist_l1": 0.50,
    "contrast_min_factor": 0.55,
    "contrast_max_factor": 1.85,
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


def rgb_to_hsv(rgb: np.ndarray) -> np.ndarray:
    arr = np.asarray(rgb, dtype=np.float32) / 255.0
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    mx, mn = arr.max(-1), arr.min(-1)
    d = mx - mn
    h = np.zeros_like(mx)
    mask = d > 1e-6
    idx = mask & (mx == r)
    h[idx] = ((g[idx] - b[idx]) / d[idx]) % 6
    idx = mask & (mx == g)
    h[idx] = (b[idx] - r[idx]) / d[idx] + 2
    idx = mask & (mx == b)
    h[idx] = (r[idx] - g[idx]) / d[idx] + 4
    return np.stack([h * 60.0, np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0.0), mx], axis=-1)


def luma(rgb: np.ndarray) -> np.ndarray:
    arr = np.asarray(rgb, dtype=np.float32)
    return 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]


def hex_to_rgb(value: str) -> np.ndarray:
    v = value.lstrip("#")
    return np.array([int(v[i : i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)


def rgb_to_hex(rgb) -> str:
    return "#" + "".join(f"{int(round(max(0, min(255, float(c))))):02x}" for c in rgb[:3])


def delta_e(a: np.ndarray, b: np.ndarray):
    """CIE76 (broadcast over the trailing colour axis)."""
    return np.linalg.norm(np.asarray(a, dtype=np.float32) - np.asarray(b, dtype=np.float32), axis=-1)


def relative_luminance(rgb: np.ndarray) -> float:
    lin = _srgb_to_linear(np.asarray(rgb, dtype=np.float32))
    return float(0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2])


# ------------------------------------------------------------------- measures
def _kmeans(points: np.ndarray, k: int, iters: int = 30, seed: int = 3):
    rng = np.random.default_rng(seed)
    centers = [points[rng.integers(len(points))]]
    for _ in range(1, k):
        d2 = np.min(((points[:, None, :] - np.array(centers)[None, :, :]) ** 2).sum(-1), axis=1)
        if d2.sum() <= 0:
            centers.append(points[rng.integers(len(points))])
            continue
        centers.append(points[rng.choice(len(points), p=d2 / d2.sum())])
    centers = np.array(centers, dtype=np.float32)
    labels = np.zeros(len(points), dtype=np.int32)
    for _ in range(iters):
        labels = np.argmin(((points[:, None, :] - centers[None, :, :]) ** 2).sum(-1), axis=1)
        for i in range(k):
            members = points[labels == i]
            if len(members):
                centers[i] = members.mean(axis=0)
    counts = np.bincount(labels, minlength=k).astype(np.float32)
    return centers, counts


def region_means(rgb: np.ndarray) -> dict:
    h = rgb.shape[0]
    out = {}
    for name, (a, b) in REGION_BANDS.items():
        band = rgb[int(a * h) : max(int(b * h), int(a * h) + 1)].reshape(-1, 3)
        out[name] = rgb_to_hex(band.mean(axis=0))
    return out


def measure(render: np.ndarray, target: dict, errors: list | None = None) -> dict:
    sig = target.get("signature") or {}
    if not sig:
        raise ValueError("target lights.json has no 'signature' block — re-run the extractor")

    flat = render.reshape(-1, 3)
    step = max(1, len(flat) // 50000)
    sample = flat[::step].astype(np.float32)
    lab_px = rgb_to_lab(sample)
    k = int(np.clip(len(sig.get("palette", [])) or 6, 4, 7))
    centers, counts = _kmeans(lab_px, k)
    shares = counts / max(counts.sum(), 1)

    palette_report = []
    weighted_de = 0.0
    weight_sum = 0.0
    accent_target = None
    for entry in sig.get("palette", []):
        if entry.get("role") == "accent":
            accent_target = entry["hex"]
            continue
        t_lab = rgb_to_lab(hex_to_rgb(entry["hex"]))
        de = delta_e(t_lab, centers)
        nearest = int(np.argmin(de))
        share = float(entry.get("share", 1 / max(len(sig["palette"]), 1)))
        weighted_de += float(de[nearest]) * share
        weight_sum += share
        palette_report.append(
            {
                "role": entry.get("role", "tone"),
                "target": entry["hex"],
                "nearest_render": rgb_to_hex(lab_to_rgb(centers[nearest])),
                "de": round(float(de[nearest]), 2),
                "share": round(share, 4),
            }
        )
    palette_de_mean = weighted_de / max(weight_sum, 1e-6)
    de_values = sorted(p["de"] for p in palette_report)
    palette_de_p90 = float(np.percentile(de_values, 90)) if de_values else 0.0

    # HUD accent: the accent colour lives in <1% of pixels, so cluster matching
    # can never see it. Sample the HUD boxes for saturated marks instead.
    accent_de = None
    accent_found = None
    h, w = render.shape[:2]
    hud_pixels = []
    s_thresh, v_thresh = 0.42, 0.30
    if accent_target:
        t_hsv = rgb_to_hsv(hex_to_rgb(accent_target))
        s_thresh = min(0.42, max(0.15, float(t_hsv[1]) * 0.72))
        v_thresh = min(0.30, max(0.15, float(t_hsv[2]) * 0.72))
    for x0, y0, x1, y1 in ((0.0, 0.0, 0.26, 0.20), (0.40, 0.84, 0.60, 1.0)):
        crop = render[int(y0 * h) : int(y1 * h), int(x0 * w) : int(x1 * w)].reshape(-1, 3)
        hsv = rgb_to_hsv(crop)
        mask = (hsv[:, 1] > s_thresh) & (hsv[:, 2] > v_thresh)
        if mask.any():
            hud_pixels.append(crop[mask])
    if accent_target:
        if hud_pixels:
            px = np.concatenate(hud_pixels, axis=0)
            # the body of the marks: upper half of the saturated pixels
            sat = rgb_to_hsv(px)[:, 1]
            core = px[sat >= np.percentile(sat, 55)]
            accent_found = rgb_to_hex(core.mean(axis=0))
            accent_de = round(delta_e(rgb_to_lab(hex_to_rgb(accent_target)), rgb_to_lab(hex_to_rgb(accent_found))), 2)
        else:
            accent_de = 99.0

    regions = region_means(render)
    region_de = {}
    for name, hexv in (sig.get("regions") or {}).items():
        d = delta_e(rgb_to_lab(hex_to_rgb(hexv)), rgb_to_lab(hex_to_rgb(regions[name])))
        region_de[name] = round(float(d), 2)
    region_de_max = max(region_de.values()) if region_de else 0.0

    L = rgb_to_lab(flat[::step].astype(np.float32))[:, 0]
    lum_mean = float(L.mean())
    hist, _ = np.histogram(L, bins=16, range=(0, 100))
    hist = hist / max(hist.sum(), 1)
    target_hist = np.array(sig.get("lum_hist16") or [1 / 16] * 16, dtype=np.float32)
    hist_l1 = float(np.abs(hist - target_hist[:16]).sum())

    sat_mean = float(rgb_to_hsv(flat[::step].astype(np.float32))[:, 1].mean())

    lum_px = luma(flat[::step].astype(np.float32))
    hi_rgb = flat[::step][L >= np.percentile(L, 95)].mean(axis=0)
    lo_rgb = flat[::step][L <= np.percentile(L, 5)].mean(axis=0)
    contrast = (relative_luminance(hi_rgb) + 0.05) / (relative_luminance(lo_rgb) + 0.05)

    errors = errors or []
    metrics = {
        "palette_de_mean": round(palette_de_mean, 2),
        "accent_target": accent_target,
        "accent_render": accent_found,
        "accent_de": accent_de,
        "palette_de_p90": round(palette_de_p90, 2),
        "region_de": region_de,
        "region_de_max": round(region_de_max, 2),
        "luminance_mean": round(lum_mean, 2),
        "luminance_target": round(float(sig.get("luminance_mean", 0)), 2),
        "luminance_diff": round(abs(lum_mean - float(sig.get("luminance_mean", lum_mean))), 2),
        "saturation_mean": round(sat_mean, 4),
        "saturation_target": round(float(sig.get("saturation_mean", 0)), 4),
        "saturation_diff": round(abs(sat_mean - float(sig.get("saturation_mean", sat_mean))), 4),
        "hist_l1": round(hist_l1, 4),
        "contrast_ratio": round(float(contrast), 2),
        "contrast_target": round(float(sig.get("contrast_ratio", contrast)), 2),
        "errors": len(errors),
        "render_palette": [
            {"hex": rgb_to_hex(lab_to_rgb(c)), "share": round(float(s), 4)}
            for c, s in sorted(zip(centers, shares), key=lambda x: -x[1])
        ],
        "render_regions": regions,
        "palette_detail": palette_report,
    }
    return metrics


def evaluate(metrics: dict, thresholds: dict | None = None) -> dict:
    th = dict(DEFAULT_THRESHOLDS)
    th.update(thresholds or {})
    checks = []

    def check(name, ok, value, limit):
        checks.append({"name": name, "ok": bool(ok), "value": value, "limit": limit})

    check("palette_de_mean", metrics["palette_de_mean"] <= th["palette_de_mean"], metrics["palette_de_mean"], th["palette_de_mean"])
    check("palette_de_p90", metrics["palette_de_p90"] <= th["palette_de_p90"], metrics["palette_de_p90"], th["palette_de_p90"])
    check("region_de_max", metrics["region_de_max"] <= th["region_de_max"], metrics["region_de_max"], th["region_de_max"])
    if metrics.get("accent_target"):
        accent_ok = metrics.get("accent_de") is not None and metrics["accent_de"] <= th["accent_de"]
        check("accent_de", accent_ok, metrics.get("accent_de"), th["accent_de"])
    check("luminance_diff", metrics["luminance_diff"] <= th["lum_diff"], metrics["luminance_diff"], th["lum_diff"])
    check("saturation_diff", metrics["saturation_diff"] <= th["sat_diff"], metrics["saturation_diff"], th["sat_diff"])
    check("hist_l1", metrics["hist_l1"] <= th["hist_l1"], metrics["hist_l1"], th["hist_l1"])

    target_contrast = max(metrics["contrast_target"], 1e-6)
    ratio = metrics["contrast_ratio"] / target_contrast
    check(
        "contrast_ratio",
        th["contrast_min_factor"] <= ratio <= th["contrast_max_factor"],
        round(ratio, 3),
        [th["contrast_min_factor"], th["contrast_max_factor"]],
    )
    check("console_errors", metrics["errors"] <= th["max_errors"], metrics["errors"], th["max_errors"])

    passed = all(c["ok"] for c in checks)
    # 0-100 score: 100 = exact match, 60 = right at the tolerance edge,
    # below 60 = outside tolerance (and dropping fast).
    scores = []
    for c in checks:
        if isinstance(c["limit"], list) or c["limit"] == 0:
            scores.append(100.0 if c["ok"] else 0.0)
            continue
        ratio = float(c["value"]) / float(c["limit"])
        if ratio <= 1:
            scores.append(100.0 - 40.0 * ratio)
        else:
            scores.append(max(0.0, 60.0 - 60.0 * (ratio - 1.0)))
    score = round(float(np.mean(scores)), 1) if scores else 0.0
    return {"passed": passed, "score": score, "checks": checks, "thresholds": th}


def load_render(path: str | Path) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    return np.asarray(im, dtype=np.float32)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Score a render against a lights.json style target.")
    ap.add_argument("--render", required=True, help="Rendered screenshot (PNG/JPG)")
    ap.add_argument("--target", required=True, help="Path to references/lights.json")
    ap.add_argument("--out", default=None, help="Write the full report to this JSON path")
    ap.add_argument("--errors", default="0", help="Number of console/page errors seen during capture")
    ap.add_argument("--thresholds", default=None, help="JSON file overriding thresholds")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    target = json.loads(Path(args.target).read_text(encoding="utf-8"))
    thresholds = json.loads(Path(args.thresholds).read_text(encoding="utf-8")) if args.thresholds else None
    try:
        errors = json.loads(args.errors) if str(args.errors).strip().startswith("[") else int(args.errors)
    except ValueError:
        errors = [args.errors]

    render = load_render(args.render)
    metrics = measure(render, target, errors=errors if isinstance(errors, list) else [0] * int(errors))
    verdict = evaluate(metrics, thresholds)
    report = {
        "measure_version": VERSION,
        "render": {"path": str(args.render), "width": int(render.shape[1]), "height": int(render.shape[0])},
        "target": {"game": target.get("meta", {}).get("game"), "slug": target.get("meta", {}).get("slug")},
        **verdict,
        "metrics": metrics,
    }

    if not args.quiet:
        status = "PASS" if verdict["passed"] else "FAIL"
        print(f"[{status}] score {verdict['score']}/100  ({report['target']['slug']})")
        for c in verdict["checks"]:
            mark = "ok  " if c["ok"] else "FAIL"
            print(f"  {mark} {c['name']:<16} value={c['value']} limit={c['limit']}")
        if not verdict["passed"]:
            failing = [p for p in metrics["palette_detail"] if p["de"] > verdict["thresholds"]["palette_de_mean"]]
            for p in failing[:6]:
                print(f"       palette {p['role']:<9} target {p['target']} vs render {p['nearest_render']}  dE={p['de']}")
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    return 0 if verdict["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

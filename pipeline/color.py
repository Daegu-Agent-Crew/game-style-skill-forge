"""Colour math shared by the extractor and the verifier (numpy based)."""
from __future__ import annotations

import numpy as np

_WHITE = np.array([0.95047, 1.0, 1.08883], dtype=np.float32)


def srgb_to_linear(rgb: np.ndarray) -> np.ndarray:
    rgb = np.asarray(rgb, dtype=np.float32) / 255.0
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(lin: np.ndarray) -> np.ndarray:
    lin = np.clip(np.asarray(lin, dtype=np.float32), 0.0, 1.0)
    out = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
    return np.clip(out * 255.0, 0, 255)


def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """sRGB (0-255) -> CIELAB (D65). Works on (..., 3) arrays."""
    lin = srgb_to_linear(rgb)
    m = np.array(
        [
            [0.4124564, 0.3575761, 0.1804375],
            [0.2126729, 0.7151522, 0.0721750],
            [0.0193339, 0.1191920, 0.9503041],
        ],
        dtype=np.float32,
    )
    xyz = lin @ m.T
    xyz = xyz / _WHITE
    eps = 216 / 24389
    kappa = 24389 / 27
    f = np.where(xyz > eps, np.cbrt(np.maximum(xyz, 1e-8)), (kappa * xyz + 16) / 116)
    lab = np.empty_like(xyz)
    lab[..., 0] = 116 * f[..., 1] - 16
    lab[..., 1] = 500 * (f[..., 0] - f[..., 1])
    lab[..., 2] = 200 * (f[..., 1] - f[..., 2])
    return lab


def lab_to_rgb(lab: np.ndarray) -> np.ndarray:
    lab = np.asarray(lab, dtype=np.float32)
    fy = (lab[..., 0] + 16) / 116
    fx = fy + lab[..., 1] / 500
    fz = fy - lab[..., 2] / 200
    eps = 216 / 24389
    kappa = 24389 / 27
    xyz = np.stack(
        [
            np.where(fx ** 3 > eps, fx ** 3, (116 * fx - 16) / kappa),
            np.where(lab[..., 0] > kappa * eps, fy ** 3, lab[..., 0] / kappa),
            np.where(fz ** 3 > eps, fz ** 3, (116 * fz - 16) / kappa),
        ],
        axis=-1,
    )
    xyz = xyz * _WHITE
    m_inv = np.array(
        [
            [3.2404542, -1.5371385, -0.4985314],
            [-0.9692660, 1.8760108, 0.0415560],
            [0.0556434, -0.2040259, 1.0572252],
        ],
        dtype=np.float32,
    )
    lin = xyz @ m_inv.T
    return linear_to_srgb(lin)


def delta_e(lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
    """CIE76 colour difference (good enough, monotonic with perception)."""
    return np.linalg.norm(np.asarray(lab1, dtype=np.float32) - np.asarray(lab2, dtype=np.float32), axis=-1)


def rgb_to_hex(rgb) -> str:
    r, g, b = (int(round(max(0, min(255, float(c))))) for c in rgb[:3])
    return f"#{r:02x}{g:02x}{b:02x}"


def hex_to_rgb(value: str) -> np.ndarray:
    v = value.lstrip("#")
    return np.array([int(v[i : i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)


def rgb_to_hsv(rgb: np.ndarray) -> np.ndarray:
    """(..., 3) sRGB 0-255 -> (..., 3) H in degrees, S/V in 0-1."""
    arr = np.asarray(rgb, dtype=np.float32) / 255.0
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    mx = arr.max(-1)
    mn = arr.min(-1)
    d = mx - mn
    h = np.zeros_like(mx)
    mask = d > 1e-6
    # hue
    idx = mask & (mx == r)
    h[idx] = ((g[idx] - b[idx]) / d[idx]) % 6
    idx = mask & (mx == g)
    h[idx] = (b[idx] - r[idx]) / d[idx] + 2
    idx = mask & (mx == b)
    h[idx] = (r[idx] - g[idx]) / d[idx] + 4
    h = h * 60.0
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0.0)
    return np.stack([h, s, mx], axis=-1)


def relative_luminance(rgb: np.ndarray) -> np.ndarray:
    lin = srgb_to_linear(rgb)
    return 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]


def luma(rgb: np.ndarray) -> np.ndarray:
    arr = np.asarray(rgb, dtype=np.float32)
    return 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]


def contrast_ratio(lum_a: float, lum_b: float) -> float:
    hi, lo = max(lum_a, lum_b), min(lum_a, lum_b)
    return (hi + 0.05) / (lo + 0.05)


def color_temperature(hex_rgb) -> int:
    """Rough correlated colour temperature (Kelvin) from R/B ratio.

    Not a black-body fit; only used to describe a tint as warm/cool.
    """
    r, g, b = (float(c) for c in hex_rgb[:3])
    if b <= 1:
        return 8000
    ratio = (r + 1) / (b + 1)
    # 0.6 (very blue) .. 1.0 (neutral) .. 1.6 (warm)
    kelvin = 6600 / max(ratio, 0.2) ** 1.6
    return int(max(1500, min(12000, kelvin)))

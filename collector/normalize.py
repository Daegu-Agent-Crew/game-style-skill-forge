"""Frame normalization helpers.

Golden Reference frames are only ever stored under ``.cache/<slug>/`` (git-ignored).
They are analysis input, never build output.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from PIL import Image, ImageOps

TARGET_SIZE = (1280, 720)
TARGET_ASPECT = TARGET_SIZE[0] / TARGET_SIZE[1]


def open_image(data: bytes | str | Path) -> Image.Image:
    """Open image bytes or a path as RGB."""
    if isinstance(data, (bytes, bytearray)):
        import io

        im = Image.open(io.BytesIO(data))
    else:
        im = Image.open(str(data))
    im.load()
    return ImageOps.exif_transpose(im).convert("RGB")


def crop_to_aspect(im: Image.Image, aspect: float = TARGET_ASPECT) -> Image.Image:
    """Center-crop to the requested aspect ratio without distorting pixels."""
    w, h = im.size
    if w <= 0 or h <= 0:
        raise ValueError("empty image")
    current = w / h
    if abs(current - aspect) < 1e-3:
        return im
    if current > aspect:  # too wide -> trim sides
        new_w = int(round(h * aspect))
        left = (w - new_w) // 2
        return im.crop((left, 0, left + new_w, h))
    new_h = int(round(w / aspect))  # too tall -> trim top/bottom
    top = (h - new_h) // 2
    return im.crop((0, top, w, top + new_h))


def normalize(im: Image.Image, size: tuple[int, int] = TARGET_SIZE) -> Image.Image:
    """Crop to 16:9 and resize to the analysis size (Lanczos)."""
    im = crop_to_aspect(im)
    if im.size != size:
        im = im.resize(size, Image.LANCZOS)
    return im.convert("RGB")


def dhash(im: Image.Image, hash_size: int = 8) -> int:
    """Difference hash, used only to drop near-duplicate frames."""
    import numpy as np

    small = im.convert("L").resize((hash_size + 1, hash_size), Image.LANCZOS)
    pixels = np.asarray(small, dtype=np.int32)
    value = 0
    bit = 0
    for row in range(hash_size):
        for col in range(hash_size):
            value |= int(pixels[row, col] > pixels[row, col + 1]) << bit
            bit += 1
    return value


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

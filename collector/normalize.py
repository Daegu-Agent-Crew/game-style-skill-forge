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

# Character references are portraits: a full figure is far taller than 16:9, so
# they are letterboxed (never cropped) onto a 3:4 canvas instead.
CHARACTER_SIZE = (720, 960)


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


def flatten_alpha(im: Image.Image, background=(255, 255, 255)) -> Image.Image:
    """Composite transparency onto a light field (wiki PNGs carry alpha)."""
    if im.mode in ("RGBA", "LA", "P"):
        rgba = im.convert("RGBA")
        backing = Image.new("RGB", rgba.size, background)
        backing.paste(rgba, mask=rgba.split()[-1])
        return backing
    return im.convert("RGB")


def normalize_character(im: Image.Image, size: tuple[int, int] = CHARACTER_SIZE) -> Image.Image:
    """Fit a character reference inside ``size`` without cropping it.

    Cropping a portrait to 16:9 would cut the head or the feet, which are the
    two things head-to-body measurement needs. The padding colour is the
    image's own border median so the silhouette stays continuous.
    """
    import numpy as np

    im = flatten_alpha(im)
    w, h = im.size
    if w <= 0 or h <= 0:
        raise ValueError("empty image")
    scale = min(size[0] / w, size[1] / h)
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    resized = im if (new_w, new_h) == (w, h) else im.resize((new_w, new_h), Image.LANCZOS)

    arr = np.asarray(resized)
    band = max(1, min(new_w, new_h) // 50)
    border = np.concatenate(
        [
            arr[:band].reshape(-1, 3),
            arr[-band:].reshape(-1, 3),
            arr[:, :band].reshape(-1, 3),
            arr[:, -band:].reshape(-1, 3),
        ],
        axis=0,
    )
    fill = tuple(int(round(v)) for v in np.median(border, axis=0))
    canvas = Image.new("RGB", size, fill)
    canvas.paste(resized, ((size[0] - new_w) // 2, (size[1] - new_h) // 2))
    return canvas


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

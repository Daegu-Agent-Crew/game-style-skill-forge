from PIL import Image

from collector import normalize as norm


def test_crop_to_aspect_trims_width():
    im = Image.new("RGB", (1000, 500), "white")
    out = norm.crop_to_aspect(im, 16 / 9)
    assert out.height == 500
    assert abs(out.width / out.height - 16 / 9) < 0.01


def test_crop_to_aspect_trims_height():
    im = Image.new("RGB", (900, 900), "white")
    out = norm.crop_to_aspect(im, 16 / 9)
    assert out.width == 900
    assert abs(out.width / out.height - 16 / 9) < 0.01


def test_normalize_size_and_mode():
    im = Image.new("RGB", (640, 480), "red")
    out = norm.normalize(im)
    assert out.size == (1280, 720)
    assert out.mode == "RGB"


def test_dhash_identical_and_different():
    import numpy as np

    rng = np.random.default_rng(3)
    arr = (rng.random((64, 64, 3)) * 255).astype("uint8")
    a = Image.fromarray(arr, "RGB")
    b = Image.fromarray(arr.copy(), "RGB")
    assert norm.hamming(norm.dhash(a), norm.dhash(b)) == 0
    other = (rng.random((64, 64, 3)) * 255).astype("uint8")
    assert norm.hamming(norm.dhash(a), norm.dhash(Image.fromarray(other, "RGB"))) > 0


def test_open_image_from_bytes(tmp_path):
    p = tmp_path / "x.png"
    Image.new("RGB", (40, 30), "blue").save(p)
    im = norm.open_image(p.read_bytes())
    assert im.size == (40, 30)
    assert norm.sha256_bytes(p.read_bytes()) == norm.sha256_file(p)

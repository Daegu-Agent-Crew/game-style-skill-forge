import numpy as np
import pytest

from pipeline import color as C


def test_lab_roundtrip():
    rgb = np.array([[12, 200, 90], [255, 255, 255], [0, 0, 0]], dtype=np.float32)
    back = C.lab_to_rgb(C.rgb_to_lab(rgb))
    assert np.allclose(back, rgb, atol=1.0)


def test_hex_helpers():
    assert C.rgb_to_hex(C.hex_to_rgb("#aabbcc")) == "#aabbcc"
    assert C.rgb_to_hex([255, 0, 0]) == "#ff0000"


def test_delta_e_is_zero_for_same_colour():
    lab = C.rgb_to_lab(np.array([[120, 140, 90]], dtype=np.float32))
    assert float(C.delta_e(lab[0], lab[0])) == pytest.approx(0.0)


def test_delta_e_grows_with_difference():
    a = C.rgb_to_lab(np.array([[120, 140, 90]], dtype=np.float32))[0]
    close = C.rgb_to_lab(np.array([[125, 143, 92]], dtype=np.float32))[0]
    far = C.rgb_to_lab(np.array([[10, 10, 200]], dtype=np.float32))[0]
    assert float(C.delta_e(a, close)) < float(C.delta_e(a, far))


def test_hsv_and_temperature():
    hsv = C.rgb_to_hsv(np.array([[255, 0, 0]], dtype=np.float32))[0]
    assert hsv[0] == pytest.approx(0.0, abs=1e-3)
    assert hsv[1] == pytest.approx(1.0)
    cool = C.color_temperature([100, 120, 160])
    warm = C.color_temperature([200, 150, 90])
    assert cool > warm


def test_contrast_ratio_bounds():
    assert C.contrast_ratio(1.0, 0.0) == pytest.approx(21.0)
    assert C.contrast_ratio(0.5, 0.5) == pytest.approx(1.0)

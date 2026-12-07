import numpy as np
from PIL import Image, ImageDraw

from collector import select


def _landscape() -> np.ndarray:
    im = Image.new("RGB", (640, 360), (170, 205, 210))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 180, 640, 360], fill=(120, 160, 80))
    for x in range(0, 640, 6):
        d.line([(x, 360), (x + 2, 300)], fill=(140, 180, 90))
    return np.asarray(im, dtype=np.float32)


def _flat_card() -> np.ndarray:
    im = Image.new("RGB", (640, 360), (250, 250, 248))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 640, 120], fill=(20, 20, 20))
    return np.asarray(im, dtype=np.float32)


def test_landscape_beats_title_card():
    land = select.score_frame(_landscape())
    card = select.score_frame(_flat_card())
    assert land["score"] > card["score"]
    assert card["flat_bright_fraction"] > 0


def test_sky_and_detail_detected():
    stats = select.score_frame(_landscape())
    assert stats["sky_fraction"] > 0.2
    assert stats["detail_balance"] > 0


def test_night_frame_is_penalised():
    night = np.full((360, 640, 3), 30, dtype=np.float32)
    day = _landscape()
    assert select.score_frame(night)["score"] < select.score_frame(day)["score"]

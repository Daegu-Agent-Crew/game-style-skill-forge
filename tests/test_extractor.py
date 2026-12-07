import json
from pathlib import Path

import numpy as np

from extractor.analyze import analyze, jsonable, write_outputs
from extractor.docs import build_docs


def test_analysis_shape(analysis):
    assert analysis["meta"]["frames_total"] == 6
    assert 5 <= len(analysis["palette"]) <= 8
    roles = [c["role"] for c in analysis["palette"]]
    assert "sky" in roles and "foliage" in roles and "shadow" in roles
    assert len(set(roles)) == len(roles)
    for entry in analysis["palette"]:
        assert entry["hex"].startswith("#") and len(entry["hex"]) == 7


def test_numbers_are_in_range(analysis):
    lum = analysis["luminance"]
    assert 0 < lum["mean"] < 100
    assert lum["p05"] <= lum["p50"] <= lum["p95"]
    assert 0 <= analysis["saturation"]["mean"] <= 1
    assert 1.0 <= lum["contrast_ratio"] <= 21.0
    assert len(lum["hist16"]) == 16
    assert abs(sum(lum["hist16"]) - 1.0) < 0.01


def test_regions_present(analysis):
    for name in ("sky", "mid", "ground"):
        assert analysis["regions"][name]["hex"].startswith("#")
    assert len(analysis["signature"]["palette"]) == len(analysis["palette"])


def test_docs_contain_measured_values(analysis):
    docs = build_docs(analysis)
    assert set(docs) == {"look.md", "camera.md", "ui.md"}
    sky_hex = next(c["hex"] for c in analysis["palette"] if c["role"] == "sky")
    assert sky_hex in docs["look.md"]
    assert f"{analysis['camera']['fov_deg']}" in docs["camera.md"]
    assert analysis["ui"]["accent_hex"] in docs["ui.md"]


def test_write_outputs_creates_files(analysis, tmp_path):
    paths = write_outputs(analysis, tmp_path, build_docs(analysis))
    for name in ("lights", "look.md", "camera.md", "ui.md"):
        assert Path(paths[name]).exists()
    reloaded = json.loads(Path(paths["lights"]).read_text())
    assert reloaded["signature"]["palette"]


def test_jsonable_handles_numpy():
    assert jsonable({"a": np.int64(3), "b": np.float32(1.5), "c": [np.bool_(True)]}) == {
        "a": 3,
        "b": 1.5,
        "c": [True],
    }

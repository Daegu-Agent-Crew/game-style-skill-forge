import importlib.util
import json
from pathlib import Path

import numpy as np
from PIL import Image

from synthesizer.synthesize import synthesize

REPO = Path(__file__).resolve().parents[1]


def _measure_module():
    path = REPO / "templates" / "skill-4tier" / "scripts" / "measure.py"
    spec = importlib.util.spec_from_file_location("measure_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_identical_render_passes(analysis, synthetic_dir, tmp_path):
    skill = tmp_path / "skill"
    synthesize(analysis, skill)
    lights = json.loads((skill / "references" / "lights.json").read_text())
    m = _measure_module()

    frame = np.asarray(Image.open(sorted(synthetic_dir.glob("*.png"))[0]).convert("RGB"), dtype=np.float32)
    metrics = m.measure(frame, lights, errors=[])
    verdict = m.evaluate(metrics)
    assert verdict["passed"], verdict["checks"]


def test_grey_render_fails(analysis, tmp_path):
    skill = tmp_path / "skill"
    synthesize(analysis, skill)
    lights = json.loads((skill / "references" / "lights.json").read_text())
    m = _measure_module()

    grey = np.full((720, 1280, 3), 128, dtype=np.float32)
    metrics = m.measure(grey, lights, errors=[])
    verdict = m.evaluate(metrics)
    assert not verdict["passed"]
    failing = {c["name"] for c in verdict["checks"] if not c["ok"]}
    assert "palette_de_mean" in failing


def test_console_errors_fail_the_gate(analysis, synthetic_dir, tmp_path):
    skill = tmp_path / "skill"
    synthesize(analysis, skill)
    lights = json.loads((skill / "references" / "lights.json").read_text())
    m = _measure_module()
    frame = np.asarray(Image.open(sorted(synthetic_dir.glob("*.png"))[0]).convert("RGB"), dtype=np.float32)
    metrics = m.measure(frame, lights, errors=["Uncaught TypeError: x"])
    verdict = m.evaluate(metrics)
    assert not verdict["passed"]
    assert any(c["name"] == "console_errors" and not c["ok"] for c in verdict["checks"])


def test_thresholds_can_be_relaxed(analysis, tmp_path):
    skill = tmp_path / "skill"
    synthesize(analysis, skill)
    lights = json.loads((skill / "references" / "lights.json").read_text())
    m = _measure_module()
    grey = np.full((720, 1280, 3), 128, dtype=np.float32)
    metrics = m.measure(grey, lights, errors=[])
    loose = {k: 999 for k in m.DEFAULT_THRESHOLDS if k not in ("max_errors", "contrast_min_factor", "contrast_max_factor")}
    loose.update({"contrast_min_factor": 0.0, "contrast_max_factor": 999.0})
    assert m.evaluate(metrics, loose)["passed"]

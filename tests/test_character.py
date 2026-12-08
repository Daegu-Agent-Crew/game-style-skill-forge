"""Character mode: synthesis of a character skill from offline frames.

Covers the three new stages — character collection/selection, quantitative
decomposition (proportions, outline, palette, shading, rim) and the 4-tier
package with its WebGL2 harness — plus the measurement gate.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from collector import synthetic_character
from collector.character_select import is_measurable, score_character_frame
from collector.normalize import normalize_character, open_image
from extractor.character_decomposer import analyze_character, analyze_frame, build_lights
from synthesizer.synthesize_character import synthesize_character

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def character_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("synthetic-character")
    synthetic_character.generate(count=6, outdir=out)
    return out


@pytest.fixture(scope="module")
def character_frames(character_dir):
    frames = []
    for path in sorted(character_dir.glob("*.png")):
        if path.stem.endswith("-norm"):
            continue
        frames.append(normalize_character(open_image(path)))
    return frames


@pytest.fixture(scope="module")
def character_analysis(character_dir, tmp_path_factory):
    frames = sorted(character_dir.glob("*.png"))
    manifest = {
        "game": "Test Game",
        "character": "Test Hero",
        "frames": [
            {"file": f"frames/{p.name}", "provider": "synthetic", "caption": p.name,
             "original": {"width": 720, "height": 960}}
            for p in frames
        ],
    }
    bodies = [analyze_frame(np.asarray(f, dtype=np.float32)) for f in
              (normalize_character(open_image(p)) for p in frames)]
    bodies = [b for b in bodies if b]
    assert bodies, "synthetic figures must be measurable"
    body = analyze_character(
        [character_dir / p.name for p in frames], "Test Game", "Test Hero", "test-character", manifest
    )
    body["doc"] = None
    return body


def _lab(hexv):
    from pipeline import color as C

    return C.rgb_to_lab(C.hex_to_rgb(hexv))


def _de(a, b):
    return float(np.linalg.norm(_lab(a) - _lab(b)))


# ------------------------------------------------------------- selection
def test_synthetic_figure_is_measurable(character_frames):
    rgb = np.asarray(character_frames[0], dtype=np.float32)
    quality = score_character_frame(rgb)
    assert quality["height_ratio"] > 0.7
    assert is_measurable(quality, frame_width=720)
    assert quality["text_energy"] < 6


def test_closeup_is_rejected(character_frames):
    # The predicate itself: a square/wide silhouette is never a standing figure.
    assert is_measurable(
        {"bbox": [0, 0, 400, 400], "height_ratio": 0.9, "aspect": 1.0, "coverage": 0.2,
         "dominance": 0.9, "separation": 0.8},
        frame_width=720,
    ) is False
    assert is_measurable(
        {"bbox": [0, 0, 300, 700], "height_ratio": 0.4, "aspect": 0.42, "coverage": 0.2,
         "dominance": 0.9, "separation": 0.8},
        frame_width=720,
    ) is False


# --------------------------------------------------------- decomposition
def test_proportions_match_the_construction(character_analysis):
    prop = character_analysis["proportions"]
    assert 6.4 <= prop["head_to_body"] <= 7.8, prop
    assert 0.12 <= prop["head_height_ratio"] <= 0.18
    assert 1.0 <= prop["shoulder_head_ratio"] <= 2.6
    seg = prop["segment_ratios"]
    assert seg["legs"] > 0.25 and seg["torso"] > 0.2
    assert abs(seg["head"] + seg["torso"] + seg["legs"] - 1.0) < 0.02
    assert prop["confidence"] >= 0.5


def test_palette_matches_the_known_colours(character_analysis):
    palette = character_analysis["palette"]
    for role in ("skin_lit", "skin_shadow", "hair", "outfit_primary", "outfit_secondary", "trim_accent"):
        assert role in palette, role
        assert palette[role].startswith("#") and len(palette[role]) == 7
    assert _de(palette["skin_lit"], "#e8c49e") < 14
    assert _de(palette["outfit_primary"], "#3868a8") < 16
    assert palette["eye_accent"] != palette["outfit_primary"]


def test_outline_is_detected(character_analysis):
    outline = character_analysis["outline"]
    assert outline["present"] is True
    assert 1.0 <= outline["thickness_px"] <= 6.0
    assert outline["tint"] in ("pure", "tinted")
    assert 1.0 < outline["hull_scale"] < 1.06


def test_shading_and_rim(character_analysis):
    shading = character_analysis["shading"]
    assert 2 <= shading["cel_bands"] <= 5
    assert 0.3 <= shading["shadow_lift"] <= 0.9
    rim = character_analysis["rim_light"]
    assert 0.0 <= rim["strength"] <= 1.0
    assert rim["side"] in ("left", "right", "none")


def test_lights_are_derived_from_the_body(character_analysis):
    lights = build_lights(character_analysis)
    assert lights["cel"]["bands"] >= 3
    assert lights["key"]["azimuth_deg"] in (45, 315)
    assert lights["signature"]["head_to_body"] == character_analysis["proportions"]["head_to_body"]
    assert lights["palette"]["skin_lit"] == character_analysis["palette"]["skin_lit"]


# ------------------------------------------------------------ packaging
def test_character_package_has_four_tiers(character_analysis, tmp_path):
    lights = build_lights(character_analysis)
    out = tmp_path / "skill"
    meta = synthesize_character(character_analysis, lights, out)
    for rel in (
        "SKILL.md",
        "references/character.json",
        "references/character.md",
        "references/lights.json",
        "references/SOURCES.md",
        "assets/tokens.json",
        "assets/tokens.css",
        "assets/shader-tokens.glsl",
        "assets/palette-sheet.png",
        "scripts/character-harness.html",
        "scripts/character-harness.js",
        "scripts/character_measure.py",
    ):
        assert (out / rel).exists(), rel
    assert "scripts/character-harness.js" in meta["tiers"]["scripts"]
    for path in out.rglob("*"):
        if path.is_file() and path.suffix in {".md", ".js", ".css", ".html", ".json", ".glsl"}:
            text = path.read_text(encoding="utf-8")
            assert "{{" not in text, path
    skill = (out / "SKILL.md").read_text(encoding="utf-8")
    assert character_analysis["meta"]["character"] in skill
    assert character_analysis["palette"]["outfit_primary"] in skill
    # the harness must be dependency free
    harness = (out / "scripts" / "character-harness.js").read_text(encoding="utf-8")
    assert "http://" not in harness and "https://" not in harness
    assert "webgl2" in harness
    assert "TOKENS = {" in harness
    assert '<script src="./character-harness.js">' in (out / "scripts" / "character-harness.html").read_text(encoding="utf-8")


def test_measurement_script_is_standalone(character_analysis, tmp_path):
    lights = build_lights(character_analysis)
    out = tmp_path / "skill"
    synthesize_character(character_analysis, lights, out)
    text = (out / "scripts" / "character_measure.py").read_text(encoding="utf-8")
    assert "from pipeline" not in text and "from extractor" not in text and "from collector" not in text
    assert "DEFAULT_THRESHOLDS" in text


def test_measure_gate_rejects_a_flat_frame(character_analysis, tmp_path):
    lights = build_lights(character_analysis)
    out = tmp_path / "skill"
    synthesize_character(character_analysis, lights, out)
    spec = importlib.util.spec_from_file_location("cm_test", out / "scripts" / "character_measure.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    flat = np.full((720, 1280, 3), 200, dtype=np.float32)
    with pytest.raises(ValueError):
        module.measure(flat, character_analysis, lights=lights)

    verdict = module.evaluate(
        {
            "palette_de_mean": 30.0,
            "skin_de": 30.0,
            "hair_de": 30.0,
            "head_to_body_err": 3.0,
            "shoulder_err": 2.0,
            "bands_diff": 3,
            "outline_render": {"present": False, "thickness_px": 0.0},
            "outline_target": {"present": True, "thickness_px": 3.0},
            "errors": 1,
        }
    )
    assert verdict["passed"] is False


# ------------------------------------------------------------------- e2e
def _browser_ok() -> bool:
    try:
        from pipeline.browser import chromium_available

        ok, _ = chromium_available()
        return ok
    except Exception:
        return False


@pytest.mark.skipif(not _browser_ok(), reason="headless Chromium unavailable")
def test_forge_character_end_to_end(character_dir, tmp_path):
    work = tmp_path / "e2e-char"
    work.mkdir()
    src = work / "input"
    src.mkdir()
    for i, path in enumerate(sorted(character_dir.glob("*.png"))):
        shutil.copy(path, src / f"in-{i}.png")

    env = dict(os.environ)
    env["FORGE_CACHE_DIR"] = str(work / "cache")
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO / "forge.py"),
            "run",
            "--game",
            "Test Game",
            "--character",
            "Test Hero",
            "--mode",
            "character",
            "--slug",
            "test-character",
            "--input-dir",
            str(src),
            "--min",
            "3",
            "--out-dir",
            str(work / "gallery"),
        ],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        timeout=420,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr

    skill = work / "gallery" / "test-character"
    for rel in (
        "SKILL.md",
        "references/character.json",
        "references/character.md",
        "references/lights.json",
        "scripts/character-harness.html",
        "scripts/character-harness.js",
        "verification.json",
        "prompts/prompts.json",
        "prompts/character.md",
        "prompts/items.md",
        "prompts/ui_elements.md",
        "prompts/environment.md",
    ):
        assert (skill / rel).exists(), rel

    verification = json.loads((skill / "verification.json").read_text())
    assert verification["passed"] is True
    assert verification["mode"] == "character"
    assert verification["render"]["width"] == 1280
    assert verification["harness"]["views"] and len(verification["harness"]["views"]) == 4
    assert all(c["ok"] for c in verification["checks"])
    assert verification["console_errors"] == []

    prompts = json.loads((skill / "prompts" / "prompts.json").read_text())
    assert prompts["mode"] == "character"
    assert prompts["character"] == "Test Hero"
    assert set(prompts["categories"]) == {"character", "items", "ui_elements", "environment"}

    render = Image.open(skill / "verification" / "render.png")
    assert render.size == (1280, 720)

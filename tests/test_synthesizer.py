from pathlib import Path

from synthesizer.synthesize import synthesize


def test_four_tiers_exist(analysis, tmp_path):
    out = tmp_path / "skill"
    meta = synthesize(analysis, out)
    for rel in (
        "SKILL.md",
        "references/lights.json",
        "references/look.md",
        "references/camera.md",
        "references/ui.md",
        "references/SOURCES.md",
        "assets/tokens.json",
        "assets/tokens.css",
        "assets/shader-tokens.glsl",
        "assets/noise-tile.png",
        "assets/palette-lut.png",
        "scripts/harness.js",
        "scripts/harness.html",
        "scripts/measure.py",
    ):
        assert (out / rel).exists(), rel
    assert meta["tiers"]["skill"] == "SKILL.md"


def test_no_unfilled_placeholders(analysis, tmp_path):
    out = tmp_path / "skill"
    synthesize(analysis, out)
    for path in out.rglob("*"):
        if path.is_file() and path.suffix in {".md", ".js", ".css", ".glsl", ".html", ".json"}:
            assert "{{" not in path.read_text(encoding="utf-8"), path


def test_tokens_are_injected_into_harness(analysis, tmp_path):
    out = tmp_path / "skill"
    synthesize(analysis, out)
    harness = (out / "scripts" / "harness.js").read_text(encoding="utf-8")
    sky_hex = next(c["hex"] for c in analysis["palette"] if c["role"] == "sky")
    assert sky_hex in harness
    assert "__harnessReady" in harness
    assert "TOKENS = {" in harness


def test_measure_is_standalone(analysis, tmp_path):
    out = tmp_path / "skill"
    synthesize(analysis, out)
    text = (out / "scripts" / "measure.py").read_text(encoding="utf-8")
    assert "from pipeline" not in text and "from extractor" not in text
    assert "DEFAULT_THRESHOLDS" in text


def test_skill_md_documents_the_game(analysis, tmp_path):
    out = tmp_path / "skill"
    synthesize(analysis, out)
    skill = (out / "SKILL.md").read_text(encoding="utf-8")
    assert analysis["meta"]["game"] in skill
    assert "measure.py" in skill
    assert analysis["ui"]["accent_hex"] in skill

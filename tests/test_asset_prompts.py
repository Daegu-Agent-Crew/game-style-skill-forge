"""Asset prompt package: measured numbers -> generation prompts.

Covers the prompt synthesizer (env and character profiles), the machine-readable
``prompts.json`` contract, the SKILL.md/manifest wiring and the CLI command.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from synthesizer.asset_prompts import build_package, build_profile, write_prompts
from synthesizer.synthesize import synthesize

REPO = Path(__file__).resolve().parents[1]
PROMPT_FILES = (
    "prompts/character.md",
    "prompts/items.md",
    "prompts/ui_elements.md",
    "prompts/environment.md",
    "prompts/prompts.json",
)


def _env_skill(analysis, tmp_path) -> Path:
    skill = tmp_path / "skill"
    synthesize(analysis, skill)
    write_prompts(skill)
    return skill


def _character_skill(tmp_path) -> Path:
    """A minimal character package written by hand (no extractor needed)."""
    skill = tmp_path / "char-skill"
    (skill / "references").mkdir(parents=True)
    body = {
        "meta": {"game": "Test Game", "character": "Test Hero", "slug": "test-character",
                 "generated_at": "2026-01-01T00:00:00+00:00", "frames_used": 6},
        "palette": {
            "skin_lit": "#f0d0b0",
            "skin_shadow": "#8a7050",
            "hair": "#c0a060",
            "outfit_primary": "#3060a0",
            "outfit_secondary": "#806040",
            "trim_accent": "#c09020",
            "eye_accent": "#204030",
        },
        "palette_detail": {
            "skin_lit": {"hex": "#f0d0b0", "confidence": 1.0, "frames_found": 4},
            "eye_accent": {"hex": "#204030", "confidence": 0.0, "frames_found": 0},
        },
        "proportions": {
            "head_to_body": 6.4,
            "head_height_ratio": 0.156,
            "shoulder_head_ratio": 1.8,
            "segment_ratios": {"head": 0.156, "torso": 0.29, "legs": 0.554},
        },
        "outline": {"present": True, "thickness_px": 6.0, "thickness_ratio": 0.011, "tone_hex": "#3a3a3a"},
        "shading": {"cel_bands": 3, "shadow_lift": 0.5, "shadow_hex": "#8a7050"},
        "rim_light": {"strength": 0.9, "color": "#fefefe", "side": "left"},
    }
    lights = {
        "meta": {"game": "Test Game", "character": "Test Hero", "slug": "test-character"},
        "key": {"azimuth_deg": 315, "elevation_deg": 30, "color": "#fff3d8", "intensity": 1.0},
        "cel": {"bands": 4, "measured_bands": 3, "softness": 0.06, "shadow_hex": "#8a7050"},
        "rim": {"color": "#fefefe", "strength": 0.9, "width": 0.4, "side": "left"},
        "outline": {"color": "#3a3a3a", "thickness_ratio": 0.011, "enabled": True},
        "background": {"top": "#ffffff", "bottom": "#e0e0e0"},
        "palette": dict(body["palette"]),
        "signature": {},
    }
    (skill / "references" / "character.json").write_text(json.dumps(body), encoding="utf-8")
    (skill / "references" / "lights.json").write_text(json.dumps(lights), encoding="utf-8")
    (skill / "SKILL.md").write_text("# Test Hero\n\n---\n생성: test\n", encoding="utf-8")
    (skill / "skill.json").write_text(
        json.dumps({"slug": "test-character", "files": ["SKILL.md", "references/character.json", "references/lights.json"]}),
        encoding="utf-8",
    )
    return skill


# ------------------------------------------------------------------ structure
def test_env_package_emits_the_five_prompt_files(analysis, tmp_path):
    skill = _env_skill(analysis, tmp_path)
    for rel in PROMPT_FILES:
        assert (skill / rel).exists(), rel
    meta = write_prompts(skill)
    assert meta["mode"] == "env"
    assert meta["categories"] == {"character": 3, "items": 5, "ui_elements": 7, "environment": 4}


def test_prompts_json_contract(analysis, tmp_path):
    skill = _env_skill(analysis, tmp_path)
    data = json.loads((skill / "prompts" / "prompts.json").read_text(encoding="utf-8"))

    for key in ("schema", "style_lock", "negative_prompt", "palette_hex", "categories"):
        assert key in data, key
    assert data["style_lock"]["text"]
    assert data["negative_prompt"]
    assert data["schema"].startswith("game-style-skill-forge/")

    expected = {c["role"]: c["hex"] for c in analysis["palette"]}
    for role, hexv in expected.items():
        assert data["palette_hex"][role] == hexv

    for name in ("character", "items", "ui_elements", "environment"):
        entries = data["categories"][name]
        assert entries, name
        for entry in entries:
            assert entry["id"].startswith(name + ".")
            assert entry["kind"] in {"image", "mesh"}
            assert entry["prompt"] and entry["negative_prompt"]
            assert isinstance(entry["params"], dict) and entry["params"]

    # the 3D character entry must carry the model-facing metadata, not just text
    model = next(e for e in data["categories"]["character"] if e["id"] == "character.model_3d")
    assert model["kind"] == "mesh"
    assert model["params"]["pose"] == "A-pose"
    assert model["params"]["format"] == "glb"


def test_measured_numbers_are_injected(analysis, tmp_path):
    skill = _env_skill(analysis, tmp_path)
    data = json.loads((skill / "prompts" / "prompts.json").read_text(encoding="utf-8"))
    sprite = next(e for e in data["categories"]["character"] if e["id"] == "character.sprite_2d")["prompt"]
    for role in ("terrain", "foliage", "shadow", "highlight", "accent"):
        hexv = next(c["hex"] for c in analysis["palette"] if c["role"] == role)
        assert hexv in sprite, f"{role} hex missing from the sprite prompt"

    bands = analysis["lighting"]["cel_bands"]
    assert f"{bands}-band" in sprite or f"{bands} band" in sprite
    assert f"{analysis['lighting']['key_azimuth_deg']}°" in sprite

    skybox = next(e for e in data["categories"]["environment"] if e["id"] == "environment.skybox")["prompt"]
    horizon = round(analysis["atmosphere"]["horizon_ratio"] * 100)
    assert f"{horizon}" in skybox

    ui = (skill / "prompts" / "ui_elements.md").read_text(encoding="utf-8")
    assert analysis["ui"]["accent_hex"] in ui
    assert f"{round(analysis['ui']['hud_area_ratio'] * 100)}%" in ui or f"{analysis['ui']['hud_area_ratio'] * 100:.1f}%" in ui

    markdown = (skill / "prompts" / "character.md").read_text(encoding="utf-8")
    assert analysis["meta"]["game"] in markdown
    assert data["style_lock"]["text"] in markdown


def test_no_unfilled_placeholders(analysis, tmp_path):
    skill = _env_skill(analysis, tmp_path)
    for path in (skill / "prompts").iterdir():
        assert "{{" not in path.read_text(encoding="utf-8"), path


def test_manifest_and_skill_md_are_wired(analysis, tmp_path):
    skill = _env_skill(analysis, tmp_path)
    manifest = json.loads((skill / "skill.json").read_text(encoding="utf-8"))
    for rel in PROMPT_FILES:
        assert rel in manifest["files"]
    assert sorted(PROMPT_FILES) == manifest["tiers"]["prompts"]

    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    assert "asset-prompts:start" in text
    assert "prompts/prompts.json" in text
    assert text.count("asset-prompts:start") == 1


def test_regenerating_does_not_duplicate_the_skill_section(analysis, tmp_path):
    skill = _env_skill(analysis, tmp_path)
    write_prompts(skill)
    write_prompts(skill)
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    assert text.count("asset-prompts:start") == 1
    assert text.count("## 에셋 생성 프롬프트") == 1


# ---------------------------------------------------------------- character
def test_character_package_uses_measured_geometry(tmp_path):
    skill = _character_skill(tmp_path)
    meta = write_prompts(skill)
    assert meta["mode"] == "character"

    data = json.loads((skill / "prompts" / "prompts.json").read_text(encoding="utf-8"))
    sprite = next(e for e in data["categories"]["character"] if e["id"] == "character.sprite_2d")["prompt"]
    assert "6.40 heads" in sprite
    assert "1.80× head width" in sprite
    assert "#3a3a3a" in sprite  # measured outline tone
    assert "#3060a0" in sprite  # measured outfit colour

    sheet = next(e for e in data["categories"]["character"] if e["id"] == "character.sheet_turnaround")["prompt"]
    assert "front view" in sheet and "side view" in sheet and "back view" in sheet

    md = (skill / "prompts" / "character.md").read_text(encoding="utf-8")
    assert "#f0d0b0" in md and "1.00" in md
    assert "유도값" in md  # eye colour carries confidence 0


def test_character_package_marks_unmeasured_environment_as_suggested(tmp_path):
    skill = _character_skill(tmp_path)
    write_prompts(skill)
    data = json.loads((skill / "prompts" / "prompts.json").read_text(encoding="utf-8"))
    assert data["provenance"]["hud"] == "suggested"
    assert "suggested" in data["provenance"]["environment"]

    env_md = (skill / "prompts" / "environment.md").read_text(encoding="utf-8")
    assert "제안값" in env_md
    skybox = next(e for e in data["categories"]["environment"] if e["id"] == "environment.skybox")
    assert "presentation stage" in skybox["prompt"]
    assert "#ffffff" in skybox["prompt"]  # measured backdrop colour, not an invented sky


def test_character_package_survives_a_missing_reference(tmp_path):
    skill = _character_skill(tmp_path)
    (skill / "references" / "lights.json").unlink()
    with pytest.raises(SystemExit):
        write_prompts(skill)


# ---------------------------------------------------------------------- CLI
def test_cli_prompts_command(analysis, tmp_path):
    gallery = tmp_path / "gallery"
    synthesize(analysis, gallery / "test-game")
    proc = subprocess.run(
        [sys.executable, str(REPO / "forge.py"), "prompts", "--slug", "test-game", "--out-dir", str(gallery)],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "[prompts]" in proc.stdout
    for rel in PROMPT_FILES:
        assert (gallery / "test-game" / rel).exists(), rel


def test_cli_prompts_reports_a_missing_package(tmp_path):
    proc = subprocess.run(
        [sys.executable, str(REPO / "forge.py"), "prompts", "--slug", "nope", "--out-dir", str(tmp_path)],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode != 0
    assert "no skill package" in (proc.stdout + proc.stderr)


# ----------------------------------------------------------------- profile
def test_profile_falls_back_when_docs_are_absent(analysis):
    data = {"lights": analysis, "body": None, "meta": {}, "docs": {}}
    profile = build_profile(data)
    assert profile["mode"] == "env"
    assert profile["palette"]["sky"].startswith("#")
    package = build_package(profile)
    assert package["categories"]["environment"]

"""End-to-end: forge.py run on offline frames, then verify the gallery output."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


def _browser_ok() -> bool:
    try:
        from pipeline.browser import chromium_available

        ok, _ = chromium_available()
        return ok
    except Exception:
        return False


@pytest.mark.skipif(not _browser_ok(), reason="headless Chromium unavailable")
def test_forge_run_end_to_end(synthetic_dir, tmp_path):
    work = tmp_path / "e2e"
    work.mkdir()
    src = work / "input"
    src.mkdir()
    for i, path in enumerate(sorted(synthetic_dir.glob("*.png"))):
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
            "--slug",
            "test-game",
            "--input-dir",
            str(src),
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

    skill = work / "gallery" / "test-game"
    for rel in (
        "SKILL.md",
        "references/lights.json",
        "scripts/harness.js",
        "verification.json",
        "prompts/prompts.json",
        "prompts/character.md",
        "prompts/environment.md",
    ):
        assert (skill / rel).exists(), rel

    prompts = json.loads((skill / "prompts" / "prompts.json").read_text())
    assert prompts["mode"] == "env"
    assert prompts["style_lock"]["text"]

    verification = json.loads((skill / "verification.json").read_text())
    assert verification["passed"] is True
    assert verification["render"]["width"] == 1280
    assert verification["checks"]
    assert all(c["ok"] for c in verification["checks"])


@pytest.mark.skipif(not _browser_ok(), reason="headless Chromium unavailable")
def test_verify_reports_failure_for_wrong_render(analysis, tmp_path):
    """A harness that renders the wrong look must not produce a PASS."""
    from synthesizer.synthesize import synthesize
    from verifier.verify import verify

    skill = tmp_path / "wrong"
    synthesize(analysis, skill)
    # Replace the scene with a flat grey frame that still signals "ready".
    (skill / "scripts" / "harness.js").write_text(
        """
        var c = document.getElementById('scene');
        c.width = 1280; c.height = 720;
        var x = c.getContext('2d');
        x.fillStyle = '#808080';
        x.fillRect(0, 0, 1280, 720);
        window.__harnessInfo = {width: 1280, height: 720};
        window.__harnessReady = true;
        """,
        encoding="utf-8",
    )
    result = verify(skill, out_json=skill / "verification.json")
    assert result["passed"] is False
    assert any(not c["ok"] for c in result["checks"])

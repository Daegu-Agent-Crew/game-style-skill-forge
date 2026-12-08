"""Character verifier: capture the 3D turnaround → measure → gate.

Mirrors ``verifier/verify.py`` for environment skills: only a PASS publishes
``gallery/<slug>/verification.json``; a failure is kept beside it as
``.failed`` so the gallery never carries an unverified claim.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from verifier.capture import capture  # noqa: E402


def _load_measure(skill_dir: Path):
    path = skill_dir / "scripts" / "character_measure.py"
    spec = importlib.util.spec_from_file_location("skill_character_measure", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_character(
    skill_dir: str | Path,
    out_json: str | Path | None = None,
    shot_path: str | Path | None = None,
    width: int = 1280,
    height: int = 720,
    thresholds: dict | None = None,
) -> dict:
    skill = Path(skill_dir).resolve()
    harness = skill / "scripts" / "character-harness.html"
    target_path = skill / "references" / "character.json"
    lights_path = skill / "references" / "lights.json"
    for required in (harness, target_path, lights_path, skill / "scripts" / "character_measure.py"):
        if not required.exists():
            raise FileNotFoundError(f"character skill package incomplete: {required}")

    shot = Path(shot_path) if shot_path else skill / "verification" / "render.png"
    shot.parent.mkdir(parents=True, exist_ok=True)

    capture_report = capture(harness, shot, width=width, height=height)

    module = _load_measure(skill)
    target = json.loads(target_path.read_text(encoding="utf-8"))
    lights = json.loads(lights_path.read_text(encoding="utf-8"))
    render = module.load_render(shot)
    metrics = module.measure(render, target, lights=lights, errors=capture_report["errors"])
    verdict = module.evaluate(metrics, thresholds)

    result = {
        "skill": skill.name,
        "mode": "character",
        "game": (target.get("meta") or {}).get("game"),
        "character": (target.get("meta") or {}).get("character"),
        "verified_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "passed": bool(verdict["passed"]),
        "score": verdict["score"],
        "checks": verdict["checks"],
        "thresholds": verdict["thresholds"],
        "metrics": metrics,
        "measured": {
            "head_to_body": (target.get("proportions") or {}).get("head_to_body"),
            "outline": target.get("outline"),
            "palette": target.get("palette"),
            "cel_bands": (target.get("shading") or {}).get("cel_bands"),
        },
        "render": {
            "path": str(shot),
            "width": capture_report["width"],
            "height": capture_report["height"],
            "sha256": _sha256(shot),
            "elapsed_ms": capture_report["elapsed_ms"],
        },
        "harness": capture_report["harness"],
        "console_errors": capture_report["errors"],
        "measure_version": module.VERSION,
    }
    if out_json:
        out = Path(out_json) if result["passed"] else Path(str(out_json) + ".failed")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
        if not result["passed"]:
            # A stale PASS next to a failing re-run would be a false claim.
            stale = Path(out_json)
            if stale.exists():
                stale.unlink()
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify a generated character skill's 3D turnaround.")
    ap.add_argument("--skill-dir", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--shot", default=None)
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--thresholds", default=None)
    args = ap.parse_args(argv)

    out = Path(args.out) if args.out else Path(args.skill_dir) / "verification.json"
    thresholds = json.loads(Path(args.thresholds).read_text(encoding="utf-8")) if args.thresholds else None
    result = verify_character(args.skill_dir, out_json=out, shot_path=args.shot, width=args.width, height=args.height, thresholds=thresholds)

    status = "PASS" if result["passed"] else "FAIL"
    print(f"[{status}] {result['skill']}  score {result['score']}/100")
    for c in result["checks"]:
        print(f"  {'ok  ' if c['ok'] else 'FAIL'} {c['name']:<16} value={c['value']} limit={c['limit']}")
    print(f"  render: {result['render']['path']}")
    print(f"  report: {out}" if result["passed"] else f"  report: {out}.failed (not published)")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

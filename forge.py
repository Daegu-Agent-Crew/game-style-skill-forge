#!/usr/bin/env python3
"""forge.py — game title in, verified 4-tier style skill out.

    python forge.py run --game "The Legend of Zelda: Breath of the Wild" --slug zelda-botw
    python forge.py collect  --game "..." --slug ...
    python forge.py extract  --slug ...
    python forge.py synthesize --slug ...
    python forge.py verify   --slug ...
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from collector.collect import collect
from extractor.analyze import analyze, write_outputs
from extractor.docs import build_docs
from synthesizer.synthesize import synthesize
from verifier.verify import verify

REPO = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("FORGE_CACHE_DIR", REPO / ".cache"))


def _analysis_dir(slug: str) -> Path:
    return CACHE / slug / "analysis"


def step_collect(args) -> dict:
    manifest = collect(
        args.game,
        slug=args.slug,
        cache_dir=str(CACHE),
        input_dir=args.input_dir,
        max_frames=args.max,
        min_frames=args.min,
        product_url=args.product_url,
        sources=[s.strip() for s in args.sources.split(",") if s.strip()],
        allow_synthetic=not args.no_synthetic,
    )
    print(f"[collect] {manifest['count']} frames from {', '.join(manifest['providers'])}")
    for warning in manifest["warnings"]:
        print(f"  ! {warning}")
    return manifest


def step_extract(slug: str, game: str | None = None) -> dict:
    manifest_path = CACHE / slug / "manifest.json"
    if not manifest_path.exists():
        raise SystemExit(f"no manifest for {slug} — run `collect` first")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    frames = [CACHE / slug / f["file"] for f in manifest["frames"]]
    analysis = analyze(frames, manifest["game"], slug, manifest)
    docs = build_docs(analysis)
    paths = write_outputs(analysis, _analysis_dir(slug), docs)
    print(
        f"[extract] family={analysis['meta']['style_family']} frames={analysis['meta']['frames_used']}"
        f" palette={len(analysis['palette'])} -> {paths['lights']}"
    )
    return analysis


def step_synthesize(slug: str, out_dir: Path) -> dict:
    analysis_path = _analysis_dir(slug) / "lights.json"
    if not analysis_path.exists():
        raise SystemExit(f"no analysis for {slug} — run `extract` first")
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    analysis["docs"] = {}
    for name in ("look.md", "camera.md", "ui.md"):
        analysis["docs"][name] = (_analysis_dir(slug) / name).read_text(encoding="utf-8")
    meta = synthesize(analysis, out_dir)
    print(f"[synthesize] {len(meta['files'])} files -> {out_dir}")
    return meta


def step_verify(slug: str, out_dir: Path, shot: Path | None, strict: bool = True) -> dict:
    result = verify(out_dir, out_json=out_dir / "verification.json", shot_path=shot)
    status = "PASS" if result["passed"] else "FAIL"
    print(f"[verify] {status} score={result['score']} render={result['render']['path']}")
    for check in result["checks"]:
        if not check["ok"]:
            print(f"  FAIL {check['name']} value={check['value']} limit={check['limit']}")
    if strict and not result["passed"]:
        raise SystemExit(1)
    return result


def cmd_run(args) -> int:
    slug = args.slug
    out_dir = Path(args.out_dir) / slug
    if not args.reuse_cache:
        step_collect(args)
    step_extract(slug)
    step_synthesize(slug, out_dir)
    result = step_verify(slug, out_dir, Path(args.shot) if args.shot else None, strict=not args.allow_fail)
    print(
        f"\n{slug}: {result['score']}/100 {'PASS' if result['passed'] else 'FAIL'} — {out_dir}/SKILL.md"
    )
    return 0 if result["passed"] or args.allow_fail else 1


def _add_common(ap):
    ap.add_argument("--game", default=None)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--input-dir", default=None)
    ap.add_argument("--product-url", default=None)
    ap.add_argument("--sources", default="fandom,nintendo,wikipedia")
    ap.add_argument("--max", type=int, default=8)
    ap.add_argument("--min", type=int, default=5)
    ap.add_argument("--no-synthetic", action="store_true")
    ap.add_argument("--out-dir", default="gallery")
    ap.add_argument("--shot", default=None)
    ap.add_argument("--allow-fail", action="store_true")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate a verified style skill from a game title.")
    sub = ap.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="collect -> extract -> synthesize -> verify")
    _add_common(run)
    run.add_argument("--reuse-cache", action="store_true")
    run.set_defaults(func=cmd_run)

    col = sub.add_parser("collect")
    _add_common(col)
    col.set_defaults(func=lambda a: (step_collect(a), 0)[1])

    ext = sub.add_parser("extract")
    ext.add_argument("--slug", required=True)
    ext.add_argument("--game", default=None)
    ext.set_defaults(func=lambda a: (step_extract(a.slug, a.game), 0)[1])

    syn = sub.add_parser("synthesize")
    syn.add_argument("--slug", required=True)
    syn.add_argument("--out-dir", default="gallery")
    syn.set_defaults(func=lambda a: (step_synthesize(a.slug, Path(a.out_dir) / a.slug), 0)[1])

    ver = sub.add_parser("verify")
    ver.add_argument("--slug", required=True)
    ver.add_argument("--out-dir", default="gallery")
    ver.add_argument("--shot", default=None)
    ver.add_argument("--allow-fail", action="store_true")
    ver.set_defaults(func=lambda a: (step_verify(a.slug, Path(a.out_dir) / a.slug, Path(a.shot) if a.shot else None, strict=not a.allow_fail), 0)[1])

    args = ap.parse_args(argv)
    if getattr(args, "game", None) is None and args.command in ("run", "collect"):
        ap.error("--game is required for run/collect")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

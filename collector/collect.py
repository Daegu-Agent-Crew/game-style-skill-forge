"""CLI and library for Golden Reference collection.

Order matters: wiki gameplay captures first (they are in-game views of the
actual world), store-front art as fallback, encyclopedia media last. Frames are
normalised to 1280x720, de-duplicated, quality-checked and written to
``.cache/<slug>/frames/`` with a provenance manifest.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import normalize as norm
from . import select, character_select
from .providers import fandom, local as local_provider, nintendo, wikipedia

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

DEFAULT_SOURCES = ("fandom", "nintendo", "wikipedia")
QUALITY_FLOOR = -0.15

SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    slug = SLUG_RE.sub("-", text.lower()).strip("-")
    return slug or "game"


def _download(url: str, referer: str = "", timeout: int = 45) -> bytes:
    headers = {
        "User-Agent": UA,
        "Accept": "image/avif,image/webp,image/png,image/jpeg,image/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if len(data) < 2048:
        raise ValueError(f"suspiciously small image ({len(data)} bytes)")
    return data


def _provider_candidates(source: str, game: str, limit: int, product_url: str | None, character: str | None = None, fandom_host: str | None = None) -> list:
    if source == "fandom":
        if character:
            return fandom.search_character(character, game=game, limit=limit, host=fandom_host)
        return fandom.search_gameplay(game, limit=limit)
    if source == "nintendo":
        return nintendo.collect(game, product_url=product_url, max_images=limit)
    if source == "wikipedia":
        if character:
            return wikipedia.search_character(character, game=game, limit=limit)
        return wikipedia.search_gameplay(game, limit=limit)
    raise ValueError(f"unknown source: {source}")


def collect(
    game: str,
    slug: str | None = None,
    cache_dir: str | Path = ".cache",
    input_dir: str | Path | None = None,
    max_frames: int = 8,
    min_frames: int = 5,
    product_url: str | None = None,
    sources: tuple[str, ...] | list[str] = DEFAULT_SOURCES,
    allow_synthetic: bool = True,
    synthetic_count: int = 6,
    mode: str = "env",
    character: str | None = None,
    fandom_host: str | None = None,
) -> dict:
    """Collect, normalise, de-duplicate and rank frames. Returns the manifest.

    ``mode="env"`` is the original landscape pipeline; ``mode="character"``
    gathers full-body/half-body character references, letterboxes them to a
    portrait canvas and ranks them by character-centric signals.
    """
    if mode not in ("env", "character"):
        raise ValueError(f"unknown mode: {mode}")
    if mode == "character" and not character:
        raise ValueError("character mode needs a character name (--character)")

    slug = slug or slugify(game if mode == "env" else f"{game} {character}")
    root = Path(cache_dir) / slug
    frames_dir = root / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("frame-*.png"):
        old.unlink()

    warnings: list[str] = []
    failures: list[dict] = []
    if input_dir:
        plan: list[tuple[str, list]] = [("local", local_provider.collect(input_dir, limit=max_frames * 3))]
        warnings.append(f"input-dir mode: {input_dir}")
    else:
        plan = []
        for source in sources:
            try:
                cands = _provider_candidates(
                    source,
                    game,
                    max_frames * (3 if mode == "character" else 2),
                    product_url,
                    character=character,
                    fandom_host=fandom_host,
                )
                plan.append((source, cands))
                if not cands:
                    warnings.append(f"{source}: no candidates")
            except Exception as exc:
                plan.append((source, []))
                warnings.append(f"{source}: {type(exc).__name__}: {exc}")

    kept: list[dict] = []
    seen_hashes: list[int] = []
    duplicates = 0
    rejected_low_quality: list[dict] = []

    def try_candidate(cand, relaxed: bool = False) -> bool:
        nonlocal duplicates
        if len(kept) >= max_frames:
            return True
        try:
            if cand.local_path:
                with open(cand.local_path, "rb") as fh:
                    data = fh.read()
            else:
                data = _download(cand.url, referer=cand.page_url)
            im = norm.open_image(data)
            original = {
                "width": im.width,
                "height": im.height,
                "format": im.format or "unknown",
                "bytes": len(data),
            }
            if mode == "character":
                if min(im.size) < 240 or im.height < 360:
                    failures.append({"url": cand.url or cand.local_path, "reason": f"too small {im.size}"})
                    return False
                frame = norm.normalize_character(im)
            else:
                if min(im.size) < 320:
                    failures.append({"url": cand.url or cand.local_path, "reason": f"too small {im.size}"})
                    return False
                frame = norm.normalize(im)
            arr = np.asarray(frame, dtype=np.float32)
            h = norm.dhash(frame)
            if any(norm.hamming(h, prev) <= 6 for prev in seen_hashes):
                duplicates += 1
                return False
            quality = select.score_frame(arr) if mode == "env" else character_select.score_character_frame(arr)
            if mode == "character":
                usable = character_select.is_measurable(quality, frame_width=frame.width)
                if not usable and not relaxed:
                    rejected_low_quality.append(
                        {"url": cand.url, "score": quality["score"], "reason": "not a measurable single figure"}
                    )
                    return False
            elif quality["score"] < QUALITY_FLOOR and len(kept) < max(max_frames - 1, min_frames):
                rejected_low_quality.append({"url": cand.url, "score": quality["score"]})
                return False
            seen_hashes.append(h)
            index = len(kept) + 1
            path = frames_dir / f"frame-{index:02d}.png"
            frame.save(path, format="PNG", optimize=True)
            kept.append(
                {
                    "index": index,
                    "file": str(path.relative_to(root)),
                    "provider": cand.provider,
                    "source_url": cand.url,
                    "page_url": cand.page_url,
                    "caption": cand.caption,
                    "license": cand.license,
                    "quality": quality,
                    "original": original,
                    "normalized": {
                        "width": frame.width,
                        "height": frame.height,
                        "format": "PNG",
                        "sha256": norm.sha256_file(path),
                        "dhash": f"{h:016x}",
                    },
                }
            )
            return True
        except Exception as exc:
            failures.append({"url": cand.url or cand.local_path, "reason": f"{type(exc).__name__}: {exc}"})
            return False

    for source, cands in plan:
        if len(kept) >= max_frames:
            break
        cands = sorted(
            cands,
            key=lambda c: (not c.extra.get("game_match", False), -float(c.extra.get("title_score", 0)), c.sort_key()),
        )
        for cand in cands:
            try_candidate(cand)

    # Last resort before procedural frames: accept the best non-ideal figure
    # (a close-up or a group sheet) rather than fail the run outright.
    if mode == "character" and not kept:
        for source, cands in plan:
            for cand in cands:
                try_candidate(cand, relaxed=True)
            if kept:
                warnings.append("no ideal single-figure reference — using best available frame (low confidence)")
                break

    synth_used = False
    if len(kept) < min_frames and allow_synthetic:
        needed = max(min_frames - len(kept), 0)
        if needed or not kept:
            if mode == "character":
                from . import synthetic_character

                synth = synthetic_character.generate(count=max(synthetic_count, needed), outdir=root / "synthetic-src")
            else:
                from . import synthetic

                synth = synthetic.generate(count=max(synthetic_count, needed), outdir=root / "synthetic-src")
            synth_used = True
            warnings.append("not enough web frames — generated procedural stand-in frames to reach the minimum")
            for cand in synth:
                if len(kept) >= max_frames:
                    break
                try_candidate(cand)

    # Order frames best-first; index names follow that order.
    kept.sort(key=lambda f: -f["quality"]["score"])
    for new_index, frame in enumerate(kept, start=1):
        frame["quality_rank"] = new_index
    providers = sorted({f["provider"] for f in kept})

    target_frames = kept
    if mode == "character":
        measurable = [f for f in kept if character_select.is_measurable(f["quality"], frame_width=f["normalized"]["width"])]
        if measurable:
            target_frames = measurable

    manifest = {
        "game": game,
        "slug": slug,
        "mode": mode,
        "character": character,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "target_frame_count": max_frames,
        "count": len(kept),
        "measurable_count": len(target_frames),
        "providers": providers,
        "synthetic_fallback": synth_used,
        "duplicates_removed": duplicates,
        "rejected_low_quality": rejected_low_quality,
        "failures": failures,
        "warnings": warnings,
        "selection": {
            "order": list(sources) if not input_dir else ["local"],
            "quality_floor": QUALITY_FLOOR if mode == "env" else None,
            "criteria": (
                "sky/ground structure + horizon sharpness + detail balance - baked-in logos/text - night/overexposure"
                if mode == "env"
                else "character-centric: central foreground separation + full-body height ratio + single-subject dominance - logo/text plates"
            ),
        },
        "usage_policy": (
            "Frames under .cache/ are Golden Reference material for pixel analysis only. "
            "They are git-ignored and must never be committed, redistributed or shipped in a skill package."
        ),
        "frames": kept,
    }
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Collect Golden Reference frames for a game.")
    ap.add_argument("--game", required=True, help="Game title (English or Korean)")
    ap.add_argument("--slug", default=None)
    ap.add_argument("--mode", choices=("env", "character"), default="env")
    ap.add_argument("--character", default=None, help="Character name for --mode character")
    ap.add_argument("--fandom-host", default=None, help="Wiki host, e.g. zelda.fandom.com")
    ap.add_argument("--input-dir", default=None, help="Use local images instead of the web")
    ap.add_argument("--product-url", default=None, help="Explicit store product page")
    ap.add_argument("--sources", default=",".join(DEFAULT_SOURCES))
    ap.add_argument("--max", type=int, default=8)
    ap.add_argument("--min", type=int, default=5)
    ap.add_argument("--cache-dir", default=".cache")
    ap.add_argument("--no-synthetic", action="store_true")
    ap.add_argument("--json", action="store_true", help="Print the manifest")
    args = ap.parse_args(argv)

    manifest = collect(
        args.game,
        slug=args.slug,
        cache_dir=args.cache_dir,
        input_dir=args.input_dir,
        max_frames=args.max,
        min_frames=args.min,
        product_url=args.product_url,
        sources=[s.strip() for s in args.sources.split(",") if s.strip()],
        allow_synthetic=not args.no_synthetic,
        mode=args.mode,
        character=args.character,
        fandom_host=args.fandom_host,
    )
    if args.json:
        print(json.dumps(manifest, indent=2, ensure_ascii=False))
    else:
        print(f"{manifest['slug']}: {manifest['count']} frames from {', '.join(manifest['providers'])}")
        for w in manifest["warnings"]:
            print("  ! " + w)
        for f in manifest["frames"]:
            q = f["quality"]
            print(
                f"  {f['file']}  {f['provider']:<14} {f['original']['width']}x{f['original']['height']}"
                f"  q={q['score']:+.2f}  {f['caption'][:44]}"
            )
    return 0 if manifest["count"] else 1


if __name__ == "__main__":
    sys.exit(main())

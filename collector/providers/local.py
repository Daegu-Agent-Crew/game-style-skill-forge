"""Local directory provider — the offline escape hatch for the collector."""
from __future__ import annotations

from pathlib import Path

SUPPORTED = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def collect(input_dir: str | Path, limit: int = 16) -> list:
    from .base import Candidate

    root = Path(input_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"input dir not found: {root}")
    out = []
    for path in sorted(p for p in root.rglob("*") if p.suffix.lower() in SUPPORTED):
        out.append(
            Candidate(
                provider="local",
                page_url=str(path),
                caption=path.stem,
                license="local user-provided image — analysis use only",
                local_path=str(path),
            )
        )
        if len(out) >= limit:
            break
    return out

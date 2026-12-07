"""Shared types for image source providers."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Candidate:
    """One image the collector is allowed to look at (never to redistribute)."""

    url: str = ""
    provider: str = "unknown"
    page_url: str = ""
    caption: str = ""
    license: str = "unknown (analysis use only)"
    width: int = 0
    height: int = 0
    local_path: str = ""
    extra: dict = field(default_factory=dict)

    def sort_key(self) -> tuple:
        # Prefer provider order given by the caller, then larger images.
        return (-(self.width * self.height), self.url)

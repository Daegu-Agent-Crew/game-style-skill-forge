"""Wikimedia / Wikipedia provider.

Public encyclopedia articles carry a few real gameplay captures under fair-use
(file URLs on upload.wikimedia.org). They are small, so this provider mostly
serves as a fallback when a store front has no gallery.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request

API = "https://en.wikipedia.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
UA = "game-style-skill-forge/0.1 (research; style measurement only)"


def _get(url: str, timeout: int = 30) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _images_of(title: str) -> list[dict]:
    query = {
        "action": "query",
        "format": "json",
        "titles": title,
        "generator": "images",
        "gimlimit": "60",
        "prop": "imageinfo",
        "iiprop": "url|size|mime",
    }
    data = _get(API + "?" + urllib.parse.urlencode(query))
    pages = (data.get("query") or {}).get("pages") or {}
    out = []
    for page in pages.values():
        info = (page.get("imageinfo") or [{}])[0]
        out.append(
            {
                "title": page.get("title", ""),
                "url": info.get("url", "").split("?")[0],
                "width": info.get("width", 0),
                "height": info.get("height", 0),
                "mime": info.get("mime", ""),
            }
        )
    return out


def _search_page(query: str) -> str | None:
    params = {
        "action": "query",
        "format": "json",
        "list": "search",
        "srsearch": query,
        "srlimit": "3",
        "srnamespace": "0",
    }
    try:
        data = _get(API + "?" + urllib.parse.urlencode(params))
    except Exception:
        return None
    hits = ((data.get("query") or {}).get("search") or [])
    return hits[0]["title"] if hits else None


def search_character(character: str, game: str | None = None, limit: int = 8) -> list:
    """Portrait character images from the character's encyclopedia article."""
    from .base import Candidate

    query = f"{character} {game}" if game else character
    title = _search_page(query)
    if not title:
        return []
    try:
        images = _images_of(title)
    except Exception:
        return []
    out: list[Candidate] = []
    seen: set[str] = set()
    for img in images:
        w, h = img["width"], img["height"]
        if img["mime"] not in ("image/jpeg", "image/png"):
            continue
        if min(w, h) < 240 or h < 360:
            continue
        if h < w * 0.85:
            continue
        if img["url"] in seen:
            continue
        low = img["title"].lower()
        if any(word in low for word in ("logo", "icon", "symbol", "map", "commons-logo")):
            continue
        seen.add(img["url"])
        out.append(
            Candidate(
                url=img["url"],
                provider="wikipedia",
                page_url="https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
                caption=img["title"],
                license="fair-use / public encyclopedia media — analysis use only, never redistributed",
                width=w,
                height=h,
                extra={"title_score": 0.0, "view": "character"},
            )
        )
        if len(out) >= limit:
            break
    return out


def search_gameplay(title: str, limit: int = 10) -> list:
    from .base import Candidate

    out: list[Candidate] = []
    seen: set[str] = set()
    try:
        images = _images_of(title)
    except Exception:
        return []
    for img in images:
        w, h = img["width"], img["height"]
        if img["mime"] not in ("image/jpeg", "image/png"):
            continue
        if w < 480 or h < 260:
            continue
        if abs(w / h - 16 / 9) > 0.12:
            continue
        # Skip box art (portrait) and obvious icons.
        if h > w:
            continue
        if img["url"] in seen:
            continue
        seen.add(img["url"])
        out.append(
            Candidate(
                url=img["url"],
                provider="wikipedia",
                page_url="https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
                caption=img["title"],
                license="fair-use / public encyclopedia media — analysis use only, never redistributed",
                width=w,
                height=h,
            )
        )
        if len(out) >= limit:
            break
    return out

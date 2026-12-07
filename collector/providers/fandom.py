"""Zelda/Fandom-style wiki provider via the public MediaWiki API.

Community wikis keep large gameplay captures (1280x720 .. 1920x1080). They are
fair-use material: fetched into .cache/ for measurement only.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request

UA = "game-style-skill-forge/0.1 (style measurement research)"
DEFAULT_HOSTS = ["zelda.fandom.com"]

_STOP = {"the", "a", "an", "of", "and", "for", "to", "in", "edition", "legend", "zelda"}


def _tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", text.lower()) if t and t not in _STOP}


def _get(host: str, params: dict, timeout: int = 30) -> dict:
    url = f"https://{host}/api.php?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _query_variants(title: str, narrow: bool = True) -> list[str]:
    """Wide environment queries first; HUD-heavy "screenshot" queries only as filler."""
    parts = [p.strip() for p in re.split(r"[:：]", title) if p.strip()]
    base = parts[-1] if parts else title
    short = re.sub(r"\s*\(.*?\)", "", base)
    variants = [f"{short} landscape", f"{short} scenery", f"{short} plains", f"{short} field"]
    if not narrow:
        variants += [f"{short} screenshot", f"{title} screenshot"]
    seen, out = set(), []
    for v in variants:
        if v.lower() not in seen:
            seen.add(v.lower())
            out.append(v)
    return out


def _score_title(name: str, title: str) -> float:
    low = name.lower()
    score = 0.0
    for word, weight in (
        ("landscape", 1.0),
        ("field", 0.8),
        ("hills", 0.7),
        ("plateau", 0.6),
        ("forest", 0.6),
        ("view", 0.5),
        ("plains", 0.8),
        ("ridge", 0.6),
        ("valley", 0.6),
        ("lake", 0.5),
        ("screenshot", 0.05),
        ("stable", 0.4),
    ):
        if word in low:
            score += weight
    if any(
        bad in low
        for bad in ("map", "icon", "logo", "artwork", "render", "text", "ui", "concept", "cutscene", "bomb", "battle", "menu", "interior", "indoor", "cave")
    ):
        score -= 1.0
    if _tokens(title) & _tokens(name):
        score += 0.2
    return score


def search_gameplay(title: str, limit: int = 12, host: str | None = None, narrow: bool = True) -> list:
    from .base import Candidate

    hosts = [host] if host else DEFAULT_HOSTS
    out: list[Candidate] = []
    seen: set[str] = set()
    for host_name in hosts:
        for query in _query_variants(title, narrow=narrow):
            params = {
                "action": "query",
                "format": "json",
                "generator": "search",
                "gsrsearch": query,
                "gsrnamespace": "6",
                "gsrlimit": "25",
                "prop": "imageinfo",
                "iiprop": "url|size|extmetadata",
            }
            try:
                data = _get(host_name, params)
            except Exception:
                continue
            pages = (data.get("query") or {}).get("pages") or {}
            ranked = []
            for page in pages.values():
                info = (page.get("imageinfo") or [{}])[0]
                url = info.get("url", "")
                key = url.split("?")[0]
                w, h = int(info.get("width") or 0), int(info.get("height") or 0)
                if not url or key in seen:
                    continue
                if w < 1100 or h < 600 or h > w:
                    continue
                if abs(w / h - 16 / 9) > 0.09:
                    continue
                meta = info.get("extmetadata") or {}
                license_name = (meta.get("LicenseShortName") or {}).get("value", "fair use (wiki)")
                ranked.append((_score_title(page["title"], title), page["title"], url, w, h, license_name))
            ranked.sort(reverse=True)
            for score, name, url, w, h, lic in ranked:
                key = url.split("?")[0]
                if key in seen:
                    continue
                seen.add(key)
                out.append(
                    Candidate(
                        url=url,
                        provider="fandom-wiki",
                        page_url=f"https://{host_name}/wiki/{urllib.parse.quote(name.replace(' ', '_'))}",
                        caption=name,
                        license=f"{lic} — analysis use only, never redistributed",
                        width=w,
                        height=h,
                        extra={"title_score": score},
                    )
                )
                if len(out) >= limit:
                    return out
    return out

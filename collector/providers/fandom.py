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


# --------------------------------------------------------------------------
# Character references
# --------------------------------------------------------------------------

_CHARACTER_POSITIVE = (
    ("full body", 1.1),
    ("artwork", 1.0),
    ("render", 0.9),
    ("official", 0.7),
    ("model", 0.6),
    ("standing", 0.6),
    ("outfit", 0.5),
    ("clothes", 0.4),
    ("character", 0.3),
    ("pose", 0.2),
)

_CHARACTER_NEGATIVE = (
    "concept",  # painted, not a shaded model — useful but weaker evidence
    "unused",
    "amiibo",
    "figure",
    "statue",
    "trophy",
    "icon",
    "logo",
    "map",
    "banner",
    "card",
    "wallpaper",
    "wallpaper",
    "sprite",
    "cosplay",
    "mod",
    "emoji",
    "sticker",
    "disambig",
)


def _game_tokens(game: str | None) -> tuple[set[str], str]:
    """Significant tokens of the game title plus its fan abbreviation (BotW)."""
    if not game:
        return set(), ""
    parts = [p.strip() for p in re.split(r"[:：]", game) if p.strip()]
    base = parts[-1] if parts else game
    stop = {"the", "a", "an", "of", "and", "for", "to", "in", "edition", "remake", "legend", "zelda"}
    words = [w for w in re.split(r"[^a-z0-9]+", base.lower()) if w]
    abbr = "".join(w[0] for w in words)
    return set(words) - stop, abbr


def _game_match(name: str, game: str | None) -> bool:
    if not game:
        return False
    game_tokens, abbr = _game_tokens(game)
    compact = re.sub(r"[^a-z0-9]", "", name.lower())
    if abbr and len(abbr) >= 3 and abbr in compact:
        return True
    return bool(game_tokens & _tokens(name))


def _character_score(name: str, character: str, game: str | None = None) -> float:
    low = name.lower()
    score = 0.0
    for word, weight in _CHARACTER_POSITIVE:
        if word in low:
            score += weight
    for word in _CHARACTER_NEGATIVE:
        if word in low:
            score -= 0.45 if word == "concept" else 1.2
    char_tokens = _tokens(character)
    if char_tokens and char_tokens <= _tokens(name):
        score += 0.8
    elif char_tokens & _tokens(name):
        score += 0.2

    # A reference has to come from *this* game: "HWL Toon Link" is Link, but a
    # different game's shading. Fan abbreviations count as a match.
    game_tokens, abbr = _game_tokens(game)
    title_tokens = _tokens(name)
    compact = re.sub(r"[^a-z0-9]", "", low)
    if abbr and len(abbr) >= 3 and abbr in compact:
        score += 1.5
    elif game_tokens and game_tokens <= title_tokens:
        score += 1.6
    elif game_tokens & title_tokens:
        score += 0.9
    elif game:
        score -= 0.9
    return score


def guess_hosts(game: str) -> list[str]:
    """Best-effort wiki hosts for a game title (no network call)."""
    low = game.lower()
    hosts: list[str] = []
    if "zelda" in low:
        hosts.append("zelda.fandom.com")
    stop = {"the", "a", "an", "of", "and", "for", "to", "in", "edition", "legend", "remake"}
    words = [w for w in re.split(r"[^a-z0-9]+", low) if w and w not in stop]
    for n in (2, 1):
        if len(words) >= n:
            host = "".join(words[:n]) + ".fandom.com"
            if host not in hosts:
                hosts.append(host)
    return hosts


def _character_queries(character: str, game: str | None) -> list[str]:
    short = ""
    if game:
        parts = [p.strip() for p in re.split(r"[:：]", game) if p.strip()]
        short = re.sub(r"\s*\(.*?\)", "", parts[-1] if parts else game)
    variants = []
    if short:
        variants += [f"{character} {short} artwork", f"{character} {short} model"]
    variants += [
        f"{character} artwork",
        f"{character} full body",
        f"{character} render",
        f"{character} outfit",
    ]
    seen, out = set(), []
    for v in variants:
        key = v.lower()
        if key not in seen:
            seen.add(key)
            out.append(v)
    return out


def search_character(
    character: str,
    game: str | None = None,
    limit: int = 12,
    host: str | None = None,
) -> list:
    """Full-body / close-up character references from a MediaWiki gallery.

    Character art is portrait, so the 16:9 filter of ``search_gameplay`` cannot
    be reused. Candidates are ranked by filename evidence (full body, artwork,
    render) and filtered against logos, icons, figures and maps.
    """
    from .base import Candidate

    hosts = [host] if host else (guess_hosts(game or "") or DEFAULT_HOSTS)
    out: list[Candidate] = []
    seen: set[str] = set()
    for host_name in hosts:
        for query in _character_queries(character, game):
            params = {
                "action": "query",
                "format": "json",
                "generator": "search",
                "gsrsearch": query,
                "gsrnamespace": "6",
                "gsrlimit": "40",
                "prop": "imageinfo",
                "iiprop": "url|size|extmetadata|mime",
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
                mime = info.get("mime", "")
                if not url or key in seen:
                    continue
                if mime not in ("image/png", "image/jpeg", "image/webp"):
                    continue
                if min(w, h) < 240 or h < 360:
                    continue
                if h < w * 0.85:  # portrait / near-square only: a standing figure
                    continue
                # The file has to be about *this* character: without this, a
                # "Zelda artwork" from the same wiki reads as a Link reference.
                char_tokens = _tokens(character)
                if char_tokens and not char_tokens <= _tokens(page["title"]):
                    continue
                meta = info.get("extmetadata") or {}
                license_name = (meta.get("LicenseShortName") or {}).get("value", "fair use (wiki)")
                ranked.append(
                    (
                        _character_score(page["title"], character, game),
                        page["title"],
                        url,
                        w,
                        h,
                        license_name,
                        _game_match(page["title"], game),
                    )
                )
            ranked.sort(reverse=True)
            for score, name, url, w, h, lic, matched in ranked:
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
                        extra={"title_score": score, "view": "character", "game_match": matched},
                    )
                )
    # Every query contributes before the cap is applied: the first query alone
    # ("<character> <game> artwork") would otherwise fill the budget with
    # concept art and crowd out the model renders.
    out.sort(key=lambda c: (not c.extra.get("game_match"), -float(c.extra.get("title_score", 0)), -(c.width * c.height)))
    matched = [c for c in out if c.extra.get("game_match")]
    rest = [c for c in out if not c.extra.get("game_match")]
    if len(matched) >= 4:
        out = matched + rest
    return out[:limit]

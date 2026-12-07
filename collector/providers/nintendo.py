"""Official store-front provider (Nintendo eShop product pages).

Renders the product page in headless Chromium because the gallery is client-side.
Only image URLs are returned here; the collector downloads the bytes itself.
"""
from __future__ import annotations

import re
import urllib.parse

NINTENDO_SEARCH = "https://www.nintendo.com/us/search/?q={query}"

# Words that mark merchandise, not software screenshots.
_NOISE = {
    "amiibo",
    "plush",
    "vinyl",
    "boxset",
    "soundtrack",
    "poster",
    "shirt",
    "guide",
    "book",
    "creating",
    "champion",
    "shield",
    "replica",
    "figure",
    "dlc",
    "expansion",
    "pass",
}

_STOP = {"the", "a", "an", "of", "and", "for", "to", "in", "edition"}


def _tokens(text: str) -> list[str]:
    return [t for t in re.split(r"[^a-z0-9]+", text.lower()) if t and t not in _STOP]


def score_product_url(url: str, title: str) -> float:
    """Rank a /store/products/ URL against the game title."""
    slug = urllib.parse.urlparse(url).path.rstrip("/").split("/")[-1]
    slug_tokens = set(_tokens(slug))
    title_tokens = set(_tokens(title))
    if not title_tokens:
        return 0.0
    hits = len(slug_tokens & title_tokens)
    score = hits / len(title_tokens)
    score -= 0.5 * len(slug_tokens & _NOISE)
    # Software entries end with "-switch" and carry a software id path.
    if slug.endswith("-switch") or re.search(r"-700[157]\d{11,}-switch$", slug):
        score += 0.15
    if not slug.endswith("switch"):
        score -= 0.1
    return score


def _browser():
    from pipeline.browser import browser_page

    return browser_page()


def find_product_url(title: str, timeout_ms: int = 60000) -> str | None:
    query = urllib.parse.quote_plus(title)
    with _browser() as page:
        page.goto(NINTENDO_SEARCH.format(query=query), wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(4500)
        links = page.eval_on_selector_all("a", "els => els.map(e => e.href)")
    links = sorted({l.split("?")[0] for l in links if "/store/products/" in l})
    ranked = sorted(((score_product_url(l, title), l) for l in links), reverse=True)
    if not ranked or ranked[0][0] <= 0.2:
        return None
    best_score, best_url = ranked[0]
    if best_score < 0.6:
        return None
    return best_url


def _to_jpeg(url: str) -> str:
    """Ask Cloudinary for a JPEG instead of f_auto (AVIF/WebP varies by client)."""
    return url.replace("/f_auto/", "/f_jpg/")


def _software_id(url: str) -> str:
    m = re.search(r"store/software/([^/]+)/([^/]+)/", url)
    return m.group(2) if m else ""


def _title_match(alt: str, title: str) -> bool:
    alt_tokens = set(_tokens(re.sub(r"[\u2122\u00ae]", " ", alt)))
    title_tokens = set(_tokens(title))
    if not title_tokens:
        return False
    return len(alt_tokens & title_tokens) / len(title_tokens) >= 0.6


def collect(title: str, product_url: str | None = None, max_images: int = 16) -> list:
    from collections import Counter

    from .base import Candidate

    product_url = product_url or find_product_url(title)
    if not product_url:
        return []

    with _browser() as page:
        page.goto(product_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)
        imgs = page.eval_on_selector_all(
            "img",
            "els => els.map(e => ({src: e.currentSrc || e.src, w: e.naturalWidth, h: e.naturalHeight, alt: e.alt || ''}))",
        )

    # The page mixes a cross-promo carousel and merchandise with the actual
    # gallery. Keep the software id that the titled gallery images belong to.
    votes: Counter[str] = Counter()
    for img in imgs:
        src = (img.get("src") or "").split("?")[0]
        if "store/software/" in src and _title_match(img.get("alt") or "", title):
            votes[_software_id(src)] += 1
    target_id = votes.most_common(1)[0][0] if votes else ""

    seen: set[str] = set()
    out: list[Candidate] = []
    for img in imgs:
        src = (img.get("src") or "").split("?")[0]
        if "assets.nintendo.com" not in src:
            continue
        if "/Video/posters/" in src or "Global%20Nav" in src or "/Marketing/" in src:
            continue
        if "store/software/" not in src:
            continue
        if target_id and _software_id(src) != target_id:
            continue
        w, h = int(img.get("w") or 0), int(img.get("h") or 0)
        if w < 640 or h < 360:
            continue
        if abs(w / h - 16 / 9) > 0.06:
            continue
        key = src.rsplit("/", 1)[-1][:32]
        if key in seen:
            continue
        seen.add(key)
        out.append(
            Candidate(
                url=_to_jpeg(src),
                provider="nintendo-store",
                page_url=product_url,
                caption=img.get("alt") or "",
                license="official promotional screenshot — analysis use only, never redistributed",
                width=w,
                height=h,
            )
        )
        if len(out) >= max_images:
            break
    return out

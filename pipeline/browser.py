"""Headless Chromium plumbing shared by the collector and the verifier.

Playwright needs a browser build and, on minimal Linux images, a few X/NSS
shared libraries. Both can be provided out-of-tree; we detect the conventional
locations without hard-coding this machine's paths:

  * ``PLAYWRIGHT_BROWSERS_PATH`` — otherwise ``~/.cache/ms-playwright``
  * ``CHROMIUM_LIBS_PATH``       — otherwise ``~/.local/chromium-libs/usr/lib/x86_64-linux-gnu``

Run ``python -m pipeline.doctor`` to see what is missing.
"""
from __future__ import annotations

import contextlib
import os
import shutil
from pathlib import Path

DEFAULT_ARGS = [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--force-color-profile=srgb",
    "--hide-scrollbars",
    "--mute-audio",
]

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _prepend_env(name: str, value: str) -> None:
    current = os.environ.get(name, "")
    parts = [p for p in current.split(os.pathsep) if p]
    if value not in parts:
        parts.insert(0, value)
    os.environ[name] = os.pathsep.join(parts)


def prepare_environment() -> dict:
    """Make Playwright's browser and its system libs findable."""
    info: dict[str, str | None] = {"browsers_path": None, "libs_path": None}

    if not os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
        default = Path.home() / ".cache" / "ms-playwright"
        if default.is_dir():
            os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(default)
    info["browsers_path"] = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")

    libs = os.environ.get("CHROMIUM_LIBS_PATH") or str(
        Path.home() / ".local" / "chromium-libs" / "usr" / "lib" / "x86_64-linux-gnu"
    )
    if Path(libs).is_dir():
        os.environ.setdefault("CHROMIUM_LIBS_PATH", libs)
        _prepend_env("LD_LIBRARY_PATH", libs)
        info["libs_path"] = libs
    return info


@contextlib.contextmanager
def browser_page(width: int = 1440, height: int = 1000, device_scale: float = 1.0):
    """Yield a Chromium page; closes the browser on exit."""
    prepare_environment()
    from playwright.sync_api import sync_playwright

    pw = sync_playwright().start()
    browser = None
    try:
        browser = pw.chromium.launch(args=DEFAULT_ARGS)
        context = browser.new_context(
            viewport={"width": width, "height": height},
            device_scale_factor=device_scale,
            user_agent=USER_AGENT,
            locale="en-US",
        )
        page = context.new_page()
        yield page
    finally:
        with contextlib.suppress(Exception):
            if browser is not None:
                browser.close()
        with contextlib.suppress(Exception):
            pw.stop()


def chromium_available() -> tuple[bool, str]:
    """Return (ok, detail) without raising."""
    prepare_environment()
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=DEFAULT_ARGS)
            version = browser.version
            browser.close()
        return True, version
    except Exception as exc:  # pragma: no cover - environment specific
        return False, f"{type(exc).__name__}: {exc}"


def has_command(name: str) -> bool:
    return shutil.which(name) is not None

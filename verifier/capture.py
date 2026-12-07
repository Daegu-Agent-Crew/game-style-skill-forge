"""Render a generated skill's harness and capture it with headless Chromium."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.browser import browser_page  # noqa: E402


def capture(page_path: str | Path, out_png: str | Path, width: int = 1280, height: int = 720, timeout_ms: int = 30000) -> dict:
    page_path = Path(page_path).resolve()
    if not page_path.exists():
        raise FileNotFoundError(f"harness page not found: {page_path}")
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)

    errors: list[str] = []
    console: list[dict] = []
    started = time.time()

    with browser_page(width=width, height=height) as page:
        page.on("console", lambda msg: console.append({"type": msg.type, "text": msg.text}) if msg.type in ("error", "warning") else None)
        page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))
        page.goto(page_path.as_uri(), wait_until="load", timeout=timeout_ms)
        page.wait_for_function("window.__harnessReady === true", timeout=timeout_ms)
        page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
        info = page.evaluate("window.__harnessInfo || {}")
        harness_error = page.evaluate("window.__harnessError || null")
        if harness_error:
            errors.append(f"harness: {harness_error}")
        page.screenshot(path=str(out_png), animations="disabled")

    report = {
        "page": str(page_path),
        "screenshot": str(out_png),
        "width": width,
        "height": height,
        "elapsed_ms": int((time.time() - started) * 1000),
        "errors": errors,
        "console": console,
        "harness": info,
    }
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Capture a style harness page.")
    ap.add_argument("--page", required=True, help="Path to scripts/harness.html")
    ap.add_argument("--out", required=True, help="Screenshot output path")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--report", default=None, help="Write capture report JSON here")
    args = ap.parse_args(argv)

    report = capture(args.page, args.out, args.width, args.height)
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("screenshot", "width", "height", "elapsed_ms", "errors")}, indent=2))
    return 0 if not report["errors"] else 1


if __name__ == "__main__":
    sys.exit(main())

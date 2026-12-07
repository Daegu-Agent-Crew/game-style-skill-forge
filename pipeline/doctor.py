"""`python -m pipeline.doctor` — report whether browser rendering can run here."""
from __future__ import annotations

import json
import sys

from .browser import chromium_available, prepare_environment


def main() -> int:
    info = prepare_environment()
    ok, detail = chromium_available()
    report = {
        "browsers_path": info.get("browsers_path"),
        "chromium_libs": info.get("libs_path"),
        "chromium_ok": ok,
        "chromium_detail": detail,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

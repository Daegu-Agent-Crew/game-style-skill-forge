#!/usr/bin/env python3
"""gallery/ 아래 4계층 스킬 패키지가 자기 선언(skill.json)과 맞는지 검사한다.

- skill.json 이 없거나 깨졌으면 실패
- skill.json `files` 에 적힌 파일이 실제로 없으면 실패
- verification.json 이 있으면 JSON 으로 읽히는지 확인
"""
from __future__ import annotations

import json
import pathlib
import sys


def main() -> int:
    root = pathlib.Path(__file__).resolve().parents[1] / "gallery"
    if not root.exists():
        print("gallery 없음 — skip")
        return 0

    problems: list[str] = []
    slugs = sorted(p for p in root.iterdir() if p.is_dir())
    for slug in slugs:
        meta = slug / "skill.json"
        if not meta.exists():
            problems.append(f"{slug.name}: skill.json 없음")
            continue
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"{slug.name}: skill.json 파싱 실패 ({exc})")
            continue
        for rel in data.get("files", []):
            if not (slug / rel).exists():
                problems.append(f"{slug.name}: {rel} 누락")
        verification = slug / "verification.json"
        if verification.exists():
            try:
                json.loads(verification.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                problems.append(f"{slug.name}: verification.json 파싱 실패 ({exc})")

    print(f"검사한 스킬 패키지: {len(slugs)}개 ({', '.join(s.name for s in slugs) or '없음'})")
    if problems:
        print("\n".join(problems))
        return 1
    print("GALLERY_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""gallery/ 아래 4계층 스킬 패키지가 자기 선언(skill.json)과 맞는지 검사한다.

- skill.json 이 없거나 깨졌으면 실패
- skill.json `files` 에 적힌 파일이 실제로 없으면 실패
- verification.json 이 있으면 JSON 으로 읽히는지 확인
- prompts/ 가 있으면 prompts.json 스키마(스타일 잠금·네거티브·팔레트·4개 카테고리)를 확인
"""
from __future__ import annotations

import json
import pathlib
import sys

CATEGORIES = ("character", "items", "ui_elements", "environment")
PROMPT_DOCS = ("character.md", "items.md", "ui_elements.md", "environment.md")


def check_prompts(slug: pathlib.Path, problems: list[str]) -> None:
    folder = slug / "prompts"
    if not folder.exists():
        return
    data_path = folder / "prompts.json"
    if not data_path.exists():
        problems.append(f"{slug.name}: prompts/prompts.json 없음")
        return
    try:
        data = json.loads(data_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        problems.append(f"{slug.name}: prompts/prompts.json 파싱 실패 ({exc})")
        return

    for key in ("schema", "style_lock", "negative_prompt", "palette_hex", "categories"):
        if key not in data:
            problems.append(f"{slug.name}: prompts.json 에 `{key}` 없음")
    lock = data.get("style_lock") or {}
    if not (lock.get("text") or "").strip():
        problems.append(f"{slug.name}: prompts.json style_lock.text 가 비었음")
    if not isinstance(data.get("palette_hex"), dict) or not data.get("palette_hex"):
        problems.append(f"{slug.name}: prompts.json palette_hex 가 비었음")

    categories = data.get("categories") or {}
    for name in CATEGORIES:
        entries = categories.get(name)
        if not entries:
            problems.append(f"{slug.name}: prompts.json categories.{name} 없음")
            continue
        for entry in entries:
            eid = entry.get("id") or "?"
            if not (entry.get("prompt") or "").strip():
                problems.append(f"{slug.name}: prompts.json {eid} prompt 비었음")
            if not (entry.get("negative_prompt") or "").strip():
                problems.append(f"{slug.name}: prompts.json {eid} negative_prompt 비었음")

    for name in PROMPT_DOCS:
        doc = folder / name
        if not doc.exists():
            problems.append(f"{slug.name}: prompts/{name} 없음")
            continue
        text = doc.read_text(encoding="utf-8")
        if "{{" in text:
            problems.append(f"{slug.name}: prompts/{name} 에 미치환 플레이스홀더")
    listed = set((data.get("palette_hex") or {}).values())
    if listed:
        for name in PROMPT_DOCS:
            doc = folder / name
            if not doc.exists():
                continue
            text = doc.read_text(encoding="utf-8")
            if not any(hexv.lower() in text.lower() for hexv in listed):
                problems.append(f"{slug.name}: prompts/{name} 에 팔레트 hex 반영 없음")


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
        check_prompts(slug, problems)

    print(f"검사한 스킬 패키지: {len(slugs)}개 ({', '.join(s.name for s in slugs) or '없음'})")
    if problems:
        print("\n".join(problems))
        return 1
    print("GALLERY_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())

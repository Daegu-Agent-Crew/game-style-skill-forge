#!/usr/bin/env python3
"""export_failure_trace.py — 검증 실패를 '운영 메모리' 레코드로 승격하는 내보내기/집계기.

이 저장소(2층, 스킬 생산)와 실행 계층(3층, game-studio-infra)의 검증 실패는
`team-memory-kit`(1층, 범용 도구)에 커밋하지 않는다. 이 스크립트는 실패를 모아
노이즈를 걸러 낸 뒤, 설정 가능한 운영 메모리 저장소(기본 agent_builder_public)에
`memory-ingest --source-type failure-trace`로 넣을 수 있는 레코드와 실행 계획만 만든다.

파이프라인
  1. 관측  gallery/<slug>/verification.json(.failed)  ·  --qa-report <실행 계층 QA 리포트>
  2. 필터  해결 동반 케이스만 승격(기본) / 동일 signature 기준 중복 제거 / 일·배치 집계
  3. 산출  export.json · records/*.md · ingest-plan.json   (원본 로그는 저장소에 커밋하지 않음)

규격 문서: docs/failure-trace-contract.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

VERSION = "1.0.0"
SCHEMA = "failure-trace-export/1"
CONTRACT_PATH = "docs/failure-trace-contract.md"

SOURCE_FORGE = "forge-verify"
SOURCE_QA = "infra-qa"
SOURCE_LABEL = {SOURCE_FORGE: "스타일 검증", SOURCE_QA: "QA 런타임"}

DEFAULT_TARGET_REPO = "Daegu-Agent-Crew/agent_builder_public"
DEFAULT_TARGET_PATH = "context/records/projects/game-style-skill-forge"
DEFAULT_PROJECT = "game-style-skill-forge"
DEFAULT_DOMAIN = "style-verification"
FORBIDDEN_TARGET_TOKENS = ("team-memory-kit",)

MODES = ("resolved", "aggregate")
WINDOWS = ("batch", "daily")

# (source, check) -> (사람이 읽는 이름, 기본 방향, 규칙 문장 틀)
CHECK_META: dict[tuple[str, str], tuple[str, str, str]] = {
    (SOURCE_FORGE, "palette_de_mean"): (
        "팔레트 평균 ΔE",
        "max",
        "렌더 팔레트가 대상 팔레트에서 평균 ΔE {limit} 이내가 되게 하라 — 팔레트 값만 옮기지 말고 톤 커브·노출까지 맞춘다.",
    ),
    (SOURCE_FORGE, "palette_de_p90"): (
        "팔레트 ΔE p90",
        "max",
        "팔레트 ΔE 90백분위가 {limit} 이내가 되게 하라 — 소면적 강조색이 아니라 화면 대부분의 색이 대상과 붙어야 한다.",
    ),
    (SOURCE_FORGE, "region_de_max"): (
        "영역별 최대 ΔE",
        "max",
        "하늘·중경·지면 영역별 ΔE 최대 {limit} 이내를 유지하라 — 초과한 영역의 안개색·지면색만 국소 보정한다.",
    ),
    (SOURCE_FORGE, "accent_de"): (
        "강조색 ΔE",
        "max",
        "UI·이펙트 강조색 ΔE가 {limit} 이내가 되게 하라 — 강조색은 대상 팩의 accent 값을 그대로 쓴다.",
    ),
    (SOURCE_FORGE, "luminance_diff"): (
        "평균 휘도 차",
        "max",
        "렌더 평균 휘도가 대상과 {limit} 이내로 붙게 하라 — 키 라이트 세기와 노출로 맞춘다.",
    ),
    (SOURCE_FORGE, "saturation_diff"): (
        "평균 채도 차",
        "max",
        "렌더 평균 채도가 대상과 {limit} 이내로 붙게 하라 — 채도만 만지지 말고 안개·재질 반사까지 함께 본다.",
    ),
    (SOURCE_FORGE, "hist_l1"): (
        "히스토그램 L1 거리",
        "max",
        "휘도 히스토그램 L1 거리를 {limit} 이내로 유지하라 — 밝은 영역·어두운 영역의 면적 비를 대상 화면과 맞춘다.",
    ),
    (SOURCE_FORGE, "contrast_ratio"): (
        "대비비",
        "range",
        "렌더 대비비를 대상 대비비의 {limit} 배 범위 안에 두라 — 셀 밴드 수와 그림자 최저 휘도로 조정한다.",
    ),
    (SOURCE_FORGE, "console_errors"): (
        "콘솔 에러",
        "max",
        "하네스 렌더에서 콘솔 에러 0을 유지하라 — PASS 이전에 에러 로그부터 비운다.",
    ),
    (SOURCE_FORGE, "verification"): (
        "검증 실패(세부 체크 없음)",
        "status",
        "verification.json에 실패 체크가 비어 있으면 실패 사유를 먼저 채워라 — 사유 없는 실패는 학습할 수 없다.",
    ),
    (SOURCE_QA, "maxDrawCalls"): (
        "드로우콜 상한",
        "max",
        "프레임 드로우콜을 {limit} 이하로 유지하라 — 머티리얼·지오메트리 병합으로 줄이고, 0은 검은 화면이므로 별도 실패로 본다.",
    ),
}

_FAIL = object()


class ExportError(RuntimeError):
    """설정·입력 오류 (사용법 문제)."""


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ExportError(f"{path}: 파일이 없다") from exc
    except json.JSONDecodeError as exc:
        raise ExportError(f"{path}: JSON 파싱 실패 ({exc})") from exc


def parse_time(value, *, where: str):
    if not value:
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ExportError(f"{where}: 시각 형식이 아니다 ({value})") from exc
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def iso(moment: datetime | None) -> str | None:
    return moment.isoformat().replace("+00:00", "Z") if moment else None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def sanitize_ident(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "-", str(text)).strip("-.")
    return cleaned or "unknown"


def make_signature(rule_id: str, direction: str, limit) -> str:
    payload = "|".join([rule_id, direction, json.dumps(limit, sort_keys=True, ensure_ascii=False)])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def infer_direction(limit) -> str:
    if isinstance(limit, list) and len(limit) == 2:
        return "range"
    if isinstance(limit, (int, float)):
        return "max"
    return "status"


def check_meta(source: str, check: str) -> tuple[str, str, str]:
    return CHECK_META.get(
        (source, check),
        (
            check,
            "max",
            "{check} 값을 한계 {limit} 이내로 유지하라 — 같은 조건이 반복되면 검증 파라미터를 의심한다.",
        ),
    )


def new_event(
    *,
    source: str,
    slug: str,
    check: str,
    value,
    limit,
    observed: datetime | None,
    record_path: str,
    direction: str | None = None,
) -> dict:
    check_id = sanitize_ident(check)
    rule_id = f"{source}.{check_id}"
    direction = direction or infer_direction(limit)
    return {
        "source": source,
        "slug": slug,
        "check": check_id,
        "rule_id": rule_id,
        "direction": direction,
        "value": value,
        "limit": limit,
        "observed_at": iso(observed),
        "_observed": observed,
        "record_path": record_path,
        "signature": make_signature(rule_id, direction, limit),
        "reason": describe_failure(check_id, value, limit, direction),
        "resolved": None,
    }


def fmt_value(value) -> str:
    if isinstance(value, float):
        return f"{value:.4g}"
    if isinstance(value, list):
        return "[" + ", ".join(fmt_value(item) for item in value) + "]"
    return str(value)


def describe_failure(check: str, value, limit, direction: str) -> str:
    if direction == "status":
        return f"{check} 실패 (세부 체크 없음)"
    if direction == "range" and isinstance(limit, list):
        return f"{check}={fmt_value(value)} (허용 {fmt_value(limit[0])}~{fmt_value(limit[1])})"
    return f"{check}={fmt_value(value)} > 한계 {fmt_value(limit)}"


# ------------------------------------------------------------------ 관측


def collect_forge_events(root: Path, warnings: list[str]) -> tuple[list[dict], dict, list[dict]]:
    gallery = root / "gallery"
    events: list[dict] = []
    passes: dict[str, list[dict]] = {}
    sources: list[dict] = []
    if not gallery.is_dir():
        warnings.append(f"{gallery}: gallery/ 디렉터리가 없어 관측 0건 (QA 리포트만 쓰는 경우 정상)")
        return events, passes, sources
    for slug_dir in sorted((p for p in gallery.iterdir() if p.is_dir()), key=lambda p: p.name):
        slug = slug_dir.name
        for filename in ("verification.json", "verification.json.failed"):
            path = slug_dir / filename
            if not path.is_file():
                continue
            data = read_json(path)
            rel = path.relative_to(root).as_posix()
            sources.append({"kind": f"{SOURCE_FORGE}-record", "path": rel, "sha256": sha256_file(path)})
            observed = parse_time(data.get("verified_at"), where=rel)
            if observed is None:
                warnings.append(f"{rel}: verified_at이 없어 1970-01-01로 둔다")
                observed = datetime(1970, 1, 1, tzinfo=timezone.utc)
            if data.get("passed") is True:
                passes.setdefault(slug, []).append(
                    {
                        "record_path": rel,
                        "passed_at": iso(observed),
                        "_passed": observed,
                        "score": data.get("score"),
                    }
                )
                continue
            failing = [c for c in (data.get("checks") or []) if c.get("ok") is False]
            if not failing:
                events.append(
                    new_event(
                        source=SOURCE_FORGE,
                        slug=slug,
                        check="verification",
                        value=data.get("score"),
                        limit=0,
                        observed=observed,
                        record_path=rel,
                        direction="status",
                    )
                )
                continue
            for check in failing:
                events.append(
                    new_event(
                        source=SOURCE_FORGE,
                        slug=slug,
                        check=str(check.get("name") or "unnamed"),
                        value=check.get("value"),
                        limit=check.get("limit"),
                        observed=observed,
                        record_path=rel,
                    )
                )
    return events, passes, sources


def collect_qa_events(reports: list[Path], root: Path, warnings: list[str]):
    events: list[dict] = []
    sources: list[dict] = []
    for path in reports:
        data = read_json(path)
        rel = path.relative_to(root).as_posix() if root in path.parents else str(path)
        sources.append({"kind": f"{SOURCE_QA}-report", "path": rel, "sha256": sha256_file(path)})
        app = str(data.get("app") or data.get("slug") or path.stem)
        observed = parse_time(
            data.get("generated_at") or data.get("observed_at"), where=rel
        )
        if observed is None:
            warnings.append(f"{rel}: generated_at이 없어 1970-01-01로 둔다")
            observed = datetime(1970, 1, 1, tzinfo=timezone.utc)
        checks = data.get("checks") or data.get("failures") or []
        if not checks:
            raise ExportError(f"{rel}: checks/failures 목록이 비었다")
        for check in checks:
            name = str(check.get("name") or check.get("metric") or "unnamed")
            direction = check.get("direction") or infer_direction(check.get("limit"))
            value, limit = check.get("value"), check.get("limit")
            ok = check.get("ok")
            if ok is None:
                ok = not is_breach(value, limit, direction)
            if ok:
                continue
            events.append(
                new_event(
                    source=SOURCE_QA,
                    slug=app,
                    check=name,
                    value=value,
                    limit=limit,
                    observed=observed,
                    record_path=rel,
                    direction=direction,
                )
            )
    return events, sources


def is_breach(value, limit, direction: str) -> bool:
    try:
        if direction == "max":
            return float(value) > float(limit)
        if direction == "min":
            return float(value) < float(limit)
        if direction == "range" and isinstance(limit, list):
            return not (float(limit[0]) <= float(value) <= float(limit[1]))
    except (TypeError, ValueError):
        return True
    return True


# --------------------------------------------------------------- 해결 판정


def load_resolutions(path: Path | None) -> list[dict]:
    if path is None:
        return []
    data = read_json(path)
    entries = data.get("entries") if isinstance(data, dict) else data
    if not isinstance(entries, list):
        raise ExportError(f"{path}: entries 배열이 필요하다")
    for entry in entries:
        if entry.get("status") not in (None, "resolved"):
            raise ExportError(f"{path}: status는 resolved만 지원한다 ({entry.get('status')})")
    return entries


def apply_resolutions(
    events: list[dict], passes: dict[str, list[dict]], ledger: list[dict], warnings: list[str]
) -> None:
    by_signature: dict[str, dict] = {}
    by_rule: dict[str, list[dict]] = {}
    for entry in ledger:
        if entry.get("signature"):
            by_signature[str(entry["signature"])] = entry
        elif entry.get("rule_id"):
            by_rule.setdefault(str(entry["rule_id"]), []).append(entry)
        else:
            raise ExportError("resolutions 항목에는 signature 또는 rule_id가 필요하다")

    for event in events:
        entry = by_signature.get(event["signature"])
        if entry is None:
            candidates = [
                item
                for item in by_rule.get(event["rule_id"], [])
                if not item.get("slug") or item.get("slug") == event["slug"]
            ]
            entry = candidates[0] if candidates else None
        if entry is not None:
            event["resolved"] = {
                "kind": "ledger",
                "resolved_at": entry.get("resolved_at"),
                "workaround": entry.get("workaround") or "",
                "rule": entry.get("rule") or "",
                "evidence": entry.get("evidence") or "",
                "rule_source": "ledger",
            }
            continue
        later = [
            item
            for item in passes.get(event["slug"], [])
            if event["_observed"] and item["_passed"] > event["_observed"]
        ]
        if later:
            latest = max(later, key=lambda item: item["_passed"])
            hint = check_meta(event["source"], event["check"])[2]
            event["resolved"] = {
                "kind": "later-pass",
                "resolved_at": latest["passed_at"],
                "workaround": f"같은 팩을 다시 검증해 PASS ({latest['record_path']}, score {latest['score']})",
                "rule": render_rule(hint, event),
                "evidence": latest["record_path"],
                "rule_source": "derived",
            }
    if not ledger:
        warnings.append("해결 원장(resolutions)이 없어 자동 판정(later-pass)만 적용했다")


def render_rule(template: str, event: dict) -> str:
    limit = event.get("limit")
    if isinstance(limit, list):
        limit_text = "~".join(fmt_value(item) for item in limit)
        if event.get("direction") == "range":
            limit_text = f"{fmt_value(limit[0])}~{fmt_value(limit[1])}"
    else:
        limit_text = fmt_value(limit)
    try:
        return template.format(check=event["check"], limit=limit_text)
    except (KeyError, IndexError):
        return template


# ------------------------------------------------------------------ 집계


def window_key(observed: datetime | None, mode: str) -> str:
    if mode == "daily":
        return (observed or datetime(1970, 1, 1, tzinfo=timezone.utc)).strftime("%Y-%m-%d")
    return "batch"


def group_events(events: list[dict], window_mode: str) -> list[dict]:
    groups: dict[tuple[str, str], dict] = {}
    for event in events:
        key = (window_key(event["_observed"], window_mode), event["signature"])
        group = groups.get(key)
        if group is None:
            group = {
                "signature": event["signature"],
                "rule_id": event["rule_id"],
                "source": event["source"],
                "check": event["check"],
                "direction": event["direction"],
                "limit": event["limit"],
                "window": key[0],
                "occurrences": [],
            }
            groups[key] = group
        group["occurrences"].append(event)
        if event["resolved"]:
            group["occurrences"][-1]["resolved"] = event["resolved"]
    result = []
    for group in groups.values():
        occurrences = sorted(
            group["occurrences"],
            key=lambda e: (e["observed_at"] or "", e["slug"], e["record_path"]),
        )
        resolved = [event for event in occurrences if event.get("resolved")]
        group["occurrences"] = occurrences
        group["count"] = len(occurrences)
        group["slugs"] = sorted({event["slug"] for event in occurrences})
        group["first_seen"] = occurrences[0]["observed_at"]
        group["last_seen"] = occurrences[-1]["observed_at"]
        group["resolved_count"] = len(resolved)
        group["status"] = "resolved" if resolved else "open"
        group["resolution"] = resolved[-1]["resolved"] if resolved else None
        group["values"] = {
            "min": min((e["value"] for e in occurrences if isinstance(e["value"], (int, float))), default=None),
            "max": max((e["value"] for e in occurrences if isinstance(e["value"], (int, float))), default=None),
        }
        result.append(group)
    result.sort(key=lambda g: (g["window"], g["rule_id"], g["signature"]))
    return result


def decide_promotion(group: dict, mode: str, min_occurrences: int) -> str | None:
    if group["resolved_count"] > 0:
        return None
    if mode == "resolved":
        return "해결 동반 없음"
    if group["count"] < min_occurrences:
        return f"반복 {group['count']}회 < 최소 {min_occurrences}회"
    return None


# ------------------------------------------------------------------ 산출


def record_title(group: dict) -> str:
    label = SOURCE_LABEL.get(group["source"], group["source"])
    hint = check_meta(group["source"], group["check"])[0]
    if group["source"] == SOURCE_QA:
        where = ", ".join(group["slugs"])
        return f"[{label}] {where} {group['check']} 실패 — {group['count']}회"
    return (
        f"[{label}] {group['check']}({hint}) 한계 초과 — "
        f"{len(group['slugs'])}개 팩 · {group['count']}회"
    )


def record_rule(group: dict) -> tuple[str, str]:
    if group["resolution"] and group["resolution"].get("rule"):
        return group["resolution"]["rule"], group["resolution"].get("rule_source", "ledger")
    template = check_meta(group["source"], group["check"])[2]
    return render_rule(template, group), "derived"


def record_id_for(group: dict) -> str:
    return f"{group['window']}-{sanitize_ident(group['rule_id'])}-{group['signature'][:8]}"


def render_record(group: dict, rule: str, rule_source: str, record_id: str) -> str:
    label = SOURCE_LABEL.get(group["source"], group["source"])
    hint = check_meta(group["source"], group["check"])[0]
    resolution = group["resolution"] or {}
    lines = [
        f"# {record_title(group)}",
        "",
        f"- rule_id: `{group['rule_id']}`",
        f"- signature: `{group['signature']}`",
        f"- status: `{group['status']}`",
        f"- window: `{group['window']}`",
        f"- occurrences: {group['count']}회 / {len(group['slugs'])}개 대상 ({', '.join(group['slugs'])})",
        f"- first_seen: {group['first_seen']}",
        f"- last_seen: {group['last_seen']}",
        "",
        "## 증상",
        "",
        f"{label}에서 `{group['check']}`({hint})가 한계 `{fmt_value(group['limit'])}`를 넘었다. "
        f"관측값 범위 {fmt_value(group['values']['min'])}~{fmt_value(group['values']['max'])}.",
        "",
        "## 관측 원본",
        "",
        "| 대상 | 관측 시각 | 값 | 한계 | 기록 |",
        "|---|---|---|---|---|",
    ]
    for event in group["occurrences"]:
        lines.append(
            f"| {event['slug']} | {event['observed_at']} | {fmt_value(event['value'])} | "
            f"{fmt_value(event['limit'])} | `{event['record_path']}` |"
        )
    lines += ["", "## 해결", ""]
    if resolution:
        lines += [
            f"- 판정: {resolution.get('kind')} ({resolution.get('resolved_at')})",
            f"- 우회/수정: {resolution.get('workaround') or '—'}",
            f"- 근거: {resolution.get('evidence') or '—'}",
        ]
    else:
        lines.append("- 아직 해결 기록이 없다. 이 레코드는 반복 실패 집계(트리아지)이며 규칙 승격 전 단계다.")
    lines += ["", "## 규칙 후보", "", f"- {rule}", f"- rule_source: {rule_source}", ""]
    lines += [
        "## 경계",
        "",
        "이 기록은 하위 계층 검증 실패의 집계다. 원본 로그·렌더 산출물은 원 저장소에만 두고,",
        "team-memory-kit(범용 도구)에는 어떤 실패 로그도 커밋하지 않는다.",
        "",
        f"<!-- {record_id} · generated by scripts/export_failure_trace.py {VERSION} · {CONTRACT_PATH} -->",
        "",
    ]
    return "\n".join(lines)


def command_for(record: dict, plan: dict) -> str:
    parts = [
        "bin/memory-ingest",
        f"--project {plan['project']}",
        f"--member {plan['member']}",
        "--source-type failure-trace",
        f"--domain {record['domain']}",
        f"--rule \"{record['rule']}\"",
        f"--title \"{record['title']}\"",
        f"--source-ref {record['source_ref']}",
        record["body_file"],
    ]
    return " ".join(parts)


def guard_target(target_repo: str, target_path: str, out_dir: Path) -> None:
    joined = f"{target_repo} {target_path} {out_dir}".lower()
    for token in FORBIDDEN_TARGET_TOKENS:
        if token in joined:
            raise ExportError(
                f"제품 경계 위반: '{token}'은(는) 범용 도구 저장소다. 실패 로그는 운영 메모리 저장소"
                f"(--target-repo, 기본 {DEFAULT_TARGET_REPO})로만 내보낸다."
            )
    if not target_path or target_path.startswith("/"):
        raise ExportError("--target-path는 저장소 기준 상대 경로여야 한다")
    if out_dir.exists() and out_dir.is_file():
        raise ExportError(f"--out-dir이 파일이다: {out_dir}")


def build(args: argparse.Namespace) -> dict:
    root = Path(args.root).resolve()
    out_dir = Path(args.out_dir).resolve()
    guard_target(args.target_repo, args.target_path, out_dir)

    warnings: list[str] = []
    forge_events, passes, forge_sources = collect_forge_events(root, warnings)
    qa_events, qa_sources = collect_qa_events([Path(p).resolve() for p in args.qa_report], root, warnings)
    events = forge_events + qa_events
    ledger_path = Path(args.resolutions).resolve() if args.resolutions else None
    ledger = load_resolutions(ledger_path)

    if args.mode == "aggregate" and not events:
        pass
    if args.include_unresolved:
        warnings.append("--include-unresolved: 해결 없는 실패도 함께 승격한다(권장하지 않음)")
    apply_resolutions(events, passes, ledger, warnings)

    groups = group_events(events, args.window)
    records: list[dict] = []
    suppressed: list[dict] = []
    for group in groups:
        reason = decide_promotion(group, args.mode, args.min_occurrences)
        if args.include_unresolved and reason and group["resolved_count"] == 0:
            reason = None
        group["record_id"] = record_id_for(group)
        group["promoted"] = reason is None
        group["suppressed_reason"] = reason
        if reason is not None:
            suppressed.append(
                {
                    "record_id": group["record_id"],
                    "rule_id": group["rule_id"],
                    "signature": group["signature"],
                    "count": group["count"],
                    "reason": reason,
                }
            )
            continue
        rule, rule_source = record_rule(group)
        records.append(
            {
                "record_id": group["record_id"],
                "title": record_title(group),
                "rule": rule,
                "rule_source": rule_source,
                "status": group["status"],
                "window": group["window"],
                "signature": group["signature"],
                "rule_id": group["rule_id"],
                "occurrences": group["count"],
                "slugs": group["slugs"],
                "domain": args.domain if group["source"] == SOURCE_FORGE else args.qa_domain,
                "source_ref": f"{args.source_ref}{group['occurrences'][-1]['record_path']}",
                "body_file": f"records/{group['record_id']}.md",
            }
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    records_dir = out_dir / "records"
    records_dir.mkdir(exist_ok=True)
    for group in groups:
        if not group["promoted"]:
            continue
        rule, rule_source = record_rule(group)
        body = render_record(group, rule, rule_source, group["record_id"])
        (records_dir / f"{group['record_id']}.md").write_text(body, encoding="utf-8")

    plan = {
        "project": args.project,
        "member": args.member,
        "source_type": "failure-trace",
        "target": {
            "repo": args.target_repo,
            "path": args.target_path,
            "note": (
                "명령은 이 out-dir에서 실행한다(본문 경로가 상대 경로). memory-ingest는 대상 저장소 "
                "체크아웃에서 돌리고, 이 저장소에는 레코드 본문만 남긴다."
            ),
        },
        "records": records,
    }
    for record in records:
        record["command"] = command_for(record, plan)

    computed = [event["observed_at"] for event in events if event["observed_at"]]
    generated_at = args.generated_at or (max(computed) if computed else "1970-01-01T00:00:00Z")
    export = {
        "schema": SCHEMA,
        "exporter": {"name": "export_failure_trace", "version": VERSION, "contract": CONTRACT_PATH},
        "policy": {
            "mode": args.mode,
            "window": args.window,
            "min_occurrences": args.min_occurrences,
            "include_unresolved": bool(args.include_unresolved),
            "promote_resolved": True,
        },
        "boundary": {
            "target_repo": args.target_repo,
            "target_path": args.target_path,
            "forbidden_targets": list(FORBIDDEN_TARGET_TOKENS),
            "raw_logs_committed": False,
        },
        "generated_at": generated_at,
        "sources": sorted(forge_sources + qa_sources, key=lambda item: item["path"]),
        "warnings": warnings,
        "summary": {
            "events": len(events),
            "groups": len(groups),
            "promoted": len(records),
            "suppressed": len(suppressed),
            "by_reason": count_by(suppressed, "reason"),
            "by_rule_id": count_by(records, "rule_id"),
        },
        "groups": [strip_private(group) for group in groups],
        "records": records,
        "ingest_plan": plan,
        "suppressed": suppressed,
    }
    write_json(out_dir / "export.json", export)
    write_json(out_dir / "ingest-plan.json", plan)
    return export


def strip_private(group: dict) -> dict:
    clean = {key: value for key, value in group.items() if not key.startswith("_")}
    clean["occurrences"] = [
        {key: value for key, value in event.items() if not key.startswith("_")}
        for event in group["occurrences"]
    ]
    return clean


def count_by(items: list[dict], key: str) -> dict:
    counts: dict[str, int] = {}
    for item in items:
        counts[str(item[key])] = counts.get(str(item[key]), 0) + 1
    return dict(sorted(counts.items()))


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="검증 실패를 운영 메모리 레코드로 내보낸다 (team-memory-kit에는 쓰지 않는다)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "예) python scripts/export_failure_trace.py --mode aggregate --min-occurrences 3 "
            "--out-dir .cache/failure-traces/batch\n"
            "    python scripts/export_failure_trace.py --resolutions resolutions.json "
            "--out-dir .cache/failure-traces/resolved"
        ),
    )
    parser.add_argument("--root", default=".", help="저장소 루트 (기본: 현재 디렉터리)")
    parser.add_argument("--out-dir", required=True, help="산출물 디렉터리 (예: .cache/failure-traces)")
    parser.add_argument("--mode", choices=MODES, default="resolved", help="승격 정책 (기본: resolved)")
    parser.add_argument("--window", choices=WINDOWS, default="batch", help="집계 창 (기본: batch = 누적 1건)")
    parser.add_argument("--min-occurrences", type=int, default=2, help="aggregate 모드의 최소 반복 횟수")
    parser.add_argument("--resolutions", help="해결 원장 JSON (signature/rule_id → workaround·rule)")
    parser.add_argument("--qa-report", action="append", default=[], help="실행 계층 QA 리포트 JSON (반복 가능)")
    parser.add_argument("--include-unresolved", action="store_true", help="해결 없는 실패도 승격 (노이즈 증가)")
    parser.add_argument("--target-repo", default=DEFAULT_TARGET_REPO, help="운영 메모리 저장소")
    parser.add_argument("--target-path", default=DEFAULT_TARGET_PATH, help="대상 저장소 내 레코드 경로")
    parser.add_argument("--project", default=DEFAULT_PROJECT, help="memory-ingest --project 값")
    parser.add_argument("--member", default="daeguru", help="memory-ingest --member 값 (GitHub 아이디)")
    parser.add_argument("--domain", default=DEFAULT_DOMAIN, help="스타일 검증 실패의 도메인")
    parser.add_argument("--qa-domain", default="qa-runtime", help="QA 런타임 실패의 도메인")
    parser.add_argument("--source-ref", default="", help="레코드 source-ref 앞에 붙일 접두 (예: game-style-skill-forge@<sha>:)")
    parser.add_argument("--generated-at", help="export.json 생성 시각 고정 (결정론용)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        export = build(args)
    except ExportError as exc:
        print(f"export_failure_trace: {exc}", file=sys.stderr)
        return 2
    summary = export["summary"]
    print(
        f"failure-trace export: events={summary['events']} groups={summary['groups']} "
        f"promoted={summary['promoted']} suppressed={summary['suppressed']} "
        f"mode={export['policy']['mode']} window={export['policy']['window']}"
    )
    for reason, count in summary["by_reason"].items():
        print(f"  suppressed: {reason} × {count}")
    for record in export["records"]:
        print(f"  record: {record['record_id']} ← {record['occurrences']}회")
    if not export["records"]:
        print("  승격 0건 — 노이즈 필터가 동작했다(해결 동반 없음). 필요하면 --mode aggregate")
    print(f"  out: {Path(args.out_dir).resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

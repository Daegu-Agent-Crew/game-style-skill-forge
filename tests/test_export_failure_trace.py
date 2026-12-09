"""scripts/export_failure_trace.py 계약 테스트.

검증 대상 (docs/failure-trace-contract.md 와 1:1):
- 해결이 동반된 실패만 승격(resolved 모드) / 반복 실패는 배치 집계(aggregate 모드)
- 동일 signature 중복 제거, first_seen/last_seen 유지
- team-memory-kit(범용 도구)로는 절대 내보내지 않는다
- 결정론적 산출(같은 입력 → 같은 바이트), 로컬 절대 경로·원본 metrics 유출 없음
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "export_failure_trace.py"


def dump(path: Path, payload) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def forge_verification(slug: str, *, passed: bool, at: str, checks: list[dict], score: float = 70.0) -> dict:
    return {
        "skill": slug,
        "game": slug,
        "verified_at": at,
        "passed": passed,
        "score": score,
        "checks": checks,
        "thresholds": {"palette_de_mean": 10.0},
        "metrics": {"render_regions": {"sky": "#000000"}},
        "render": {"path": f"/workspace/work/{slug}/render.png"},
        "console_errors": [],
        "measure_version": "1.0.0",
    }


def failing(check: str, value, limit) -> dict:
    return {"name": check, "ok": False, "value": value, "limit": limit}


def passing(check: str, value, limit) -> dict:
    return {"name": check, "ok": True, "value": value, "limit": limit}


def make_gallery(tmp_path: Path, records: dict[str, list[tuple[str, dict]]]) -> Path:
    """records: slug -> [(filename, payload), ...] — 같은 slug에 두 관측을 둘 때는
    `verification.json`(먼저)과 `verification.json.failed`(나중)를 쓴다."""
    seen: set[tuple[str, str]] = set()
    for slug, items in records.items():
        for filename, payload in items:
            if (slug, filename) in seen:
                raise AssertionError(f"fixture 중복 파일: {slug}/{filename}")
            seen.add((slug, filename))
            dump(tmp_path / "gallery" / slug / filename, payload)
    (tmp_path / "gallery").mkdir(parents=True, exist_ok=True)
    return tmp_path


def run(root: Path, out: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), "--out-dir", str(out), *extra],
        capture_output=True,
        text=True,
    )


def load(out: Path) -> dict:
    return json.loads((out / "export.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------ 승격 정책


def test_resolved_mode_promotes_only_cases_with_resolution(tmp_path):
    root = make_gallery(
        tmp_path,
        {
            "fixed-pack": [
                (
                    "verification.json.failed",
                    forge_verification(
                        "fixed-pack", passed=False, at="2026-01-01T00:00:00Z", checks=[failing("palette_de_mean", 12.4, 10.0)]
                    ),
                ),
                (
                    "verification.json",
                    forge_verification(
                        "fixed-pack", passed=True, at="2026-01-02T00:00:00Z", checks=[passing("palette_de_mean", 8.1, 10.0)]
                    ),
                ),
            ],
            "broken-pack": [
                (
                    "verification.json.failed",
                    forge_verification(
                        "broken-pack", passed=False, at="2026-01-01T00:00:00Z", checks=[failing("hist_l1", 0.71, 0.5)]
                    ),
                )
            ],
        },
    )
    out = tmp_path / "out"
    result = run(root, out)
    assert result.returncode == 0, result.stderr

    export = load(out)
    assert export["summary"]["events"] == 2
    assert export["summary"]["promoted"] == 1
    record = export["records"][0]
    assert record["rule_id"] == "forge-verify.palette_de_mean"
    assert record["status"] == "resolved"
    group = next(g for g in export["groups"] if g["rule_id"] == record["rule_id"])
    assert group["resolution"]["kind"] == "later-pass"
    assert group["resolution"]["evidence"] == "gallery/fixed-pack/verification.json"
    assert export["suppressed"][0]["rule_id"] == "forge-verify.hist_l1"
    assert export["suppressed"][0]["reason"] == "해결 동반 없음"
    assert (out / record["body_file"]).is_file()


def test_resolution_ledger_supplies_rule_and_workaround(tmp_path):
    root = make_gallery(
        tmp_path,
        {
            "pack-a": [
                (
                    "verification.json.failed",
                    forge_verification(
                        "pack-a", passed=False, at="2026-01-01T00:00:00Z", checks=[failing("console_errors", 2, 0)]
                    ),
                )
            ]
        },
    )
    dump(
        tmp_path / "resolutions.json",
        {
            "entries": [
                {
                    "rule_id": "forge-verify.console_errors",
                    "status": "resolved",
                    "resolved_at": "2026-01-03T00:00:00Z",
                    "workaround": "하네스에서 CDN 폰트 로드 실패를 제거",
                    "rule": "하네스 자산은 전부 로컬 상대 경로로만 참조하라.",
                    "evidence": "https://example.invalid/commit/abc",
                }
            ]
        },
    )
    out = tmp_path / "out"
    result = run(root, out, "--resolutions", str(tmp_path / "resolutions.json"))
    assert result.returncode == 0, result.stderr
    record = load(out)["records"][0]
    assert record["status"] == "resolved"
    assert record["rule"] == "하네스 자산은 전부 로컬 상대 경로로만 참조하라."
    assert record["rule_source"] == "ledger"


def test_duplicate_signature_collapses_and_counts(tmp_path):
    root = make_gallery(
        tmp_path,
        {
            "pack-a": [
                (
                    "verification.json.failed",
                    forge_verification(
                        "pack-a", passed=False, at="2026-01-01T00:00:00Z", checks=[failing("region_de_max", 20.1, 13.0)]
                    ),
                )
            ],
            "pack-b": [
                (
                    "verification.json.failed",
                    forge_verification(
                        "pack-b", passed=False, at="2026-01-03T00:00:00Z", checks=[failing("region_de_max", 15.5, 13.0)]
                    ),
                )
            ],
            "pack-c": [
                (
                    "verification.json.failed",
                    forge_verification(
                        "pack-c", passed=False, at="2026-01-02T00:00:00Z", checks=[failing("region_de_max", 18.0, 13.0)]
                    ),
                )
            ],
        },
    )
    out = tmp_path / "out"
    result = run(root, out, "--mode", "aggregate", "--min-occurrences", "2")
    assert result.returncode == 0, result.stderr
    export = load(out)
    assert len(export["groups"]) == 1
    group = export["groups"][0]
    assert group["count"] == 3
    assert group["slugs"] == ["pack-a", "pack-b", "pack-c"]
    assert group["first_seen"] == "2026-01-01T00:00:00Z"
    assert group["last_seen"] == "2026-01-03T00:00:00Z"
    assert len(export["records"]) == 1


def test_aggregate_suppresses_singletons(tmp_path):
    root = make_gallery(
        tmp_path,
        {
            "pack-a": [
                (
                    "verification.json.failed",
                    forge_verification(
                        "pack-a", passed=False, at="2026-01-01T00:00:00Z", checks=[failing("accent_de", 30.0, 18.0)]
                    ),
                )
            ],
            "pack-b": [
                (
                    "verification.json",
                    forge_verification(
                        "pack-b", passed=False, at="2026-01-01T00:00:00Z", checks=[failing("hist_l1", 0.9, 0.5)]
                    ),
                ),
                (
                    "verification.json.failed",
                    forge_verification(
                        "pack-b", passed=False, at="2026-01-02T00:00:00Z", checks=[failing("hist_l1", 0.8, 0.5)]
                    ),
                ),
            ],
        },
    )
    out = tmp_path / "out"
    result = run(root, out, "--mode", "aggregate", "--min-occurrences", "2")
    assert result.returncode == 0, result.stderr
    export = load(out)
    promoted = {record["rule_id"] for record in export["records"]}
    assert promoted == {"forge-verify.hist_l1"}
    assert [item["reason"] for item in export["suppressed"]] == ["반복 1회 < 최소 2회"]


def test_daily_window_splits_same_signature_by_day(tmp_path):
    root = make_gallery(
        tmp_path,
        {
            "pack-a": [
                (
                    "verification.json",
                    forge_verification(
                        "pack-a", passed=False, at="2026-01-01T00:00:00Z", checks=[failing("saturation_diff", 0.2, 0.07)]
                    ),
                ),
                (
                    "verification.json.failed",
                    forge_verification(
                        "pack-a", passed=False, at="2026-01-02T00:00:00Z", checks=[failing("saturation_diff", 0.18, 0.07)]
                    ),
                ),
            ]
        },
    )
    out = tmp_path / "out"
    result = run(root, out, "--mode", "aggregate", "--min-occurrences", "1", "--window", "daily")
    assert result.returncode == 0, result.stderr
    export = load(out)
    assert sorted(record["window"] for record in export["records"]) == ["2026-01-01", "2026-01-02"]
    assert all(record["occurrences"] == 1 for record in export["records"])


# ------------------------------------------------------------------ 경계·안전


def test_team_memory_kit_target_is_rejected(tmp_path):
    root = make_gallery(tmp_path, {})
    out = tmp_path / "out"
    result = run(root, out, "--target-repo", "Daegu-Agent-Crew/team-memory-kit")
    assert result.returncode == 2
    assert "제품 경계 위반" in result.stderr
    assert not (out / "export.json").exists()


@pytest.mark.parametrize("extra", [("--target-path", "team-memory-kit/context/records"), ("--out-dir-alias", "")])
def test_out_dir_inside_team_memory_kit_is_rejected(tmp_path, extra):
    root = make_gallery(tmp_path, {})
    if extra[0] == "--out-dir-alias":
        out = tmp_path / "team-memory-kit" / "context"
        result = run(root, out)
    else:
        result = run(root, tmp_path / "out", *extra)
    assert result.returncode == 2
    assert "제품 경계 위반" in result.stderr


def test_absolute_paths_and_raw_metrics_are_not_exported(tmp_path):
    root = make_gallery(
        tmp_path,
        {
            "pack-a": [
                (
                    "verification.json.failed",
                    forge_verification(
                        "pack-a", passed=False, at="2026-01-01T00:00:00Z", checks=[failing("palette_de_mean", 12.0, 10.0)]
                    ),
                )
            ]
        },
    )
    out = tmp_path / "out"
    result = run(root, out, "--mode", "aggregate", "--min-occurrences", "1")
    assert result.returncode == 0, result.stderr
    export_text = (out / "export.json").read_text(encoding="utf-8")
    body = (out / load(out)["records"][0]["body_file"]).read_text(encoding="utf-8")
    assert str(tmp_path) not in export_text
    assert str(tmp_path) not in body
    assert "render_regions" not in export_text


def test_output_is_deterministic(tmp_path):
    root = make_gallery(
        tmp_path,
        {
            "pack-a": [
                (
                    "verification.json.failed",
                    forge_verification(
                        "pack-a", passed=False, at="2026-01-01T00:00:00Z", checks=[failing("hist_l1", 0.9, 0.5)]
                    ),
                )
            ]
        },
    )
    first, second = tmp_path / "first", tmp_path / "second"
    args = ("--mode", "aggregate", "--min-occurrences", "1", "--generated-at", "2026-02-01T00:00:00Z")
    assert run(root, first, *args).returncode == 0
    assert run(root, second, *args).returncode == 0
    for name in ("export.json", "ingest-plan.json"):
        assert (first / name).read_bytes() == (second / name).read_bytes()
    record = load(first)["records"][0]
    assert (first / record["body_file"]).read_bytes() == (second / record["body_file"]).read_bytes()


# ------------------------------------------------------------------ 입력 형식


def test_qa_report_produces_infra_rule_id(tmp_path):
    root = make_gallery(tmp_path, {})
    dump(
        tmp_path / "qa-report.json",
        {
            "app": "lanebound-3d",
            "generated_at": "2026-01-05T00:00:00Z",
            "checks": [
                {"name": "maxDrawCalls", "value": 142, "limit": 100},
                {"name": "triangles", "value": 4200, "limit": 1, "ok": True},
            ],
        },
    )
    out = tmp_path / "out"
    result = run(root, out, "--qa-report", str(tmp_path / "qa-report.json"), "--mode", "aggregate", "--min-occurrences", "1")
    assert result.returncode == 0, result.stderr
    record = load(out)["records"][0]
    assert record["rule_id"] == "infra-qa.maxDrawCalls"
    assert record["domain"] == "qa-runtime"
    assert "100" in record["rule"]


def test_pass_false_without_failing_checks_is_not_dropped(tmp_path):
    root = make_gallery(
        tmp_path,
        {
            "pack-a": [
                ("verification.json.failed", forge_verification("pack-a", passed=False, at="2026-01-01T00:00:00Z", checks=[]))
            ]
        },
    )
    out = tmp_path / "out"
    result = run(root, out, "--mode", "aggregate", "--min-occurrences", "1")
    assert result.returncode == 0, result.stderr
    assert load(out)["records"][0]["rule_id"] == "forge-verify.verification"


def test_ingest_plan_points_at_operational_memory_repo(tmp_path):
    root = make_gallery(
        tmp_path,
        {
            "pack-a": [
                (
                    "verification.json.failed",
                    forge_verification(
                        "pack-a", passed=False, at="2026-01-01T00:00:00Z", checks=[failing("hist_l1", 0.9, 0.5)]
                    ),
                )
            ]
        },
    )
    out = tmp_path / "out"
    result = run(root, out, "--mode", "aggregate", "--min-occurrences", "1", "--source-ref", "forge@abc:")
    assert result.returncode == 0, result.stderr
    plan = json.loads((out / "ingest-plan.json").read_text(encoding="utf-8"))
    assert plan["source_type"] == "failure-trace"
    assert plan["target"]["repo"] == "Daegu-Agent-Crew/agent_builder_public"
    assert plan["target"]["path"].startswith("context/records/projects/")
    command = plan["records"][0]["command"]
    assert "bin/memory-ingest" in command
    assert "--source-type failure-trace" in command
    assert "forge@abc:gallery/pack-a/verification.json.failed" in command


def test_malformed_verification_record_fails_loudly(tmp_path):
    root = make_gallery(tmp_path, {"pack-a": [("verification.json.failed", {})]})
    (tmp_path / "gallery" / "pack-a" / "verification.json.failed").write_text("{not json", encoding="utf-8")
    result = run(root, tmp_path / "out")
    assert result.returncode == 2
    assert "JSON 파싱 실패" in result.stderr


# ------------------------------------------------------------------ 실제 gallery


def test_real_gallery_is_noise_filtered(tmp_path):
    out = tmp_path / "out"
    result = run(ROOT, out)
    assert result.returncode == 0, result.stderr
    export = load(out)
    assert export["summary"]["events"] >= 30
    assert export["summary"]["promoted"] == 0
    assert all(item["reason"] == "해결 동반 없음" for item in export["suppressed"])


def test_real_gallery_aggregate_promotes_repeating_signatures(tmp_path):
    out = tmp_path / "out"
    result = run(ROOT, out, "--mode", "aggregate", "--min-occurrences", "3")
    assert result.returncode == 0, result.stderr
    export = load(out)
    promoted = {record["rule_id"] for record in export["records"]}
    assert "forge-verify.region_de_max" in promoted
    assert all(record["occurrences"] >= 3 for record in export["records"])

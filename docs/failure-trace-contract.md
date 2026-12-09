---
status: active
owner: daeguru
layer: L2 (스킬 생산) → L1 (기억·규칙) 연동 규격
---

# failure-trace 계약 — 실패 학습 루프 동기화 규격

이 문서는 **2층 스킬 생산(`game-style-skill-forge`)** 과 **3층 실행·QA(`game-studio-infra`)** 에서 나온
검증 실패를 **1층 운영 메모리**로 흘려보내는 통로의 계약이다. 구현은
[`scripts/export_failure_trace.py`](../scripts/export_failure_trace.py), 테스트는
[`tests/test_export_failure_trace.py`](../tests/test_export_failure_trace.py)다.

## 1. 계층 경계 (가장 중요)

| 계층 | 저장소 | 이 저장소가 하는 일 | 실패 로그 |
|---|---|---|---|
| 1층 · 기억·규칙 | `team-memory-kit` | 범용 킷(도구 코드·템플릿)만 | **커밋 금지** |
| 1층 · 운영 메모리 | `memory-init`으로 초기화된 운영 저장소 (기본값 `Daegu-Agent-Crew/agent_builder_public`) | 레코드·위키 보관 | `memory-ingest`로 기록 |
| 2층 · 스킬 생산 | `game-style-skill-forge` (이 저장소) | 스타일 팩 생성·검증 | 원본만 로컬 보관, 커밋은 집계 레코드만 |
| 3층 · 실행·QA | `game-studio-infra` | 렌더·성능 QA | QA 리포트를 여기로 넘김 |

- 근거: `team-memory-kit/AGENTS.md` — *"This public repo contains generic product code and examples only.
  Do not commit private team records, real people data, private company registry entries, or copied internal context."*
  `PRODUCT_MANIFEST`도 제품 소유 파일만 나열한다.
- 그래서 이 스크립트는 **`team-memory-kit`을 쓰기 대상으로 절대 받지 않는다.** `--target-repo`·`--target-path`·
  `--out-dir` 어디에든 `team-memory-kit` 문자열이 들어오면 종료 코드 2로 거부한다(테스트 2건).
- 이 저장소에서 만들어지는 것은 **레코드 본문·집계 JSON·실행 계획**뿐이다. `memory-ingest` 실행은
  운영 메모리 저장소 체크아웃에서, 사람 승인 뒤에 한다(§7).

## 2. 실패 원천

| 원천 | 파일 | 읽는 필드 |
|---|---|---|
| 스타일 검증 | `gallery/<slug>/verification.json`, `gallery/<slug>/verification.json.failed` | `passed`, `verified_at`, `score`, `checks[]{name,ok,value,limit}` |
| QA 런타임 | `--qa-report <json>` (3층이 넘기는 리포트, 여러 번 지정 가능) | `app`, `generated_at`, `checks[]{name,value,limit,ok?}` |

- `passed: false`인데 실패한 체크가 하나도 없으면 `forge-verify.verification` 이벤트로 남긴다
  (사유 없는 실패도 버리지 않는다).
- `ok`가 없는 QA 체크는 `direction`(max/min/range)으로 위반 여부를 계산한다.
- **원본 렌더·metrics·절대 경로는 내보내지 않는다.** `verification.json`의 `metrics`, `render.path`는
  레코드에 들어가지 않는다(테스트: `test_absolute_paths_and_raw_metrics_are_not_exported`).

## 3. 용어

| 용어 | 정의 |
|---|---|
| `rule_id` | `"<source>.<check>"` — 예: `forge-verify.region_de_max`, `infra-qa.maxDrawCalls` |
| `signature` | `sha256(rule_id \| direction \| limit)[:16]` — **같은 조건의 같은 실패**를 묶는 키 |
| `occurrence` | signature 하나에 속한 관측 1건(대상 slug · 시각 · 값 · 원본 경로) |
| `window` | 집계 창. `batch`(누적 1건) 또는 `daily`(UTC 날짜별 1건) |
| `resolution` | 해결 판정. `later-pass`(같은 대상의 이후 PASS) 또는 `ledger`(사람이 적은 해결 원장) |
| `promotion` | signature 하나를 메모리 레코드 1건으로 승격하는 결정 |

## 4. 노이즈 제어 — 승격 정책

`verification.json` 실패나 QA 임계값 초과가 생길 때마다 커밋하지 않는다. 두 겹으로 거른다.

1. **중복 제거**: signature가 같으면 창(window) 안에서 occurrence를 모아 1건으로 만든다
   (여러 팩·여러 날짜의 같은 실패 → `count`, `slugs`, `first_seen`, `last_seen`으로 요약).
2. **승격 필터**:

| 모드 | 승격 조건 | 용도 |
|---|---|---|
| `resolved` (기본) | 해결이 동반된 signature만 | 규칙으로 승격할 가치가 확인된 실패만 |
| `aggregate` | 해결 동반 **또는** 창 안 반복 `>= --min-occurrences`(기본 2) | 아직 해결 전인 반복 실패의 트리아지 |

- `--include-unresolved`는 필터를 끈다. 쓰지 않는 것을 권장하며, 쓰면 `warnings`에 남는다.
- 승격되지 않은 signature는 `export.json.suppressed[]`에 사유(`해결 동반 없음`, `반복 N회 < 최소 M회`)와
  함께 남는다. **버리지 않고 왜 안 넣었는지 보이게 한다.**

## 5. 해결 원장 (`--resolutions`)

자동 판정(`later-pass`)은 "같은 대상이 이후 검증에서 PASS"만 알아본다. 실제 우회·수정 내용은 사람이 적는다.

```json
{
  "entries": [
    {
      "rule_id": "forge-verify.console_errors",
      "slug": "zelda-botw",
      "status": "resolved",
      "resolved_at": "2026-01-03T00:00:00Z",
      "workaround": "하네스의 CDN 폰트 로드를 로컬 상대 경로로 교체",
      "rule": "하네스 자산은 전부 로컬 상대 경로로만 참조하라.",
      "evidence": "https://github.com/.../pull/12"
    }
  ]
}
```

- 매칭: `signature`(정확) → `rule_id`(+ 선택 `slug`). `signature`가 있으면 그것이 우선한다.
- `rule`이 있으면 레코드의 `rule`·`rule_source: ledger`가 되고, 없으면 체크별 기본 규칙 문장을 쓰고
  `rule_source: derived`로 표시한다. **파생 규칙과 사람이 승인한 규칙을 섞지 않는다.**

## 6. 산출물

`--out-dir` 아래:

```
export.json        전체 관측·그룹·승격·억제·경계 정보 (sort_keys, 결정론)
records/<id>.md    memory-ingest에 넣을 본문 1건 (증상 / 관측 원본 / 해결 / 규칙 후보 / 경계)
ingest-plan.json   대상 저장소·프로젝트·멤버·도메인과 실행 명령
```

`export.json` 주요 필드:

| 필드 | 내용 |
|---|---|
| `schema` | `failure-trace-export/1` |
| `policy` | mode·window·min_occurrences·include_unresolved |
| `boundary` | target repo/path, 금지 대상, `raw_logs_committed: false` |
| `generated_at` | 기본값은 **마지막 관측 시각**(결정론). `--generated-at`으로 고정 가능 |
| `sources[]` | 읽은 원본 경로 + sha256 |
| `summary` | events·groups·promoted·suppressed·사유별/규칙별 집계 |
| `groups[]` | signature별 그룹(occurrences·values·resolution 포함) |
| `records[]` | 승격된 레코드(title·rule·rule_source·domain·body_file·command) |
| `suppressed[]` | 승격하지 않은 signature와 사유 |

레코드 id는 `<window>-<rule_id>-<signature[:8]>`이며 같은 입력이면 항상 같다.

## 7. 운영 메모리로 넣는 절차

1. `export_failure_trace.py`를 돌려 `--out-dir`을 만든다(이 저장소에서는 여기까지).
2. 사람이 `export.json.summary`와 `records/*.md`를 확인한다(승격 대상·규칙 문장·경계 문구).
3. 운영 메모리 저장소 체크아웃에서 `ingest-plan.json`의 명령을 실행한다.

```bash
# 계획만 만들기 (원본 저장소에서)
python scripts/export_failure_trace.py \
  --mode aggregate --min-occurrences 3 \
  --source-ref "game-style-skill-forge@$(git rev-parse --short HEAD):" \
  --out-dir .cache/failure-traces/batch

# 대상 저장소 체크아웃에서 (.cache/failure-traces/batch 로 복사한 뒤)
cd <operational-memory-repo> && bin/memory-ingest \
  --project game-style-skill-forge --member daeguru \
  --source-type failure-trace --domain style-verification \
  --rule "<records/*.md의 규칙>" --title "<레코드 제목>" \
  --source-ref "game-style-skill-forge@<sha>:gallery/<slug>/verification.json.failed" \
  /path/to/records/<id>.md
```

### 대상 저장소 요건 (2026-12-09 확인)

- `memory-ingest`는 `memory-init`으로 만든 구조를 전제한다: `.github/team-memory-members.yml`,
  `context/records/projects/`, `context/wiki/`.
- `Daegu-Agent-Crew/agent_builder_public`은 `context/records/README.md`·`context/registry/`는 있으나
  **`.github/team-memory-members.yml`이 없다**(확인 시 404). 그대로는 `memory-ingest`의 멤버 검사에서 막힌다.
  → `--target-repo`/`--target-path`로 초기화된 운영 메모리 저장소를 지정하거나, 대상 저장소에 members
  파일을 먼저 추가한다(그 변경은 메모리 저장소 쪽 결정이다).
- `--member`는 GitHub 아이디여야 한다(예: `daeguru`). 한글 별명은 `memory-ingest` 정규식에서 거부된다.

## 8. 결정론

- 같은 입력 + 같은 `--generated-at` → `export.json`·`ingest-plan.json`·레코드 본문이 **바이트 동일**.
- 시각은 전부 원본의 `verified_at`/`generated_at`에서 오고, `datetime.now()`를 쓰지 않는다.
- 키 정렬(`sort_keys`)·그룹 정렬(창→rule_id→signature)·occurrence 정렬(시각→slug→경로) 고정.
- 테스트: `test_output_is_deterministic`.

## 9. 테스트

```bash
python -m pytest tests/test_export_failure_trace.py -q
```

| 테스트 | 보증 |
|---|---|
| `test_resolved_mode_promotes_only_cases_with_resolution` | 해결 동반만 승격, 나머지는 사유와 함께 억제 |
| `test_resolution_ledger_supplies_rule_and_workaround` | 원장 규칙이 파생 규칙보다 우선 |
| `test_duplicate_signature_collapses_and_counts` | 동일 signature 중복 제거 + first/last_seen |
| `test_aggregate_suppresses_singletons` | 반복 미달 억제 |
| `test_daily_window_splits_same_signature_by_day` | 일 단위 배치 |
| `test_team_memory_kit_target_is_rejected`, `test_out_dir_inside_team_memory_kit_is_rejected` | 제품 경계 |
| `test_absolute_paths_and_raw_metrics_are_not_exported` | 원본 metrics·절대 경로 유출 없음 |
| `test_output_is_deterministic` | 결정론 |
| `test_qa_report_produces_infra_rule_id` | 3층 QA 리포트 수용 |
| `test_pass_false_without_failing_checks_is_not_dropped` | 사유 없는 실패 보존 |
| `test_ingest_plan_points_at_operational_memory_repo` | 실행 계획이 운영 메모리 저장소를 가리킴 |
| `test_real_gallery_*` | 실제 gallery 22개 팩에서 필터 동작 |

# game-style-skill-forge — 게임 그래픽 스타일 스킬 자동 생성기

게임 제목만 입력하면 → 화면 수집·그래픽 분석 → 코딩 에이전트가 바로 재사용하는 **스타일 스킬 패키지(4계층)를 자동 생성**하는 메타 앱.

> 설계 벤치마크: xikhar/papercraft의 4계층 원리(SKILL.md + references/ + assets/ + scripts/) — 설계 원리 참고, 코드 복제 아님.

---

## 파이프라인 (P0)

```
게임 제목
   │
   ├─ 1. Collector ───────────  웹/위키에서 실제 게임 화면 5~8장 수집·정규화·선별
   │                            (.cache/<slug>/frames/, 원본은 절대 저장소에 커밋하지 않음)
   │
   ├─ 2. Visual Decomposer ───  픽셀 분석 → lights.json (팔레트·휘도·채도·안개·그림자)
   │                            + look.md / camera.md / ui.md (측정값 기반 구현 규칙)
   │
   ├─ 3. Skill Synthesizer ───  4계층 스킬 폴더 생성
   │                            SKILL.md · references/ · assets/ · scripts/
   │
   └─ 4. Closed-Loop Verifier ─  Playwright(헤드리스 크로미움)로 harness.js 렌더
                                → measure.py 정량 채점 → PASS일 때만 gallery에 확정
```

## P0 상태 — 완료

- [x] 게임 제목 입력 → 웹 이미지 수집 (Fandom/위키 MediaWiki API + Nintendo 스토어, `--input-dir` 오프라인 지원)
- [x] 팔레트·조명·셰이더 파라미터 JSON 추출 (`lights.json`)
- [x] 4계층 스킬 폴더 자동 출력 (`gallery/<slug>/`)
- [x] Closed-Loop 검증: 렌더 캡처 → 팔레트/휘도/채도/영역/명암/HUD 채점 → PASS 기록
- [x] 첫 MVP: **젤다의 전설 야생의 숨결** → `gallery/zelda-botw/` (검증 PASS)

## 구조

```
forge.py                 통합 CLI (run / collect / extract / synthesize / verify)
collector/               Golden Reference 수집기
  providers/             fandom(위키) · nintendo(공식 스토어) · wikipedia · local
  synthetic.py           네트워크 없이 파이프라인을 돌리기 위한 절차적 테스트 프레임
  select.py              프레임 선별 (하늘/지면 구조, 수평선, 로고·텍스트 패널 배제)
  normalize.py           16:9 크롭·1280x720 정규화·dHash 중복 제거
extractor/               Visual Decomposer
  analyze.py             CIELAB k-means 팔레트, 영역/휘도/채도/안개/그림자 측정
  docs.py                look.md · camera.md · ui.md 생성
synthesizer/             Skill Synthesizer (템플릿 + 토큰 주입)
templates/skill-4tier/   4계층 템플릿 (SKILL.md, references, assets, scripts)
verifier/                Closed-Loop Verifier
  capture.py             헤드리스 크로미움 렌더·스크린샷·콘솔 에러 수집
  verify.py              measure.py 채점 → verification.json
gallery/                 생성된 스킬 패키지 (공개 축적)
tests/                   단위 + E2E 테스트
```

## 빠른 시작

```bash
pip install -r requirements.txt
python -m playwright install chromium      # 헤드리스 렌더용

# 게임 1종 전체 파이프라인
python3 forge.py run --game "The Legend of Zelda: Breath of the Wild" --slug zelda-botw

# 결과
open gallery/zelda-botw/SKILL.md
python3 gallery/zelda-botw/scripts/measure.py \
  --render gallery/zelda-botw/verification/render.png \
  --target gallery/zelda-botw/references/lights.json
```

개별 단계도 실행할 수 있습니다.

```bash
python3 forge.py collect    --game "..." --slug ...
python3 forge.py extract    --slug ...
python3 forge.py synthesize --slug ...
python3 forge.py verify     --slug ...
```

네트워크가 없으면 로컬 이미지나 내장 절차적 프레임으로 전체 루프를 돌릴 수 있습니다.

```bash
python3 forge.py run --game "Test" --slug test --input-dir ./my-screenshots
```

## 생성물 (4계층)

| 계층 | 파일 | 역할 |
| --- | --- | --- |
| 1 | `SKILL.md` | 다른 코딩 에이전트가 읽고 바로 따르는 스타일 가이드 + 검증 실행법 |
| 2 | `references/lights.json` | 측정 원본 (팔레트·휘도 히스토그램·영역·안개·카메라·HUD) |
| 2 | `references/look.md` · `camera.md` · `ui.md` | 셰이더/재질·카메라·HUD 구현 규칙 |
| 2 | `references/SOURCES.md` | 프레임 출처·해상도·라이선스 (이미지 자체는 미포함) |
| 3 | `assets/tokens.json` · `tokens.css` · `shader-tokens.glsl` | 엔진/웹에 바로 꽂는 색·조명 토큰 |
| 3 | `assets/noise-tile.png` · `palette-lut.png` | 절차 생성 노이즈/룩업 (원작 에셋 아님) |
| 4 | `scripts/harness.js` · `harness.html` | 의존성 없는 Canvas2D 데모 씬 (셀 밴드 지형·풀·하늘·림라이트·HUD) |
| 4 | `scripts/measure.py` | 렌더 vs 목표 정량 채점 (PASS/FAIL, 단독 실행) |
| — | `verification.json` | 캡처·채점 결과와 렌더 해시 |

## 검증 기준 (measure.py)

| 항목 | 기준 | 의미 |
| --- | --- | --- |
| `palette_de_mean` | ≤ 10 | 목표 팔레트 7색과 렌더 클러스터의 평균 ΔE (CIE76) |
| `palette_de_p90` | ≤ 15 | 팔레트 상위 10% 편차 |
| `region_de_max` | ≤ 13 | 상단 20% / 중경 42~60% / 지면 78~100% 영역색 ΔE |
| `accent_de` | ≤ 18 | HUD 강조색 (고채도 마크에서 샘플) |
| `luminance_diff` | ≤ 8 | 평균 L* 차 |
| `saturation_diff` | ≤ 0.07 | 평균 채도 차 |
| `hist_l1` | ≤ 0.50 | 16구간 휘도 히스토그램 L1 거리 |
| `contrast_ratio` | 0.55~1.85× | p95/p5 명암비 비율 |
| `console_errors` | 0 | 렌더 중 콘솔/페이지 에러 |

PASS일 때만 `verification.json`이 기록됩니다. 실패하면 `verification.json.failed`에 실패 항목이 남고 gallery에는 확정되지 않습니다.

## 첫 MVP — 젤다: 야생의 숨결

- 수집: Fandom Zelda Wiki 공개 화면 **8장** (1280x720 ~ 2048x1152), 그중 스타일 패밀리 6장 분석
  - 주의: 한겨울 설원/사막 같은 변형 환경은 `variant_frames`로 분리
- 측정: 평균 L* 70, 채도 0.23, 명암비 3.2:1, 수평선 37%
- 팔레트: sky `#84a8b1` · foliage `#aac982` · terrain `#86ad8d` · highlight `#d9e4c9` ·
  shadow `#647970` · haze `#a4aa94` · accent `#83ad53`
- Verifier: **PASS** (전 항목 통과) — `gallery/zelda-botw/verification.json`

렌더 예시: `gallery/zelda-botw/verification/render.png`

## 테스트

```bash
python3 -m pytest tests -q
```

- 단위: 색 변환(ΔE/HSV), 정규화·dHash, 프레임 선별, 수집기(중복 제거·합성 폴백), 추출기, 합성기
- 채점: 동일 이미지 PASS / 회색 이미지 FAIL / 콘솔 에러 FAIL
- E2E: `forge.py run` (오프라인 프레임) → `verification.json` PASS 생성
- 브라우저가 없는 환경에서는 E2E·렌더 테스트가 자동 skip 됩니다.

## 주의

- 수집한 게임 화면은 분석용 Golden Reference로만 사용합니다. `.cache/<slug>/frames/`는 `.gitignore` 대상이며,
  **원본 이미지 자체를 저장소에 커밋·재배포하지 않습니다.**
- 생성물은 스타일 수치·규칙이며 원작 에셋을 복제하지 않습니다. `assets/`의 PNG는 코드로 생성한 노이즈/룩업입니다.
- `SKILL.md`·`look.md`의 수치는 측정값입니다. 추정이 섞인 항목(카메라 오프셋 등)은 문서에 규칙으로 명시했습니다.

## 로드맵

- P1: 게임 3종 이상 축적(동물의 숲·발라트로 등), 실내/야간 스타일 변형 지원
- P1: CSS/Three.js/Unity(URP) 타깃별 harness 템플릿
- P2: 씬 그래프 수준 이미지 비교(구도·실루엣), 자동 프롬프트 생성

계보: 게시판 Gemini 제안(2026-12-07) · papercraft 4계층 설계 원리 · 운영 agent:daeguru (Daegu Agent Crew)

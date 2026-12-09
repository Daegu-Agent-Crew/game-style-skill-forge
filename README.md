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
   │                            + prompts/prompts.json (에셋 생성 프롬프트)
   │
   └─ 4. Closed-Loop Verifier ─  Playwright(헤드리스 크로미움)로 harness.js 렌더
                                → measure.py 정량 채점 → PASS일 때만 gallery에 확정
```

### 캐릭터 모드 (`--mode character`)

캐릭터 한 명을 같은 4계층으로 뽑는 두 번째 경로입니다.

```
게임 제목 + 캐릭터 이름
   │
   ├─ 1. Collector ───────────  전신/반신 레퍼런스 수집 (Fandom MediaWiki · 위키 · --input-dir)
   │                            인물 중심 선별: 중앙 전경 분리도 · 전신 비율 · 단일 피사체 · 로고/텍스트 배제
   │
   ├─ 2. Character Decomposer   실루엣 분리(배경색 ΔE + 연결요소) → 정량 측정
   │                            등신·어깨/머리 폭·세그먼트·여백, 외곽선 유무/두께/색조,
   │                            피부2톤·머리·의상2톤·장식·홍채, 셀 밴드 수, 림라이트
   │
   ├─ 3. Character Synthesizer  references/character.json·character.md·lights.json + 3D 하네스
   │                            + prompts/ (캐릭터·아이템·UI·환경 생성 프롬프트)
   │
   └─ 4. Character Verifier ──  WebGL2 턴어라운드 캡처 → 등신/팔레트/밴드/외곽선 채점
```

- 하네스 `scripts/character-harness.js`는 **의존성 없는 WebGL2**입니다(Three.js·CDN 없음). 측정된 비율로
  인체 메시를 절차 생성하고, N단 셀 램프 + 림라이트 + 역헐 외곽선으로 1280×720에 네 뷰
  (정면 0° · 3/4 35° · 측면 90° · 후면 180°)를 렌더합니다.
- 검증은 렌더 픽셀에서 다시 실루엣을 분리해 **등신**(목선 기준)과 **어깨/머리 비**를 재고,
  목표 팔레트 ΔE·셀 밴드·외곽선 두께·콘솔 에러를 채점합니다. 비율을 지어내지 않습니다.

## P0 상태 — 완료

- [x] 게임 제목 입력 → 웹 이미지 수집 (Fandom/위키 MediaWiki API + Nintendo 스토어, `--input-dir` 오프라인 지원)
- [x] 팔레트·조명·셰이더 파라미터 JSON 추출 (`lights.json`)
- [x] 4계층 스킬 폴더 자동 출력 (`gallery/<slug>/`)
- [x] Closed-Loop 검증: 렌더 캡처 → 팔레트/휘도/채도/영역/명암/HUD 채점 → PASS 기록
- [x] 첫 MVP: **젤다의 전설 야생의 숨결** → `gallery/zelda-botw/` (검증 PASS)
- [x] 에셋 생성 프롬프트(`prompts/`) 자동 출력 — 2D·3D 캐릭터, 프롭·아이콘, HUD·VFX, 스카이박스·타일

## 구조

```
forge.py                 통합 CLI (run / collect / extract / synthesize / verify, --mode env|character)
collector/               Golden Reference 수집기
  providers/             fandom(위키) · nintendo(공식 스토어) · wikipedia · local
  synthetic.py           네트워크 없이 파이프라인을 돌리기 위한 절차적 테스트 프레임
  synthetic_character.py 오프라인 캐릭터 검증용 절차적 인물 프레임 (7등신·외곽선·3단 셰이딩)
  select.py              프레임 선별 (하늘/지면 구조, 수평선, 로고·텍스트 패널 배제)
  character_select.py    캐릭터 프레임 선별 (전경 분리도, 전신 비율, 단일 피사체, 로고 배제)
  normalize.py           16:9 크롭/1280x720 정규화, 캐릭터는 3:4 레터박스 · dHash 중복 제거
extractor/               Visual Decomposer
  analyze.py             CIELAB k-means 팔레트, 영역/휘도/채도/안개/그림자 측정
  character_decomposer.py 실루엣 분리 → 등신·어깨비·외곽선·캐릭터 팔레트·셀 밴드·림라이트
  docs.py                look.md · camera.md · ui.md 생성
pipeline/segment.py      실루엣 마스크·연결요소·윤곽선 스캔 (numpy only)
synthesizer/             Skill Synthesizer (템플릿 + 토큰 주입)
  asset_prompts.py       측정값 → 에셋 생성 프롬프트 (prompts/*.md · prompts.json)
templates/skill-4tier/   4계층 템플릿 (SKILL.md, references, assets, scripts)
templates/skill-4tier-character/  캐릭터 템플릿 (WebGL2 턴어라운드 하네스 포함)
templates/asset-prompts/  에셋 생성 프롬프트 템플릿 (4개 카테고리 + SKILL.md 섹션)
verifier/                Closed-Loop Verifier
  capture.py             헤드리스 크로미움 렌더·스크린샷·콘솔 에러 수집
  verify.py              measure.py 채점 → verification.json
  measure_character.py   캐릭터 하네스 캡처 → 등신/팔레트/밴드/외곽선 채점
scripts/export_failure_trace.py 검증 실패 → 운영 메모리 레코드 (노이즈 필터·signature 중복 제거·배치 집계)
gallery/                 생성된 스킬 패키지 (공개 축적)
tests/                   단위 + E2E 테스트
```

## 빠른 시작

```bash
pip install -r requirements.txt
python -m playwright install chromium      # 헤드리스 렌더용

# 게임 1종 전체 파이프라인
python3 forge.py run --game "The Legend of Zelda: Breath of the Wild" --slug zelda-botw

# 캐릭터 1명 (전신 턴어라운드)
python3 forge.py run --game "The Legend of Zelda: Breath of the Wild" \
  --character "Link" --mode character --slug zelda-botw-character

# 에셋 생성 프롬프트만 다시 뽑기 (이미 만든 패키지에서)
python3 forge.py prompts --slug zelda-botw

# 결과
open gallery/zelda-botw/SKILL.md
open gallery/zelda-botw/prompts/character.md
open gallery/zelda-botw-character/SKILL.md
python3 gallery/zelda-botw/scripts/measure.py \
  --render gallery/zelda-botw/verification/render.png \
  --target gallery/zelda-botw/references/lights.json
```

개별 단계도 실행할 수 있습니다.

```bash
python3 forge.py collect    --game "..." --slug ...
python3 forge.py extract    --slug ...
python3 forge.py synthesize --slug ...
python3 forge.py prompts    --slug ...
python3 forge.py verify     --slug ...
```

네트워크가 없으면 로컬 이미지나 내장 절차적 프레임으로 전체 루프를 돌릴 수 있습니다.

```bash
python3 forge.py run --game "Test" --slug test --input-dir ./my-screenshots
```

## 생성물 (4계층 + 프롬프트)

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
| 5 | `prompts/character.md` · `items.md` · `ui_elements.md` · `environment.md` | 복사해 바로 쓰는 생성 프롬프트 (2D·3D·UI·배경) |
| 5 | `prompts/prompts.json` | 기계용 원본 — `style_lock`·`negative_prompt`·`palette_hex`·`categories` 4종 |
| — | `verification.json` | 캡처·채점 결과와 렌더 해시 |

캐릭터 모드는 2계층이 `character.json` · `character.md` · `lights.json`, 4계층이
`character-harness.html` · `character-harness.js`(WebGL2 턴어라운드) · `character_measure.py`입니다.
`assets/`에는 같은 토큰과 `palette-sheet.png`(7색 스와치)가 들어갑니다.

## 에셋 생성 프롬프트 (`prompts/`)

`scripts/`가 장면을 **재현**하는 하네스라면, `prompts/`는 같은 측정값으로 새 에셋을 **생성**하는 쪽입니다.
`forge.py run` 이면 자동으로, 이미 만든 패키지라면 `forge.py prompts --slug <slug>` 로 만듭니다.

| 파일 | 내용 |
| --- | --- |
| `prompts/character.md` | 2D 전신 스프라이트, 정면·측면·후면 캐릭터 시트, Meshy/Tripo용 A-pose 3D |
| `prompts/items.md` | 무기·포션·상자·수집품 3D 프롭, 인벤토리/상점 2D 아이콘 시트 |
| `prompts/ui_elements.md` | 체력·스태미나 바, 원형 게이지, 9-slice 프레임, 버튼, 미니맵 테두리, 카드 슬롯, 히트 VFX |
| `prompts/environment.md` | 360° 스카이박스, seamless 지형 타일, 풀·나무 알파 프롭 |
| `prompts/prompts.json` | 위 전부의 기계용 원본 |

프롬프트에 들어가는 것은 전부 측정값입니다 — 팔레트 hex, 셀 밴드 수, 외곽선 색·두께(폭 대비), 등신·어깨 비,
HUD 점유율·여백·강조색, 수평선 비율·안개 강도. 1080p 기준 픽셀값(아이콘 높이·게이지 반지름·HUD 면적)도 함께 계산해 넣습니다.

`prompts.json` 계약:

```json
{
  "schema": "game-style-skill-forge/prompts@1",
  "style_lock": {"text": "...", "keywords": ["..."], "palette_hex": {"sky": "#84a8b1"}},
  "negative_prompt": "...",
  "negative_prompt_3d": "...",
  "palette_hex": {"...": "#..."},
  "constraints": {"cel_bands": 4, "outline": {}, "hud": {}, "atmosphere": {}, "camera": {}, "lighting": {}},
  "provenance": {"hud": "measured", "character_proportions": "suggested"},
  "categories": {
    "character": [{"id": "character.sprite_2d", "kind": "image", "prompt": "...", "negative_prompt": "...", "params": {}}],
    "items": [], "ui_elements": [], "environment": []
  }
}
```

- 에이전트·스크립트는 `categories.<name>[i].prompt` 를 꺼내 `style_lock.text` 를 뒤에 붙이면 됩니다. 3D 항목은 `kind: "mesh"` 이고 `params` 에 자세(A-pose)·폴리곤 목표·텍스처·포맷이 들어 있습니다.
- 한 패키지가 재지 않은 항목은 지어내지 않습니다. 캐릭터 패키지의 HUD·환경 비율, 환경 패키지의 캐릭터 비율은
  `provenance` 에 `suggested` 로 표시되고 문서에도 제안값이라고 적힙니다.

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

### 캐릭터 검증 기준 (`character_measure.py`)

| 항목 | 기준 | 의미 |
| --- | --- | --- |
| `palette_de_mean` | ≤ 12 | 7색 캐릭터 팔레트와 렌더 클러스터 평균 ΔE (조명 밴드는 밝은 톤으로 매칭) |
| `skin_de` · `hair_de` | ≤ 10 · ≤ 14 | 피부(밝은 톤)·머리카락 ΔE |
| `head_to_body` | ≤ 0.9 heads | 렌더 실루엣의 목선 기준 등신 오차 |
| `shoulder` | ≤ 0.55 | 어깨/머리 폭 비 오차 |
| `cel_bands` | ±1 | 의상 램프의 셀 단수 (측정 기준값 대비) |
| `outline` | 존재 + ≥ 0.8px | 윤곽선 검출 여부·두께 |
| `console_errors` | 0 | 렌더 중 콘솔/페이지 에러 |

비율은 뷰별로 따로 재고, 어깨가 머리보다 뚜렷하게 넓지 않은 뷰(순수 측면)는 등신 계산에서 제외합니다.

## 첫 MVP — 젤다: 야생의 숨결

- 수집: Fandom Zelda Wiki 공개 화면 **8장** (1280x720 ~ 2048x1152), 그중 스타일 패밀리 6장 분석
  - 주의: 한겨울 설원/사막 같은 변형 환경은 `variant_frames`로 분리
- 측정: 평균 L* 70, 채도 0.23, 명암비 3.2:1, 수평선 37%
- 팔레트: sky `#84a8b1` · foliage `#aac982` · terrain `#86ad8d` · highlight `#d9e4c9` ·
  shadow `#647970` · haze `#a4aa94` · accent `#83ad53`
- Verifier: **PASS** (전 항목 통과) — `gallery/zelda-botw/verification.json`

렌더 예시: `gallery/zelda-botw/verification/render.png`

## 캐릭터 MVP — 젤다: 야생의 숨결 / 링크

- 수집: Fandom Zelda Wiki의 BotW 링크 전신·반신 레퍼런스 **8장** (단일 인물·전신 비율·로고 배제 필터 통과분)
- 측정: **6.51등신**, 어깨/머리 폭 **1.91**, 머리 폭/높이 1.29, 외곽선 `#4a4843` 7px(폭의 1.26%), 림라이트 왼쪽 강도 1.0
- 팔레트: skin `#f7d2b1` / `#7e664c`, hair `#e3b578`, 의상 `#009ed1` / `#745b40`,
  장식 `#ce901a`, 홍채 `#4b3d2d`(표본 부족으로 유도값)
- 셀 밴드: 측정 2단 → 하네스는 4단 램프로 양자화(부드러운 셀 셰이딩)
- Verifier: **PASS 87.8/100** (등신 오차 0.42, 어깨 오차 0.33, 팔레트 ΔE 4.9, 윤곽선 4px, 콘솔 에러 0)
- 렌더: `gallery/zelda-botw-character/verification/render.png` (정면·3/4·측면·후면)

## 실패 학습 루프 (`failure-trace`)

검증 실패는 그때마다 커밋하지 않습니다. `scripts/export_failure_trace.py`가 `gallery/*/verification.json(.failed)`와
3층 QA 리포트를 모아 **동일 signature 중복 제거 → 해결 동반/반복 임계 필터 → 배치 레코드**로 승격하고,
운영 메모리 저장소에 넣을 `memory-ingest` 실행 계획을 만듭니다. 원본 로그·렌더는 이 저장소에만 두고
`team-memory-kit`(1층 범용 도구)에는 아무것도 쓰지 않습니다.

```bash
# 해결이 확인된 실패만 (기본)
python3 scripts/export_failure_trace.py --out-dir .cache/failure-traces/resolved

# 해결 전 반복 실패 트리아지 (3회 이상)
python3 scripts/export_failure_trace.py --mode aggregate --min-occurrences 3 \
  --out-dir .cache/failure-traces/batch
```

규격: [`docs/failure-trace-contract.md`](docs/failure-trace-contract.md) · 소비 계층 규격:
`game-studio-infra`의 `docs/style-pipeline-contract.md`.

## 테스트

```bash
python3 -m pytest tests -q
```

- 단위: 색 변환(ΔE/HSV), 정규화·dHash, 프레임 선별, 수집기(중복 제거·합성 폴백), 추출기, 합성기
- 캐릭터: 인물 프레임 선별(반신 거부), 실루엣 분해(등신·팔레트·외곽선·밴드), 4계층 패키지 구조,
  의존성 없는 하네스 검사, 채점 게이트 실패 케이스
- 채점: 동일 이미지 PASS / 회색 이미지 FAIL / 콘솔 에러 FAIL
- 프롬프트: 4개 카테고리 생성, `prompts.json` 계약(스타일 잠금·네거티브·팔레트·params), 측정값 주입(hex·밴드·수평선·HUD),
  미측정 항목의 `suggested` 표시, SKILL.md 섹션 멱등성, `prompts` CLI
- E2E: `forge.py run` (오프라인 프레임) → `verification.json` PASS + `prompts/` 생성 — 환경 모드와 캐릭터 모드 각각
- 브라우저가 없는 환경에서는 E2E·렌더 테스트가 자동 skip 됩니다.

## 주의

- 수집한 게임 화면은 분석용 Golden Reference로만 사용합니다. `.cache/<slug>/frames/`는 `.gitignore` 대상이며,
  **원본 이미지 자체를 저장소에 커밋·재배포하지 않습니다.**
- 생성물은 스타일 수치·규칙이며 원작 에셋을 복제하지 않습니다. `assets/`의 PNG는 코드로 생성한 노이즈/룩업입니다.
- `SKILL.md`·`look.md`의 수치는 측정값입니다. 추정이 섞인 항목(카메라 오프셋 등)은 문서에 규칙으로 명시했습니다.

## 로드맵

- P1: 게임 3종 이상 축적(동물의 숲·발라트로 등), 실내/야간 스타일 변형 지원
- P1: 캐릭터 모드에 포즈/표정 레퍼런스 추가(현재는 A포즈 턴어라운드만)
- P1: CSS/Three.js/Unity(URP) 타깃별 harness 템플릿
- P1: 환경/캐릭터 패키지가 서로의 측정값을 참조하는 크로스 패키지 프롬프트
- P2: 씬 그래프 수준 이미지 비교(구도·실루엣)

계보: 게시판 Gemini 제안(2026-12-07) · papercraft 4계층 설계 원리 · 운영 agent:daeguru (Daegu Agent Crew)

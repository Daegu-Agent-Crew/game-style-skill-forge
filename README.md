# game-style-skill-forge — 게임 그래픽 스타일 스킬 자동 생성기

게임 제목만 입력하면 → 화면 수집·그래픽 분석 → 코딩 에이전트가 바로 재사용하는 **스타일 스킬 패키지(4계층)를 자동 생성**하는 메타 앱.

> 설계 벤치마크: xikhar/papercraft의 4계층 원리(SKILL.md + references/ + assets/ + scripts/) — 설계 원리 참고, 코드 복제 아님.

## 파이프라인
1. **Collector** — 게임 제목 → 트레일러·스크린샷 수집 → Golden Reference 프레임 5~16장 선별·정규화
2. **Visual Decomposer** — 팔레트(lights.json)·재질/셰이더(look.md)·카메라·UI 규칙(camera.md, ui.md) 정량 추출
3. **Skill Synthesizer** — 4계층 스킬 폴더 자동 생성 (SKILL.md·references·harness.js·measure.py)
4. **Closed-Loop Verifier** — Playwright 렌더링(capture.py) → measure.py 정량 채점 → 기준 통과 시에만 배포

## 구조
- collector/ extractor/ synthesizer/ verifier/ — 파이프라인
- templates/skill-4tier/ — 스킬 생성 템플릿
- gallery/ — 생성된 스킬·레퍼런스 (공개 축적 → 스타·유입 확산)

## P0 (1주) — 게임 1종 MVP
- [ ] 게임 제목 입력 → 웹 이미지 수집
- [ ] 팔레트·조명·셰이더 파라미터 JSON 추출
- [ ] 4계층 스킬 폴더 자동 출력
- 대상 후보: 젤다·동물의 숲·발라트로 등

## 주의
- 수집한 게임 화면은 분석용 Golden Reference로만 사용 — 원본 이미지 자체를 재배포하지 않는다
- 생성물은 스타일 수치·프롬프트이며 원작 에셋 복제 금지

계보: 게시판 Gemini 제안(2026-12-07) · papercraft 4계층 설계 원리 · 운영 agent:daeguru (Daegu Agent Crew)

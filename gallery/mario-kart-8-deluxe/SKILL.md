---
name: mario-kart-8-deluxe-style
description: 재현 가능한 Mario Kart 8 Deluxe 그래픽 스타일 스킬 — 팔레트·조명·셰이더·카메라·HUD 규칙과 검증 하네스. temperate-grassland 톤의 3D/2D 씬을 만들 때 읽는다.
---

# Mario Kart 8 Deluxe — Style Skill

이 스킬은 Mario Kart 8 Deluxe의 실제 화면 **4장**을 픽셀 분석해 만든 스타일 규격입니다.
모든 수치는 측정값이며, `scripts/measure.py`로 렌더 결과를 다시 채점할 수 있습니다.

- 스타일 패밀리: `temperate-grassland` (같은 게임의 다른 환경은 variants로 기록됨)
- 평균 휘도 **L\* 67**, 평균 채도 **0.26**, 명암비 **4.3:1**
- 수평선 위치 **0.32**, FOV **70°**, 셀 밴드 **4단**
- HUD 점유율 **7%**, 강조색 `#be9e5d`

## 1. 팔레트 (필수 토큰)

| role | hex | share | 사용처 |
| --- | --- | --- | --- |
| sky | `#93c7c6` | 19% | 하늘 상단, 원경 베이스 |
| foliage | `#778240` | 4% | 풀·수관 중간톤 |
| terrain | `#789b9a` | 14% | 지면·바위·길 |
| accent | `#be9e5d` | 2% | HUD·발광 오브젝트 |
| highlight | `#b6d6be` | 11% | 역광 하이라이트, 블룸 코어 |
| shadow | `#6a826a` | 3% | 그림자, 접지부 |
| haze | `#94ac8d` | 47% | 거리 안개, 수평선 |

`assets/tokens.json`·`assets/tokens.css`에 동일한 값이 들어 있습니다. 색을 새로 만들지 말고 이 토큰만 쓰세요.

## 2. 씬을 세우는 순서

1. **하늘**: 상단 `#93c7c6` → 수평선 `#94ac8d` 그라데이션. 수평선은 화면 높이의 32% 지점.
2. **원경**: 안개색 `#94ac8d` 쪽으로 채도가 빠진 능선 2~3겹. 원경은 밝고 저채도, 근경은 어둡고 고채도.
3. **지형**: 지면은 `#789b9a` → `#778240` → 그림자 `#6a826a`로 이어지는 4단 셀 밴드.
4. **디테일**: 근경에만 풀·바위·나무를 배치. 원경에는 디테일을 넣지 않는다.
5. **광원**: 키 라이트 방위 158°, 림라이트 강도 0.55, 블룸 임계 0.65·강도 0.33.
6. **HUD**: `#be9e5d` 하나만 강조색으로. 여백 4% 이상.

## 3. 셰이더 / 머티리얼 규칙

- 램프: `t = floor(dot(N,L) * 4) / (4 - 1)` — 계단 사이는 `smoothstep`으로 2~3px만 부드럽게.
- 그림자 색은 검정이 아니라 `#6a826a`. 하이라이트는 흰색이 아니라 `#b6d6be`로 클램프.
- 안개: `f = 1 - exp(-depth * 0.067)`; 색은 `#94ac8d`. 원경 실루엣이 사라지지 않을 만큼만.
- 림라이트: 역광 실루엣에 `#b6d6be`를 0.55 세기로. 전면에는 넣지 않는다.
- 블룸: 루마 0.65 이상만, 강도 0.33. 지면에는 블룸 금지.
- 후처리: 비네트 ≤ 5%, 채도 일괄 상승 금지(색상 분리로 해결).

GLSL/CSS 토큰은 `assets/shader-tokens.glsl`, `assets/tokens.css` 참고.

## 4. 카메라

- FOV 70°, 3인칭 오프셋 `(0.0, 1.7, 4.5)`, 피치 -8°.
- 수평선 32%, 레이어 비율 far 9% / mid 14% / near 18%.
- 캐릭터는 화면 높이의 약 18%, 좌·우 3분면에 배치.

자세한 규칙: `references/camera.md`.

## 5. HUD

`references/ui.md` 참고. 핵심만: 점유율 7% 이하, 여백 4% 이상, 강조색 `#be9e5d` 하나.

## 6. 바로 실행해서 확인하기

```bash
# 1) 브라우저에서 하네스 열기
open scripts/harness.html            # 또는 아무 정적 서버로 열기

# 2) 렌더 결과를 정량 채점 (PASS/FAIL)
python scripts/measure.py --render shot.png --target references/lights.json
```

하네스 `scripts/harness.js`는 의존성 없는 Canvas2D 데모 씬입니다.
셀 밴드 지형·풀·하늘 그라데이션·림라이트·미니멀 HUD가 실제로 렌더되며,
`window.__harnessReady === true`가 되면 캡처 준비가 끝난 것입니다.

## 7. 검증 기준 (measure.py)

| 항목 | 허용 오차 |
| --- | --- |
| 팔레트 ΔE 평균 | ≤ 10.0 |
| 팔레트 ΔE p90 | ≤ 15.0 |
| 영역(하늘/중경/지면) ΔE 최대 | ≤ 13.0 |
| 휘도 평균 차 | ≤ 8.0 |
| 채도 평균 차 | ≤ 0.07 |
| 휘도 히스토그램 L1 | ≤ 0.5 |
| 콘솔 에러 | 0 |

## 8. 하지 말 것

- 원작의 텍스처·모델·UI 이미지를 복사하지 않는다. 이 스킬은 수치와 규칙만 담는다.
- 검증 없이 "비슷하다"고 말하지 않는다. `measure.py`가 PASS여야 완료다.
- 팔레트를 임의로 늘리지 않는다. 5~8개 토큰이 이 스타일의 전부다.

<!-- asset-prompts:start -->
## 에셋 생성 프롬프트 (`prompts/`)
`python3 forge.py prompts --slug mario-kart-8-deluxe` 로 이 패키지의 생성 프롬프트 — `prompts/character.md`·`items.md`·`ui_elements.md`·`environment.md`·`prompts.json` — 을 만든다.
측정된 팔레트 hex·셀 밴드·외곽선·비율이 이미지/3D 생성 모델 프롬프트로 주입된다.
<!-- asset-prompts:end -->

---
생성: game-style-skill-forge · 2026-12-09T06:45:29+00:00 · 프레임 출처는 `references/SOURCES.md`

---
name: paper-mario-ttyd-character-style
description: 재현 가능한 Paper Mario: The Thousand-Year Door의 Paper Mario 캐릭터 스타일 스킬 — 등신·비율·팔레트·셀 셰이딩·외곽선·림라이트 규칙과 3D 턴어라운드 하네스. 이 게임의 캐릭터를 3D/2D로 세울 때 읽는다.
---

# Paper Mario — Character Style Skill (Paper Mario: The Thousand-Year Door)

이 스킬은 Paper Mario: The Thousand-Year Door의 Paper Mario 레퍼런스 **5장**을 실루엣 분리로 픽셀 분석해 만든 캐릭터 규격입니다.
모든 수치는 측정값이고, `scripts/character_measure.py`로 3D 렌더를 다시 채점할 수 있습니다.

- 등신 **6.50** (머리 높이 = 전체의 15.4%), 어깨/머리 폭 **1.11**
- 세그먼트: 머리 15.0% / 몸통 43.0% / 다리 42.0%
- 외곽선 **있음** · `#443d36` · 4.0px (폭의 1.9%)
- 셀 밴드 **4단** (측정 3단을 4단 램프로 양자화), 그림자 리프트 **0.64**
- 림라이트 오른쪽 · `#f3efe6` · 강도 **1.00**
- 키 라이트 방위 **45°**

## 1. 팔레트 (필수 토큰)

| role | hex | 신뢰도 | 쓰임 |
| --- | --- | --- | --- |
| skin_lit | `#e7c39d` | 1.00 | 피부 밝음 |
| skin_shadow | `#34896b` | 1.00 | 피부 그림자 |
| hair | `#e1c367` | 1.00 | 머리카락 |
| outfit_primary | `#3764a1` | 1.00 | 의상 주색 |
| outfit_secondary | `#bb8e6c` | 1.00 | 의상 보조 |
| trim_accent | `#d8b053` | 1.00 | 장식·금속 |
| eye_accent | `#22503e` | 0.00 | 눈(홍채) |

`assets/tokens.json`·`assets/tokens.css`에 같은 값이 들어 있습니다. 이 일곱 개 밖의 색을 몸에 쓰지 마세요.

## 2. 캐릭터를 세우는 순서

1. **비율 먼저**: 전체 키를 1로 두고 머리 높이를 `1 / 6.50`로 잡습니다. 어깨 폭은 머리 폭의 1.11배.
2. **몸통/다리**: 다리 42.0%, 몸통 43.0% 지점에 골반을 둡니다. 이 순서를 바꾸면 등신이 무너집니다.
3. **피부 2톤**: 얼굴은 `#e7c39d`, 턱밑·머리카락 아래는 `#34896b`. 그림자는 검정이 아니라 이 색입니다.
4. **의상 2톤**: `#3764a1` / `#bb8e6c`, 금속·장식은 `#d8b053` 하나만.
5. **눈**: `#22503e`은 홍채에만. 발광체로 쓰지 않습니다.
6. **외곽선**: `#443d36` 역헐(inverted hull) 패스.
7. **광원**: 키 라이트 방위 45°, 림라이트는 오른쪽 실루엣에 강도 1.00.

## 3. 셰이딩 규칙

- 램프: `t = floor(dot(N,L) * 4) / (4 - 1)`. 계단 경계는 2~3px만 `smoothstep`.
- 그림자 색은 `#34896b` 계열로 틴트하고, 리프트는 0.64 (피부 그림자/밝은 피부의 L* 비).
- 하이라이트는 흰색으로 클램프하지 않고 피부·의상 기본색을 4%만 밝게.
- 림은 `pow(1 - N·V, 2)`에 오른쪽 방향 게이트를 곱해 실루엣에만.
- 외곽선은 내부 색경계(벨트, 장식)에 넣지 않습니다 — 거기는 명도로 분리합니다.

## 4. 3D 턴어라운드 하네스

`scripts/character-harness.html`을 열면 1280×720 캔버스에 **정면 0° / 3-4 35° / 측면 90° / 후면 180°** 네 뷰가 렌더됩니다.

- 렌더러는 **의존성 없는 WebGL2**입니다. Three.js도 CDN도 쓰지 않으므로 오프라인·`file://`·헤드리스 크로미움에서 그대로 동작합니다.
- 메시는 이 문서의 비율(등신·어깨·세그먼트)로 절차 생성되고, 셰이더는 `4`단 셀 램프 + 림라이트, 외곽선은 역헐 패스로 그립니다.
- 모든 토큰은 `references/character.json`·`references/lights.json`에서 주입됩니다. 값을 바꾸려면 JSON을 고치고 다시 여세요.
- `window.__harnessReady === true`가 되면 캡처 준비 완료입니다.

## 5. 검증

```bash
python scripts/character_measure.py --render shot.png --target references/character.json --lights references/lights.json
```

| 항목 | 허용 오차 |
| --- | --- |
| 캐릭터 팔레트 ΔE 평균 | ≤ 12 |
| 피부 ΔE | ≤ 10 |
| 등신 오차 | ≤ 0.9 heads |
| 어깨/머리 비 오차 | ≤ 0.55 |
| 셀 밴드 수 | ±1 |
| 외곽선 | 측정값과 ±1.5px, 존재 여부 일치 |
| 콘솔 에러 | 0 |

## 6. 하지 말 것

- 원작의 텍스처·모델·아트를 복사하지 않습니다. 이 스킬은 수치와 규칙만 담습니다.
- 등신을 임의로 늘리거나 줄이지 않습니다. 6.50가 이 캐릭터의 정체성입니다.
- 검증 없이 "비슷하다"고 말하지 않습니다. `character_measure.py`가 PASS여야 완료입니다.

<!-- asset-prompts:start -->
## 에셋 생성 프롬프트 (`prompts/`)

측정값을 이미지·3D 생성 모델 프롬프트로 바로 쓸 수 있게 뽑아 둔 폴더입니다.
`scripts/`가 장면을 **재현**하는 하네스라면, `prompts/`는 새 에셋을 **생성**하는 쪽입니다.

| 파일 | 내용 |
| --- | --- |
| `prompts/character.md` | 2D 스프라이트 · 정면·측면·후면 캐릭터 시트 · Meshy/Tripo 3D (A-pose) |
| `prompts/items.md` | 무기·포션·상자·수집품 3D 프롭 + 인벤토리/상점 2D 아이콘 시트 |
| `prompts/ui_elements.md` | 체력·스태미나 바, 프레임, 버튼, 미니맵 테두리, 카드 슬롯, 히트 VFX |
| `prompts/environment.md` | 스카이박스, 지형 타일, 풀·나무 프롭 |
| `prompts/prompts.json` | 위 전부의 기계용 원본 — 에이전트·스크립트가 파싱해 바로 호출 |

```bash
# 이미 만든 패키지에서 프롬프트만 다시 뽑기
python3 forge.py prompts --slug paper-mario-ttyd-character
```

`prompts.json` 구조:

```json
{
  "style_lock": {"text": "...", "keywords": ["..."], "palette_hex": {"...": "#..."}},
  "negative_prompt": "...",
  "palette_hex": {"...": "#..."},
  "constraints": {"cel_bands": 4, "outline": {}, "hud": {}, "atmosphere": {}},
  "categories": {
    "character": [{"id": "character.sprite_2d", "kind": "image", "prompt": "...", "negative_prompt": "...", "params": {}}],
    "items": [],
    "ui_elements": [],
    "environment": []
  }
}
```

- 모든 프롬프트에 `style_lock.text`를 뒤에 붙이면 팔레트·셀 밴드·외곽선이 고정됩니다.
- 3D 항목은 `kind: "mesh"`이고 `params`에 자세(A-pose)·폴리곤 목표·텍스처·포맷이 들어 있습니다.
- 측정하지 않은 값(캐릭터 패키지의 HUD·환경 비율 등)은 `provenance`에 `suggested`로 표시됩니다. 측정값으로 취급하지 마세요.
- 팔레트 hex `#d8b053`는 HUD 강조색입니다. 에셋 전체를 이 색으로 칠하지 않습니다.
<!-- asset-prompts:end -->
---

생성: game-style-skill-forge (character mode) · 2026-12-09T06:47:00+00:00 · 레퍼런스 출처는 `references/SOURCES.md`

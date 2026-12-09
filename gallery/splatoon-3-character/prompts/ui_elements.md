# Splatoon 3 — UI 요소 · HUD · VFX 생성 프롬프트

`splatoon-3-character` 패키지의 HUD 점유율·안전 여백·강조색을 그대로 반영한 UI 프롬프트입니다.
기계용 원본은 `prompts/prompts.json`의 `categories.ui_elements`.

## 0. HUD 예산 (측정값)

| 항목 | 값 |
| --- | --- |
| HUD 점유율 | 3.0% (1080p에서 약 62,207 px²) |
| 안전 여백 | 4.0% (1080p에서 약 77 px) |
| 강조색 | `#0130c6` — 한 화면에 한 곳만 |
| 아이콘 높이 | 프레임 높이의 2.2% ≈ 24 px |
| 아이콘 간격 | 0.4% ≈ 4 px |
| 원형 게이지 반지름 | 프레임 폭의 3.5% ≈ 67 px |
| 강조색 외 채움 | `#022a86`(어두운 트랙) · `#4363bc`(1px 내부 하이라이트) |

```text
Splatoon 3 stylised game look; character cel shading measured from reference figures; palette locked to skin_lit #4363bc, skin_shadow #022a86, hair #1c3288, outfit_primary #d1bfb1, outfit_secondary #4c67b6, trim_accent #0130c6, eye_accent #071c4d; 4-band cel ramp for cloth and skin (measured 2 tones, quantised); shadows tinted toward #022a86, never #000000; highlights clamp at #4363bc, never #ffffff; rim light 1.00 in #fefffd on the right silhouette; proportions 5.42 heads, shoulder width 1.48× head width, key light azimuth 45°; outline #856360 at 2.02% of figure width (7px on a 960px figure), inverted-hull pass, never pure black, never on interior colour breaks.
```

## 1. 체력 · 스태미나 바

```text
game HUD health row, 5 identical heart-cell segments in one row, each cell 24 px tall at 1080p with 4 px gaps, filled cells #0130c6 flat, empty cells #022a86 at 35% opacity, 1 px inner highlight #4363bc at 85% opacity, no bevel, no gloss, rounded 3 px corners, transparent background, horizontal sprite strip, HUD footprint under 3.0% of the screen
```

## 2. 원형 게이지

```text
circular stamina gauge, outer radius 67 px at 1080p, 3 px arc stroke, track #022a86 at 40% opacity, fill #0130c6, start at 12 o'clock running clockwise, no tick marks, no numbers, no glow beyond a 1 px #4363bc inner edge, transparent centre, flat vector, anti-aliased
```

## 3. 패널 프레임 (9-slice)

```text
9-slice game UI panel frame, 2 px border, fill #022a86 at 60% opacity, 1 px inner line #4363bc at 70%, corner radius 8 px, one small corner mark in #0130c6 at the top-left only, otherwise no ornament, seamless stretchable centre, transparent outside the frame
```

## 4. 버튼 (기본 / 눌림)

```text
game UI button set, two states side by side: normal fill #d1bfb1, pressed fill #022a86, 320x96 each, corner radius 10 px, 1 px top highlight #4363bc at 80%, 2 px underline in #0130c6 on the normal state, no gradient, no gloss, empty label area, transparent background
```

## 5. 미니맵 테두리

```text
circular minimap frame, outer radius 67 px at 1080p, 3 px ring #4363bc at 85%, 1 px outer ring #022a86, north marker triangle in #0130c6, transparent interior, flat vector, no map content
```

## 6. 카드 슬롯 (인벤토리 · 파티)

```text
inventory card slot, 128x128, corner radius 8 px, inner fill #022a86 at 25% opacity, 1 px outline #4363bc at 70%, 3 px rarity ribbon in #0130c6 on the left edge, empty state with no icon, transparent background, flat
```

## 7. 파티클 · 히트 이펙트

```text
hit spark VFX sprite sheet, 8 frames in a 4x2 grid, 256x256 per frame, additive blend on pure black, core #4363bc, mid #0130c6, falling off to #1c3288 at the edges, radial shards plus a 2-frame flash, no motion blur longer than one frame, consistent centre point across frames
```

**Negative (2D 공통)**

```text
photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, black outline everywhere, pure black shadows, pure white blown highlights, oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, lens dirt, chromatic aberration wider than the frame edge, text, caption, watermark, signature, UI labels baked into the art, direct copy of the source game's character, logo, trademark, extra limbs, fused fingers, malformed hands, asymmetric eyes, duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry
```

권장 파라미터: `{"width": 1024, "height": 512, "aspect": "2:1", "background": "pure black (additive)"}`

## 8. 붙일 때 지키는 규칙

- HUD 전체 면적이 3.0%를 넘으면 이 스타일이 아닙니다. 프레임을 줄이지 말고 요소를 빼세요.
- 안전 여백 4.0% 안쪽에는 아무것도 앵커하지 않습니다.
- 강조색 `#0130c6`은 체력·스태미나·목표 마커 중 **한 번에 하나**만.
- 아이콘 안에 그라디언트 금지. 텍스트는 12~16px 상당, `#4363bc` 85% 불투명도, 그림자 1px 이하.
- 상태가 바뀔 때만 나타납니다. 등장은 150~250ms 페이드, 바운스 금지.

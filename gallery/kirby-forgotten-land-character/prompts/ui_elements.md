# Kirby and the Forgotten Land — UI 요소 · HUD · VFX 생성 프롬프트

`kirby-forgotten-land-character` 패키지의 HUD 점유율·안전 여백·강조색을 그대로 반영한 UI 프롬프트입니다.
기계용 원본은 `prompts/prompts.json`의 `categories.ui_elements`.

## 0. HUD 예산 (측정값)

| 항목 | 값 |
| --- | --- |
| HUD 점유율 | 3.0% (1080p에서 약 62,207 px²) |
| 안전 여백 | 4.0% (1080p에서 약 77 px) |
| 강조색 | `#ffe635` — 한 화면에 한 곳만 |
| 아이콘 높이 | 프레임 높이의 2.2% ≈ 24 px |
| 아이콘 간격 | 0.4% ≈ 4 px |
| 원형 게이지 반지름 | 프레임 폭의 3.5% ≈ 67 px |
| 강조색 외 채움 | `#a08889`(어두운 트랙) · `#f5b2c8`(1px 내부 하이라이트) |

```text
Kirby and the Forgotten Land stylised game look; character cel shading measured from reference figures; palette locked to skin_lit #f5b2c8, skin_shadow #a08889, hair #ed87b4, outfit_primary #e85076, outfit_secondary #ffe43b, trim_accent #ffe635, eye_accent #5e504f; 4-band cel ramp for cloth and skin (measured 2 tones, quantised); shadows tinted toward #a08889, never #000000; highlights clamp at #f5b2c8, never #ffffff; rim light 0.87 in #ffffff on the right silhouette; proportions 7.00 heads, shoulder width 1.29× head width, key light azimuth 45°; outline #6d5e61 at 0.51% of figure width (4px on a 960px figure), inverted-hull pass, never pure black, never on interior colour breaks.
```

## 1. 체력 · 스태미나 바

```text
game HUD health row, 5 identical heart-cell segments in one row, each cell 24 px tall at 1080p with 4 px gaps, filled cells #ffe635 flat, empty cells #a08889 at 35% opacity, 1 px inner highlight #f5b2c8 at 85% opacity, no bevel, no gloss, rounded 3 px corners, transparent background, horizontal sprite strip, HUD footprint under 3.0% of the screen
```

## 2. 원형 게이지

```text
circular stamina gauge, outer radius 67 px at 1080p, 3 px arc stroke, track #a08889 at 40% opacity, fill #ffe635, start at 12 o'clock running clockwise, no tick marks, no numbers, no glow beyond a 1 px #f5b2c8 inner edge, transparent centre, flat vector, anti-aliased
```

## 3. 패널 프레임 (9-slice)

```text
9-slice game UI panel frame, 2 px border, fill #a08889 at 60% opacity, 1 px inner line #f5b2c8 at 70%, corner radius 8 px, one small corner mark in #ffe635 at the top-left only, otherwise no ornament, seamless stretchable centre, transparent outside the frame
```

## 4. 버튼 (기본 / 눌림)

```text
game UI button set, two states side by side: normal fill #e85076, pressed fill #a08889, 320x96 each, corner radius 10 px, 1 px top highlight #f5b2c8 at 80%, 2 px underline in #ffe635 on the normal state, no gradient, no gloss, empty label area, transparent background
```

## 5. 미니맵 테두리

```text
circular minimap frame, outer radius 67 px at 1080p, 3 px ring #f5b2c8 at 85%, 1 px outer ring #a08889, north marker triangle in #ffe635, transparent interior, flat vector, no map content
```

## 6. 카드 슬롯 (인벤토리 · 파티)

```text
inventory card slot, 128x128, corner radius 8 px, inner fill #a08889 at 25% opacity, 1 px outline #f5b2c8 at 70%, 3 px rarity ribbon in #ffe635 on the left edge, empty state with no icon, transparent background, flat
```

## 7. 파티클 · 히트 이펙트

```text
hit spark VFX sprite sheet, 8 frames in a 4x2 grid, 256x256 per frame, additive blend on pure black, core #f5b2c8, mid #ffe635, falling off to #ed87b4 at the edges, radial shards plus a 2-frame flash, no motion blur longer than one frame, consistent centre point across frames
```

**Negative (2D 공통)**

```text
photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, black outline everywhere, pure black shadows, pure white blown highlights, oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, lens dirt, chromatic aberration wider than the frame edge, text, caption, watermark, signature, UI labels baked into the art, direct copy of the source game's character, logo, trademark, extra limbs, fused fingers, malformed hands, asymmetric eyes, duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry
```

권장 파라미터: `{"width": 1024, "height": 512, "aspect": "2:1", "background": "pure black (additive)"}`

## 8. 붙일 때 지키는 규칙

- HUD 전체 면적이 3.0%를 넘으면 이 스타일이 아닙니다. 프레임을 줄이지 말고 요소를 빼세요.
- 안전 여백 4.0% 안쪽에는 아무것도 앵커하지 않습니다.
- 강조색 `#ffe635`은 체력·스태미나·목표 마커 중 **한 번에 하나**만.
- 아이콘 안에 그라디언트 금지. 텍스트는 12~16px 상당, `#f5b2c8` 85% 불투명도, 그림자 1px 이하.
- 상태가 바뀔 때만 나타납니다. 등장은 150~250ms 페이드, 바운스 금지.

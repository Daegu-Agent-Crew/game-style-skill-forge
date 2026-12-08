# The Legend of Zelda: Breath of the Wild — 배경 · 타일 · 스카이박스 생성 프롬프트

`zelda-botw-character` 패키지의 수평선 비율·안개·셀 밴드·팔레트를 그대로 주입한 환경 프롬프트입니다.
기계용 원본은 `prompts/prompts.json`의 `categories.environment`.

> ⚠ 이 패키지는 캐릭터 전용이라 환경 측정값이 없습니다. 수평선·안개 강도·FOV·레이어 비율은 **제안값**이며, 그대로 쓰기 전에 같은 게임의 환경 모드 패키지를 만들어 그 수치를 쓰는 편이 좋습니다. 배경색은 캐릭터 레퍼런스의 배경(top `#fefefe` / bottom `#e5e5e5`)을 씁니다.

## 0. 원경을 세우는 규칙

| 항목 | 값 | 의미 |
| --- | --- | --- |
| 수평선 | 40.0% | 화면 높이 기준, 스카이박스에서도 같은 위치 |
| 안개색 · 강도 | `#e5e5e5` · 0.12 | 원경은 채도·대비부터 빠지고 밝기가 마지막에 빠짐 |
| 레이어 디테일 | far 10.0% / mid 18.0% / near 22.0% | 디테일은 근경에만 |
| 셀 밴드 | 4단 | 지형도 같은 램프 |
| 카메라 FOV | 60° | 65~75 밖이면 원경이 뭉개지거나 복도가 됨 |
| 캐릭터 화면 비중 | 20.0% | 하단 3분면 배치 |

```text
The Legend of Zelda: Breath of the Wild stylised game look; character cel shading measured from reference figures; palette locked to skin_lit #f7d2b1, skin_shadow #7e664c, hair #e3b578, outfit_primary #009ed1, outfit_secondary #745b40, trim_accent #ce901a, eye_accent #4b3d2d; 4-band cel ramp for cloth and skin (measured 2 tones, quantised); shadows tinted toward #7e664c, never #000000; highlights clamp at #f7d2b1, never #ffffff; rim light 1.00 in #fdfefc on the left silhouette; proportions 6.51 heads, shoulder width 1.91× head width, key light azimuth 315°; outline #4a4843 at 1.26% of figure width (7px on a 960px figure), inverted-hull pass, never pure black, never on interior colour breaks.
```

## 1. 스카이박스 (360° equirectangular)

```text
360° character presentation stage, 2:1 equirectangular, plain studio gradient from #fefefe at the zenith to #e5e5e5 at the horizon line (40.0% of image height), soft 4-band value steps, a single subtle floor band under the horizon in #7e664c at 12% opacity, no objects, no haze streaks, no sun, no lens flare, left and right edges tile seamlessly
```

**Negative**

```text
photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, black outline everywhere, pure black shadows, pure white blown highlights, oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, lens dirt, chromatic aberration wider than the frame edge, text, caption, watermark, signature, UI labels baked into the art, direct copy of the source game's character, logo, trademark, extra limbs, fused fingers, malformed hands, asymmetric eyes, duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry
```

권장 파라미터: `{"width": 4096, "height": 2048, "aspect": "2:1", "projection": "equirectangular"}`

## 2. 지형 텍스처 타일 (seamless)

```text
seamless tileable ground texture, top-down orthographic, 1024x1024, dry warm grass and dirt, base #e3b578, mid #745b40, shadow clumps #7e664c, sparse highlight #f7d2b1, broken into 4 chromatic steps not noise, no baked directional light, no objects, no text, edges tile perfectly in both axes
```

**Negative**

```text
seam, visible tiling grid, directional sunlight, cast shadows, baked ambient occlusion, objects, props, characters, text, watermark, photograph, depth of field, oversaturated neon, pure black, pure white
```

- 1024×1024를 4~8회 반복해도 이음매가 보이지 않아야 합니다. 원본의 타일감은 **색 단차**로 만들고 노이즈로 덮지 않습니다.
- 원경에 같은 타일을 쓰되, 안개 `#e5e5e5` 쪽으로 채도를 빼고 밝기를 올립니다(채도 먼저, 밝기 나중).

## 3. 식생 프롭 (알파 컷아웃)

### 풀

```text
grass tuft prop on transparent background, 512x512, 7 to 9 blades, lit tips #e3b578, mid #745b40, base #7e664c, 4 flat tones, soft painted edges, wind-friendly curved blades, no ground plane, no shadow, outline: none — alpha edge only
```

### 나무

```text
single stylised tree prop, transparent background, 1024x1024, broad canopy of 3 to 4 overlapping clumps, canopy top #e3b578, underside #745b40, trunk #7e664c, far-side leaves pushed toward #e5e5e5 by 0.12 haze, 4 soft bands, no outline, no cast shadow, silhouette readable at 128 px
```

**Negative**

```text
photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, black outline everywhere, pure black shadows, pure white blown highlights, oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, lens dirt, chromatic aberration wider than the frame edge, text, caption, watermark, signature, UI labels baked into the art, direct copy of the source game's character, logo, trademark, extra limbs, fused fingers, malformed hands, asymmetric eyes, duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry
```

## 4. 씬 조립 순서

1. 스카이박스 — 수평선 40.0%, 안개 `#e5e5e5`.
2. 원경 능선 2~3겹 — 채도·대비를 먼저 빼고, 밝기는 마지막에 올린다.
3. 중경 — 지형 타일 + 바위, far/mid/near 비율 10.0% / 18.0% / 22.0% 유지.
4. 근경 — 풀·나무 프롭, 디테일은 여기에만.
5. 포스트 — 안개 페이드, 블룸은 하이라이트 경계에만, 비네트 5% 이하.

## 5. 검수

- [ ] 수평선이 40.0%에 있는가
- [ ] 원경이 근경과 같은 채도로 그려지지 않았는가
- [ ] 타일 이음매가 보이지 않는가
- [ ] 순흑·순백이 없는가 (그림자 `#7e664c`, 하이라이트 `#f7d2b1`)

# Paper Mario: The Thousand-Year Door — 배경 · 타일 · 스카이박스 생성 프롬프트

`paper-mario-ttyd` 패키지의 수평선 비율·안개·셀 밴드·팔레트를 그대로 주입한 환경 프롬프트입니다.
기계용 원본은 `prompts/prompts.json`의 `categories.environment`.



## 0. 원경을 세우는 규칙

| 항목 | 값 | 의미 |
| --- | --- | --- |
| 수평선 | 41.0% | 화면 높이 기준, 스카이박스에서도 같은 위치 |
| 안개색 · 강도 | `#8cac8d` · 0.38 | 원경은 채도·대비부터 빠지고 밝기가 마지막에 빠짐 |
| 레이어 디테일 | far 7.0% / mid 8.0% / near 16.0% | 디테일은 근경에만 |
| 셀 밴드 | 3단 | 지형도 같은 램프 |
| 카메라 FOV | 70° | 65~75 밖이면 원경이 뭉개지거나 복도가 됨 |
| 캐릭터 화면 비중 | 18.0% | 하단 3분면 배치 |

```text
Paper Mario: The Thousand-Year Door stylised game look; stylised painterly realism, soft cel banding, strong aerial perspective; palette locked to sky #809c96, foliage #b2b496, terrain #87aec4, accent #b9d385, highlight #cce2bd, shadow #769383, haze #8cac8d; 3-band cel ramp (terminators softened to 0.65); shadows tinted toward #769383, never #000000; highlights clamp at #cce2bd, never #ffffff; rim light 0.54 in #8cac8d on the left silhouette; aerial perspective: haze #8cac8d at strength 0.38 from a horizon at 41.0% of frame height; mean saturation 0.27 — separate hues, never a global saturation boost; midtones held at L*70; key light azimuth 315°; no black outlines — silhouettes separate by value and haze, interior forms by value only.
```

## 1. 스카이박스 (360° equirectangular)

```text
equirectangular 360° game skybox, 2:1, horizon line at 41.0% of image height, zenith #809c96 fading to horizon #8cac8d, two or three hazed ridge silhouettes below the horizon with chroma dropping toward #8cac8d (haze strength 0.38), detail energy far 7.0% / mid 8.0%, no clouds with hard edges, no sun disc, no lens flare, painted in 3 soft value bands, left and right edges tile seamlessly
```

**Negative**

```text
photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, black outline everywhere, pure black shadows, pure white blown highlights, oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, lens dirt, chromatic aberration wider than the frame edge, text, caption, watermark, signature, UI labels baked into the art, direct copy of the source game's character, logo, trademark, extra limbs, fused fingers, malformed hands, asymmetric eyes, duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry
```

권장 파라미터: `{"width": 4096, "height": 2048, "aspect": "2:1", "projection": "equirectangular"}`

## 2. 지형 텍스처 타일 (seamless)

```text
seamless tileable ground texture, top-down orthographic, 1024x1024, temperate grassland, base #b2b496, mid #87aec4, shadow clumps #769383, sparse highlight #cce2bd, broken into 3 chromatic steps not noise, no baked directional light, no objects, no text, edges tile perfectly in both axes
```

**Negative**

```text
seam, visible tiling grid, directional sunlight, cast shadows, baked ambient occlusion, objects, props, characters, text, watermark, photograph, depth of field, oversaturated neon, pure black, pure white
```

- 1024×1024를 4~8회 반복해도 이음매가 보이지 않아야 합니다. 원본의 타일감은 **색 단차**로 만들고 노이즈로 덮지 않습니다.
- 원경에 같은 타일을 쓰되, 안개 `#8cac8d` 쪽으로 채도를 빼고 밝기를 올립니다(채도 먼저, 밝기 나중).

## 3. 식생 프롭 (알파 컷아웃)

### 풀

```text
grass tuft prop on transparent background, 512x512, 7 to 9 blades, lit tips #b2b496, mid #87aec4, base #769383, 3 flat tones, soft painted edges, wind-friendly curved blades, no ground plane, no shadow, outline: none — alpha edge only
```

### 나무

```text
single stylised tree prop, transparent background, 1024x1024, broad canopy of 3 to 4 overlapping clumps, canopy top #b2b496, underside #87aec4, trunk #769383, far-side leaves pushed toward #8cac8d by 0.38 haze, 3 soft bands, no outline, no cast shadow, silhouette readable at 128 px
```

**Negative**

```text
photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, black outline everywhere, pure black shadows, pure white blown highlights, oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, lens dirt, chromatic aberration wider than the frame edge, text, caption, watermark, signature, UI labels baked into the art, direct copy of the source game's character, logo, trademark, extra limbs, fused fingers, malformed hands, asymmetric eyes, duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry
```

## 4. 씬 조립 순서

1. 스카이박스 — 수평선 41.0%, 안개 `#8cac8d`.
2. 원경 능선 2~3겹 — 채도·대비를 먼저 빼고, 밝기는 마지막에 올린다.
3. 중경 — 지형 타일 + 바위, far/mid/near 비율 7.0% / 8.0% / 16.0% 유지.
4. 근경 — 풀·나무 프롭, 디테일은 여기에만.
5. 포스트 — 안개 페이드, 블룸은 하이라이트 경계에만, 비네트 5% 이하.

## 5. 검수

- [ ] 수평선이 41.0%에 있는가
- [ ] 원경이 근경과 같은 채도로 그려지지 않았는가
- [ ] 타일 이음매가 보이지 않는가
- [ ] 순흑·순백이 없는가 (그림자 `#769383`, 하이라이트 `#cce2bd`)

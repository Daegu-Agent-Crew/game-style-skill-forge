# Pikmin 4 — 배경 · 타일 · 스카이박스 생성 프롬프트

`pikmin-4` 패키지의 수평선 비율·안개·셀 밴드·팔레트를 그대로 주입한 환경 프롬프트입니다.
기계용 원본은 `prompts/prompts.json`의 `categories.environment`.



## 0. 원경을 세우는 규칙

| 항목 | 값 | 의미 |
| --- | --- | --- |
| 수평선 | 25.0% | 화면 높이 기준, 스카이박스에서도 같은 위치 |
| 안개색 · 강도 | `#99bcc1` · 0.27 | 원경은 채도·대비부터 빠지고 밝기가 마지막에 빠짐 |
| 레이어 디테일 | far 6.0% / mid 15.0% / near 23.0% | 디테일은 근경에만 |
| 셀 밴드 | 4단 | 지형도 같은 램프 |
| 카메라 FOV | 70° | 65~75 밖이면 원경이 뭉개지거나 복도가 됨 |
| 캐릭터 화면 비중 | 18.0% | 하단 3분면 배치 |

```text
Pikmin 4 stylised game look; stylised painterly realism, soft cel banding, strong aerial perspective; palette locked to sky #83acc8, foliage #83ad91, terrain #bac4ab, accent #97c459, highlight #d0e2b4, shadow #71897c, haze #99bcc1; 4-band cel ramp (terminators softened to 0.61); shadows tinted toward #71897c, never #000000; highlights clamp at #d0e2b4, never #ffffff; rim light 0.53 in #99bcc1 on the left silhouette; aerial perspective: haze #99bcc1 at strength 0.27 from a horizon at 25.0% of frame height; mean saturation 0.30 — separate hues, never a global saturation boost; midtones held at L*71; key light azimuth 180°; no black outlines — silhouettes separate by value and haze, interior forms by value only.
```

## 1. 스카이박스 (360° equirectangular)

```text
equirectangular 360° game skybox, 2:1, horizon line at 25.0% of image height, zenith #83acc8 fading to horizon #99bcc1, two or three hazed ridge silhouettes below the horizon with chroma dropping toward #99bcc1 (haze strength 0.27), detail energy far 6.0% / mid 15.0%, no clouds with hard edges, no sun disc, no lens flare, painted in 4 soft value bands, left and right edges tile seamlessly
```

**Negative**

```text
photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, black outline everywhere, pure black shadows, pure white blown highlights, oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, lens dirt, chromatic aberration wider than the frame edge, text, caption, watermark, signature, UI labels baked into the art, direct copy of the source game's character, logo, trademark, extra limbs, fused fingers, malformed hands, asymmetric eyes, duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry
```

권장 파라미터: `{"width": 4096, "height": 2048, "aspect": "2:1", "projection": "equirectangular"}`

## 2. 지형 텍스처 타일 (seamless)

```text
seamless tileable ground texture, top-down orthographic, 1024x1024, temperate grassland, base #83ad91, mid #bac4ab, shadow clumps #71897c, sparse highlight #d0e2b4, broken into 4 chromatic steps not noise, no baked directional light, no objects, no text, edges tile perfectly in both axes
```

**Negative**

```text
seam, visible tiling grid, directional sunlight, cast shadows, baked ambient occlusion, objects, props, characters, text, watermark, photograph, depth of field, oversaturated neon, pure black, pure white
```

- 1024×1024를 4~8회 반복해도 이음매가 보이지 않아야 합니다. 원본의 타일감은 **색 단차**로 만들고 노이즈로 덮지 않습니다.
- 원경에 같은 타일을 쓰되, 안개 `#99bcc1` 쪽으로 채도를 빼고 밝기를 올립니다(채도 먼저, 밝기 나중).

## 3. 식생 프롭 (알파 컷아웃)

### 풀

```text
grass tuft prop on transparent background, 512x512, 7 to 9 blades, lit tips #83ad91, mid #bac4ab, base #71897c, 4 flat tones, soft painted edges, wind-friendly curved blades, no ground plane, no shadow, outline: none — alpha edge only
```

### 나무

```text
single stylised tree prop, transparent background, 1024x1024, broad canopy of 3 to 4 overlapping clumps, canopy top #83ad91, underside #bac4ab, trunk #71897c, far-side leaves pushed toward #99bcc1 by 0.27 haze, 4 soft bands, no outline, no cast shadow, silhouette readable at 128 px
```

**Negative**

```text
photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, black outline everywhere, pure black shadows, pure white blown highlights, oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, lens dirt, chromatic aberration wider than the frame edge, text, caption, watermark, signature, UI labels baked into the art, direct copy of the source game's character, logo, trademark, extra limbs, fused fingers, malformed hands, asymmetric eyes, duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry
```

## 4. 씬 조립 순서

1. 스카이박스 — 수평선 25.0%, 안개 `#99bcc1`.
2. 원경 능선 2~3겹 — 채도·대비를 먼저 빼고, 밝기는 마지막에 올린다.
3. 중경 — 지형 타일 + 바위, far/mid/near 비율 6.0% / 15.0% / 23.0% 유지.
4. 근경 — 풀·나무 프롭, 디테일은 여기에만.
5. 포스트 — 안개 페이드, 블룸은 하이라이트 경계에만, 비네트 5% 이하.

## 5. 검수

- [ ] 수평선이 25.0%에 있는가
- [ ] 원경이 근경과 같은 채도로 그려지지 않았는가
- [ ] 타일 이음매가 보이지 않는가
- [ ] 순흑·순백이 없는가 (그림자 `#71897c`, 하이라이트 `#d0e2b4`)

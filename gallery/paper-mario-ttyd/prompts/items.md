# Paper Mario: The Thousand-Year Door — 아이템 · 프롭 · 아이콘 생성 프롬프트

`paper-mario-ttyd` 패키지의 측정 팔레트·외곽선·셀 밴드를 그대로 주입한 프롭/아이콘 프롬프트입니다.
기계용 원본은 `prompts/prompts.json`의 `categories.items`.

## 0. 공통 스타일 잠금

```text
Paper Mario: The Thousand-Year Door stylised game look; stylised painterly realism, soft cel banding, strong aerial perspective; palette locked to sky #809c96, foliage #b2b496, terrain #87aec4, accent #b9d385, highlight #cce2bd, shadow #769383, haze #8cac8d; 3-band cel ramp (terminators softened to 0.65); shadows tinted toward #769383, never #000000; highlights clamp at #cce2bd, never #ffffff; rim light 0.54 in #8cac8d on the left silhouette; aerial perspective: haze #8cac8d at strength 0.38 from a horizon at 41.0% of frame height; mean saturation 0.27 — separate hues, never a global saturation boost; midtones held at L*70; key light azimuth 315°; no black outlines — silhouettes separate by value and haze, interior forms by value only.
```

재질은 이 네 색으로만 나눕니다: 나무·가죽 `#769383`, 금속 `#cce2bd`, 천 `#87aec4` / `#b2b496`, 강조·발광 `#b9d385`.
그림자는 `#769383`, 하이라이트는 `#cce2bd`로 클램프. 외곽선: 없음.

## 1. 3D 프롭 (Meshy / Tripo)

### 무기

```text
single-handed sword prop, 1.1 m blade, slightly worn and chipped edge, low-poly hand-painted cel texture, blade mid #8cac8d with edge #cce2bd, guard and pommel #769383, wrapped grip #87aec4, small inset gem #b9d385, flat 3-band shading, painted specular on the edge only, no baked light, centred, blade pointing up, isolated object, watertight quad mesh, 1k texture, glb
```

### 포션 · 소모품

```text
small round potion bottle, 20 cm tall, cork stopper, glass body tinted #87aec4 with liquid #b9d385 glowing softly, cork and strap #769383, rim highlight #cce2bd, hand-painted cel texture with 3 flat tones, glass drawn as painted gradient not refraction, single mesh, low-poly, glb
```

### 보물상자 · 컨테이너

```text
treasure chest with a domed lid, closed, wooden planks #769383, metal bands #cce2bd, front lock plate #b9d385, slight wear on corners, hand-painted cel texture with 3 flat tones, painted shadow #769383 only in crevices, low-poly, honest proportions 1:0.7 width to height, glb
```

### 수집품

```text
small collectible token the size of a fist, faceted seed-like shape, emissive core #b9d385 clamped at #cce2bd, shell #87aec4 with edges #8cac8d, floating slightly above a plate, hand-painted cel texture, 3 tones, readable silhouette at 64 px, glb
```

**Negative (3D 공통)**

```text
photorealistic scan, PBR roughness maps, subsurface scattering, metallic gloss, baked lighting or AO in the albedo, flat untextured grey mesh, mixed material styles, non-manifold geometry, intersecting parts, floating disconnected pieces, pose or rig or skeleton, animation, ground plane, backdrop, scene, text, watermark, logo, trademark, extra limbs, melted geometry, high-poly noise, subdivision surface detail, hair cards, transparency
```

파라미터는 프롭마다 `target_polygons`만 다릅니다(무기 3k · 상자 2.5k · 포션 1.5k · 수집품 0.8k). 텍스처는 512~1024 hand-painted cel, 포맷 glb.

## 2. 인벤토리 · 상점 2D 아이콘 시트

```text
game inventory icon sheet, 4 by 2 grid of 8 icons on a flat #769383 background, icons: sword, shield, potion, bomb, chest key, ring, herb, ore — each drawn in the same single-weight rounded style, one thin #cce2bd outline that still reads on a light UI, flat fill with one shadow step in #769383, one highlight step in #cce2bd, metal in #cce2bd, cloth and wood in #769383, glow accent #b9d385 on two icons only, no gradients inside icons, equal optical size, 192x192 cell, generous padding
```

**Negative**

```text
photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, black outline everywhere, pure black shadows, pure white blown highlights, oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, lens dirt, chromatic aberration wider than the frame edge, text, caption, watermark, signature, UI labels baked into the art, direct copy of the source game's character, logo, trademark, extra limbs, fused fingers, malformed hands, asymmetric eyes, duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry
```

권장 파라미터: `{"width": 1024, "height": 512, "aspect": "2:1", "background": "flat #769383"}`

시트를 잘라 쓸 때: 셀 192×192, 아이콘은 셀 안쪽 80%에 들어오게 그리고, 배경은 `#769383` 단색 또는 투명으로 다시 뽑습니다.
같은 시트에서 뽑은 아이콘은 광학 크기가 같아야 상점 목록에서 흔들리지 않습니다.

## 3. 검수

- [ ] 팔레트가 표의 7색(+투명) 안에 있는가
- [ ] 외곽선이 `없음` 계열 단색이고 내부 색경계에는 없는가
- [ ] 금속 하이라이트가 `#cce2bd`를 넘지 않는가 (순백 금지)
- [ ] 그림자가 `#769383` 쪽으로 틴트되었는가 (검정 금지)
- [ ] 64px로 줄여도 실루엣이 읽히는가

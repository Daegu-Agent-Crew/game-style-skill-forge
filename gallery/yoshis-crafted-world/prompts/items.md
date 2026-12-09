# Yoshi's Crafted World — 아이템 · 프롭 · 아이콘 생성 프롬프트

`yoshis-crafted-world` 패키지의 측정 팔레트·외곽선·셀 밴드를 그대로 주입한 프롭/아이콘 프롬프트입니다.
기계용 원본은 `prompts/prompts.json`의 `categories.items`.

## 0. 공통 스타일 잠금

```text
Yoshi's Crafted World stylised game look; stylised painterly realism, soft cel banding, strong aerial perspective; palette locked to sky #79a2a1, foliage #accd90, terrain #b5b692, accent #83ad53, highlight #cde4c6, shadow #729382, haze #89a88a; 3-band cel ramp (terminators softened to 0.68); shadows tinted toward #729382, never #000000; highlights clamp at #cde4c6, never #ffffff; rim light 0.53 in #89a88a on the left silhouette; aerial perspective: haze #89a88a at strength 0.44 from a horizon at 42.0% of frame height; mean saturation 0.25 — separate hues, never a global saturation boost; midtones held at L*72; key light azimuth 22°; no black outlines — silhouettes separate by value and haze, interior forms by value only.
```

재질은 이 네 색으로만 나눕니다: 나무·가죽 `#729382`, 금속 `#cde4c6`, 천 `#b5b692` / `#accd90`, 강조·발광 `#83ad53`.
그림자는 `#729382`, 하이라이트는 `#cde4c6`로 클램프. 외곽선: 없음.

## 1. 3D 프롭 (Meshy / Tripo)

### 무기

```text
single-handed sword prop, 1.1 m blade, slightly worn and chipped edge, low-poly hand-painted cel texture, blade mid #89a88a with edge #cde4c6, guard and pommel #729382, wrapped grip #b5b692, small inset gem #83ad53, flat 3-band shading, painted specular on the edge only, no baked light, centred, blade pointing up, isolated object, watertight quad mesh, 1k texture, glb
```

### 포션 · 소모품

```text
small round potion bottle, 20 cm tall, cork stopper, glass body tinted #b5b692 with liquid #83ad53 glowing softly, cork and strap #729382, rim highlight #cde4c6, hand-painted cel texture with 3 flat tones, glass drawn as painted gradient not refraction, single mesh, low-poly, glb
```

### 보물상자 · 컨테이너

```text
treasure chest with a domed lid, closed, wooden planks #729382, metal bands #cde4c6, front lock plate #83ad53, slight wear on corners, hand-painted cel texture with 3 flat tones, painted shadow #729382 only in crevices, low-poly, honest proportions 1:0.7 width to height, glb
```

### 수집품

```text
small collectible token the size of a fist, faceted seed-like shape, emissive core #83ad53 clamped at #cde4c6, shell #b5b692 with edges #89a88a, floating slightly above a plate, hand-painted cel texture, 3 tones, readable silhouette at 64 px, glb
```

**Negative (3D 공통)**

```text
photorealistic scan, PBR roughness maps, subsurface scattering, metallic gloss, baked lighting or AO in the albedo, flat untextured grey mesh, mixed material styles, non-manifold geometry, intersecting parts, floating disconnected pieces, pose or rig or skeleton, animation, ground plane, backdrop, scene, text, watermark, logo, trademark, extra limbs, melted geometry, high-poly noise, subdivision surface detail, hair cards, transparency
```

파라미터는 프롭마다 `target_polygons`만 다릅니다(무기 3k · 상자 2.5k · 포션 1.5k · 수집품 0.8k). 텍스처는 512~1024 hand-painted cel, 포맷 glb.

## 2. 인벤토리 · 상점 2D 아이콘 시트

```text
game inventory icon sheet, 4 by 2 grid of 8 icons on a flat #729382 background, icons: sword, shield, potion, bomb, chest key, ring, herb, ore — each drawn in the same single-weight rounded style, one thin #cde4c6 outline that still reads on a light UI, flat fill with one shadow step in #729382, one highlight step in #cde4c6, metal in #cde4c6, cloth and wood in #729382, glow accent #83ad53 on two icons only, no gradients inside icons, equal optical size, 192x192 cell, generous padding
```

**Negative**

```text
photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, black outline everywhere, pure black shadows, pure white blown highlights, oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, lens dirt, chromatic aberration wider than the frame edge, text, caption, watermark, signature, UI labels baked into the art, direct copy of the source game's character, logo, trademark, extra limbs, fused fingers, malformed hands, asymmetric eyes, duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry
```

권장 파라미터: `{"width": 1024, "height": 512, "aspect": "2:1", "background": "flat #729382"}`

시트를 잘라 쓸 때: 셀 192×192, 아이콘은 셀 안쪽 80%에 들어오게 그리고, 배경은 `#729382` 단색 또는 투명으로 다시 뽑습니다.
같은 시트에서 뽑은 아이콘은 광학 크기가 같아야 상점 목록에서 흔들리지 않습니다.

## 3. 검수

- [ ] 팔레트가 표의 7색(+투명) 안에 있는가
- [ ] 외곽선이 `없음` 계열 단색이고 내부 색경계에는 없는가
- [ ] 금속 하이라이트가 `#cde4c6`를 넘지 않는가 (순백 금지)
- [ ] 그림자가 `#729382` 쪽으로 틴트되었는가 (검정 금지)
- [ ] 64px로 줄여도 실루엣이 읽히는가

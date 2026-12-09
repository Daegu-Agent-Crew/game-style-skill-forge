# Paper Mario: The Thousand-Year Door — 캐릭터 에셋 생성 프롬프트

이 문서는 `paper-mario-ttyd` 스타일 패키지의 **측정값을 그대로 주입**해 만든 생성 프롬프트입니다.
기계가 읽는 원본은 `prompts/prompts.json`의 `categories.character`이고, 이 문서는 같은 내용의 사람용 판본입니다.
블록은 그대로 복사해 붙여 넣고, 파라미터(해상도·모델)만 쓰는 도구에 맞게 바꾸세요.

## 0. 스타일 잠금 — 모든 프롬프트 끝에 붙인다

```text
Paper Mario: The Thousand-Year Door stylised game look; stylised painterly realism, soft cel banding, strong aerial perspective; palette locked to sky #809c96, foliage #b2b496, terrain #87aec4, accent #b9d385, highlight #cce2bd, shadow #769383, haze #8cac8d; 3-band cel ramp (terminators softened to 0.65); shadows tinted toward #769383, never #000000; highlights clamp at #cce2bd, never #ffffff; rim light 0.54 in #8cac8d on the left silhouette; aerial perspective: haze #8cac8d at strength 0.38 from a horizon at 41.0% of frame height; mean saturation 0.27 — separate hues, never a global saturation boost; midtones held at L*70; key light azimuth 315°; no black outlines — silhouettes separate by value and haze, interior forms by value only.
```

**잠금 키워드**: open-air, soft cel shading, aerial perspective, luminescent accents, minimal HUD

**측정 근거**

| 항목 | 값 | 출처 |
| --- | --- | --- |
| 셀 밴드 | 3단 | measured |
| 터미네이터 소프트니스 | 0.65 | measured |
| 림라이트 | 0.54 · `#8cac8d` · 왼쪽 | measured |
| 키 라이트 방위 | 315° | measured |
| 평균 휘도 / 채도 | L* 70 · 0.27 | measured |
| 수평선 / 안개 | 41.0% · 0.38 | measured |
| HUD 점유 / 여백 | 3.0% · 4.0% | measured |

`prompts.json`의 `provenance`에 측정값과 제안값이 구분되어 있습니다 — 제안값은 이 패키지가 직접 재지 않은 항목입니다.

## 1. 팔레트 — 몸에 쓰는 색은 이 표 밖으로 나가지 않는다

| 부위 | hex | 근거 |
| --- | --- | --- |
| 의상 주색 | `#87aec4` | 환경 팔레트(terrain) 매핑 |
| 의상 보조 | `#b2b496` | 환경 팔레트(foliage) 매핑 |
| 가죽·끈 | `#769383` | 환경 팔레트(shadow) |
| 금속 | `#cce2bd` | 환경 팔레트(highlight) |
| 문장·발광 | `#b9d385` | 환경 팔레트(accent) |
| 피부·머리 | – | 이 패키지에 캐릭터 팔레트 측정 없음 — L* 중간톤 유지 |

금속·장식은 `#cce2bd` 하나, 발광은 `#b9d385`만. 그림자는 `#769383`, 하이라이트는 `#cce2bd`로 클램프합니다.

## 2. 2D 스프라이트 (정면 1컷)

```text
full-body 2D game character sprite, single figure, front view, neutral A-pose, arms slightly away from the body, feet shoulder width, centred with 8% empty margin, human proportions around 7.0 heads (suggested — no character measurements in this package), shoulder width 1.7× head width, garments #87aec4 / #b2b496, leather and straps #769383, metal #cce2bd, emblem glow #b9d385; skin and hair neutral inside the measured luminance band (L*70 ±5) because this package measures no character palette, 3-band soft cel shading lit by a 315° key, shadow steps tinted #769383 (never black), smallest lit step clamped at #cce2bd, 0.54 rim on the left silhouette in #8cac8d, no black outlines — silhouettes separate by value and haze, interior forms by value only, flat even ambient light so the albedo reads, clean transparent background, whole figure visible, production-ready game asset
```

**Negative**

```text
photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, black outline everywhere, pure black shadows, pure white blown highlights, oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, lens dirt, chromatic aberration wider than the frame edge, text, caption, watermark, signature, UI labels baked into the art, direct copy of the source game's character, logo, trademark, extra limbs, fused fingers, malformed hands, asymmetric eyes, duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry
```

권장 파라미터: `{"width": 1024, "height": 1024, "aspect": "1:1", "background": "transparent"}`

## 3. 캐릭터 시트 (정면·측면·후면 턴어라운드)

```text
character model sheet, exactly three views in one row on a plain neutral background: front view, pure side view (90°), back view (180°), identical scale and identical costume in all three, standing straight, arms down in A-pose, human proportions around 7.0 heads (suggested — no character measurements in this package), shoulder width 1.7× head width, garments #87aec4 / #b2b496, leather and straps #769383, metal #cce2bd, emblem glow #b9d385; skin and hair neutral inside the measured luminance band (L*70 ±5) because this package measures no character palette, 3-band cel shading with 0.65 softness, no black outlines — silhouettes separate by value and haze, interior forms by value only, flat lighting, no ground shadow, no annotations, equal spacing between views, each view 1200px tall
```

**Negative**

```text
photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, black outline everywhere, pure black shadows, pure white blown highlights, oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, lens dirt, chromatic aberration wider than the frame edge, text, caption, watermark, signature, UI labels baked into the art, direct copy of the source game's character, logo, trademark, extra limbs, fused fingers, malformed hands, asymmetric eyes, duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry, different outfit between views, inconsistent hairstyle, inconsistent palette between views, perspective distortion between views, one view larger than another, labels with arrows
```

권장 파라미터: `{"width": 1536, "height": 1024, "aspect": "3:2", "background": "neutral light grey"}`

## 4. 3D AI 생성 (Meshy / Tripo)

```text
stylised game character, full body, standing in A-pose for rigging, arms 30° from the torso, palms facing down, feet parallel, centred on the origin, human proportions around 7.0 heads (suggested — no character measurements in this package), shoulder width 1.7× head width, hand-painted cel texture: flat 3-band shading, base colours garments #87aec4 / #b2b496, leather and straps #769383, metal #cce2bd, emblem glow #b9d385; skin and hair neutral inside the measured luminance band (L*70 ±5) because this package measures no character palette, painted shadow #769383, painted highlight #cce2bd, no baked lighting, no specular; low-poly game topology with clean quads, single watertight mesh, separate material for cloth / skin / metal, no outline geometry, 1k texture, exported as glb
```

**Negative**

```text
photorealistic scan, PBR roughness maps, subsurface scattering, metallic gloss, baked lighting or AO in the albedo, flat untextured grey mesh, mixed material styles, non-manifold geometry, intersecting parts, floating disconnected pieces, pose or rig or skeleton, animation, ground plane, backdrop, scene, text, watermark, logo, trademark, extra limbs, melted geometry, high-poly noise, subdivision surface detail, hair cards, transparency
```

권장 파라미터: `{"pose": "A-pose", "target_polygons": 12000, "topology": "quad", "texture": "hand-painted cel, 1024", "format": "glb", "rig": false}`

- Meshy·Tripo 모두 **텍스트 프롬프트 필드**에 위 문장을 그대로 넣고, 토폴로지는 quad, 폴리곤 목표는 `target_polygons`, 텍스처는 hand-painted/1k로 지정합니다.
- 리깅까지 갈 때는 A-pose 결과를 그대로 쓰고, 손가락을 붙이지 않은 저해상도 손이 리깅에서 더 잘 버팁니다.
- 같은 프롬프트로 2~3개 뽑아 실루엣이 7.00등신에 맞는 것을 고르세요.

## 5. 생성 후 숫자 검수

- [ ] 등신 7.00 — 머리 높이가 키의 14.3%
- [ ] 어깨 폭 = 머리 폭 × 1.70
- [ ] 세그먼트 머리 14.0% / 몸통 29.0% / 다리 57.0%
- [ ] 외곽선 `없음`, 폭의 0.0% (0px @960px)
- [ ] 셀 밴드 3단 (측정 3단), 그림자 `#769383` · 하이라이트 `#cce2bd`
- [ ] 림라이트 왼쪽 · `#8cac8d` · 강도 0.54
- [ ] 키 라이트 방위 315°

픽셀로 확인하려면 패키지의 `scripts/character_measure.py`를 같은 목표값(`references/character.json`)으로 돌리면 됩니다.

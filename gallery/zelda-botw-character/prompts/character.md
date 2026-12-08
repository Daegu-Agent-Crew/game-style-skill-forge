# The Legend of Zelda: Breath of the Wild — 캐릭터 에셋 생성 프롬프트 — Link

이 문서는 `zelda-botw-character` 스타일 패키지의 **측정값을 그대로 주입**해 만든 생성 프롬프트입니다.
기계가 읽는 원본은 `prompts/prompts.json`의 `categories.character`이고, 이 문서는 같은 내용의 사람용 판본입니다.
블록은 그대로 복사해 붙여 넣고, 파라미터(해상도·모델)만 쓰는 도구에 맞게 바꾸세요.

## 0. 스타일 잠금 — 모든 프롬프트 끝에 붙인다

```text
The Legend of Zelda: Breath of the Wild stylised game look; character cel shading measured from reference figures; palette locked to skin_lit #f7d2b1, skin_shadow #7e664c, hair #e3b578, outfit_primary #009ed1, outfit_secondary #745b40, trim_accent #ce901a, eye_accent #4b3d2d; 4-band cel ramp for cloth and skin (measured 2 tones, quantised); shadows tinted toward #7e664c, never #000000; highlights clamp at #f7d2b1, never #ffffff; rim light 1.00 in #fdfefc on the left silhouette; proportions 6.51 heads, shoulder width 1.91× head width, key light azimuth 315°; outline #4a4843 at 1.26% of figure width (7px on a 960px figure), inverted-hull pass, never pure black, never on interior colour breaks.
```

**잠금 키워드**: character cel shading measured from reference figures

**측정 근거**

| 항목 | 값 | 출처 |
| --- | --- | --- |
| 셀 밴드 | 4단 | measured (character ramp) |
| 터미네이터 소프트니스 | 0.06 | measured |
| 림라이트 | 1.00 · `#fdfefc` · 왼쪽 | measured |
| 키 라이트 방위 | 315° | measured |
| 외곽선 | `#4a4843` · 7px · 폭의 1.26% | measured |
| 등신 | 6.51 | measured |
| 어깨/머리 폭 | 1.91 | measured |

`prompts.json`의 `provenance`에 측정값과 제안값이 구분되어 있습니다 — 제안값은 이 패키지가 직접 재지 않은 항목입니다.

## 1. 팔레트 — 몸에 쓰는 색은 이 표 밖으로 나가지 않는다

| 역할 | hex | 신뢰도 | 쓰임 |
| --- | --- | --- | --- |
| skin_lit | `#f7d2b1` | 1.00 | 피부(밝음) |
| skin_shadow | `#7e664c` | 1.00 | 피부(그림자) |
| hair | `#e3b578` | 1.00 | 머리카락 |
| outfit_primary | `#009ed1` | 1.00 | 의상 주색 |
| outfit_secondary | `#745b40` | 1.00 | 의상 보조 |
| trim_accent | `#ce901a` | 1.00 | 장식·금속 |
| eye_accent | `#4b3d2d` | 0.00 (유도값) | 홍채 |

금속·장식은 `#ce901a` 하나, 발광은 `#ce901a`만. 그림자는 `#7e664c`, 하이라이트는 `#f7d2b1`로 클램프합니다.

## 2. 2D 스프라이트 (정면 1컷)

```text
full-body 2D game character sprite, single figure, front view, neutral A-pose, arms slightly away from the body, feet shoulder width, centred with 8% empty margin, 6.51 heads tall (head height = 15.4% of body, shoulders 1.91× head width, segments head 15.0% / torso 29.0% / legs 56.0%), skin #f7d2b1 lit / #7e664c shadow, hair #e3b578, outfit #009ed1 primary / #745b40 secondary, trim #ce901a, iris #4b3d2d, 4-band soft cel shading lit by a 315° key, shadow steps tinted #7e664c (never black), smallest lit step clamped at #f7d2b1, 1.00 rim on the left silhouette in #fdfefc, outline #4a4843 at 1.26% of figure width (7px on a 960px figure), inverted-hull pass, never pure black, never on interior colour breaks, flat even ambient light so the albedo reads, clean transparent background, whole figure visible, production-ready game asset
```

**Negative**

```text
photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, black outline everywhere, pure black shadows, pure white blown highlights, oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, lens dirt, chromatic aberration wider than the frame edge, text, caption, watermark, signature, UI labels baked into the art, direct copy of the source game's character, logo, trademark, extra limbs, fused fingers, malformed hands, asymmetric eyes, duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry
```

권장 파라미터: `{"width": 1024, "height": 1024, "aspect": "1:1", "background": "transparent"}`

## 3. 캐릭터 시트 (정면·측면·후면 턴어라운드)

```text
character model sheet, exactly three views in one row on a plain neutral background: front view, pure side view (90°), back view (180°), identical scale and identical costume in all three, standing straight, arms down in A-pose, 6.51 heads tall (head height = 15.4% of body, shoulders 1.91× head width, segments head 15.0% / torso 29.0% / legs 56.0%), skin #f7d2b1 lit / #7e664c shadow, hair #e3b578, outfit #009ed1 primary / #745b40 secondary, trim #ce901a, iris #4b3d2d, 4-band cel shading with 0.06 softness, outline #4a4843 at 1.26% of figure width (7px on a 960px figure), inverted-hull pass, never pure black, never on interior colour breaks, flat lighting, no ground shadow, no annotations, equal spacing between views, each view 1200px tall
```

**Negative**

```text
photorealistic photograph, PBR metallic/roughness realism, glossy plastic sheen, black outline everywhere, pure black shadows, pure white blown highlights, oversaturated neon palette, HDR bloom over the whole frame, heavy vignette, lens dirt, chromatic aberration wider than the frame edge, text, caption, watermark, signature, UI labels baked into the art, direct copy of the source game's character, logo, trademark, extra limbs, fused fingers, malformed hands, asymmetric eyes, duplicated objects, cropped subject, low resolution, jpeg artifacts, blurry, different outfit between views, inconsistent hairstyle, inconsistent palette between views, perspective distortion between views, one view larger than another, labels with arrows
```

권장 파라미터: `{"width": 1536, "height": 1024, "aspect": "3:2", "background": "neutral light grey"}`

## 4. 3D AI 생성 (Meshy / Tripo)

```text
stylised game character, full body, standing in A-pose for rigging, arms 30° from the torso, palms facing down, feet parallel, centred on the origin, 6.51 heads tall (head height = 15.4% of body, shoulders 1.91× head width, segments head 15.0% / torso 29.0% / legs 56.0%), hand-painted cel texture: flat 4-band shading, base colours skin #f7d2b1 lit / #7e664c shadow, hair #e3b578, outfit #009ed1 primary / #745b40 secondary, trim #ce901a, iris #4b3d2d, painted shadow #7e664c, painted highlight #f7d2b1, no baked lighting, no specular; low-poly game topology with clean quads, single watertight mesh, separate material for cloth / skin / metal, outline via inverted hull at #4a4843, 1k texture, exported as glb
```

**Negative**

```text
photorealistic scan, PBR roughness maps, subsurface scattering, metallic gloss, baked lighting or AO in the albedo, flat untextured grey mesh, mixed material styles, non-manifold geometry, intersecting parts, floating disconnected pieces, pose or rig or skeleton, animation, ground plane, backdrop, scene, text, watermark, logo, trademark, extra limbs, melted geometry, high-poly noise, subdivision surface detail, hair cards, transparency
```

권장 파라미터: `{"pose": "A-pose", "target_polygons": 12000, "topology": "quad", "texture": "hand-painted cel, 1024", "format": "glb", "rig": false}`

- Meshy·Tripo 모두 **텍스트 프롬프트 필드**에 위 문장을 그대로 넣고, 토폴로지는 quad, 폴리곤 목표는 `target_polygons`, 텍스처는 hand-painted/1k로 지정합니다.
- 리깅까지 갈 때는 A-pose 결과를 그대로 쓰고, 손가락을 붙이지 않은 저해상도 손이 리깅에서 더 잘 버팁니다.
- 같은 프롬프트로 2~3개 뽑아 실루엣이 6.51등신에 맞는 것을 고르세요.

## 5. 생성 후 숫자 검수

- [ ] 등신 6.51 — 머리 높이가 키의 15.4%
- [ ] 어깨 폭 = 머리 폭 × 1.91
- [ ] 세그먼트 머리 15.0% / 몸통 29.0% / 다리 56.0%
- [ ] 외곽선 `#4a4843`, 폭의 1.26% (7px @960px)
- [ ] 셀 밴드 4단 (측정 2단), 그림자 `#7e664c` · 하이라이트 `#f7d2b1`
- [ ] 림라이트 왼쪽 · `#fdfefc` · 강도 1.00
- [ ] 키 라이트 방위 315°

픽셀로 확인하려면 패키지의 `scripts/character_measure.py`를 같은 목표값(`references/character.json`)으로 돌리면 됩니다.

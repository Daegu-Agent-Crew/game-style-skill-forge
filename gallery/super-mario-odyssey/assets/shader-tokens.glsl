// Super Mario Odyssey — shader tokens (GLSL fragments)
// Bands, rim, bloom and fog constants are measured from the reference frames.
// Drop these into an existing shader; they are constants, not a full shader.

#define STYLE_CEL_BANDS 3
#define STYLE_RIM_STRENGTH 0.52
#define STYLE_BLOOM_THRESHOLD 0.76
#define STYLE_BLOOM_STRENGTH 0.51
#define STYLE_FOG_DENSITY 0.226

const vec3 STYLE_SKY      = vec3(0.7490, 0.8902, 0.8667);
const vec3 STYLE_HAZE     = vec3(0.5804, 0.7686, 0.8392);
const vec3 STYLE_FOLIAGE  = vec3(0.5490, 0.7451, 0.3333);
const vec3 STYLE_TERRAIN  = vec3(0.6471, 0.8118, 0.5569);
const vec3 STYLE_SHADOW   = vec3(0.3059, 0.4667, 0.3961);
const vec3 STYLE_HIGHLIGHT= vec3(0.8902, 0.9529, 0.9176);
const vec3 STYLE_ACCENT   = vec3(0.3686, 0.5255, 0.2588);

// 1) stylised diffuse ramp
float style_ramp(float ndl) {
  float t = clamp(ndl * 0.5 + 0.5, 0.0, 1.0);
  float stepped = floor(t * float(STYLE_CEL_BANDS)) / float(STYLE_CEL_BANDS - 1);
  return mix(stepped, t, 0.18);          // keep the terminator soft
}

// 2) aerial perspective
vec3 style_fog(vec3 colour, float depth) {
  float f = 1.0 - exp(-depth * STYLE_FOG_DENSITY);
  return mix(colour, STYLE_HAZE, clamp(f, 0.0, 0.85));
}

// 3) rim light on back-lit silhouettes
vec3 style_rim(vec3 colour, float fresnel, float backFacing) {
  return mix(colour, STYLE_HIGHLIGHT, clamp(fresnel * backFacing * STYLE_RIM_STRENGTH, 0.0, 0.6));
}

// 4) shadow tint (never pure black)
vec3 style_shadow(vec3 colour, float shadowAmount) {
  return mix(colour, mix(STYLE_SHADOW, STYLE_SKY, 0.15), shadowAmount * 0.55);
}

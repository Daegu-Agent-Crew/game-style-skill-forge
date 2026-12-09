// Yoshi's Crafted World — shader tokens (GLSL fragments)
// Bands, rim, bloom and fog constants are measured from the reference frames.
// Drop these into an existing shader; they are constants, not a full shader.

#define STYLE_CEL_BANDS 3
#define STYLE_RIM_STRENGTH 0.53
#define STYLE_BLOOM_THRESHOLD 0.71
#define STYLE_BLOOM_STRENGTH 0.42
#define STYLE_FOG_DENSITY 0.153

const vec3 STYLE_SKY      = vec3(0.4745, 0.6353, 0.6314);
const vec3 STYLE_HAZE     = vec3(0.5373, 0.6588, 0.5412);
const vec3 STYLE_FOLIAGE  = vec3(0.6745, 0.8039, 0.5647);
const vec3 STYLE_TERRAIN  = vec3(0.7098, 0.7137, 0.5725);
const vec3 STYLE_SHADOW   = vec3(0.4471, 0.5765, 0.5098);
const vec3 STYLE_HIGHLIGHT= vec3(0.8039, 0.8941, 0.7765);
const vec3 STYLE_ACCENT   = vec3(0.5137, 0.6784, 0.3255);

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

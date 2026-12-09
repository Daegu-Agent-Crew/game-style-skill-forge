// Splatoon 3 — shader tokens (GLSL fragments)
// Bands, rim, bloom and fog constants are measured from the reference frames.
// Drop these into an existing shader; they are constants, not a full shader.

#define STYLE_CEL_BANDS 4
#define STYLE_RIM_STRENGTH 0.56
#define STYLE_BLOOM_THRESHOLD 0.66
#define STYLE_BLOOM_STRENGTH 0.49
#define STYLE_FOG_DENSITY 0.213

const vec3 STYLE_SKY      = vec3(0.8431, 0.9373, 0.9176);
const vec3 STYLE_HAZE     = vec3(0.5882, 0.6118, 0.5569);
const vec3 STYLE_FOLIAGE  = vec3(0.5255, 0.6471, 0.3608);
const vec3 STYLE_TERRAIN  = vec3(0.6196, 0.7765, 0.3333);
const vec3 STYLE_SHADOW   = vec3(0.2980, 0.3725, 0.3137);
const vec3 STYLE_HIGHLIGHT= vec3(0.8745, 0.8863, 0.8039);
const vec3 STYLE_ACCENT   = vec3(0.5333, 0.6784, 0.7882);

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

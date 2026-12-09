// Kirby and the Forgotten Land — shader tokens (GLSL fragments)
// Bands, rim, bloom and fog constants are measured from the reference frames.
// Drop these into an existing shader; they are constants, not a full shader.

#define STYLE_CEL_BANDS 5
#define STYLE_RIM_STRENGTH 0.60
#define STYLE_BLOOM_THRESHOLD 0.69
#define STYLE_BLOOM_STRENGTH 0.36
#define STYLE_FOG_DENSITY 0.099

const vec3 STYLE_SKY      = vec3(0.5843, 0.7020, 0.7176);
const vec3 STYLE_HAZE     = vec3(0.7059, 0.7216, 0.5294);
const vec3 STYLE_FOLIAGE  = vec3(0.3333, 0.4039, 0.2824);
const vec3 STYLE_TERRAIN  = vec3(0.5686, 0.7098, 0.3255);
const vec3 STYLE_SHADOW   = vec3(0.2980, 0.3333, 0.2627);
const vec3 STYLE_HIGHLIGHT= vec3(0.8706, 0.8980, 0.7725);
const vec3 STYLE_ACCENT   = vec3(0.7451, 0.6392, 0.3137);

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

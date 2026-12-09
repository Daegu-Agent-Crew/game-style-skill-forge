// Splatoon 3 — Inkling cel-shading tokens
// Generated from measured reference frames. Feed these into your own shader.

const vec3 SKIN_LIT          = vec3(0.2627, 0.3882, 0.7373);
const vec3 SKIN_SHADOW       = vec3(0.0078, 0.1647, 0.5255);
const vec3 HAIR              = vec3(0.1098, 0.1961, 0.5333);
const vec3 OUTFIT_PRIMARY    = vec3(0.8196, 0.7490, 0.6941);
const vec3 OUTFIT_SECONDARY  = vec3(0.2980, 0.4039, 0.7137);
const vec3 TRIM_ACCENT       = vec3(0.0039, 0.1882, 0.7765);
const vec3 EYE_ACCENT        = vec3(0.0275, 0.1098, 0.3020);
const vec3 OUTLINE_COLOR     = vec3(0.5216, 0.3882, 0.3765);
const vec3 RIM_COLOR         = vec3(0.9961, 1.0000, 0.9922);

const float CEL_BANDS        = 2.0;   // measured steps
const float SHADOW_LIFT      = 0.49; // shadow L* / lit L*
const float RIM_STRENGTH     = 1.00;
const float OUTLINE_WIDTH    = 0.0202; // fraction of figure width

// Stepped ramp: t = dot(N, L) remapped, then quantised to CEL_BANDS steps.
vec3 celShade(vec3 base, vec3 shadowTint, float ndl, float bands) {
    float t = ndl * 0.5 + 0.5;
    float q = floor(t * bands) / max(bands - 1.0, 1.0);
    vec3 shadow = mix(base, shadowTint, 0.55) * 0.82;
    return mix(shadow, base, clamp(q, 0.0, 1.0));
}

// Rim: thin, only on the side that turns away from camera.
float rimTerm(vec3 N, vec3 V, vec3 rimDir) {
    float fres = pow(1.0 - max(dot(N, V), 0.0), 2.0);
    return fres * smoothstep(0.0, 0.45, dot(N, normalize(rimDir))) * RIM_STRENGTH;
}

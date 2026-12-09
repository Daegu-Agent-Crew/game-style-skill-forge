// Kirby and the Forgotten Land — Kirby cel-shading tokens
// Generated from measured reference frames. Feed these into your own shader.

const vec3 SKIN_LIT          = vec3(0.9608, 0.6980, 0.7843);
const vec3 SKIN_SHADOW       = vec3(0.6275, 0.5333, 0.5373);
const vec3 HAIR              = vec3(0.9294, 0.5294, 0.7059);
const vec3 OUTFIT_PRIMARY    = vec3(0.9098, 0.3137, 0.4627);
const vec3 OUTFIT_SECONDARY  = vec3(1.0000, 0.8941, 0.2314);
const vec3 TRIM_ACCENT       = vec3(1.0000, 0.9020, 0.2078);
const vec3 EYE_ACCENT        = vec3(0.3686, 0.3137, 0.3098);
const vec3 OUTLINE_COLOR     = vec3(0.4275, 0.3686, 0.3804);
const vec3 RIM_COLOR         = vec3(1.0000, 1.0000, 1.0000);

const float CEL_BANDS        = 2.0;   // measured steps
const float SHADOW_LIFT      = 0.74; // shadow L* / lit L*
const float RIM_STRENGTH     = 0.87;
const float OUTLINE_WIDTH    = 0.0051; // fraction of figure width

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

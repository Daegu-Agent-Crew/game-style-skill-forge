// Paper Mario: The Thousand-Year Door — Paper Mario cel-shading tokens
// Generated from measured reference frames. Feed these into your own shader.

const vec3 SKIN_LIT          = vec3(0.9059, 0.7647, 0.6157);
const vec3 SKIN_SHADOW       = vec3(0.2039, 0.5373, 0.4196);
const vec3 HAIR              = vec3(0.8824, 0.7647, 0.4039);
const vec3 OUTFIT_PRIMARY    = vec3(0.2157, 0.3922, 0.6314);
const vec3 OUTFIT_SECONDARY  = vec3(0.7333, 0.5569, 0.4235);
const vec3 TRIM_ACCENT       = vec3(0.8471, 0.6902, 0.3255);
const vec3 EYE_ACCENT        = vec3(0.1333, 0.3137, 0.2431);
const vec3 OUTLINE_COLOR     = vec3(0.2667, 0.2392, 0.2118);
const vec3 RIM_COLOR         = vec3(0.9529, 0.9373, 0.9020);

const float CEL_BANDS        = 3.0;   // measured steps
const float SHADOW_LIFT      = 0.64; // shadow L* / lit L*
const float RIM_STRENGTH     = 1.00;
const float OUTLINE_WIDTH    = 0.0190; // fraction of figure width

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
